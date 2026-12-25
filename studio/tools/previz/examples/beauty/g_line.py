"""The smallest scene that runs as a previz and as a beauty run: one character says a line, two shots, 1 s. Any Blender film
with a character pinned in blender/cast.json and its style frozen will do:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/examples/beauty/g_line.py -- --film <film> \\
        --tag BAKER --id S99 [--beauty draft|final] [--check | --res 270] [--grey-room]
--id: a scene id the film does not use, for this writes that scene's previz.
--grey-room adds a grey room, a grey box and a figure with no model: a previz shows them, a beauty run refuses them by name."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); from kit import *
from kit.core import arg as _arg, has

if not _arg('--id'): sys.exit('g_line: give --id, a scene id the film does not use (S99): this makes a scene of its own')
setup(_arg('--id'), 1.0, title='A line')
if has('--grey-room'):
    room({'floor': [0, 0, 4, 3], 'height': 2.6}, name='L01')
    prop_box('CASE', (0.2, 0.2, 0.2), at=(2.5, 1.5, 0.1))
    stand(figure('GUEST', height=1.6), 0.0, loc=(3.2, 1.5), facing=270)
who = figure(_arg('--tag'))
stand(who, 0.0, loc=(2.0, 1.5), facing=270)
idle(who, 0.0, 1.0)

e = eyes_world(who, 0.0)
sun('key', 240, 40, 2.0); world((0.5, 0.5, 0.55))
shot('1', 0.0, 0.5, 47, (e.x, e.y - 1.3, e.z), e, in_frame=[_arg('--tag')])
shot('2', 0.5, 1.0, 30, (e.x + 0.2, e.y - 1.2, e.z), e, in_frame=[_arg('--tag')], move=dict(pos=(e.x + 0.1, e.y - 1.1, e.z)))
run(lines=[dict(who=_arg('--tag').replace('_', ' '), text='Who left flour all over my counter?', t=[0.1, 0.9])])
