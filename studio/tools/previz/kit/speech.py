"""A camera that follows the speech (#179): what someone who speaks to camera does so a shot feels less static. One word on a scene,
after its talk()s, the timing taken from the voice (the words, their stress and the pauses talk() heard):

    for who in (baker, guest): talk(who, LINES)
    camera_style('lively')                    every close_up() and two_shot() of the scene; camera_style('calm', '2') that shot alone

    calm     one slow move in over the shot, a hint of drift; of two, a slow move to the one who speaks a while, and back
    lively   a small cut closer on a strong word, back out on the next thought; of two, a soft move to the one who speaks, and back
    punchy   more and bigger cuts closer, a quick zoom on the last strong word, a small shake on a shouted one; of two, cuts to the
             one who speaks and to the other's face as it ends

How it works. A shot's own camera stands (its slow push is off); what the style shows is a part of its picture, a rectangle
(middle x, middle y, how many times closer), made by a longer lens turned that way: a real camera's, so it stays sharp, and never more
than the shot itself showed, so nothing past the backdrop's edge. fit() finds the rectangle for each stretch from where the head and
the hands are on every frame of it: the framing rule (talk.py: the head whole, its top and chin where they belong) and no hand cut
by the edge; a closer view that breaks it is made less close, else left out. Moves begin and end softly, one at a time, with a rest
between; a cut closer lands on its word's first frame. The same scene gives the same camera, in the previz and in the finished shot.

plan() is plain Python: tools/previz/test_speech.py."""
import math, sys

__all__ = ['camera_style']
STYLES = ('calm', 'lively', 'punchy')
ASKED = []              # [(style, shot ids or ())]
def _reset(): ASKED.clear()

STRONG = 0.60           # a word said this strongly may take a cut closer (talk.py: s, 0 to 1)
CLOSER = dict(calm=(1.10,), lively=(1.15, 1.12), punchy=(1.36, 1.24))      # how much closer, in turn
REST = dict(calm=1.0, lively=1.3, punchy=0.75)                               # s between two changes at least
GLIDE = dict(calm=1.3, lively=0.65, punchy=0.2)                              # s a move takes
CREEP = dict(calm=0.0, lively=0.010, punchy=0.0)                             # how much closer a second, while a view is held
LEAST = 1.09            # a closer view under this is not seen as one: left out
DRIFT = 0.005, 0.004                                                         # calm: the drift, across and down, as far as the closer view leaves room
SHAKE = (0.010, 0.45, 8.5)                                                   # punchy: how far, how long (s), how fast (a second)


def ease(u): u = min(1.0, max(0.0, u)); return u * u * u * (10 + u * (6 * u - 15))


# ---------------------------------------------------------------- when (plain Python)
def thoughts(words):
    """[(word, starts a sentence?)] of a figure's words in order"""
    return [(w, i == 0 or words[i - 1]['end'] in ('.', '?', '!') or w['t0'] - words[i - 1]['t1'] > 0.45) for i, w in enumerate(words)]


def plan(style, t0, t1, spoken, who):
    """what the camera does in a shot from t0 to t1: [dict(t, how: 'cut' or 'glide', s: how long, to: the one shown or None (the
    shot itself), closer: how much, on: the word)], in order. spoken: {figure: its words}; who: whom the shot shows, one or two"""
    out = []; rest = REST[style]; amounts = CLOSER[style]
    def add(t, how, to, closer=1.0, on=None, s=0.0):
        if (t - s if how == 'glide' else t) < (out[-1]['t'] + out[-1]['s'] + (0.35 if len(who) > 1 else rest) if out else t0 + (0.25 if len(who) > 1 else 0.7)) or t > t1 - 0.45: return False
        out.append(dict(t=t - s if how == 'glide' else t, how=how, s=s, to=to, closer=closer, on=on)); return True
    if len(who) > 1:
        lines = sorted(((n, [w for w in ws if t0 <= w['t0'] < t1]) for n, ws in spoken.items() if n in who), key=lambda x: x[1][0]['t0'] if x[1] else math.inf)
        turns = []                                            # who speaks when: one after another
        for n, ws in lines:
            for w in ws:
                if turns and turns[-1][0] == n and w['t0'] - turns[-1][2] < 1.0: turns[-1][2] = w['t1']; turns[-1][3].append(w)
                else: turns.append([n, w['t0'], w['t1'], [w]])
        for n, a, b, ws in sorted(turns, key=lambda x: x[1]):
            if b - a < (1.4 if style == 'calm' else 0.7): continue
            first = next((w for w in ws if w['s'] >= 0.5 and w['t0'] >= a + 0.15), ws[0]); s = GLIDE[style]; other = next(x for x in who if x != n)
            if style == 'punchy':
                add(max(a, t0 + 0.6), 'cut', n, None, ws[0]['text'])
                if t1 - b > 1.3: add(b + 0.12, 'cut', other, None, 'the answer')
                if t1 - b > 2.0: add(b + 1.05, 'cut', None)
                continue
            if add(max(first['t0'], a + 0.3, t0 + 0.3) + s, 'glide', n, None, first['text'], s) and t1 - b > s + 0.7: add(b + 0.2 + s, 'glide', None, s=s)
        return out
    words = [w for w in spoken.get(who[0], ()) if t0 <= w['t0'] < t1]
    if style == 'calm': return [dict(t=t0, how='glide', s=t1 - t0, to=who[0], closer=amounts[0], on=None)]
    close = 0; i = 0; last = max((w for w in words if w['s'] >= 0.5), key=lambda w: w['at'], default=None)
    for w, new in thoughts(words):
        if style == 'punchy' and w is last and close != -1 and w['t0'] - t0 > 1.5:
            if add(w['t0'] + GLIDE[style], 'glide', who[0], 1.42, w['text'], GLIDE[style]): close = -1
            continue
        if new and close and add(w['t0'], 'cut', None if style == 'lively' or close > 1 else who[0], 1.0 if style == 'lively' or close > 1 else amounts[1], w['text']): close = 0 if style == 'lively' or close > 1 else 2; continue
        if (w['s'] >= STRONG or new) and not close and add(w['t0'], 'cut', who[0], amounts[i % len(amounts)] if style == 'lively' else amounts[0], w['text']): close = 1; i += 1
    return out


# ---------------------------------------------------------------- what (the pictures of a stretch)
def rect_ok(box, r): x, y, z = r; return (box - (x, y)) * z + 0.5


def fit(P, who, others, a, b, want, soft, least=LEAST):
    """(middle x, middle y, how much closer) nearest to want for the frames a to b of a shot, or None. P: poses()"""
    import numpy as np
    H = P[who]; top, chin, left, right = (H[k][a:b] for k in ('top', 'chin', 'left', 'right')); eye = float(H['eye'][a:b].mean()); best = None
    zs = [want * k for k in (1.0, 0.98, 1.03, 0.96, 1.06, 1.09, 0.93, 1.12, 1.16, 1.20, 1.25, 0.90, 1.30, 1.35)] if want else [1.7 + 0.08 * i for i in range(12)]
    for n, z in enumerate(z for z in zs if z >= least):
        h = 0.5 / z; y0, y1 = max(h, float(chin.max()) - 0.14 / z), min(1 - h, float(top.min()) + 0.41 / z); x0, x1 = max(h, float(right.max()) - 0.49 / z), min(1 - h, float(left.min()) + 0.49 / z)
        if y0 > y1 or x0 > x1: continue
        aim = float((left.min() + right.max()) / 2), eye + (0.06 if want else 0.10) / z
        for x in np.linspace(x0, x1, 5):
            for y in np.linspace(y0, y1, 7):
                cost = 0.6 * n + 6 * abs(x - aim[0]) + 3 * abs(y - aim[1]); bad = False
                for o in others:                                              # the other one's head: whole in, or out
                    q = P[o]; l, r_ = (q['left'][a:b] - x) * z + 0.5, (q['right'][a:b] - x) * z + 0.5
                    bad = bad or not ((l.min() >= 0 and r_.max() <= 1) or l.min() >= 0.96 or r_.max() <= 0.04)
                if bad: continue
                for q in [H] + [P[o] for o in others]:
                    for hand in q['hands']:
                        s = share(hand[a:b], x, y, z); was = share(hand[a:b], 0.5, 0.5, 1.0); cut = ((s > 0.12) & (s < 0.88) & ~((was > 0.12) & (was < 0.88))).mean()
                        if cut > 0.12 and not soft: bad = True
                        cost += (8 if soft else 3) * float(cut)
                if not bad and (best is None or cost < best[0]): best = (cost, (float(x), float(y), float(z)))
        if best and best[0] < 0.6 * (n + 1): break
    return best and best[1]


def share(box, x, y, z):
    """how much of a hand's box (frames, 4: x0 x1 y0 y1) is in the picture"""
    import numpy as np
    b = np.empty_like(box); b[:, :2] = (box[:, :2] - x) * z + 0.5; b[:, 2:] = (box[:, 2:] - y) * z + 0.5
    return np.clip(np.minimum(b[:, 1], 1) - np.maximum(b[:, 0], 0), 0, None) * np.clip(np.minimum(b[:, 3], 1) - np.maximum(b[:, 2], 0), 0, None) / np.maximum(1e-9, (b[:, 1] - b[:, 0]) * (b[:, 3] - b[:, 2]))


def poses(s_, names):
    """{figure: where its head and its hands are in the shot's own picture on every frame of it (0 to 1, from the top left)}"""
    import numpy as np
    from . import talk as _; T = sys.modules['kit.talk']
    from .core import S, F, sec
    from .cameras import project
    from .figures import _fig, _body, _rig
    from mathutils import Vector
    out = {}; a = S.aspect[1] / S.aspect[0]
    for n in names:
        arm = _fig(n)[0]; B = _body(arm); pts = T._head_points(B); inv = arm.data.bones['head'].matrix_local.inverted(); rad = T.thick(B, 'hand') * arm.scale[0]; e_ = Vector((0, -B['eyes'][1], B['eyes'][0])) + Vector(T.body.bones(B)['head'][0])
        q = {k: [] for k in ('top', 'chin', 'left', 'right', 'eye')}; hands = ([], [])
        for f in range(F(s_['t0']), max(F(s_['t0']) + 1, F(s_['t1']))):
            e = _rig(arm, f); M = e.matrix_world @ e.pose.bones['head'].matrix @ inv; at = [(w, project(s_, sec(f), M @ Vector(p))) for w, p in pts]
            q['top'].append(min(v[1] for w, v in at if w == 'top')); q['chin'].append(max(v[1] for w, v in at if w == 'chin')); xs = [v[0] for w, v in at if w == 'side']; q['left'].append(min(xs)); q['right'].append(max(xs)); q['eye'].append(project(s_, sec(f), M @ e_)[1])
            for k, sd in enumerate('LR'):
                b = e.pose.bones['hand.' + sd]; x, y = [], []
                for p in (e.matrix_world @ b.head, e.matrix_world @ b.tail): u = project(s_, sec(f), p); h = abs(project(s_, sec(f), p + Vector((0, 0, rad)))[1] - u[1]); x += [u[0] - h * a, u[0] + h * a]; y += [u[1] - h, u[1] + h]
                hands[k].append((min(x), max(x), min(y), max(y)))
        out[n] = dict({k: np.array(v) for k, v in q.items()}, hands=[np.array(h) for h in hands])
    return out


# ---------------------------------------------------------------- on the cameras
def camera_style(style, *shots):
    """the camera follows the speech in the scene's close_up()s and two_shot()s (shots: those ids alone), after talk(): 'calm',
    'lively' or 'punchy' (the module's doc says what each does)"""
    if style not in STYLES: sys.exit('previz kit: camera_style() has no style %r (%s)' % (style, ', '.join(STYLES)))
    ASKED.append((style, tuple(str(s) for s in shots)))


def follow():
    """make_cameras()'s first step: each asked shot's `follow`: {style, rects: a rectangle a frame, cuts: the frames a closer or a wider
    view starts on, moves: what was done and on which word}"""
    from .cameras import SHOTS
    T = sys.modules['kit.talk']
    for style, ids in ASKED:
        for s_ in SHOTS:
            if s_.get('close_up') and s_['obj'] is None and (not ids or s_['id'] in ids) and not s_.get('follow'): _follow(s_, style, {n: [w for S_ in S_s for l in S_['lines'] for w in l['words']] for n, S_s in T.SCORES.items()})


def _follow(s_, style, spoken):
    from .core import S, F, sec
    who = s_['close_up']; f0, f1 = F(s_['t0']), max(F(s_['t0']) + 1, F(s_['t1'])); n = f1 - f0
    if s_['move'] and set(s_['move']) == {'pos'}: s_['move'] = None                    # its own slow push is off: one move at a time
    if not any(spoken.get(x) for x in spoken): print('previz kit: WARN shot %s: camera_style() found nobody who talk()s: it stands' % s_['id']); return
    P = poses(s_, who); steps = plan(style, s_['t0'], s_['t1'], spoken, who); full = (0.5, 0.5, 1.0); rects, cuts, moves = [], [], []
    done, views = [], []                                      # (first frame of the change, its length in frames, the rectangle from then on)
    for i, m in enumerate(steps):
        a = F(m['t']) - f0; long = round(m['s'] * S.fps); nxt = F(steps[i + 1]['t']) - f0 if i + 1 < len(steps) else n; r = full
        if m['to'] is not None:
            whole = m['s'] > 0.9 * (s_['t1'] - s_['t0']); words = [F(w['t0']) - f0 for w in spoken.get(m['to'], ())]; others = [x for x in who if x != m['to']]; r = None
            for a in [a] + ([x for x in words if a < x <= a + 1.3 * S.fps and x < nxt - 0.8 * S.fps] if m['how'] == 'cut' else []):           # on its word, else on a later one
                lo, hi = (0, n) if whole else (min(n - 1, a + long), max(a + long + 1, nxt))
                ends = [hi] + ([] if whole else sorted((x for x in words if lo + 0.8 * S.fps <= x < hi), reverse=True))                         # until the next change; else back on an earlier word
                for near in ((0.92 * m['closer'], LEAST) if m['closer'] else (LEAST,)):                                                            # rather as close and shorter than hardly closer
                    for hi in ends:
                        r = fit(P, m['to'], others, lo, hi, m['closer'], bool(others), max(LEAST, near))
                        if r: break
                    if r: break
                if r: break
            if r is None:
                moves.append('%.2f %s left out: no closer view of %s keeps the rules' % (m['t'], m['how'], m['to'])); a = F(m['t']) - f0
                if not done or done[-1][2] == full: continue
                r = full; m = dict(m, how='cut', s=0.0, to=None, on=None); long = 0         # what is shown now was found for as long as this: back
        if done and done[-1][2] == r: continue
        if not done and r == full: continue
        done.append((a, long, r)); views.append((a, long, list(who) if r == full else [m['to']])); moves.append('%.2f %s to %s x%.2f%s' % (sec(f0 + a), 'cut' if m['how'] == 'cut' else 'move of %.1f s' % m['s'], m['to'] or 'the whole shot', r[2], ' on "%s"' % m['on'] if m['on'] and a == F(m['t']) - f0 else ''))
        if m['how'] == 'cut': cuts.append(a)
        if m['to'] is not None and not whole and hi < min(nxt, n - round(0.5 * S.fps)): done.append((hi, 0, full)); views.append((hi, 0, list(who))); cuts.append(hi); moves.append('%.2f back' % sec(f0 + hi))
    now = full; edges = lambda r: (r[0] - 0.5 / r[2], r[1] - 0.5 / r[2], r[0] + 0.5 / r[2]); back = lambda e: ((e[0] + e[2]) / 2, e[1] + (e[2] - e[0]) / 2, 1 / (e[2] - e[0])); start = full; k = 0; held = 0
    for f in range(n):
        while k < len(done) and f >= done[k][0]: start, now, held = (rects[-1] if rects else full), done[k][2], done[k][0] + done[k][1]; k += 1
        u = 1.0 if f >= held or not k else ease((f - done[k - 1][0] + 1) / (done[k - 1][1] + 1)); r = back(tuple(p + (q - p) * u for p, q in zip(edges(start), edges(now)))) if u < 1 else now
        if u == 1 and CREEP[style] and f >= held: end = done[k][0] if k < len(done) else n; g = 1 + CREEP[style] * (end - f) / S.fps; r = (r[0], r[1], max(1.0, r[2] / g))       # held, it still comes in a little, to its rectangle at the end
        if style == 'calm': r = (r[0] + DRIFT[0] * math.sin(math.tau * sec(f0 + f) / 7.1), r[1] + DRIFT[1] * math.sin(math.tau * sec(f0 + f) / 5.3 + 1), r[2])
        rects.append(r)
    if style == 'punchy':                                     # a shouted word
        for w in (w for x in who for w in spoken.get(x, ()) if s_['t0'] <= w['at'] < s_['t1'] and w['end'] == '!'):
            a = F(w['at']) - f0; moves.append('%.2f a shake on "%s"' % (w['at'], w['text']))
            for f in range(a, min(n, a + round(SHAKE[1] * S.fps))):
                t = (f - a) / S.fps; d = SHAKE[0] * (1 - t / SHAKE[1]) ** 2 / rects[f][2]; rects[f] = (rects[f][0] + d * math.sin(math.tau * SHAKE[2] * t), rects[f][1] + 0.7 * d * math.sin(math.tau * SHAKE[2] * 1.3 * t + 1), max(1.02, rects[f][2]))
    keep = lambda r: (min(1 - 0.5 / r[2], max(0.5 / r[2], r[0])), min(1 - 0.5 / r[2], max(0.5 / r[2], r[1])), r[2])
    stretch = []                                              # for the judge: who is meant to be in the picture, frame by frame; a move is its own stretch
    for (a, long, on), b in zip([(0, 0, list(who))] + views, [v[0] for v in views] + [n]):
        stretch += [dict(first=f0 + x, last=f0 + y - 1, on=on, moving=moving) for x, y, moving in ((a, min(b, a + long), True), (min(b, a + long), b, False)) if y > x]
    s_['follow'] = dict(style=style, first=f0, rects=[keep(r) for r in rects], cuts=[f0 + c for c in cuts], views=stretch, moves=[dict(first=v['first'], last=v['last'], what='the camera moves to %s' % ' and '.join(v['on'])) for v in stretch if v['moving']], said=moves)
    print('previz kit: shot %s, camera %s: %s' % (s_['id'], style, '; '.join(moves) or 'nothing to do'))


def seen(s_, t, yaw, pitch, diag, fps):
    """(yaw, pitch, diag) of the shot's camera at t, for the part of its picture that `follow` shows then"""
    from .cameras import hfov, vfov
    q = s_['follow']; x, y, z = q['rects'][min(len(q['rects']) - 1, max(0, int(round(t * fps)) + 1 - q['first']))]
    r, u = (2 * x - 1) * math.tan(math.radians(hfov(diag) / 2)), (1 - 2 * y) * math.tan(math.radians(vfov(diag) / 2)); p = math.radians(pitch)
    fwd, up = math.cos(p) - u * math.sin(p), math.sin(p) + u * math.cos(p)
    return yaw - math.degrees(math.atan2(r, fwd)), math.degrees(math.atan2(up, math.hypot(fwd, r))), 2 * math.degrees(math.atan(math.tan(math.radians(diag / 2)) / z))
