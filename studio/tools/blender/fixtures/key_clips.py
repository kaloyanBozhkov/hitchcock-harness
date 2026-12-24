"""The clips on a version's shape keys, printed (#106): each action that keys one, its keys and their digest, and which mesh
plays it. Run before and after face.py, which may not change them (fixtures/face_keys.py --rig --clip makes the fixture):
the KEY CLIPS line is then the same.
    .venv/bin/python tools/previz/blender_run.py tools/blender/fixtures/key_clips.py -- <v<N>/<CID>-model-v<N>.blend>"""
import hashlib, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'previz'))
import bpy
from kit.cast import action_curves

blend = sys.argv[sys.argv.index('--') + 1]
with bpy.data.libraries.load(blend, link=False) as (src, dst):
    dst.objects, dst.actions = list(src.objects), list(src.actions)
plays = {o.name: o.data.shape_keys.animation_data.action for o in dst.objects
         if o is not None and o.type == 'MESH' and o.data.shape_keys and o.data.shape_keys.animation_data}
lines = []
for act in sorted({a for a in list(dst.actions) + list(plays.values()) if a is not None}, key=lambda a: a.name):
    keyed = sorted((fc.data_path, [(round(kp.co[0], 4), round(kp.co[1], 4), kp.interpolation) for kp in fc.keyframe_points])
                   for fc in action_curves(act) if fc.data_path.startswith('key_blocks'))
    for path, ks in keyed:
        print('KEY CLIP %s %s: %s' % (act.name, path, ' '.join('%g=%g' % k[:2] for k in ks)))
    if keyed:
        lines.append('%s %d curves %s, played by %s' % (act.name, len(keyed), hashlib.sha1(repr(keyed).encode()).hexdigest()[:12],
                                                        ', '.join(sorted(n for n, a in plays.items() if a == act)) or 'no mesh'))
print('KEY CLIPS %s: %s' % (os.path.basename(blend), '; '.join(lines) or 'none'))
