"""Everybody turns to one (#275): all_look_at(ODD, 2.0). After the figures' own acting, as play() is: over whatever they do then, and with until= they
go back to it.

    all_look_at('ODD', 2.0)                          everybody else turns to it, from 2 s on, one after the other, and stays with it
    all_look_at('ODD', 2.0, until=3.6)               and then each goes on with what it did
    all_look_at((0, 2, 1.4), 1.0, whom=[anna, ben])  two of them, to a point; or to a thing of the scene

Who turns later is farther away, more or less: nobody starts on the same frame. A head turns as far as a neck goes; the shoulders come along the more, the farther it
is, so two on one sofa can look at each other. The hands, the feet and the seat stay where they are. Somebody who walks is followed.
An animal turns by its own look (clips.py's look_at()), and one that has none is named and left as it is.
Two steps, the first plain Python (tools/previz/test_looks.py): who turns when, and how the turn is shared out. The keys are movements.py's."""
import math, random
from . import body, movements as M, talk as K

SHOULDERS, TWIST = 0.3, 28.0            # the shoulders' share of a turn, and the most they take (deg)
TURN, NOD = 75.0, 45.0                  # the most a head turns on the shoulders, and nods (deg)
OFF = 12.0                              # deg: somebody who ends up looking this far past the one is named
QUICK, SLOW = 0.26, 0.5                 # how long a small and a large turn takes (s)
ANEW, MOVED = 0.4, 0.05                 # an animal aims anew at most so often (s), once the one has gone so far (m)
BACK = 0.45                             # and the way back
EVERY, FAST = 0.2, 28.0                 # s: the aim follows so often; deg: a head that follows turns this far meanwhile at most
LIVES = 0.8                             # deg: a head that is held is never quite still


# ---------------------------------------------------------------- 1. the plan
def starts(far, t, spread=0.5, seed=1):
    """when each of them starts to turn, by how far each is from the one: the nearest at t, the others within spread after it, no two together"""
    n = len(far); R = random.Random(seed); step = spread / max(1, n - 1); order = sorted(range(n), key=lambda i: (far[i], i)); out = [t] * n
    for place, i in enumerate(order): out[i] = t + step * (place + (R.uniform(-0.3, 0.3) if 0 < place < n - 1 else 0.0))
    return out


def lasts(yaw): return QUICK + (SLOW - QUICK) * min(1.0, abs(yaw) / 100)


def shared(yaw):
    """(the shoulders' part, the head's on them) of a turn (deg), each as far as it goes"""
    s = K._clip(SHOULDERS * yaw, -TWIST, TWIST); return s, K._clip(yaw - s, -TURN, TURN)


def nearer(yaw, before):
    """the same way, told as the angle next to before: one who goes round behind somebody's back isn't looked for over the other shoulder at once"""
    return yaw if before is None or abs(yaw) < 150 else yaw + 360 * round((before - yaw) / 360)


def followed(turns):
    """the turns of one who follows, one every EVERY: none faster than a head goes. When the one goes round behind them, the head swings over in a few steps"""
    out = turns[:1]
    for v in turns[1:]: out.append(out[-1] + K._clip(v - out[-1], -FAST, FAST))
    return out


def _turned(turn, nod, p):
    """a point about its joint, nodded and then turned (deg; the figure faces -y: + nods down, + turns to its left)"""
    a, b = math.radians(nod), math.radians(turn); x, y, z = p; y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
    return x * math.cos(b) - y * math.sin(b), x * math.sin(b) + y * math.cos(b), z


def eyes(P, turn, nod):
    """(where the eyes are, the way they look) with the head turned like that, from the neck's joint, the shoulders straight (a cube's neck stays as it is, and its head sinks into it as it tilts)"""
    B = body.bones(P); share = 0.0 if P.get('rigid') else K.NECK; neck = K._sub(B['head'][0], B['neck'][0]); (up, fwd), (cy, cz) = P['eyes'], P['head_c']; at = lambda a, b: K._add(_turned(share * turn, share * nod, neck), _turned(turn, nod, _local(B, a, b)))
    e = at(up, fwd); way = K._unit(K._sub(e, at(cy, cz))); return (K._add(e, (0.0, 0.0, K.sunk(P, lambda c: _turned(turn, nod, c)))) if P.get('rigid') else e), way


def _local(B, up, fwd):
    """a point of the head bone's own frame (along it, and forward), from its joint, as the body stands"""
    along = K._unit(K._sub(B['head'][1], B['head'][0])); ahead = K._unit((0.0, -along[2], along[1])); return K._add(K._mul(along, up), K._mul(ahead, fwd))


def aim(P, to):
    """(turn, nod) of a head whose eyes are to look at a point, given from the neck's joint, the shoulders straight; not yet held to what a neck can do"""
    angles = lambda v: (math.degrees(math.atan2(v[0], -v[1])), math.degrees(math.atan2(-v[2], math.hypot(v[0], v[1])))); turn, nod = angles(to)
    for _ in range(12):
        e, way = eyes(P, turn, nod); a, b = angles(K._sub(to, e)), angles(way); turn += (a[0] - b[0] + 180) % 360 - 180; nod = K._clip(nod + a[1] - b[1], -89.0, 89.0)
    return turn, nod


# ---------------------------------------------------------------- 2. the keys (inside Blender)
def _name(who):
    """a figure's name, from any of the ways to say it"""
    from .figures import fig_key
    who = who[0] if isinstance(who, tuple) and who else who; return getattr(who, 'name', None) or fig_key(who)


def _asked(whom, everybody):
    """the names of those who are asked for: a figure in any of the ways to say it, or a list or a tuple of them; left out, everybody"""
    one = isinstance(whom, tuple) and len(whom) == 2 and isinstance(whom[1], dict)          # (what figure() gives back)
    return everybody if whom is None else [_name(w) for w in (whom if isinstance(whom, (list, tuple)) and not one else [whom])]


def _animal(n, t, until, where):
    """an own rig or a stand-in looks at the one from t on, by its own look, and aims anew as the one goes on"""
    import contextlib, io
    from .core import S
    from .figures import look_at
    stop = S.dur if until is None else until; at = [t]; q = t + ANEW
    while q < stop - ANEW:
        if (where(q) - where(at[-1])).length > MOVED: at.append(q)
        q += ANEW
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        for a in at: look_at(n, a, where(a), hold=until if a == at[-1] else None)
    for line in said.getvalue().splitlines()[:1]: print(line)          # (one line says it: it would be said anew for each aim)


def _target(to):
    """a function of the time: where the one is that all look at"""
    from mathutils import Vector
    from .core import S, F
    from .figures import FIGS, eyes_world
    if hasattr(to, 'matrix_world') and to.name not in FIGS:
        def there(t): S.sc.frame_set(F(t)); return to.matrix_world.translation.copy()
        return None, there
    if isinstance(to, (tuple, list, Vector)) and len(to) == 3 and all(isinstance(v, (int, float)) for v in to):
        if not all(map(math.isfinite, to)): raise ValueError('a point is three numbers (got %r)' % (tuple(to),))
        return None, lambda t: Vector(to)
    key = _name(to)
    if key not in FIGS: raise ValueError('there is no %s in the scene (there are: %s)' % (key, ', '.join(FIGS) or 'none'))
    return key, lambda t: Vector(eyes_world(key, t))


def all_look_at(to, t, until=None, whom=None, spread=0.5, seed=1):
    """everybody turns to one from t on (the module's doc). to: a figure, a thing of the scene or a point. until: then they go back to what they did; left out, they stay with it.
    whom: who turns, left out everybody but the one. spread: how long after the first one the last one starts. Returns {name: when it looks at the one}"""
    import sys
    from mathutils import Euler, Vector
    from .core import F, S
    from .figures import FIGS, _body, _clips, _fig, eyes_world
    def no(why): sys.exit('previz kit: all_look_at(): %s' % why)
    for what, v in (('the start', t), ('until', until), ('spread', spread)):
        if not (v is None and what == 'until') and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)): no('%s is a number (got %r)' % (what, v))
    if not 0 <= t < S.dur: no('%.2f s is outside the scene (0 to %.2f s)' % (t, S.dur))
    if spread < 0: no('spread is 0 or more (got %r)' % (spread,))
    if until is not None and until < t + spread + SLOW: no('until is at least %.2f s here: the last one starts %.2f s after the first, and has to get there (got %r)' % (t + spread + SLOW, spread, until))
    try: one, where = _target(to)
    except ValueError as e: no(e)
    everybody = [n for n in FIGS if FIGS[n].get('arm') is not None]; names = _asked(whom, [n for n in everybody if n != one])
    lost = [n for n in names if n not in everybody or n == one]
    if lost or not names: no('nobody turns: %s' % ('%s is not in the scene, or is the one they look at' % ', '.join(map(str, lost)) if lost else 'the one is alone'))
    blind = [n for n in names if whom is None and _clips.is_own(n) and not _clips.looks(n)]; names = [n for n in names if n not in blind]
    if blind: print('previz kit: all_look_at(): %s has no look of its own (model.json, rig.look) and stays as it is' % ', '.join(blind))
    if not names: no('nobody turns')
    there = where(t); begin = starts([(Vector(eyes_world(n, t)) - there).length for n in names], t, spread, seed); end = S.dur + 1.0; out = {}; past = []
    for n, a in zip(names, begin):
        if _clips.is_own(n): out[n] = a + SLOW; _animal(n, a + SLOW, until and max(until, a + SLOW + 2 / S.fps), where); continue
        arm = _fig(n)[0]; P = _body(arm); B = M._Body(arm, P, F(a)); joint = body.bones(P)['neck'][0]; fixed = P.get('rigid')      # (blocks turn whole about their hips: only their heads do here)
        def seen(t_, torso): return B.world(F(t_)).inverted() @ where(t_) - B.carry(torso, joint)
        def way(t_, before=None):
            """(the shoulders' turn, the head's, its nod, how far past the one it ends up) at t_"""
            Dh, Ds, hips = B.torso(F(t_)); yaw = nearer(aim(P, tuple((Dh @ Ds).inverted() @ seen(t_, (Dh, Ds, hips))))[0], before); s = 0.0 if fixed else shared(yaw)[0]
            E = Euler([v + math.radians(w) for v, w in zip(B.has('spine', F(t_)), (0.0, s, 0.0))]); N = (Dh, B.B['spine'] @ E.to_matrix() @ B.B['spine'].inverted(), hips); turn, nod = aim(P, tuple((N[0] @ N[1]).inverted() @ seen(t_, N)))
            turn = nearer(turn, yaw - s); got = K._clip(turn, -TURN, TURN), K._clip(nod, -NOD, NOD); return s, *got, max(abs(turn - got[0]), abs(nod - got[1])), yaw
        first = way(a); there_ = a + lasts(first[4]); last = until if until is not None else end; ts = [there_]; R = random.Random('%s %s' % (seed, n)); ways = [way(min(there_, S.dur), first[4])]
        while ts[-1] + EVERY < min(last, S.dur): ts.append(ts[-1] + EVERY); ways.append(way(ts[-1], ways[-1][4]))
        heads, shoulders = followed([w[1] for w in ways]), followed([w[0] for w in ways]); beat = R.uniform(0, 6.3); alive = [LIVES * math.sin(1.9 * (q - there_) + beat) - LIVES * math.sin(beat) for q in ts]; on, off = (a, there_), (last, last + BACK)
        track = lambda *cols: [(ts, [(c, M.slopes(ts, c)) for c in cols], on, off)]
        parts = {'head': track([w[2] + 0.4 * v for w, v in zip(ways, alive)], [w + v for w, v in zip(heads, alive)], [0.0] * len(ts), [1.0] * len(ts))}
        if any(abs(w) > 0.5 for w in shoulders): parts['spine'] = track([0.0] * len(ts), shoulders, [0.0] * len(ts))
        plan_ = dict(P=P, side='L', t0=a, t1=min(last + BACK, end), speed=1.0, cuts=(), parts=parts, short=False, reaches=True, touches=[]); f0, f1 = F(a), F(plan_['t1'])
        B.write(plan_, {}, M.AS_IS, f0, f1); M.PLAYED.setdefault(arm.name, []).append(dict(t0=a, t1=plan_['t1'], frames=(f0, f1), name='all_look_at()', hands=[], file=None, touches=[])); out[n] = there_
        far = sorted(w[3] for w in ways)[len(ways) // 2]
        if far > OFF: past.append('%s by %.0f deg' % (n, far))
    print('previz kit: all look at %s: %s%s' % (one or 'it', ', '.join('%s %.2f s' % (n, v) for n, v in sorted(out.items(), key=lambda q: q[1])), '' if until is None else '; back from %.2f s' % until))
    late = [n for n, v in out.items() if v > S.dur]
    if late: print('previz kit: WARN all_look_at(): the scene ends (%.2f s) before %s gets there: begin earlier, or a smaller spread' % (S.dur, ', '.join(late)))
    if past: print('previz kit: WARN all_look_at(): past their necks\' turn: %s. turn() them, or seat them, more toward it first' % ', '.join(past))
    return out
