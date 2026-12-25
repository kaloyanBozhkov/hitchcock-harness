"""The report of the judge of a finished Blender take, checked, graded and put where the app reads it (the app's recipe
recipes/qc-critic.md, "A Blender take"):

    python tools/blender/judge_report.py --film <film> --id <G> --take <N>      from the judge's answers to its report
    python tools/blender/judge_report.py --faults                               the fault list checked, nothing written

The judge writes what it saw to <film>/scratch.nosync/judge/<G>-take<N>/answers.json, beside its pictures (judge_pack.py):
    answers   one for every fault of the list: {fault, grade: "fine" | "small" | "really bad" | "not checked", frames, note}
    misses    one or more for every small or really bad one: {fault, where, title, risk, finding, fix, evidence: [{path, note}]}
    next      the sentence for the top of the app's panel
It decides nothing else. This tool works out the rest: the take's grade (its worst fault), the score that goes with it in the
app, the part a new try would change (the list's), which look of this take it is, the sums, and what was open in the last
report and is gone now. It writes <film>/qc/take-<G>-r<n>.json, a new file each time, and prints what goes on the take's card.
Answers that are not whole are refused with every reason, and nothing is written.

The faults are studio/take-faults.md (the app's) with studio/take-faults-owner.md (the user's own) on top: an entry there with an
id of the first takes its place. Which look it is: a take that the judge had made again has <G>-take<N>-redo.json in its folder,
{"replaces": <the take it was made for>}; the looks are counted back along these, and a take the user asked for starts again.
Exit codes: 0 written (or the list is whole), 1 refused, 2 no film, no such scene id, take or pack. Standard library only.
Tested by tools/blender/test_judge_report.py."""
import argparse, datetime, hashlib, json, os, re, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE] + [os.path.join(os.path.dirname(HERE), d) for d in ('lib', 'previz')]
import filehash, filmpath, scene_id
from dialogue import Refused
from kit.film import Film
from take import clip_of, load, stem, takes, write

LISTS = ('take-faults.md', 'take-faults-owner.md')
LINES = ('Looks like', 'Spot it', 'Really bad when', 'Small when', 'Settled by', 'Redo', 'Not a fault when', 'From')
# the part of a take a redo changes, and the panel's colour group (src/server/types.ts QC_CATEGORIES)
PARTS = {'set': 'prop', 'placing': 'blocking+fluidity', 'framing': 'camera+geometry', 'movement': 'blocking+fluidity', 'talking': 'lines',
         'look': 'audio+effect', 'the owner': 'prop'}
GRADES = ('fine', 'small', 'really bad')
TAKE = {'fine': ('fine', 'good', 'use'), 'small': ('small things', 'usable', 'use'), 'really bad': ('really bad', 'redo', 'fix')}
                                       # an answer's grade: the take's, findings.md's verdict, <G>-findings.json's
SAYS = ('where', 'title', 'risk', 'finding', 'fix')


# ---- the fault list

def entries(text, name):
    """({id: {title, lines}}, what is wrong with it) of one list"""
    out, wrong = {}, []
    for e in re.split(r'^##(?!#)', text, flags=re.M)[1:]:
        head = e.split('\n')[0].strip(); m = re.match(r'^ ([a-z0-9]+(?:-[a-z0-9]+)*) · (\S.*)', e)
        if not m: wrong.append(f'{name}: "{head}" is not "an-id · its name"'); continue
        k = m.group(1); lines = {l: x.group(1).strip() for l in LINES for x in [re.search(rf'^- {l}: *(\S.*)$', e, re.M)] if x}
        wrong += [f'{name}: {k} has no line "{l}"' for l in LINES if l not in lines]
        part = re.split(r'[;.]', lines.get('Redo', ''))[0].strip()
        if part and part not in PARTS: wrong.append(f'{name}: {k}: "{part}" is no part a redo changes ({", ".join(PARTS)})')
        if k in out: wrong.append(f'{name}: {k} is there twice')
        out[k] = dict(title=m.group(2).strip(), part=part, **lines)
    return out, wrong


def fault_list(folder=STUDIO):
    """(the faults that count, {id: entry}; the two files' sum; the list in words); Refused with everything that is wrong"""
    texts = []
    for n in LISTS:
        try:
            with open(os.path.join(folder, n), encoding='utf-8') as fh: texts.append(fh.read())
        except OSError: texts.append('')
    (app, w1), (own, w2) = (entries(t, n) for t, n in zip(texts, LISTS))
    if not app: w1.append(f'{LISTS[0]}: no entry found')
    if w1 or w2: raise Refused(1, '\n  '.join(['the fault list is not whole:'] + w1 + w2))
    faults = {**app, **own}; instead = [k for k in own if k in app]
    return faults, hashlib.sha1('\0'.join(texts).encode()).hexdigest(), \
        f'{len(faults)} faults, {len(own)} of them the user\'s own' + (f' (in place of the app\'s: {", ".join(instead)})' if instead else '')


# ---- the judge's answers

def neighbours(frames, pack):
    """whether two of the frames are next to each other, in the clip or on one of the pack's strips"""
    have = set(frames); pairs = [(f, f + 1) for f in have]
    for p in pack['pictures']:
        if p['kind'] not in ('overview', 'full frame'): pairs += [(a[0], b[0]) for a, b in zip(p['tiles'], p['tiles'][1:])]
    return any(a in have and b in have for a, b in pairs)


def check(A, faults, pack, find):
    """everything that is wrong with the judge's answers, a line each. find: a picture's path in the film, None when it isn't there"""
    if not isinstance(A, dict): return ['answers.json is not {"answers": [...], "misses": [...], "next": "..."}']
    wrong = []; got = {}; heard = lambda k: 'transcript' in faults[k]['Settled by']       # (a word that is missing has no frame)
    rows = lambda k: [x for x in A.get(k) or [] if isinstance(x, dict)] if isinstance(A.get(k) or [], list) else []
    for a in rows('answers'):
        k, g, fs = a.get('fault'), a.get('grade'), a.get('frames') or []
        if k not in faults: wrong.append(f'answers: "{k}" is no fault of the list'); continue
        if k in got: wrong.append(f'{k}: answered twice'); continue
        got[k] = g
        if g not in GRADES + ('not checked',): wrong.append(f'{k}: the grade "{g}" is none of {", ".join(GRADES)}, not checked'); continue
        if not isinstance(fs, list) or any(type(f) is not int or not 1 <= f <= pack['frames'] for f in fs): wrong.append(f'{k}: frames {fs}: the take has frames 1 to {pack["frames"]}'); continue
        if g == 'not checked' and not a.get('note'): wrong.append(f'{k}: not checked, and no note says why')
        if g not in ('small', 'really bad'): continue
        if faults[k][g.capitalize() + ' when'].lower().startswith('never'): wrong.append(f'{k}: the list says it is never {"a small thing" if g == "small" else g}')
        if not fs and not heard(k): wrong.append(f'{k}: {g}, and no frame that shows it')
        elif g == 'really bad' and not heard(k) and 'one frame is enough' not in faults[k]['Really bad when'] and not neighbours(fs, pack):
            wrong.append(f'{k}: really bad needs two neighbouring frames that show it, and {fs} are none (small, or name them)')
    wrong += [f'{k}: no answer' for k in faults if k not in got]
    told = set()
    for i, m in enumerate(rows('misses'), 1):
        k = m.get('fault'); at = f'miss {i} ({k})'
        if k not in faults: wrong.append(f'{at}: no fault of the list'); continue
        told.add(k)
        if got.get(k) not in ('small', 'really bad'): wrong.append(f'{at}: its answer is "{got.get(k)}"')
        if m.get('part') not in (None, faults[k]['part']): wrong.append(f'{at}: the part "{m["part"]}" is not the list\'s ({faults[k]["part"]})')
        gone = [s for s in SAYS if not (isinstance(m.get(s), str) and m[s].strip())]
        if gone: wrong.append(f'{at}: nothing under {", ".join(gone)}')
        shown = [e.get('path') if isinstance(e, dict) else None for e in m.get('evidence') or []]
        if not shown: wrong.append(f'{at}: no evidence')
        wrong += [f'{at}: there is no picture {p}' for p in shown if not isinstance(p, str) or not find(p)]
    wrong += [f'{k}: {got[k]}, and no miss tells it' for k in faults if got.get(k) in ('small', 'really bad') and k not in told]
    if set(got.values()) == {'not checked'}: wrong.append('nothing was checked')
    if not (isinstance(A.get('next'), str) and A['next'].strip()): wrong.append('no "next" sentence')
    return wrong


# ---- the report

def redo_of(folders, n):
    """how many times in a row the judge had this take made again: 0 for a first take and for one the user asked for"""
    count = 0
    while True:
        old = (load(os.path.join(folders[n], stem(folders[n]) + '-redo.json')) or {}).get('replaces') if n in folders else None
        if type(old) is not int or old >= n: return count
        count += 1; n = old


def older(qc, G):
    """[(n, path)] of the scene's take reports, in order"""
    got = [(int(m.group(1)), os.path.join(qc, x)) for x in (os.listdir(qc) if os.path.isdir(qc) else []) for m in [re.fullmatch(rf'take-{re.escape(G)}-r(\d+)\.json', x)] if m]
    return sorted(got)


def graded(misses):
    """(the take's grade, its score in the app) from what is open"""
    seen = [m['severity'] for m in misses if m['open']]
    worst = max(seen, key=GRADES.index, default='fine')
    return worst, 9.5 if worst == 'fine' else 4.0 if worst == 'really bad' else round(max(8.5, 9.5 - 0.1 * len(seen)), 1)


def report(film, gid, n, folder=STUDIO):
    """(the report written, its path, the judge's list in words); Refused with everything that is wrong"""
    try: F = filmpath.film_dir(film, who='judge_report.py')
    except SystemExit as e: raise Refused(2, re.sub(r'^judge_report\.py: ', '', str(e.code)))
    G = scene_id.scene_id_key(gid)
    if not G: raise Refused(2, f'{gid!r} is not a scene id (S3, S3b, S3.1)')
    folders = takes(Film(F).generation_dir(G)); clip = n in folders and clip_of(folders[n])
    if not clip or not os.path.isfile(clip): raise Refused(2, f'{G} has no take {n} with a clip')
    name = stem(folders[n]); here = os.path.join(F, 'scratch.nosync', 'judge', name); pack = load(os.path.join(here, 'pack.json')); sha1 = filehash.sha1(clip)
    if not pack: raise Refused(2, f'{name} has no pack: run judge_pack.py first')
    if pack['clip_sha1'] != sha1: raise Refused(1, f'the pack shows another clip than {name} has now: run judge_pack.py again, and look again')
    faults, sums, words = fault_list(folder)
    mine = os.path.join(here, 'answers.json'); A = load(mine)
    if A is None: raise Refused(1, f'{os.path.relpath(mine, F)} is missing, or is no JSON')
    rel = lambda p: next((os.path.relpath(q, F) for q in (os.path.join(here, p), os.path.join(F, p)) if os.path.isfile(q) and os.path.realpath(q).startswith(os.path.realpath(F) + os.sep)), None)
    wrong = check(A, faults, pack, rel)
    if wrong: raise Refused(1, '\n  '.join([f'the answers are not whole ({len(wrong)}):'] + wrong))

    label = f'{G} take {n}'; got = {a['fault']: a for a in A['answers']}; seen = {}; misses = []
    for m in sorted(A['misses'], key=lambda m: -GRADES.index(got[m['fault']]['grade'])):
        k = m['fault']; seen[k] = seen.get(k, 0) + 1; part = faults[k]['part']
        misses.append(dict(id=k if seen[k] == 1 else f'{k}-{seen[k]}', fault=k, part=part, severity=got[k]['grade'], category=PARTS[part], sub=part, **{s: m[s].strip() for s in SAYS},
                           open=True, evidence=[dict(path=rel(e['path']), note=str(e.get('note') or '')) for e in m['evidence']]))
    qc = os.path.join(F, 'qc'); past = older(qc, G); last = (load(past[-1][1]) or {}) if past else {}
    if last.get('answers'):                                     # (a check from before this judge has no faults to follow)
        ids = {m['id'] for m in misses}
        for m in last.get('misses') or []:
            if m['id'] in ids or m.get('fault') not in faults: continue
            if m['open'] and got[m['fault']]['grade'] != 'not checked': m = dict(m, open=False, fixedIn=label + (', looked at again' if last.get('take') == n else ''))
            misses.append(m)
    worst, score = graded(misses); r = past[-1][0] + 1 if past else 1
    path = os.path.join(qc, f'take-{G}-r{r}.json')
    R = dict(stage='take', target=G, label=label, round=r, score=score, take=n, grade=TAKE[worst][0], redo=redo_of(folders, n), faults=sums, model='opus',
             at=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), inputs=[dict(path=os.path.relpath(clip, F), sha1=sha1)],
             answers=[dict(fault=k, name=faults[k]['title'], grade=got[k]['grade'], frames=got[k].get('frames') or [], **({'note': str(got[k]['note'])} if got[k].get('note') else {})) for k in faults],
             misses=misses, next=re.sub(r'^(?!Next:)', 'Next: ', A['next'].strip()))
    write(path, R)
    return R, os.path.relpath(path, F), words


def said(R, path):
    """what Alma writes on the take's card and in its two findings files"""
    worst = next(k for k, v in TAKE.items() if v[0] == R['grade']); left = [m for m in R['misses'] if m['open']]
    one = '; '.join(m['title'].rstrip('.') for m in left if m['severity'] == worst) or 'nothing on the list was seen'
    skipped = [a['name'] for a in R['answers'] if a['grade'] == 'not checked']
    return [f'{path}: {R["label"]}, look {R["redo"] + 1} of 3: {R["grade"]}, {R["score"]:.1f}',
            f'findings.md: Verdict: {TAKE[worst][1]} — {one}', f'{R["target"]}-findings.json: "verdict": "{TAKE[worst][2]}"'] + \
        [f'  {m["severity"]} · {m["where"]} · {m["title"]} ({m["id"]}; {m["part"]})' for m in left] + ([f'not checked: {", ".join(skipped)}'] if skipped else [])


def main(argv=None):
    ap = argparse.ArgumentParser(prog='judge_report.py', description='The report of the judge of a finished Blender take, checked and graded.')
    ap.add_argument('--film'); ap.add_argument('--id'); ap.add_argument('--take', type=int)
    ap.add_argument('--faults', action='store_true', help='check the fault list alone')
    a = ap.parse_args(argv)
    try:
        if a.faults: print(f'{fault_list()[2]}, all whole'); return 0
        if not a.id or a.take is None: ap.error('--id and --take say which take (or --faults)')
        R, path, _ = report(a.film, a.id, a.take); print('\n'.join(said(R, path)))
    except Refused as e:
        print(f'judge_report.py: {e}', file=sys.stderr); return e.code
    return 0


if __name__ == '__main__': sys.exit(main())
