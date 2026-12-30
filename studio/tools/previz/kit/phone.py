"""Somebody holds a phone, with a real picture on it (#275): your app, a message, a photo. After the figure's pose and its talk, and after the shots.

    phone('ANNA', 'pictures/app.png')                         from the start to the end, the screen to us
    phone('ANNA', 'pictures/app.png', t=2.0, until=5.0)       the hands come up, the phone is there, and both go again
    phone('ANNA', [(0, 'pictures/a.png'), (3.2, 'pictures/b.png')])      what is on it changes at 3.2 s
    phone('ANNA', 'pictures/app.png', to=[(0, 'self'), (2.2, 'us')])     reads it herself, her head bent down to it, and shows it to us from 2.2 s on

In both hands, before the chest and under the chin, when both get behind it there. Short or thick arms don't: then in one, held up beside the face or before the chest, wherever that
arm gets to, the other at rest (hands= says which: 'both', 'L', 'R'). It lies on the palm of the one, or stands on it, and between the fingers and the palms of two; where none can hold it, the run stops with a line: it never floats.
The picture is a file of the film's, upright; the phone takes its shape, and it shines by itself, in its own colours whatever the light. It turns with the body. A shot that cuts it is named.
held() and raised(), where it is and where the hands are, are plain Python: tools/previz/test_phone.py. The arms are movements.py's."""
import json, math, os, sys
from . import body, looks, movements as M, talk as K

__all__ = ['phone']
WIDE = 0.105                    # body units: how wide it is. Larger than a real one (0.076): we are to read it
SHAPES = (1.5, 2.3)             # as much higher than wide it is, at least and at most: a picture of another shape is cut
DEEP, EDGE, ROUND = 0.011, 0.045, 0.14      # body units: how thick; of its width: the frame round the screen, and its corners
ASIDE, UP, DOWN = 35.0, 30.0, 12.0          # deg: as far as it is turned to the lens, to a side, up and down
CHIN, LOW = 0.03, 0.12          # body units: free under the chin; arms: at least so far under the shoulders is its top, in both hands
NEAREST, FARTHEST = 0.05, 0.42  # body units, and of an arm: before the chest
REACH = 0.88                    # of an arm: farther out the hands don't hold it
HANDS, HOLD = 0.3, (-0.3, 0.2)  # arms: both hands are about so far under the shoulders; of its height: and on it at most so far over its middle, and under it
MOST = 1.5                      # so many times wider it gets at most for two hands that don't come nearer to each other
FITS = 2.4, 1.7                 # in one hand it is so many times as wide as that hand is thick, at most so many times WIDE
GRIP, EDGES = 0.34, 0.35        # so much of the one hand is over its lower edge; of a hand's thickness: so far two hands reach over its sides
PALM, STANDS, TWIST = 0.6, 0.12, 180        # of that thickness: shown, the phone lies so far off the middle of the one hand, on its palm; read, it stands on the palm, so much of the hand over its lower edge; deg: as far as that hand turns on its arm
WAYS = {False: (0.25, 0.65, 0.0), True: (-0.1, 0.6, -0.2)}      # arms from the shoulder (outward, forward, up): where one hand would like to be, to show it and to read it
FREE = 0.03                     # body units: a hand farther from it than this doesn't hold it
COMES, GOES, TURNS = 0.55, 0.5, 0.5         # s: the hands on their way up, and down; and as it is turned round
SPRING = 0.3, 0.7, 1.04, 1.02, 1.0          # how large it is as it comes, a frame each
BESIDE = 40.0                   # deg: so far a big head turns to a phone that is about as far out as its eyes
SEEN = 0.8                      # of a picture's width or height: with less of it on the screen a line says so
CASE, SIDE, LENS = '#20222b', '#4a4e5c', '#0c0d12'
MADE = []
KEY = 'hh_phones'
def _reset(): MADE.clear()


# ---------------------------------------------------------------- where it is, and the hands (body coords, plain Python)
def shape(across, up):
    """how high it is for its width, for a picture so large"""
    return K._clip(up / across, *SHAPES)


def cover(across, up, wide, high):
    """the part of a picture (its first and last u, its first and last v) that fills a screen of another shape, cut the same on both sides"""
    a = (across / up) / (wide / high); u, v = min(1.0, 1 / a), min(1.0, a); return (1 - u) / 2, (1 + u) / 2, (1 - v) / 2, (1 + v) / 2


def _axes(yaw, pitch, back=False):
    """(the way the screen looks, its right as one sees it who looks at it, its up); back: it looks to the figure, not away from it (deg)"""
    a, b = math.radians(yaw), math.radians(pitch); k = 1 if back else -1; n = math.sin(a) * math.cos(b), k * math.cos(a) * math.cos(b), math.sin(b); r = K._unit((-n[1], n[0], 0.0)); return n, r, M._cross(n, r)


def facing(way, own=False):
    """_axes() as near to way as a phone in the hand is turned: to the lens; own: to the eyes of the one who has it, looking up and back"""
    pitch = math.degrees(math.atan2(way[2], math.hypot(way[0], way[1])))
    if own: return _axes(K._clip(math.degrees(math.atan2(way[0], abs(way[1]))), -ASIDE, ASIDE), K._clip(pitch, 35.0, 70.0), True)
    return _axes(K._clip(math.degrees(math.atan2(way[0], -way[1])), -ASIDE, ASIDE), K._clip(pitch, -DOWN, UP))


def _pole(P, s, out): sh = body.shoulder(P, s); return sh[0] + (1 if s == 'L' else -1) * out * P['arm'], sh[1] - 0.1 * P['arm'], sh[2] - 0.9 * P['arm']


def held(P, wide, high, to, own=False, at=(0.0, 0.0)):
    """in both hands: {at: its middle, axes: _axes(), tips, poles: each hand's, short: how far (body units) the arms are too short}. to: the point it is turned
    to (own: the figure's eyes, so it lies flatter). at: moved so far to the figure's left and up. The hands are round its sides"""
    torso = K.regions(P)[0]; sh = {s: body.shoulder(P, s) for s in 'LR'}; arm = P['arm']; r = K.thick(P, 'hand'); front = torso['half'][1] - torso['c'][1]; best = None
    for i in range(20):
        far = max(NEAREST, FARTHEST * arm * (1 - i / 19)); c = [at[0], -(front + far), min(K.chin(P) - CHIN, sh['L'][2] - LOW * arm) + at[1]]; c[2] -= high / 2 * facing(K._sub(to, c), own)[2][2]; n, right, up = facing(K._sub(to, c), own)
        down = K._clip(c[2] - sh['L'][2] + HANDS * arm, HOLD[0] * high, HOLD[1] * high); side = right if right[0] > 0 else K._mul(right, -1); tips = {s: K._add(K._add(K._add(c, K._mul(side, x * (wide / 2 - EDGES * r))), K._mul(up, -down)), K._mul(n, -0.3 * r)) for s, x in (('L', 1), ('R', -1))}
        short = max(max(0.0, math.dist(tips[s], sh[s]) - REACH * arm) for s in 'LR')
        if best is None or short < best['short'] - 1e-9: best = dict(at=tuple(c), axes=(n, right, up), tips=tips, short=short, poles={s: _pole(P, s, 0.9) for s in 'LR'})
        if short <= 0: break
    return best


def _grid(c, axes, wide, high): return [K._add(K._add(c, K._mul(axes[1], i / 2 * wide)), K._mul(axes[2], j / 4 * high)) for i in (-1, 0, 1) for j in (-2, -1, 0, 1, 2)]


def hides(P, c, axes, wide, high, lens):
    """whether it is before the face, seen from the lens: the eyes, the cheeks, the mouth"""
    head = K.regions(P)[2]; lo, eye = K.chin(P), body.bones(P)['head'][0][2] + P['eyes'][0]; y = head['c'][1] - head['half'][1]
    for i in (-0.6, 0.0, 0.6):
        for j in (0.15, 0.6, 1.1):
            p = head['c'][0] + i * head['half'][0], y, lo + j * (eye - lo); d = K._sub(p, lens); k = K._dot(d, axes[0])
            if abs(k) < 1e-9: continue
            q = K._sub(K._add(lens, K._mul(d, K._dot(K._sub(c, lens), axes[0]) / k)), c)
            if 0 < K._dot(K._sub(c, lens), axes[0]) / k < 1 and abs(K._dot(q, axes[1])) < wide / 2 + 0.01 and abs(K._dot(q, axes[2])) < high / 2 + 0.01: return True
    return False


def bowed(P, c):
    """(turn, nod) of the head that looks down at a point c: a cube's chin would go through its chest, and a big head would hide the phone, so they bend less"""
    to = K._sub(c, body.bones(P)['neck'][0]); turn, nod = looks.aim(P, to); e, way = looks.eyes(P, turn, nod); side = math.degrees(math.atan2(to[0], -to[1]))
    if not (abs(turn - side) < 45 and nod > -5 and K._dot(way, K._unit(K._sub(to, e))) > 0.98): turn, nod = K._clip(side, -BESIDE, BESIDE), 90.0          # (a big head's eyes are about as far out as the phone: no turn of it aims them there, so the face is turned to its side, and down)
    most = 18.0 if P.get('rigid') else looks.NOD * min(1.0, 0.45 * P['arm'] / K.regions(P)[2]['half'][2]); return K._clip(turn, -looks.TURN, looks.TURN), min(nod, most)


def on_bowed(P, bow, pts):
    """points as the head has them that is bowed(): the head turns on the neck, and the neck, which bends too, carries it forward"""
    B = body.bones(P); neck = K._sub(B['head'][0], B['neck'][0]); part = 0.0 if P.get('rigid') else K.NECK; on = K._sub(looks._turned(part * bow[0], part * bow[1], neck), neck); R = M._turned('L', dict(turn=bow[0], nod=bow[1], tilt=0)); return [M.on_head(P, R, K._sub(p, on), True) for p in pts]


def raised(P, s, wide, high, to, own, lens, at=(0.0, 0.0)):
    """in the hand s alone: what held() gives, and cost, how far that is from where one would like it; None when this arm can't: it is clear of the body and the head, before the
    face in no way, and in reach. Shown, it lies on the palm, which faces the figure itself: one sees the back of the hand and the phone behind it. Read, it stands on the palm, which looks up. A cube's arm is always straight"""
    long = math.dist(*body.bones(P)['hand.' + s][:2]); sh = body.shoulder(P, s); x = 1 if s == 'L' else -1; arm = P['arm']; r = K.thick(P, 'hand'); torso, _, head = K.regions(P); best = None; like = WAYS[own]
    for i in range(-3, 9):
        for j in range(2, 10):
            for k in range(-6, 6):
                way = i / 10, j / 10, k / 10; far = K._len(way)
                if P.get('rigid'): way = K._unit(way)
                elif not 0.45 <= far <= REACH: continue
                cost = sum((a - b) ** 2 for a, b in zip(way, like))
                if best and cost >= best['cost']: continue
                tip = sh[0] + x * way[0] * arm + at[0], sh[1] - way[1] * arm, sh[2] + way[2] * arm + at[1]; c = tip
                for _ in range(2): axes = facing(K._sub(to, c), own); c = K._add(K._add(tip, K._mul(axes[2], high / 2 + (0.5 * r if own else -GRIP * long))), K._mul(axes[0], 0.0 if own else -PALM * r))
                if any(K.push(R, p, 0.012) != (0.0, 0.0, 0.0) for p in _grid(c, axes, wide, high) for R in (torso, head)) or min(p[2] for p in _grid(c, axes, wide, high)) < P['hip_h'] or hides(P, c, axes, wide, high, lens): continue
                if own:                                      # (the head bent down to it is nearer)
                    if any(K.push(head, p, 0.03) != (0.0, 0.0, 0.0) for p in on_bowed(P, bowed(P, c), _grid(c, axes, wide, high))): continue
                best = dict(at=c, axes=axes, tips={s: tip}, short=0.0, poles={s: _pole(P, s, 0.45)}, cost=cost)
    return best


# ---------------------------------------------------------------- in Blender
def _stop(why): sys.exit('previz kit: phone(): %s' % why)


def _pictures(screen, t):
    """[(from when, the file in the film's folder, how wide and how high it is)]"""
    import bpy
    from .core import S
    rows = [(t, screen)] if isinstance(screen, str) else sorted(((float(a), str(b)) for a, b in screen), key=lambda q: q[0]) if isinstance(screen, (list, tuple)) and screen and all(isinstance(q, (list, tuple)) and len(q) == 2 and _number(q[0]) for q in screen) else _stop('what is on it is a picture\'s path, or a list of (second, path) (got %r)' % (screen,)); out = []
    for a, rel in rows:
        path = os.path.realpath(os.path.join(S.film_dir, rel))
        if not path.startswith(os.path.realpath(S.film_dir) + os.sep) or not os.path.isfile(path): _stop('no picture %s in the film folder' % rel)
        im = bpy.data.images.load(path); size = tuple(im.size); bpy.data.images.remove(im)
        if not min(size): _stop('%s is no picture' % rel)
        out.append((a, rel, size))
    return out


def _made(name, wide, high, line):
    """(its case, one mesh with the look's line in it; the screen's outline)"""
    from . import pour as Q
    from .picture import rgb
    c = lambda h: tuple(float(v) for v in rgb(h)); s = Q._Shape(); ring = Q._round(wide, high, ROUND * wide); s.slab(ring, -DEEP / 2, DEEP / 2, c(CASE), c(SIDE)); s.body = len(s.f); w = 0.30 * wide
    s.slab([(x - 0.27 * wide, y + high / 2 - 0.27 * wide) for x, y in Q._round(w, w, 0.3 * w)], -DEEP / 2 - 0.004, -DEEP / 2, c(LENS)); return s.mesh(name, *line), Q._round(wide * (1 - 2 * EDGE), high - 2 * EDGE * wide, (ROUND - EDGE) * wide)


def _number(v): return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _turns(to, up):
    """[(from when, 'us' or 'self')]"""
    rows = [(up, to)] if isinstance(to, str) else list(to) if isinstance(to, (list, tuple)) and to else [()]
    if any(not isinstance(q, (list, tuple)) or len(q) != 2 or not _number(q[0]) or q[1] not in ('us', 'self') for q in rows): _stop('to is \'us\' or \'self\', or a list of (second, one of them) (got %r)' % (to,))
    rows = sorted(rows); out = [(up, rows[0][1])] + [(float(a), w) for a, w in rows[1:] if a > up]
    for a, w in rows[1:]:
        if a <= up: out[0] = up, w
    if any(b[0] - a[0] < TURNS + 0.1 for a, b in zip(out, out[1:])): _stop('it is turned round in %.1f s: its times are farther apart, and the first after %.2f s (got %r)' % (TURNS, up, to))
    return out


def of_hand(v, wrist, tip, far):
    """those of the points v (an array) that are the hand's, within far of the line from the wrist to the fingertips: what lies before the wrist is the arm's"""
    import numpy as np
    a, b = np.array(wrist, float), np.array(tip, float); along = (v - a) @ (b - a) / max(1e-9, (b - a) @ (b - a)); return v[(along >= 0) & (np.linalg.norm(v - (a + np.clip(along, 0, 1)[:, None] * (b - a)), axis=1) < far)]


def farthest(hands, wide, high):
    """how far (body units) the hand that is farther from the phone is: each hand's points (arrays) as the phone has them, its middle at 0. One without any is nowhere near"""
    import numpy as np
    return max(min(np.linalg.norm(np.maximum(abs(v) - (wide / 2, high / 2, DEEP / 2), 0), axis=1).tolist(), default=9.0) for v in hands)


def _surface(who, arm, lines, far):
    """for each of the lines (a hand: from the wrist to the fingertips) the points of the figure's own surface (world) that are that hand's (of_hand()), on the scene's frame, as it renders"""
    import bpy
    import numpy as np
    from .core import S
    def top(o):
        while o.parent: o = o.parent
        return o
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in S.sc.objects:
        if o.type != 'MESH' or o.hide_render or o.get('hh_poured') or not (o.get('character') == who or top(o) == arm): continue
        e = o.evaluated_get(dg); me = e.to_mesh(); v = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('co', v); W = np.array(e.matrix_world); v = v.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]; e.to_mesh_clear()
        out.append([of_hand(v, a, b, far) for a, b in lines])
    return [np.concatenate(vs) for vs in zip(*out)] if out else [np.empty((0, 3)) for _ in lines]


def phone(fig, screen, t=0.0, until=None, to='us', size=1.0, at=(0.0, 0.0), hands=None):
    """fig holds a phone from t to until (the module's doc). to: 'us', its screen to the lens of the shot on then; 'self', to its own eyes; or a list of (second, one of them). size: times
    the normal one. at: moved so far to the figure's left and up, in arms. hands: 'both', 'L' or 'R'; left out, both where they get behind it, else one. Returns the phone's empty"""
    import bpy
    import numpy as np
    from mathutils import Matrix, Vector
    from .cameras import SHOTS, cam_state
    from .core import F, S, mat, sec, set_interp, show
    from .figures import FIGS, _body, _clips, _fig, clear_probes
    from .picture import rgb
    from .pour import _line
    who = looks._name(fig)
    if who not in FIGS: _stop('there is no %s in the scene (there are: %s)' % (who, ', '.join(FIGS) or 'none'))
    if _clips.is_own(who): _stop('%s has no hands for it' % who)
    if not _number(t) or not 0 <= t < S.dur - (COMES if t else 0) or until is not None and not (_number(until) and until > t + COMES): _stop('t is a second of the scene, 0 to %.2f, and until at least %.2f s later (got %r to %r)' % (S.dur - COMES, COMES, t, until))
    if not _number(size) or not 0.5 <= size <= 3: _stop('size is 0.5 to 3 (got %r)' % (size,))
    if not isinstance(at, (list, tuple)) or len(at) != 2 or not all(_number(v) and abs(v) <= 1 for v in at): _stop('at is how far to its left and up, in arms, -1 to 1 each (got %r)' % (at,))
    if hands not in (None, 'both', 'L', 'R'): _stop('hands is \'both\', \'L\' or \'R\' (got %r)' % (hands,))
    if not SHOTS: _stop('say it after the shots: its screen is turned to the lens')
    arm = _fig(who)[0]; P = dict(_body(arm), others=K.beside(arm, t)); k = arm.scale[0]; up = t if t <= 0 else t + COMES; rows = _pictures(screen, up); turns = _turns(to, up); shape_ = shape(*rows[0][2]); shift = tuple(v * P['arm'] for v in at)
    f0 = F(t) - (1 if t <= 0 else 0); last = min(until, S.dur) if until is not None else None; end = S.dur + 1.0; on, off = (t - COMES, t) if t <= 0 else (t, up), (last, last + GOES) if last is not None else (end, end + GOES); stop = min(off[1], end)
    if len(turns) > 1 and turns[-1][0] + TURNS > (S.dur if last is None else last): _stop('it is turned round at %.2f s, too late to be seen (it is there to %.2f s)' % (turns[-1][0], S.dur if last is None else last))
    B = M._Body(arm, P, max(1, f0)); neck = body.bones(P)['neck'][0]; eyes = K._add(neck, looks.eyes(P, 0.0, 25.0)[0]); there = [min(F(S.dur), F(a + (TURNS if i else 0))) for i, (a, _) in enumerate(turns)]; views = []; r = K.thick(P, 'hand')
    for f in there:
        q = next((q for q in SHOTS if F(q['t0']) <= f < F(q['t1'])), SHOTS[-1]); views.append((q, tuple(B.back(B.torso(f), B.world(f).inverted() @ Vector(cam_state(q, max(sec(f), q['t0']))[0])))))
    ts = [up] + [v for a, _ in turns[1:] for v in (a, a + TURNS)]; row = lambda per: [per[0]] + [v for a, b in zip(per, per[1:]) for v in (a, b)]
    def planned(gs):
        """the arms, and the head that looks down to it, for where it is in each of its turns"""
        track = lambda per, on, off, ts: (ts, [(c, M.slopes(ts, c) if len(ts) > 1 else (0.0,)) for c in zip(*per)], on, off); parts = {s: [track(row([(*g['tips'][s], *g['poles'][s], 0.0, *(g['axes'][0] if len(g['tips']) == 2 else (0.0, 0.0, 1.0) if w == 'self' else K._unit((*K._mul(g['axes'][0][:2], -1), 0.0))), 1.0, 0.0, 1.0, 0.0) for g, (_, w) in zip(gs, turns)]), on, off, ts)] for s in gs[0]['tips']}
        for i, ((a, w), g) in enumerate(zip(turns, gs)):
            if w == 'us': continue
            turn, nod = bowed(P, g['at'])
            parts.setdefault('head', []).append(track([(nod, turn, 0.0, 1.0)], (a, a + TURNS) if i else on, (turns[i + 1][0], turns[i + 1][0] + TURNS) if i + 1 < len(turns) else off, [a]))
        return dict(P=P, side='R', t0=t, t1=stop, speed=1.0, cuts=(), parts=parts, short=False, reaches=False, touches=[], **({'twist': TWIST} if len(gs[0]['tips']) == 1 else {}))
    goal = lambda i: eyes if turns[i][1] == 'self' else views[i][1]; wide = WIDE * size; gs = None
    for _ in range(4 if hands in (None, 'both') and not P.get('rigid') else 0):          # (a cube's straight arms never meet before it)
        gs = [held(P, wide, wide * shape_, goal(i), turns[i][1] == 'self', shift) for i in range(len(turns))]; plan_ = planned(gs); moved = {}; apart = max((X['L'][0] - X['R'][0]).length for f in there for X in [B.pose(plan_, f, moved, M.AS_IS)['targets']])
        if max(g['short'] for g in gs) <= 0.01 and apart <= 1.02 * wide: break
        gs = None
        if apart > MOST * WIDE * size: break
        wide = max(1.03 * wide, apart)
    if gs is None:
        if hands == 'both': _stop('both hands of %s don\'t get behind it: its arms are too short, or too thick. Leave hands= out, and one holds it' % who)
        wide = size * K._clip(FITS[0] * r, WIDE, FITS[1] * WIDE); ways = {s: [raised(P, s, wide, wide * shape_, goal(i), turns[i][1] == 'self', views[i][1], shift) for i in range(len(turns))] for s in (hands or 'LR')}; ways = {s: v for s, v in ways.items() if None not in v}
        if not ways: _stop('%s can\'t hold it: nowhere its arm gets to is clear of its body and its face. A smaller one (size=), or at= elsewhere' % who)
        busy = lambda s: M._holding(arm, s, F(t)); near = lambda s: abs(ways[s][0]['at'][0] - views[0][1][0]); s = min(ways, key=lambda s: (busy(s), round(sum(g['cost'] for g in ways[s]), 2), near(s))); gs = ways[s]; plan_ = planned(gs); moved = {}
    high = wide * shape_; used = sorted(gs[0]['tips']); f1 = F(stop); first = max(1, there[0] - 2 if t > 0 else 1); gone = min(F(last) if last is not None else F(S.dur), F(S.dur))
    quats = [Matrix([g['axes'][1], g['axes'][2], g['axes'][0]]).transposed().to_quaternion() for g in gs]; offs = [Vector(g['at']) - sum((Vector(p) for p in g['tips'].values()), Vector()) / len(used) for g in gs]; moves = [Vector() for _ in gs]
    for a, b in zip(quats, quats[1:]):
        if a.dot(b) < 0: b.negate()
    def share(f):
        """(which of its turns, how far it is on its way to it from the one before)"""
        i = max([i for i, (a, _) in enumerate(turns) if sec(f) >= a] or [0]); return i, K.ease((sec(f) - turns[i][0]) / TURNS) if i else 1.0
    poses = {f: (lambda X: (X['torso'][0] @ X['torso'][1], sum((X['targets'][s][0] for s in used), Vector()) / len(used), B.world(f).copy(), [(Vector(K.arm(P, s, tuple(X['targets'][s][0]), tuple(X['targets'][s][1]))[1]), X['targets'][s][0].copy()) for s in used]))(B.pose(plan_, f, moved, M.AS_IS)) for f in range(first, gone + 1)}
    def where(f):
        i, w = share(f); j = max(0, i - 1); R, tip, W, _ = poses[f]; q = quats[j].slerp(quats[i], w); o = offs[j].lerp(offs[i], w) + q @ moves[j].lerp(moves[i], w); return W @ (tip + R @ o), (W.to_3x3().normalized() @ R @ q.to_matrix()).to_quaternion()
    B.write(plan_, moved, M.AS_IS, f0, f1); M.PLAYED.setdefault(who, []).append(dict(t0=t, t1=stop, frames=(f0, f1), name='phone()', hands=used, file=None, touches=[])); clear_probes(); loose = []
    for i, f in enumerate(there):                            # (in the hand as it is there: a paw is thicker than a finger, and a grey one than the character's own)
        f = min(max(f, first), gone); S.sc.frame_set(f); bpy.context.view_layer.update(); p, q = where(f); v = _surface(who, arm, [tuple(poses[f][2] @ x for x in line_) for line_ in poses[f][3]], 1.5 * k * r); M_ = np.array(Matrix.LocRotScale(p, q, Vector((k,) * 3)).inverted()); each = [x @ M_[:3, :3].T + M_[:3, 3] for x in v]; v = np.concatenate(each)
        if len(used) == 1 and len(v): hi, lo = float(v[:, 1].max()), float(v[:, 1].min()); y = K._clip(hi - (STANDS if turns[i][1] == 'self' else GRIP) * (hi - lo) + high / 2, -0.12, 0.12); v = v[(abs(v[:, 0]) < wide / 2) & (v[:, 1] > hi - (2 if turns[i][1] == 'self' else 1) * GRIP * (hi - lo))]
        else: y = 0.0; v = v[(abs(v[:, 0]) < wide / 2 + 0.01) & (abs(v[:, 1]) < high / 2)]
        if len(v):                                           # (two hands: as much of them before it as behind; one: shown, on its palm, a little into the pads; read, standing on it)
            a, b = float(v[:, 2].min()), float(v[:, 2].max()); z = (a + b) / 2 if len(used) == 2 or turns[i][1] == 'self' else a + 0.15 * (b - a); moves[i] = Vector((0, y, K._clip(z, -0.15, 0.15)))
        gap = farthest([x - np.array(moves[i]) for x in each], wide, high)
        if gap > FREE: loose.append((sec(f), gap * k))
    if loose: _stop('the hand of %s doesn\'t get to it at %s: a smaller one (size=), at= elsewhere, or the other hand (hands=)' % (who, ', '.join('%.2f s (%.0f mm)' % (t_, 1000 * v) for t_, v in loose)))
    root = bpy.data.objects.new('phone-%s-%d' % (who, len(MADE) + 1), None); S.sc.collection.objects.link(root); root.empty_display_size = 0.05; root.rotation_mode = 'QUATERNION'; was = None; ink, line = _line(views[0][0]); line *= (Vector(cam_state(views[0][0], max(up, views[0][0]['t0']))[0]) - where(max(first, min(there[0], gone)))[0]).length / k
    mesh, ring = _made(root.name, wide, high, (ink, line)); case = bpy.data.objects.new(root.name + '-case', mesh); S.sc.collection.objects.link(case); case.parent = root; case['hh_poured'] = True; sheets = []
    for f in range(first, gone + 1):
        p, turn = where(f); turn = -turn if was and was.dot(turn) < 0 else turn; was = turn
        grow = (SPRING[min(f - first, len(SPRING) - 1)] if t > 0 else 1.0) * (1.0 if last is None or last >= S.dur else SPRING[min(gone - f, 2)] if gone - f < 2 else 1.0)
        root.location, root.rotation_quaternion, root.scale = p, turn, (k * grow,) * 3
        for path in ('location', 'rotation_quaternion', 'scale'): root.keyframe_insert(path, frame=f)
    set_interp(root, 'LINEAR')
    for i, (a, rel, size_) in enumerate(rows):
        u0, u1, v0, v1 = cover(*size_, wide, high); xs, ys = [p[0] for p in ring], [p[1] for p in ring]; me = bpy.data.meshes.new('%s-screen-%d' % (root.name, i + 1)); me.from_pydata([(x, y, DEEP / 2 + 0.0006) for x, y in ring], [], [tuple(range(len(ring)))]); uv = me.uv_layers.new(name='uv')
        for j, (x, y) in enumerate(ring): uv.data[j].uv = u0 + (u1 - u0) * (x - min(xs)) / (max(xs) - min(xs)), v0 + (v1 - v0) * (y - min(ys)) / (max(ys) - min(ys))
        me.materials.append(mat('phone-dark', tuple(float(v) for v in rgb(LENS))))          # (dark until build() gives it its picture: a finished take refuses what has no colour)
        o = bpy.data.objects.new(me.name, me); S.sc.collection.objects.link(o); o.parent = root; o['hh_poured'] = True; o.visible_shadow = False; sheets.append(o); MADE.append((o, rel))
        if i: show(o, 0, False); show(o, a, True)
        if i + 1 < len(rows): show(o, rows[i + 1][0], False)
        if min(u1 - u0, v1 - v0) < SEEN: print('previz kit: WARN phone(): only %.0f %% of the %s of %s is seen on it: give it an upright picture' % (100 * min(u1 - u0, v1 - v0), 'width' if u1 - u0 < v1 - v0 else 'height', rel))
    if first > 1: [show(o, 0, False) for o in (case, sheets[0])]; [show(o, sec(first), True) for o in (case, sheets[0])]
    if gone < F(S.dur): [show(o, sec(gone + 1), False) for o in (case, sheets[-1])]
    S.sc[KEY] = json.dumps(record() + [dict(who=who, hands=''.join(used), t=[round(up, 3), round(last if last is not None else S.dur, 3)], screens=[dict(t=round(max(a, up), 3), picture=rel) for a, rel, _ in rows], to=[dict(t=round(a, 3), to=w) for a, w in turns])])
    print('previz kit: %s holds a phone in %s from %.2f s%s: %s' % (who, 'both hands' if len(used) == 2 else 'its %s hand' % ('left' if used == ['L'] else 'right'), up, '' if last is None else ' to %.2f s' % last, ', '.join(rel for _, rel, _ in rows)))
    for s_, side in _cut(root, wide, high, SHOTS, first, gone): print('previz kit: WARN phone(): shot %s cuts the phone of %s, at its %s: a wider shot, or at= moves it' % (s_['id'], who, side))
    return root


def _cut(root, wide, high, shots, first, gone):
    """[(shot, which edge)] of the shots that show only a part of it"""
    from .cameras import project
    from .core import F, S, sec
    from mathutils import Vector
    out = []
    for q in shots:
        a, b = max(first + 5, F(q['t0'])), min(gone, F(q['t1']) - 1)
        if a > b: continue
        S.sc.frame_set((a + b) // 2); W = root.matrix_world.copy(); ps = [project(q, sec((a + b) // 2), W @ Vector((x * wide / 2, y * high / 2, 0)))[:2] for x in (-1, 1) for y in (-1, 1)]; xs, ys = zip(*ps)
        if max(xs) <= 0 or min(xs) >= 1 or max(ys) <= 0 or min(ys) >= 1: continue
        side = next((w for v, w in ((-min(xs), 'left'), (max(xs) - 1, 'right'), (-min(ys), 'top'), (max(ys) - 1, 'bottom')) if v > 0.005), None)
        if side: out.append((q, side))
    return out


def build():
    """run()'s, last: each screen gets its picture, in the colours the view shows then (as a thought's picture does)"""
    from .backdrop import _painted, _read
    from .core import S
    for o, rel in MADE: o.data.materials.clear(); o.data.materials.append(_painted(_read(os.path.join(S.film_dir, rel), 1200), S.sc.view_settings.view_transform))


def record():
    """the take JSON's `phones`: who holds one, from when to when, and what is on it"""
    from .core import S
    return json.loads(S.sc.get(KEY) or '[]')
