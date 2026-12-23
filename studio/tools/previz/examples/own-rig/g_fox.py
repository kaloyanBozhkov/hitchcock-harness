"""A real own rig through the kit's helpers (#76, story 76b #93): the Khronos glTF sample Fox (CC0 model by PixelMannen; rig
and clips CC-BY 4.0 by @tomkranis; imported with import_model.py --own and pinned as FOX in the film's blender/cast.json;
the file is not in the repo) idles (Survey), walks a path with a corner at its walk clip's own speed, turns, plays its
Survey again by act(), runs to the crate and stops. The film is this folder's film.json (the yard L01), copied into the
film when it has none.
    python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/examples/own-rig/g_fox.py -- --film <film> \\
        [--beauty draft] [--check | --facts | --res 270] [--feet] [--try fly]
--feet prints the walk's and the run's FEET lines (feet.py) and stops. --try fly asks act() for a clip the Fox has not."""
import os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); sys.path.insert(0, HERE); from kit import *
from kit.core import arg as _arg, has

_fj = os.path.join(_arg('--film') or '', 'previz', 'film.json')
if _arg('--film') and not os.path.exists(_fj):
    os.makedirs(os.path.dirname(_fj), exist_ok=True); shutil.copyfile(os.path.join(HERE, 'film.json'), _fj)

setup('OF1', 17.0, title='the fox')
R = room('L01')
fox = figure('FOX')
if _arg('--try') == 'fly': act(fox, 1.0, 'fly')

WALK = [(1.0, 1.5), (4.0, 1.5), (5.0, 3.0)]                 # 3 m and 1.80 m: 4.80 m
stand(fox, 0.0, loc=WALK[0], facing=0)                      # Survey
walk(fox, WALK, 1.5, 8.3)                                   # 4.80 m in 6.8 s: 0.71 m/s, its walk clip's own speed
turn(fox, 8.5, 9.5, 180)                                    # to face west (no turn clip: its walk, shuffled)
act(fox, 9.5, 'idle', 12.9)                                 # Survey, by its verb
walk(fox, [(5.0, 3.0), (2.0, 3.0)], 13.0, 15.0, gait='run')  # 3 m in 2 s: its run clip at 0.97x, then it stops

if has('--feet'):
    import feet
    feet.report('FOX', 1.5, 8.3, trace=has('--trace')); feet.report('FOX', 13.0, 15.0); sys.exit(0)

shot('1', 0.0, 9.5, 84, (3.0, -1.6, 0.9), (3.0, 2.2, 0.25), in_frame=['FOX'])
shot('2', 9.5, 17.0, 63, (3.5, 0.2, 0.6), (3.5, 3.0, 0.25), in_frame=['FOX'])
run(moves=[dict(who='FOX', what='walks round the corner of the yard', t=[1.5, 8.3]),
           dict(who='FOX', what='turns, looks about and runs off', t=[8.5, 15.0])])
