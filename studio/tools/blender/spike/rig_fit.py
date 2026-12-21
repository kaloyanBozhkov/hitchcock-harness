"""M0 spike (#3, #4): a generated character in place of a kit mannequin, by one of three rig paths. Spike code: may be thrown
away. Imported by rig_scene.py and lipsync_scene.py inside Blender (run through tools/previz/blender_run.py).

    load(path, turn=0, height=1.70, budget=None) -> (mesh, ext_arm | None, facts)
        the GLB imported, joined, turned to face -Y (turn: degrees about Z, from the spike README's table), scaled to
        `height`, feet on z 0, centred; decimated to `budget` triangles when it has more (a mesh with its own armature
        is left whole). facts: triangles before and after, seconds.
    landmarks(mesh) -> dict   shoulder, hand, hip, knee, ankle, neck and head heights read from the T-pose mesh
    char_rig(mesh, name) -> arm   an armature with the kit's bone names (kit.figures.BONES), fitted to the landmarks
    bind_rigid(mesh, arm)   path A: every vertex 100 % on its nearest bone (rigid parts, no blending)
    bind_auto(mesh, arm) -> 'heat' | 'voxel proxy'   path B: Blender's automatic weights; a voxel-remeshed proxy's weights
        copied over when heat weighting leaves vertices with none (open or many-part meshes)
    bone_map(ext_arm, given=None) -> {kit bone: its bone}   path C: Mixamo-like names, else a JSON map file
    drive(arm, kit_arm, mapping=None)   the character's rig reposed to the kit's rest (arms down), its rolls matched, then
        each mapped bone copies the kit bone's local rotation (and the hips its location); parented to the kit figure
    hide_mannequin(kit_arm)   the grey parts hidden in renders
Every helper prints what it did as `spike: …` lines; rig_scene.py gathers them into the take json's `spike` block."""
import math, os, time

import bpy
import numpy as np
from mathutils import Matrix, Vector

from kit import figures as kf

MIXAMO = {'hips': 'Hips', 'spine': 'Spine', 'neck': 'Neck', 'head': 'Head',
          'uarm.L': 'LeftArm', 'farm.L': 'LeftForeArm', 'hand.L': 'LeftHand',
          'uarm.R': 'RightArm', 'farm.R': 'RightForeArm', 'hand.R': 'RightHand',
          'thigh.L': 'LeftUpLeg', 'shin.L': 'LeftLeg', 'foot.L': 'LeftFoot',
          'thigh.R': 'RightUpLeg', 'shin.R': 'RightLeg', 'foot.R': 'RightFoot'}
LOG = []


def say(msg):
    LOG.append(msg)
    print('spike: ' + msg)


def _active(o, mode='OBJECT'):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for x in bpy.context.selected_objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    if mode != 'OBJECT':
        bpy.ops.object.mode_set(mode=mode)


def _verts(mesh):
    co = np.empty(len(mesh.data.vertices) * 3)
    mesh.data.vertices.foreach_get('co', co)
    m = np.array(mesh.matrix_world)
    v = co.reshape(-1, 3)
    return v @ m[:3, :3].T + m[:3, 3]


def _tris(mesh):
    return sum(len(p.vertices) - 2 for p in mesh.data.polygons)


def load(path, turn=0.0, height=1.70, budget=None):
    t0 = time.time()
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    arms = [o for o in new if o.type == 'ARMATURE']
    empties = [o for o in new if o.type == 'EMPTY']
    ext = arms[0] if arms else None
    root = ext
    if not ext:
        for o in meshes:
            _active(o)
            bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
        _active(meshes[0])
        for o in meshes[1:]:
            o.select_set(True)
        if len(meshes) > 1:
            bpy.ops.object.join()
        root = meshes[0]
        meshes = [root]
        for o in empties:
            bpy.data.objects.remove(o)
    mesh = root if not ext else max((o for o in meshes), key=lambda o: len(o.data.vertices))
    tris = sum(_tris(o) for o in meshes)
    # turn to face -Y, then scale and place from the world box of every mesh
    root.rotation_mode = 'XYZ'
    root.rotation_euler.z += math.radians(turn)
    bpy.context.view_layer.update()
    v = np.vstack([_verts(o) for o in meshes])
    lo, hi = v.min(0), v.max(0)
    s = height / (hi[2] - lo[2])
    root.scale = [c * s for c in root.scale]
    root.location = Vector(root.location) - Vector(((lo[0] + hi[0]) / 2 * s, (lo[1] + hi[1]) / 2 * s, lo[2] * s))
    bpy.context.view_layer.update()
    if not ext:
        _active(mesh)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        if budget and tris > budget:
            d = mesh.modifiers.new('decimate', 'DECIMATE')
            d.ratio = budget / tris
            bpy.ops.object.modifier_apply(modifier=d.name)
    facts = {'file': os.path.basename(path), 'triangles_in': tris, 'triangles': sum(_tris(o) for o in meshes),
             'rigged': bool(ext), 'import_s': round(time.time() - t0, 1)}
    say(f'loaded {facts}')
    return mesh, ext, facts


def landmarks(mesh):
    """Joint places on a T-pose mesh facing -Y, its left at +X, feet on z 0 (load() makes it so)."""
    v = _verts(mesh)
    H = v[:, 2].max()
    ax = np.abs(v[:, 0])
    half = ax.max()
    arms = v[ax > 0.75 * half]
    arm_z, arm_y = float(np.median(arms[:, 2])), float(np.median(arms[:, 1]))
    band = v[(v[:, 2] > arm_z - 0.12 * H) & (v[:, 2] < arm_z - 0.04 * H)]
    sh = float(np.percentile(np.abs(band[:, 0]), 95)) if len(band) else 0.35 * half
    if sh > 0.5 * half:    # thick arms (chibi): the band is arm, not torso; take the widest x that reaches down the body
        body = v[(v[:, 2] > H * 0.1) & (v[:, 2] < arm_z)]
        low_z = (arm_z + 0.15 * H) / 2
        edges = np.linspace(0, half, 80)
        for a, b in zip(edges[:-1], edges[1:]):
            s = body[(np.abs(body[:, 0]) >= a) & (np.abs(body[:, 0]) < b)]
            if len(s) and s[:, 2].min() > low_z:
                sh = float(a)
                break
    back = v[(ax < 0.03 * H) & (v[:, 1] > np.median(v[:, 1]))]
    crotch = float(back[:, 2].min()) if len(back) else 0.45 * H
    crotch = min(max(crotch, 0.12 * H), arm_z - 0.15 * H)
    legs = v[v[:, 2] < 0.25 * crotch]
    leg_x = float(np.median(np.abs(legs[:, 0]))) if len(legs) else 0.1 * H
    leg_y = float(np.median(legs[:, 1])) if len(legs) else 0.0
    toe_y = float(legs[:, 1].min()) if len(legs) else leg_y - 0.08 * H
    hip = crotch + 0.03 * H
    neck = arm_z + 0.04 * H
    L = {'H': float(H), 'arm_z': arm_z, 'arm_y': arm_y, 'shoulder_x': sh, 'hand_x': float(half), 'crotch': crotch, 'hip': hip,
         'ankle': 0.06 * H, 'knee': (hip + 0.06 * H) / 2, 'leg_x': leg_x, 'leg_y': leg_y, 'toe_y': toe_y, 'neck': neck,
         'head': neck + 0.03 * H, 'head_to_height': round((H - (neck + 0.03 * H)) / H, 2), 'leg_to_height': round(hip / H, 2)}
    say('landmarks ' + ', '.join(f'{k} {v:.3f}' for k, v in L.items()))
    return L


def char_rig(mesh, name):
    L = landmarks(mesh)
    j = {}
    for s, x in (('L', 1), ('R', -1)):
        sx, hx = L['shoulder_x'], L['hand_x']
        p = lambda f: (x * (sx + f * (hx - sx)), L['arm_y'], L['arm_z'])  # noqa: E731
        j['uarm.' + s] = ((x * sx, L['arm_y'], L['arm_z']), p(0.45))
        j['farm.' + s] = (p(0.45), p(0.8))
        j['hand.' + s] = (p(0.8), p(1.0))
        lx, ly = x * L['leg_x'], L['leg_y']
        j['thigh.' + s] = ((lx, ly, L['hip']), (lx, ly - 0.01, L['knee']))
        j['shin.' + s] = ((lx, ly - 0.01, L['knee']), (lx, ly, L['ankle']))
        j['foot.' + s] = ((lx, ly, L['ankle']), (lx, L['toe_y'], 0.02 * L['H']))
    j['hips'] = ((0, L['leg_y'], L['hip']), (0, L['leg_y'], L['hip'] + 0.07 * L['H']))
    j['spine'] = (j['hips'][1], (0, L['arm_y'], L['neck']))
    j['neck'] = ((0, L['arm_y'], L['neck']), (0, L['arm_y'], L['head']))
    j['head'] = ((0, L['arm_y'], L['head']), (0, L['arm_y'], L['H']))
    ad = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, ad)
    bpy.context.collection.objects.link(arm)
    _active(arm, 'EDIT')
    for b, (_, _, parent) in kf.BONES.items():
        e = ad.edit_bones.new(b)
        e.head, e.tail = j[b]
        e.roll = 0
        if parent:
            e.parent = ad.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh.parent = arm
    return arm, L


def _segments(arm):
    return {b.name: (np.array(arm.matrix_world @ b.head_local), np.array(arm.matrix_world @ b.tail_local)) for b in arm.data.bones}


def bind_rigid(mesh, arm):
    v = _verts(mesh)
    names, dist = [], []
    for n, (h, t) in _segments(arm).items():
        d = t - h
        f = np.clip(((v - h) @ d) / max(d @ d, 1e-9), 0, 1)
        dist.append(np.linalg.norm(v - (h + f[:, None] * d), axis=1))
        names.append(n)
    near = np.argmin(np.vstack(dist), axis=0)
    mesh.vertex_groups.clear()
    for i, n in enumerate(names):
        idx = np.nonzero(near == i)[0].tolist()
        if idx:
            mesh.vertex_groups.new(name=n).add(idx, 1.0, 'REPLACE')
    mesh.modifiers.new('Armature', 'ARMATURE').object = arm
    say(f'path A: {len(names)} bones, every vertex on its nearest bone')


def _unweighted(mesh):
    return sum(1 for v in mesh.data.vertices if not any(g.weight > 1e-4 for g in v.groups))


def bind_auto(mesh, arm):
    _active(mesh)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    t0 = time.time()
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    left = _unweighted(mesh)
    say(f'path B: heat weighting {time.time() - t0:.1f} s, {left} of {len(mesh.data.vertices)} vertices left without a weight')
    if left <= 0.01 * len(mesh.data.vertices):
        return 'heat'
    proxy = mesh.copy()
    proxy.data = mesh.data.copy()
    bpy.context.collection.objects.link(proxy)
    proxy.modifiers.clear()
    proxy.vertex_groups.clear()
    r = proxy.modifiers.new('voxel', 'REMESH')
    r.mode = 'VOXEL'
    r.voxel_size = max(proxy.dimensions) / 90
    _active(proxy)
    bpy.ops.object.modifier_apply(modifier=r.name)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    mesh.vertex_groups.clear()
    for g in proxy.vertex_groups:
        mesh.vertex_groups.new(name=g.name)
    dt = mesh.modifiers.new('weights', 'DATA_TRANSFER')
    dt.object = proxy
    dt.use_vert_data = True
    dt.data_types_verts = {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'
    dt.layers_vgroup_select_src, dt.layers_vgroup_select_dst = 'ALL', 'NAME'
    _active(mesh)
    bpy.ops.object.modifier_move_to_index(modifier=dt.name, index=0)
    bpy.ops.object.modifier_apply(modifier=dt.name)
    bpy.data.objects.remove(proxy)
    say(f'path B: voxel proxy weights copied; {_unweighted(mesh)} vertices still without a weight')
    return 'voxel proxy'


def bone_map(ext, given=None):
    if given:
        import json
        with open(given) as f:
            return json.load(f)
    strip = {b.name.split(':')[-1].lower().replace('_', '').replace(' ', ''): b.name for b in ext.data.bones}
    m = {k: strip[v.lower()] for k, v in MIXAMO.items() if v.lower() in strip}
    say(f'path C: {len(m)} of {len(MIXAMO)} kit bones found by Mixamo names; its bones: {sorted(strip.values())[:80]}')
    return m


def _repose_to_kit(arm, mapping):
    """Each mapped bone turned (parents first) to point as the kit's rest bone does; the mesh baked in that pose and the
    pose made the rest; every mapped bone's roll then set as the kit's (0), so local rotations mean the same on both."""
    _active(arm, 'POSE')
    order = [b.name for b in arm.data.bones]                  # Blender lists parents before their children
    inv = {v: k for k, v in mapping.items()}
    for n in order:
        if n not in inv:
            continue
        pb = arm.pose.bones[n]
        h, t = kf.BONES[inv[n]][:2]
        want = (Vector(t) - Vector(h)).normalized()
        bpy.context.view_layer.update()
        q = (pb.tail - pb.head).normalized().rotation_difference(want)
        M = pb.matrix.copy()
        hd = M.translation.copy()
        pb.matrix = Matrix.Translation(hd) @ q.to_matrix().to_4x4() @ Matrix.Translation(-hd) @ M
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in [c for c in arm.children if c.type == 'MESH']:
        for md in [md for md in o.modifiers if md.type == 'ARMATURE']:
            _active(o)
            bpy.ops.object.modifier_apply(modifier=md.name)
        o.modifiers.new('Armature', 'ARMATURE').object = arm
    _active(arm, 'POSE')
    bpy.ops.pose.select_all(action='SELECT')
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode='EDIT')
    for n in inv:
        arm.data.edit_bones[n].roll = 0
    bpy.ops.object.mode_set(mode='OBJECT')


def drive(arm, kit_arm, mapping=None):
    mapping = mapping or {b: b for b in kf.BONES}
    _repose_to_kit(arm, mapping)
    for k, n in mapping.items():
        pb = arm.pose.bones[n]
        pb.rotation_mode = 'XYZ'
        c = pb.constraints.new('COPY_ROTATION')
        c.target, c.subtarget = kit_arm, k
        c.owner_space = c.target_space = 'LOCAL'
        if k == 'hips':
            c = pb.constraints.new('COPY_LOCATION')
            c.target, c.subtarget = kit_arm, k
            c.owner_space = c.target_space = 'LOCAL'
    mw = arm.matrix_world.copy()
    arm.parent = kit_arm
    arm.matrix_parent_inverse = Matrix.Identity(4)
    arm.matrix_basis = Matrix.Diagonal((1 / kit_arm.scale[0],) * 3 + (1,)) @ mw
    say(f'drive: {len(mapping)} bones copy the kit figure {kit_arm.name}; kit scale {kit_arm.scale[0]:.3f}')


def hide_mannequin(kit_arm):
    n = 0
    for o in kit_arm.children_recursive:
        if o.type == 'MESH' and o.name.startswith(kit_arm.name + '-'):
            o.hide_render = True
            n += 1
    say(f'{n} mannequin parts hidden in renders')
