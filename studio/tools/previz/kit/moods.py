"""What a figure feels (#158), beside what it says: its brows, its mouth and its eyes in a beauty run.

    feel('BAKER', 'angry', 2.0, 5.0)                             from 2 s to 5 s, in and out in a quarter of a second
    feel('BAKER', 'sad', 5.0, 8.0, much=[(5, 0.3), (7, 1)])      a little at first, growing until 7 s

feel() writes down who feels what and when (the scene's FEELS, kept in a saved build; run() puts it in the take JSON as
`feels`). It works beside talk() and the blinks and keys no body. kit/faces.py plays it on the character's own face, whose
moods face.py made (tools/blender/README.md, Faces); a figure without them keeps its face, and one line says so.
All but feel() is plain Python: tools/previz/test_faces.py."""
import json, math, os, re

__all__ = ['feel']

MOODS = ('happy', 'sad', 'angry', 'laugh', 'cry', 'surprised')      # tools/blender/style.py's, one name on every kind of face
SHUT = 'eyes_shut'                             # the scene's property: close_eyes()
FEELS = 'feels'                                # the scene's property
LIKE = {'cry': 'sad'}                          # (a face made before there was a cry)
SEEN = 0.5                                     # from this strength on a mood has the mouth and the eyes too; under it only the brows
TOUCH = 0.05                                   # s between two moods that still follow each other: the first gives way as the next comes in
CALLS, CLOSED, TOLD = [], [], set()


def _reset(): CALLS.clear(); CLOSED.clear(); TOLD.clear()


def smooth(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def call(who, mood, t0, t1, much=1.0, ease=0.25):
    """feel()'s words as they are written down; ValueError for what it cannot mean"""
    def numbers(what, *values):
        try: out = [float(v) for v in values]
        except (TypeError, ValueError): out = [math.nan]
        if not all(map(math.isfinite, out)): raise ValueError(what)
        return out
    if not isinstance(mood, str) or mood not in MOODS: raise ValueError('"%s" is no mood: %s' % (mood, ', '.join(MOODS)))
    t0, t1 = numbers('it needs the second it starts and the one it ends', t0, t1)
    pair = list(ease) if isinstance(ease, (list, tuple)) else [ease, ease]; how = 'ease is seconds, 0 or more, or a pair of them: in and out'
    if len(pair) != 2: raise ValueError(how)
    a, b = numbers(how, *pair)
    if t1 <= t0: raise ValueError('it ends (%.2f s) before it starts (%.2f s)' % (t1, t0))
    if min(a, b) < 0: raise ValueError(how)
    how = 'much is 0 to 1, or a list of (second, 0 to 1), one after the other'; points = much if isinstance(much, (list, tuple)) else [(t0, much)]
    if not all(isinstance(p, (list, tuple)) and len(p) == 2 for p in points): raise ValueError(how)
    much = [numbers(how, *p) for p in points]
    if not much or any(q[0] <= p[0] for p, q in zip(much, much[1:])) or not all(0 <= m <= 1 for _, m in much):
        raise ValueError(how)
    k = min(1.0, (t1 - t0) / (a + b)) if a + b else 1.0           # (too short for both: each gives up as much)
    return dict(who=who, mood=mood, t=[t0, t1], ease=[a * k, b * k], much=much)


def amount(points, t):
    """how much at t: eased from each point to the next, the first's before it and the last's after"""
    if t <= points[0][0]: return points[0][1]
    for (a, x), (b, y) in zip(points, points[1:]):
        if t < b: return x + (y - x) * smooth((t - a) / (b - a))
    return points[-1][1]


def strengths(calls, t):
    """{mood: how strong it is at t, 0 to 1} of one figure's calls, all of them together never over 1. A later call lies over the
    ones before it; one that ends as another comes in gives way to it, so the face goes from mood to mood and not by way of rest"""
    out, left = {}, 1.0
    for c in reversed(calls):
        (t0, t1), (a, b) = c['t'], c['ease']; out0, out1 = t1 - b, t1
        for d in calls:
            if d is not c and t0 < d['t'][0] and d['t'][1] > t1 and out0 - d['ease'][0] < d['t'][0] <= t1 + TOUCH: out0, out1 = d['t'][0], d['t'][0] + d['ease'][0]
        on = float(t >= t0) if a == 0 or t >= t0 + a else smooth((t - t0) / a)
        on *= float(t < out1) if out1 == out0 else 1 - smooth((t - out0) / (out1 - out0))
        on = min(on, left); left -= on
        if on > 0: out[c['mood']] = out.get(c['mood'], 0.0) + on * amount(c['much'], t)
    return {m: v for m, v in out.items() if v > 1e-3}


def frames_of(calls, who, fps, frames):
    """strengths() of who on every frame, frame 1 first"""
    mine = [c for c in calls if c['who'] == who]; return [strengths(mine, f / fps) for f in range(frames)]


def shows(felt):
    """the mood that has the mouth and the eyes: the strongest, from SEEN on; None for none"""
    m = max(felt, key=felt.get, default=None); return m if m and felt[m] >= SEEN - 1e-6 else None


def feel(who, mood, t0, t1, much=1.0, ease=0.25):
    """who feels it from t0 to t1 (s): 'happy', 'sad', 'angry', 'laugh', 'cry' (with tears) or 'surprised', at rest outside.
    much: 0 to 1, or a list of (second, 0 to 1) it goes through. ease: the seconds it takes to come and to go, or a pair of them.
    Where two overlap the later call wins. The brows follow every strength; the mouth and the eyes change at half. Shown in a beauty run,
    on a face with moods; any other figure keeps the face it has"""
    from . import cast
    from .core import S
    from .figures import fig_name
    key = fig_name(who)
    try: c = call(key, mood, t0, t1, much, ease)
    except ValueError as e: raise SystemExit('previz kit: feel(): %s: %s' % (key, e))
    CALLS.append(c); S.sc[FEELS] = json.dumps(CALLS)
    pin = cast.pinned(S.film, key); look = pin and shown(c['mood'], moods_of(pin))
    said = ('a grey figure has no face, so what it feels does not show' if not pin else
            'WARN its model %s v%d has no "%s", so its face stays as it is (tools/blender/face.py makes the moods)' % (pin['cid'], pin['version'], c['mood']) if not look else
            'its model %s v%d has no "%s" yet, so it looks %s (tools/blender/face.py makes the moods)' % (pin['cid'], pin['version'], c['mood'], look) if look != c['mood'] else
            'its model %s v%d has no tears, so it cries without: run tools/blender/face.py --again for tears' % (pin['cid'], pin['version']) if mood == 'cry' and dry(pin) else
            'its model %s v%d has no "surprised" of its own, so %s (mood_surprised_ keys in the model make a real one)' % (pin['cid'], pin['version'], 'it is a mild one: its brows go up, its mouth is its own "oo" in a pause, the eyes stay as they are' if moods_of(pin)['surprised']['brows'] else
                'it hardly shows: it has no brows to raise, only its own "oo" in a pause, which may even look cheerful') if mood == 'surprised' and mood not in pin['data']['face']['moods'] else
            None if cast.beauty() else 'what it feels shows in the finished take, not on the grey figure')
    if said and (key, said) not in TOLD: TOLD.add((key, said)); print('previz kit: %s: %s' % (key, said))


def close_eyes(who, t0, t1):
    """who has the eyes shut from t0 to t1 (s), longer than a blink: to think, to sleep, to picture something. It goes on talking and feeling meanwhile. Shown in
    a beauty run, on a model that can blink"""
    from .core import S
    from .figures import fig_name
    if not 0 <= t0 < t1: raise SystemExit('previz kit: close_eyes(): %s: from %s to %s s is no time' % (fig_name(who), t0, t1))
    CLOSED.append(dict(who=fig_name(who), t0=float(t0), t1=float(t1))); S.sc[SHUT] = json.dumps(CLOSED)


def shut_frames(calls, who, fps, frames):
    """1 for each frame who has the eyes shut on by close_eyes(), else 0, frame 1 first"""
    return [int(any(c['who'] == who and c['t0'] <= f / fps + 1e-6 < c['t1'] for c in calls)) for f in range(frames)]


def moods_of(model):
    """the moods a model's face has: {name: its mouths, its eyes}"""
    return whole(model['data'].get('face') or {}).get('moods') or {}


def whole(face):
    """a model's face with 'surprised', when it was made before there was one and moves by its own shape keys: the brows of its happy and its laughing face at once,
    so they go high, its lids as far up as when it is happy, and in a pause the small round mouth of its oo; it talks with its own letters. A mild one, and without brows it hardly shows: a real one is the model's own to have (mood_surprised_ keys)
    Any other face as it is"""
    m = face.get('moods') or {}
    if face.get('mouth') != 'shape_keys' or 'surprised' in m or not {'happy', 'laugh'} <= set(m): return face
    brows = {}
    for k, v in (*m['happy']['brows'].items(), *m['laugh']['brows'].items()): brows.update({} if re.search('cheek|squint', k, re.I) else {k: min(1.0, brows.get(k, 0.0) + v)})
    oo = face['shapes']['F']; return dict(face, moods=dict(m, surprised=dict(brows=brows, lids=dict(m['happy']['lids']), mouth={oo: 1.0} if isinstance(oo, str) else dict(oo or {}), talk={}, eyes='open')))


def dry(model):
    """whether a model that cries has no tears because its face was made before there were any (face.py says in check/face.json when it can have none)"""
    if moods_of(model).get('cry', {}).get('tears'): return False
    try:
        with open(os.path.join(model['dir'], 'check', 'face.json'), encoding='utf-8') as fh: return 'tears' not in (json.load(fh).get('moods') or {})
    except (OSError, ValueError, AttributeError): return True


def shown(mood, has):
    """the mood a face shows for one: itself, for want of it the nearest it has (LIKE), or None"""
    return mood if mood in has else LIKE.get(mood) if LIKE.get(mood) in has else None


def record(scene, models=None):
    """a take's `feels`, for its JSON: the calls of feel(), in a beauty run (models: its B.models) those that show, and
    as what; {} for none. take_check.py and judge_pack.py work out from them what each face is meant to look like"""
    calls = written(scene)
    if models is not None: calls = [dict(c, mood=m) for c in calls if c['who'] in models for m in [shown(c['mood'], moods_of(models[c['who']]))] if m]
    return {FEELS: calls} if calls else {}


def written(scene):
    """the scene's calls of feel()"""
    return json.loads(scene.get(FEELS) or '[]')
