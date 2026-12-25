"""What comes next for a finished Blender take the judge has looked at, and the paperwork of making one again (the app's recipe
recipes/qc-critic.md, "A Blender take"). It reads files, writes two small ones and starts nothing: no render, no judge, no paid job.

    python tools/blender/judge_redo.py next  --film <film> [--id <G>] [--json]     one line a scene: judge, redo, ask or nothing, and why
    python tools/blender/judge_redo.py start --film <film> --id <G> --change "<the one thing that changes>"
    python tools/blender/judge_redo.py hold  --film <film> --id <G> --words "<the user's words>"

next reads the files and gives one step, the same each time it is asked:
    judge     the scene's newest take has no report yet
    redo      it is really bad, and one part of it can be changed for nothing: which one, and why
    ask       the user decides: two redos were made, the fault can't be mended by a new take, it may cost something, or the judge failed twice
    nothing   the take is fine or has small things only, or the user's own work comes first (stops())
start is for the step redo, before anything is changed: it keeps the scene script the take was rendered from beside the take,
<G>-take<N>-scene.py, and writes blender/<G>/<G>-redo.json (which take, which faults, which part, the change). Then the script is
changed, its previz rendered again, and tools/blender/take.py --redo-of <N> makes the take. That run asks ready() here once more,
and puts the record into the new take's folder as <G>-take<N>-redo.json, before it renders.

A redo is counted from those records in the takes' folders (judge_report.py chain()), so no memory of the thread is needed. The judge
gets REDOS of them in a row; a take the user asked for has no record and starts again. hold is the user's "leave it": it holds until
the user asks for a new take.
Exit codes: 0 said or written, 1 refused, 2 no film, no such scene id. Tested by tools/blender/test_judge_redo.py."""
import argparse, contextlib, datetime, fcntl, glob, hashlib, json, os, re, shutil, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE] + [os.path.join(os.path.dirname(HERE), d) for d in ('lib', 'previz')]
import filehash, style as styles, take
from dialogue import Refused
from judge_report import STUDIO, TAKE, chain, fault_list, older
from take import clip_of, here, journal_of, load, now, pinned, stem, takes, write

REDOS = 2                                # in a row
TRIES = 2                                # looks that leave no report, before the user is told
FAILS = 2                                # redos of one take that failed before they were a clip
SAME = 8.0                               # of 255: under it two clips show the same scene (README, Made again after the judge: how it was measured)
ROUND = 6                                # frames on either side of the ones the judge named
ORDER = ('set', 'placing', 'framing', 'movement', 'talking', 'look')      # what is changed first: the later ones depend on it
BAD = TAKE['really bad'][0]
ABOUT = 'A take made again because the judge found it really bad (tools/blender/judge_redo.py).'


# ---- what is there

def pending_of(F, G): return os.path.join(F, 'blender', G, f'{G}-redo.json')
def hold_of(F, G): return os.path.join(F, 'blender', G, f'{G}-hold.json')
def record_of(folder): return os.path.join(folder, stem(folder) + '-redo.json')


def landed(gd):
    """{N: folder} of the scene's takes with a clip"""
    return {n: d for n, d in takes(gd).items() if os.path.isfile(clip_of(d))}


def report_on(F, G, n):
    """the newest report on take n, and its file; (None, None) without one"""
    got = [(R, os.path.relpath(p, F)) for _, p in older(os.path.join(F, 'qc'), G) for R in [load(p)] if isinstance(R, dict) and R.get('take') == n and R.get('grade')]
    return got[-1] if got else (None, None)


def rendering(F, G):
    """whether a run of take.py is at work on the scene (its lock is held)"""
    p = os.path.join(F, 'blender', G, '.take.lock')
    if not os.path.exists(p): return False
    with open(p) as fh:
        try: fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: return True
    return False


def harness():
    """the app's own folder for its records"""
    return os.environ.get('HARNESS_DIR') or os.path.join(os.environ.get('HARNESS_APP') or take.REPO, 'harness')


def about(text, G):
    """whether some words of the app's name this scene"""
    return take.covers(text, G) and G in text


# ---- what went into a take, against what is there now

def pictures(x):
    """{file: sha1} of every background picture in a render's record"""
    if isinstance(x, list): return {k: v for y in x for k, v in pictures(y).items()}
    if not isinstance(x, dict): return {}
    own = {x['picture']: x['sha1']} if isinstance(x.get('picture'), str) and isinstance(x.get('sha1'), str) else {}
    return {**own, **{k: v for y in x.values() for k, v in pictures(y).items()}}


def changed(F, G, n, folder):
    """{what: [the names]} that isn't what take n was rendered from any more: script (the scene's own Python), film, kit, cast, style,
    background, cues, sound. Only what can be told here: a file of another machine is passed over"""
    J = load(journal_of(folder)) or {}; T = load(os.path.join(F, J['beauty'][:-4] + '.json')) if J.get('beauty') else None
    if not T: raise Refused(1, f'{G} take {n} has no record of its render ({stem(folder)}-run.json): nothing can be compared with it')
    out = {}; B = T['beauty']; add = lambda k, name: out.setdefault(k, []).append(name)
    for p, h in (T.get('built_from') or {}).items():
        q = here(F, p) or p; kit = '/previz/kit/' in p
        if kit and not os.path.isfile(q): q = os.path.join(take.TOOLS, 'previz', 'kit', p.split('/previz/kit/')[1])
        if h == 'missing' or q.endswith(('.blend', '.blend.json', '.lock')): continue
        if not os.path.isfile(q):
            if here(F, p): add('script' if p.endswith('.py') else 'film', os.path.basename(p))
            continue
        with open(q, 'rb') as fh: now_ = hashlib.sha256(fh.read()).hexdigest()[:16]
        if now_ != h: add('kit' if kit else 'script' if p.endswith('.py') else 'film', os.path.basename(p))
    pins = pinned(F)
    for t, c in B['cast'].items():
        if pins.get(t) != (c['cid'], c['version']): add('cast', t)
    style = styles.load(None, film=F)
    if B['style'] != {'id': style['id'], 'version': style['version']}: add('style', style['id'])
    for p, h in pictures(B.get('background')).items():
        q = p if os.path.isabs(p) else os.path.join(F, p)
        if not os.path.isfile(q) or filehash.sha1(q) != h: add('background', os.path.basename(p))
    for p, h in (J.get('cues_sha1') or {}).items():
        q = os.path.join(F, p)
        if not os.path.isfile(q) or filehash.sha1(q) != h: add('cues', os.path.basename(p))
    wav = os.path.join(os.path.dirname(os.path.dirname(folder)), 'blender', f'{G}-dialogue.wav')
    if J.get('wav_sha1') and os.path.isfile(wav) and filehash.sha1(wav) != J['wav_sha1']: add('sound', os.path.basename(wav))
    return out


# ---- the user's own work comes first

def stops(F, G, n, folder, at_work=False):
    """why take n isn't made again although it is really bad, or None. at_work: the redo has been started (start), so that the scene
    script is being changed for it. (One more stop only Alma can see: the user has written about the scene since. It is in the recipe)"""
    H = load(hold_of(F, G)) or {}; clip = clip_of(folder); rel = os.path.relpath(clip, F)
    if H.get('take') in [n] + chain(takes(os.path.dirname(os.path.dirname(folder))), n): return f'the user said to leave it ("{H.get("words", "")}")'
    mine = {'cast': 'the cast', 'style': 'the style', 'background': 'the background picture', 'film': 'the film\'s numbers', **({} if at_work else {'script': 'the scene script'})}
    diff = [f'{mine[k]} ({", ".join(sorted(v))})' for k, v in changed(F, G, n, folder).items() if k in mine]
    if diff: return f'{" and ".join(diff)} changed since it was rendered: somebody is working on it'
    said = (load(os.path.join(harness(), 'takes-decided.json')) or {}).get(os.path.basename(os.path.realpath(F))) or {}
    d = next((v.get('d') for k, v in said.items() if isinstance(v, dict) and (k == rel or k.endswith('/' + rel))), None)
    if d: return f'the user decided on it on the New takes page ({ {"used": "used", "later": "kept for later", "rejected": "turned down"}.get(d, d) })'
    return in_cut(F, G, folder, rel)


def in_cut(F, G, folder, rel):
    """why the take in the cut shows the user's hand, or None: its clip is no longer whole and alone, or a step of the user's since it
    landed names the scene"""
    W = load(os.path.join(F, 'cut', 'working.json')) or {}
    clips = [c for t in W.get('tracks') or [] for c in t.get('clips') or [] if str(c.get('src', '')).endswith('/' + rel) or c.get('src') == rel]
    if clips:
        T = load(os.path.join(F, (load(journal_of(folder)) or {})['beauty'][:-4] + '.json')); long_ = T['frames'] / T['fps']; near = 1.5 / T['fps']
        whole = lambda c: abs(c.get('in', 0)) < near and abs(c.get('out', long_) - long_) < near and c.get('speed') in (None, 1, 1.0)
        if not all(whole(c) for c in clips) or len({round(c.get('at', 0), 3) for c in clips}) > 1:
            return 'its clip in the cut was trimmed, split or moved'
    since = take.when((load(journal_of(folder)) or {}).get('landed')) or 0
    for s in (load(os.path.join(F, 'harness', 'cut-history.json')) or {}).get('steps') or []:
        if isinstance(s, dict) and s.get('by') in ('user', 'restore') and (take.when(s.get('at')) or 0) > since and about(str(s.get('words')), G):
            return f'the user changed the scene in the cut ("{str(s["words"])[:80]}")'
    return None


# ---- the one next step

def bad_part(R, faults):
    """(part, [ids], [misses]) of the really bad faults a redo would mend first; part is None when none can be, with the ids that go to
    the user: a fault of the model, or one whose entry says that something is asked about first (it may cost)"""
    bad = [a['fault'] for a in R['answers'] if a['grade'] == 'really bad' and a['fault'] in faults]
    asks = [k for k in bad if faults[k]['part'] not in ORDER or re.search(r'\bask', faults[k]['Redo'].partition(';')[2])]
    if asks: return None, asks, [m for m in R['misses'] if m['open'] and m['fault'] in asks]
    part = min((faults[k]['part'] for k in bad), key=ORDER.index); ks = [k for k in bad if faults[k]['part'] == part]
    return part, ks, [m for m in R['misses'] if m['open'] and m['fault'] in ks]


def told(misses): return '; '.join(f'{m["title"].rstrip(".")} ({m["where"]})' for m in misses)


def step(F, G, gd):
    """{step, take, why, ...} for one scene: from the files alone, and the same however often it is asked"""
    all_, there = takes(gd), landed(gd)
    say = lambda what, n, why, **more: dict(id=G, step=what, take=n, why=why, **more)
    if rendering(F, G): return say('nothing', max(there, default=None), 'a take of it is being rendered')
    if not there: return say('nothing', None, 'it has no finished take yet')
    n = max(there); folder = there[n]; R, path = report_on(F, G, n)
    if not (load(journal_of(folder)) or {}).get('beauty'): return say('nothing', n, 'it was not rendered by take.py: the judge has no part in it')
    if not R:
        tries = (load(os.path.join(F, 'scratch.nosync', 'judge', stem(folder), 'pack.json')) or {}).get('tries', 0)
        if tries >= TRIES: return say('ask', n, f'the judge was started {tries} times and left no report: tell the user')
        return say('judge', n, 'nobody has looked at it yet' + ('' if not tries else ': its pictures were made once, and no report came'))
    if R['grade'] != BAD:
        lost = [m for m in R['misses'] if m['open'] and m.get('was') == 'really bad']
        if lost: return say('ask', n, f'it was made again for a fault this look could not check: {told(lost)}')
        return say('nothing', n, f'the judge calls it {R["grade"]}', report=path)
    faults = fault_list()[0]
    if not any(a['grade'] == 'really bad' and a['fault'] in faults for a in R['answers']): return say('nothing', n, 'what was really bad in it is no fault of the list any more', report=path)
    part, ks, misses = bad_part(R, faults); made = chain(all_, n)
    tried = [f'take {t}: {(load(record_of(all_[t])) or {}).get("change") or "what was changed is not on record"}' for t in [n] + made if os.path.isfile(record_of(all_[t]))]
    if len(made) >= REDOS: return say('ask', n, f'{len(made)} redos were made and it is still really bad: {told(misses)}. Show the user {G} take {made[-1]} and take {n}', tried=tried[::-1], report=path)
    if part is None: return say('ask', n, f'no free new take can mend it: {told(misses)}', report=path)
    P = load(pending_of(F, G)) or {}; at_work = P.get('replaces') == n
    why = stops(F, G, n, folder, at_work)
    if why: return say('nothing', n, f'really bad, but {why}', report=path)
    failed = [d for k, d in all_.items() if k > n and k not in there and (load(record_of(d)) or {}).get('replaces') == n]
    if len(failed) >= FAILS:
        with contextlib.suppress(OSError):
            with open(os.path.join(failed[-1], 'failed.txt'), encoding='utf-8') as fh: why = fh.read().strip()
        return say('ask', n, f'making it again failed {len(failed)} times ({why or "no reason on file"})', report=path)
    if at_work: return say('redo', n, f'started: {P.get("change")}. Change it in the scene script, render its previz again, then take.py --redo-of {n}', part=P.get('part'), faults=P.get('faults'), started=True, report=path)
    return say('redo', n, told(misses), part=part, faults=ks, fix=[m['fix'] for m in misses], tried=tried[::-1], report=path)


def ready(F, G, gd, n):
    """the redo of take n as it was started (start's record). Refused when there is none, when it would be one too many, or when the
    user's work has come first since: take.py asks this before it renders anything"""
    all_ = takes(gd)
    if n not in landed(gd): raise Refused(1, f'{G} has no take {n} with a clip')
    made = chain(all_, n)
    if len(made) >= REDOS: raise Refused(1, f'{G} take {n} is redo number {len(made)} in a row already: the user decides from here')
    newest = max(landed(gd))
    if newest != n: raise Refused(1, f'{G} take {n} is not the newest any more (take {newest} is): it is not made again')
    P = load(pending_of(F, G)) or {}
    if P.get('replaces') != n: raise Refused(1, f'the redo of {G} take {n} was not started: judge_redo.py start keeps its script first')
    why = stops(F, G, n, all_[n], at_work=True)
    if why: raise Refused(1, f'{G} take {n} is not made again: {why}')
    return P


# ---- whether something was changed (take.py --redo-of asks)

def went_in(F, G, n, previz):
    """what goes into the redo that did not go into take n, in words. Refused when it is the same all through, and when the new previz has other
    shots, times or words: the scene keeps its place in the cut"""
    folder = takes(os.path.join(F, 'generations', G))[n]; T = load(os.path.join(F, load(journal_of(folder))['beauty'][:-4] + '.json')); N = load(previz)
    plan = lambda x: (x['fps'], x['frames'], [(str(s['label']), round(s['t0'], 3), round(s['t1'], 3)) for s in x['shot_plan']], [(l['who'], l.get('text'), [round(float(t), 3) for t in l['t']]) for l in x.get('lines') or []])
    if plan(T) != plan(N): raise Refused(1, f'{G}: the previz has other shots, times or words than take {n}: a redo changes one part and keeps those')
    diff = changed(F, G, n, folder)
    if not diff: raise Refused(1, f'{G}: nothing was changed since take {n} (script, characters, style, background, mouth cues, sound and the kit are the same): it would give the same fault again')
    return ', '.join(f'{k} ({", ".join(sorted(v))})' for k, v in diff.items())


def difference(old, new, frames=None):
    """how much two clips of one scene differ where they differ most: both 160 px on the long side, in cells of CELL px, the largest mean change of
    a cell (0 to 255) on any of the frames (counted from 1; None: on all)"""
    import numpy as np
    from judge_pack import CELL, frames_of, probe
    W, H = probe(old)[:2]; w, h = (max(CELL, round(160 * s / max(W, H) / CELL) * CELL) for s in (W, H)); most = 0.0; want = None if frames is None else set(frames)
    for f, (a, b) in enumerate(zip(frames_of(old, (w, h), 'rgb24'), frames_of(new, (w, h), 'rgb24')), 1):
        if want is not None and f not in want: continue
        d = np.abs(a.astype(np.int16) - b).mean(2).reshape(h // CELL, CELL, w // CELL, CELL).mean((1, 3)); most = max(most, float(d.max()))
    return most


def look_shows_it(F, G, n, P, look):
    """the change in the 480p look against take n, in words. Refused when the look is the same picture on the fault's own frames: the change missed
    the fault. (When the fault has a number of its own in the scene file, J5's take_check.py, it is measured on the look's here and must hold)"""
    folder = takes(os.path.join(F, 'generations', G))[n]; R = load(os.path.join(F, P.get('report') or '')) or {}
    frames = sorted({f for a in R.get('answers') or [] if a['fault'] in (P.get('faults') or ()) for f in a['frames']}) or None
    T = load(os.path.join(F, load(journal_of(folder))['beauty'][:-4] + '.json')); at = [round(s['t0'] * T['fps']) + 1 for s in T['shot_plan']] + [T['frames'] + 1]
    # the judge names a few frames of a movement: what lies between them in the same shot counts too, and a little on either side
    for a, b in zip(at, at[1:]) if frames else ():
        mine = [f for f in frames if a <= f < b]
        if mine: frames = sorted(set(frames) | set(range(max(a, mine[0] - ROUND), min(b - 1, mine[-1] + ROUND) + 1)))
    d = difference(clip_of(folder), look, frames)
    if d < SAME:
        raise Refused(1, f'{G}: the 480p look shows take {n} again on the fault\'s frames ({f"{len(frames)} from {frames[0]} to {frames[-1]}" if frames else "all of them"}; the largest difference is {d:.1f} of 255, {SAME:g} is the least that counts): '
                         f'the change missed the fault ({os.path.relpath(look, F)}). Nothing was rendered at 1080p')
    return f'the 480p look differs from take {n} by {d:.0f} of 255 on the fault\'s frames'


# ---- the two small files

def words_of(text): return ' '.join(re.findall(r'\w+', str(text).lower()))


def start(F, G, gd, change):
    """the redo's record, and the old script kept; {the record}, or Refused"""
    S = step(F, G, gd)
    if S['step'] != 'redo': raise Refused(1, f'{G}: no redo now ({S["step"]}): {S["why"]}')
    if S.get('started'): raise Refused(1, f'{G}: a redo of take {S["take"]} is started already: {S["why"]}')
    if not words_of(change): raise Refused(1, '--change says in a few words what will be different')
    all_ = takes(gd); n = S['take']; folder = all_[n]
    for t in [n] + chain(all_, n):
        if words_of((load(record_of(all_[t])) or {}).get('change') or '') == words_of(change): raise Refused(1, f'{G}: that is what was changed for take {t}, and the fault stayed: change something else')
    J = load(journal_of(folder)); script = here(F, J.get('script')) or J.get('script'); kept = os.path.join(folder, stem(folder) + '-scene.py')
    if not script or not os.path.isfile(script): raise Refused(1, f'{G}: the scene script of take {n} is not there ({J.get("script")}): its state can\'t be kept')
    if not os.path.exists(kept): shutil.copyfile(script, kept + '.part'); os.replace(kept + '.part', kept)
    P = dict(about=ABOUT, replaces=n, faults=S['faults'], part=S['part'], change=change.strip(), asked_by='judge', report=S['report'], at=now())
    write(pending_of(F, G), P)
    return P, script, kept


def hold(F, G, gd, words):
    there = landed(gd)
    if not there: raise Refused(1, f'{G} has no finished take to hold')
    if not words.strip(): raise Refused(1, '--words are the user\'s own')
    H = dict(about='The user said to leave this take as it is (tools/blender/judge_redo.py hold): the judge has none made again until the user asks for one.', take=max(there), words=words.strip(), at=now())
    write(hold_of(F, G), H); return H


def scenes(F):
    """the film's scenes on Blender, in film order"""
    out = []
    for d in glob.glob(os.path.join(glob.escape(F), 'generations', 'S*')):
        G = os.path.basename(d)
        if take.scene_id.scene_id_key(G) != G or not os.path.isdir(d): continue
        with contextlib.suppress(Refused): out.append(take.film_and_scene(F, G))
    return sorted(out, key=lambda x: take.scene_id.scene_sort_key(x[1]))


def main(argv=None):
    ap = argparse.ArgumentParser(prog='judge_redo.py', description='What comes next for a judged Blender take; it starts nothing.')
    ap.add_argument('what', choices=('next', 'start', 'hold')); ap.add_argument('--film'); ap.add_argument('--id')
    ap.add_argument('--change', help='start: the one thing that will be different'); ap.add_argument('--words', help='hold: the user\'s words')
    ap.add_argument('--json', action='store_true', help='next: as JSON, a line a scene')
    a = ap.parse_args(argv)
    try:
        if a.what == 'next':
            if a.id: found = [take.film_and_scene(a.film, a.id)]
            else:
                try: found = scenes(take.filmpath.film_dir(a.film, who='judge_redo.py'))
                except SystemExit as e: raise Refused(2, re.sub(r'^judge_redo\.py: ', '', str(e.code)))
            for x in found:
                S = step(*x)
                if a.json: print(json.dumps(S, ensure_ascii=False)); continue
                print(f'{S["id"]}: {S["step"]}' + (f' · take {S["take"]}' if S['take'] else '') + f' · {S["why"]}')
                if S['step'] == 'redo' and not S.get('started'): print(f'  change the {S["part"]}: ' + ' / '.join(S['fix']))
                for t in S.get('tried') or []: print(f'  tried · {t}')
            if not found: print('no scene of this film is on Blender')
            return 0
        if not a.id: raise Refused(2, 'which scene? --id S1')
        x = take.film_and_scene(a.film, a.id)
        if a.what == 'hold': H = hold(*x, a.words or ''); print(f'{x[1]} take {H["take"]} is left as it is until the user asks for a new one')
        else:
            P, script, kept = start(*x, a.change or ''); n = P['replaces']
            print(f'{x[1]}: a redo of take {n} is started ({P["part"]}: {P["change"]}); nothing is rendered yet. Its script is kept: {os.path.relpath(kept, x[0])}\n'
                  f'  1. change {script}: only the {P["part"]}{" (or nothing there, and give take.py --method or --phonetic)" if P["part"] == "talking" else ""}. The words, the shots and their times stay\n  2. render its previz again, when the script changed\n  3. take.py --film {x[0]} --id {x[1]} --redo-of {n}')
        return 0
    except (Refused, styles.StyleError) as e:
        print(f'judge_redo.py: {e}', file=sys.stderr); return getattr(e, 'code', 1)


if __name__ == '__main__': sys.exit(main())
