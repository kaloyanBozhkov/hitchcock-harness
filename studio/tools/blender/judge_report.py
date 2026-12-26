"""The report of the judge of a finished Blender take, checked, graded and put where the app reads it (the app's recipe
recipes/qc-critic.md, "A Blender take"):

    python tools/blender/judge_report.py --film <film> --id <G> --take <N>      from the judge's answers to its report
    python tools/blender/judge_report.py --film <film> --id <G> --take <N> --pack b      a second look's answers, put together with the first look's report
    python tools/blender/judge_report.py --faults                               the fault list checked, nothing written

The judge writes what it saw to <film>/scratch.nosync/judge/<G>-take<N>/answers.json, beside its pictures (judge_pack.py):
    answers   one for every fault of the list: {fault, grade: "fine" | "small" | "really bad" | "not checked", frames, note},
              and for "not checked" a reason: "missing" (from the pack) or "not in the picture" (no feet in frame)
    misses    one or more for every small or really bad one: {fault, where, title, risk, finding, fix, evidence: [{path, note}]},
              the evidence by the names of the pack's pictures
    next      the sentence for the top of the app's panel
It decides nothing else. This tool works out the rest: the take's grade (its worst fault), the score that goes with it in the
app, the part a new try would change (the list's), which look of this take it is, and what was open in the last report on
this take, or on the one it was made again from, and is gone now. The grade comes from this take's own answers alone. It writes <film>/qc/take-<G>-r<n>.json, a new file each time, and prints what goes on the take's card.
Answers that are not whole are refused with every reason, and nothing is written.
A second look (judge_redo.py next asks for it) is another judge's, on its own pictures, who isn't told of the first. Its report holds both: really bad
is only what both call so, by the same entry; what one of them alone calls really bad is a small thing, and says so.

The faults are studio/take-faults.md (the app's) with studio/take-faults-mine.md (the user's own) on top: an entry there with an
id of the first takes its place. The user's holds their words, so git ignores it: it is made, the first time it is asked for, from
studio/take-faults-owner.md, the empty one that comes with the app. Which look it is: a take that the judge had made again has <G>-take<N>-redo.json in its folder,
{"replaces": <the take it was made for>, "number": <which redo in a row>}; the looks are counted back along these (a take that failed isn't one, one whose
clip was deleted since is), and a take the user asked for starts again.
Exit codes: 0 written (or the list is whole), 1 refused, 2 no film, no such scene id, take or pack. Standard library only.
Tested by tools/blender/test_judge_report.py."""
import argparse, contextlib, datetime, hashlib, json, os, re, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE] + [os.path.join(os.path.dirname(HERE), d) for d in ('lib', 'previz')]
import filehash, filmpath, scene_id
from dialogue import Refused
from kit.film import Film
from take import clip_of, landed, load, stem, takes, write

LISTS = ('take-faults.md', 'take-faults-mine.md')
EMPTY = 'take-faults-owner.md'                 # what the user's own starts as. Its text never changes again: git leaves a file alone on every machine only while an update doesn't touch it (README, The judge's report)
START = 'The entries, from here on:'          # in the user's own file: what stands under it is entries and nothing else
LINES = ('Looks like', 'Spot it', 'Really bad when', 'Small when', 'Settled by', 'Redo', 'Not a fault when', 'From')
# the part of a take a redo changes, and the panel's colour group (src/server/types.ts QC_CATEGORIES)
PARTS = {'set': 'prop', 'placing': 'blocking+fluidity', 'framing': 'camera+geometry', 'movement': 'blocking+fluidity', 'talking': 'lines',
         'look': 'audio+effect', 'the owner': 'prop'}
GRADES = ('fine', 'small', 'really bad')
TAKE = {'fine': ('fine', 'good', 'use'), 'small': ('small things', 'usable', 'use'), 'really bad': ('really bad', 'redo', 'fix')}
                                       # an answer's grade: the take's, findings.md's verdict, <G>-findings.json's
SKIPPED, REASONS = 'not checked', ('missing', 'not in the picture')
# what may be "not in the picture" of a take, of the app's own faults: the first ones always, the last three when nobody speaks (or, for the
# mouths, when no speaker is seen). A fault the user added may be, too
ABSENT, SPOKEN = ('feet-slide-or-float', 'covers-the-other', 'hand-over-face', 'wrong-size', 'jump-at-cut'), ('mouth-off-the-words', 'wrong-mouth', 'words-wrong')
# what the pack has to lack for "missing". A mouth can be seen without letters and without a transcript
NEEDS = {'mouth-off-the-words': {'who speaks when', 'mouth strips'}, 'wrong-mouth': {'who speaks when', 'mouth strips'}, 'words-wrong': {'who speaks when', 'transcript'}}
STATUE = 24               # frames in which nobody moves: the entry "frozen" calls that really bad
ASKED = 'the scene asks for it'
NEXT = 160                # characters: three lines on a phone
MOST_SKIPPED = 1 / 3      # of the list, "missing" or a fault the user added: a look that skips more is none
NEAR = 8                  # frames between two tiles of a mouth's sheet that still are neighbours
SAYS = ('where', 'title', 'risk', 'finding', 'fix')
CLOSE_BY = 12             # frames between what two looks name, at most, when they mean the same moment


# ---- the fault list

def entries(text, name):
    """({id: {title, lines}}, what is wrong with it) of one list"""
    out, wrong = {}, []; before, *found = re.split(r'^##(?!#)', text, flags=re.M)
    if name == LISTS[1] and text.strip():         # a heading written another way would be passed over without a word
        if START not in before: wrong.append(f'{name}: the line "{START}" is gone; put it back above the first entry'); before = ''
        stray = before.partition(START)[2].splitlines()
    else: stray = []
    for e in found: stray += [l for l in e.splitlines()[1:] if not re.match(r'- (?:%s):' % '|'.join(LINES), l)]
    wrong += [f'{name}: "{l.strip()[:60]}" belongs to no entry (a heading is "## an-id · its name", a line "- Redo: ...")' for l in stray if l.strip()]
    for e in found:
        head = e.split('\n')[0].strip(); m = re.match(r'^ ([a-z0-9]+(?:-[a-z0-9]+)*) · (\S.*)', e)
        if not m: wrong.append(f'{name}: "{head}" is not "an-id · its name"'); continue
        k = m.group(1); lines = {l: x.group(1).strip() for l in LINES for x in [re.search(rf'^- {l}: *(\S.*)$', e, re.M)] if x}
        wrong += [f'{name}: {k} has no line "{l}"' for l in LINES if l not in lines]
        part = re.split(r'[;.]', lines.get('Redo', ''))[0].strip()
        if part and part not in PARTS: wrong.append(f'{name}: {k}: "{part}" is no part a redo changes ({", ".join(PARTS)})')
        if k in out: wrong.append(f'{name}: {k} is there twice')
        out[k] = dict(title=m.group(2).strip(), part=part, **lines)
    return out, wrong


def own_list(folder=STUDIO):
    """makes the user's own list when there is none: the empty one as it lies here, with the entries somebody wrote into it before the two were apart.
    One that is there is never touched"""
    p, first = os.path.join(folder, LISTS[1]), os.path.join(folder, EMPTY)
    if os.path.lexists(p) or not os.path.isfile(first): return
    with open(first, encoding='utf-8') as fh: text = fh.read()
    with contextlib.suppress(FileExistsError), open(p, 'x', encoding='utf-8') as fh: fh.write(text)


def left_behind(folder=STUDIO):
    """a line for whoever has entries in the empty list, which git tracks: they count in the user's own by now, and would go out with the next push"""
    try:
        with open(os.path.join(folder, EMPTY), encoding='utf-8') as fh: found = entries(fh.read(), EMPTY)[0]
    except OSError: return []
    return [f'{EMPTY} has entries of the user\'s ({", ".join(found)}). Only {LISTS[1]} is read, and has them if they were there when it was made. Git tracks {EMPTY}, so a push would publish them: when {LISTS[1]} has them all, put it back with git checkout -- studio/{EMPTY}'] if found else []


def fault_list(folder=STUDIO):
    """(the faults that count, {id: entry}; the two files' sum; the list in words); Refused with everything that is wrong"""
    own_list(folder); texts = []
    for n in LISTS:
        try:
            with open(os.path.join(folder, n), encoding='utf-8') as fh: texts.append(fh.read())
        except OSError: texts.append('')
    (app, w1), (own, w2) = (entries(t, n) for t, n in zip(texts, LISTS))
    if not app: w1.append(f'{LISTS[0]}: no entry found')
    if w1 or w2: raise Refused(1, '\n  '.join(['the fault list is not whole:'] + w1 + w2))
    faults = {**app, **{k: dict(e, own=True, added=k not in app) for k, e in own.items()}}; instead = [k for k in own if k in app]
    return faults, hashlib.sha1('\0'.join(texts).encode()).hexdigest(), \
        f'{len(faults)} faults, {len(own)} of them the user\'s own' + (f' (in place of the app\'s: {", ".join(instead)})' if instead else '')


# ---- the judge's answers

def neighbours(frames, pack):
    """whether two of the frames are next to each other: in the clip, or as two tiles of one of the pack's strips (a mouth's sheet can go
    from one line to the next: there no further than NEAR)"""
    have = set(frames); pairs = [(f, f + 1) for f in have]
    for p in pack['pictures']:
        if p['kind'] in ('overview', 'full frame'): continue
        pairs += [(a[0], b[0]) for a, b in zip(p['tiles'], p['tiles'][1:]) if p['kind'] == 'movement' or b[0] - a[0] <= NEAR]
    return any(a in have and b in have for a, b in pairs)


def absent(k, faults, pack):
    """whether there may be nothing of a fault's kind to look at in this take"""
    if faults[k].get('added') or k in ABSENT: return True
    quiet = not pack['lines'] and 'who speaks when' not in pack['lacks']
    unseen = k != 'words-wrong' and pack['off_screen'] and not any(p['kind'] == 'speaks' for p in pack['pictures'])
    return k in SPOKEN and bool(quiet or unseen)


def statues(pack):
    """[(first, last, what)] of the stretches the pack measured in which no head and no hand moves for STATUE frames, but those in the last second; and of
    those in which the one who speaks doesn't"""
    return [(a, b, f'{who} speaks and doesn\'t move') for a, b, who in pack.get('talks_still') or []] + [(*s['still'], 'nobody moves') for s in pack['still'] if s.get('still') and s['still'][1] - s['still'][0] + 1 >= STATUE and s['still'][0] <= pack['frames'] - round(pack['fps'])]


def check(A, faults, pack):
    """everything that is wrong with the judge's answers, a line each"""
    if not isinstance(A, dict): return ['answers.json is not {"answers": [...], "misses": [...], "next": "..."}']
    wrong = []; got = {}; named = {}; heard = lambda k: 'transcript' in faults[k]['Settled by']       # (a word that is missing has no frame)
    shows = {p['file']: {t[0] for t in p['tiles']} for p in pack['pictures']} | {p['file']: {p['frame']} for p in pack['extra']}
    def rows(k):
        have = A.get(k) if A.get(k) is not None else []
        if not isinstance(have, list): wrong.append(f'"{k}" is no list'); return []
        for i, x in enumerate(have, 1):
            if not isinstance(x, dict) or not isinstance(x.get('fault'), str): wrong.append(f'{k}, row {i}: not an object with the id of a fault')
        return [x for x in have if isinstance(x, dict) and isinstance(x.get('fault'), str)]
    for a in rows('answers'):
        k, g, fs = a['fault'], a.get('grade'), a.get('frames') if a.get('frames') is not None else []
        if k not in faults: wrong.append(f'answers: "{k}" is no fault of the list'); continue
        if k in got: wrong.append(f'{k}: answered twice'); continue
        got[k] = g if isinstance(g, str) else None; named[k] = set()
        if got[k] not in GRADES + (SKIPPED,): wrong.append(f'{k}: the grade "{g}" is none of {", ".join(GRADES)}, {SKIPPED}'); continue
        if not isinstance(fs, list) or any(type(f) is not int or not 1 <= f <= pack['frames'] for f in fs): wrong.append(f'{k}: frames {fs}: the take has frames 1 to {pack["frames"]}'); continue
        named[k] = set(fs)
        if g == SKIPPED:
            if a.get('reason') not in REASONS or not a.get('note'): wrong.append(f'{k}: {SKIPPED} needs a "reason" ({" or ".join(REASONS)}) and a note that says what')
            elif a['reason'] == REASONS[0] and not (pack['left_out'] or (faults[k]['part'] == 'talking' and set(pack['lacks']) & NEEDS.get(k, set(pack['lacks'])))): wrong.append(f'{k}: the pack lacks nothing this one needs: look, and answer it')
            elif a['reason'] == REASONS[1] and not absent(k, faults, pack): wrong.append(f'{k}: this can always be looked for in a take: look, and answer it')
        if k == 'frozen' and g == 'fine' and not faults[k].get('own') and ASKED not in str(a.get('note')).lower():
            for s in statues(pack): wrong.append(f'{k}: {s[2]} in frames {s[0]} to {s[1]}, {s[1] - s[0] + 1} of them, and the entry says that is a fault (unless its note says "{ASKED}")')
        if g == 'fine' and k in (pack.get('past') or []) and not str(a.get('note') or '').strip(): wrong.append(f'{k}: a number of it is past its limit (numbers.txt): look at its worst frame, and say in a note that nothing is seen there')
        if g not in ('small', 'really bad'): continue
        if faults[k][g.capitalize() + ' when'].lower().startswith('never'): wrong.append(f'{k}: the list says it is never {"a small thing" if g == "small" else g}')
        if g == 'really bad' and k in (pack.get('holds') or []) and not faults[k].get('own'): wrong.append(f'{k}: the take was measured (numbers.txt), and nothing goes in or slides: a flat picture can\'t show depth or contact, so it is small at most')
        people = pack.get('people') or []; whose = a.get('who')
        if len(people) > 1 and not (isinstance(whose, list) and all(w in people for w in whose)): wrong.append(f'{k}: "who" says whose it is, a list of {", ".join(people)} (empty for a thing or the light)')
        if not fs and not heard(k): wrong.append(f'{k}: {g}, and no frame that shows it')
        elif g == 'really bad' and not heard(k) and 'one frame is enough' not in faults[k]['Really bad when'] and not neighbours(fs, pack):
            wrong.append(f'{k}: really bad needs two neighbouring frames that show it, and {fs} are none (small, or name them)')
    wrong += [f'{k}: no answer' for k in faults if k not in got]
    told = set()
    for i, m in enumerate(rows('misses'), 1):
        k = m['fault']; at = f'miss {i} ({k})'
        if k not in faults: wrong.append(f'{at}: no fault of the list'); continue
        told.add(k)
        if got.get(k) not in ('small', 'really bad'): wrong.append(f'{at}: its answer is "{got.get(k)}"')
        if m.get('part') not in (None, faults[k]['part']): wrong.append(f'{at}: the part "{m["part"]}" is not the list\'s ({faults[k]["part"]})')
        gone = [s for s in SAYS if not (isinstance(m.get(s), str) and m[s].strip())]
        if gone: wrong.append(f'{at}: nothing under {", ".join(gone)}')
        shown = [e.get('path') if isinstance(e, dict) else None for e in (m.get('evidence') if isinstance(m.get('evidence'), list) else [])]
        other = [p for p in shown if not isinstance(p, str) or p not in shows]
        if other: wrong.append(f'{at}: {", ".join(map(str, other))}: no picture of this pack')
        elif not shown and not heard(k): wrong.append(f'{at}: no evidence')
        elif named.get(k) and not any(shows[p] & named[k] for p in shown): wrong.append(f'{at}: none of its pictures shows a frame its answer names ({", ".join(map(str, sorted(named[k])))})')
    wrong += [f'{k}: {got[k]}, and no miss tells it' for k in faults if got.get(k) in ('small', 'really bad') and k not in told]
    # (what the tool itself knows can be absent isn't skipped: a silent close shot of one character has seven of those)
    skipped = [a['fault'] for a in A['answers'] if isinstance(a, dict) and a.get('grade') == SKIPPED and a.get('fault') in got and (a.get('reason') != REASONS[1] or faults[a['fault']].get('added'))] if isinstance(A.get('answers'), list) else []
    if len(skipped) > MOST_SKIPPED * len(faults): wrong.append(f'{len(skipped)} of {len(faults)} skipped: more than a third is no look at the take')
    if not (isinstance(A.get('next'), str) and A['next'].strip()): wrong.append('no "next" sentence')
    elif len(re.sub(r'^Next:\s*', '', A['next'].strip())) > NEXT: wrong.append(f'"next" has {len(A["next"].strip())} characters: one sentence of {NEXT} at most, the rest belongs in the misses')
    return wrong


# ---- the report

def folder_for(F, name, b=False):
    """where a look's pictures and answers lie; b: a second look's, apart from the first and with nothing in its name"""
    return os.path.join(F, 'scratch.nosync', 'look' if b else 'judge', name)


def redo_of(folder):
    """{replaces, number, ...} of a take that was made again, {} of any other: its redo record, or what its run wrote down of it"""
    return next((R for R in (load(os.path.join(folder, stem(folder) + '-redo.json')), (load(os.path.join(folder, stem(folder) + '-run.json')) or {}).get('redo')) if isinstance(R, dict)), {})


def finished(folder):
    """whether a take was one to look at: it has its clip, or it landed and the clip was deleted since"""
    return os.path.isfile(clip_of(folder)) or landed(folder)


def same_clip(sha1, clip):
    """whether a clip is the one with this hash: a deleted take's number is given again, and what is on file about it isn't the new one's. A
    clip that was deleted can't be asked"""
    return not os.path.isfile(clip) or sha1 == filehash.sha1(clip)


def seen_clip(R):
    """the hash of the clip a report is about"""
    return next((x.get('sha1') for x in R.get('inputs') or [] if isinstance(x, dict)), None)


def chain(folders, n):
    """the takes this one was made again from, by the judge, the newest first: [] for a first take and for one the user asked for. A take
    that failed stands in the chain and isn't counted: nobody looked at it"""
    out = []
    while n in folders:
        old = redo_of(folders[n]).get('replaces')
        if type(old) is not int or old >= n: break          # (always back to an older one, so it ends)
        if old in folders and finished(folders[old]): out.append(old)
        n = old
    return out


def redo_number(folders, n):
    """how many redos in a row take n is the last of, 0 for a first take: as it was written down, or as its chain says where that is more (a
    take's folder may have gone since)"""
    k = redo_of(folders[n]).get('number') if n in folders else None
    return max(k if type(k) is int else 0, len(chain(folders, n)))


def older(qc, G):
    """[(n, path)] of the scene's take reports, in order"""
    got = [(int(m.group(1)), os.path.join(qc, x)) for x in (os.listdir(qc) if os.path.isdir(qc) else []) for m in [re.fullmatch(rf'take-{re.escape(G)}-r(\d+)\.json', x)] if m]
    return sorted(got)


def graded(answers, unsure=False):
    """(the take's grade, its score in the app) from what the judge answered about it, and nothing else. unsure: what was really bad in the last look
    couldn't be checked in this one, so the take isn't fine"""
    seen = [a['grade'] for a in answers if a['grade'] in ('small', 'really bad')]
    worst = max(seen, key=GRADES.index, default='fine')
    if unsure and worst == 'fine': return 'small', 8.5
    return worst, 9.5 if worst == 'fine' else 4.0 if worst == 'really bad' else round(max(8.5, 9.5 - 0.1 * len(seen)), 1)


def ids(misses, past):
    """gives each miss its id, the same as in the last report where it is the same fault in the same shot; else the fault's own, numbered on"""
    shot = lambda m: frozenset(re.findall(r'shots?\s+(\w+)|(?:and|,)\s+(\w+)(?=,|\s|$)', str(m.get('where')).lower()))
    free = [m for m in past if m['open']]; taken = {m['id'] for m in past}
    for same in (lambda a, b: shot(a) == shot(b), lambda a, b: True):       # the same shot first, then whichever is left
        for m in misses:
            old = None if 'id' in m else next((p for p in free if p['fault'] == m['fault'] and same(p, m)), None)
            if old: m['id'] = old['id']; free.remove(old)
    for m in misses:
        if 'id' in m: continue
        closed = next((p['id'] for p in past if p['fault'] == m['fault'] and not p['open'] and p['id'] not in {x.get('id') for x in misses}), None)      # back again
        n = 1
        while not closed and (m['fault'] if n == 1 else f'{m["fault"]}-{n}') in taken | {x.get('id') for x in misses}: n += 1
        m['id'] = closed or (m['fault'] if n == 1 else f'{m["fault"]}-{n}')
    return misses


def same_moment(a, b, shots):
    """whether two looks' answers to one entry mean the same thing: in one shot, their frames overlap or lie CLOSE_BY apart at most, and they name the same one"""
    if a.get('who') and b.get('who') and not set(a['who']) & set(b['who']): return False
    if not a.get('frames') or not b.get('frames'): return True                # (a word that is missing has no frame)
    for x, y in shots:
        one, two = ([f for f in z['frames'] if x <= f <= y] for z in (a, b))
        if one and two and max(min(one), min(two)) - min(max(one), max(two)) <= CLOSE_BY: return True
    return False


def together(A, first, misses, shots):
    """(the answers, the misses that only the first look has) of two looks at one clip: A, the second's, against the first's report. shots: [(first, last)]"""
    bad = lambda answers: {a['fault'] for a in answers if a['grade'] == 'really bad'}; one, two = bad(first['answers']), bad(A); was = {a['fault']: a for a in first['answers']}; apart = {a['fault'] for a in A if a['fault'] in one & two and not same_moment(was[a['fault']], a, shots)}; alone = (one ^ two) | apart; out = []
    for a in A:
        k = a['fault']
        if k in alone:
            mine = k in one; a = dict(a, grade='small', frames=a.get('frames') or was[k].get('frames') or [], note=(f'Two looks call this really bad, and mean different moments or characters: the first, frames {", ".join(map(str, was[k]["frames"]))}' if k in apart else f'Only one of two looks calls this really bad{" (the first)" if mine else " (the second)"}') + f'. {a.get("note") or ""}'.rstrip())
        out.append(a)
    own = {m['fault'] for m in misses}
    return out, [dict(m, severity='small', open=True) for m in first['misses'] if m['fault'] in one - two and m['fault'] not in own and m['open']]


def report(film, gid, n, folder=STUDIO, b=False):
    """(the report written, its path, notes for Alma); Refused with everything that is wrong"""
    try: F = filmpath.film_dir(film, who='judge_report.py')
    except SystemExit as e: raise Refused(2, re.sub(r'^judge_report\.py: ', '', str(e.code)))
    G = scene_id.scene_id_key(gid)
    if not G: raise Refused(2, f'{gid!r} is not a scene id (S3, S3b, S3.1)')
    folders = takes(Film(F).generation_dir(G)); clip = n in folders and clip_of(folders[n])
    if not clip or not os.path.isfile(clip): raise Refused(2, f'{G} has no take {n} with a clip')
    name = stem(folders[n]); here = folder_for(F, name, b); pack = load(os.path.join(here, 'pack.json')); sha1 = filehash.sha1(clip)
    if not pack: raise Refused(2, f'{name} has no pack: run judge_pack.py first')
    if pack['clip_sha1'] != sha1: raise Refused(1, f'the pack shows another clip than {name} has now: run judge_pack.py again, and look again')
    faults, sums, _ = fault_list(folder)
    if pack.get('faults') != sums: raise Refused(1, 'the fault list was changed since the pack was made: run judge_pack.py again, and look again with the list as it is now')
    mine = os.path.join(here, 'answers.json'); A = load(mine)
    if A is None: raise Refused(1, f'{os.path.relpath(mine, F)} is missing, or is no JSON (the answers of a report that is written are kept as answers-r<n>.json)')
    wrong = check(A, faults, pack)
    if wrong: raise Refused(1, '\n  '.join([f'the answers are not whole ({len(wrong)}):'] + wrong))

    label = f'{G} take {n}'; got = {a['fault']: a for a in A['answers']}; rel = lambda p: os.path.relpath(os.path.join(here, p), F); notes = []
    qc = os.path.join(F, 'qc'); past = older(qc, G); r = past[-1][0] + 1 if past else 1; was, count = chain(folders, n), redo_number(folders, n); last = None; newest = n
    for i, p in past:                                           # the last look at this take, or at one it was made again from: no other take's
        old = load(p); shape = isinstance(old, dict)
        if not shape or (isinstance(old.get('answers'), list) and old.get('grade') not in [t[0] for t in TAKE.values()]): notes.append(f'{os.path.basename(p)} wasn\'t written by this tool: it is left as it is, and its faults are not followed'); continue
        if not old.get('grade'): continue                       # (a check from before this judge)
        newest = max(newest, old['take'] if type(old.get('take')) is int else 0)
        if old.get('take') in [n] + was and same_clip(seen_clip(old), clip_of(folders[old['take']])): last = old
    alone, more = [], {}
    if b:
        if not last or last.get('take') != n or last['grade'] != TAKE['really bad'][0] or last.get('look') == 2: raise Refused(1, f'{label} has no first look that calls it really bad: a second one has nothing to be put together with')
        A['answers'], alone = together(A['answers'], last, A.get('misses') or [], [(s['first'], s['last']) for s in pack.get('shots') or []] or [(1, pack['frames'])]); got = {a['fault']: a for a in A['answers']}; more = dict(look=2, first=os.path.relpath(next(p for _, p in reversed(past) if load(p) == last), F))
        if graded(A['answers'])[0] != 'really bad': A['next'] = 'Two looks don\'t agree on what is really bad here, so nothing is made again. You decide.'
    before = [m for m in (last or {}).get('misses') or [] if isinstance(m, dict) and m.get('fault') in faults and isinstance(m.get('id'), str) and 'open' in m]
    misses = ids([dict(fault=m['fault'], part=faults[m['fault']]['part'], severity=got[m['fault']]['grade'], category=PARTS[faults[m['fault']]['part']], sub=faults[m['fault']]['part'],
                       **{s: m[s].strip() for s in SAYS}, open=True, evidence=[dict(path=rel(e['path']), note=str(e.get('note') or '')) for e in m.get('evidence') or []])
                  for m in sorted(A.get('misses') or [], key=lambda m: -GRADES.index(got[m['fault']]['grade']))], before) + alone
    for m in before:
        if m['id'] in {x['id'] for x in misses}: continue
        if m['open'] and got[m['fault']]['grade'] == SKIPPED: m = {**{k: v for k, v in m.items() if k != 'severity'}, 'unchecked': True, 'was': m.get('severity') or m.get('was')}      # no grade: nobody looked
        elif m['open']: m = {**{k: v for k, v in m.items() if k not in ('unchecked', 'was')}, 'open': False, 'fixedIn': label + (', looked at again' if last['take'] == n else '')}
        misses.append(m)
    worst, score = graded(A['answers'], any(m['open'] and m.get('was') == 'really bad' for m in misses))
    if count > 2: notes.append(f'{label} is the redo number {count} in a row, and the judge gets two: the user decides from here')
    if newest > n: notes.append(f'take {newest} was looked at too: the page goes on showing that one')
    path = os.path.join(qc, f'take-{G}-r{r}.json')
    R = dict(stage='take', target=G, label=label, round=r, score=score, take=n, grade=TAKE[worst][0], redo=min(count, 2), faults=sums, model='opus',
             at=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), inputs=[dict(path=os.path.relpath(clip, F), sha1=sha1)],
             answers=[dict(fault=k, name=faults[k]['title'], grade=got[k]['grade'], frames=got[k].get('frames') or [], **({'who': got[k]['who']} if got[k].get('who') else {}), **({'note': str(got[k]['note'])} if got[k].get('note') else {})) for k in faults],
             misses=[dict(id=m['id'], **{k: v for k, v in m.items() if k != 'id'}) for m in misses], next=re.sub(r'^(?!Next:)', 'Next: ', A['next'].strip()), **more)
    write(path, R); os.replace(mine, os.path.join(here, f'answers-r{r}.json'))        # (handed in once)
    return R, os.path.relpath(path, F), notes


def said(R, path, notes=()):
    """what Alma writes on the take's card and in its two findings files"""
    worst = next(k for k, v in TAKE.items() if v[0] == R['grade']); left = [m for m in R['misses'] if m['open']]
    unsure = [m for m in left if m.get('was') == 'really bad']       # (it was why this take was made)
    one = '; '.join([m['title'].rstrip('.') for m in left if m.get('severity') == worst] + [f'not checked this time: {m["title"].rstrip(".")}' for m in unsure]) or 'nothing on the list was seen'
    skipped = [a['name'] for a in R['answers'] if a['grade'] == SKIPPED]
    return [f'{path}: {R["label"]}, look {R["redo"] + 1} of 3: {R["grade"]}, {R["score"]:.1f}',
            f'findings.md: Verdict: {TAKE[worst][1]}: {one}', f'{R["target"]}-findings.json: "verdict": "{"watch" if unsure and worst != "really bad" else TAKE[worst][2]}"'] + \
        [f'  {m.get("severity", "not checked this time")} · {m["where"]} · {m["title"]} ({m["id"]}; {m["part"]})' for m in left] + ([f'not checked: {", ".join(skipped)}'] if skipped else []) + list(notes)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='judge_report.py', description='The report of the judge of a finished Blender take, checked and graded.')
    ap.add_argument('--film'); ap.add_argument('--id'); ap.add_argument('--take', type=int)
    ap.add_argument('--faults', action='store_true', help='check the fault list alone')
    ap.add_argument('--pack', choices=('a', 'b'), default='a', help='b: a second look, by another judge')
    a = ap.parse_args(argv)
    try:
        if a.faults: print('\n'.join([f'{fault_list()[2]}, all whole', *left_behind()])); return 0
        if not a.id or a.take is None: ap.error('--id and --take say which take (or --faults)')
        print('\n'.join(said(*report(a.film, a.id, a.take, b=a.pack == 'b'))))
    except Refused as e:
        print(f'judge_report.py: {e}', file=sys.stderr); return e.code
    return 0


if __name__ == '__main__': sys.exit(main())
