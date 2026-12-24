"""The shape-key fixture (#15, story 15c #89): a cute-proportioned figure, 1 m tall in a T-pose, whose face carries shape
keys named as the oculus and arkit face maps name them (tools/blender/facemaps/), built from data and written as a GLB
for import_model.py. A Blender script, from the sandbox through the Mac's runner:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/fixtures/face_keys.py -- \
        --out <film>/cast/C01-<name>/model/source/face-keys.glb [--set full|partial] [--weight KEY=VALUE] [--rig [--clip]]
The body: spheres, ellipsoids and capsules on a chibi's joints (the head 0.325 of the height, as the cute style's
head_to_height wants), remeshed into one surface (voxel, VOXEL m) and smoothed; skin, a shirt and trousers by where each
face is; a dark mouth painted on the head's front (a material, so face_find finds it for --route texture). The eyes are
a second mesh, two dark ellipsoids on the face, each with its blink key (eyeBlinkLeft on the figure's left, +x, and
eyeBlinkRight; each squashes its eye shut); a bow on the shirt's front is a third, with no shape keys, so the import
joins meshes with keys and one without (each mesh's geometry and every key come through: check/import.json's
triangles_in and shape_keys). Each mouth key moves the
vertices around the painted mouth (MOUTH, the move falling off to nothing at the patch's edge) by a mix of MOVES: the
lower lip down (open), the upper lip up, the corners out (wide) or in and forward (round), the lower lip up and back
(F and V); the sides of a Left or Right key only on that side.
    full     the 15 oculus visemes and the arkit keys jawOpen, mouthFunnel, mouthPucker, mouthClose, mouthStretchLeft,
             mouthStretchRight and mouthRollLower (the arkit map's mouthUpperUp* and mouthShrugUpper left out: face.py
             --keys arkit WARNs for them); and sleeveLeft, the left forearm raised 10 mm (no face map's: the rig turns
             the arm to hang, so its move turns with it, check/rig.json's shape_keys_dir)
    partial  viseme_aa, viseme_O, viseme_U, jawOpen and mouthPucker, and the blink keys: no face map matches (face.py
             refuses, naming what the nearest map misses; --route texture then gives it a card)
--weight KEY=VALUE (again for more): that key exported at that value, as a file whose default weights are above 0
(import_model.py WARNs, records it in import.json's shape_keys_at and puts it back to 0).
--rig (#106): the figure on an armature of its own, Mixamo's bones on its joints (JOINTS), each vertex on its nearest one,
so it goes through path C: import_model.py --keep-rig, rig.py --path C, face.py. --clip: and the file's only clip
animates the face, not the bones (CLIP: viseme_aa and the blink over 30 frames), as a talking GLB does: face.py may not
change a key of it (fixtures/key_clips.py prints them), and a scene may not play it (figure_check.py's face.keys_at_rest).
Then, as any model: import_model.py --height 1 --style cute, rig.py (path B: its first run, the grey control,
then --bends), face.py. Prints each key's farthest move (mm) and FACE-KEYS <out> ok."""
import math, os, sys
import bmesh, bpy
import numpy as np
from mathutils import Matrix, Vector

VOXEL = 0.0085                       # the remesh's voxel (m): about 38,000 triangles in all, over the cute style's 30,000
                                     # (the import WARNs and does not decimate a mesh with shape keys)
SKIN, SHIRT, TROUSERS = (0.96, 0.8, 0.7), (0.55, 0.72, 0.92), (0.3, 0.36, 0.6)
LIPS, EYE, BOW = (0.45, 0.1, 0.12), (0.08, 0.06, 0.07), (0.85, 0.3, 0.4)
HEAD = ((0, 0, 0.835), 0.16)         # centre, radius: the head from 0.675 to 0.995 (the import scales it to 1 m)
MOUTH = {'z': 0.775, 'w': 0.05, 'h': 0.03, 'band': (0.032, 0.008)}   # the patch the keys move (half sizes), the painted band's
EYES = {'x': 0.055, 'z': 0.855, 'r': (0.02, 0.008, 0.026)}
# each key: (open, upper up, wide, round, F V) in mm, and the side it moves (None both)
MOVES = {
    'viseme_sil': (0, 0, 0, 0, 0), 'viseme_PP': (-4, -3, 0, 1, 0), 'viseme_FF': (0, 0, 0, 0, 6), 'viseme_TH': (4, 0, 1, 0, 0),
    'viseme_DD': (5, 1, 2, 0, 0), 'viseme_kk': (6, 1, 4, 0, 0), 'viseme_CH': (5, 0, 0, 4, 0), 'viseme_SS': (3, 0, 7, 0, 0),
    'viseme_nn': (4, 2, 0, 0, 0), 'viseme_RR': (5, 0, 0, 5, 0), 'viseme_aa': (14, 3, 0, 0, 0), 'viseme_E': (8, 1, 6, 0, 0),
    'viseme_I': (6, 1, 9, 0, 0), 'viseme_O': (10, 1, 0, 7, 0), 'viseme_U': (6, 0, 0, 10, 0),
    'jawOpen': (16, 0, 0, 0, 0), 'mouthFunnel': (6, 2, 0, 8, 0), 'mouthPucker': (2, 0, 0, 12, 0), 'mouthClose': (-8, -4, 0, 0, 0),
    'mouthStretchLeft': (0, 0, 8, 0, 0, 1), 'mouthStretchRight': (0, 0, 8, 0, 0, -1), 'mouthRollLower': (0, 0, 0, 0, 8),
}
SETS = {'full': list(MOVES), 'partial': ['viseme_aa', 'viseme_O', 'viseme_U', 'jawOpen', 'mouthPucker']}
SLEEVE = (0.25, 0.4, 0.010)          # sleeveLeft: the left arm's vertices from x 0.25 to 0.4 raised this much (m)


# --rig: Mixamo's bones at the figure's joints (where import_model.py's landmarks find them; the left side's, +x), each with
# its parent, head and tail
JOINTS = {'Hips': (None, (0, 0, 0.335), (0, 0, 0.4)), 'Spine': ('Hips', (0, 0, 0.4), (0, 0, 0.46)), 'Spine1': ('Spine', (0, 0, 0.46), (0, 0, 0.52)),
          'Spine2': ('Spine1', (0, 0, 0.52), (0, 0, 0.645)), 'Neck': ('Spine2', (0, 0, 0.645), (0, 0, 0.675)), 'Head': ('Neck', (0, 0, 0.675), (0, 0, 0.995))}
SIDE = {'Shoulder': ('Spine2', (0.02, 0, 0.585), (0.15, 0, 0.585)), 'Arm': ('Shoulder', (0.15, 0, 0.585), (0.285, 0, 0.585)),
        'ForeArm': ('Arm', (0.285, 0, 0.585), (0.39, 0, 0.585)), 'Hand': ('ForeArm', (0.39, 0, 0.585), (0.465, 0, 0.585)),
        'UpLeg': ('Hips', (0.075, 0, 0.335), (0.075, -0.01, 0.198)), 'Leg': ('UpLeg', (0.075, -0.01, 0.198), (0.075, 0, 0.06)),
        'Foot': ('Leg', (0.075, 0, 0.06), (0.075, -0.07, 0.03)), 'ToeBase': ('Foot', (0.075, -0.07, 0.03), (0.075, -0.13, 0.03))}
for part, (up, a, z) in SIDE.items():
    for side, s in (('Left', 1), ('Right', -1)):
        JOINTS[side + part] = (side + up if up in SIDE else up, (s * a[0], *a[1:]), (s * z[0], *z[1:]))
# --clip: {key: [(frame, value)]}
CLIP = {'viseme_aa': [(1, 0.0), (8, 1.0), (15, 0.2), (22, 0.8), (30, 0.0)], 'eyeBlinkLeft': [(1, 0.0), (12, 1.0), (16, 0.0)],
        'eyeBlinkRight': [(1, 0.0), (12, 1.0), (16, 0.0)]}


def argv():
    import argparse
    ap = argparse.ArgumentParser(prog='face_keys.py', description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True, help='the GLB to write')
    ap.add_argument('--set', choices=sorted(SETS), default='full')
    ap.add_argument('--weight', action='append', default=[], metavar='KEY=VALUE',
                    help='export this key at this value (0 to 1), as a file whose default weights are above 0')
    ap.add_argument('--rig', action='store_true', help='on a Mixamo-named armature of its own, for path C')
    ap.add_argument('--clip', action='store_true', help='with --rig: a clip on the face\'s keys, the file\'s only one')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def along(a, b):
    """The matrix that puts a primitive's local z from a to b (its middle at their middle)"""
    a, b = Vector(a), Vector(b)
    return Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(b - a).to_matrix().to_4x4()


def capsule(bm, a, b, r):
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=r, radius2=r, depth=(Vector(b) - Vector(a)).length, matrix=along(a, b))
    for p in (a, b):
        ball(bm, p, (r, r, r))


def ball(bm, c, r):
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0,
                              matrix=Matrix.Translation(c) @ Matrix.Diagonal((*r, 1.0)))


def material(name, rgb):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*rgb, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.8
    return m


def body():
    """The body mesh: the primitives remeshed into one surface and smoothed, its materials by where each face is"""
    bm = bmesh.new()
    ball(bm, HEAD[0], (HEAD[1],) * 3)
    capsule(bm, (0, 0, 0.6), (0, 0, 0.7), 0.045)                            # the neck
    ball(bm, (0, 0, 0.47), (0.125, 0.1, 0.165))                             # the torso
    for s in (1, -1):
        capsule(bm, (0.06 * s, 0, 0.585), (0.4 * s, 0, 0.585), 0.035)       # the arm, straight out
        ball(bm, (0.425 * s, 0, 0.585), (0.04,) * 3)                        # the hand
        capsule(bm, (0.075 * s, 0, 0.36), (0.075 * s, 0, 0.06), 0.05)      # the leg
        capsule(bm, (0.075 * s, 0.015, 0.035), (0.075 * s, -0.1, 0.035), 0.035)   # the foot, forward
    me = bpy.data.meshes.new('parts')
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('parts', me)
    bpy.context.scene.collection.objects.link(o)
    r = o.modifiers.new('voxel', 'REMESH')
    r.mode, r.voxel_size = 'VOXEL', VOXEL
    sm = o.modifiers.new('smooth', 'SMOOTH')
    sm.factor, sm.iterations = 0.5, 6
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    out = bpy.data.objects.new('face-keys-body', me)
    bpy.context.scene.collection.objects.link(out)
    for name, rgb in (('skin', SKIN), ('shirt', SHIRT), ('trousers', TROUSERS), ('lips', LIPS)):
        me.materials.append(material(name, rgb))
    bx, bz = MOUTH['band']
    for f in me.polygons:
        x, y, z = f.center
        f.material_index = (3 if abs(x) < bx and abs(z - MOUTH['z']) < bz and y < -0.1 else
                            1 if 0.33 <= z < 0.64 and abs(x) < 0.14 else 2 if z < 0.33 else 0)
        f.use_smooth = True
    return out


def eyes():
    """The eyes mesh: two dark ellipsoids on the face"""
    c, r = Vector(HEAD[0]), HEAD[1]
    bm = bmesh.new()
    for s in (1, -1):
        x, z = s * EYES['x'], EYES['z']
        y = c.y - math.sqrt(r * r - x * x - (z - c.z) ** 2) + 0.003
        ball(bm, (x, y, z), EYES['r'])
    me = bpy.data.meshes.new('face-keys-eyes')
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material('eyes', EYE))
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new('face-keys-eyes', me)
    bpy.context.scene.collection.objects.link(o)
    return o


def bow():
    """The bow mesh: two flattened balls and a knot on the shirt's front, under the neck; no shape keys"""
    bm = bmesh.new()
    for x, r in ((0.025, (0.022, 0.008, 0.014)), (-0.025, (0.022, 0.008, 0.014)), (0.0, (0.01, 0.009, 0.01))):
        ball(bm, (x, -0.082, 0.6), r)
    me = bpy.data.meshes.new('face-keys-bow')
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material('bow', BOW))
    o = bpy.data.objects.new('face-keys-bow', me)
    bpy.context.scene.collection.objects.link(o)
    return o


def sleeve(v):
    """The left forearm (+x) raised SLEEVE's height"""
    out = v.copy()
    out[(v[:, 0] >= SLEEVE[0]) & (v[:, 0] <= SLEEVE[1]), 2] += SLEEVE[2]
    return out


def coords(o):
    co = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get('co', co)
    return co.reshape(-1, 3)


def mouth_move(v, move):
    """The vertices v moved by a key's MOVES entry (mm), around the painted mouth on the head's front"""
    a, b, c, p, f = (m * 0.001 for m in move[:5])
    side = move[5] if len(move) > 5 else None
    x, z = v[:, 0], v[:, 2] - MOUTH['z']
    w = np.clip(1 - (x / MOUTH['w']) ** 2 - (z / MOUTH['h']) ** 2, 0, 1) ** 2 * (v[:, 1] < -0.1)
    if side:
        w = w * (np.sign(x) == side)
    lower = np.clip(0.5 - z / (2 * MOUTH['band'][1]), 0, 1)
    across = np.clip(x / MOUTH['band'][0], -1, 1)
    d = np.zeros_like(v)
    d[:, 0] = (c - p) * w * across
    d[:, 1] = (-0.5 * p + 0.5 * f * lower) * w
    d[:, 2] = (-a * lower + b * (1 - lower) + f * lower) * w
    return v + d


def blink(v, s):
    """The eye on side s (+1 the figure's left, +x) squashed shut about its middle"""
    on = np.sign(v[:, 0]) == s
    out = v.copy()
    out[on, 2] = EYES['z'] + (v[on, 2] - EYES['z']) * 0.08
    return out


def keys(o, shapes):
    """o's shape keys from {name: its vertices}: a basis, then each; returns {name: its farthest move (mm)}"""
    base = coords(o)
    o.shape_key_add(name='Basis', from_mix=False)
    far = {}
    for name, co in shapes.items():
        kb = o.shape_key_add(name=name, from_mix=False)
        kb.data.foreach_set('co', co.ravel())
        kb.value = 0.0                               # a new key may start at 1: the GLB's weights are its values
        far[name] = round(float(np.linalg.norm(co - base, axis=1).max()) * 1000, 2)
    return far


def rig(meshes, rides):
    """--rig: the armature on JOINTS, each mesh its child with an Armature modifier, each vertex 1.0 on the bone rides names
    for the mesh, else on the bone nearest to it"""
    ad = bpy.data.armatures.new('face-keys-rig')
    arm = bpy.data.objects.new('face-keys-rig', ad)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for b, (up, h, t) in JOINTS.items():
        e = ad.edit_bones.new('mixamorig:' + b)
        e.head, e.tail, e.parent = h, t, ad.edit_bones['mixamorig:' + up] if up else None
    bpy.ops.object.mode_set(mode='OBJECT')
    names, a, z = list(JOINTS), *(np.array([j[k] for j in JOINTS.values()], float) for k in (1, 2))
    for o in meshes:
        v, d = coords(o), z - a
        t = np.clip(((v[:, None] - a) * d).sum(2) / (d * d).sum(1), 0, 1)
        near = np.linalg.norm(v[:, None] - (a + t[..., None] * d), axis=2).argmin(1)
        for k, b in enumerate(names):
            on = list(range(len(v))) if rides.get(o) == b else [] if o in rides else np.nonzero(near == k)[0].tolist()
            if on:
                o.vertex_groups.new(name='mixamorig:' + b).add(on, 1.0, 'REPLACE')
        o.parent = arm
        o.modifiers.new('Armature', 'ARMATURE').object = arm
    return arm


def clip(meshes):
    """--clip: CLIP keyed on the meshes' shape keys, one action a mesh, as the file's own animation"""
    for o in meshes:
        for name, ks in CLIP.items():
            kb = o.data.shape_keys.key_blocks.get(name)
            for f, x in ks if kb else ():
                kb.value = x
                kb.keyframe_insert('value', frame=f)
        o.data.shape_keys.animation_data.action.name = f'talk-{o.name}'
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, max(f for ks in CLIP.values() for f, _ in ks)
    sc.frame_set(1)


def main():
    A = argv()
    if A.clip and not A.rig:
        sys.exit('FACE-KEYS refused: --clip goes with --rig')
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    b, e, w_ = body(), eyes(), bow()
    v = coords(b)
    far = keys(b, dict({k: mouth_move(v, MOVES[k]) for k in SETS[A.set]}, **({'sleeveLeft': sleeve(v)} if A.set == 'full' else {})))
    w = coords(e)
    far.update(keys(e, {'eyeBlinkLeft': blink(w, 1), 'eyeBlinkRight': blink(w, -1)}))
    for kv in A.weight:                              # --weight: the GLB's default weight for that key (the import WARNs)
        k, v = kv.split('=')
        next(o for o in (b, e) if o.data.shape_keys.key_blocks.get(k)).data.shape_keys.key_blocks[k].value = float(v)
    out = os.path.abspath(A.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    arm = rig((b, e, w_), {e: 'Head', w_: 'Spine2'}) if A.rig else None
    if A.clip:
        clip((b, e))
    for o in bpy.data.objects:
        o.select_set(o in (b, e, w_, arm))
    bpy.context.view_layer.objects.active = b
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=True, export_morph=True)
    tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in (b, e, w_)}
    print(f'FACE-KEYS set {A.set}: {sum(tris.values())} triangles {tris}, {len(far)} keys; farthest move (mm) {far}')
    print(f'FACE-KEYS {out} ok')


if __name__ == '__main__':
    main()
