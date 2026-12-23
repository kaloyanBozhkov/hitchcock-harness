"""The creature fixture (#13, story 13a #84): a four-legged test animal with a rig of its own and one clip, built from data
and written as a GLB for import_model.py --keep-rig. rig.py --path C refuses it (no bone map is a creature's family: the
line names #76), and #76's own rigs import the same way. A Blender script, from the sandbox through the Mac's runner:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/fixtures/creature_rig.py -- \
        --out <film>/cast/C01-<name>/model/source/creature.glb
The body: a box along Y facing -Y, a neck, a head, a tail and four legs (BOXES), one mesh, every vertex 1.0 in its part's
bone's group, and one shape key (KEY: the head raised). The armature: Root (the body), Neck, Head, Tail and Leg.FL,
Leg.FR, Leg.BL, Leg.BR, children of Root. The clip, Walk (frames 1 to 25): Root moves STRIDE m forward (-y) and the legs swing SWING degrees in pairs. Prints its
bones and WALK, and CREATURE <out> ok."""
import math, os, sys
import bmesh, bpy

STRIDE, SWING = 0.5, 20.0
KEY = ('EarsUp', 0.02)               # its one shape key: the head box's vertices this much higher (m), the kept rig's keys
# bone: (head, tail, parent, the part's box centre, its size): metres, the creature 0.6 m tall
BONES = {
    'Root': ((0, 0.25, 0.35), (0, -0.25, 0.35), None, (0, 0, 0.36), (0.26, 0.6, 0.2)),
    'Neck': ((0, -0.25, 0.42), (0, -0.33, 0.5), 'Root', (0, -0.3, 0.47), (0.1, 0.1, 0.14)),
    'Head': ((0, -0.33, 0.5), (0, -0.53, 0.52), 'Neck', (0, -0.42, 0.53), (0.16, 0.22, 0.14)),
    'Tail': ((0, 0.3, 0.4), (0, 0.55, 0.5), 'Root', (0, 0.42, 0.44), (0.05, 0.25, 0.05)),
    **{f'Leg.{k}': ((x, y, 0.28), (x, y, 0.0), 'Root', (x, y, 0.135), (0.07, 0.07, 0.27))
       for k, x, y in (('FL', 0.09, -0.22), ('FR', -0.09, -0.22), ('BL', 0.09, 0.22), ('BR', -0.09, 0.22))},
}


def argv():
    import argparse
    ap = argparse.ArgumentParser(prog='creature_rig.py', description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True, help='the GLB to write')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def body():
    """The mesh: one box per bone, each box's vertices in that bone's group at 1.0"""
    bm, part = bmesh.new(), []
    for name, (_, _, _, c, size) in BONES.items():
        got = bmesh.ops.create_cube(bm, size=1.0)['verts']
        for v in got:
            v.co = [c[i] + v.co[i] * size[i] for i in range(3)]
        part += [name] * len(got)
    me = bpy.data.meshes.new('Creature')
    bm.to_mesh(me)
    bm.free()
    mesh = bpy.data.objects.new('Creature', me)
    bpy.context.collection.objects.link(mesh)
    for name in BONES:
        mesh.vertex_groups.new(name=name).add([i for i, p in enumerate(part) if p == name], 1.0, 'REPLACE')
    mesh.shape_key_add(name='Basis')
    ears = mesh.shape_key_add(name=KEY[0])
    for i, p in enumerate(part):
        if p == 'Head':
            ears.data[i].co.z += KEY[1]
    return mesh


def rig():
    """The armature, in edit mode from BONES"""
    ad = bpy.data.armatures.new('CreatureRig')
    arm = bpy.data.objects.new('CreatureRig', ad)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for name, (h, t, parent, _, _) in BONES.items():
        e = ad.edit_bones.new(name)
        e.head, e.tail = h, t
        if parent:
            e.parent = ad.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    return arm


def walk(arm):
    """Walk: Root STRIDE m forward (its bone points -y, so along its own y) over frames 1 to 25, the legs swinging"""
    arm.animation_data_create()
    arm.animation_data.action = bpy.data.actions.new('Walk')
    for f in (1, 7, 13, 19, 25):
        k = (f - 1) / 24
        root = arm.pose.bones['Root']
        root.location = (0, STRIDE * k, 0)
        root.keyframe_insert('location', frame=f)
        swing = math.radians(SWING) * math.sin(2 * math.pi * k)
        for name, sign in (('Leg.FL', 1), ('Leg.BR', 1), ('Leg.FR', -1), ('Leg.BL', -1)):
            pb = arm.pose.bones[name]
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (sign * swing, 0, 0)
            pb.keyframe_insert('rotation_euler', frame=f)
    return arm.animation_data.action


def main():
    A = argv()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    mesh, arm = body(), rig()
    mesh.parent = arm
    mesh.modifiers.new('Armature', 'ARMATURE').object = arm
    act = walk(arm)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 25
    os.makedirs(os.path.dirname(os.path.abspath(A.out)), exist_ok=True)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in (mesh, arm):
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=A.out, export_format='GLB', use_selection=True, export_animations=True)
    print('CREATURE bones ' + ', '.join(f'{n} ({p[2] or "-"})' for n, p in BONES.items()))
    print(f'CREATURE WALK {act.name} frames {act.frame_range[0]:g} to {act.frame_range[1]:g}, root {STRIDE} m forward')
    print(f'CREATURE {A.out} ok')


if __name__ == '__main__':
    main()
