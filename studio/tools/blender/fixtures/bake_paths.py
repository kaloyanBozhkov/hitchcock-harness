"""A saved take's baked path C rigs, listed (#85): each armature named <KEY>.rig, its action's F-curves (data path and
index, and its key count), as JSON to the file given, and a count per kind of path (pose bones' or others).
    .venv/bin/python tools/previz/blender_run.py tools/blender/fixtures/bake_paths.py -- <take .blend> <out.json>"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'previz'))
import bpy
from kit.core import fcurves

blend, out = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.open_mainfile(filepath=blend)
got = {}
for o in bpy.data.objects:
    if o.type == 'ARMATURE' and o.name.endswith('.rig'):
        got[o.name] = {'action': o.animation_data.action.name if o.animation_data and o.animation_data.action else None,
                       'fcurves': sorted('%s[%d] %d' % (fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in fcurves(o))}
with open(out, 'w') as fh: json.dump(got, fh, indent=1)
for n, g in got.items():
    pose = [p for p in g['fcurves'] if p.startswith('pose.bones')]
    print('BAKE PATHS %s: %d F-curves, %d on pose bones, others: %s' % (n, len(g['fcurves']), len(pose), [p for p in g['fcurves'] if p not in pose]))
