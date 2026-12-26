"""What comes next for a finished Blender take the judge has looked at, and the paperwork of making one again (the app's recipe
recipes/qc-critic.md, "A Blender take"). It reads files, writes two small ones and starts nothing: no render, no judge, no paid job.

    python tools/blender/judge_redo.py next  --film <film> [--id <G>] [--json]     one line a scene: judge, redo, ask or nothing, and why
    python tools/blender/judge_redo.py start --film <film> --id <G> --change "<the one thing that changes>"
    python tools/blender/judge_redo.py changed --film <film> --id <G>      right after the scene script was changed for the redo
    python tools/blender/judge_redo.py hold  --film <film> --id <G> --words "<the user's words>"

    python tools/blender/judge_redo.py switch --film <film>      whether the judge's own redos are on for this film, and what it takes

THE SWITCH. The judge makes a redo by itself only when both hold, and they are read from the files each time:
    1. the film's brief.md has the user's standing word, exactly so: - Judge redos: on · <the film's folder> · "<their words>" · <the date>.
       Written there on their word only. Any other line about judge redos means off (standing());
    2. the judge has earned it on real takes (judge_word.py trust()): of the last ten takes the user said something about, nine agreed and none was
       a false alarm, nor any of the last five it called really bad. Two false alarms among the last ten take it away again, and the ten are counted anew. While a
       word of the user's is lost or can't be read, it is off.
Off, nothing here starts or lets through a redo: next says propose, and a new take is the user's (take.py --user-asked).

TWO HAVE TO AGREE. Also when it is on, one look is never enough: a redo needs, for the same fault, a number of the take's own (take_check.py) past its
limit on the judge's frames for the one it named, or a second look at the same moment by another judge, who isn't told of the first (judge_pack.py --pack b).

next reads the files and gives one step, the same each time it is asked:
    judge     the scene's newest take has no report yet
    propose   it is really bad and the switch is off: say it, with the one change, and wait for the user's word
    second look      it is on, and no number confirms the fault: another judge looks before anything is made again
    redo      it is really bad, two agree, and one part of it can be changed for nothing: which one, and why
    ask       the user decides: two redos were made, two changes missed the fault, the fault can't be mended by a new take, it may cost something,
              the judge or the render failed twice, or the scene's records don't read
    nothing   the take is fine or has small things only, the judge is at it, or the user's own work comes first (stops())
start is for the step redo, before anything is changed: it keeps the scene script the take was rendered from beside the take,
<G>-take<N>-scene.py, and writes blender/<G>/<G>-redo.json (which take, which faults, which part, the change). Then the script is
changed, changed writes down what it is now (an edit after that is somebody else's, and stops the redo), its previz is rendered again, and
tools/blender/take.py --redo-of <N> makes the take. That run asks ready() here once more, and puts the record into the new take's folder
as <G>-take<N>-redo.json, before it renders. When its 480p look shows that the change missed the fault, that is counted in
blender/<G>/<G>-redo.json; start with other words then says what is tried instead.

A redo is counted from those records in the takes' folders (judge_report.py redo_number()), so no memory of the thread is needed. The judge
gets REDOS of them in a row; only a take made with take.py --user-asked starts again. hold is the user's "leave it": it holds until
the user asks for a new take.
Exit codes: 0 said or written, 1 refused, 2 no film, no such scene id. Tested by tools/blender/test_judge_redo.py."""
import argparse, contextlib, datetime, fcntl, glob, hashlib, json, os, re, shutil, sys, time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE] + [os.path.join(os.path.dirname(HERE), d) for d in ('lib', 'previz')]
import filehash, judge_word, style as styles, take
from dialogue import Refused
from judge_report import STUDIO, TAKE, chain, fault_list, finished, folder_for, older, redo_number, redo_of, same_clip, seen_clip
from take import clip_of, here, journal_of, load, now, pinned, stem, takes, write

REDOS = 2                                # in a row
TRIES = 2                                # looks that leave no report, before the user is told
FAILS = 2                                # redos of one take that failed before they were a clip
LOOKS = 2                                # changes for one take that its 480p look showed to miss the fault
AT_IT = 15 * 60                          # s: a judge whose pictures are younger than this may still be looking
SAME = 8.0                               # of 255: under it two clips show the same scene (README, Made again after the judge: how it was measured)
ROUND = 6                                # frames on either side of the ones the judge named
ORDER = ('set', 'placing', 'framing', 'movement', 'talking', 'look')      # what is changed first: the later ones depend on it
BAD = TAKE['really bad'][0]
SWITCH = re.compile(r'- Judge redos: on · (?P<film>.+) · ["“](?P<words>[^"“”]+)["”] · (?P<day>\d{4}-\d\d-\d\d)')      # the user's standing word, a line of brief.md
MENTION = re.compile(r'judge\W{0,3}redos', re.I)
ASKED = 'If the user asked for this take, run it again with --user-asked'      # (theirs is never refused for the judge's count)
ABOUT = 'A take made again because the judge found it really bad (tools/blender/judge_redo.py).'


# ---- what is there

def pending_of(F, G): return os.path.join(F, 'blender', G, f'{G}-redo.json')
def hold_of(F, G): return os.path.join(F, 'blender', G, f'{G}-hold.json')


def started(F, G, n):
    """the record of the redo that was started for take n, {} without one"""
    P = load(pending_of(F, G)); return P if isinstance(P, dict) and P.get('replaces') == n else {}


def done(gd):
    """{N: folder} of the scene's takes that didn't fail, also one whose clip was deleted since"""
    return {n: d for n, d in takes(gd).items() if finished(d)}


def report_on(F, G, n):
    """the newest report on take n's own clip, and its file; (None, None) without one. Refused when a newer one can't be read: it may be this take's"""
    clip = clip_of(takes(os.path.join(F, 'generations', G))[n])
    for _, p in reversed(older(os.path.join(F, 'qc'), G)):
        R = load(p); rel = os.path.relpath(p, F)
        if not isinstance(R, dict) or (R.get('grade') and not all(isinstance(R.get(k), list) for k in ('answers', 'misses'))): raise Refused(1, f'the report {rel} can\'t be read: look at the file, or have the take judged again')
        if R.get('take') == n and R.get('grade') and same_clip(seen_clip(R), clip): return R, rel
    return None, None


def first_look(F, G, n):
    """the one look that calls take n really bad, which a second may be put beside; None when there is none, or both were made"""
    R = report_on(F, G, n)[0]
    return R if R and R['grade'] == BAD and R.get('look') != 2 else None


def standing(F):
    """(whether the film's brief.md has the user's standing word, what is wrong with it): the exact line, with the film's own name, outside a comment or a code
    block. Any other line that speaks of judge redos means off: 'off', 'on hold', 'on?', or a copied film's"""
    with open(os.path.join(F, 'brief.md'), encoding='utf-8') as fh: text = fh.read()
    name = judge_word.name_of(F); live = re.sub(r'<!--.*?(?:-->|\Z)|^(```|~~~).*?(?:^\1|\Z)', '', text, flags=re.S | re.M); want = f'- Judge redos: on · {name} · "<their words>" · <the date, as {now()[:10]}>'
    def exact(l):
        m = SWITCH.fullmatch(l.rstrip())
        with contextlib.suppress(ValueError): return bool(m and m['film'] == name and m['words'].strip() and datetime.date.fromisoformat(m['day']))
        return False
    said = [l for l in text.splitlines() if MENTION.search(l)]; odd = next((l for l in said if not exact(l)), None)
    if odd is not None: return False, f'the film\'s brief.md says "{odd.strip()[:80]}", and anything but the exact line means off ({want})'
    return any(map(exact, live.splitlines())), f'the film\'s brief.md doesn\'t have the user\'s standing word ({want})'


def switch(F):
    """(whether the judge makes redos by itself in this film, why not or how it stands)"""
    word, why = standing(F); root = os.path.dirname(os.path.realpath(F)); lost = judge_word.trouble(root); takes_ = judge_word.real(root)
    more = f'. It missed a fault in {judge_word.missed(takes_)} of the last {judge_word.TEN}: ask the user once whether to go on' if judge_word.missed(takes_) >= judge_word.TWO else ''
    return word and not lost and judge_word.trust(takes_)[0], ('' if word else why + '; ') + (f'the count of the user\'s words isn\'t whole: {"; ".join(lost)}' if lost else judge_word.trusted(takes_) + more)


def spared(F, G, t, folder, bad):
    """what the user said when they called a really bad fault of take t fine or small, in words; None when they didn't. bad: the faults the newest look calls so"""
    there = judge_word.listed()[0]; clip = clip_of(folder)
    mine = [there.get(filehash.sha1(clip))] if os.path.isfile(clip) else [W for W in there.values() if (W.get('film'), W.get('scene'), W.get('take')) == (judge_word.name_of(F), G, t)]
    for W in filter(None, mine):
        for f in W['faults']:
            if f['user'] != 'really bad' and (f['judge'] == 'really bad' or f['fault'] in bad): return f'the user calls {f["fault"]} {f["user"]} in take {t} ("{W["words"][-1]["words"]}")'
    return None


def confirmed(F, folder, R):
    """{fault: by what} of the really bad ones that a second has confirmed: a number of the take's own that settles the fault and is past its limit on the
    frames the judge named (a few on either side), for the one the judge named; or the second look. Where the judge named nobody, a number counts only when the
    take's numbers speak of one character alone. A number that is a fault of the tools speaks for no entry, so it never does"""
    bad = [a for a in R['answers'] if a['grade'] == 'really bad']
    if R.get('look') == 2: return {a['fault']: 'a second look' for a in bad}
    N = load(os.path.join(folder, stem(folder) + '-numbers.json')) or {}
    if not same_clip(N.get('clip_sha1'), clip_of(folder)): return {}
    owner = lambda who: str(who).split(' and ')[0].replace('_', ' ').upper(); all_ = {owner(x['who']) for x in N.get('numbers') or []} - {'EVERYBODY'}       # (whose hand it is, before whose body)
    near = lambda fs: {g for f in fs for g in range(f - ROUND, f + ROUND + 1)} or None; out = {}
    for a in bad:
        whose = {str(w).replace('_', ' ').upper() for w in a.get('who') or []} or (all_ if len(all_) < 2 else set())
        got = next(((k, v) for k, v in past(N, [a['fault']], near(a['frames']))[0].items() if owner(k[1]) in whose | {'EVERYBODY'}), None)
        if got: (name, who), (v, f, lim) = got; out[a['fault']] = f'the number {name} of {who}, {v:g} at frame {f} (limit {lim:g})'
    return out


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


def scripts(F, folder):
    """{file: sha1} of the scene's own Python as it is now, of the files a take was rendered from; '' for one that went"""
    J = load(journal_of(folder)); T = load(os.path.join(F, J['beauty'][:-4] + '.json'))
    own = {q for p in (J.get('script'), *(T.get('built_from') or {})) if str(p).endswith('.py') for q in [here(F, p)] if q}
    return {os.path.relpath(q, F): filehash.sha1(q) if os.path.isfile(q) else '' for q in sorted(own)}


def recordings(F, G, folder):
    """{the line's id: sha1} of the recordings a take was rendered with. A take from before they were written down: those of the scene's track,
    while that is still the take's; else None, and nothing can be said"""
    J = load(journal_of(folder)); track = os.path.join(os.path.dirname(os.path.dirname(folder)), 'blender', f'{G}-dialogue')
    if 'recordings' in J: return J['recordings']
    if not os.path.isfile(track + '.wav') or filehash.sha1(track + '.wav') != J.get('wav_sha1'): return None
    return {l['id']: l['sha1'] for l in (load(track + '.json') or {}).get('lines') or []}


def spoken_again(F, was):
    """the ids of the lines whose recording isn't the one it was"""
    lines = load(os.path.join(F, 'audio', 'lines.json')) or []; now_ = {l.get('id'): os.path.join(F, l.get('file') or '') for l in (lines if isinstance(lines, list) else []) if isinstance(l, dict)}
    return [k for k, h in was.items() if k not in now_ or not os.path.isfile(now_[k]) or filehash.sha1(now_[k]) != h]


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

def stops(F, G, n, folder, P=None):
    """why take n isn't made again although it is really bad, or None. P: its redo's record when that has been started, so that the scene
    script is being changed for it. (One more stop only Alma can see: the user has written about the scene since. It is in the recipe)"""
    H = load(hold_of(F, G)) or {}; all_ = takes(os.path.dirname(os.path.dirname(folder))); line = [n] + chain(all_, n)
    try: R = report_on(F, G, n)[0] or {}
    except Refused: R = {}
    bad = {a['fault'] for a in R.get('answers') or [] if a['grade'] == 'really bad'}
    for t in line:
        fine = spared(F, G, t, all_[t], bad)
        if fine: return fine
    if H.get('take') in line: return f'the user said to leave it ("{H.get("words", "")}")'
    if not os.path.isfile(clip_of(folder)): return 'its clip was deleted'
    mine = {'cast': 'the cast', 'style': 'the style', 'background': 'the background picture', 'film': 'the film\'s numbers', **({} if P else {'script': 'the scene script'})}
    diff = [f'{mine[k]} ({", ".join(sorted(v))})' for k, v in changed(F, G, n, folder).items() if k in mine]
    if diff: return f'{" and ".join(diff)} changed since it was rendered: somebody is working on it'
    own = (P or {}).get('scripts'); now_ = scripts(F, folder)
    if own is not None and own != now_:
        names = ', '.join(os.path.basename(p) for p in sorted({*own, *now_}) if own.get(p) != now_.get(p))
        return f'the scene script ({names}) was changed again after the redo\'s own change was written down: somebody is working on it (if that was the redo\'s own change too: judge_redo.py changed)'
    again = spoken_again(F, (P or {}).get('recordings') or recordings(F, G, folder) or {})
    if again: return f'a line was recorded again since it was rendered ({", ".join(again)}): somebody is working on it'
    said = (load(os.path.join(harness(), 'takes-decided.json')) or {}).get(os.path.basename(os.path.realpath(F))) or {}
    for t in line:                         # (the takes it was made again from too: the user may have gone back to one while this was rendered)
        rel = os.path.relpath(clip_of(all_[t]), F); it = 'it' if t == n else f'take {t}, which it was made from,'
        d = next((v.get('d') for k, v in said.items() if isinstance(v, dict) and (k == rel or k.endswith('/' + rel))), None)
        if d: return f'the user decided on {it} on the New takes page ({ {"used": "used", "later": "kept for later", "rejected": "turned down"}.get(d, d) })'
        later = [os.path.relpath(clip_of(all_[x]), F) for x in line[:line.index(t)]]      # (one of them in its place is a swap, not a take thrown out)
        why = in_cut(F, G, t, all_[t], rel, later)
        if why: return why
    return None


def in_cut(F, G, n, folder, rel, later=()):
    """why take n in the cut shows the user's hand, or None: it was put in and is there no more, its clip is no longer as it was put in, or
    a step of the user's since it landed names the scene"""
    J = load(journal_of(folder)) or {}; W = load(os.path.join(F, 'cut', 'working.json')) or {}; its = f'{G} take {n}'
    of = lambda rel: [c for t in W.get('tracks') or [] for c in t.get('clips') or [] if str(c.get('src', '')).endswith('/' + rel) or c.get('src') == rel]; clips = of(rel)
    steps = [s for s in (load(os.path.join(F, 'harness', 'cut-history.json')) or {}).get('steps') or [] if isinstance(s, dict)]
    if clips:
        T = load(os.path.join(F, str(J.get('beauty'))[:-4] + '.json')) or {}; fps = T.get('fps') or 24; near = 1.5 / fps
        whole = lambda c: abs(c.get('in', 0)) < near and ('frames' not in T or abs(c.get('out', 0) - T['frames'] / fps) < near) and c.get('speed') in (None, 1, 1.0) and not c.get('flip')
        if not all(whole(c) for c in clips) or len({round(c.get('at', 0), 3) for c in clips}) > 1:
            return f'the clip of {its} in the cut was trimmed, split, mirrored or moved'
    elif not any(map(of, later)):          # (an undo writes no step of its own, and a clip deleted with its sound is not named: what was put in and isn't there was taken out)
        drops = [load(p) for p in glob.glob(os.path.join(glob.escape(F), 'cut', 'alma', '*.json')) if not p.endswith('.answer.json') and (load(p[:-5] + '.answer.json') or {}).get('taken')]
        named = re.compile(rf'(?<![\w.-]){re.escape(G)}\W+take {n}(?!\d)')
        if any(named.search(str(w)) for w in [s.get('words') for s in steps] + [(d or {}).get('note') for d in drops]): return f'{its} was in the cut and was taken out of it'
    since = take.when(J.get('landed')) or 0
    for s in steps:
        if s.get('by') in ('user', 'restore') and (take.when(s.get('at')) or 0) > since and about(str(s.get('words')), G):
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


def enough(all_, n, P):
    """why the judge has no try left at take n, so that the user decides; None while it has one. P: the scene's redo record"""
    k = redo_number(all_, n); mine = P.get('replaces') == n; missed = P.get('missed') or [] if mine else []
    if k >= REDOS: return f'{k} redos were made and it is still really bad'
    if mine and P.get('take'): return f'take {P["take"]} was made from it, and is gone'       # (n is the newest there is)
    if len(missed) >= LOOKS: return f'{len(missed)} changes were tried, and each left the fault as it was ({"; ".join(missed)})'
    failed = [d for t, d in sorted(all_.items()) if t > n and not finished(d) and redo_of(d).get('replaces') == n]
    if len(failed) < FAILS: return None
    why = ''
    with contextlib.suppress(OSError):
        with open(os.path.join(failed[-1], 'failed.txt'), encoding='utf-8') as fh: why = fh.read().strip()
    return f'making it again failed {len(failed)} times ({why or "no reason on file"})'


def step(F, G, gd):
    """{step, take, why, ...} for one scene: from the files alone, and the same however often it is asked"""
    all_, there = takes(gd), done(gd)
    say = lambda what, n, why, **more: dict(id=G, step=what, take=n, why=why, **more)
    if rendering(F, G): return say('nothing', max(there, default=None), 'a take of it is being rendered')
    if not there: return say('nothing', None, 'it has no finished take yet')
    n = max(there); folder = there[n]; R, path = report_on(F, G, n)
    if not (load(journal_of(folder)) or {}).get('beauty'): return say('nothing', n, 'it was not rendered by take.py: the judge has no part in it')
    if not R:
        if not os.path.isfile(clip_of(folder)): return say('nothing', n, 'its clip was deleted before the judge looked at it')
        pack = os.path.join(F, 'scratch.nosync', 'judge', stem(folder), 'pack.json'); K = load(pack) or {}; tries = K.get('tries', 0) if same_clip(K.get('clip_sha1'), clip_of(folder)) else 0
        if tries and time.time() - os.stat(pack).st_mtime < AT_IT: return say('nothing', n, 'it is being looked at')
        if tries >= TRIES: return say('ask', n, f'the judge was started {tries} times and left no report: tell the user')
        return say('judge', n, 'nobody has looked at it yet' + ('' if not tries else ': its pictures were made once, and no report came'))
    if R['grade'] != BAD:
        lost = [m for m in R['misses'] if m['open'] and m.get('was') == 'really bad']
        if lost: return say('ask', n, f'it was made again for a fault this look could not check: {told(lost)}')
        return say('nothing', n, f'the judge calls it {R["grade"]}', report=path)
    faults = fault_list()[0]
    if not any(a['grade'] == 'really bad' and a['fault'] in faults for a in R['answers']): return say('nothing', n, 'what was really bad in it is no fault of the list any more', report=path)
    part, ks, misses = bad_part(R, faults); made = chain(all_, n); P = started(F, G, n)
    tried = [f'take {t}: {redo_of(all_[t]).get("change") or "what was changed is not on record"}' for t in [n] + made if redo_of(all_[t])][::-1] + [f'a 480p look: {x}' for x in P.get('missed') or []]
    over = enough(all_, n, P)
    if over and redo_number(all_, n) >= REDOS: return say('ask', n, f'{over}: {told(misses)}. Show the user {f"{G} take {made[-1]} and " if made else ""}take {n}', tried=tried, report=path)
    if part is None: return say('ask', n, f'no free new take can mend it: {told(misses)}', report=path)
    why = stops(F, G, n, folder, P)
    if why: return say('nothing', n, f'really bad, but {why}', report=path)
    if over: return say('ask', n, over, tried=tried, report=path)
    on, off = switch(F)
    if not on: return say('propose', n, told(misses), part=part, faults=ks, fix=[m['fix'] for m in misses], switch=off, tried=tried, report=path)
    if P: return say('redo', n, f'started: {P.get("change")}. ' + ('The 480p look showed that this misses the fault: start again with what is tried instead' if P.get('change') in (P.get('missed') or [])
                     else f'Change it in the scene script, then judge_redo.py changed, render its previz again, then take.py --redo-of {n}'), part=P.get('part'), faults=P.get('faults'), started=True, tried=tried, report=path)
    sure = confirmed(F, folder, R)
    if not sure:
        pack = os.path.join(folder_for(F, stem(folder), True), 'pack.json'); K = load(pack) or {}; tries = K.get('tries', 0) if same_clip(K.get('clip_sha1'), clip_of(folder)) else 0
        if tries and time.time() - os.stat(pack).st_mtime < AT_IT: return say('nothing', n, 'it is being looked at a second time')
        if tries >= TRIES: return say('ask', n, f'the second judge was started {tries} times and left no report: {told(misses)}', report=path)
        return say('second look', n, f'one look calls it really bad and no number confirms it: {told(misses)}', faults=ks, report=path)
    part, ks, misses = bad_part(dict(R, answers=[a for a in R['answers'] if a['fault'] in sure]), faults)
    return say('redo', n, told(misses), part=part, faults=ks, confirmed={k: sure[k] for k in ks}, fix=[m['fix'] for m in misses], tried=tried, report=path, **({'asks': off} if 'ask the user once' in off else {}))


def step_or_ask(F, G, gd):
    """step(), and for a scene whose records don't read the user is asked: one broken scene never hides the others"""
    try: return step(F, G, gd)
    except Refused as e: why = str(e)
    except Exception as e: why = f'its records can\'t be read ({type(e).__name__}: {e})'
    return dict(id=G, step='ask', take=None, why=why)


def ready(F, G, gd, n):
    """the redo of take n as it was started (start's record), with its number in a row. Refused when there is none, when the judge has no try
    left, or when the user's work has come first since: take.py asks this before it renders anything, and again after the look"""
    all_ = takes(gd); there = done(gd); no = lambda why: Refused(1, f'{why}. {ASKED}')
    if n not in there: raise no(f'{G} has no take {n} with a clip')
    if max(there) != n: raise no(f'{G} take {n} is not the newest any more (take {max(there)} is): it is not made again')
    on, off = switch(F)
    if not on: raise no(f'the judge makes no redo of {G} take {n} by itself: {off}')
    P = started(F, G, n); over = enough(all_, n, P)
    if over: raise no(f'{G} take {n} is not made again: {over}. The user decides from here')
    if not P: raise no(f'the redo of {G} take {n} was not started: judge_redo.py start keeps its script first')
    why = stops(F, G, n, all_[n], P)
    if why: raise no(f'{G} take {n} is not made again: {why}')
    if P.get('change') in (P.get('missed') or []): raise no(f'{G}: the 480p look showed that this misses the fault ({P["change"]}): judge_redo.py start says what is tried instead')
    other = changed(F, G, n, all_[n]).get('script')
    if other and 'scripts' not in P:
        raise no(f'{G}: the scene script ({", ".join(other)}) isn\'t what take {n} was rendered from, and nobody said that this is the redo\'s own change. If it is: judge_redo.py changed --id {G}. If the user changed it, their work comes first')
    return dict(P, number=redo_number(all_, n) + 1)


def follows(F, G, gd):
    """the record of a take nobody called a redo, when it goes on from one the judge found really bad: a redo of that take was started, or
    it is what the newest take is, by the judge or by its own record while nobody has looked. None: a take like any other"""
    there = done(gd)
    if not there: return None
    n = max(there); all_ = takes(gd); P = started(F, G, n)
    try: R = report_on(F, G, n)[0]
    except Refused: R = None
    k = max(redo_number(all_, n), P.get('number', 0) if P.get('take') else 0)          # (a redo of it that landed, and is gone)
    if not P and (R['grade'] != BAD if R else not k): return None
    return dict(P or dict(about=ABOUT, replaces=n, change='', asked_by='nobody said', at=now()), number=k + 1)


def came(F, G, n, redo):
    """the redo landed as take n: said in the scene's record too, which stays when the take's folder goes"""
    P = started(F, G, redo['replaces'])
    if P: write(pending_of(F, G), dict(P, take=n))


# ---- whether something was changed (take.py --redo-of asks)

def went_in(F, G, n, previz):
    """what goes into the redo that did not go into take n, in words. Refused when it is the same all through, and when the new previz has other
    shots, times or words: the scene keeps its place in the cut"""
    folder = takes(os.path.join(F, 'generations', G))[n]; T = load(os.path.join(F, load(journal_of(folder))['beauty'][:-4] + '.json')); N = load(previz)
    plan = lambda x: (x['fps'], x['frames'], [(str(s['label']), round(s['t0'], 3), round(s['t1'], 3)) for s in x['shot_plan']], [(l['who'], l.get('text'), [round(float(t), 3) for t in l['t']]) for l in x.get('lines') or []])
    if plan(T) != plan(N): raise Refused(1, f'{G}: the previz has other shots, times or words than take {n}: a redo changes one part and keeps those')
    diff = {k: v for k, v in changed(F, G, n, folder).items() if k != 'sound'}      # (a line recorded again is the user's work, stops(); no redo makes one)
    if not diff: raise Refused(1, f'{G}: nothing was changed since take {n} (script, characters, style, background, mouth cues and the kit are the same): it would give the same fault again')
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


def past(numbers, faults, frames=None):
    """({(name, who): (the worst value, its frame, the limit)} of what is past its limit on one of the frames (None: on any), the same elsewhere), of the
    faults that a number settles. A value that speaks for a whole stretch counts on every frame of it"""
    settled = {k for k, e in fault_list()[0].items() if e['Settled by'].startswith('number')} & set(faults); here_, other = {}, {}
    for x in (numbers or {}).get('numbers') or []:
        for (a, b), v in zip(x['frames'], x.get('values') or [x['value']] * len(x['frames'])) if not x['ok'] and x['fault'] in settled else ():
            on = [(v, next((f for f in range(a, b + 1) if frames is None or f in frames), a))] if not isinstance(v, list) else [(y, f) for f, y in enumerate(v, a) if y > x['limit']]
            for y, f in on:
                into = here_ if frames is None or f in frames else other; k = x['name'], x['who']
                if y > into.get(k, (0,))[0]: into[k] = (y, f, x['limit'])
    return here_, other


def not_mended(old, new, faults, frames):
    """what the look's numbers (new) say against a redo, in words: a number that settles the fault is still past its limit on the judge's frames, or got
    worse on the others than in take N (old), by more than a tenth"""
    (there, elsewhere), was = past(new, faults, frames), past(old, faults, frames)[1]
    worse = {k: v for k, v in elsewhere.items() if v[0] > 1.1 * was.get(k, (v[2],))[0]}
    return [f'{name} of {who} is {v:g} at frame {f} (limit {lim:g}){more}' for got, more in ((there, ''), (worse, ', and was better there')) for (name, who), (v, f, lim) in got.items()]


def look_shows_it(F, G, n, P, look, count=lambda F, G, look: None):
    """the change in the 480p look against take n, in words. Refused when the change missed the fault: the look is the same picture on the fault's own
    frames, or a number that settles the fault and was past its limit in take n still is on them, or got worse elsewhere (count: take.look_count(), asked
    only then). A number that is past its limit somewhere else, as in take n, was not what the judge asked for"""
    folder = takes(os.path.join(F, 'generations', G))[n]; R = load(os.path.join(F, P.get('report') or '')) or {}
    frames = sorted({f for a in R.get('answers') or [] if a['fault'] in (P.get('faults') or ()) for f in a['frames']}) or None
    T = load(os.path.join(F, load(journal_of(folder))['beauty'][:-4] + '.json')); at = [round(s['t0'] * T['fps']) + 1 for s in T['shot_plan']] + [T['frames'] + 1]
    # the judge names a few frames of a movement: what lies between them in the same shot counts too, and a little on either side
    for a, b in zip(at, at[1:]) if frames else ():
        mine = [f for f in frames if a <= f < b]
        if mine: frames = sorted(set(frames) | set(range(max(a, mine[0] - ROUND), min(b - 1, mine[-1] + ROUND) + 1)))
    d = difference(clip_of(folder), look, frames)
    old = load(os.path.join(folder, stem(folder) + '-numbers.json')); got = count(F, G, look) if d >= SAME and past(old, P.get('faults') or ())[0] else None
    still = not_mended(old, got, P.get('faults') or (), frames)
    if d < SAME or still:
        look_was = os.path.join(F, 'blender', G, f'{G}-look-missed.mp4'); os.replace(look, look_was)         # (one file, however often)
        S = started(F, G, n); write(pending_of(F, G), dict(S, missed=[*(S.get('missed') or []), P.get('change')]))
        why = f'the 480p look shows take {n} again on the fault\'s frames ({f"{len(frames)} from {frames[0]} to {frames[-1]}" if frames else "all of them"}; the largest difference is {d:.1f} of 255, {SAME:g} is the least that counts)' if d < SAME \
            else 'the picture changed, but by the numbers of the 480p look ' + '; '.join(still)
        raise Refused(1, f'{G}: {why}: the change missed the fault ({os.path.relpath(look_was, F)}). Nothing was rendered at 1080p')
    return f'the 480p look differs from take {n} by {d:.0f} of 255 on the fault\'s frames' + (', and its numbers hold there' if got else '')


# ---- the two small files

def words_of(text): return ' '.join(re.findall(r'\w+', str(text).lower()))


def start(F, G, gd, change):
    """(the redo's record, the scene script, the old script kept), or Refused. When a look showed that the change misses the fault, the record
    goes on with what is tried instead"""
    S = step(F, G, gd)
    if S['step'] != 'redo': raise Refused(1, f'{G}: no redo now ({S["step"]}): {S["why"]}. If the user asked for a new take, it is made with take.py --user-asked, without start')
    all_ = takes(gd); n = S['take']; folder = all_[n]; P = started(F, G, n); missed = P.get('missed') or []
    if P and P['change'] not in missed: raise Refused(1, f'{G}: a redo of take {n} is started already: {S["why"]}')
    if not words_of(change): raise Refused(1, '--change says in a few words what will be different')
    for what, was in [(f'take {t}', redo_of(all_[t]).get('change')) for t in [n] + chain(all_, n)] + [('a 480p look', x) for x in missed]:
        if words_of(was or '') == words_of(change): raise Refused(1, f'{G}: that is what was changed for {what}, and the fault stayed: change something else')
    J = load(journal_of(folder)); script = here(F, J.get('script')) or J.get('script'); kept = os.path.join(folder, stem(folder) + '-scene.py')
    if not script or not os.path.isfile(script): raise Refused(1, f'{G}: the scene script of take {n} is not there ({J.get("script")}): its state can\'t be kept')
    if not os.path.exists(kept): shutil.copyfile(script, kept + '.part'); os.replace(kept + '.part', kept)
    P = dict(P, change=change.strip(), at=now()) if P else dict(about=ABOUT, replaces=n, number=redo_number(all_, n) + 1, faults=S['faults'], part=S['part'], change=change.strip(), asked_by='judge', confirmed=S['confirmed'],
                                                                report=S['report'], at=now(), recordings=recordings(F, G, folder))
    write(pending_of(F, G), P)
    return P, script, kept


def own_change(F, G, gd):
    """the scene script as it is now is the redo's own change: written down, so that an edit after it is seen as somebody else's. Its files"""
    n = max(done(gd), default=0); P = started(F, G, n)
    if not P: raise Refused(1, f'{G}: no redo is started: judge_redo.py start comes before the change')
    diff = changed(F, G, n, takes(gd)[n]).get('script')
    if not diff: raise Refused(1, f'{G}: the scene script is still what take {n} was rendered from: nothing to write down')
    write(pending_of(F, G), dict(P, scripts=scripts(F, takes(gd)[n]))); return diff


def hold(F, G, gd, words):
    there = done(gd)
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
    ap.add_argument('what', choices=('next', 'start', 'changed', 'hold', 'switch')); ap.add_argument('--film'); ap.add_argument('--id')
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
                S = step_or_ask(*x)
                if a.json: print(json.dumps(S, ensure_ascii=False)); continue
                print(f'{S["id"]}: {S["step"]}' + (f' · take {S["take"]}' if S['take'] else '') + f' · {S["why"]}')
                if S['step'] in ('redo', 'propose') and not S.get('started'): print(f'  change the {S["part"]}: ' + ' / '.join(S['fix']))
                if S.get('confirmed'): print('  two agree: ' + '; '.join(f'{k}, {by}' for k, by in S['confirmed'].items()))
                if S.get('asks'): print(f'  {S["asks"]}')
                if S['step'] == 'propose': print(f'  its own redos are off: {S["switch"]}')
                for t in S.get('tried') or []: print(f'  tried · {t}')
            if not found: print('no scene of this film is on Blender')
            return 0
        if a.what == 'switch':
            try: on, why = switch(take.filmpath.film_dir(a.film, who='judge_redo.py'))
            except SystemExit as e: raise Refused(2, re.sub(r'^judge_redo\.py: ', '', str(e.code)))
            print(f'the judge\'s own redos are {"on" if on else "off"}: {why}'); return 0
        if not a.id: raise Refused(2, 'which scene? --id S1')
        x = take.film_and_scene(a.film, a.id)
        if a.what == 'changed': print(f'{x[1]}: written down as the redo\'s own change: {", ".join(own_change(*x))}. An edit after this stops it. Now its previz, then take.py')
        elif a.what == 'hold': H = hold(*x, a.words or ''); print(f'{x[1]} take {H["take"]} is left as it is until the user asks for a new one')
        else:
            P, script, kept = start(*x, a.change or ''); n = P['replaces']; flags = ' '.join((load(journal_of(takes(x[2])[n])) or {}).get('flags') or [])
            print(f'{x[1]}: a redo of take {n} is started ({P["part"]}: {P["change"]}); nothing is rendered yet. Its script is kept: {os.path.relpath(kept, x[0])}\n'
                  f'  1. change {script}: only the {P["part"]}{" (or nothing there, and give take.py --method or --phonetic)" if P["part"] == "talking" else ""}. The words, the shots and their times stay\n  2. when it changed: judge_redo.py changed --film {x[0]} --id {x[1]}, then render its previz again\n'
                  f'  3. take.py --film {x[0]} --id {x[1]} --redo-of {n}' + (f' (take {n}\'s own {flags} goes on, unless another --method is given)' if flags else ''))
        return 0
    except (Refused, styles.StyleError) as e:
        print(f'judge_redo.py: {e}', file=sys.stderr); return getattr(e, 'code', 1)


if __name__ == '__main__': sys.exit(main())
