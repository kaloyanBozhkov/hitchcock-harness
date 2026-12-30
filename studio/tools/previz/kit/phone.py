"""Somebody holds a phone in both hands, with a real picture on it (#275): your app, a message, a photo. After the figure's pose and its talk, and after the shots.

    phone('ANNA', 'pictures/app.png')                         from the start to the end, the screen to us
    phone('ANNA', 'pictures/app.png', t=2.0, until=5.0)       the hands come up, the phone is there, and both go again
    phone('ANNA', [(0, 'pictures/a.png'), (3.2, 'pictures/b.png')])      what is on it changes at 3.2 s
    phone('ANNA', 'pictures/app.png', to='self')              turned to its own eyes, which look down at it

The picture is a file of the film's, upright; the phone takes its shape, and it shines by itself, in its own colours whatever the light. The phone is before the chest and
under the chin, as near as the arms are long, and turns with the body; hands that are asked for something else meanwhile (a play()) come off it. A shot that cuts it is named.
held(), where it is and where the hands are, is plain Python: tools/previz/test_phone.py. The arms are movements.py's."""
import json, math, os, sys
from . import body, looks, movements as M, talk as K

__all__ = ['phone']
WIDE = 0.105                    # body units: how wide it is. Larger than a real one (0.076): we are to read it
SHAPES = (1.5, 2.3)             # as much higher than wide it is, at least and at most: a picture of another shape is cut
DEEP, EDGE, ROUND = 0.011, 0.045, 0.14      # body units: how thick; of its width: the frame round the screen, and its corners
ASIDE, UP, DOWN = 35.0, 30.0, 12.0          # deg: as far as it is turned to the lens, to a side, up and down
CHIN, LOW = 0.03, (0.12, 0.25)  # body units: free under the chin; arms: at least so far under the shoulders is its top (a cube's arms are straight: lower)
GRIP, MOST = 0.8, 2.2           # of a hand's thickness: so much of each is behind it; and how many times wider it gets at most for arms that don't come together
NEAREST, FARTHEST = 0.05, (0.42, 1.0)       # body units, and of an arm: before the chest
REACH = 0.88, 1.0               # of an arm: farther out the hands don't hold it (a cube's arms are always straight)
HANDS, HOLD = 0.3, (-0.3, 0.2)  # arms: the hands are about so far under the shoulders; of its height: and on it at most so far over its middle, and under it
COMES, GOES = 0.55, 0.5         # s: the hands on their way up, and down
SPRING = 0.3, 0.7, 1.04, 1.02, 1.0          # how large it is as it comes, a frame each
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


def facing(way):
    """(the way the screen looks, its right, its up) as near to way as a phone in two hands is turned"""
    yaw = K._clip(math.degrees(math.atan2(way[0], -way[1])), -ASIDE, ASIDE); pitch = K._clip(math.degrees(math.atan2(way[2], math.hypot(way[0], way[1]))), -DOWN, UP)
    a, b = math.radians(yaw), math.radians(pitch); n = math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b); r = math.cos(a), math.sin(a), 0.0; return n, r, M._cross(n, r)


def along(axes, a, b, wide):
    """the axes as the hands at a (the left one) and b let it stand: those that stay apart, thick arms, hold it by its edges, so it lies in the line between them"""
    d = K._sub(a, b)
    if math.hypot(*d[:2]) < 0.6 * wide: return axes
    side = axes[1] if axes[1][0] > 0 else K._mul(axes[1], -1); by = math.atan2(d[1], d[0]) - math.atan2(side[1], side[0]); return tuple((v[0] * math.cos(by) - v[1] * math.sin(by), v[0] * math.sin(by) + v[1] * math.cos(by), v[2]) for v in axes)


def held(P, wide, high, to, own=False, at=(0.0, 0.0)):
    """{at: its middle, axes: the way its screen looks, its right and its up, tips, poles: each hand's, short: how far (body units) the arms are too short}. to: the point it is turned
    to (own: the figure's eyes, so it lies flatter). at: moved so far to the figure's left and up. The hands are behind it, the fingers under its middle, the palms at its edges"""
    torso = K.regions(P)[0]; sh = {s: body.shoulder(P, s) for s in 'LR'}; arm = P['arm']; r = K.thick(P, 'hand'); front = torso['half'][1] - torso['c'][1]; cube = bool(P.get('rigid')); best = None
    for i in range(20):
        far = max(NEAREST, FARTHEST[cube] * arm * (1 - i / 19)); c = [at[0], -(front + far), min(K.chin(P) - CHIN, sh['L'][2] - (LOW[cube] + 0.25 * (own and cube)) * arm) + at[1]]; n, right, up = _flat(K._sub(to, c)) if own else facing(K._sub(to, c)); c[2] -= high / 2 * up[2]
        n, right, up = _flat(K._sub(to, c)) if own else facing(K._sub(to, c))
        down = K._clip(c[2] - sh['L'][2] + HANDS * arm, HOLD[0] * high, HOLD[1] * high); side = right if right[0] > 0 else K._mul(right, -1); tips = {s: K._add(K._add(K._add(c, K._mul(side, x * 0.16 * wide)), K._mul(up, -down)), K._mul(n, -(DEEP / 2 + 0.9 * r))) for s, x in (('L', 1), ('R', -1))}
        short = max(max(0.0, math.dist(tips[s], sh[s]) - REACH[cube] * arm) for s in 'LR')
        if best is None or short < best['short'] - 1e-9: best = dict(at=tuple(c), axes=(n, right, up), tips=tips, short=short, poles={s: (sh[s][0] + x * 0.9 * arm, sh[s][1] - 0.1 * arm, sh[s][2] - 0.9 * arm) for s, x in (('L', 1), ('R', -1))})
        if short <= 0: break
    return best


def _flat(way):
    """facing() of a phone one reads oneself: it looks up and back at the eyes"""
    b = K._clip(math.degrees(math.atan2(way[2], abs(way[1]))), 35.0, 70.0); b = math.radians(b); n = 0.0, math.cos(b), math.sin(b); r = -1.0, 0.0, 0.0; return n, r, M._cross(n, r)


# ---------------------------------------------------------------- in Blender
def _stop(why): sys.exit('previz kit: phone(): %s' % why)


def _pictures(screen, t):
    """[(from when, the file in the film's folder, how wide and how high it is)]"""
    import bpy
    from .core import S
    rows = [(t, screen)] if isinstance(screen, str) else sorted(((float(a), str(b)) for a, b in screen), key=lambda q: q[0]) if isinstance(screen, (list, tuple)) and screen and all(isinstance(q, (list, tuple)) and len(q) == 2 for q in screen) else _stop('what is on it is a picture\'s path, or a list of (second, path) (got %r)' % (screen,)); out = []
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


def phone(fig, screen, t=0.0, until=None, to='us', size=1.0, at=(0.0, 0.0)):
    """fig holds a phone in both hands from t to until (the module's doc). to: 'us', its screen to the lens of the shot on then; 'self', to its own eyes. size: times the normal one.
    at: moved so far to the figure's left and up, in arms. Returns the phone's empty"""
    import bpy
    from mathutils import Matrix, Vector
    from .cameras import SHOTS, cam_state
    from .core import F, S, mat, sec, set_interp, show
    from .figures import FIGS, _body, _clips, _fig, clear_probes
    from .picture import rgb
    from .pour import _line
    who = looks._name(fig)
    if who not in FIGS: _stop('there is no %s in the scene (there are: %s)' % (who, ', '.join(FIGS) or 'none'))
    if _clips.is_own(who): _stop('%s has no hands for it' % who)
    if not isinstance(t, (int, float)) or not 0 <= t < S.dur or until is not None and not (isinstance(until, (int, float)) and until > t + COMES): _stop('t is a second of the scene, 0 to %.2f, and until at least %.2f s later (got %r to %r)' % (S.dur, COMES, t, until))
    if to not in ('us', 'self'): _stop('to is \'us\' or \'self\' (got %r)' % (to,))
    if not 0.5 <= size <= 3: _stop('size is 0.5 to 3 (got %r)' % (size,))
    if not SHOTS: _stop('say it after the shots: its screen is turned to the lens')
    arm = _fig(who)[0]; P = dict(_body(arm), others=K.beside(arm, t)); up = t if t <= 0 else t + COMES; rows = _pictures(screen, up); wide = WIDE * size; high = wide * shape(*rows[0][2]); f0 = F(t) - (1 if t <= 0 else 0); last = min(until, S.dur) if until is not None else None
    B = M._Body(arm, P, max(1, f0)); there = F(up); q = next((q for q in SHOTS if F(q['t0']) <= there < F(q['t1'])), SHOTS[-1]); inside = lambda p: tuple(B.back(B.torso(there), B.world(there).inverted() @ Vector(p)))
    eyes = K._add(body.bones(P)['neck'][0], looks.eyes(P, 0.0, 25.0)[0]); aim_ = eyes if to == 'self' else inside(cam_state(q, max(up, q['t0']))[0])
    end = S.dur + 1.0; on, off = (t - COMES, t) if t <= 0 else (t, up), (last, last + GOES) if last is not None else (end, end + GOES); ts = [up]
    track = lambda v: [(ts, [((x,), (0.0,)) for x in v], on, off)]; stop = min(off[1], end); most = MOST * wide
    for _ in range(6):                                       # (thick arms, or a belly: the hands don't come as near to each other as the phone is wide, so it gets wider)
        g = held(P, wide, high, aim_, to == 'self', tuple(v * P['arm'] for v in at)); n = g['axes'][0]; parts = {s: track((*g['tips'][s], *g['poles'][s], 0.0, *n, 1.0, 0.0, 1.0, 0.0)) for s in 'LR'}
        if to == 'self': turn, nod = looks.aim(P, K._sub(g['at'], body.bones(P)['neck'][0])); parts['head'] = track((min(nod, 18.0 if P.get('rigid') else looks.NOD), turn, 0.0, 1.0))          # (a cube's chin would go through its chest)
        plan_ = dict(P=P, side='R', t0=t, t1=stop, speed=1.0, cuts=(), parts=parts, short=False, reaches=False, touches=[]); moved = {}; X = B.pose(plan_, max(1, there), moved, M.AS_IS); X = {s: B.back(X['torso'], X['targets'][s][0]) for s in 'LR'}; apart = (X['L'] - X['R']).length + 2 * GRIP * K.thick(P, 'hand')
        if apart <= wide * 1.02 or wide >= most: break
        wide = min(most, apart); high = wide * shape(*rows[0][2])
    g['axes'] = along(g['axes'], X['L'], X['R'], wide); f1 = F(stop); first = max(1, there - 2 if t > 0 else 1); gone = min(F(last) if last is not None else F(S.dur), F(S.dur))
    root = bpy.data.objects.new('phone-%s-%d' % (who, len(MADE) + 1), None); S.sc.collection.objects.link(root); root.empty_display_size = 0.05; root.rotation_mode = 'QUATERNION'; k = arm.scale[0]; was = None; ink, line = _line(q); line *= (Vector(cam_state(q, max(up, q['t0']))[0]) - B.world(there) @ Vector(g['at'])).length / k
    mesh, ring = _made(root.name, wide, high, (ink, line)); case = bpy.data.objects.new(root.name + '-case', mesh); S.sc.collection.objects.link(case); case.parent = root; case['hh_poured'] = True; axes = Matrix([g['axes'][1], g['axes'][2], g['axes'][0]]).transposed(); off_ = Vector(g['at']) - (Vector(g['tips']['L']) + Vector(g['tips']['R'])) / 2; sheets = []
    for f in range(first, gone + 1):
        X = B.pose(plan_, f, moved, M.AS_IS); D = X['torso']; R = D[0] @ D[1]; tips = [X['targets'][s][0] for s in 'LR']; W = B.world(f); p = W @ ((tips[0] + tips[1]) / 2 + R @ off_); turn = (W.to_3x3().normalized() @ R @ axes).to_quaternion(); turn = -turn if was and was.dot(turn) < 0 else turn; was = turn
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
    if first > 1: [show(o, 0, False) for o in (case, sheets[0])]; [show(o, sec(first), True) for o in (case, sheets[0])]
    if gone < F(S.dur): [show(o, sec(gone + 1), False) for o in (case, sheets[-1])]
    B.write(plan_, moved, M.AS_IS, f0, f1); M.PLAYED.setdefault(who, []).append(dict(t0=t, t1=stop, frames=(f0, f1), name='phone()', hands=['L', 'R'], file=None, touches=[])); clear_probes()
    S.sc[KEY] = json.dumps(record() + [dict(who=who, t=[round(up, 3), round(last if last is not None else S.dur, 3)], screens=[dict(t=round(max(a, up), 3), picture=rel) for a, rel, _ in rows])])
    print('previz kit: %s holds a phone from %.2f s%s: %s' % (who, up, '' if last is None else ' to %.2f s' % last, ', '.join(rel for _, rel, _ in rows)))
    if g['short'] > 0.01: print('previz kit: WARN phone(): the arms of %s are %.0f cm too short to hold it there: smaller (size=), or nearer (at=)' % (who, 100 * k * g['short']))
    beside = (apart - wide) / 2 - (GRIP + 1) * K.thick(P, 'hand')
    if beside > 0.02: print('previz kit: WARN phone(): the hands of %s stay %.0f cm beside it: its arms don\'t come together before its chest. A larger one (size=)' % (who, 100 * k * beside))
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
