"""Throw-away probe for #12 (rig path B): dumps a T-pose model version's heat and proxy weights, and each one cleaned,
turned to the kit's rest and bent by rig.py's joint test (linear and preserve-volume skinning), to an .npz for offline
numpy work. Nothing is written to the model folder. Through the runner:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/spike/rig_b_probe.py -- \
        --film <film> --cid C01 --version N --out studio/scratch.nosync/m2/probe/<name>.npz"""
import json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'previz'))
import bpy
import numpy as np
from mathutils import Matrix, Vector
import meshfit, rig


def arg(k):
    a = sys.argv[sys.argv.index('--') + 1:]
    return a[a.index(k) + 1] if k in a else None


film, cid, v, out = os.path.abspath(arg('--film')), arg('--cid'), int(arg('--version')), arg('--out')
n, path, rec = rig.version(film, cid, v)
folder = os.path.dirname(path)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
with bpy.data.libraries.load(os.path.join(folder, f'{cid}-model-v{n}.blend'), link=False) as (src, dst):
    dst.objects = list(src.objects)
mesh = [o for o in dst.objects if o is not None][0]
bpy.context.collection.objects.link(mesh)
P = rec['proportions']
p = rig.points(mesh)
L = meshfit.bands(p, meshfit.landmarks(p))
tilt = meshfit.tpose_angle(p, L)
tpose = rig.tpose_bones(P, tilt)
D = {'T': rig.verts(mesh), 'edges': rig.edges_of(mesh.data)}
D['start'], D['fv'] = rig.faces_of(mesh.data)
arm = rig.armature('rig-heat', tpose)
rig.heat(mesh, arm)
D['W_heat'] = rig.weights(mesh)
rig.proxy(mesh, arm, 90)
D['W_proxy'] = rig.weights(mesh)
bpy.data.objects.remove(arm)
hb = P['bones']['head'][0][2]
for route in ('heat', 'proxy'):
    W, facts = meshfit.clean(D['T'], D['W_' + route], D['edges'], hb, P['head_top'], P['bones']['uarm.L'][0][0])
    D[f'{route}_W'] = W
    m = mesh.copy()
    m.data = mesh.data.copy()
    bpy.context.collection.objects.link(m)
    rig.set_weights(m, W)
    rig.to_kit_rest(m, tpose, P)
    D[f'{route}_rest'] = rig.verts(m)
    a = rig.armature('rig-test', {k: tuple(map(tuple, b)) for k, b in P['bones'].items()})
    md = rig.deform(m, a)
    for dq in (False, True):
        md.use_deform_preserve_volume = dq
        for name, bone, towards, deg in rig.TESTS:
            pb = a.pose.bones[bone]
            d = (pb.tail - pb.head).normalized()
            axis = Vector(towards) if bone == 'neck' else d.cross(Vector(towards)).normalized()
            rig.turn_bone(a, bone, rig.about(pb.head, axis, deg))
            D[f'{route}_{"dqs" if dq else "lbs"}_{name}'] = rig.posed_verts(m)
            D[f'bones_{name}'] = np.array([[tuple(x.head), tuple(x.tail)] for x in (a.pose.bones[b] for b in meshfit.ZONES)])
            for x in a.pose.bones:
                x.matrix_basis = Matrix.Identity(4)
            bpy.context.view_layer.update()
    D['bones_rest'] = np.array([[tuple(x.head_local), tuple(x.tail_local)] for x in (a.data.bones[b] for b in meshfit.ZONES)])
    print('PROBE', route, json.dumps(facts))
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
np.savez_compressed(out, **D, meta=json.dumps({'tilt': tilt, 'L': {k: x for k, x in L.items() if not isinstance(x, str)},
                                               'P': P, 'tpose': tpose}))
print('PROBE wrote', out)
