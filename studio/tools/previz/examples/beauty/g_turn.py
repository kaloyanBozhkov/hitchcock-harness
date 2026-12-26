"""The look in motion: a character close in the frame turns its head from side to side, nods, blinks and moves its mouth, 3 s.
For the light on a moving face, the outline and the closed lids; any Blender film with a pinned character will do:
    .venv/bin/python tools/previz/blender_run.py tools/previz/examples/beauty/g_turn.py -- --film <film> --tag BAKER --beauty draft
It keys the mouth and the lids itself (in kit/faces.py's place, which does it from a line's cues) and has no backdrop: the style's world shows."""
import importlib, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); from kit import *
from kit.core import arg as _arg, set_interp, F

importlib.import_module('kit.faces').apply = lambda B: None
setup(_arg('--id') or 'TURN', 3.0, title='A turn of the head')
who = figure(_arg('--tag')); stand(who, 0.0, loc=(0, 0), facing=270); idle(who, 0.0, 3.0)
for t, nod, turn, tilt in ((0, 0, 0, 0), (0.6, 0, 28, 3), (1.1, 6, 24, 2), (1.9, 0, -28, -3), (2.4, -5, -20, 0), (2.9, 0, 0, 0)): head_turn(who, t, nod, turn, tilt)
for o in [o for o in bpy.data.objects if o.get('hh_face') in ('mouth', 'lids')]:
    if o['hh_face'] == 'mouth': n = len(o['hh_images']); keys = [(i / 8, (i * 5) % n if i % 6 else 0) for i in range(2, 22)] + [(0, 0), (2.75, 0)]; k = 'hh_mouth'
    else: keys = [(0, 0), (0.55, 1), (0.8, 0), (1.85, 1), (2.1, 0), (2.7, 1), (2.85, 0)]; k = 'hh_blink'
    for t, v in sorted(keys): o[k] = v; o.keyframe_insert('["%s"]' % k, frame=F(t))
    set_interp(o, 'CONSTANT')
e = eyes_world(who, 0.0); b = who[0].pose.bones['head'].bone; tall = (b.tail_local - b.head_local).length * who[0].matrix_world.median_scale
shot('1', 0.0, 3.0, 40, (e.x, e.y - 3.4 * tall, e.z), (e.x, e.y, e.z - 0.12 * tall), in_frame=[_arg('--tag')], move=dict(pos=(e.x, e.y - 3.0 * tall, e.z)))
run()
