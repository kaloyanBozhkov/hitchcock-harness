"""Hooray (#275): cheer(2.0). Everybody's arms go up, no two alike, and confetti comes down. After the figures' poses and the shots.

    cheer(2.0)                                 everybody cheers from 2 s on, once, and confetti flies up from both sides and comes down slowly
    cheer(2.0, until=6.0, whom=['ANNA'])       one of them, on and on until about 6 s
    cheer(2.0, bits=0)                         without the confetti;   confetti(2.0, bits=300, ways=('top',)): the confetti alone

They play the movement `cheer`, so the film has to have it: tools/blender/movement.py use cheer --film <film>.
No bit is ever before a face, in no shot, and none goes through a body or lies on one: one that finds no way shrinks away first. The others come to lie on the floor and the furniture, and stay.
Nothing is simulated: each one's way is worked out once and keyed. fall() and plan() are plain Python: tools/previz/test_cheer.py."""
import math, random, sys
from . import looks, movements as M, pour as P, talk as K

__all__ = ['cheer', 'confetti']
COLOURS = '#f25f5c', '#ffd166', '#3dbfae', '#5aa9f0', '#f78fb3', '#9b7ede'
WAYS = 'sides', 'top'
SIZE, SHARE = (0.042, 0.026), 0.024      # m: a bit of paper; and it is this much of what the picture shows across at those who cheer, at least: in a wide shot it is larger
DRAG = 2.6                  # 1/s: how fast the air stops it
SINKS = (0.65, 1.15)        # m/s: how fast one comes down at last
SWAYS = (0.03, 0.09)        # m: from side to side, as it does
TUMBLES = (3.0, 8.0)        # rad/s
OUT = 0.5                   # s: all of them are out after this
TRIES = 40                  # for one, before it is left out
DEEP = (-1.2, 1.3)          # m: so far before those who cheer, and behind the last of them
GONE = 4                    # frames: one that would come before a face, and finds no other way, shrinks away over these
HOP, LONG = 0.06, 0.34      # m on a body 1 m high, and s: the small hops as they cheer
FACE = 1.15                 # so many times a head's own size stays free of them
LOW = 0.3                   # m: over the ground, they are thrown up from here at the lowest
CEILING = 0.16              # m: a place's bounds go so far over the underside of its ceiling, and a bit's own size
STEEP = 0.8                 # a bit lies as the ground there does, no steeper than this
ASIDE = 0.58, 0.6, 0.42     # arms (outward, forward, up): an arm that has a neighbour beside it is thrown up before the body
THIN = 0.004                # m: over the ground, so that a floor doesn't shimmer through


# ---------------------------------------------------------------- where each one is (plain Python)
def fall(start, push, sinks, s):
    """where one is s seconds after it was let go, thrown with push (m/s): the air stops the throw, and it sinks"""
    k = (1 - math.exp(-DRAG * s)) / DRAG; return start[0] + push[0] * k, start[1] + push[1] * k, start[2] + (push[2] + sinks) * k - sinks * s


def thrown(start, apex, sinks):
    """the push up that brings one so high at most"""
    lo, hi = 0.0, 60.0
    top = lambda v: fall(start, (0, 0, v), sinks, math.log((v + sinks) / sinks) / DRAG)[2]
    for _ in range(40): mid = (lo + hi) / 2; lo, hi = (mid, hi) if top(mid) < apex else (lo, mid)
    return lo


def plan(bits, first, view, faces, middle, under, body, bounds=None, ways=WAYS, fps=24, last=240, seed=1, size=SIZE[0]):
    """([one of: {frame: (place, how far it has tumbled)}, the frame it lies from (None: it never does), whether it is gone at its end, its colour's number, its axis], how many found no way). first: the frame
    they begin on; view(f), faces(f): as pour.py's plan(); middle: the point they come down round; under(x, y, z): how high the ground is there, seen from z (never from over the heads: a lamp up there holds none); body(x, y): whether somebody is"""
    r = random.Random('confetti %s' % seed); out = []; lost = 0; v = view(first); last_ = max([P.dot(P.sub(p, middle), P.unit((v[1][0], v[1][1], 0.0))) for p, _ in faces(first)] or [0.0]); away = P.seen(v, middle)[2]; wide, high = away * v[4], away * v[5]; roof = bounds[1][2] - CEILING if bounds else math.inf
    inside = lambda p: not bounds or all(bounds[0][i] + 0.05 < p[i] < bounds[1][i] - 0.05 for i in (0, 1))
    def one(way, slot, tries):
        begin = first + round(r.random() ** 1.6 * OUT * fps); sinks = r.uniform(*SINKS); deep = r.uniform(DEEP[0], last_ + DEEP[1]); flat = lambda u, d: P.add(P.add(middle, v[2], u), (v[1][0], v[1][1], 0.0), d)
        end = flat((v[4] * (away + deep)) * (slot if tries < TRIES * 0.8 else r.uniform(-1.05, 1.05)), deep)          # (above which place it comes down: all over the picture's width, in the back, too)
        if way == 'top': p = flat(0.0, deep); start = end[0], end[1], min(roof, p[2] + high + r.uniform(0.05, 0.5)); push = (r.uniform(-0.2, 0.2), r.uniform(-0.2, 0.2), 0.0)
        else:
            side = r.choice((-1, 1)); x, y, z = flat(side * (wide + 0.12), deep); x, y = (min(max(q, bounds[0][i] + 0.1), bounds[1][i] - 0.1) if bounds else q for i, q in enumerate((x, y))); start = x, y, max(z - 0.35 * high, under(x, y, z) + LOW); up = thrown(start, min(roof - r.uniform(0.0, 0.8), middle[2] + high * r.uniform(0.35, 1.05)), sinks); push = (end[0] - start[0]) * DRAG, (end[1] - start[1]) * DRAG, up
        sway, turns, phase, way_ = r.uniform(*SWAYS), r.uniform(*TUMBLES), r.uniform(0, math.tau), r.uniform(0, math.tau); path = {}; lies = None; gone = False; tilt = 0.0, 0.0
        for f in range(begin, last + 1):
            s = (f - begin) / fps; x, y, z = fall(start, push, sinks, s); k = sway * min(1.0, 1.5 * s) * math.sin(2.4 * s + phase); p = x + k * math.cos(way_), y + k * math.sin(way_), z; shown = P.seen(view(f), p); ground = under(p[0], p[1], min(z, middle[2]) + 0.05) + THIN
            if z <= ground:                                      # (round as a cushion is, or flat as a floor: its four sides on it)
                e = 0.45 * size; w, o, s_, n = (under(p[0] + a * e, p[1] + b * e, min(z, middle[2]) + 0.05) for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1))); tilt = (o - w) / 2 / e, (n - s_) / 2 / e
                if max(map(abs, tilt)) > STEEP: return None      # (over an edge)
                p = p[0], p[1], max(ground, (o + w) / 2 + THIN, (n + s_) / 2 + THIN); lies = f
            if not inside(p): return None
            if P.covers(view(f)[0], faces(f), p, size):
                if tries < TRIES / 2 or len(path) < fps: return None
                gone = True; break                            # (it was in the air for a second: it is gone before it gets there)
            if shown[2] < 0.6 and abs(shown[0]) < v[4] and abs(shown[1]) < v[5] or body(p[0], p[1]): return None          # (right before the lens it would be a wall)
            path[f] = p, turns * s
            if lies is not None:
                if any(P.covers(view(q)[0], faces(q), p, size) for q in range(f, last + 1, 3)): return None
                break
        return dict(path=path, lies=lies, gone=gone, tilt=tilt, colour=r.randrange(1 << 16), axis=(math.cos(way_), math.sin(way_), 0.0), turn=phase) if path else None
    for i in range(bits):
        slot = 2.1 * ((i * 0.618034 + r.random() / bits) % 1) - 1.05          # (evenly over the width, whatever finds no way)
        got = next((q for q in (one(ways[i % len(ways)], slot, k) for k in range(TRIES)) if q), None)
        if got: out.append(got)
        else: lost += 1
    return out, lost


# ---------------------------------------------------------------- in Blender
def _number(v): return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
def _stop(name, why): sys.exit('previz kit: %s(): %s' % (name, why))


def confetti(t, bits=220, ways=WAYS, colours=None, size=1.0, seed=1):
    """bits of paper in the air from t on (the module's doc). ways: 'sides', thrown up from both; 'top', let fall. Returns the objects"""
    import bpy
    from mathutils import Matrix, Quaternion, Vector
    from .cameras import SHOTS
    from .core import F, S, sec, set_interp
    from .figures import FIGS, clear_probes, fig_objects
    from .picture import rgb
    no = lambda why: _stop('confetti', why); ways = (ways,) if isinstance(ways, str) else tuple(ways or ())
    if not _number(t) or not 0 <= t < S.dur: no('%r is no time of the scene, 0 to %.2f' % (t, S.dur))
    if isinstance(bits, bool) or not isinstance(bits, int) or not 1 <= bits <= 600: no('bits is a number from 1 to 600 (got %r)' % (bits,))
    if not ways or any(w not in WAYS for w in ways): no('ways are any of %s (got %r)' % (', '.join(WAYS), ways))
    if not _number(size) or not 0 < size <= 5: no('size is more than 0, and 5 at most (got %r)' % (size,))
    try: paints = [rgb(c) for c in colours or COLOURS]
    except ValueError as e: no(e)
    if not SHOTS: no('say it after the shots: it keeps the faces free as each of them sees them')
    names = [n for n in FIGS if FIGS[n].get('arm') is not None]; on, view, head = P.watched(names); f0 = F(t); S.sc.frame_set(F(min(t + 1.0, S.dur)));          # (as they stand once their arms are up)
    bpy.context.view_layer.update()
    people = {o.name for o in fig_objects()} | {o.name for o in S.sc.objects if o.get('character')}; under = P._under([o for o in S.sc.objects if o.name not in people])[0]; whom = P._under([o for o in S.sc.objects if o.name in people])[0] if people else lambda *a: 0.0
    faces = lambda f: [((x, y, z), FACE * r_) for (x, y, z), r_, _ in head(f).values()]; heads = [b[0] for b in head(f0).values()]; v = view(f0); middle = tuple(sum(p[i] for p in heads) / len(heads) for i in range(3)) if heads else P.add(v[0], v[1], 2.5)
    size *= max(1.0, SHARE * 2 * v[4] * P.seen(v, middle)[2] / SIZE[0])
    ones, lost = plan(bits, f0, view, faces, middle, under, lambda x, y: whom(x, y, 9.0) > 0.02, getattr(S.room, 'bounds', None), ways, S.fps, F(S.dur), seed, SIZE[0] * size); w, h = (q * size / 2 for q in SIZE); sheets = []; made = []
    for i, c in enumerate(paints): s = P._Shape(); s.put([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [(0, 1, 2, 3)], tuple(float(q) for q in c)); sheets.append(s.mesh('confetti-%d' % i, None, 0.0))
    for i, q in enumerate(ones):
        o = bpy.data.objects.new('confetti-%d' % (i + 1), sheets[q['colour'] % len(sheets)]); S.sc.collection.objects.link(o); o['hh_poured'] = True; o.visible_shadow = False; o.rotation_mode = 'QUATERNION'; first, end = min(q['path']), max(q['path']); flat = Vector((0, 0, 1)).rotation_difference(Vector((-q['tilt'][0], -q['tilt'][1], 1))) @ Quaternion((0, 0, 1), q['turn']); was = None
        for f, (p, turn) in q['path'].items():
            if (f - first) % 2 and f != end: continue
            k = Quaternion(Vector(q['axis']), turn) @ flat if f != q['lies'] else flat; k = -k if was and was.dot(k) < 0 else k; was = k; o.location, o.rotation_quaternion = p, k; o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_quaternion', frame=f)
        if q['gone']:
            for f, k in ((max(first, end - GONE), 1.0), (end, 1e-3)): o.scale = (k,) * 3; o.keyframe_insert('scale', frame=f)
        set_interp(o, 'LINEAR')
        for f, off in ((0, True), (first, False), *([(end, True)] if q['gone'] else [])): o.hide_render = off; o.keyframe_insert('hide_render', frame=f)
        set_interp(o, 'CONSTANT', 'hide_render'); made.append(o)
    clear_probes(); print('previz kit: confetti: %d bits from %.2f s%s' % (len(made), t, '; %d left out: they would be before a face, or in somebody. A wider shot has more room' % lost if lost else '')); return made


def beside(P, others):
    """how the movement is changed for one who has somebody beside it, near enough for the arms to meet (talk.py's beside()): that arm goes up before the body, not to the side"""
    near = [n for n, x in (('hand', 1), ('other', -1)) if any(o[0] * x > 0 and abs(o[0]) < 2 * (P['shoulder_x'] + 0.95 * P['arm']) and abs(o[1]) < P['arm'] for o in others)]
    def tune(data): return dict(data, moments=[{k: dict(v, at=[*ASIDE[:2], ASIDE[2] - 0.62 + v['at'][2]]) if k in near and v.get('at') and v['at'][2] > 0.3 else v for k, v in m.items()} for m in data['moments']])
    return tune if near else None


def hop(s, high):
    """how high one is s seconds into the hops: up and down, each LONG, the feet or the seat down in between"""
    return 4 * high * (u := (s % LONG) / LONG) * (1 - u)


def _hop(n, t, until):
    """the whole figure, over what it does: its place goes up and down for as long as the arms are up"""
    from .core import F, S, fcurve, sec
    from .figures import FIGS
    root = FIGS[n]['arm']; begin = t + 0.55; times = max(1, round(((until or t + 2.7) - 0.6 - begin) / LONG)); f0, f1 = F(begin), min(F(S.dur), F(begin + times * LONG)); curves = [fcurve(root, 'location', i) for i in range(3)]; high = HOP * FIGS[n].get('height', 1.0)
    at = lambda f: tuple(c.evaluate(f) if c else v for c, v in zip(curves, still)); still = tuple(root.location); scene = {f: at(f) for f in range(*M._reach(curves, f0, f1))}
    M._key(root, 'location', curves, {f: (*scene[f][:2], scene[f][2] + hop(sec(f) - begin, high)) for f in range(f0, f1) if f in scene}, scene)


def cheer(t, until=None, whom=None, bits=220, spread=0.25, hops=True, seed=1, **more):
    """everybody cheers from t on, and confetti comes down (the module's doc). until: on and on, to about then. whom: a figure or a list, left out everybody.
    spread: how long after the first the last one's arms go up. hops: they jump a little for joy, on their feet or their seat. bits: how many bits of confetti, 0 for none; ways, colours, size: confetti()'s. Returns {name: when it is done}"""
    from .core import S
    from .figures import FIGS, _body, _clips, _fig
    names = looks._asked(whom, [n for n in FIGS if FIGS[n].get('arm') is not None]); lost = [n for n in names if n not in FIGS]
    if lost or not names: _stop('cheer', 'nobody cheers: there is no %s in the scene' % (', '.join(map(str, lost)) or 'figure'))
    if not _number(t) or not 0 <= t < S.dur or until is not None and not (_number(until) and until > t): _stop('cheer', 't is a second of the scene, 0 to %.2f, and until a later one (got %r to %r)' % (S.dur, t, until))
    if not _number(spread) or spread < 0: _stop('cheer', 'spread is 0 or more (got %r)' % (spread,))
    if isinstance(bits, bool) or not isinstance(bits, int) or not 0 <= bits <= 600: _stop('cheer', 'bits is a number, 0 for none, 600 at most (got %r)' % (bits,))
    r = random.Random('cheer %s' % seed); up = [n for n in names if not _clips.is_own(n)]; begin = looks.starts([r.random() for _ in up], t, spread, seed); out = {}
    for n in names if hops else ():                          # (before the arms: they are measured on the body as it goes)
        _hop(n, begin[up.index(n)] if n in up else t, until)
    for n, a in zip(up, begin): out[n] = M.play(n, a, 'cheer', side='L', size=r.uniform(0.95, 1.1), speed=r.uniform(0.92, 1.1), until=until, over_head=True, tune=beside(_body(_fig(n)[0]), K.beside(_fig(n)[0], a)))
    if len(up) < len(names): print('previz kit: cheer(): %s has no arms to raise: play() a movement of its own' % ', '.join(n for n in names if n not in up))
    if bits: confetti(t, bits, seed=seed, **more)
    return out
