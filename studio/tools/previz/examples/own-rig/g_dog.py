"""An own rig through the kit's helpers (#76, story 76b #93): the quad fixture's dog (tools/blender/fixtures/own-rig/quad.py,
imported with import_model.py --own and pinned as DOG in the film's blender/cast.json) stands, walks 4 m in 8 s (its walk
clip at the path's speed, 1.0x), wags its tail over the walk (act('wag'), the over layer), turns (a shuffle of its walk:
it has no turn clip), sits, looks to the north (look_at by its Head bone), and stands again. The film is this folder's film.json (the yard L01),
copied into the film when it has none. Without a pin DOG is the stand-in from its bounds (figure(own=True, size=...)).
    python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/examples/own-rig/g_dog.py -- --film <film> \\
        [--beauty draft] [--check | --facts | --res 270] [--feet] [--try <refusal>] [--walk-only]
In --beauty only --facts, --project, --feet and --stall run: the yard is grey, and a beauty run renders nothing grey.
--walk-only leaves out the wag and the sit, for a dog that has no clip for them (#96's Hyper3D dog: idle, walk, run).
--feet prints the walk's FEET line (feet.py) and stops; --stall its STALL line (a frame held at the loop's wrap).
The film (the golden's too: fixtures/golden/g_dog.json), made the same each time, from the studio folder through the runner:
    blender --script tools/blender/fixtures/own-rig/quad.py -- --out <film>/cast/C01-quad/model/source [--short]
    blender --script tools/blender/import_model.py -- --film <film> --cid C01 --source quad.glb --height 0.6 --style cute --own
    and <film>/blender/cast.json: {"cast": {"DOG": {"cid": "C01", "version": 1}}}
(--short: a Walk whose loop point is a frame after its last.) --try adds one call the kit refuses or warns about, before the
rest: kneel, reach, head_turn, hands, grip (a humanoid's moves), fetch (act() with a verb it has no clip for), lie (a kit
verb it has no clip for), seat (a sit on a seat's top), fast (4 m in 1 s: refused past 2.5x), warn (4 m in 3.5 s:
2.3x, a WARN), act (act() on the humanoid BEN), sit_hands (a humanoid sit's hands), backwards (a walk that ends
before it starts), hold (hold() with no rig.hold), past (a look behind it: past its turn, a WARN)."""
import os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); sys.path.insert(0, HERE); from kit import *
from kit.core import arg as _arg, has

_fj = os.path.join(_arg('--film') or '', 'previz', 'film.json')
if _arg('--film') and not os.path.exists(_fj):
    os.makedirs(os.path.dirname(_fj), exist_ok=True); shutil.copyfile(os.path.join(HERE, 'film.json'), _fj)

setup('OD1', 14.0, title='the dog')
R = room('L01')
dog = figure('DOG', own=True, size=(0.98, 0.24, 0.6))       # the stand-in's bounds, when no model is pinned
A, B = (1.2, 2.5), (5.2, 2.5)

TRY = _arg('--try')
if TRY in ('kneel', 'reach', 'head_turn', 'hands', 'grip', 'fetch', 'lie', 'seat', 'fast', 'warn', 'act', 'sit_hands', 'backwards', 'hold', 'past'):
    {'kneel': lambda: kneel(dog, 0.5, A, 0), 'reach': lambda: reach(dog, 0.5, 'R', (1.5, 2.5, 0.4)),
     'head_turn': lambda: head_turn(dog, 0.5, turn=20), 'hands': lambda: hands(dog, 0.5, 'front'),
     'grip': lambda: grip(prop_box('BALL', (0.1, 0.1, 0.1), at=(1.5, 2.2, 0.05)), dog, 'R', 0.5),
     'fetch': lambda: act(dog, 0.5, 'fetch'), 'lie': lambda: lie(dog, 0.5, A, 0),
     'seat': lambda: sit(dog, 0.5, (2.0, 2.0, 0.45, 0)), 'fast': lambda: walk(dog, [A, B], 0.0, 1.0),
     'warn': lambda: walk(dog, [A, B], 0.0, 3.5), 'act': lambda: act(figure('BEN', height=1.8), 0.5, 'wag'),
     'sit_hands': lambda: sit(dog, 0.5, A, hands='front'), 'backwards': lambda: walk(dog, [A, B], 3.0, 2.0),
     'hold': lambda: hold(prop_cyl('BALL', 0.035, 0.07, at=(1.5, 2.2, 0.035)), dog, t=0.5),
     'past': lambda: look_at(dog, 0.5, (0.2, 2.5, 0.4))}[TRY]()
    if TRY in ('warn', 'past'): sys.exit(0)
elif TRY:
    sys.exit('g_dog: --try %s is not one of the refusals' % TRY)

WALK_ONLY = has('--walk-only')
stand(dog, 0.0, loc=A, facing=0)                           # facing east, down the yard
walk(dog, [A, B], 1.0, 9.0)                                 # 4 m in 8 s: 0.5 m/s, its clip's own speed
if not WALK_ONLY:
    act(dog, 3.0, 'wag', 7.0)                               # the tail over the walk
turn(dog, 9.5, 10.5, 90)                                    # to face north (no turn clip: its walk, shuffled)
if not WALK_ONLY:
    sit(dog, 11.0, B)                                       # on the floor where it stands
look_at(dog, 12.0, (5.2, 4.5, 0.9))                         # to the north, by its Head bone
stand(dog, 13.0)

if has('--feet') or has('--stall'):
    import feet
    if has('--feet'): feet.report('DOG', 1.0, 9.0, trace=has('--trace'))
    if has('--stall'): feet.stall('DOG', 1.0, 9.0)
    sys.exit(0)

shot('1', 0.0, 9.0, 84, (3.2, -0.6, 0.9), (2.4, 2.5, 0.3), in_frame=['DOG'], move=dict(pt=(4.2, 2.5, 0.3), t0=1.0, t1=9.0))   # pans with it
shot('2', 9.0, 14.0, 47, (7.4, 2.0, 0.6), (5.2, 2.5, 0.3), in_frame=['DOG'])
run(moves=[dict(who='DOG', what='walks down the yard, wagging its tail', t=[1.0, 9.0]),
           dict(who='DOG', what='turns and sits', t=[9.5, 12.0])])
