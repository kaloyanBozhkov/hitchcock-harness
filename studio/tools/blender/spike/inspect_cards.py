"""M0 spike debug (#64): print the mouth cards of a saved lipsync .blend (where, how big, hidden when) and what a ray from
the front hits at each card's height. Run inside Blender: blender_run.py tools/blender/spike/inspect_cards.py -- <file.blend>"""
import sys, bpy
from mathutils import Vector
path = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
sc = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
for o in sc.objects:
    print('OBJ', o.name, o.type, tuple(round(x, 3) for x in o.matrix_world.translation), tuple(round(x, 3) for x in o.dimensions),
          'parent', o.parent.name if o.parent else None, 'hide_render', o.hide_render)
for o in sc.objects:
    if o.name.startswith('mouth-'):
        p = o.matrix_world.translation
        hit, at, n, i, ob, m = sc.ray_cast(dg, Vector((p.x, -10, p.z)), Vector((0, 1, 0)))
        fc = o.animation_data.action.fcurves if o.animation_data and o.animation_data.action else []
        keys = [(round(k.co[0]), k.co[1]) for f in fc if f.data_path == 'hide_render' for k in f.keyframe_points]
        print('CARD', o.name, 'y', round(p.y, 3), 'first hit', ob.name if hit else None, round(at.y, 3) if hit else None, 'keys', keys[:8])
