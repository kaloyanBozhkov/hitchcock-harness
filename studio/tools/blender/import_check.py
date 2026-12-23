"""import_model.py checked on one model in five other forms: a Blender script that writes the variants, imports each into
a scratch film of its own and measures them against the GLB's own import. Run through the slot wrapper; from the
sandbox through the Mac's runner (python3 scripts/blender-runner/submit.py blender --script
studio/tools/blender/import_check.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/import_check.py -- --glb <a glb in a film's model/source/>
        --out <a folder under scratch.nosync/> [--height 0.9] [--style blocky]
The GLB is copied (never moved), with its receipt, into <out>/glb/cast/C01-model/model/source/ and imported there: the
reference. From it, each in <out>/<variant>/cast/C01-model/model/source/ and imported the same way:
    fbx        exported as FBX (its importer's axis handling)
    obj        exported as OBJ
    blend-z    a .blend, Z up, as the glTF importer leaves it
    blend-y    a .blend with the mesh lying in Y-up (turned -90 degrees about X, transforms applied)
    glb-x      a GLB turned to face +X, with no receipt (the geometric check turns it)
Each must have the reference's height within 1 cm, face the same way (toes to -Y, its box within 1 cm of the
reference's, axis by axis) and leave its source/ as it was: the same files, each with the same sha256. The GLB is then imported a second time: that
makes v2, and v1's files are byte for byte what they were.
Writes <out>/import-check.json (each variant's facts and checks) and prints IMPORT CHECK PASS, or IMPORT CHECK FAIL
<n failed: names> (exit 1)."""
import argparse, json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import import_model as im
import meshfit, model as models

CID, FOLDER = 'C01', 'C01-model'
CM = 0.01


def argv():
    ap = argparse.ArgumentParser(prog='import_check.py', description=__doc__.split('\n')[0])
    ap.add_argument('--glb', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--height', type=float, default=0.9)
    ap.add_argument('--style', default='blocky')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def source_dir(out, name):
    d = os.path.join(out, name, 'cast', FOLDER, 'model', 'source')
    os.makedirs(d, exist_ok=True)
    return d


def sums(folder):
    """{file from the folder: sha256} of every file under it"""
    return {os.path.relpath(os.path.join(d, f), folder): models.file_sum(os.path.join(d, f))
            for d, _, files in os.walk(folder) for f in files}


def the_mesh(glb):
    """The GLB as the glTF importer leaves it, its meshes joined: one object, its transforms applied"""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    new, _ = im.import_file(glb)
    return im.join(new, 'variant')


def only(o):
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def variants(glb, out):
    """Each variant written into its film's source/: {name: file}, and the exporters used"""
    files, used = {}, {}
    mesh = the_mesh(glb)
    only(mesh)
    path = os.path.join(source_dir(out, 'fbx'), 'C01-model.fbx')
    for mod, name, kw in (('export_scene', 'fbx', dict(use_selection=True, path_mode='COPY', embed_textures=True)),
                          ('wm', 'fbx_export', dict(export_selected_objects=True))):
        op = im._op(mod, name)
        if op:
            op(filepath=path, **kw); files['fbx'] = path; used['fbx'] = f'bpy.ops.{mod}.{name}'
            break
    path = os.path.join(source_dir(out, 'obj'), 'C01-model.obj')
    bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True, path_mode='COPY')
    files['obj'], used['obj'] = path, 'bpy.ops.wm.obj_export'
    path = os.path.join(source_dir(out, 'blend-z'), 'C01-model.blend')
    bpy.data.libraries.write(path, {mesh}, fake_user=True)
    files['blend-z'], used['blend-z'] = path, 'bpy.data.libraries.write'
    im.transform(mesh, meshfit.rot_x(-90))
    path = os.path.join(source_dir(out, 'blend-y'), 'C01-model.blend')
    bpy.data.libraries.write(path, {mesh}, fake_user=True)
    files['blend-y'], used['blend-y'] = path, 'bpy.data.libraries.write (mesh turned -90 degrees about X)'
    im.transform(mesh, meshfit.rot_z(90) @ meshfit.rot_x(90))
    only(mesh)
    path = os.path.join(source_dir(out, 'glb-x'), 'C01-model.glb')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True)
    files['glb-x'], used['glb-x'] = path, 'bpy.ops.export_scene.gltf (turned to face +X, no receipt)'
    return files, used


def imported(film, source, height, style):
    A = argparse.Namespace(film=film, cid=CID, source=os.path.basename(source), height=height, style=style, turn=None,
                           up=None, provenance=None, keep_rig=False)
    return im.run(A)


def extents(info):
    return [hi - lo for lo, hi in zip(info['box']['min'], info['box']['max'])]


def main():
    A = argv()
    out = os.path.abspath(A.out)
    glb = os.path.abspath(A.glb)
    checks, facts = {}, {}

    def check(name, ok, value=None):
        checks[name] = {'ok': bool(ok), 'value': value}

    # the reference: the GLB, with its receipt, in a film of its own
    ref_src = source_dir(out, 'glb')
    for f in (glb, os.path.splitext(glb)[0] + '.fal.json'):
        if os.path.isfile(f):
            shutil.copy2(f, ref_src)
    ref_file = os.path.join(ref_src, os.path.basename(glb))
    before = {'glb': sums(ref_src)}
    ref = imported(os.path.join(out, 'glb'), ref_file, A.height, A.style)
    facts['glb'] = ref
    files, used = variants(ref_file, out)
    before.update({k: sums(os.path.dirname(f)) for k, f in files.items()})
    check('glb.toes_to_-y', ref['toe_offset_y'] < 0, ref['toe_offset_y'])
    for name, f in files.items():
        info = imported(os.path.join(out, name), f, A.height, A.style)
        facts[name] = dict(info, exporter=used[name])
        h, h0 = info['box']['max'][2] - info['box']['min'][2], ref['box']['max'][2] - ref['box']['min'][2]
        check(f'{name}.height', abs(h - h0) <= CM, round(h - h0, 5))
        check(f'{name}.toes_to_-y', info['toe_offset_y'] < 0, info['toe_offset_y'])
        off = [round(a - b, 5) for a, b in zip(extents(info), extents(ref))]
        check(f'{name}.box', all(abs(d) <= CM for d in off), off)
    # a second import of the same source: v2, and v1 as it was
    v1 = ref['folder']
    was = sums(v1)
    again = imported(os.path.join(out, 'glb'), ref_file, A.height, A.style)
    check('glb.second_import_is_v2', again['version'] == 2 and os.path.basename(again['folder']) == 'v2', again['version'])
    check('glb.v1_unchanged', sums(v1) == was, len(was))
    for name, f in [('glb', ref_file)] + list(files.items()):
        check(f'{name}.source_unchanged', sums(os.path.dirname(f)) == before[name], sorted(before[name]))
    failed = sorted(k for k, v in checks.items() if not v['ok'])
    path = os.path.join(out, 'import-check.json')
    keep = ('importer', 'exporter', 'up', 'turn', 'triangles_in', 'triangles_out', 'vertices_merged', 'box', 'toe_offset_y',
            'arm_angle_deg', 'head_to_height', 'boundary_edges', 'loose_parts', 'warnings', 'version')
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump({'glb': os.path.relpath(glb, out), 'height': A.height, 'style': A.style, 'failed': failed, 'checks': checks,
                   'facts': {k: {x: v[x] for x in keep if x in v} for k, v in facts.items()}}, fh, indent=1, ensure_ascii=False)
    for k in sorted(checks):
        print('IMPORT CHECK %-32s %-40s %s' % (k, json.dumps(checks[k]['value']), 'ok' if checks[k]['ok'] else 'FAIL'))
    print('IMPORT CHECK %s -> %s' % ('PASS' if not failed else 'FAIL %d failed: %s' % (len(failed), ', '.join(failed)), path))
    sys.stdout.flush()
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
