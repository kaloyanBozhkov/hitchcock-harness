"""A model file in a film's cast/<CID>-<name>/model/source/ (glb, gltf, fbx, obj or blend) made into the character's next
version, v<N>: normalised, measured and saved with its record and a turntable. A Blender script, run through the slot
wrapper (the render lane: it renders the turntable); from the sandbox through the Mac's runner (python3
scripts/blender-runner/submit.py blender --script studio/tools/blender/import_model.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/import_model.py -- --film <film> --cid C01
        --source <file in model/source/> [--height <m>] [--style <id>] [--turn <deg>] [--up y|z] [--provenance <json>]
In this order: the file imported (FBX and OBJ with their importers' axis handling) and its meshes joined (every mesh's
shape keys kept, by name, each at 0 (a WARN names those above 0): refused when one is lost, or when a mesh with
shape keys has a modifier but an Armature), transforms applied; stood up and turned to face -Y (below); seams merged by distance (0.1 mm at the final scale, sharp edges kept
from the custom normals); decimated (collapse) to the style's modelling.poly_budget when above it; scaled to the height,
feet on z 0, x centred, the ankles on y 0; every Image Texture node set to the style's materials.texture_filter; the
images packed. Measured with meshfit.py: the landmarks, the arm line and head_to_height against the style's (+-25 %).
Up and turn, the first rule that applies wins (check/import.json says which, with its evidence):
  --up y|z (the mesh's up axis as the importer leaves it) and --turn <deg>; else the receipt's endpoint's turn in
  tools/fal/endpoints.json (the geometric check still runs and a WARN names a disagreement; the catalogue's value is
  used; "agrees" is null when the check is unsure); else the geometric check (meshfit.up_axis, meshfit.facing).
  "facing unsure" is a WARN that asks for --turn.
A record whose source file (--provenance's file or base) is not in model/source/ is refused before a version is taken.
Height: --height, else the film.json cast height of the tag blender/cast.json pins to this CID, else refused.
Style: the film's frozen one (--style may name it), or --style for a film without one (generate.py's rule).
Provenance: the receipt beside the file (<stem>.fal.json, model.provenance_from_receipt; a WARN when its endpoint is
"characters": false in the catalogue), else --provenance (a JSON object, or a file holding one), else user, with the
file's name.
It builds in model/.v<N>.part-<pid>/ and moves it into place as v<N> (the next free one when another import took v<N>):
    v<N>/<CID>-model-v<N>.blend   the mesh only, at an identity transform, in metres, images packed
    v<N>/model.json               rig null, face null, proportions (a T-pose within 25 degrees) and checks.proportions
    v<N>/check/import.json        the facts: the source and its sha256 before and after, the rules used, triangles in
                                  and out, vertices merged, the box, the landmarks, the arm angle, head_to_height, the
                                  open (boundary) edges and loose parts after the merge and of the mesh saved (more
                                  than 0.5 % of its edges open: the open-mesh WARN), the textures filtered, the
                                  turntable's views, the shape keys (each one's farthest vertex move, m; shape_keys_at:
                                  those above 0 in the file), the seconds
    v<N>/turntable.png            front, three-quarter, side and back, 512 px each in a 2x2 grid, EEVEE, the model's own
                                  materials under a neutral three-point light (#17 brings the style's look)
model/source/ is only read. A failed run leaves no v<N> (its part folder is removed, or by the next run).
Prints the facts, then IMPORT <CID> v<N> ok, or IMPORT <CID> v<N> fail <why> when checks.proportions fails (both exit
0: written), or IMPORT <CID> refused: <why> (exit 1; also on an error), or no such film or file (exit 2)."""
import datetime, json, math, os, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(TOOLS, 'previz'))
import bpy
import numpy as np
from mathutils import Matrix
import meshfit, model as models
from generate import NOT_FOR_CHARACTERS, fal, film_style
from kit import body
from kit.film import Film

FORMATS = ('.glb', '.gltf', '.fbx', '.obj', '.blend')
MERGE_M = 0.0001                    # merge by distance: 0.1 mm at the final scale
OPEN = 0.005                        # more than this share of the edges open (boundary): the open-mesh WARN
H2H_BAND = 0.25                     # head_to_height within +-25 % of the style's
VIEW = 512
VIEWS = (('front', 0), ('three-quarter', 45), ('side', 90), ('back', 180))
WARNINGS = []                       # this import's (run() starts it empty)
KEYS_AT = {}                        # this import's shape keys set above 0 in the file (join(): put back to 0)


class Refused(Exception):
    """exit 1, one line"""


class NoSuch(Exception):
    """exit 2: no such film or file"""


def warn(msg):
    WARNINGS.append(msg)
    print('IMPORT WARN ' + msg)


def argv():
    import argparse
    ap = argparse.ArgumentParser(prog='import_model.py', description=__doc__.split('\n')[0])
    ap.add_argument('--film', required=True)
    ap.add_argument('--cid', required=True)
    ap.add_argument('--source', required=True, help='the file, in cast/<CID>-<name>/model/source/')
    ap.add_argument('--height', type=float, help='metres (else the cast height of the tag blender/cast.json pins to it)')
    ap.add_argument('--style', help='the film\'s frozen style, or any for a film without one')
    ap.add_argument('--turn', type=float, help='degrees about Z that make it face -Y (beats every other rule)')
    ap.add_argument('--up', choices=('y', 'z'), help='the mesh\'s up axis as the importer leaves it (y: lying, turned '
                    'up about X), beating the geometric check')
    ap.add_argument('--provenance', help='a provenance block as JSON, or a file holding one (when there is no receipt)')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


# ---------------------------------------------------------------- what to import, at which height, in which style
def source_file(d, given):
    """The source file, inside model/source/ (only read)"""
    src = os.path.join(d, 'source')
    path = given if os.path.isfile(given) else os.path.join(src, given)
    if not os.path.isfile(path):
        raise NoSuch(f'no such file: {given} (an import reads model/source/)')
    if os.path.dirname(os.path.realpath(path)) != os.path.realpath(src):
        raise Refused(f'{given} is not in {os.path.relpath(src, os.path.dirname(os.path.dirname(d)))}/; copy it there first (source/ keeps the files as received)')
    if os.path.splitext(path)[1].lower() not in FORMATS:
        raise Refused(f'{os.path.basename(path)}: not a model file ({", ".join(FORMATS)})')
    return os.path.realpath(path)


def cast_height(film, cid):
    """(height, tag): the film.json cast height of a tag blender/cast.json pins to cid; (None, None)"""
    try:
        pins = models.cast_list(film)
    except models.ModelError:
        return None, None
    for tag in sorted(t for t, p in pins.items() if p['cid'] == cid):
        h = Film(film).character(tag).get('height')
        if isinstance(h, (int, float)) and not isinstance(h, bool):
            return float(h), tag
    return None, None


def provenance(path, given):
    """(the provenance block, its endpoint's catalogue turn or None, where it came from)"""
    receipt = os.path.splitext(path)[0] + '.fal.json'
    if os.path.isfile(receipt):
        block = models.provenance_from_receipt(receipt)
        ep = fal.catalogue()['endpoints'].get(block['endpoint']) or {}
        if ep.get('characters') is False:
            warn(f'{block["endpoint"]}: {NOT_FOR_CHARACTERS}; for a character, remake it with Tripo or Meshy')
        return block, ep.get('turn'), 'receipt ' + os.path.basename(receipt)
    if given:
        try:
            text = open(given, encoding='utf-8').read() if os.path.isfile(given) else given
            block = json.loads(text)
        except (OSError, ValueError) as e:
            raise Refused(f'--provenance: not a JSON object or a file holding one ({e})')
        return block, None, '--provenance'
    return {'kind': 'user', 'file': os.path.basename(path)}, None, 'user (no receipt, no --provenance)'


# ---------------------------------------------------------------- Blender
def _active(o):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for x in bpy.context.selected_objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)


def _op(mod, name):
    """bpy.ops.<mod>.<name> when this Blender has it, else None"""
    sub = getattr(bpy.ops, mod)
    return getattr(sub, name) if name in dir(sub) else None


def import_file(path):
    """The file's objects in the scene, and the importer used. FBX: the add-on's importer, else the built-in one"""
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects)
    if ext in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=path); used = 'bpy.ops.import_scene.gltf'
    elif ext == '.obj':
        bpy.ops.wm.obj_import(filepath=path); used = 'bpy.ops.wm.obj_import'
    elif ext == '.fbx':
        for mod, name in (('import_scene', 'fbx'), ('wm', 'fbx_import')):
            op = _op(mod, name)
            if op:
                op(filepath=path); used = f'bpy.ops.{mod}.{name}'
                break
        else:
            raise Refused('this Blender has no FBX importer (bpy.ops.import_scene.fbx, bpy.ops.wm.fbx_import)')
    else:
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = list(src.objects)
        for o in dst.objects:
            if o is not None:
                bpy.context.collection.objects.link(o)
        used = 'bpy.data.libraries.load'
    bpy.context.view_layer.update()
    return [o for o in bpy.data.objects if o not in before], used


def join(new, name):
    """The file's meshes as one object at an identity transform (modifiers but armatures applied, but on a mesh with
    shape keys, which Blender would drop; every mesh's shape keys kept, by name, each at 0, the keys above 0 in KEYS_AT
    with a WARN; no hh_* custom property, face.py's marks); the rest removed. Refused when a mesh with shape keys has a
    modifier (but an Armature) or the join lost a shape key"""
    meshes = [o for o in new if o.type == 'MESH']
    if not meshes:
        raise Refused('the file has no mesh')
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
        for md in [md for md in o.modifiers if md.type == 'ARMATURE']:
            o.modifiers.remove(md)
    for o in new:
        if o.type != 'MESH':
            bpy.data.objects.remove(o)
    stuck = [f'{o.name} ({", ".join(md.type.lower() for md in o.modifiers)})' for o in meshes if key_names(o) and o.modifiers]
    if stuck:                                # convert would drop the keys, and join and the rig would not apply these
        raise Refused(f'a mesh with shape keys has modifiers: {"; ".join(stuck)}; apply them in Blender first (Apply as Shape '
                      'Key, or apply them before the keys are made) and save the file again')
    KEYS_AT.clear()
    KEYS_AT.update({kb.name: round(kb.value, 4) for o in meshes if key_names(o) for kb in o.data.shape_keys.key_blocks
                    if kb != o.data.shape_keys.reference_key and kb.value > 0})
    keyed = sorted(meshes, key=lambda o: -len(key_names(o)))     # the most keys active: the join keeps the active's
    names = sorted({k for o in meshes for k in key_names(o)})
    _active(keyed[0])
    for o in meshes:
        o.select_set(True)
        if o.data.users > 1:
            o.data = o.data.copy()
    for o in meshes:                         # convert (it applies the modifiers) drops shape keys: not those meshes
        o.select_set(not key_names(o))
    if any(not key_names(o) for o in meshes):
        bpy.ops.object.convert(target='MESH')
    for o in meshes:
        o.select_set(True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    mesh = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    mesh.name = mesh.data.name = name
    for k in [k for k in mesh.keys() if k.startswith('hh_')]:   # face.py's marks (hh_face ...) are never imported
        del mesh[k]
    if KEYS_AT:
        warn(f'shape keys set above 0 in the file, put back to 0 (the basis is the model at rest): '
             + ', '.join(f'{k} {v:g}' for k, v in KEYS_AT.items()))
    for kb in (mesh.data.shape_keys.key_blocks if mesh.data.shape_keys else ()):
        kb.value = 0.0                                          # every key at rest (a glTF's weights may be 1)
    lost = [k for k in names if k not in key_names(mesh)]
    if lost:
        raise Refused(f'the import dropped the shape keys {", ".join(lost)} (joining the file\'s meshes)')
    return mesh


def key_names(mesh):
    """The mesh's shape keys but its reference key, in order"""
    ks = mesh.data.shape_keys
    return [kb.name for kb in ks.key_blocks if kb != ks.reference_key] if ks else []


def key_coords(mesh):
    """{each shape key (the reference key too): its vertices (n, 3)}, {} without keys"""
    ks = mesh.data.shape_keys
    co = lambda kb: (lambda a: (kb.data.foreach_get('co', a), a.reshape(-1, 3))[1])(np.empty(len(kb.data) * 3))
    return {kb.name: co(kb) for kb in ks.key_blocks} if ks else {}


def key_moves(mesh):
    """{each shape key: the farthest a vertex lies from the reference key's (m)}, {} without keys"""
    ks, C = mesh.data.shape_keys, key_coords(mesh)
    return {k: round(float(np.linalg.norm(c - C[ks.reference_key.name], axis=1).max()), 6) for k, c in C.items()
            if k != ks.reference_key.name} if C else {}


def key_shifts(mesh):
    """{each shape key: its mean move (m, x y z) over the vertices it moves (meshfit.key_shift)}, {} without keys"""
    ks, C = mesh.data.shape_keys, key_coords(mesh)
    return {k: meshfit.key_shift(C[ks.reference_key.name], c) for k, c in C.items() if k != ks.reference_key.name} if C else {}


def keys_kept(before, after, by):
    """{key: [moved before, moved after]} (key_moves()'), or Refused when by (a step) dropped a key, or flattened one
    that moved (meshfit.keys_lost)"""
    lost = meshfit.keys_lost(before, after)
    if lost:
        raise Refused(f'{by} dropped the shape keys {", ".join(lost)}')
    return {k: [m, after[k]] for k, m in before.items()}


def apply(mesh, md):
    """md applied to mesh. Blender applies no modifier but a non-geometric one (a Data Transfer) to a mesh with shape
    keys: an Armature is applied here to each key, its shape alone deformed (unmuted, and without its vertex group:
    the key's whole shape, as its data holds it) and written back; another is Refused, as is an Armature whose result
    has another vertex count than the keys"""
    ks = mesh.data.shape_keys
    _active(mesh)
    if ks is None or md.type != 'ARMATURE':
        try:
            bpy.ops.object.modifier_apply(modifier=md.name)
        except RuntimeError as e:
            raise Refused(f'Blender cannot apply the {md.type} modifier to this mesh ({str(e).strip()})')
        return
    was = mesh.show_only_shape_key, mesh.active_shape_key_index
    kept = [(kb, kb.mute, kb.vertex_group) for kb in ks.key_blocks]
    for kb in ks.key_blocks:
        kb.mute, kb.vertex_group = False, ''
    mesh.show_only_shape_key, shapes = True, []
    for i in range(len(ks.key_blocks)):
        mesh.active_shape_key_index = i
        mesh.update_tag()
        ks.update_tag()
        bpy.context.view_layer.update()
        e = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = e.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get('co', co)
        e.to_mesh_clear()
        shapes.append(co)
    for kb, mute, group in kept:
        kb.mute, kb.vertex_group = mute, group
    mesh.show_only_shape_key, mesh.active_shape_key_index = was
    if any(len(co) != 3 * len(mesh.data.vertices) for co in shapes):
        raise Refused(f'the {md.type} modifier changes the vertex count ({len(shapes[0]) // 3} against {len(mesh.data.vertices)}): '
                      'it cannot be applied to the shape keys')
    mesh.modifiers.remove(md)
    for kb, co in zip(ks.key_blocks, shapes):
        kb.data.foreach_set('co', co)
    mesh.data.vertices.foreach_set('co', shapes[list(ks.key_blocks).index(ks.reference_key)])
    mesh.data.update()


def verts(mesh):
    co = np.empty(len(mesh.data.vertices) * 3)
    mesh.data.vertices.foreach_get('co', co)
    return co.reshape(-1, 3)


def points(mesh):
    me = mesh.data
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get('vertices', t)
    return meshfit.surface(verts(mesh), t)


def tris(mesh):
    return sum(len(p.vertices) - 2 for p in mesh.data.polygons)


def transform(mesh, m3=None, move=(0, 0, 0), scale=1.0):
    m = Matrix.Identity(4)
    if m3 is not None:
        m = Matrix([list(r) for r in m3]).to_4x4()
    mesh.data.transform(Matrix.Translation(move) @ Matrix.Diagonal((scale, scale, scale, 1.0)) @ m, shape_keys=True)
    mesh.data.update()


def orient(mesh, A, cat_turn):
    """Stand it up and turn it to face -Y, by the first rule that applies; returns (up, turn) facts"""
    p = points(mesh)
    if A.up:
        deg = 90 if A.up == 'y' else 0
        up = {'rule': 'given', 'deg': deg, 'evidence': f'--up {A.up}'}
    else:
        deg, ev = meshfit.up_axis(p)
        up = {'rule': 'geometry', 'deg': deg, 'evidence': ev}
    p = p @ meshfit.rot_x(deg).T
    geo, ev = meshfit.facing(p)
    turn = {'geometry': geo, 'evidence': ev}
    if A.turn is not None:
        turn.update(rule='given', deg=A.turn)
    elif cat_turn is not None:
        turn.update(rule='catalogue', deg=cat_turn, agrees=None if geo is None else (geo - cat_turn) % 360 == 0)
        if turn['agrees'] is False:
            warn(f'the catalogue turns this endpoint\'s model {cat_turn:g} degrees, the geometric check {geo:g} ({ev["by"]}); '
                 'the catalogue\'s is used (give --turn to choose)')
    elif geo is not None:
        turn.update(rule='geometry', deg=geo)
    else:
        turn.update(rule='geometry', deg=0)
        warn(f'facing unsure ({ev["by"]}): it is left as it is; give --turn <deg> if it does not face -Y in the turntable')
    transform(mesh, meshfit.rot_z(turn['deg']) @ meshfit.rot_x(up['deg']))
    return up, turn


def merge(mesh, distance):
    """Merge by distance, sharp edges kept from the custom normals; returns the vertices merged"""
    n0 = len(mesh.data.vertices)
    _active(mesh)
    if mesh.data.shape_keys:
        mesh.active_shape_key_index = 0         # edit mode edits the active key: the basis, so the merge is the model's
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    try:
        bpy.ops.mesh.remove_doubles(threshold=distance, use_sharp_edge_from_normals=True)
    except TypeError:
        bpy.ops.mesh.remove_doubles(threshold=distance)
    bpy.ops.object.mode_set(mode='OBJECT')
    return n0 - len(mesh.data.vertices)


def openness(mesh):
    """(boundary edges, edges, loose parts)"""
    me = mesh.data
    e = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get('vertices', e)
    used = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get('edge_index', used)
    faces = np.bincount(used, minlength=len(me.edges))
    return int(np.count_nonzero(faces == 1)), len(me.edges), meshfit.parts(len(me.vertices), e.reshape(-1, 2))


def decimate(mesh, budget):
    """Collapse to at most budget triangles (up to three passes); returns the triangles after each pass ([]: none
    needed). The shape keys of a mesh that has them stop it, and a mesh still over the budget after the passes is named
    (WARNs)"""
    n = tris(mesh)
    if n <= budget:
        return []
    if mesh.data.shape_keys:
        warn(f'{n:,} triangles, over the style\'s {budget:,}, but the mesh has shape keys, so it is not decimated')
        return []
    _active(mesh)
    passes = []
    for _ in range(3):
        md = mesh.modifiers.new('decimate', 'DECIMATE')
        md.decimate_type = 'COLLAPSE'
        md.ratio = budget / n * 0.995
        bpy.ops.object.modifier_apply(modifier=md.name)
        n = tris(mesh)
        passes.append(n)
        if n <= budget:
            break
    if n > budget:
        warn(f'{n:,} triangles after decimating, still over the style\'s {budget:,} (passes: {", ".join(f"{k:,}" for k in passes)})')
    return passes


def place(mesh, height):
    """Scaled to height, feet on z 0, x centred on the box, the ankles (meshfit's leg_y) on y 0; returns the surface
    points, placed as the mesh"""
    v = verts(mesh)
    lo, hi = v.min(0), v.max(0)
    s = height / (hi[2] - lo[2])
    transform(mesh, move=(-(lo[0] + hi[0]) / 2 * s, -lo[1] * s, -lo[2] * s), scale=s)
    p = points(mesh)
    y = meshfit.landmarks(p)['leg_y']
    transform(mesh, move=(0, -y, 0))
    p[:, 1] -= y
    return p


def textures(mesh, filt):
    """Every Image Texture node of its materials set to filt and its image packed; (nodes set, images packed, missing)"""
    n, images = 0, set()
    for m in {s.material for s in mesh.material_slots if s.material}:
        for nd in (m.node_tree.nodes if m.node_tree else ()):
            if nd.type == 'TEX_IMAGE':
                nd.interpolation = filt
                n += 1
                if nd.image is not None:
                    images.add(nd.image)
    packed, missing = 0, []
    for img in sorted((i for i in images if i.source == 'FILE' and not i.packed_file), key=lambda i: i.name):
        try:
            img.pack(); packed += 1
        except RuntimeError:
            missing.append(img.name)
    if missing:
        warn(f'{len(missing)} texture image(s) could not be found, so not packed: {", ".join(missing[:5])}')
    return n, packed, missing


def neutral_scene(res):
    """EEVEE at res x res px in the Standard view, on a neutral grey world under a neutral three-point light: the
    turntable's, and face.py's mouth sheet (#17 brings the style's look)"""
    sc = bpy.context.scene
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng; break
        except Exception:
            pass
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    try:
        sc.eevee.taa_render_samples = 16
    except Exception:
        pass
    try:
        sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0
    except Exception:
        pass
    grey = 0.5
    wd = bpy.data.worlds.new('turntable'); sc.world = wd; wd.use_nodes = True
    wd.node_tree.nodes['Background'].inputs['Color'].default_value = (grey, grey, grey, 1)
    wd.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0
    for name, energy, rot in (('key', 3.0, (50, 0, -35)), ('fill', 1.2, (60, 0, 40)), ('rim', 2.0, (60, 0, 170))):
        ld = bpy.data.lights.new(name, 'SUN'); ld.energy = energy
        lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo)
        lo.rotation_euler = [math.radians(a) for a in rot]
    return sc


def turntable(mesh, path, height):
    """Front, three-quarter, side and back in a 2x2 grid, VIEW px each: the model turned under a fixed orthographic
    camera and neutral_scene()'s light, on a neutral grey. Returns each view's share of non-background pixels"""
    sc = neutral_scene(VIEW)
    v = verts(mesh)
    reach = float(np.max(np.hypot(v[:, 0], v[:, 1])))
    cd = bpy.data.cameras.new('turntable'); cd.type = 'ORTHO'; cd.ortho_scale = 1.08 * max(height, 2 * reach)
    cam = bpy.data.objects.new('turntable', cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (0, -10 * max(height, reach), height / 2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    cd.clip_end = 30 * max(height, reach)
    tmp = path + '.views'
    os.makedirs(tmp, exist_ok=True)
    tiles, filled = [], {}
    mesh.rotation_mode = 'XYZ'                                  # glTF's objects turn by quaternion
    for name, deg in VIEWS:
        mesh.rotation_euler = (0, 0, math.radians(-deg))
        sc.render.filepath = os.path.join(tmp, name + '.png')
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(sc.render.filepath)
        px = np.empty(VIEW * VIEW * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(VIEW, VIEW, 4)
        bpy.data.images.remove(img)
        filled[name] = round(float(np.mean(np.abs(px[..., :3] - px[0, 0, :3]).max(axis=2) > 0.02)), 4)
        tiles.append(px)
    mesh.rotation_euler = (0, 0, 0)
    grid = np.concatenate([np.concatenate(tiles[2:], axis=1), np.concatenate(tiles[:2], axis=1)], axis=0)   # rows bottom up
    out = bpy.data.images.new('turntable', 2 * VIEW, 2 * VIEW, alpha=True)
    out.pixels.foreach_set(grid.ravel())
    out.filepath_raw = path
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)
    shutil.rmtree(tmp, ignore_errors=True)
    return filled


# ---------------------------------------------------------------- the measures, the record
def fit(p, height, st):
    """(the facts, the proportions record or None, checks.proportions, the reason it fails or None)"""
    L = meshfit.landmarks(p)
    angle = meshfit.tpose_angle(p, L)
    h2h = round(meshfit.head_to_height(L), 3)
    want = st['modelling'].get('head_to_height')
    band = [round(want * (1 - H2H_BAND), 3), round(want * (1 + H2H_BAND), 3)] if want else None
    facts = {'landmarks': {k: (round(v, 5) if isinstance(v, float) else v) for k, v in L.items()}, 'arm_angle_deg': angle,
             'head_to_height': {'value': h2h, 'style': want, 'band': band, 'head_by': L['head_by']}}
    if angle > meshfit.TPOSE:
        why = (f'not a T-pose (arms {angle:.0f}° down): the rig paths need one; remake it with the style\'s prompt, or use '
               'path D (#34) or a rig of your own (path C, #13)')
        return facts, None, 'fail', why
    L = meshfit.bands(p, L)
    facts['landmarks'].update({k: round(L[k], 5) for k in ('thigh_r', 'half_width', 'half_depth') if k in L})
    rec = body.from_landmarks(L, height)
    probs = body.check(rec, height)
    reasons = [f'the proportions record has problems: {"; ".join(probs)}'] if probs else []
    if band and not band[0] <= h2h <= band[1]:
        reasons.append(f'head_to_height {h2h:.2f} is outside {band[0]:.2f}-{band[1]:.2f} (the style\'s {want:g} +-25 %)')
    return facts, (None if probs else rec), ('fail' if reasons else 'pass'), ('; '.join(reasons) or None)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(json.dumps(data, indent=1, ensure_ascii=False) + '\n')


def run(A):
    """One import (A: argv()'s, or a Namespace with the same keys): its check/import.json facts, with the version
    folder in "folder". NoSuch, Refused, ModelError"""
    t0 = time.time()
    WARNINGS.clear()
    KEYS_AT.clear()
    film = os.path.abspath(A.film)
    if not os.path.isdir(film):
        raise NoSuch(f'no such film: {A.film}')
    if not models.CID.fullmatch(A.cid or ''):
        raise Refused(f'--cid is a character id such as C01 (got {A.cid!r})')
    d = models.model_dir(film, A.cid)
    if not d:
        raise NoSuch(f'no single cast folder for {A.cid} (cast/{A.cid}-<name>/) in the film')
    src = source_file(d, A.source)
    height, tag = (A.height, None) if A.height else cast_height(film, A.cid)
    if not height:
        raise Refused(f'no height for {A.cid}: give --height <m> (or pin it in blender/cast.json to a tag with a film.json cast height)')
    try:
        st = film_style(film, A.style)[0]
    except (models.styles.NoStyle, models.styles.StyleError) as e:
        raise Refused(str(e))
    prov, cat_turn, prov_from = provenance(src, A.provenance)
    record = {'id': A.cid, 'name': models.cast_name(os.path.dirname(d))[:40], 'kind': 'character', 'version': 1,
              'made': datetime.date.today().isoformat(), 'height': round(height, 4),
              'style': {'id': st['id'], 'version': st['version']}, 'provenance': prov, 'rig': None, 'face': None,
              'proportions': None, 'checks': {'proportions': 'not_run', 'weights': 'not_run', 'mouth': 'not_run'},
              'notes': f'imported from source/{os.path.basename(src)} by tools/blender/import_model.py'}
    probs = models.problems(record) + [f'{key}: no source/{name} in {os.path.relpath(d, film)}/'
                                       for key, name in models.missing_sources(record, d)]
    if probs:
        raise Refused('the record would have problems: ' + '; '.join(probs))
    sha_before = models.file_sum(src)
    n = models.reserve_version(film, A.cid)
    part = models.part_folder(film, A.cid, n)
    os.makedirs(part)
    try:
        return build(A, film, src, part, n, height, tag, st, record, prov_from, cat_turn, sha_before, t0)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise


def build(A, film, src, part, n, height, tag, st, record, prov_from, cat_turn, sha_before, t0):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    new, importer = import_file(src)
    mesh = join(new, f'{A.cid}-model')
    tris_in = tris(mesh)
    up, turn = orient(mesh, A, cat_turn)
    merged = merge(mesh, MERGE_M * float(np.ptp(verts(mesh)[:, 2])) / height)
    merged_open = dict(zip(('boundary_edges', 'edges', 'loose_parts'), openness(mesh)))
    budget = int(st['modelling']['poly_budget'])
    passes = decimate(mesh, budget)
    boundary, edges, loose = openness(mesh)
    if boundary > OPEN * edges:
        warn(f'open mesh (holes will show): {boundary:,} of {edges:,} edges are open, {loose:,} loose parts; '
             'for a character, remake it with Tripo or Meshy')
    p = place(mesh, height)
    filt = st['materials']['texture_filter']
    filtered, packed, missing = textures(mesh, filt)
    v = verts(mesh)
    facts, rec, check, why = fit(p, height, st)
    record.update(version=n, proportions=rec, checks=dict(record['checks'], proportions=check))
    blend = os.path.join(part, f'{A.cid}-model-v{n}.blend')
    bpy.data.libraries.write(blend, {mesh}, fake_user=True)
    views = turntable(mesh, os.path.join(part, 'turntable.png'), height)
    for name, share in views.items():
        if share < 0.01:
            warn(f'the turntable\'s {name} view is empty')
    sha_after = models.file_sum(src)
    if sha_after != sha_before:
        raise Refused(f'source/{os.path.basename(src)} changed while it was imported')
    write_json(os.path.join(part, 'model.json'), record)
    info = {'cid': A.cid, 'version': n, 'source': {'name': os.path.basename(src), 'sha256_before': sha_before, 'sha256_after': sha_after},
            'importer': importer, 'provenance_from': prov_from, 'style': record['style'], 'up': up, 'turn': turn,
            'triangles_in': tris_in, 'triangles_out': tris(mesh), 'budget': budget, 'decimate_passes': passes,
            'vertices_merged': merged, 'merge_distance_m': MERGE_M,
            'height': height, 'height_from': '--height' if A.height else f'film.json cast {tag}',
            'box': {'min': [round(float(x), 5) for x in v.min(0)], 'max': [round(float(x), 5) for x in v.max(0)]},
            'toe_offset_y': round(meshfit.toes(p, 1), 5), **facts,
            'proportions': {'check': check, 'why': why},
            'boundary_edges': boundary, 'edges': edges, 'loose_parts': loose, 'open': boundary > OPEN * edges,
            'after_merge': merged_open,
            'texture_filter': filt, 'textures_filtered': filtered, 'images_packed': packed, 'images_missing': missing,
            'turntable': {'views': views}, 'shape_keys': key_moves(mesh), 'shape_keys_at': dict(KEYS_AT), 'warnings': list(WARNINGS), 'seconds': round(time.time() - t0, 1)}
    write_json(os.path.join(part, 'check', 'import.json'), info)
    problems = models.problems(record)
    if problems:
        raise Refused('a bug: the record has problems: ' + '; '.join(problems))
    n = models.publish(part, A.cid, n)
    final = os.path.join(os.path.dirname(part), f'v{n}')
    problems = models.problems(dict(record, version=n), os.path.join(final, 'model.json'))
    for k in ('importer', 'provenance_from', 'up', 'turn', 'triangles_in', 'decimate_passes', 'triangles_out',
              'vertices_merged', 'height', 'box', 'toe_offset_y', 'arm_angle_deg', 'head_to_height', 'boundary_edges',
              'edges', 'loose_parts', 'after_merge', 'textures_filtered', 'turntable', 'shape_keys', 'seconds'):
        print(f'IMPORT {k} {json.dumps(info[k], ensure_ascii=False)}')
    print(f'IMPORT folder {os.path.relpath(final, film)}')
    if problems:
        raise Refused('the written model.json has problems: ' + '; '.join(problems))
    print(f'IMPORT {A.cid} v{n} ' + ('ok' if check == 'pass' else f'fail {why}'))
    return dict(info, version=n, folder=final)


def main():
    A = argv()
    try:
        run(A)
        code = 0
    except NoSuch as e:
        print(f'IMPORT {A.cid} {e}', file=sys.stderr); code = 2
    except (Refused, models.ModelError) as e:
        print(f'IMPORT {A.cid} refused: {e}', file=sys.stderr); code = 1
    sys.stdout.flush()
    sys.exit(code)


if __name__ == '__main__':
    main()
