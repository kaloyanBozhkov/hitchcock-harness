"""An own rig and a humanoid look at each other (#94, story 76c): the quad fixture's dog (pinned as DOG, as in g_dog.py)
sits facing BEN, a grey mannequin 1.80 m tall, and looks up at his eyes (look_at by its Head bone, its Neck taking part of
the turn); BEN looks down at the dog's eyes. Shot 2 is aimed at the dog's eyes. The film is this folder's film.json (the
yard L01), copied into the film when it has none; the film is g_dog.py's (its recipe).
    python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/examples/own-rig/g_meet.py -- --film <film> \\
        [--beauty draft] [--check | --facts | --panels | --project <shot> t1,t2 | --res 270] [--looks] [--try hold|past]
In --beauty only --facts, --project and --looks run: the yard is grey, and a beauty run renders nothing grey.
--looks prints each look's LOOK line (looks.py) at the middle of the looks and stops. --try hold gives the dog a ball to
hold from 0.5 s (hold(): refused on a dog whose model.json has no rig.hold; on its mouth's bone when it has one); --try
past adds a look behind the dog at 7.5 s (past its turn: a WARN); --try turn turns the dog to face north from 4.0 to
5.5 s, during its look's hold (BEN ends up 90 deg to its right: its look stops at its max_yaw, with one WARN). It reuses its build (setup(reuse=True)): a run whose
inputs are unchanged opens the saved build, the dog's look and all (--looks and --try build afresh)."""
import os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); sys.path.insert(0, HERE); from kit import *
from kit.core import arg as _arg, has

_fj = os.path.join(_arg('--film') or '', 'previz', 'film.json')
if _arg('--film') and not os.path.exists(_fj):
    os.makedirs(os.path.dirname(_fj), exist_ok=True); shutil.copyfile(os.path.join(HERE, 'film.json'), _fj)

setup('OM1', 8.0, title='the dog and the man', reuse=True)
R = room('L01')
dog = figure('DOG')
ben = figure('BEN', height=1.8)
D, B = (2.2, 2.5), (4.6, 2.5)
TRY = _arg('--try')
if TRY not in (None, 'hold', 'past', 'turn'): sys.exit('g_meet: --try %s is not one of hold, past, turn' % TRY)

stand(dog, 0.0, loc=D, facing=0)                            # facing east, toward BEN
stand(ben, 0.0, loc=B, facing=180)                          # facing west, toward the dog
if TRY == 'hold': hold(prop_cyl('BALL', 0.035, 0.07, at=(2.0, 2.2, 0.035)), dog, t=0.5)
sit(dog, 1.0, D)
if TRY == 'turn': turn(dog, 4.0, 5.5, 90)                    # (before the look, which is aimed through its hold)
look_at(dog, 2.5, eyes_world(ben, 2.5), hold=7.0)           # up at BEN's eyes
look_at(ben, 3.0, eyes_world(dog, 3.0), hold=7.0)           # down at the dog's
if TRY == 'past': look_at(dog, 7.5, (0.4, 2.5, 0.4))         # behind it

if has('--looks'):
    import looks
    looks.report('DOG', lambda t: eyes_world(ben, t), (3.5, 4.5, 5.0, 5.5, 6.5) if TRY == 'turn' else (3.5, 5.0, 6.5))
    looks.report('BEN', lambda t: eyes_world(dog, t), (3.5, 5.0, 6.5))
    sys.exit(0)

shot('1', 0.0, 3.0, 63, (3.4, -0.9, 1.1), (3.4, 2.5, 0.7), in_frame=['DOG', 'BEN'])
shot('2', 3.0, 6.0, 47, (3.25, 1.75, 0.5), eyes_world(dog, 4.5), in_frame=['DOG'])      # aimed at the dog's eyes
shot('3', 6.0, 8.0, 63, (1.3, 2.05, 0.75), (4.6, 2.5, 1.2), in_frame=['DOG', 'BEN'])     # over the dog, onto BEN
run(moves=[dict(who='DOG', what='sits and looks up at BEN', t=[1.0, 7.0]), dict(who='BEN', what='looks down at the dog', t=[3.0, 7.0])],
    points={'DOG_eyes': ('eyes', 'DOG'), 'BEN_eyes': ('eyes', 'BEN')})
