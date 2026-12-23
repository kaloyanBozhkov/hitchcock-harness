"""The quad fixture (#76, story 76a #92): a box dog with a rig of its own and five clips, built from data, the test animal of
every own-rig story (no download, no licence, its numbers known). Written as a .blend, a GLB and an FBX for
import_model.py --own. A Blender script, from the sandbox through the Mac's runner:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/fixtures/own-rig/quad.py -- \
        --out <film>/cast/C01-<name>/model/source [--name quad] [--root bone|object]
The dog: about 0.6 m tall, facing -Y, its left at +X. BONES, 20 of them: Root (the hips, the body), Spine, Neck, Head and Jaw,
Tail.1 to Tail.3, and each leg's Leg, Shin and Paw (FL, FR, BL, BR; each Paw's tail on the floor, pointing -Y). One mesh,
a box of SUB cuts per bone, about 3.8k triangles, each vertex weighted to its bone and, near the bone's head, blended
into its parent's (BLEND of the bone's length: the weights are made here, deterministic, not by bone heat). A collar
(the rider: a mesh parented to the Neck bone, no weights) rides the neck.
The clips, at 24 fps:
    Idle  frames 1-49 (2 s), a breath: the body bobs, the spine and the head turn a little; a loop
    Walk  frames 1-25 (1 s, keyed every frame), the legs in diagonal pairs, each paw planted half the cycle (it stays
          where it was put down) and swung forward the other half, the hips 4 cm lower; the body moves STRIDE m forward
          (-Y): on the Root bone (--root bone) or on the armature object's own location (--root object), the root
          motion the import strips
    Sit   frames 1-25, a one-shot: the hips go down onto the hind legs' hocks, the chest up, the paws on the floor
          throughout (within 2 mm), held at the end
    Wag   frames 1-13, the tail alone, side to side: a loop for the over layer
    Fly   frames 1-25, an ungrounded hop: the body HOP m up and down, the legs tucked (grounded false)
--loose adds Ball, a mesh parented to nothing, which the import refuses by name. --short makes Walk end a frame before
its loop point (frames 1-24 of a 24-frame cycle: the import's open loop). --turn <deg> turns the armature object about Z
(it faces away from -Y) and --lie lays it on its side as a Y-up file does (its up along +Y), for the import's facing
and up; both with --root bone.
The broken copies, for clip_check.py (each fault named by its gate): --sink [M] keys Walk's Root 4 cm (or M) lower (its
feet under the floor: walk.lowest; --sink 0.014 imported at 1.70 m is a 4 cm sink there), --skate slides its planted
paws at half the body's speed (walk.slide), --seam turns Idle's Spine 10 degrees more at its last frame (a pop at the wrap: idle.loop_seam;
the import calls it a one-shot: model.py clips <film> C01 <N> --loop idle=yes), --unweighted leaves the first vertex in no
vertex group (rig.zero_weight).
Writes <out>/<name>.blend, <name>.glb (export_animation_mode ACTIONS) and <name>.fbx (every action baked, no leaf
bones). Prints its bones, each clip and QUAD <out>/<name> ok."""
import math, os, sys
import bmesh, bpy
from mathutils import Matrix, Vector

STRIDE, HOP, SUB, BLEND = 0.5, 0.25, 3, 0.25
SINK, SEAM, SKATE = 0.04, 10.0, 0.5     # --sink: Walk's Root this much lower (m); --seam: Idle's last frame this far off
                                        # (deg); --skate: a planted paw moves this share of the body's speed
LEG, WALK_DROP, LIFT = (0.14, 0.12), 0.04, 0.04   # Walk: a leg's two bones (m), the hips lowered, a swung paw's lift
X, YF, YB = 0.08, -0.16, 0.16           # the legs: half the track, the front and back legs' y
# bone: (head, tail, parent, its box's half size across: x, z), metres
LEGS = {f'{part}.{k}': v for k, x, y in (('FL', X, YF), ('FR', -X, YF), ('BL', X, YB), ('BR', -X, YB))
        for part, v in (('Leg', ((x, y, 0.30), (x, y, 0.16), 'Spine' if k[0] == 'F' else 'Root', (0.035, 0.035))),
                        ('Shin', ((x, y, 0.16), (x, y, 0.04), f'Leg.{k}', (0.03, 0.03))),
                        ('Paw', ((x, y, 0.04), (x, y - 0.06, 0.0), f'Shin.{k}', (0.035, 0.02))))}
BONES = {
    'Root': ((0, 0.2, 0.36), (0, 0.0, 0.36), None, (0.12, 0.08)),
    'Spine': ((0, 0.0, 0.36), (0, -0.2, 0.38), 'Root', (0.11, 0.08)),
    'Neck': ((0, -0.2, 0.40), (0, -0.28, 0.50), 'Spine', (0.05, 0.05)),
    'Head': ((0, -0.28, 0.52), (0, -0.46, 0.52), 'Neck', (0.07, 0.06)),
    'Jaw': ((0, -0.32, 0.47), (0, -0.46, 0.45), 'Head', (0.05, 0.02)),
    'Tail.1': ((0, 0.2, 0.40), (0, 0.3, 0.45), 'Root', (0.025, 0.025)),
    'Tail.2': ((0, 0.3, 0.45), (0, 0.4, 0.50), 'Tail.1', (0.02, 0.02)),
    'Tail.3': ((0, 0.4, 0.50), (0, 0.5, 0.55), 'Tail.2', (0.015, 0.015)),
    **LEGS,
}
FPS = 24


def argv():
    import argparse
    ap = argparse.ArgumentParser(prog='quad.py', description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True, help='the folder to write into (a film\'s cast/<CID>-<name>/model/source/)')
    ap.add_argument('--name', default='quad', help='the files\' stem (default quad)')
    ap.add_argument('--root', choices=('bone', 'object'), default='bone', help='where Walk\'s root motion is keyed')
    ap.add_argument('--short', action='store_true', help='Walk ends a frame before its loop point (frames 1-24 of a '
                    '24-frame cycle)')
    ap.add_argument('--turn', type=float, default=0, help='the armature object turned this many degrees about Z (it no '
                    'longer faces -Y; --root bone)')
    ap.add_argument('--lie', action='store_true', help='the armature object turned -90 degrees about X: lying, its up '
                    'along +Y, as a Y-up file (--root bone)')
    ap.add_argument('--loose', action='store_true', help='a mesh of its own beside the dog, parented to nothing (the '
                    'import refuses it by name)')
    ap.add_argument('--sink', type=float, nargs='?', const=SINK, default=0.0, metavar='M',
                    help=f'Walk\'s Root keyed this much lower (default {SINK:g} m): its feet under the floor')
    ap.add_argument('--skate', action='store_true', help=f'Walk\'s planted paws slide (they move {SKATE:g} of the body\'s speed)')
    ap.add_argument('--seam', action='store_true', help=f'Idle\'s Spine {SEAM:g} degrees off at its last frame: a pop at the wrap')
    ap.add_argument('--unweighted', action='store_true', help='the first vertex in no vertex group: a vertex no bone moves')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def body(unweighted=False):
    """The mesh, one box per bone (each its own piece), and its weights: {bone: [(vertex, weight)]}; unweighted: the
    first vertex left out of them"""
    bm = bmesh.new()
    owner = []
    for name, (h, t, _, half) in BONES.items():
        before = len(bm.verts)
        geom = bmesh.ops.create_cube(bm, size=1.0)
        edges = list({e for v in geom['verts'] for e in v.link_edges})
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=SUB, use_grid_fill=True)
        bm.verts.ensure_lookup_table()
        new = bm.verts[before:]
        a, b = Vector(h), Vector(t)
        along = (b - a).normalized()
        side = Vector((1, 0, 0)) if abs(along.x) < 0.9 else Vector((0, 1, 0))
        up = along.cross(side).normalized()
        side = up.cross(along).normalized()
        M = Matrix((side * (2 * half[0]), along * (b - a).length, up * (2 * half[1]))).transposed()
        mid = (a + b) / 2
        for v in new:
            v.co = mid + M @ v.co
        owner += [name] * len(new)
    me = bpy.data.meshes.new('Quad')
    bm.to_mesh(me)
    bm.free()
    mesh = bpy.data.objects.new('Quad', me)
    bpy.context.collection.objects.link(mesh)
    weights = {name: [] for name in BONES}
    for i, (v, name) in enumerate(zip(me.vertices, owner)):
        h, t, parent, _ = BONES[name]
        a, b = Vector(h), Vector(t)
        k = max(0.0, min(1.0, (v.co - a).dot(b - a) / (b - a).length_squared))
        share = 0.5 * (1 - k / BLEND) if parent and k < BLEND else 0.0       # the parent's, near the joint
        weights[name].append((i, 1 - share))
        if share:
            weights[parent].append((i, share))
    for name, vw in weights.items():
        g = mesh.vertex_groups.new(name=name)
        for i, w in vw:
            if not (unweighted and i == 0):
                g.add([i], w, 'REPLACE')
    return mesh


def collar():
    """The rider: a ring of a box around the neck, parented to the Neck bone (set in main())"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = (v.co.x * 0.13, -0.235 + v.co.y * 0.03, 0.44 + v.co.z * 0.11)
    me = bpy.data.meshes.new('Collar')
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('Collar', me)
    bpy.context.collection.objects.link(o)
    return o


def rig():
    ad = bpy.data.armatures.new('QuadRig')
    arm = bpy.data.objects.new('QuadRig', ad)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for name, (h, t, parent, _) in BONES.items():
        e = ad.edit_bones.new(name)
        e.head, e.tail, e.roll = h, t, 0.0
        if parent:
            e.parent = ad.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


def key(arm, action, frames, pose, period=None):
    """action keyed on arm at each frame: pose(k) (k from 0 to 1 over the frames, or over period frames: a cycle whose
    loop point is after its last frame, keyed every frame) -> {bone or '': {location, rotation_euler}} ('': the
    armature object)"""
    arm.animation_data.action = action                 # (Blender 4.4+: the first key makes the armature's slot)
    f0, f1 = frames
    for f in range(f0, f1 + 1, 1 if period or f1 - f0 <= 12 else 2):
        k = (f - f0) / (period or (f1 - f0))
        for bone, channels in pose(k).items():
            target = arm if bone == '' else arm.pose.bones[bone]
            for path, value in channels.items():
                setattr(target, path, value)
                target.keyframe_insert(path, frame=f)
    action.use_fake_user = True
    return action


def idle_on(seam):
    def idle(k):
        s = math.sin(2 * math.pi * k)
        off = math.radians(SEAM) if seam and k >= 1 else 0.0
        return {'Root': {'location': (0, 0, 0.006 * s)}, 'Spine': {'rotation_euler': (math.radians(2) * s + off, 0, 0)},
                'Head': {'rotation_euler': (math.radians(-4) * s, 0, math.radians(5) * s)}}
    return idle


def leg_angles(dy, dz):
    """a leg's Leg and Shin turns about X (rad; + swings it back, +Y) that put its ankle (the Shin's tail) dy along Y and dz
    up from its hip: two bones, LEG long, the knee forward"""
    d = math.hypot(dy, dz)
    t2 = math.acos(max(-1.0, min(1.0, (d * d - LEG[0] ** 2 - LEG[1] ** 2) / (2 * LEG[0] * LEG[1]))))
    return math.atan2(dy, -dz) - math.atan2(LEG[1] * math.sin(t2), LEG[0] + LEG[1] * math.cos(t2)), t2


def walk_on(root, sink=0.0, skate=1.0):
    """Walk: the legs in diagonal pairs (FL with BR), each half a cycle planted and half swung through LIFT; a planted paw
    stays where it was put down while the body moves STRIDE a cycle over it (each ankle at the leg's own place by
    leg_angles(), the paw kept level), the hips WALK_DROP lower than at rest so a leg reaches. sink: the Root that much
    lower still (--sink); skate: a planted paw moves this share of the body's speed (--skate: it slides)"""
    def walk(k):
        out = {'Root': {'location': (0, STRIDE * k if root == 'bone' else 0, -WALK_DROP - sink)}}
        if root == 'object':
            out[''] = {'location': (0, -STRIDE * k, 0)}
        half = STRIDE / 4 * skate                      # the ankle's reach ahead of and behind the hip, planted
        for leg, phase in (('FL', 0), ('BR', 0), ('FR', 0.5), ('BL', 0.5)):
            u = (k + phase) % 1.0
            dy = -half + 4 * half * u if u < 0.5 else half - 4 * half * (u - 0.5)
            lift = 0.0 if u < 0.5 else LIFT * math.sin(2 * math.pi * (u - 0.5))
            t1, t2 = leg_angles(dy, -(0.26 - WALK_DROP) + lift)
            out[f'Leg.{leg}'] = {'rotation_euler': (t1, 0, 0)}
            out[f'Shin.{leg}'] = {'rotation_euler': (t2, 0, 0)}
            out[f'Paw.{leg}'] = {'rotation_euler': (-(t1 + t2), 0, 0)}
        return out
    return walk


def sit(k):
    """the hips down onto the hind legs' hocks and the chest up, the four paws on the floor all the way (the posed mesh's
    lowest point within 2 mm of it, clip_check.py's sit.lowest and sit.float): the angles fitted to these boxes"""
    e = 0.5 - 0.5 * math.cos(math.pi * k)              # eased 0 to 1
    return {'Root': {'location': (0, -0.04 * e, -0.10 * e), 'rotation_euler': (math.radians(16) * e, 0, 0)},
            **{f'Leg.B{s}': {'rotation_euler': (math.radians(-19) * e, 0, 0)} for s in 'LR'},
            **{f'Shin.B{s}': {'rotation_euler': (math.radians(2) * e, 0, 0)} for s in 'LR'},
            **{f'Paw.B{s}': {'rotation_euler': (math.radians(-59) * e, 0, 0)} for s in 'LR'},
            **{f'Leg.F{s}': {'rotation_euler': (math.radians(20) * e, 0, 0)} for s in 'LR'}}


def wag(k):
    s = math.radians(30) * math.sin(2 * math.pi * k)
    return {f'Tail.{i}': {'rotation_euler': (0, 0, s)} for i in (1, 2, 3)}


def fly(k):
    up = HOP * math.sin(math.pi * k)
    tuck = math.radians(40) * math.sin(math.pi * k)
    return {'Root': {'location': (0, 0, up)}, **{f'Leg.{l}': {'rotation_euler': (tuck * (1 if l[0] == 'F' else -1), 0, 0)}
                                                for l in ('FL', 'FR', 'BL', 'BR')}}


def stash(arm, actions):
    """Each action on a muted NLA track of its own (the exporters find them there too), none active, the rig at rest"""
    ad = arm.animation_data
    for a in actions:
        t = ad.nla_tracks.new()
        t.name, t.mute = a.name, True
        strip = t.strips.new(a.name, int(a.frame_range[0]), a)
        if hasattr(strip, 'action_slot') and strip.action_slot is None and len(a.slots):
            strip.action_slot = a.slots[0]
    ad.action = None
    arm.location = (0, 0, 0)
    for pb in arm.pose.bones:
        pb.location, pb.rotation_euler = (0, 0, 0), (0, 0, 0)


def main():
    A = argv()
    if (A.turn or A.lie) and A.root != 'bone':
        sys.exit('quad.py: --turn and --lie turn the armature object, which --root object keys: use --root bone')
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.render.fps, sc.render.fps_base = FPS, 1.0
    mesh, arm, ring = body(A.unweighted), rig(), collar()
    if A.loose:
        ball = bpy.data.objects.new('Ball', bpy.data.meshes.new('Ball'))
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.1); bm.to_mesh(ball.data); bm.free()
        ball.location = (0.3, -0.5, 0.05)
        bpy.context.collection.objects.link(ball)
    mesh.parent = arm
    mesh.modifiers.new('Armature', 'ARMATURE').object = arm
    ring.parent, ring.parent_type, ring.parent_bone = arm, 'BONE', 'Neck'
    neck = arm.data.bones['Neck']                          # a bone child hangs from its bone's tail
    ring.matrix_parent_inverse = (arm.matrix_world @ neck.matrix_local @ Matrix.Translation((0, neck.length, 0))).inverted()
    arm.animation_data_create()
    clips = [('Idle', (1, 49), idle_on(A.seam), None),
             ('Walk', (1, 24) if A.short else (1, 25), walk_on(A.root, A.sink, SKATE if A.skate else 1.0), 24),
             ('Sit', (1, 25), sit, None), ('Wag', (1, 13), wag, None), ('Fly', (1, 25), fly, None)]
    actions = [key(arm, bpy.data.actions.new(name), frames, pose, period) for name, frames, pose, period in clips]
    stash(arm, actions)
    arm.rotation_mode = 'XYZ'
    arm.rotation_euler = (math.radians(-90) if A.lie else 0, 0, math.radians(A.turn))
    sc.frame_start, sc.frame_end = 1, 49
    sc.frame_set(1)
    os.makedirs(A.out, exist_ok=True)
    stem = os.path.join(A.out, A.name)
    bpy.ops.wm.save_as_mainfile(filepath=stem + '.blend', check_existing=False)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in [mesh, arm, ring] + ([bpy.data.objects['Ball']] if A.loose else []):
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(filepath=stem + '.glb', export_format='GLB', use_selection=True, export_animations=True,
                              export_animation_mode='ACTIONS')
    fbx = getattr(bpy.ops.export_scene, 'fbx', None) if 'fbx' in dir(bpy.ops.export_scene) else None
    if fbx:
        fbx(filepath=stem + '.fbx', use_selection=True, object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False,
            bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
            bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0)
    else:
        print('QUAD WARN this Blender has no FBX exporter (bpy.ops.export_scene.fbx): no .fbx')
    tris = sum(len(p.vertices) - 2 for p in mesh.data.polygons)
    print('QUAD bones ' + ', '.join(f'{n} ({p[2] or "-"})' for n, p in BONES.items()))
    print(f'QUAD mesh {len(mesh.data.vertices)} vertices, {tris} triangles; rider Collar on Neck')
    for a in actions:
        print(f'QUAD clip {a.name} frames {a.frame_range[0]:g} to {a.frame_range[1]:g}')
    print(f'QUAD walk root motion {STRIDE} m forward on the {"Root bone" if A.root == "bone" else "armature object"}')
    print(f'QUAD {stem} ok')


if __name__ == '__main__':
    main()
