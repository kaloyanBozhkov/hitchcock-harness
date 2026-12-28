"""A camera that follows the speech (#179): what someone who speaks to camera does so a shot feels less static. One word on a scene,
after its talk()s, the timing taken from the voice (the words, their stress and the pauses talk() heard):

    for who in (baker, guest): talk(who, LINES)
    camera_style('lively')                    every close_up() and two_shot() of the scene; camera_style('calm', '2') that shot alone

    calm     one slow move in over the shot, a hint of drift; of two, the same over both, no cuts
    lively   a small cut closer on a strong word, back out on the next thought; of two, a cut to the one who speaks that settles
             softly, and back, or straight to the other when that one speaks next
    punchy   more and bigger cuts closer, a quick zoom on the last strong word, a small shake on a shouted one; of two, cuts to the
             one who speaks and to the other's face as it ends

One move by name, with a style or without: camera_move('zoom', 3.2), 'quick zoom', 'pan' (from one of two to the other), 'pull back' (from
close to the whole shot), 'shake'.

How it works. A shot's own camera stands (its slow push is off); what the style shows is a part of its picture, a rectangle
(middle x, middle y, how many times closer), made by a longer lens turned that way: a real camera's, so it stays sharp, and never more
than the shot itself showed, so nothing past the backdrop's edge. fit() finds the rectangle for each stretch from where the head and
the hands are on every frame of it: the framing rule (talk.py: the head whole, its top and chin where they belong) and no hand cut
by the edge; a closer view that breaks it is made less close or shorter, else left out. Moves begin and end softly, one at a time, with
a rest between; a cut closer lands on its word's first frame. From two to one is always a cut: a move would drag the other one
through the edge of the picture. The other is left out of that view (hidden, as close_up() does), so no sleeve and no half face stands
at its edge. Where it stood before the one shown, the cut would give that one an arm back: the view then goes past the covered part,
to the side or closer (COVERED), else to where all of the other is past the edge, else the shot stays on both. A move from both to
one, asked for by name, hides nobody. What is soft in such a view is how it settles: a little wider at first (SETTLE).
The same scene gives the same camera, in the previz and in the finished shot. The take JSON says it, shot by shot (`follow`).

All but poses() and what sets the cameras is plain Python: tools/previz/test_speech.py."""
import math, sys

__all__ = ['camera_style', 'camera_move']
STYLES = ('calm', 'lively', 'punchy')
MOVES = {'zoom': 1.2, 'quick zoom': 0.2, 'pan': 0.8, 'pull back': 2.0, 'shake': 0.0}         # by name, and how long each takes (s)
ASKED, WANTED = [], []  # [(style, shot ids or ())], [dict(name, t, to, shot, s)]
SAID = []               # the WARNs given
def _reset(): ASKED.clear(); WANTED.clear(); SAID.clear()

STRONG = 0.60           # a word said this strongly may take a cut closer (talk.py: s, 0 to 1)
CLOSER = dict(calm=(1.10,), lively=(1.15, 1.12), punchy=(1.36, 1.24))      # how much closer, in turn
ALONE = {'lively': 1.68, 'punchy': 2.0, None: 1.6}                             # of two, how much closer the view of one is (None: a move by name)
REST = dict(calm=1.0, lively=1.3, punchy=0.75)                               # s between two changes at least
QUICK = 0.2             # s punchy's quick zoom takes
SETTLE = dict(lively=(1.14, 0.9))                                            # of two, the view of one: it settles this much closer, over so long
BOTH = 1.08, 1.03       # calm, of two: this much closer on both by the end, or less, down to this; with less room the shot's own slow push stays
SHORT = 1.0             # s: of two, the picture of both between two views of one lasts this long at least; else it goes straight to the next speaker
CREEP = dict(lively=0.010)                                                   # how much closer a second, while a view of one alone is held (when the start of it keeps the rules too)
SIDE = 0.01             # how far a head stays from the sides of a closer view, of its width (calm's drift and a shake take some of it)
CUT = 0.10              # a hand may be cut by the edge for this share of a closer view, on its way in or out
COVERED = 0.35          # of two, the other is hidden in a view of one when it covers no more than this of what shows of that one (an arm, the side of the body; measured by its boxes, so a little more than is true): with more, the cut reads as a jump
GRID = 72, 40           # how fine a figure's shape is taken for that: rows and columns over the shot's picture
LEAST = 1.09            # a closer view under this is not seen as one: left out
DRIFT = 0.005, 0.004                                                         # calm: the drift, across and down, as far as the closer view leaves room
SHAKE = (0.010, 0.45, 8.5)                                                   # how far, how long (s), how fast (a second)
FULL = (0.5, 0.5, 1.0)  # the shot itself


def ease(u): u = min(1.0, max(0.0, u)); return u * u * u * (10 + u * (6 * u - 15))
def inside(r): x, y, z = r; z = max(1.0, z); h = 0.5 / z; return min(1 - h, max(h, x)), min(1 - h, max(h, y)), z
def between(r, q, u):
    """the picture u of the way from r to q: its edges go straight there"""
    e = [(x - 0.5 / z, y - 0.5 / z, 1 / z) for x, y, z in (r, q)]; a, b, w = (p + (o - p) * u for p, o in zip(*e)); return a + w / 2, b + w / 2, 1 / w


# ---------------------------------------------------------------- when
def thoughts(words):
    """[(word, whether a sentence starts with it)] of a figure's words in order"""
    return [(w, i == 0 or words[i - 1]['end'] in ('.', '?', '!') or w['t0'] - words[i - 1]['t1'] > 0.45) for i, w in enumerate(words)]


def turns(spoken, who, t0, t1):
    """who speaks when in a shot: [(figure, from, to, its words)]"""
    out = []
    for n in who:
        for w in (w for w in spoken.get(n, ()) if t0 <= w['t0'] < t1):
            if out and out[-1][0] == n and w['t0'] - out[-1][2] < 1.0: out[-1][2] = w['t1']; out[-1][3].append(w)
            else: out.append([n, w['t0'], w['t1'], [w]])
    return sorted(out, key=lambda x: x[1])


def plan(style, t0, t1, spoken, who):
    """what the camera does in a shot from t0 to t1: [dict(t: when it starts, how: 'cut' or 'glide', s: how long, to: the one shown, both
    of them, or None (the shot itself), closer: how much (None: as it takes to show one of two alone), on: the word)], in order. spoken:
    {figure: its words, talk.hear()'s}; who: whom the shot shows, one or two"""
    out = []; two = len(who) > 1; rest = 0.8 if two else REST[style]
    def add(t, to, closer=1.0, on=None, s=0.0):
        if t < (out[-1]['t'] + out[-1]['s'] + rest if out else t0 + (0.25 if two else 0.7)) - 1e-6 or t + s > t1 - 0.45: return False
        out.append(dict(t=t, how='glide' if s else 'cut', s=s, to=to, closer=closer, on=on)); return True
    if style == 'calm': return [dict(t=t0, how='glide', s=t1 - t0, to=tuple(who) if two else who[0], closer=BOTH[0] if two else CLOSER[style][0], on=None)]
    if two:
        said = [x for x in turns(spoken, who, t0, t1) if x[2] - x[1] >= 0.7]
        for i, (n, a, b, ws) in enumerate(said):
            then = said[i + 1][1] if i + 1 < len(said) else math.inf; on = out[-1]['to'] if out else None
            if on != n:                                       # from the other one at once, as this one starts; from both on the first strong word
                word = ws[0] if on or style == 'punchy' else next((w for w in ws if w['s'] >= 0.5 and w['t0'] >= a + 0.15), ws[0])
                if not add(max(word['t0'], t0 + 0.6), n, None, word['text']): continue
            if style == 'punchy':
                if min(then, t1) - b > 1.3: add(b + 0.12, next(x for x in who if x != n), None, 'the answer')
                if then - b > 1.05 + SHORT and t1 - b > 2.0: add(b + 1.05, None)
            elif then - b > 0.25 + SHORT and t1 - b > 0.9: add(b + 0.25, None)
        return out
    words = [w for w in spoken.get(who[0], ()) if t0 <= w['t0'] < t1]; last = max((w for w in words if w['s'] >= 0.5), key=lambda w: w['at'], default=None); near = CLOSER[style]; level = i = 0
    for w, new in thoughts(words):
        if style == 'punchy' and w is last and w['t0'] - t0 > 1.5: add(w['t0'], who[0], 1.42, w['text'], QUICK); break
        if new and level:                                     # the next thought: back out, or punchy's second view first
            on = style == 'punchy' and level == 1
            if add(w['t0'], who[0] if on else None, near[1] if on else 1.0, w['text']): level = 2 if on else 0; continue
        if (w['s'] >= STRONG or new) and not level and add(w['t0'], who[0], near[i % len(near)] if style == 'lively' else near[0], w['text']): level = 1; i += 1
    return out


def named(steps, wanted, t0, t1, spoken, who):
    """a shot's steps with the moves asked for by name in them (what a style does right there makes room), when it shakes, and the moves
    left out: (steps, [t], [(the move, why)])"""
    out = []
    for m in sorted((m for m in wanted if m['name'] != 'shake'), key=lambda m: m['t']):
        t, two = m['t'], len(who) > 1; silent = lambda n: min((max(w['t0'] - t, t - w['t1'], 0.0) for w in spoken.get(n, ())), default=math.inf); to = m['to'] or min(who, key=silent)
        step = lambda t_, to_, s=0.0: dict(t=t_, how='glide' if s else 'cut', s=s, to=to_, closer=None if two else 1.25, on=None, asked=True); more = [step(t, None if m['name'] == 'pull back' else to, m['s'])]
        before = next((x for x in reversed(steps) if x['t'] + x['s'] <= t), None)
        if m['name'] == 'pan': more.insert(0, step(max(t0, t - 1.2), next(x for x in who if x != to)))
        if m['name'] == 'pull back' and not (before and before['to'] and before.get('asked') and m['to'] in (None, before['to'])): more.insert(0, step(t - 1.5 if t - t0 > 2.0 else t0, to))      # (from the close view that is on when one was asked for, else from one of its own)
        a, b = more[0]['t'] - 0.6, t + m['s'] + 0.6
        if t > t1 - 0.25: out.append((m, 'the shot ends before it can be seen')); continue
        if any(x.get('asked') and x['t'] + x['s'] > a + 0.6 - 1e-6 and x['t'] < b - 0.6 + 1e-6 for x in steps): out.append((m, 'another move is on then')); continue
        steps = sorted([x for x in steps if x.get('asked') or x['t'] + x['s'] <= a or x['t'] >= b] + more, key=lambda x: x['t'])
    return steps, [m['t'] for m in wanted if m['name'] == 'shake'], out


# ---------------------------------------------------------------- what (P: poses()'s, in the shot's own picture)
def heads(P, who):
    """where the head of who is, or the heads of both of them together"""
    import numpy as np
    if isinstance(who, str): return P[who]
    pick = lambda k, f: f([P[n][k] for n in who], 0); return dict(top=pick('top', np.min), left=pick('left', np.min), eye=pick('eye', np.mean), chin=pick('chin', np.max), right=pick('right', np.max), room=max(P[n].get('room', 0.0) for n in who))


def holds(P, who, others, a, b, r, most=CUT, gone=(), loose=False):
    """whether the picture r of who (one, or both) keeps the rules on the frames a to b: the head whole, its top and chin in place, nothing of the others
    in it (loose: their heads are out), no hand cut by the edge for more than most of the time (one that hangs may be: `falls`; one in a movement stays in: `plays`); gone: those hidden in it, who covered
    little of who when they went and when they come back. r's x, y and z may be one number a frame each. Returns the share of the time a
    hand is cut, or None"""
    import numpy as np
    x, y, z = r; H = heads(P, who); names = (who,) if isinstance(who, str) else who; at = lambda v, m: (v[a:b] - m) * z + 0.5; worst = 0.0; own = lambda room: max(-0.02, min(SIDE, float(room) * float(np.max(z))) - 1e-6)      # (a head the shot itself has at its edge can come no farther in)
    if at(H['top'], y).min() < max(0.085, H.get('room', 0.0)) or at(H['chin'], y).max() > 0.645 or at(H['left'], x).min() < own(H['left'][a:b].min()) or at(H['right'], x).max() > 1 - own(1 - H['right'][a:b].max()): return None
    if any(not past(P[o]['head' if loose else 'parts'][a:b], r) for o in others) or any(under(P, who, o, f, tuple(float(np.ravel(v)[i]) for v in r)) > COVERED for o in gone for f, i in ((a, 0), (b - 1, -1))): return None
    for hand, falls, plays in (h for n in (*names, *others) for h in zip(P[n]['hands'], P[n]['falls'], P[n]['plays'])):
        s, was = share(hand[a:b], x, y, z), share(hand[a:b], *FULL); worst = max(worst, float(((s > 0.12) & (s < 0.88) & (abs(s - was) > 0.05) & ~falls[a:b] | plays[a:b] & (s < was - 0.05)).mean()))          # (one the shot itself cuts as much is not this view's; one that plays a movement is seen as well as in the shot, a wave past the edge says nothing)
    return worst if worst <= most else None


def doing(gestures, played, frames, sec):
    """what each hand (left, right) does on each of the frames: {plays: a movement (movements.py's PLAYED), falls: nothing, it hangs as it
    falls: no movement and none of its talk()'s gestures}. sec: a frame's second"""
    import numpy as np
    plays = [np.array([any(sd in p['hands'] and p['frames'][0] <= f <= p['frames'][1] for p in played) for f in frames], bool) for sd in 'LR']
    return dict(plays=plays, falls=[~up & np.array([not any(sd in g['hands'] and g['on'] <= sec(f) <= g['off'] + g['down'] for g in gestures) for f in frames], bool) for sd, up in zip('LR', plays)])


def past(boxes, r):
    """whether none of the boxes (frames, any number, 4: x0 x1 y0 y1) reaches into the picture r"""
    import numpy as np
    x, y, z = (np.reshape(v, (-1, 1)) for v in r); h = 0.5 / z; return not ((boxes[..., 1] > x - h) & (boxes[..., 0] < x + h) & (boxes[..., 3] > y - h) & (boxes[..., 2] < y + h)).any()


def shape(parts):
    """where a figure is in the shot's picture, on GRID: parts, its parts' corners (parts, points, 2); each part is all between them"""
    import numpy as np
    ys, xs = ((np.arange(n) + 0.5) / n for n in GRID); i, j = np.triu_indices(parts.shape[1], 1); a, b = parts[:, i], parts[:, j]; rise = b[..., 1] - a[..., 1]
    u = (ys[:, None, None] - a[..., 1]) / np.where(abs(rise) < 1e-9, 1e-9, rise); at = a[..., 0] + u * (b[..., 0] - a[..., 0]); on = (u >= 0) & (u <= 1)
    lo, hi = np.where(on, at, np.inf).min(2), np.where(on, at, -np.inf).max(2); return ((xs >= lo[..., None]) & (xs <= hi[..., None])).any(1)


def under(P, who, other, f, r):
    """how much of what the picture r shows of who the other one stands before, on the frame f (0 to 1)"""
    if P[other]['deep'][f] > P[who]['deep'][f]: return 0.0
    x, y, z = r; part = tuple(slice(max(0, round((m - 0.5 / z) * n)), round((m + 0.5 / z) * n)) for m, n in ((y, GRID[0]), (x, GRID[1])))
    mine, its = P[who]['shape'][f][part], P[other]['shape'][f][part]; return float((mine & its).sum()) / max(1, int(mine.sum()))


def fit(P, who, others, a, b, want, least=LEAST, most=CUT, gone=(), loose=False):
    """the picture nearest to want times closer (None: least or more, as wide as it goes) that holds() on the frames a to b, or None"""
    import numpy as np
    H = heads(P, who); top, chin, left, right = (H[k][a:b] for k in ('top', 'chin', 'left', 'right')); eye = float(H['eye'][a:b].mean()); best = None
    zs = [want * k for k in (1.0, 0.98, 1.03, 0.96, 1.06, 1.09, 0.93, 1.12, 1.16, 1.20, 1.25, 0.90, 1.30, 1.35)] if want else [least + 0.08 * i for i in range(26)]
    for n, z in enumerate(z for z in zs if z >= least):
        h = 0.5 / z; y0, y1 = max(h, float(chin.max()) - 0.14 / z), min(1 - h, float(top.min()) + (0.495 - max(0.085, H.get('room', 0.0))) / z); x0, x1 = min(1 - h, max(h, float(right.max()) - (0.5 - SIDE) / z)), max(h, min(1 - h, float(left.min()) + (0.5 - SIDE) / z))
        if y0 > y1 or x0 > x1: continue
        aim = float((left.min() + right.max()) / 2), eye + (0.06 if want else 0.10) / z
        for x in np.linspace(x0, x1, 7):
            for y in np.linspace(y0, y1, 11):
                cost = 0.6 * n + 6 * abs(x - aim[0]) + 3 * abs(y - aim[1])
                if best and cost >= best[0]: continue
                cut = holds(P, who, others, a, b, (x, y, z), most, gone, loose)
                if cut is not None and (best is None or cost + 3 * cut < best[0]): best = (cost + 3 * cut, (float(x), float(y), float(z)))
        if best and best[0] < 0.6 * (n + 1): break
    return best and best[1]


def share(box, x, y, z):
    """how much of a hand's box (frames, 4: x0 x1 y0 y1) is in the picture"""
    import numpy as np
    x, y, z = (np.reshape(v, (-1, 1)) for v in (x, y, z)); b = np.empty_like(box); b[:, :2] = (box[:, :2] - x) * z + 0.5; b[:, 2:] = (box[:, 2:] - y) * z + 0.5
    return np.clip(np.minimum(b[:, 1], 1) - np.maximum(b[:, 0], 0), 0, None) * np.clip(np.minimum(b[:, 3], 1) - np.maximum(b[:, 2], 0), 0, None) / np.maximum(1e-9, (b[:, 1] - b[:, 0]) * (b[:, 3] - b[:, 2]))


def views(P, steps, n, fps, first, spoken, who, style):
    """the shot's pictures from its steps: ([dict(at: its first frame from the shot's, long: the frames a move there takes, r: the picture,
    on: who is meant to be in it, wide: the wider one it settles from, or None, gone: who is hidden in it)], [what was done, in words])"""
    import numpy as np
    out, said = [], []; steps = [dict(m) for m in steps]; clock = lambda f: (first + f - 1) / fps; frame = lambda t: int(round(t * fps)) + 1 - first
    def put(at, long, r, on, words, wide=None, creep=0.0, gone=()):
        if (out[-1]['r'] if out else FULL) != r or long: out.append(dict(at=at, long=long, r=r, on=list(on), wide=wide, creep=creep, gone=list(gone))); said.append(words)
    for i, m in enumerate(steps):
        at, long = max(0, frame(m['t'])), round(m['s'] * fps); nxt = max(at + 1, frame(steps[i + 1]['t'])) if i + 1 < len(steps) else n
        if m['to'] is None: put(at, long, FULL, who, '%.2f %s to the whole shot%s' % (clock(at), 'move of %.1f s' % m['s'] if long else 'cut', ' on "%s"' % m['on'] if m['on'] else '')); continue
        whole = long > 0.9 * n; words = [] if not isinstance(m['to'], str) else [frame(w['t0']) for w in spoken.get(m['to'], ())]; both = not isinstance(m['to'], str); others = [] if both else [x for x in who if x != m['to']]; whom = ' and '.join(m['to']) if both else m['to']; r = None
        ways = ([((), others)] if others and not long and not (i + 1 < len(steps) and steps[i + 1]['s']) else []) + [(others, ())]       # the other hidden, else all past the edge (a move from here would show it: not hidden)
        for (near_by, gone), a in ((w, a) for w in ways for a in [at] + ([x for x in words if at < x <= at + 1.3 * fps and x < nxt - 0.8 * fps] if not long else [])):      # on its word, else on a later one
            lo, end = (0, n) if whole else (min(n - 1, a + long), max(a + long + 1, nxt))
            for near in ((BOTH[1],) if both else (0.92 * m['closer'], LEAST) if m['closer'] else (ALONE.get(style, ALONE[None]), ALONE[None])):                                               # rather as close and shorter than hardly closer
                for hi in [end] + ([] if whole else sorted((x for x in words if lo + 0.8 * fps <= x < end - (SHORT * fps if others else 0)), reverse=True)):          # until the next change; else back on an earlier word (of two: when both can be seen for a while then)
                    r = fit(P, m['to'], near_by, lo, hi, m['closer'], max(BOTH[1] if both else LEAST, near), gone=gone)
                    if r: break
                if r: break
            if r: break
        if r is None and m.get('asked'):                       # asked for by name: made all the same when it is a hand, or a part of the other one, that does not fit
            a, lo, hi = at, min(n - 1, at + long), max(at + long + 1, nxt)
            for hi in [hi] + sorted((x for x in words if lo + 0.8 * fps <= x < hi), reverse=True):
                r = fit(P, m['to'], others, lo, hi, m['closer'], LEAST if m['closer'] else ALONE[None], 1.0, loose=True)
                if r: break
            else: print('previz kit: WARN %.2fs: the camera_move() closer to %s is left out: no picture there has the head whole' % (clock(at), whom))
            if r: print('previz kit: WARN %.2fs: the camera_move() closer to %s cuts %s by the edge' % (clock(at), m['to'], 'a hand' if not others or past(P[others[0]]['parts'][lo:hi], r) else 'a part of %s' % others[0]))
        if r is None:
            said.append('%.2f %s left out: no closer view of %s keeps the rules' % (m['t'], m['how'], whom))
            if out and out[-1]['r'] != FULL and not both and m['to'] not in out[-1]['on'] and not long and at < n: put(at, 0, FULL, who, '%.2f cut to the whole shot' % clock(at)); continue       # (never on the other one all the while)
            if out and out[-1]['r'] != FULL: shown, more = views(P, [x for j, x in enumerate(steps) if j != i], n, fps, first, spoken, who, style); return shown, more + [said[-1]]      # (what is shown was found for as long as this: once more, without it)
            continue
        v = dict(r=r, wide=None, creep=0.0)                    # held, it is not quite still, when the rules hold all the way: of two it starts as wide as this and settles closer, else it comes in a little
        if others and not long and style in SETTLE:
            nearer = fit(P, m['to'], near_by, lo, hi, r[2] * SETTLE[style][0], r[2] * 1.03, gone=gone); v = dict(v, r=nearer, wide=r) if nearer else v
        elif style in CREEP and not others and not whole: v = dict(v, creep=CREEP[style])
        if (v['wide'] or v['creep']) and holds(P, m['to'], near_by, lo, hi, tuple(np.array(k) for k in zip(*(held(v, f, hi - lo, style, fps) for f in range(hi - lo)))), gone=gone) is None: v = dict(r=r, wide=None, creep=0.0)
        if a - at > 0.3 * fps and others and out and out[-1]['r'] != FULL and m['to'] not in out[-1]['on']: put(at, 0, FULL, who, '%.2f cut to the whole shot' % clock(at))       # (the view of the one who speaks comes on a later word: until then never on the other one alone)
        put(a, long, v['r'], who if both else [m['to']], '%.2f %s to %s x%.2f%s' % (clock(a), m['how'] if not long else 'move of %.1f s' % m['s'], whom, v['r'][2], ' on "%s"' % m['on'] if m['on'] and a == at else ''), v['wide'], v['creep'], gone)
        if not whole and not others and hi < nxt <= hi + fps and i + 1 < len(steps) and not steps[i + 1]['s']: steps[i + 1]['t'] = clock(hi)          # (no glimpse of the whole shot before the next view)
        elif not whole and hi < min(nxt, n - round(0.5 * fps)): put(hi, 0, FULL, who, '%.2f cut to the whole shot' % clock(hi))
    return out, said


def held(v, since, end, style, fps):
    """the picture of a view that is held, since frames after it began, of end"""
    r = v['r']
    if v['wide']: return between(v['wide'], r, ease(since / (SETTLE[style][1] * fps)))
    return (r[0], r[1], r[2] / (1 + v['creep'] * (end - since) / fps))


def track(shown, n, fps, first, style, shakes=()):
    """the picture on each of the shot's n frames"""
    out = []; k = 0; now = dict(at=0, long=0, r=FULL, wide=None, creep=0.0); start = FULL
    for f in range(n):
        while k < len(shown) and f >= shown[k]['at']: start, now = (out[-1] if out else FULL), shown[k]; k += 1
        since, end = f - now['at'], (shown[k]['at'] if k < len(shown) else n) - now['at']; r = now['r']
        if since < now['long']: r = between(start, r, ease((since + 1) / (now['long'] + 1)))
        else: r = held(now, since, end, style, fps)
        if style == 'calm' and r[2] > 1: t = (first + f) / fps; r = (r[0] + DRIFT[0] * math.sin(math.tau * t / 7.1), r[1] + DRIFT[1] * math.sin(math.tau * t / 5.3 + 1), r[2])
        out.append(inside(r))
    for t in shakes:
        a = int(round(t * fps)) + 1 - first
        for f in range(max(0, a), min(n, a + round(SHAKE[1] * fps))):
            u = (f - a) / fps; x, y, z = out[f]; z = max(1.02, z); d = SHAKE[0] * (1 - u / SHAKE[1]) ** 2 / z; out[f] = inside((x + d * math.sin(math.tau * SHAKE[2] * u), y + 0.7 * d * math.sin(math.tau * SHAKE[2] * 1.3 * u + 1), z))
    return out


def away(shown, n):
    """who is hidden from which of the shot's frames to which (that one no more): [(figure, from, to)]"""
    return [(x, v['at'], b) for v, b in zip(shown, [v['at'] for v in shown[1:]] + [n]) for x in v['gone']]


def stretches(shown, n, first, who):
    """for the judge: who is meant to be in the picture on which frames; a move is a stretch of its own"""
    out = []; ends = [v['at'] for v in shown[1:]] + [n]
    for v, b in zip(([dict(at=0, long=0, on=list(who))] if not shown or shown[0]['at'] else []) + shown, ([shown[0]['at']] if shown and shown[0]['at'] else []) + ends):
        out += [dict(first=first + x, last=first + y - 1, on=v['on'], moving=m) for x, y, m in ((v['at'], min(b, v['at'] + v['long']), True), (min(b, v['at'] + v['long']), b, False)) if y > x]
    return out


# ---------------------------------------------------------------- on the cameras (inside Blender)
def poses(s_, names):
    """{figure: where it is in the shot's own picture on every frame of it (0 to 1, from the top left): its head's top, chin, left and
    right, its eyes, its hands, on which frames each hangs as it falls (while it plays no gesture and no movement; a closer view is a medium close-up at least, where it may be cut) or plays a movement, the box of each of its parts and of its head alone, its shape (shape()) and how deep it stands (m)}"""
    import numpy as np
    from . import talk as _; T = sys.modules['kit.talk']
    from .core import S, F, sec
    from .cameras import project, cam_state, hfov, vfov
    from .figures import _fig, _body, _rig
    from .movements import PLAYED
    from .nametag import room_for
    from mathutils import Vector
    out = {}; a = S.aspect[1] / S.aspect[0]
    def onto(f, p):                                           # project(), for many points at once (..., 3)
        pos, yaw, pitch, _, diag = cam_state(s_, sec(f)); y_, p_ = math.radians(yaw), math.radians(pitch); q = p - np.array(pos)
        ahead = np.array((math.cos(p_) * math.cos(y_), math.cos(p_) * math.sin(y_), math.sin(p_))); right = np.array((math.sin(y_), -math.cos(y_), 0.0)); z = np.maximum(1e-6, q @ ahead)
        return np.stack((0.5 + 0.5 * (q @ right) / (z * math.tan(math.radians(hfov(diag) / 2))), 0.5 - 0.5 * (q @ np.cross(right, ahead)) / (z * math.tan(math.radians(vfov(diag) / 2)))), -1), z
    for n in names:
        arm = _fig(n)[0]; B = _body(arm); pts = T._head_points(B); inv = arm.data.bones['head'].matrix_local.inverted(); rad = T.thick(B, 'hand') * arm.scale[0]; e_ = Vector((0, -B['eyes'][1], B['eyes'][0])) + Vector(T.body.bones(B)['head'][0])
        q = {k: [] for k in ('top', 'chin', 'left', 'right', 'eye', 'parts', 'shape', 'deep')}; hands = ([], []); solid = _solid(B); back = {b: np.array(arm.data.bones[b].matrix_local.inverted()) for b in solid}
        for f in range(F(s_['t0']), max(F(s_['t0']) + 1, F(s_['t1']))):
            e = _rig(arm, f); M = e.matrix_world @ e.pose.bones['head'].matrix @ inv; at = [(w, project(s_, sec(f), M @ Vector(p))) for w, p in pts]
            q['top'].append(min(v[1] for w, v in at if w == 'top')); q['chin'].append(max(v[1] for w, v in at if w == 'chin')); xs = [v[0] for w, v in at if w == 'side']; q['left'].append(min(xs)); q['right'].append(max(xs)); q['eye'].append(project(s_, sec(f), M @ e_)[1])
            W = np.array(e.matrix_world); xy, z = onto(f, np.stack([(np.c_[solid[b], np.ones(len(solid[b]))] @ (W @ np.array(e.pose.bones[b].matrix) @ back[b]).T)[:, :3] for b in solid]))
            q['parts'].append(np.stack((xy[..., 0].min(1), xy[..., 0].max(1), xy[..., 1].min(1), xy[..., 1].max(1)), -1)); q['shape'].append(shape(xy)); q['deep'].append(float(z[list(solid).index('spine')].mean()))
            for k, sd in enumerate('LR'):
                b = e.pose.bones['hand.' + sd]; x, y = [], []
                for p in (e.matrix_world @ b.head, e.matrix_world @ b.tail): u = project(s_, sec(f), p); h = abs(project(s_, sec(f), p + Vector((0, 0, rad)))[1] - u[1]); x += [u[0] - h * a, u[0] + h * a]; y += [u[1] - h, u[1] + h]
                hands[k].append((min(x), max(x), min(y), max(y)))
        out[n] = dict({k: np.array(v) for k, v in q.items()}, head=np.stack([np.array(q[k]) for k in ('left', 'right', 'top', 'chin')], -1)[:, None], hands=[np.array(h) for h in hands],
                      **doing([g for S_ in T.SCORES.get(n, ()) for g in S_['gestures']], PLAYED.get(n, ()), range(F(s_['t0']), F(s_['t0']) + len(q['top'])), sec))
        up = room_for(n); out[n]['room'] = up if out[n]['top'].min() >= up else 0.0           # (its name tag's over the head, when the shot itself has it)
    return out


def _solid(P):
    """{bone: the corners of the box round what hangs on it} (body coords, rest)"""
    from . import body
    import numpy as np
    B = body.BODY; thin = dict(hips=B['pelvis'], spine=B['chest'], neck=(B['neck'],) * 3, head=(0.09, 0.1, 0.02), hand=(0.035,) * 3, foot=(0.05,) * 3); out = {}
    for n, (h, t, _) in body.bones(P).items():
        q = body.extent_corners(P, n)
        if not q and not (P.get('extents') or {}).get(n): r = thin.get(n.split('.')[0]) or (B[n.split('.')[0]],) * 3; q = [tuple(v + d * k for v, d, k in zip(e, r, (x, y, z))) for e in (h, t) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        if q: out[n] = q if len(q) == 16 else q + q[-1:] * (16 - len(q))
    return {n: np.array(q, float) for n, q in out.items()}


def camera_style(style, *shots):
    """the camera follows the speech in the scene's close_up()s and two_shot()s (shots: those ids alone), after talk(): 'calm',
    'lively' or 'punchy' (the module's doc says what each does)"""
    if style not in STYLES: sys.exit('previz kit: camera_style() has no style %r (%s)' % (style, ', '.join(STYLES)))
    from .cameras import SHOTS
    if any(s['obj'] is not None for s in SHOTS): print('previz kit: WARN camera_style(%r) comes after the cameras are made: say it after the last talk(), before run()' % style)
    ASKED.append((style, tuple(str(s) for s in shots)))


def camera_move(name, t, to=None, shot=None, s=None):
    """one move of the camera, at t: 'zoom' (softly closer on `to`; of two, default the one who speaks then), 'quick zoom', 'pan' (of two,
    from the other one to `to`), 'pull back' (from close on `to` to the whole shot) or 'shake', in a close_up() or a two_shot(). shot:
    its id (default the one that is on); s: how long it takes (default MOVES')"""
    if name not in MOVES: sys.exit('previz kit: camera_move() has no move %r (%s)' % (name, ', '.join(MOVES)))
    if s is not None and float(s) < 0: sys.exit('previz kit: camera_move(%r): s=%s is no time' % (name, s))
    from .figures import fig_key
    WANTED.append(dict(name=name, t=float(t), to=fig_key(to) if to else None, shot=str(shot) if shot is not None else None, s=MOVES[name] if s is None else float(s)))


def say(words):
    """a WARN, once: run() and cam() ask for the cameras again"""
    if words not in SAID: SAID.append(words); print('previz kit: WARN ' + words)


def follow():
    """make_cameras()'s first step: `follow` on each shot that is asked for: {style, first, rects: the picture on each frame, cuts: the
    frames a view starts on without a move, views: who is meant to be in it when, moves}"""
    from .cameras import SHOTS
    if not ASKED and not WANTED: return
    spoken = {n: [w for S_ in scores for l in S_['lines'] for w in l['words']] for n, scores in sys.modules['kit.talk'].SCORES.items()}
    for s_ in SHOTS:
        style = next((st for st, ids in reversed(ASKED) if not ids or s_['id'] in ids), None); wanted = [m for m in WANTED if (m['shot'] or s_['id']) == s_['id'] and s_['t0'] <= m['t'] < s_['t1']]
        if s_.get('close_up') and s_['obj'] is None and not s_.get('follow') and (style or wanted):
            _follow(s_, style, spoken, wanted)
            for m in wanted: m['made'] = True                 # (kept: run() asks for the cameras twice)
    for style, ids in ASKED:
        plain = [i for i in ids if not any(s_['id'] == i and s_.get('close_up') for s_ in SHOTS)]
        if plain or not any(s_.get('close_up') for s_ in SHOTS): say('camera_style(%r%s): %s' % (style, ''.join(', %r' % i for i in ids), 'no close_up() or two_shot() is called %s' % ' or '.join(plain) if plain else 'the scene has no close_up() or two_shot(), and only those follow the speech'))
    for m in WANTED:
        if not m.get('made'): say('camera_move(%r) at %.2fs: no close_up() or two_shot() is on then%s' % (m['name'], m['t'], ' (shot %s)' % m['shot'] if m['shot'] else ''))


def _follow(s_, style, spoken, wanted):
    from .core import S, F, sec
    who = list(s_['close_up']); first = F(s_['t0']); n = max(1, F(s_['t1']) - first)
    if style and not any(spoken.values()):
        say('shot %s: camera_style() found nobody who talk()s: %s' % (s_['id'], 'only its camera_move()s are made' if wanted else 'it keeps its own camera')); style = None
        if not wanted: return
    for m in wanted:
        if m['to'] and m['to'] not in who or m['name'] == 'pan' and len(who) < 2: sys.exit('previz kit: camera_move(%r) at %.2fs: %s' % (m['name'], m['t'], 'shot %s shows %s, not %s' % (s_['id'], ' and '.join(who), m['to']) if m['to'] and m['to'] not in who else 'a pan goes from one to another, and shot %s shows one' % s_['id']))
    push = s_['move']
    if push and set(push) == {'pos'}: s_['move'] = None                    # its own slow push is off: one move at a time
    steps, shakes, no = named(plan(style, s_['t0'], s_['t1'], spoken, who) if style else [], wanted, s_['t0'], s_['t1'], spoken, who)
    for m, why in no: print('previz kit: WARN camera_move(%r) at %.2fs left out: %s' % (m['name'], m['t'], why))
    loud = [w['at'] for x in who for w in spoken.get(x, ()) if s_['t0'] <= w['at'] < s_['t1'] and w['end'] == '!'] if style == 'punchy' else []          # a shouted word
    shown, said = views(poses(s_, who), steps, n, S.fps, first, spoken, who, style); on = stretches(shown, n, first, who)
    busy = [(sec(first + v['at']), sec(first + v['at'] + v['long'])) for v in shown]; shakes += [t for t in loud if not any(a - SHAKE[1] < t < b + 0.3 for a, b in busy)]        # (never with a cut or another move)
    if not shown and not shakes: s_['move'] = push; print('previz kit: shot %s, camera %s: %s' % (s_['id'], style or 'by name', '; '.join(said + ['its own slow push']) if push else 'nothing to do')); return
    for x, a, b in away(shown, n): sys.modules['kit.talk']._out(x, sec(first + a), sec(first + b))
    s_['follow'] = dict(style=style or 'by name', first=first, rects=track(shown, n, S.fps, first, style, shakes), cuts=[first + v['at'] for v in shown if not v['long'] and v['at']], views=on,
                        moves=[dict(first=v['first'], last=v['last'], what='the camera moves to %s' % ' and '.join(v['on'])) for v in on if v['moving']] + [dict(first=first + int(round(t * S.fps)) + 1 - first, last=min(first + n - 1, int(round((t + SHAKE[1]) * S.fps)) + 1), what='the camera shakes') for t in shakes])
    print('previz kit: shot %s, camera %s: %s' % (s_['id'], style or 'by name', '; '.join(said + ['%.2f a shake' % t for t in shakes]) or 'nothing to do'))


def seen(s_, t, yaw, pitch, diag, fps):
    """(yaw, pitch, diag) of the shot's camera at t, for the part of its picture that `follow` shows then"""
    from .cameras import hfov, vfov
    q = s_['follow']; x, y, z = q['rects'][min(len(q['rects']) - 1, max(0, int(round(t * fps)) + 1 - q['first']))]
    r, u = (2 * x - 1) * math.tan(math.radians(hfov(diag) / 2)), (1 - 2 * y) * math.tan(math.radians(vfov(diag) / 2)); p = math.radians(pitch)
    fwd, up = math.cos(p) - u * math.sin(p), math.sin(p) + u * math.cos(p)
    return yaw - math.degrees(math.atan2(r, fwd)), math.degrees(math.atan2(up, math.hypot(fwd, r))), 2 * math.degrees(math.atan(math.tan(math.radians(diag / 2)) / z))
