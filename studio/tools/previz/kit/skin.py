"""Where a pinned model's skin is (#175): the places on a body that a movement lays a hand on, measured on the model's own mesh.

The kit's rounded boxes (talk.py regions()) are a few centimetres off the skin of many a body, so a hand put on them hangs before a
belly or sinks into a cheek. play() asks here when a movement touches the body, in the grey previz as in the take: both read the same
.blend, so both key alike. The file is read into a scene of its own and everything it brought is taken out again."""
import importlib, os, sys
from . import body, cast

AROUND = 0.02                 # body units: which way a place faces is the skin's way this far round it, not one wrinkle's
WAY = {'hip': 'x'}            # a hip is looked for from the side, every other place from the front


def _measures():
    """tools/blender/measures.py: a mesh's points, triangles and weights as take_check.py has them"""
    at = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'blender'); was = list(sys.path); sys.path.insert(0, at)
    try: return importlib.import_module('measures')
    finally: sys.path[:] = was


def surfaces(film, key):
    """{'head', 'torso': a BVHTree} of the skin of the model pinned to key, in the kit's rest pose (body coords); None for a grey figure and an own rig"""
    import bpy
    pin = cast.pinned(film, key); kind = pin and (pin['data'].get('rig') or {}).get('kind')
    if not pin or kind in (None, 'own'): return None
    blend = os.path.join(pin['dir'], '%s-model-v%d.blend' % (pin['cid'], pin['version']))
    if not os.path.isfile(blend): return None
    kept = lambda: [x for p in bpy.data.bl_rna.properties if p.type == 'COLLECTION' for x in getattr(bpy.data, p.identifier)]; was = {x.session_uid for x in kept()}
    try: return _read(key, pin, kind, blend)
    except OSError as e: sys.exit('previz kit: play(): %s: its model %s can\'t be read: %s' % (key, os.path.basename(blend), str(e).strip()))
    finally: bpy.data.batch_remove([x for x in kept() if x.session_uid not in was])


def _read(key, pin, kind, blend):
    import bpy, numpy as np
    from mathutils.bvhtree import BVHTree
    M = _measures(); k = body.H / float(pin['data'].get('height') or body.H)
    with bpy.data.libraries.load(blend, link=False) as (src, dst): names = list(src.objects); dst.objects = list(names)
    named = {n: o for n, o in zip(names, dst.objects) if o is not None}; sc = bpy.data.scenes.new('skin')
    for o in named.values(): sc.collection.objects.link(o)
    if kind == 'external':
        rig = named[pin['data']['rig']['armature']]; meshes = [o for o in rig.children_recursive if o.type == 'MESH' and not o.get('hh_face')]; cast.loosen(rig); cast.quiet_keys(meshes)
        carry = cast.pose_corrected(key, rig, cast.rest_correction(key, pin), pin)[2]; rig.data.pose_position = 'POSE'; kit_of = cast.kit_of(carry, {b.name: b.parent and b.parent.name for b in rig.data.bones})
        sc.view_layers[0].update(); v = M.points(meshes, sc.view_layers[0].depsgraph); W = [M.weights(o, rig, kit_of) for o in meshes]
    else:
        meshes = [o for o in named.values() if o.type == 'MESH' and not o.get('hh_face')]; v = np.array([p.co for o in meshes for p in o.data.vertices]); W = [M.weights(o) for o in meshes]
    zone = np.vstack(W).argmax(1); tris = M.faces(meshes); on = lambda *zones: tris[np.isin(zone, [M.ZONES.index(z) for z in zones])[tris].all(1)]
    return {n: BVHTree.FromPolygons((v * k).tolist(), t.tolist()) for n, t in (('head', on('head')), ('torso', on('spine', 'hips'))) if len(t)}


def place(tree, p, way, name):
    """(the point of the skin, the way out of the body there) of a place, from the kit's own (p, way): what is first met on the way to it from the front (a
    hip: from its side), or the nearest there is"""
    from mathutils import Vector
    p, way = Vector(p), Vector(way); d = Vector((-way.x, 0, 0)).normalized() if WAY.get(name) == 'x' else Vector((0, 1, 0)); side = Vector((0, 0, 1)).cross(d)
    met = lambda q: tree.ray_cast(q - d * 2.0, d)
    at = met(p)[0]
    if at is None: at = tree.find_nearest(p)[0]
    round_ = [n for u, v in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)) for q, n, *_ in [met(p + side * u * AROUND + Vector((0, 0, v * AROUND)))] if q is not None and (q - at).length < 4 * AROUND]
    out = sum((n if n.dot(d) < 0 else -n for n in round_), Vector()); return tuple(at), tuple(out.normalized()) if out.length > 0.1 else tuple(way)
