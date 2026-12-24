"""A real own rig through the kit's helpers (#76, story 76b #93): the Khronos glTF sample Fox (CC0 model by PixelMannen; rig
and clips CC-BY 4.0 by @tomkranis; imported with import_model.py --own and pinned as FOX in the film's blender/cast.json;
the file is not in the repo) idles (Survey), walks a path with a corner at its walk clip's own speed, turns, plays its
Survey again by act() and looks at a point on the ground ahead (look_at by its head bone, over the clip; shot 2 is aimed at
its eyes), runs back down the yard and stops. The film is this folder's film.json (the yard L01), copied into the
film when it has none.
    python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/examples/own-rig/g_fox.py -- --film <film> \\
        [--beauty draft] [--check | --facts | --panels | --project <shot> t1,t2 | --res 270] [--feet] [--looks] [--try fly]
In --beauty only --facts, --project, --feet and --looks run: the yard is grey, and a beauty run renders nothing grey.
--feet prints the straight walk's and the run's FEET lines (feet.py) and stops; --trace a foot's path too. --looks prints
the look's LOOK lines (looks.py) and stops. --try fly asks act() for a clip the Fox has not."""
import os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); sys.path.insert(0, HERE); from kit import *
from kit.core import arg as _arg, has

_fj = os.path.join(_arg('--film') or '', 'previz', 'film.json')
if _arg('--film') and not os.path.exists(_fj):
    os.makedirs(os.path.dirname(_fj), exist_ok=True); shutil.copyfile(os.path.join(HERE, 'film.json'), _fj)

setup('OF1', 21.0, title='the fox')
R = room('L01')
fox = figure('FOX')
if _arg('--try') == 'fly': act(fox, 1.0, 'fly')

WALK = [(0.8, 1.0), (5.8, 1.0), (6.8, 2.6)]                 # 5 m straight, then 1.89 m round the corner: 6.89 m
RUN = [(6.8, 2.6), (0.8, 2.6)]                              # 6 m
stand(fox, 0.0, loc=WALK[0], facing=0)                      # Survey
walk(fox, WALK, 1.5, 11.2)                                  # 6.89 m in 9.7 s: 0.71 m/s, its walk clip's own speed (1.0x)
turn(fox, 11.4, 12.4, 180)                                  # to face west (no turn clip: its walk, shuffled)
act(fox, 12.4, 'idle', 15.8)                                # Survey, by its verb
SPOT = (4.8, 3.4, 0.1)                                      # on the ground ahead, to its right
look_at(fox, 13.0, SPOT, hold=15.2)
walk(fox, RUN, 16.0, 20.0, gait='run')                      # 6 m in 4 s: its run clip at 0.97x, then it stops

if has('--looks'):
    import looks
    looks.report('FOX', SPOT, [round(13.0 + 0.1 * i, 2) for i in range(23)]); sys.exit(0)   # through its hold, every 0.1 s
if has('--feet'):
    import feet
    feet.report('FOX', 1.5, 8.55, trace=has('--trace'))     # the straight 5 m (in 7.05 s)
    feet.report('FOX', 16.0, 20.0); sys.exit(0)

shot('1', 0.0, 12.4, 84, (3.8, -1.85, 1.0), (2.8, 1.6, 0.25), in_frame=['FOX'], move=dict(pt=(4.6, 1.6, 0.25), t0=1.5, t1=11.2))   # pans with it
shot('2', 12.4, 15.8, 47, (5.7, 3.55, 0.45), eyes_world(fox, 14.0), in_frame=['FOX'])    # aimed at its eyes
shot('3', 15.8, 21.0, 84, (3.8, -1.85, 0.9), (4.6, 2.6, 0.25), in_frame=['FOX'], move=dict(pt=(2.8, 2.6, 0.25), t0=16.0, t1=20.0))
run(moves=[dict(who='FOX', what='walks down the yard and round the corner', t=[1.5, 11.2]),
           dict(who='FOX', what='turns, looks at the ground ahead and runs back', t=[11.4, 20.0])], points={'FOX_eyes': ('eyes', 'FOX')})
