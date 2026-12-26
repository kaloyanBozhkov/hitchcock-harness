"""A judge's test clip as a scene script (clips.py says which): the finished pipeline as a film uses it (talk(), backdrop(), the look, the mouths), and for a bad
one the fault, put in the way it would come about: a hand's target in the belly, the light behind the head. A line given to the wrong one (clips.py) and late mouth
cues (make.py) are wrong before the scene is built, so nothing here knows of them, and neither do the take's numbers.
    ... blender_run.py tools/blender/fixtures/judge/scene.py -- --film <the clip's test film> --clip S1 --beauty draft|final | --check
make.py runs it. No flag of the kit is left out."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), 'previz')]
from kit import *  # noqa: F401,F403
from kit.cameras import SHOTS
from kit.core import set_interp
from kit.figures import FIGS, _body
import clips as table

G = arg('--clip'); C = table.CLIPS[G]; plant = C.get('plant') or {}
with open(os.path.join(arg('--film'), 'audio', 'lines.json'), encoding='utf-8') as fh: dur, lines = table.timing(C, json.load(fh))
setup(G, dur, title='Crumbs'); world((0.35, 0.35, 0.35))
people = list(dict.fromkeys(table.tag(C, n) for s_ in C['shots'] for n in ('ab' if s_[0] == 'two' else s_[1])))
fig = {n: figure(n, **({'height': plant['tiny']['height']} if 'tiny' in plant and table.tag(C, plant['tiny']['who']) == n else {})) for n in people}
if len(people) == 2: stand_together(*fig.values(), facing=270)
else: stand(fig[people[0]], 0.0, loc=(0, 0), facing=270)
area('key', (-1.6, -2.6, 2.6), (0, 0, 0.7), 90, size=1.6); area('fill', (2.2, -2.0, 1.6), (0, 0, 0.6), 35, size=1.8)
cuts = [0.0] + ([C['cut']] if 'cut' in C else []) + [dur]
for i, (kind, *rest) in enumerate(C['shots']):
    t0, t1 = cuts[i], cuts[i + 1]
    if kind == 'two': two_shot(*fig.values(), t0, t1, id=str(i + 1), **rest[0])
    elif kind == 'close': close_up(fig[table.tag(C, rest[0])], rest[1], t0, t1, id=str(i + 1), **rest[2])
    else: n = table.tag(C, rest[0]); h = FIGS[n]['height']; shot(str(i + 1), t0, t1, 48, (0.0, -2.9 * h, 0.75 * h), (0.0, 0.0, 0.55 * h), in_frame=[n], focus=n)


# ---- the faults that are in the camera, before the background is sized for it
def lower(by):
    for s_ in SHOTS: s_['fy'] += 2 * by                        # everything this share of the picture higher
if 'head_cut' in plant: lower(plant['head_cut']['by'])
if 'low_chin' in plant: lower(-0.10)
backdrop(**C['back'])
for n in people if 'frozen' not in plant else ():
    talk(fig[n], lines, seed=C.get('seed', 1), energy=C.get('energy', 1.0),
         **({'t1': dur - plant['still_end']['seconds']} if 'still_end' in plant else {}))


if 'hand_cut' in plant:                                        # (after talk(), which would tuck the hand out of a frame like this)
    for s_ in SHOTS: s_['fx'] -= 2 * plant['hand_cut']['by']


def pull(who, key, place_, on, off, over=0.35):
    """one of a figure's targets (a hand's tip, an elbow) taken from what it does to a place on its own body (the kit's units, 1.70 m tall) from on to off s,
    there and back over `over` s each way"""
    o = fig[who][1][key]; cs = [fcurve(o, 'location', i) for i in range(3)]; was = {f: [c.evaluate(f) if c else o.location[i] for i, c in enumerate(cs)] for f in range(F(on - over), F(off + over) + 1)}
    for f, p in was.items():
        t = sec(f); u = max(0.0, min(1.0, (t - on + over) / over, (off + over - t) / over)); u = u * u * (3 - 2 * u); o.location = [a + (b - a) * u for a, b in zip(p, place_)]; o.keyframe_insert('location', frame=f)
if 'hand_in_belly' in plant:                                   # (from in front: the elbow is brought forward with it)
    q = plant['hand_in_belly']; P = _body(people[0]); z = 0.5 * (P['hip_h'] + P['shoulder_h'])
    for key, (x, y, up) in (('hand.L', q['tip']), ('elbow.L', q['elbow'])): pull(people[0], key, (x, y, z + up), q['on'], q['off'])
if 'hand_before_other' in plant: P = _body(people[0]); pull(people[0], 'hand.L', (0.42, -0.40, 0.55 * (P['hip_h'] + P['shoulder_h'])), 1.2, 1.9)
if 'arms_out' in plant:                                        # (hand and elbow both, as the kit swung them out of a close shot until it was mended: an arm held so all through, with no gesture)
    from kit.talk import swung
    P = _body(people[0])
    for s_ in 'LR':
        for key in (f'hand.{s_}', f'elbow.{s_}'):
            o = fig[people[0]][1][key]; cs = [fcurve(o, 'location', i) for i in range(3)]; home = [c.evaluate(1) if c else o.location[i] for i, c in enumerate(cs)]; to = swung(P, s_, home, plant['arms_out']['by'])
            for f in range(1, S.nf + 1): o.location = to; o.keyframe_insert('location', frame=f)
if 'slides' in plant:
    arm = fig[people[0]][0]
    for t, x in ((0.0, -0.22), (dur, 0.22)): place(people[0], F(t), (x, 0.0, 0.0), (0, 0, 360))


# ---- the faults that are in the light, after the look is on
def after(more):
    m = sys.modules['kit.style'] if 'kit.style' in sys.modules else __import__('kit.style', fromlist=['apply']); was = m.apply
    def apply(B): out = was(B); more(B); return out
    m.apply = apply
def dim(B, share, lit=lambda t: False):
    """the light on the characters, the background's left alone: share of it, and all of it where lit(t s) says so. What a style draws as light itself
    (the toon look) is dimmed with the lamps and the sky"""
    seen = {sl.material for m in B.models.values() for o in m['meshes'] for sl in o.material_slots if sl.material}
    turn = [(o.data, 'energy') for o in S.sc.objects if o.type == 'LIGHT' and o.name.startswith('look-')] + [(n.inputs['Strength'], 'default_value') for t in [m.node_tree for m in seen] + [S.sc.world.node_tree] for n in t.nodes if n.type in ('EMISSION', 'BACKGROUND')]
    for x, k in turn:
        full = getattr(x, k); last = None
        for f in range(1, S.nf + 1):
            v = full if lit(sec(f)) else full * share
            if v != last: setattr(x, k, v); x.keyframe_insert(k, frame=f); last = v
    for d in [o.data for o in S.sc.objects if o.type == 'LIGHT'] + [m.node_tree for m in seen] + [S.sc.world.node_tree]: set_interp(d, 'CONSTANT')
def dark(B): dim(B, 0.07 if C['world'] == 'cute' else 0.025)       # (blocks have black eyes and mouths, which show longest)
def plain(B):                                                  # (no line round them either, which would hold them apart)
    for o in S.sc.objects:
        if o.get('hh_ink'): o.animation_data_clear(); o.hide_render = True
def flicker(B): q = plant['flicker']; dim(B, 0.45, lambda t: not (q['on'] <= t <= q['off'] and F(t) % 5 in (0, 1)))
for name, how in (('dark', dark), ('plain', plain), ('flicker', flicker)):
    if name in plant: after(how)
run(lines=lines)
