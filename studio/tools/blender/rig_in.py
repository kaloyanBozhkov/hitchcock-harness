"""A version's mesh written as the file Hyper3D rigs (#76, story 76e: an own rig's paid rig, tools/blender/rig_hyper3d.py):
v<N>/hyper3d/<CID>-v<N>-rig-in.glb, glTF binary, +Y up and facing +Z (glTF's front, the kit's -Y) with +X the
character's left, as Hyper3D asks; its textures in the file, its shape keys left out (Hyper3D rigs the shape). A Blender
script, run through the slot wrapper (from the sandbox through the Mac's runner: python3 scripts/blender-runner/submit.py
blender --script studio/tools/blender/rig_in.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/rig_in.py -- --film <film> --cid C02 [--version N]
--version: the newest by default. Refused, one line each: no such version, a version rigged already (Hyper3D rigs an
import's unrigged mesh), a .blend that is not the one mesh an import writes, and a rig-in file there already (it is
written once). Prints RIG-IN <CID> v<N> <file> (<n> triangles, facing +Z), the turntable to check first (Hyper3D does
not turn the model), a WARN when the import was not sure of its up or its turn (#118), and the quote's command; RIG-IN <CID> refused: <why> (exit 1; also on any error, the part file
removed)."""
import argparse, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import rig_hyper3d
from rig_hyper3d import fal


def argv():
    ap = argparse.ArgumentParser(prog='rig_in.py', description=__doc__.split('\n')[0])
    ap.add_argument('--film', required=True)
    ap.add_argument('--cid', required=True)
    ap.add_argument('--version', type=int, help='the version (the newest by default)')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def run(A):
    """The export (the docstring's): the file's path from the film"""
    film = os.path.abspath(A.film)
    n, folder, rec = rig_hyper3d.version(film, A.cid, A.version)
    if rec.get('rig') is not None:
        raise fal.FalError(f'v{n} is rigged already ({rec["rig"].get("kind")}): Hyper3D rigs an import\'s unrigged mesh')
    out = os.path.join(folder, rig_hyper3d.rig_in(A.cid, n))
    if os.path.exists(out):
        raise fal.FalError(f'{os.path.relpath(out, film)} is there already (a version\'s rig-in file is written once)')
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    blend = os.path.join(folder, f'{A.cid}-model-v{n}.blend')
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o is not None]
    if len(objs) != 1 or objs[0].type != 'MESH':
        raise fal.FalError(f'{os.path.basename(blend)} holds {len(objs)} objects, not the one mesh an import writes')
    mesh = objs[0]
    bpy.context.collection.objects.link(mesh)
    for x in bpy.context.selected_objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = mesh
    mesh.select_set(True)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    part = os.path.join(os.path.dirname(out), f'.rig-in-{os.getpid()}.glb')
    try:
        bpy.ops.export_scene.gltf(filepath=part, export_format='GLB', use_selection=True, export_morph=False,
                                  export_yup=True)                 # +Y up: Blender's -Y forward is glTF's +Z
        os.replace(part, out)
    finally:
        if os.path.exists(part):
            os.remove(part)
    tris = sum(len(f.vertices) - 2 for f in mesh.data.polygons)
    shown = os.path.relpath(film)
    print(f'RIG-IN {A.cid} v{n} {os.path.relpath(out, film)} ({tris} triangles, facing +Z)')
    print(f'RIG-IN {A.cid} v{n} check {os.path.relpath(os.path.join(folder, "turntable.png"), film)} first: Hyper3D does '
          'not turn the model, so it must stand up and face -Y (the front view shows its face)')
    doubts = rig_hyper3d.unsure(folder)
    if doubts:
        print(f'RIG-IN {A.cid} v{n} WARN its import was not sure of its {"; ".join(doubts)}')
    print(f'RIG-IN {A.cid} v{n} next: tools/blender/rig_hyper3d.py quote {shown} --cid {A.cid} --version {n} --template '
          'quadruped --clip idle=<clip id> ... (rig_hyper3d.py clips lists them; a card asks for the go)')
    return out


def main():
    A = argv()
    try:
        run(A)
        code = 0
    except fal.FalError as e:
        print(f'RIG-IN {A.cid} refused: {e}', file=sys.stderr); code = 1
    except Exception as e:                                      # Blender's own errors too: one line, exit 1
        print(f'RIG-IN {A.cid} refused: {type(e).__name__}: {e}', file=sys.stderr); code = 1
    sys.stdout.flush()
    sys.exit(code)


if __name__ == '__main__':
    main()
