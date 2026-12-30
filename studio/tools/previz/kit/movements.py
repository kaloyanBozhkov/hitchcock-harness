"""A movement by name, over whatever the person does (#175): a wave, from the film's own $FILM/previz/movements/<name>.json.

    play('BAKER', 2.0, 'wave')                                  after its stand, sit, walk and talk, and after the shots
    play('BAKER', 2.0, 'wave', side='L', size=0.7, speed=1.2)   the left hand, smaller, quicker
    play('BAKER', 2.0, 'wave', until=6.0)                       its loop again and again, until about then

The file says where hands, body and head go, measured on whoever plays it (its home, its check and its library:
tools/blender/movement.py). play() has two steps, the first plain Python (tools/previz/test_movements.py runs it outside Blender):
  1. plan(): the movement on this body, on the scene's clock: a track a part of the body, smooth through its moments, and how much
     of it is on (it eases in over what is there, and back out).
  2. the keys: on each frame of its stretch the pose the scene has there is read, the movement mixed in, and written again. Its first and
     its last frame are the scene's own, and so is every frame before and after, and every part it doesn't name.
The spine's and the head's angles are added to what the person does, so a face on the lens stays on it; the hands are the movement's. They go
round the body by talk.py's rules (settle(), smoothed), in arm lengths, so one file fits short arms and a big head. Rigid parts
come apart at a bent joint, so a cube body plays a place in the air with a straight arm, and leans whole, about the hips.
A movement that says what it feels calls feel() (moods.py) for its own length: a feel() after the play() wins.
The previz and the beauty pass key alike. What the format holds and play() can't do yet stops with a line: a hand on something, the legs,
a prop, a partner."""
import contextlib, importlib.util, io, json, math, os, sys
from . import body, moods, talk as K
from .talk import _add, _sub, _mul, _len, _mix, _unit, ease

SIZES, SPEEDS = (0.5, 1.5), (0.5, 2.0)
POLE = (0.8, 0.2, -0.9)       # where the elbow points when the file doesn't say (arms from the shoulder: outward, forward, up)
UP = 0.9                      # a hand this much on is the movement's: the shot has to hold it whole
AS_IS = (0.0, 0.0, 1.0)       # how a shot may move a hand's places to hold it clear of the head: arms inward (and half of it forward; under 0 outward), arms down (a straight arm: up, nearer to upright; under 0 down), and how much of its way from side to side is left
_shifts = lambda low, out=-3, down=1: sorted(((i * 0.06, d * 0.08, n) for i in range(out, 7) for d in range(low, 6) for n in (1.0, 0.75, 0.55)), key=lambda v: (abs(v[0]) + down * abs(v[1]) + 0.4 * (1 - v[2]), v))
SHIFTS = {False: _shifts(0), True: _shifts(-5), 'long': _shifts(0, -8, 3)}      # by whether the arm is a cube body's; beside a long head, as wide as the shoulders, rather outward than down
FACE = {'brow': (0.1, 0.35), 'mouth': (0.1, -0.55), 'cheek': (0.55, -0.35)}      # places on a head: outward (in half heads), and up from the eyes (in the way from the eyes to the chin)
TORSO = {'chest': (0.25, 0.75), 'belly': (0.2, 0.3), 'side': (0.75, 0.5)}      # and on a torso, up from the hips to the shoulders (side: where one holds one's ribs, laughing)
ALONG = {'palm': 0.5, 'fingers': 0.9}      # where along a hand it touches
THIN = 0.4                    # of a palm's thickness: a round hand's fingertips
LIFT = 0.12                   # arms: how far off its place on the body a hand comes in and goes, before it is laid on it and after
NEAR = 0.02                   # body units: a hand this near its place touches it
PAST = 0.02                   # of the picture: a head this much farther past its edge than the scene has it is said
LEFT = 0.45                   # of a hand's way in the movement: with less of it left, by a shot or a body in its way, it doesn't read
JUMP = 0.05                   # body units a hand's speed changes by from one frame to the next, at most: a play that is quicker is slowed (take_check.py's limit is 0.055)
RAISED = 0.3                  # of a play's size goes into how high the hand is held, all of it into its way from side to side
PALM = 80                     # deg: the farthest a hand is turned on its arm for its palm to face where the file says (a straight cube arm turns whole)
OTHER = {'L': 'R', 'R': 'L'}
_M = []


def _cross(a, b): return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def files():
    """tools/blender/movement.py, the movement file's one home (imported once, by its path, as cast.py does model.py)"""
    if not _M:
        spec = importlib.util.spec_from_file_location('previz_movement', os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'blender', 'movement.py'))
        m = importlib.util.module_from_spec(spec); was = list(sys.path); spec.loader.exec_module(m); sys.path[:] = was; _M.append(m)
    return _M[0]


# ---------------------------------------------------------------- 1. the plan
def slopes(ts, vs):
    """how fast a track goes through each of its values: straight on where it goes one way, at rest where it turns and at its ends, so it
    never goes past a value it was given (Fritsch and Carlson's)"""
    d = [(b - a) / (u - t) for a, b, t, u in zip(vs, vs[1:], ts, ts[1:])]
    return [0.0] + [0.0 if a * b <= 0 else 3 * (h + k) / ((2 * k + h) / a + (k + 2 * h) / b) for a, b, h, k in zip(d, d[1:], (u - t for t, u in zip(ts, ts[1:])), (u - t for t, u in zip(ts[1:], ts[2:])))] + [0.0]


def through(ts, vs, ms, t):
    """the track's value at t"""
    if t <= ts[0]: return vs[0]
    if t >= ts[-1]: return vs[-1]
    i = next(i for i in range(1, len(ts)) if t <= ts[i]); h = ts[i] - ts[i - 1]; u = (t - ts[i - 1]) / h
    return (1 + 2 * u) * (1 - u) ** 2 * vs[i - 1] + u * (1 - u) ** 2 * h * ms[i - 1] + u * u * (3 - 2 * u) * vs[i] + u * u * (u - 1) * h * ms[i]


def unrolled(moments, loop, times):
    """the moments with those of the loop said this many times, and by how much what follows it is later"""
    if times < 2: return list(moments), 0.0
    a, b = loop; again = [m for m in moments if a < m['t'] <= b + 1e-9]; late = (times - 1) * (b - a)
    return ([m for m in moments if m['t'] <= b + 1e-9] + [dict(m, t=m['t'] + i * (b - a)) for i in range(1, times) for m in again]
            + [dict(m, t=m['t'] + late) for m in moments if m['t'] > b + 1e-9]), late


def place(P, side, name):
    """a named place on this body, on the hand's side: (its point on the skin, the way out of the body there), body coords at rest: P's `places`, those measured on
    its model (measured()), else worked out on the kit's rounded boxes. A face is measured from its eyes: they lie on it, and it goes as far down to the chin as the head does"""
    if (side, name) in P.get('places', ()): return P['places'][side, name]
    torso, _, head = K.regions(P); x = 1 if side == 'L' else -1; sh, hip = P['shoulder_h'], P['hip_h']; joint = body.bones(P)['head'][0]; up, fwd = P['eyes']; eye = joint[2] + up; face = eye - (head['c'][2] - head['half'][2])
    def front(R, px, z, k=1.0):
        d = (px - R['c'][0]) / R['half'][0], (z - R['c'][2]) / R['half'][2]; n = R['n']; y = R['half'][1] * k * max(0.05, 1 - abs(d[0]) ** n - abs(d[1]) ** n) ** (1 / n)
        way_ = (0.0, -1.0, 0.0) if P.get('rigid') else _unit((d[0] / R['half'][0], -y / R['half'][1] ** 2, d[1] / R['half'][2])); return (px, R['c'][1] - y, z), way_
    if name in FACE:
        k = (fwd - joint[1] + head['c'][1]) / (head['c'][1] - front(head, joint[0], eye)[0][1]); out, high = FACE[name]; high = 0.0 if name == 'brow' and K.long_head(P) else high      # (over its eyes a snout is its top)
        return front(head, head['c'][0] + x * out * head['half'][0], eye + high * face, k)
    if name == 'hip': return (x * torso['half'][0], torso['c'][1], hip + 0.1 * (sh - hip)), (float(x), 0.0, 0.0)
    out, high = TORSO[name]; return front(torso, x * out * torso['half'][0], hip + high * (sh - hip))


def measured(film, key, P, data):
    """P with the places the movement touches where the skin of the figure's own model has them"""
    from . import skin
    every = [m for k in ('moments', 'short', 'long') for m in data.get(k) or ()]; asked = {(s, h['on']) for m in every for h in (m.get('hand'), m.get('other')) if h and h.get('on') for s in 'LR'}
    trees = skin.surfaces(film, key) if asked else None; tree = lambda name: (trees or {}).get('head' if name in FACE else 'torso')
    return dict(P, places={(s, n): skin.place(tree(n), *place(P, s, n), n) for s, n in sorted(asked) if tree(n)}) if trees else P


def deep(P, with_='palm'):
    """how far the middle of a hand is from a place it touches (body units): as thick as the hand is, a cube one to its edge, which way round it comes; fingertips are thinner than the palm (THIN)"""
    e = (P.get('extents') or {}).get('hand.L'); return math.hypot(e['right'], e['front']) if P.get('rigid') and e and e['vertices'] else K.thick(P, 'hand') * (THIN if with_ == 'fingers' else 1.0)


def _values(P, part, side, m, size):
    """a moment's part as the numbers of its track. A hand's: its place and its elbow's pole (body coords, the torso at rest), wrist, the way its palm
    faces and whether that is said, whether the place rides on the head, how far along the hand it is (0 the wrist, 1 the fingertips), whether it is a touch"""
    if part == 'hand':
        sh = body.shoulder(P, side); x = 1 if side == 'L' else -1; at = lambda o, c=sh: (c[0] + x * o[0] * P['arm'], c[1] - o[1] * P['arm'], c[2] + o[2] * P['arm'])
        palm = (x * m['palm'][0], -m['palm'][1], m['palm'][2]) if m['palm'] else None; to, more = at(m['at']) if m.get('at') else None, (0.0, 1.0, 0.0)
        if m.get('on'):
            to, out = place(P, side, m['on']); to = _add(at(m['off'] or (0.0, 0.0, 0.0), to), _mul(out, deep(P, m['with']))); palm = palm or _mul(out, -1); more = (1.0 if m['on'] in FACE else 0.0, ALONG[m['with']], 1.0)
        return (*to, *at(m['elbow']), 0.0 if P.get('rigid') else m['wrist'], *((*palm, 1.0) if palm else (0.0,) * 4), *more)
    x = 1 if side == 'L' else -1; own = (1.0 if m['own'] else 0.0,) if part == 'head' else ()
    return (size * m['nod' if part == 'head' else 'lean'], size * x * m['turn'], -size * x * m['tilt']) + own      # (+ forward, to its left, to its right: the kit's)


def _sized(P, side, tips, size):
    """a hand's places, their way about their own middle this much of what it is, and the middle itself a little nearer to where a hand hangs,
    or farther; inside the arm's reach"""
    x = 1 if side == 'L' else -1; home = body.hand(P, 'side', x, body.HANDS['side'](x)[0]); mid = tuple((min(c) + max(c)) / 2 for c in zip(*tips)); to = _mix(home, mid, 1 + RAISED * (size - 1))
    return [K.reach(P, side, _add(to, _mul(_sub(p, mid), size)), K.IN_REACH) for p in tips]


def _all_sized(P, side, vs, size):
    """a hand's values with its places in the air sized: a touch is where it is, whatever the size"""
    free = iter(_sized(P, side, [v[:3] for v in vs if not v[13]], size)) if any(not v[13] for v in vs) else iter(()); return [v if v[13] else (*next(free), *v[3:]) for v in vs]


def plan(P, data, side, t0, size=1.0, speed=1.0, until=None, cuts=(), leave=()):
    """a movement on the body P, with the hand side, from t0: {t0, t1, parts: {'spine' | 'head' | 'L' | 'R': its stretches}}. A stretch:
    (ts, its track's values and slopes a number, on: when it begins and is all there, off: when it begins to go and is gone). cuts: when the shot changes.
    leave: parts left to the scene"""
    loop = data.get('loop'); length = data['length']; times = 1; speed /= math.sqrt(max(1.0, size))      # (a longer way takes longer: the hand is as quick)
    if until is not None: times = max(1, round(1 + ((until - t0) * speed - length) / (loop[1] - loop[0])))
    moments, late = unrolled(data['moments'], loop, times); clock = lambda t: t0 + t / speed; t1 = clock(length + late)
    laid = any(h and h.get('on') for m in moments for h in (m.get('hand'), m.get('other')))      # (the head comes to the hand as far as it has to, whatever the size)
    fade_in, fade_out = data.get('in', 0.25) / speed, data.get('out', 0.35) / speed; parts = {}
    defaults = {'hand': dict(elbow=POLE, palm=None, wrist=0.0, off=None, **{'with': 'palm'}), 'spine': dict(lean=0, turn=0, tilt=0), 'head': dict(nod=0, turn=0, tilt=0, own=False)}
    for name, key in (('hand', side), ('other', OTHER[side]), ('spine', 'spine'), ('head', 'head')):
        if name in leave: continue
        part = 'hand' if name in ('hand', 'other') else name; said = dict(defaults[part]); run = []; out = []
        def close(gone=None):
            """a stretch ends: with the movement, or let go of at gone"""
            if not run: return
            ts = [t for t, _ in run]; vs = [v for _, v in run]; vs = _all_sized(P, key, vs, size) if part == 'hand' else vs; cols = list(zip(*vs)); on = max(t0, ts[0] - fade_in); off = t1 - fade_out if gone is None else gone
            out.append((ts, [(c, slopes(ts, c)) for c in cols], (on, on + fade_in), (off, off + fade_out))); run.clear()
        for m in moments:
            if name not in m: continue
            if m[name] is None: close(clock(m['t'])); said = dict(defaults[part]); continue
            said = {**{k: v for k, v in said.items() if k not in ('at', 'on') or name not in ('hand', 'other')}, **m[name]}; run.append((clock(m['t']), _values(P, part, key if part == 'hand' else side, said, 1.0 if laid else size)))
        close()
        if out: parts[key] = out
    return dict(P=P, side=side, t0=t0, t1=t1, speed=speed, cuts=tuple(cuts), parts=parts, short=data['moments'] is data.get('short'), reaches=short_of(P, side, data['moments'])[0] <= NEAR, touches=touches(side, moments, clock))


def part_at(stretches, t):
    """[(how much of it is on, its numbers)] of a part's stretches at t"""
    return [(ease((t - on[0]) / (on[1] - on[0])) * (1 - ease((t - off[0]) / (off[1] - off[0]))), tuple(through(ts, vs, ms, t) for vs, ms in cols)) for ts, cols, on, off in stretches]


def angles(plan_, part, t):
    """the spine's or the head's numbers at t, each stretch by how much of it is on"""
    got = part_at(plan_['parts'].get(part, ()), t); return tuple(sum(w * v[i] for w, v in got) for i in range(3 if part == 'spine' else 4))


def way(plan_, s, t, under, shift=AS_IS, turned=None):
    """(tip, pole, wrist, palm, w, touch) of hand s at t, the torso at rest and not yet out of the body (palm: the way it faces, as long as it is said; touch: how much
    of it is on its place on the body): from under, the scene's (tip, pole), to the movement's by w, on an arc about the shoulder. shift: how its places are moved for the shot
    (AS_IS). turned(t): how the head is turned on the torso then (on_head())"""
    P = plan_['P']; sh = body.shoulder(P, s); x = 1 if s == 'L' else -1; tip, pole = under; wrist = all_ = touch = 0.0; palm = (0.0, 0.0, 0.0); R = turned and turned(t)
    stretches = plan_['parts'].get(s, ())
    for (w, v), (_, cols, *_) in zip(part_at(stretches, t), stretches):
        if w <= 0: continue
        to, bend, faces, on = v[:3], v[3:6], v[7:10], v[13]; mid = (min(cols[0][0]) + max(cols[0][0])) / 2; by = _mul((-x * shift[0], -0.5 * max(0.0, shift[0]), -shift[1]) if not P.get('rigid') else (-x * shift[0], 0.0, 3 * shift[1]), (1 - on) * P['arm'])
        to = _add((mid + (to[0] - mid) * (shift[2] + (1 - shift[2]) * on), *to[1:]), by); bend = _add(bend, by)
        if on < 1 and not P.get('rigid') and _len(_sub(to, sh)) > K.IN_REACH * P['arm']: to = _mix(_stretched(P, s, to, K.IN_REACH * P['arm']), to, on)      # (a place moved for the shot stays within reach)
        if v[11]: to = _mix(to, on_head(P, R, to), v[11]); faces = _mix(faces, _sub(on_head(P, R, faces), on_head(P, R, (0.0, 0.0, 0.0))), v[11])
        if on: to = _add(to, _mul(_unit(faces), -LIFT * on * (1 - ease((w - 0.55) / 0.45)) * P['arm']))      # (it comes from the front, not through the face)
        if P.get('rigid') and on < 1:                         # its parts come apart at a bent elbow, and at a hand turned on its arm: the whole arm turns, about its length
            far = _stretched(P, s, to, P['arm']); d = _unit(_sub(far, sh)); bend = _mix(_add(sh, _mul(_cross(faces, d), -x * P['arm'])) if v[10] else bend, bend, on); to = _mix(far, to, on)
        if v[12] < 1 - 1e-6: to = tip_at(P, s, to, 1 - v[12], bend, v[6])
        tip, pole = K._arc(sh, tip, to, w), _mix(pole, bend, w); wrist += w * (v[6] - wrist); palm = _mix(palm, _mul(faces, v[10]), w); all_ = max(all_, w); touch = max(touch, w * on)
    return tip, pole, wrist, palm, all_, touch


def tip_at(P, s, p, short, pole, wrist):
    """where hand s's fingertips are with the point of it that is short of them (a share of the hand) at p, as far as the arm goes"""
    tip = p; most = P['arm'] * (1.0 if P.get('rigid') else 0.97)
    for _ in range(20):                                       # (half the way each time: folded close, the arm swings over)
        tip = _mix(tip, _add(p, _mul(_sub(tip, K.arm(P, s, tip, pole, wrist)[1]), short)), 0.5)
        if _len(_sub(tip, body.shoulder(P, s))) > most: tip = _stretched(P, s, tip, most)
    return tip


def _stretched(P, s, p, far):
    """p at far from the shoulder of side s, its way kept"""
    sh = body.shoulder(P, s); return _add(sh, _mul(_unit(_sub(p, sh)), far))


def on_head(P, R, p, back=False):
    """a point of the head at rest, where the head turned by R (rows; None: not at all) has it; back: the other way"""
    if R is None: return p
    at = body.bones(P)['head'][0]; d = _sub(p, at); return _add(at, tuple(K._dot(row, d) for row in (zip(*R) if back else R)))


def _clear(P, s, tip, pole, wrist, R=None):
    """(tip, pole) out of the body (talk.py's settle()), and out of the head as it is turned then (R); a straight arm stays straight, so it is
    turned out of them, a little at a time"""
    far = _len(_sub(tip, body.shoulder(P, s))); rigid = P.get('rigid'); snug = 1.15 if rigid else 1.0
    if not rigid: tip, pole, _ = K.settle(P, s, tip, pole, wrist, 6, max(0.97, far / P['arm']))
    for _ in range(4 if rigid else 0): tip, pole, _ = K.settle(P, s, tip, pole, wrist, 6, far / P['arm'], snug); tip = _stretched(P, s, tip, far)
    head = K.regions(P)[2]; r = snug * K.thick(P, 'hand'); still = on_head(P, R, (0.0, 0.0, 0.0))
    for _ in range(8 if R else 0):
        wr = K.arm(P, s, tip, pole, wrist)[1]; move = max((_sub(on_head(P, R, K.push(head, on_head(P, R, _mix(wr, tip, u), True), r)), still) for u in (0.75, 0.2)), key=_len)
        if _len(move) < 1e-4: break
        tip = _add(tip, _mul(move, 1.1)); tip = _stretched(P, s, tip, far) if rigid else tip
    return tip, pole


def hand(plan_, s, t, under, moved, shift=AS_IS, turned=None):
    """(tip, pole, wrist, palm, w) of hand s at t: way() out of the body and of whoever stands beside it, the move smoothed as talk()'s is; palm now how
    far the hand is turned on its arm (deg).
    under(s, t): the scene's (tip, pole) then. moved: a dict, what was worked out already. turned(t): how the head is turned on the torso then (on_head())"""
    P = plan_['P']; sh = body.shoulder(P, s); tip, pole, wrist, palm, w, touch = way(plan_, s, t, under(s, t), shift, turned)
    if w <= 0: return tip, pole, 0.0, 0.0, 0.0
    far = _len(_sub(tip, sh))                          # (on its place on the body it isn't moved out of it; one it can't get to is no such place)
    for i, share in K.steps(t, plan_['cuts']):
        if (s, i) not in moved:
            q, r, bent, _, on, near = way(plan_, s, i / K.SETTLED, under(s, i / K.SETTLED), shift, turned); k = ease(on / 0.8) * (1 - ease((near - 0.5) / 0.4) * plan_['reaches']); out = _clear(P, s, q, r, bent, turned and turned(i / K.SETTLED)) if k > 1e-4 else (q, r)
            moved[s, i] = _mul(_sub(out[0], q), k), _mul(_sub(out[1], r), k)
        a, b = moved[s, i]; tip, pole = _add(tip, _mul(a, share)), _add(pole, _mul(b, share))
    long = far if P.get('rigid') else min(_len(_sub(tip, sh)), max(far, 0.97 * P['arm']))      # (never farther than the arm goes, or than the scene had it)
    tip = _stretched(P, s, tip, long); return tip, pole, wrist, facing(P, s, tip, pole, wrist, palm, plan_.get('twist', PALM)), w


def facing(P, s, tip, pole, wrist, way_, most=PALM):
    """how far to turn a hand about itself (deg, most at most) for its palm to face way_. Left alone, a palm faces square to the plane the arm is
    bent in: inward as the arm hangs, forward with the elbow out to the side"""
    sh = body.shoulder(P, s); el, wr = K.arm(P, s, tip, pole, wrist); along = _unit(_sub(tip, wr))
    if P.get('rigid'): return 0.0
    now = _mul(_unit(_cross(_sub(tip, sh), _sub(pole, sh))), -1 if s == 'L' else 1); to = _sub(way_, _mul(along, K._dot(way_, along)))
    size = min(1.0, _len(to)); return 0.0 if size < 1e-6 else size * K._clip(math.degrees(math.atan2(K._dot(_cross(now, to), along), K._dot(now, to))), -most, most)


def suited(P, side, data):
    """(the movement as this body plays it with the hand side, how far (body units) its arm is too short for it, for which place): its `long` moments on a long head, a snout or a beak;
    its `short` ones when the arm doesn't get to a touch of the others"""
    if data.get('long') and K.long_head(P): data = dict(data, moments=data['long'], short=None)
    far, on = short_of(P, side, data['moments']); short = data.get('short')
    return (data, far, on) if far <= NEAR or short is None else (dict(data, moments=short), *short_of(P, side, short))


def short_of(P, side, moments):
    """(how far (body units) the touches of these moments are past the arm's reach at most, the head as the moments themselves have it, and which: a place's name): (0.0, None) when it gets to all"""
    worst, head = (0.0, None), dict(nod=0, turn=0, tilt=0); said = dict(elbow=POLE, palm=None, wrist=0.0, off=None, **{'with': 'palm'}); hands = {'hand': dict(said), 'other': dict(said)}
    for m in moments:
        head = {**head, **(m.get('head') or {})}; R = _turned(side, head)
        for name, s in (('hand', side), ('other', OTHER[side])):
            if not m.get(name): continue
            hands[name] = {**{k: v for k, v in hands[name].items() if k not in ('at', 'on')}, **m[name]}
            if not hands[name].get('on'): continue
            v = _values(P, 'hand', s, hands[name], 1.0); p = on_head(P, R, v[:3]) if v[11] else v[:3]; tip = tip_at(P, s, p, 1 - v[12], v[3:6], v[6]); wr = K.arm(P, s, tip, v[3:6], v[6])[1]
            worst = max(worst, (_len(_sub(_mix(wr, tip, v[12]), p)), hands[name]['on']), key=lambda w: w[0])
    return worst


def _turned(side, m):
    """a head's nod, turn and tilt (deg, a moment's) as on_head()'s rows"""
    x = 1 if side == 'L' else -1; a, b, c = (math.radians(v) for v in (m['turn'] * x, m['nod'], m['tilt'] * x)); mul = lambda A, B: tuple(tuple(sum(p * q for p, q in zip(row, col)) for col in zip(*B)) for row in A)
    return mul(mul(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1)), ((1, 0, 0), (0, math.cos(b), -math.sin(b)), (0, math.sin(b), math.cos(b)))), ((math.cos(c), 0, math.sin(c)), (0, 1, 0), (-math.sin(c), 0, math.cos(c))))


def touches(side, moments, clock):
    """[{hand, on, with, t}]: from which moment to which a hand is on a place"""
    out = []
    for name, s in (('hand', side), ('other', OTHER[side])):
        now = None
        for m in (m for m in moments if name in m):
            h = m[name] or {}
            if now and h.get('on') == now['on']: now['t'][1] = clock(m['t'])
            elif h.get('on'): now = dict(hand=s, on=h['on'], t=[clock(m['t'])] * 2, **{'with': h.get('with', 'palm')}); out.append(now)
            else: now = None
    return out


def missing(data, upper=False):
    """what a movement asks for that play() can't do yet, in words; None when there is nothing. upper: only its upper half is asked for"""
    every = [data] + ([data['partner']] if data.get('partner') else []); ms = [m for d in every for m in d['moments']]
    on = next((h['on'] for m in ms for h in (m.get('hand'), m.get('other')) if h and h.get('on') and h['on'] not in (*FACE, *TORSO, 'hip')), None)
    held = any(d.get('holds') for d in every) or any(h and (h.get('with') == 'prop' or h.get('tip')) for m in ms for h in (m.get('hand'), m.get('other')))
    needs = [n for n in data.get('needs') or () if n != 'floor']                     # (the floor: whoever moves the legs)
    return ('a partner' if data.get('partner') else 'a prop in the hand' if held else 'a hand on something else (%s)' % on if on else 'the legs (part=\'upper\' plays its upper half)' if data['body'] == 'either' and not upper
            else 'the legs' if data['body'] == 'whole' else 'a ' + needs[0] if needs else None)


# ---------------------------------------------------------------- 2. the keys (inside Blender)
PLAYED = {}                   # figure -> [{t0, t1, frames: the first and the last, name, hands, file}]
NOTED = 'movements'           # the scene's property with what was played (kept in a saved build; run() puts it in the take JSON)
def _reset(): PLAYED.clear()


def played(): return [p['file'] for ps in PLAYED.values() for p in ps if p['file']]
def at_frame(key, f): return next((p for p in PLAYED.get(key, ()) if p['frames'][0] <= f <= p['frames'][1]), None)
def during(key, t0, t1): return next((p for p in PLAYED.get(key, ()) if p['t0'] < t1 and p['t1'] > t0), None)


def _load(name):
    """the film's movement by name: (data, its file); a line that says how to get it when it isn't there"""
    from .core import S
    M = files(); path = M.film_file(S.film_dir, name); n = M.slug(name)
    if not os.path.isfile(path):
        from . import reuse
        reuse.asked(path); there = sorted(f[:-5] for f in os.listdir(os.path.dirname(path)) if f.endswith('.json')) if os.path.isdir(os.path.dirname(path)) else []
        how = 'copy it in with tools/blender/movement.py use %s --film <film>' % n if M.find(n) else 'the library has %s; or write it there' % M.known()
        sys.exit('previz kit: play(): the film has no movement %r (it has: %s): %s' % (n, ', '.join(there) or 'none', how))
    data, wrong = M.read(path)
    if wrong: sys.exit('previz kit: play(): %s: %s' % (os.path.relpath(path, S.film_dir), wrong[0] + (' (and %d more: tools/blender/movement.py check %s)' % (len(wrong) - 1, path) if len(wrong) > 1 else '')))
    return data, path


def play(who, t, name, side=None, size=1.0, speed=1.0, part=None, until=None, over_head=False, tune=None):
    """the person plays a movement of the film's from t, over what it does then: call it after stand, sit, walk and talk, and after the shots.
    side: the hand, 'L' or 'R' (default the one the shot holds, a free one first). size: 0.5 to 1.5, how far it goes. speed: 0.5 to 2.
    until: a movement with a loop repeats it, to end about then. part: 'upper', a whole-body movement's upper half alone. When the
    shot on then would cut the hand, its place is moved inward or down a little; when that is not enough, a WARN names the size that holds it; so when its head leaves the picture.
    over_head: a hand may lie over the head's outline in the shot (arms thrown up). tune(data): the movement changed for this one play, as cheer() does beside a neighbour.
    Another play() later on the same hand takes over from this one. An own rig (an animal) plays its clip of that name. Returns when it ends (s); an animal's None without until="""
    from .core import S, F, sec
    from .figures import FIGS, _fig, _body, _clips, fig_key
    from .cameras import SHOTS
    stop = lambda why: sys.exit('previz kit: play(): %s' % why)
    if isinstance(who, (tuple, list)) and not (len(who) == 2 and isinstance(who[1], dict)): stop('two people in one movement can\'t be played yet: one play() for each')
    if isinstance(who, str) and fig_key(who) not in FIGS: stop('there is no %s in the scene (there are: %s)' % (who, ', '.join(FIGS) or 'none'))
    for what, v in (('the start', t), ('size', size), ('speed', speed), ('until', until)):
        if not (v is None and what == 'until') and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)): stop('%s is a number (got %r)' % (what, v))
    if not 0 <= t < S.dur: stop('%s at %.2f s is outside the scene (0 to %.2f s)' % (name, t, S.dur))
    if _clips.is_own(who): _clips.act(who, t, files().slug(name).replace('-', '_'), until); return until
    data, path = _load(name); data = tune(data) if tune else data; arm = _fig(who)[0]; key = arm.name; P = _body(arm); n = data['name']
    if side not in (None, 'L', 'R'): stop('side is L or R (got %r)' % (side,))
    if part not in (None, 'upper', 'whole'): stop('part is upper or whole (got %r)' % (part,))
    for what, v, (lo, hi) in (('size', size, SIZES), ('speed', speed, SPEEDS)):
        if not lo <= v <= hi: stop('%s is %g to %g (got %g)' % (what, lo, hi, v))
    if until is not None and not data.get('loop'): stop('%s has no stretch that repeats, so it takes no until=' % n)
    if (part == 'upper' and data['body'] == 'whole'): stop('%s moves the whole body, and has no upper half to play alone' % n)
    lacks = 'the legs' if part == 'whole' else missing(data, part == 'upper')
    if lacks: stop('%s needs %s, which play() can\'t do yet' % (n, lacks))
    t = float(t); P = dict(measured(S.film, key, P, data), others=K.beside(arm, t)); B = _Body(arm, P, F(t)); shots = [s for s in SHOTS if key in s['in_frame']]; cuts = [sec(F(s['t0'])) for s in shots]
    free = lambda s: (any(p['t1'] > t and s in p['hands'] for p in PLAYED.get(key, ())) or _holding(arm, s, F(t)), any(o[0] * (1 if s == 'L' else -1) > 0 for o in P['others']), s == 'L')
    leave = ('spine',) if B.whole and B.travels(F(t), F(t + 2 * data['length'])) else ()        # (blocks lean about their hips, and a walk's feet would shift under them)
    ways = {s: suited(P, s, data) for s in ([side] if side else 'LR')}
    busy = {s: ('other',) if _holding(arm, OTHER[s], F(t)) else () for s in ways}      # (the other hand keeps the thing it holds)
    make = lambda s, speed: dict(plan(P, ways[s][0], s, t, size, speed, until, cuts, leave + busy[s]), over_head=over_head); best = None
    for s in ([side] if side else sorted('RL', key=free)):
        plan_ = make(s, speed); moved = {}; cut = _cut(B, plan_, shots, moved, AS_IS)
        if best is None or len(cut) < len(best[0]): best = cut, plan_, AS_IS, moved
        if cut and not (free(s)[0] and not side):                                                 # (a hand that is busy is taken only as it is)
            shift, moved = _place(B, plan_, shots, cut)
            if shift: best = [], plan_, shift, moved
        if not best[0]: break
    cut, plan_, shift, moved = best; s = plan_['side']
    asked = plan_['speed']
    while B.jump(plan_, moved, shift) > JUMP and plan_['speed'] > 0.5 * asked: plan_ = make(s, speed * 0.95 * plan_['speed'] / asked); moved = {}
    left = B.jump(plan_, moved, shift)
    out = _head_out(B, plan_, shots); warns = []
    for q, at, what in ([(cut[0][0], cut[0][2], 'its %s hand %s' % ('left' if cut[0][1] == 'L' else 'right', cut[0][3]))] if cut else []) + ([(out[1], out[2], 'its head leaves the picture, by %.0f %% of its %s' % (100 * out[0], out[3]))] if out else []):
        warns.append('shot %s: as %s plays %s, %s at %.2fs: %s' % (q['id'], key, n, what, at, warns[0].split(': ')[-1] if warns and q is cut[0][0] else _holds(who, q, B, plan_)))
    B.write(plan_, moved, shift, F(t), F(plan_['t1']))
    for p in PLAYED.get(key, ()) if 'head' in plan_['parts'] else ():
        for h in p['touches']:
            if h['on'] in FACE and h['hand'] not in plan_['parts'] and h['t'][0] < plan_['t1'] and h['t'][1] > t: warns.append('%s moves the head while the %s hand of %s is on its %s, from %.2fs: the hand stays where the head was. Play one after the other' % (n, 'left' if h['hand'] == 'L' else 'right', p['name'], h['on'], max(t, h['t'][0]))); break
    hands = [h for h in 'LR' if h in plan_['parts']]; PLAYED.setdefault(key, []).append(dict(t0=t, t1=plan_['t1'], frames=(F(t), F(plan_['t1'])), name=n, hands=hands, file=path, touches=plan_['touches']))
    S.sc[NOTED] = json.dumps(record(json.loads(S.sc.get(NOTED) or '[]'), key, data, plan_, size)); felt = data.get('feel')
    print('previz kit: %s plays %s %.2f-%.2f s%s (%s)' % (key, n, t, plan_['t1'], ', its %s hand' % ('left' if s == 'L' else 'right') if len(hands) == 1 else '', files().origin(data)) + ('' if plan_['speed'] == asked else ', slowed to %.2f of the speed asked for: a hand would jump' % (plan_['speed'] / asked)))
    if felt: moods.feel(key, felt['mood'], t, plan_['t1'], felt.get('much', 1.0), [data.get('in', 0.25) / plan_['speed'], data.get('out', 0.35) / plan_['speed']])
    for w in warns: print('previz kit: WARN %s' % w)
    if ways[s][1] > NEAR: print('previz kit: WARN %s does not suit %s: its arm is %.0f cm too short for its %s' % (n, key, 100 * ways[s][1] * arm.scale[0], ways[s][2]))
    if left > JUMP: print('previz kit: WARN %s is too quick for %s: its hand still jumps, by %.2f m a frame (at most %.2f). Give its moments more time' % (n, key, left * arm.scale[0], JUMP * arm.scale[0]))
    if plan_['t1'] > S.dur + 1e-6: print('previz kit: WARN %s ends at %.2f s, after the scene (%.2f s): %s is still in it on the last frame' % (n, plan_['t1'], S.dur, key))
    return plan_['t1']


def record(before, key, data, plan_, size):
    """the take JSON's movements with this one: who played what, where it came from, when, what a hand touches, and when no foot is meant to be on the floor"""
    M = files()
    return before + [{'who': key, 'name': data['name'], 'version': data['version'], 'from': M.origin(data), 'sha1': M.digest(data), 't': [round(plan_['t0'], 3), round(plan_['t1'], 3)],
                      'side': plan_['side'], 'size': size, 'speed': round(plan_['speed'], 3), 'short': plan_['short'], 'touches': [dict(h, t=[round(v, 3) for v in h['t']], place=[round(v, 4) for v in place(plan_['P'], h['hand'], h['on'])[0]]) for h in plan_['touches']], 'air': []}]             # (air: once play() moves the legs)


def _holding(arm, s, f):
    """whether a thing rides hand s at FRAME f (props.attach())"""
    import bpy
    from .core import fcurve
    on = lambda o, c: (lambda fc: fc.evaluate(f) if fc else c.influence)(fcurve(o, 'constraints["%s"].influence' % c.name))
    return any(c.type == 'CHILD_OF' and c.target == arm and c.subtarget == 'hand.' + s and on(o, c) > 0.5 for o in bpy.data.objects for c in o.constraints)


def _at(q, t):
    """the shot q as it stands at t, for talk.shown(), which asks for a shot's start and end"""
    m = q['move']; return dict(q, t0=t, t1=t, move=m and dict(dict(t0=q['t0'], t1=q['t1']), **m))


def _spread(ps): return max((math.dist(p, q) for p in ps for q in ps), default=0.0)


def _cut(B, plan_, shots, moved, shift, last=None):
    """[(shot, hand, t, why)]: where a hand the movement has up isn't whole in the shot that is on, or lies over the head in it; all of it when the way
    it has left is too short to read (LEFT). last: a dict, for a search: the first there is, looked for first where the last one was"""
    from .core import F, sec
    out = []; hands = [s for s in 'LR' if s in plan_['parts']]
    for s in sorted(hands, key=lambda s: s not in (last or ())):
        up = []; ups = [f for f in range(F(plan_['t0']), F(plan_['t1']) + 1, 2) if max(w for w, _ in part_at(plan_['parts'][s], sec(f))) >= UP]; full = None
        for f in sorted(ups, key=lambda f: abs(f - last[s])) if last and s in last else ups:
            t = sec(f); q = next((q for q in shots if F(q['t0']) <= f < F(q['t1'])), None)
            if q is None: continue
            X = B.pose(plan_, f, moved, shift); whole = K.shown(_at(q, t), B.world(f), plan_['P'], s, *(tuple(v) for v in X['targets'][s]), 0.01) == 1
            up.append((q, s, t, 'is cut by the frame' if not whole else 'lies over the head' if not plan_.get('over_head') and not any(h['hand'] == s and h['on'] in FACE for h in plan_['touches']) and _hides(_at(q, t), t, B, f, s, X) else None, tuple(X['targets'][s][0])))
            if last is not None and up[-1][3]: last.clear(); last[s] = f; return [up[-1][:4]]
        if shift != AS_IS: full = _spread([way(plan_, s, sec(f), B.under(s, sec(f)))[0] for f in ups])
        out += [u[:4] for u in up if u[3]] or ([(*u[:3], 'hardly moves') for u in up] if shift != AS_IS and full > NEAR and len(up) == len(ups) and _spread([u[4] for u in up]) < LEFT * full else [])
    return out


def _place(B, plan_, shots, cut, most=None):
    """(how far the hand's places are moved so that the shots hold it, what was worked out for that), (None, {}) when nowhere does. cut: _cut() of them as they are; most: only so many
    are tried. A hand that is cut on its place on the body stays there, however far the others are moved"""
    if any(w == 1 and v[13] == 1 for _, s, t, _ in cut for w, v in part_at(plan_['parts'][s], t)): return None, {}
    last = {}
    for shift in B.shifts[1:most]:
        moved = {}
        if not _cut(B, plan_, shots, moved, shift, last): return shift, moved
    return None, {}


def _head_out(B, plan_, shots):
    """(how much of the picture the head is past its edge, the shot, t, its width or its height) where that is most, and more than the scene has it anyway by PAST; None when nowhere"""
    from .core import F, sec
    from .cameras import project
    if not {'head', 'spine'} & set(plan_['parts']): return None
    pts = [p for _, p in K._head_points(plan_['P'])]; worst = None
    def past(q, t, f, torso, R):
        xy = [project(_at(q, t), t, B.world(f) @ B.carry(torso, on_head(plan_['P'], R, p)))[:2] for p in pts]; xs, ys = zip(*xy); return max(0.0, -min(xs), max(xs) - 1), max(0.0, -min(ys))
    for f in range(F(plan_['t0']) + 1, F(plan_['t1']), 2):
        t = sec(f); q = next((q for q in shots if F(q['t0']) <= f < F(q['t1'])), None)
        if q is None: continue
        now = past(q, t, f, B.leant(plan_, f)[1], B.head(plan_, f)[2])
        if max(now) <= max(PAST, worst[0] if worst else 0.0): continue
        for a, b, what in zip(now, past(q, t, f, B.torso(f), B.bare(f)), ('width', 'height')):
            if a > b + PAST and a > (worst[0] if worst else 0.0): worst = a, q, t, what
    return worst


def _hides(q, t, B, f, s, X):
    """whether hand s and the head lie over each other in the shot q: the line from the lens through the hand, as thick as it is, meets the head"""
    from .cameras import cam_state
    from mathutils import Vector
    P = B.P; tip, pole = X['targets'][s]; wr = Vector(K.arm(P, s, tuple(tip), tuple(pole))[1]); R = K.regions(P)[2]; r_ = K.thick(P, 'hand') + 0.01
    to = lambda p: Vector(on_head(P, X['head'], tuple(B.back(X['torso'], p)), True)) - Vector(R['c']); eye = to(B.world(f).inverted() @ cam_state(q, t)[0])
    size = (R['half'][0] + r_, max(R['half'][1], R['back']) + r_, R['half'][2] + r_); n = R['n']
    for p in (to(tip), to(tip.lerp(wr, 0.5)), to(wr)):
        d = (p - eye).normalized(); near = -eye.dot(d)
        if any(sum(abs(c / h) ** n for c, h in zip(eye + d * (near + i * 0.05), size)) < 1 for i in range(-10, 11)): return True
    return False


def _holds(who, q, B, plan_):
    """in words, the close_up() size that holds the movement in the shot q, its hands and its head, else how much farther off a shot() does"""
    from .backdrop import _there
    from .cameras import SHOTS
    from .core import compass
    from .figures import facing_now
    def fits(q, most=None):
        if _head_out(B, plan_, [q]): return False
        cut = _cut(B, plan_, [q], {}, AS_IS); return not cut or _place(B, plan_, [q], cut, most)[0] is not None
    if q.get('close_size'):
        aside = (compass(q['pos'] - q['pt']) - facing_now(who, q['t0']) + 180) % 360 - 180
        for size in list(K.CLOSE)[list(K.CLOSE).index(q['close_size']) + 1:]:
            plane = _there(); words = plane and plane['hh_backdrop']
            if plane: plane['hh_backdrop'] = True                     # (a shot() after the backdrop() stops the scene: this one is only tried)
            with contextlib.redirect_stdout(io.StringIO()): K.close_up(who, size, q['t0'], q['t1'], id='trial', side=aside, alone=False)
            trial = SHOTS.pop()
            if plane: plane['hh_backdrop'] = words
            if fits(trial): return 'close_up(..., %r) holds it' % size
    from mathutils import Vector
    for k in range(11, 31):
        far = lambda p: q['pt'] + (p - q['pt']) * k / 10
        there = dict(q, pos=far(q['pos']), move=q['move'] and dict(q['move'], **({'pos': far(Vector(q['move']['pos']))} if 'pos' in q['move'] else {})))
        if fits(there, 60): return 'a shot() from %.1f times as far holds it' % (k / 10)
    return 'no shot from there holds it: play it with the other hand, or smaller'


class _Body:
    """a figure's pose as the scene has it (its F-curves, read before anything is written), a movement mixed into it, and its keys"""
    def __init__(self, arm, P, f0):
        from .core import fcurve
        from .figures import _fig
        self.arm, self.P, T = arm, P, _fig(arm)[1]; self.whole = bool(P.get('rigid')); self.shifts = SHIFTS['long' if K.long_head(P) and not self.whole else self.whole]; self.lean = 'hips' if self.whole else 'spine'; b = arm.data.bones
        self.B = {n: b[n].matrix_local.to_3x3() for n in ('hips', 'spine', 'neck', 'head')}; self.at = {n: b[n].head_local.copy() for n in ('hips', 'spine')}; turn = 'pose.bones["%s"].rotation_euler'
        self.on = {n: (arm, turn % n) for n in ('hips', 'spine', 'neck', 'head', 'hand.L', 'hand.R')} | {'shift': (arm, 'pose.bones["hips"].location'), 'sunk': (arm, 'pose.bones["head"].location')}
        self.on |= {'tip.' + s: (T['hand.' + s], 'location') for s in 'LR'} | {'pole.' + s: (T['elbow.' + s], 'location') for s in 'LR'}
        self.curves = {k: [fcurve(o, p, i) for i in range(3)] for k, (o, p) in self.on.items()}; self.still = {k: tuple(o.path_resolve(p)) for k, (o, p) in self.on.items()}; self.kept, self.worlds = {}, {}
        self.hangs = {s: math.hypot(*_sub(self.under(s, (f0 - 1) / self.fps())[0], body.shoulder(P, s))[:2]) < 0.5 * P['arm'] and self.under(s, (f0 - 1) / self.fps())[0][2] < body.shoulder(P, s)[2] for s in 'LR'}

    def fps(self):
        from .core import S
        return float(S.fps)

    def world(self, f):
        from .figures import _world_at
        if f not in self.worlds: self.worlds[f] = _world_at(self.arm, f)
        return self.worlds[f]

    def travels(self, f0, f1):
        """whether the person goes somewhere between two frames"""
        a = self.world(f0).translation; return any((self.world(f).translation - a).length > 0.01 for f in range(f0, f1 + 1, 6))

    def has(self, k, f):
        """a channel's value in the scene at frame f (a part of one too)"""
        return tuple(c.evaluate(f) if c else v for c, v in zip(self.curves[k], self.still[k]))

    def torso(self, f):
        """(how the hips, how the spine is turned, the hips' move) in the scene at frame f"""
        from mathutils import Euler, Vector
        B = self.B; return tuple(B[n] @ Euler(self.has(n, f)).to_matrix() @ B[n].inverted() for n in ('hips', 'spine')) + (B['hips'] @ Vector(self.has('shift', f)),)

    def carry(self, D, p):
        """a point of the torso at rest, where the torso D has it"""
        from mathutils import Vector
        Dh, Ds, shift = D; return self.at['hips'] + shift + Dh @ (self.at['spine'] + Ds @ (Vector(p) - self.at['spine']) - self.at['hips'])

    def back(self, D, p):
        """carry()'s other way"""
        from mathutils import Vector
        Dh, Ds, shift = D; return self.at['spine'] + Ds.inverted() @ (Dh.inverted() @ (Vector(p) - shift - self.at['hips']) + self.at['hips'] - self.at['spine'])

    def under(self, s, t):
        """the scene's (tip, pole) of hand s at t, as if the torso were at rest"""
        f = t * self.fps() + 1
        if (s, f) not in self.kept: D = self.torso(f); self.kept[s, f] = tuple(tuple(self.back(D, self.has(k + s, f))) for k in ('tip.', 'pole.'))
        return self.kept[s, f]

    def pose(self, plan_, f, moved, shift):
        """{targets: {side: (tip, pole)}, turns: {bone: Quaternion or Euler}, torso, head, sunk: a cube head's place on its neck}: the scene's pose at frame f with the movement in it"""
        from mathutils import Euler, Matrix, Vector
        r = math.radians; t = (f - 1) / self.fps(); B = self.B; E, N = self.leant(plan_, f); turns = {self.lean: E}; targets = {}
        for s in 'LR':
            tip, pole, wrist, palm, w = hand(plan_, s, t, self.under, moved, shift, lambda t: self.head(plan_, t * self.fps() + 1)[2]); c = 1.0 if self.hangs[s] else w            # (a hand on a lap or a table stays there while the chest leans)
            targets[s] = tuple(Vector(self.has(k + s, f)).lerp(self.carry(N, p), c) for k, p in (('tip.', tip), ('pole.', pole)))
            if s in plan_['parts']:
                to = Matrix.Rotation(r(-K.WRIST * wrist), 3, 'X') @ Matrix.Rotation(r(palm), 3, 'Y'); turns['hand.' + s] = Euler(self.has('hand.' + s, f)).to_quaternion().slerp(to.to_quaternion(), w)
        n, h, R, sunk = self.head(plan_, f)
        for b, q in (('neck', n), ('head', h)): turns[b] = (B[b].inverted() @ q.to_matrix() @ B[b]).to_quaternion()
        return dict(targets=targets, turns=turns, torso=N, head=R, sunk=sunk)

    def leant(self, plan_, f):
        """(the hips' or the spine's turn, the torso with it) at frame f with the movement in it"""
        from mathutils import Euler
        B = self.B[self.lean]; Dh, Ds, hips = self.torso(f); t = (f - 1) / self.fps(); E = Euler([a + math.radians(b) for a, b in zip(self.has(self.lean, f), angles(plan_, 'spine', t))])
        new = B @ E.to_matrix() @ B.inverted(); return E, (new, Ds, hips) if self.whole else (Dh, new, hips)

    def head(self, plan_, f):
        """(the neck's turn, the head's, both on the torso as rows, sunk) at frame f: where the scene has the head, whatever the torso now does, and the
        movement's angles on top"""
        from mathutils import Euler, Quaternion, Vector
        r = math.radians; B = self.B; nod, turn, tilt, own = angles(plan_, 'head', (f - 1) / self.fps()); Dh, Ds, _ = self.torso(f); N = self.leant(plan_, f)[1]
        rel = lambda b: (B[b] @ Euler(self.has(b, f)).to_matrix() @ B[b].inverted()).to_quaternion(); was, now = (Dh @ Ds).to_quaternion(), (N[0] @ N[1]).to_quaternion(); neck, head = rel('neck'), rel('head')
        look = (was @ neck @ head).slerp(now, own); by = Quaternion((0, 0, 1), r(turn)) @ Quaternion((1, 0, 0), r(nod)) @ Quaternion((0, -1, 0), r(tilt))
        change = (neck @ head).inverted() @ (now.inverted() @ look @ by); n = neck @ Quaternion().slerp(change, 0.0 if self.whole else K.NECK); h = n.inverted() @ neck @ head @ change
        sunk = tuple(Vector(self.has('sunk', f)) + B['head'].inverted() @ Vector((0, 0, K.sinks(self.P, n @ h) - K.sinks(self.P, neck @ head)))) if self.whole else None
        return n, h, tuple(tuple(row) for row in (n @ h).to_matrix()), sunk

    def bare(self, f):
        """the scene's own turn of the head on the torso at frame f, as on_head()'s rows"""
        from mathutils import Euler
        n, h = (self.B[b] @ Euler(self.has(b, f)).to_matrix() @ self.B[b].inverted() for b in ('neck', 'head')); return tuple(tuple(row) for row in n @ h)

    def jump(self, plan_, moved, shift):
        """the most a hand of the movement's changes its speed by from one frame to the next, more than the scene has it do anyway (body units)"""
        from .core import F
        from mathutils import Vector
        fs = range(F(plan_['t0']) - 1, F(plan_['t1']) + 2); change = lambda w: [(a - 2 * b + c).length for a, b, c in zip(w, w[1:], w[2:])]; most = 0.0
        for s in (s for s in 'LR' if s in plan_['parts']):
            had = change([Vector(self.has('tip.' + s, f)) for f in fs]); most = max(most, max(v if v > JUMP >= u else 0.0 for u, v in zip(had, change([self.pose(plan_, f, moved, shift)['targets'][s][0] for f in fs]))))
        return most

    def write(self, plan_, moved, shift, f0, f1):
        """the keys from frame f0 to f1: the first and the last are the scene's own"""
        from mathutils import Euler
        X = {f: self.pose(plan_, f, moved, shift) for f in range(f0 + 1, f1)}; leans = 'spine' in plan_['parts']; head = leans or 'head' in plan_['parts']; new = {}
        for k in ([self.lean] if leans else []) + (['neck', 'head'] if head else []) + ['hand.' + s for s in 'LR' if s in plan_['parts']]:
            last = Euler(self.has(k, f0)); new[k] = {}
            for f in range(f0 + 1, f1): v = X[f]['turns'][k]; last = v if isinstance(v, Euler) else v.to_euler('XYZ', last); new[k][f] = tuple(last)
        for s in 'LR':
            if leans or s in plan_['parts']:
                for i, k in enumerate(('tip.', 'pole.')): new[k + s] = {f: tuple(X[f]['targets'][s][i]) for f in X}
        if head and self.whole: new['sunk'] = {f: X[f]['sunk'] for f in X}
        for k, values in new.items(): _key(*self.on[k], self.curves[k], values, {f: self.has(k, f) for f in range(*_reach(self.curves[k], f0, f1))})


def _reach(curves, f0, f1):
    """the frames to key, range()'s way: to the nearest key of the scene's on either side, so that no curve bends anew on the way there"""
    fs = [kp.co.x for c in curves if c for kp in c.keyframe_points]
    return int(max([f for f in fs if f <= f0], default=f0)), int(math.ceil(min([f for f in fs if f >= f1], default=f1))) + 1


def _key(o, path, curves, values, scene):
    """a channel keyed on each frame: the movement's values, and the scene's own on the frames around them. What lies beyond stays as it was: the
    keys at both ends hold on to their outer handles"""
    from .core import fcurve
    for i in range(3):
        c = curves[i]; old = {}
        if c is None:
            o.keyframe_insert(path, index=i, frame=min(scene)); c = fcurve(o, path, i)
        else:
            old = {round(kp.co.x): (tuple(kp.handle_left), tuple(kp.handle_right), kp.interpolation) for kp in c.keyframe_points if round(kp.co.x) in (min(scene), max(scene))}
        for f, v in scene.items(): c.keyframe_points.insert(f, values[f][i] if f in values else v[i], options={'FAST'})
        c.update()
        for kp in c.keyframe_points:
            f = round(kp.co.x)
            if min(scene) <= f < max(scene): kp.interpolation = 'BEZIER'
            if f in old and f == min(scene): kp.handle_left_type = 'FREE'; kp.handle_left = old[f][0]
            if f in old and f == max(scene): kp.handle_right_type = 'FREE'; kp.handle_right = old[f][1]; kp.interpolation = old[f][2]
        c.update()
