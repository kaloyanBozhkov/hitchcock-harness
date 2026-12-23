"""An own-rig version (import_model.py --own) against the file it came from (#76, story 76a #92): the rest-pose mesh and
every clip's posed mesh, sampled every EVERY frames and at the last, agree with the source's after normalising (the
version's root N, the strip's straight line taken off) to within LIMIT_MM; the normalising matrix is on the root and
not applied (the meshes' own vertices as the file's, in the armature's space); each rider (a mesh parented to a bone)
follows its bone: how far it moves, and that it agrees alone; the source's root motion and the version's drift; and
the .blend's own pose at rest (every bone's location, rotation (quaternion, Euler, axis-angle) and scale), before any
clip plays. A Blender script, from the sandbox through the Mac's runner:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/fixtures/own-rig/agree.py -- \
        --film <film> --cid C01 --version <N>
The source is the file check/import.json names, in model/source/ (only read), imported as the import does. Each
version vertex's nearest source vertex, and each source vertex's nearest version one (a merge by distance moves none
by more than 0.1 mm): the farthest of both, mm. Prints AGREE <clip> <frames> <mm> mm (source forward <m>, drift <m>),
and AGREE <CID> v<N> ok, or AGREE <CID> v<N> fail <the clips over> (exit 1)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import bpy
import numpy as np
from mathutils import kdtree
import import_model as im, model as models

EVERY, LIMIT_MM = 6, 1.0


def argv():
    import argparse
    ap = argparse.ArgumentParser(prog='agree.py', description=__doc__.split('\n')[0])
    ap.add_argument('--film', required=True)
    ap.add_argument('--cid', required=True)
    ap.add_argument('--version', type=int, required=True)
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def farthest(a, b):
    """The farthest any point of a lies from b's nearest, and of b from a's (m)"""
    def one(p, q):
        t = kdtree.KDTree(len(q))
        for i, x in enumerate(q):
            t.insert(x, i)
        t.balance()
        return max(t.find(x)[2] for x in p)
    return max(one(a, b), one(b, a))


def deformed(objs):
    return [o for o in objs if o.type == 'MESH']


def main():
    A = argv()
    d = models.model_dir(os.path.abspath(A.film), A.cid)
    folder = os.path.join(d, f'v{A.version}')
    info = json.load(open(os.path.join(folder, 'check', 'import.json'), encoding='utf-8'))
    rig, rec = info['rig'], models.load(os.path.join(folder, 'model.json'))['rig']
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    new, _ = im.import_file(os.path.join(d, 'source', info['source']['name']))
    src_arm = next(o for o in new if o.type == 'ARMATURE')
    src_meshes = [o for o in new if o.type == 'MESH' and (o.parent == src_arm or
                  any(md.type == 'ARMATURE' and md.object == src_arm for md in o.modifiers))]
    src_actions = {a.name: a for a in bpy.data.actions}
    blend = os.path.join(folder, f'{A.cid}-model-v{A.version}.blend')
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        names = list(src.actions)
        dst.objects, dst.actions = list(src.objects), list(names)
    for o in dst.objects:
        bpy.context.collection.objects.link(o)
    ver_actions = dict(zip(names, dst.actions))
    root = next(o for o in dst.objects if o.name.startswith(f'{A.cid}-root'))
    arm = next(o for o in dst.objects if o.type == 'ARMATURE')
    ver_meshes = deformed(dst.objects)
    bpy.context.view_layer.update()
    off = lambda got, want: max(abs(g - w) for g, w in zip(got, want)) > 1e-6
    unrest = sorted(pb.name for pb in arm.pose.bones                 # the .blend's own pose, before any clip plays
                    if off(pb.location, (0, 0, 0)) or off(pb.scale, (1, 1, 1)) or off(pb.rotation_quaternion, (1, 0, 0, 0))
                    or off(pb.rotation_euler, (0, 0, 0)) or off(pb.rotation_axis_angle, (0, 0, 1, 0)))
    ad = arm.animation_data
    print(f'AGREE pose saved at rest: {"every" if not unrest else "not"} channel of {len(arm.pose.bones)} bones'
          + (f' ({", ".join(unrest[:8])})' if unrest else '') + f'; active action {ad.action.name if ad and ad.action else None}, '
          f'{len(ad.nla_tracks) if ad else 0} NLA tracks')
    N = np.array(root.matrix_world)
    kit = lambda v: v @ N[:3, :3].T + N[:3, 3]
    # the normalising matrix on the root, not applied: each mesh's own vertices are the file's, in the armature's space
    s = root.matrix_world.to_scale()
    ext = lambda objs, arm_: np.ptp(np.concatenate([im.verts(o) for o in objs]), axis=0) * float(arm_.matrix_world.to_scale()[0])
    print(f'AGREE root {root.name} scale {s[0]:.6f} turn {rig["normalise"]["turn_z"]}; the meshes\' own extents, version '
          f'{np.round(ext(ver_meshes, arm) / s[0], 5).tolist()} against the file\'s {np.round(ext(src_meshes, src_arm), 5).tolist()} '
          f'(in the file\'s metres)')
    worst, over = {}, []
    for a in (src_arm, arm):
        a.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    worst['rest'] = farthest(im.posed(ver_meshes), kit(im.posed(src_meshes)))
    ver_riders = sorted((o for o in ver_meshes if o.parent_type == 'BONE'), key=lambda o: o.name)
    src_riders = sorted((o for o in src_meshes if o.parent_type == 'BONE'), key=lambda o: o.name)
    rest = {o.name: im.posed([o]) for o in ver_riders}
    for a in (src_arm, arm):
        a.data.pose_position = 'POSE'
    sc = bpy.context.scene
    for verb, clip in rec['clips'].items():
        name = clip['action']
        facts = rig['actions'][name]
        f = im.frames(ver_actions[name])
        sample = sorted(set(f[::EVERY] + [f[-1]]))
        line = np.zeros(3)
        if facts.get('stripped'):
            line = np.array([facts['stripped']['side'], -facts['stripped']['forward'], 0.0])
        far, ride = 0.0, []
        with im.playing(src_arm, src_actions[name]), im.playing(arm, ver_actions[name]):
            for k in sample:
                sc.frame_set(k)
                shift = line * (k - f[0]) / (f[-1] - f[0])
                want = kit(im.posed(src_meshes)) - shift
                far = max(far, farthest(im.posed(ver_meshes), want))
                for o, so in zip(ver_riders, src_riders):           # each rider on its bone, alone
                    now = im.posed([o])
                    ride.append((o.name, float(np.abs(now - rest[o.name]).max()), farthest(now, kit(im.posed([so])) - shift)))
        for r in sorted({r[0] for r in ride}):
            got = [x for x in ride if x[0] == r]
            print(f'AGREE {verb} rider {r} on {bpy.data.objects[r].parent_bone}: moves up to {max(x[1] for x in got):.4f} m from '
                  f'its rest, agreeing to {max(x[2] for x in got) * 1000:.3f} mm')
        motion = facts['root_motion']
        print(f'AGREE {verb} ({name}) {len(sample)} frames {far * 1000:.3f} mm (source forward {motion["forward"]} m, side '
              f'{motion["side"]} m; stripped {facts.get("stripped") and facts["stripped"]["off"]}; drift {facts["root_drift"]} m; '
              f'stride {clip.get("stride")})')
        worst[verb] = far
    print(f'AGREE rest {worst["rest"] * 1000:.3f} mm')
    over = [k for k, v in worst.items() if v * 1000 > LIMIT_MM] + (['pose'] if unrest else [])
    print(f'AGREE {A.cid} v{A.version} ' + ('ok' if not over else 'fail ' + ', '.join(over)))
    sys.stdout.flush()
    sys.exit(1 if over else 0)


if __name__ == '__main__':
    main()
