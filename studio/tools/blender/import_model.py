"""A model file in a film's cast/<CID>-<name>/model/source/ (glb, gltf, vrm, fbx, obj or blend) made into the
character's next version, v<N>: normalised, measured and saved with its record and a turntable. A Blender script, run
through the slot wrapper (the render lane: it renders the turntable); from the sandbox through the Mac's runner (python3
scripts/blender-runner/submit.py blender --script studio/tools/blender/import_model.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/import_model.py -- --film <film> --cid C01
        --source <file in model/source/> [--height <m>] [--style <id>] [--kind character|creature] [--turn <deg>]
        [--up y|z] [--provenance <json>]
        [--keep-rig] [--own [--clip <verb>=<action> ...] [--stride <verb>=<m> ...] [--lift] [--keep-strays]]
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
--kind creature (#118: an animal's or a creature's mesh with no bones, generate.py --kind creature's; not with --keep-rig
or --own, which has bones to read) has its own up and turn rules (orient_creature()), after --up and --turn: up, the one
that stands it on separate feet with its middle over them (meshfit.creature_up); the turn, the vertical plane it mirrors
itself about, at any angle, the end its toes point to in front, its head agreeing (meshfit.creature_facing). The
catalogue's turn, measured on T-pose characters, is recorded and not used; a rig-in file's 0 is. Each says "sure": when it
is false a WARN says why and which flag to give, and the up is the importer's, the turn the best guess (0 with no clear
axis). It is centred on its box, has no landmarks and proportions null, and checks.proportions is n/a. A plain import
without it of a file whose receipt's prompt is a creature's is a WARN. The turn is never sure while the up is not (settle
the up first), and a flat mesh is refused.
--keep-rig (path C, #13; own rigs, #76): the file's one armature, its weights, shape keys and actions kept (keep_rig():
the armature at the top, each mesh it deforms its child at an identity transform; joined only when none has shape keys;
a mesh parented to it kept as it is; refused with no armature, more than one, or a mesh neither deformed by it nor
parented to it). Nothing is applied: the up, the turn, the scale to the height and the move are measured on the meshes
at rest in the world and set as one matrix N on a new top Empty, <CID>-root, with the armature under it at its own
matrix (an FBX's 0.01 and turn), so the actions' keys stay valid, those keying the armature object too; merged by
distance as above; never decimated (over the poly budget is a WARN: a rigged mesh is kept). Without it the rig is
dropped, as it always was.
--own (#76: an animal, a creature, a rig with its own clips) is --keep-rig for a character that keeps its rig and plays
its own clips, never mapped onto the kit: the armature named <CID>-rig, its NLA tracks and active action cleared (the
clips are the .blend's actions, played by the kit), the pose saved at rest. A paid rigging job's file (its receipt
beside it, kind rig: Hyper3D's, rig_hyper3d.py) is a generated model, so two more: the small loose pieces away from the
body dropped after the merge (drop_strays(), meshfit.islands: under 1 % of the vertices and more than 1 % of the largest
extent off the body, measured across every deformed mesh in the world; a generator's stray bits, which sink through the
floor in a clip), a WARN with the count and check/import.json's rig.strays_dropped {mesh: [{vertices, off}]}, unless
--keep-strays; and when its idle clip stands more than meshfit.LIFT_MIN under the floor (Hyper3D's stock clips do), the
root lifted by that much, the same for every clip, the eyes and the box with it (floor_lift(): a WARN,
rig.normalise.lift in metres, the rest pose then that much above the floor). --lift lifts a file without a receipt too;
any other file is never lifted, so the clip check's floor gate sees its clips as they are; refused with no action keying the armature.
Its up: its bones' (meshfit.up_bones: its feet lowest, its head above them), else the importer's (a WARN asking for
--up when Z is the smallest extent), never the humanoid rule. Its facing: its long axis, the end its head bone (a bone
named head) is at forward (meshfit.facing_head), else "facing unsure"; y centred on its box (no ankles to read). Each
clip (own_clips()): its fps, the bones it moves, the lowest point per frame, the body bone's motion, its seam and loop
point (its last frame, or a frame after it: loop_point()). A walk or run (by the table's verb) that is a cycle and
travels more than STRIP of the height is made in place (strip_motion(): the armature object's location keys, else the
body bone's, less a straight line from the first frame to the last, the up and down kept; the stride the move over one
cycle), else an in-place clip's stride comes from its planted feet (meshfit.planted_stride). Any other clip that
travels is a WARN (not stripped), and so is a strip that leaves more than SEAM_M. model.json: rig {kind own, armature,
root (the body bone: from the top bone down, the first that branches or whose location a clip keys), feet
(foot_bones(): the leaf bones named foot, paw, hoof or toe, and those named hand at the floor, else those within FEET of the height of the
floor at rest), look (the bone named head, its neck, the eyes on its front: a guess to confirm), hold null, clips
(model.draft_clips: --clip first, a verb for each action, walk's and run's stride, --stride over it), paid (a rigging
job's receipt beside the file, Hyper3D's: rig_hyper3d.py; else null)}, size {length, width}, proportions null and
checks.proportions n/a. Refused with no idle clip ("give --clip idle=<action>"), or a
walk or run with no stride ("give --stride").
Writes clips.png too: each clip at 0, 1/4, 1/2 and 3/4 of its frames, side on, one row each in the table's order.
A rigging job's receipt (the catalogue's kind rig: Meshy's, path D; Hyper3D's, an own rig's) gives the provenance of the version whose rig-in file
it rigged (<CID>-v<N>-rig-in.glb in its inputs) and a turn of 0 (rule rig-in: that file is the version, facing -Y).
A record whose source file (--provenance's file or base) is not in model/source/ is refused before a version is taken.
Height: --height, else the film.json cast height of the tag blender/cast.json pins to this CID, else refused.
Style: the film's frozen one (--style may name it), or --style for a film without one (generate.py's rule).
Provenance: the receipt beside the file (<stem>.fal.json, model.provenance_from_receipt; a WARN when its endpoint is
"characters": false in the catalogue), else --provenance (a JSON object, or a file holding one), else user, with the
file's name.
It builds in model/.v<N>.part-<pid>/ and moves it into place as v<N> (the next free one when another import took v<N>):
    v<N>/<CID>-model-v<N>.blend   the mesh only, at an identity transform, in metres, images packed (--keep-rig: the
                                  <CID>-root Empty holding N, the armature under it, its meshes and the file's actions)
    v<N>/model.json               rig null, face null, proportions (a T-pose within 25 degrees) and checks.proportions
    v<N>/check/import.json        the facts: the source and its sha256 before and after, the rules used, triangles in
                                  and out, vertices merged, the box, the landmarks, the arm angle, head_to_height, the
                                  open (boundary) edges and loose parts after the merge and of the mesh saved (more
                                  than 0.5 % of its edges open: the open-mesh WARN), the textures filtered, the
                                  turntable's views, the shape keys (each one's farthest vertex move, m; shape_keys_at:
                                  those above 0 in the file), rig (null, or --keep-rig's: rig_facts(); --own adds each
                                  clip's own_clips() facts and the clip sheet's rows), the seconds
    v<N>/turntable.png            front, three-quarter, side and back, 512 px each in a 2x2 grid, EEVEE, the model's own
                                  materials under a neutral three-point light (#17 brings the style's look)
    v<N>/clips.png                --own: each clip at 4 phases, SHEET px each, a row per clip
model/source/ is only read. A failed run leaves no v<N> (its part folder is removed, or by the next run).
Prints the facts, then IMPORT <CID> v<N> ok, or IMPORT <CID> v<N> fail <why> when checks.proportions fails (both exit
0: written), or IMPORT <CID> refused: <why> (exit 1; also on an error), or no such film or file (exit 2)."""
import contextlib, datetime, json, math, os, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(TOOLS, 'previz'))
import bmesh, bpy
import numpy as np
from mathutils import Matrix
import meshfit, model as models
from generate import NOT_FOR_CHARACTERS, fal, film_style, prompts
from kit import body
from kit.film import Film

FORMATS = ('.glb', '.gltf', '.vrm', '.fbx', '.obj', '.blend')
MERGE_M = 0.0001                    # merge by distance: 0.1 mm at the final scale
OPEN = 0.005                        # more than this share of the edges open (boundary): the open-mesh WARN
H2H_BAND = 0.25                     # head_to_height within +-25 % of the style's
VIEW = 512
VIEWS = (('front', 0), ('three-quarter', 45), ('side', 90), ('back', 180))
STRIP = models.STRIP                # --own: root motion forward or sideways over this share of the height is stripped
SEAM_DEG, SEAM_M = 2.0, 0.01        # --own: a clip whose last frame is within this of its first (each bone, the body) loops
OPEN_LOOP = 1.5                     # --own: a cycle may end a frame before its loop point: its seam within this many of
                                    # its largest step (a bone's turn, the body's move between two frames in a row)
SHEET = 256                         # clips.png: each tile, px
CREATURE_WHY = ('a creature has no T-pose, so no kit path (nor path D, #34) rigs it: write its rig-in file with rig_in.py, then '
                'rig_hyper3d.py (#76)')       # --kind creature: checks.proportions n/a (rig.py's refusal says it)
PHASES = (0, 0.25, 0.5, 0.75)       # clips.png: each clip at these shares of its frames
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
    ap.add_argument('--kind', choices=('character', 'creature'), default='character', help='a creature: an animal\'s mesh with '
                    'no bones (#118), stood on its feet and faced by its own rules (default: a person in a T-pose)')
    ap.add_argument('--turn', type=float, help='degrees about Z that make it face -Y (beats every other rule)')
    ap.add_argument('--up', choices=('y', 'z'), help='the mesh\'s up axis as the importer leaves it (y: lying, turned '
                    'up about X), beating the geometric check')
    ap.add_argument('--provenance', help='a provenance block as JSON, or a file holding one (when there is no receipt)')
    ap.add_argument('--keep-rig', action='store_true', help='keep the file\'s armature, its weights, shape keys and actions '
                    '(path C, #13; own rigs, #76): normalised on the armature object, not applied')
    ap.add_argument('--own', action='store_true', help='--keep-rig for a character that plays its own clips (#76): rig.kind '
                    'own with a clip table, root motion stripped into in place')
    ap.add_argument('--lift', action='store_true', help='--own: lift the root onto the floor by the idle clip\'s sink '
                    'without a paid rigging job\'s receipt (the default with one, Hyper3D\'s)')
    ap.add_argument('--keep-strays', action='store_true', help='--own: keep the small loose pieces away from the body '
                    '(dropped by default only from a paid rigging job\'s file, Hyper3D\'s)')
    ap.add_argument('--clip', action='append', metavar='VERB=ACTION', help='--own: the verb plays this action (idle=Survey), '
                    'before the guess from the actions\' names')
    ap.add_argument('--stride', action='append', metavar='VERB=M', help='--own: the clip\'s metres per cycle at the height, '
                    'over the measured one')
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


def provenance(path, given, cid):
    """(the provenance block, the turn its source gives as (degrees, rule) or None, where it came from): a rigging job's
    receipt gives the rigged version's (rigged_from())"""
    receipt = receipt_of(path)
    if os.path.isfile(receipt):
        rigged = rigged_from(receipt, cid)
        if rigged:
            return rigged
        block = models.provenance_from_receipt(receipt)
        ep = fal.catalogue()['endpoints'].get(block['endpoint']) or {}
        if ep.get('characters') is False:
            warn(f'{block["endpoint"]}: {NOT_FOR_CHARACTERS}; for a character, remake it with Tripo or Meshy')
        return block, None if ep.get('turn') is None else (ep['turn'], 'catalogue'), 'receipt ' + os.path.basename(receipt)
    if given:
        try:
            text = open(given, encoding='utf-8').read() if os.path.isfile(given) else given
            block = json.loads(text)
        except (OSError, ValueError) as e:
            raise Refused(f'--provenance: not a JSON object or a file holding one ({e})')
        return block, None, '--provenance'
    return {'kind': 'user', 'file': os.path.basename(path)}, None, 'user (no receipt, no --provenance)'


def receipt_of(path):
    """The fal receipt beside a source file: <stem>.fal.json"""
    return os.path.splitext(path)[0] + '.fal.json'


def rigged_from(receipt, cid):
    """For a rigging job's receipt (Meshy's, path D's: models.rigged_from_receipt): (the provenance of the version whose
    rig-in file it rigged, a turn of 0 (that file is the version, facing -Y), where it came from); the job's cost is not
    a generation's: rig.py --path C makes it rig.paid. None for any other receipt. Refused when the receipt names no
    rig-in file of cid's, or that version has no good record here"""
    try:
        got = models.rigged_from_receipt(receipt, cid)
    except models.ModelError as e:
        raise Refused(str(e))
    if got is None:
        return None
    n, block = got
    return block, (0, 'rig-in'), f'v{n}/model.json (the receipt {os.path.basename(receipt)} is a rigging job of v{n}\'s rig-in file)'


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
    if ext in ('.glb', '.gltf', '.vrm'):                       # a .vrm is a glTF binary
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
        raise Refused(f'a mesh with shape keys has modifiers: {"; ".join(stuck)}; apply each modifier before the shape keys are '
                      'made, or remove it, and save the file again')
    KEYS_AT.clear()
    KEYS_AT.update(keys_at(meshes))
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
    unmark(mesh)
    keys_rest([mesh])
    lost = [k for k in names if k not in key_names(mesh)]
    if lost:
        raise Refused(f'the import dropped the shape keys {", ".join(lost)} (joining the file\'s meshes)')
    return mesh


def unmark(o):
    """face.py's marks (hh_face ...) are never imported"""
    for k in [k for k in o.keys() if k.startswith('hh_')]:
        del o[k]


def keys_at(meshes):
    """{shape key: its value} for the meshes' keys set above 0 in the file"""
    return {kb.name: round(kb.value, 4) for o in meshes if key_names(o) for kb in o.data.shape_keys.key_blocks
            if kb != o.data.shape_keys.reference_key and kb.value > 0}


def keys_rest(meshes):
    """Every shape key of the meshes at 0, the model at rest (a glTF's weights may be 1), with KEYS_AT's WARN"""
    if KEYS_AT:
        warn(f'shape keys set above 0 in the file, put back to 0 (the basis is the model at rest): '
             + ', '.join(f'{k} {v:g}' for k, v in KEYS_AT.items()))
    for o in meshes:
        for kb in (o.data.shape_keys.key_blocks if o.data.shape_keys else ()):
            kb.value = 0.0


def keep_rig(new, name, file='the file'):
    """--keep-rig: the file's one armature, the meshes it deforms and the meshes parented to it (a hat on its head bone
    rides it), the rest removed (the importer's bone shapes too). The armature at the top, its world matrix kept; each
    mesh it deforms its child at an identity transform, its vertices (and shape keys) moved into the armature's space,
    so the Armature modifier deforms it as before; those joined into one when none has shape keys (a join keeps the
    groups, by name); a mesh parented to it kept as it is; every key at 0. Returns (the armature, the meshes it deforms,
    the meshes parented to it). Refused, one line naming the file, with no armature or more than one, with no mesh it deforms, and
    naming a mesh neither deformed by it nor parented to it (it would not follow the rig)"""
    arms = [o for o in new if o.type == 'ARMATURE']
    if not arms:
        raise Refused(f'{file} has no armature: import it without --keep-rig, or rig it first')
    if len(arms) > 1:
        raise Refused(f'{file} has {len(arms)} armatures ({", ".join(sorted(o.name for o in arms))}): --keep-rig keeps '
                      'one, and the meshes it deforms')
    arm = arms[0]
    shapes = {pb.custom_shape for pb in arm.pose.bones if pb.custom_shape}
    meshes = [o for o in new if o.type == 'MESH' and any(md.type == 'ARMATURE' and md.object == arm for md in o.modifiers)]
    if not meshes:
        raise Refused(f'no mesh in the file is deformed by its armature {arm.name}: import it without --keep-rig, or rig it first')
    riders = sorted((o for o in new if o.type == 'MESH' and o not in meshes and o.parent == arm), key=lambda o: o.name)
    loose = sorted(o.name for o in new if o.type == 'MESH' and o not in meshes and o not in riders and o not in shapes)
    if loose:
        raise Refused(f'meshes neither deformed by the armature nor parented to it would not follow the rig: '
                      f'{", ".join(loose)}; weight them to its bones, or parent them to it, and save the file again')
    mw = arm.matrix_world.copy()
    worlds = {o: o.matrix_world.copy() for o in riders}
    arm.parent = None
    arm.matrix_world = mw
    for o in riders:
        o.matrix_world = worlds[o]
    for o in meshes:
        rel = mw.inverted() @ o.matrix_world
        if o.data.users > 1:
            o.data = o.data.copy()
        o.data.transform(rel, shape_keys=True)
        o.parent, o.parent_type = arm, 'OBJECT'
        o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_basis = Matrix.Identity(4)
    for o in meshes + riders:
        unmark(o)
    for o in new:
        if o is not arm and o not in meshes and o not in riders:
            bpy.data.objects.remove(o)
    KEYS_AT.clear()
    KEYS_AT.update(keys_at(meshes + riders))
    if len(meshes) > 1 and not any(key_names(o) for o in meshes):
        _active(meshes[0])
        for o in meshes:
            o.select_set(True)
        bpy.ops.object.join()
        meshes = [bpy.context.view_layer.objects.active]
    for k, o in enumerate(meshes):
        o.name = o.data.name = name if len(meshes) == 1 else f'{name}-{k + 1:02d}'
    keys_rest(meshes + riders)
    bpy.context.view_layer.update()
    return arm, sorted(meshes, key=lambda o: o.name), riders   # by name: rig.py --path C measures them in this order


def rest_copy(meshes, name, rides=None):
    """The meshes as one new mesh object at an identity transform, its vertices in the world at rest (no modifier, no
    shape key, no parent), their vertex groups kept by name: what --keep-rig's import and rig.py --path C measure.
    rides: {mesh: a bone}, every vertex of that mesh 1.0 in the bone's group (a mesh parented to a bone rides it)"""
    copies = []
    for o in meshes:
        c = bpy.data.objects.new(name, o.data.copy())
        bpy.context.collection.objects.link(c)
        for g in o.vertex_groups:
            c.vertex_groups.new(name=g.name)
        if (rides or {}).get(o):
            g = c.vertex_groups.get(rides[o]) or c.vertex_groups.new(name=rides[o])
            g.add(list(range(len(c.data.vertices))), 1.0, 'REPLACE')
        if c.data.shape_keys:
            c.shape_key_clear()
        c.data.transform(o.matrix_world)
        copies.append(c)
    _active(copies[0])
    if len(copies) > 1:
        for c in copies:
            c.select_set(True)
        bpy.ops.object.join()
    out = bpy.context.view_layer.objects.active
    out.name = name
    return out


def drop(o):
    """A mesh object and its mesh, removed"""
    me = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)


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


def orient(mesh, A, cat_turn, head=None, feet=None):
    """Stand it up and turn it to face -Y, by the first rule that applies (cat_turn: provenance()'s (degrees, rule), the
    catalogue's or a rig-in file's, or None); returns (up, turn) facts. An own rig's (--own) up is its bones' (head: its
    head bone's rest head, feet: its feet's two ends, in the mesh's frame; meshfit.up_bones), else the importer's (a
    WARN asking for --up when Z is the smallest extent: it may lie), never the humanoid's rule; its facing
    meshfit.facing_head's (no head bone: facing unsure)"""
    p = points(mesh)
    if A.up:
        deg = 90 if A.up == 'y' else 0
        up = {'rule': 'given', 'deg': deg, 'evidence': f'--up {A.up}'}
    elif getattr(A, 'own', False):
        deg, ev = meshfit.up_bones(p, feet, head)
        up = {'rule': 'bones', 'deg': deg, 'evidence': ev}
        if deg is None:
            ext = meshfit.extents(p)
            deg = 0
            up = {'rule': 'importer', 'deg': 0, 'evidence': {**ev, 'extents': [round(float(x), 4) for x in ext]}}
            if ext[2] < min(ext[0], ext[1]):
                warn(f'up unsure ({ev["by"]}): Z is its smallest extent, so it may be lying as the importer left it; give '
                     '--up y if it does not stand in the turntable')
    else:
        deg, ev = meshfit.up_axis(p)
        up = {'rule': 'geometry', 'deg': deg, 'evidence': ev}
    p = p @ meshfit.rot_x(deg).T
    if not getattr(A, 'own', False):
        geo, ev = meshfit.facing(p)
    elif head is not None:
        geo, ev = meshfit.facing_head(p, meshfit.rot_x(deg) @ np.asarray(head))
    else:
        geo, ev = None, {'by': 'facing unsure: no bone named head'}
    turn = {'geometry': geo, 'evidence': ev}
    if A.turn is not None:
        turn.update(rule='given', deg=A.turn)
    elif cat_turn is not None:
        deg, rule = cat_turn
        turn.update(rule=rule, deg=deg, agrees=None if geo is None else (geo - deg) % 360 == 0)
        if turn['agrees'] is False and rule == 'catalogue':
            warn(f'the catalogue turns this endpoint\'s model {deg:g} degrees, the geometric check {geo:g} ({ev["by"]}); '
                 'the catalogue\'s is used (give --turn to choose)')
        elif turn['agrees'] is False:
            warn(f'the rig-in file the rigging job rigged faces -Y (turn {deg:g}), the geometric check says {geo:g} '
                 f'({ev["by"]}); the rig-in\'s is used (give --turn to choose)')
    elif geo is not None:
        turn.update(rule='geometry', deg=geo)
    else:
        turn.update(rule='geometry', deg=0)
        warn(f'facing unsure ({ev["by"]}): it is left as it is; give --turn <deg> if it does not face -Y in the turntable')
    transform(mesh, meshfit.rot_z(turn['deg']) @ meshfit.rot_x(up['deg']))
    return up, turn


def is_creature(A):
    """--kind creature (an import_check.py Namespace has no kind: a character)"""
    return getattr(A, 'kind', 'character') == 'creature'


def orient_creature(mesh, A, cat_turn):
    """orient() for --kind creature (#118), a mesh with no bones: stood up and turned to face -Y by meshfit.creature_up and
    creature_facing, --up and --turn first, then a rig-in file's turn (it faces -Y); the catalogue's turn, measured on
    T-pose characters, is recorded and not used. (up, turn) facts, each rule's "sure", a WARN when it is not"""
    p = points(mesh)
    try:
        deg, up_sure, ev = meshfit.creature_up(p)
        if A.up:
            up, up_sure = {'rule': 'given', 'deg': 90 if A.up == 'y' else 0, 'evidence': f'--up {A.up}'}, True
        else:
            up = {'rule': 'creature', 'deg': deg, 'sure': up_sure, 'evidence': ev}
        geo, sure, by = meshfit.creature_facing(p @ meshfit.rot_x(up['deg']).T, up_sure)
    except meshfit.Flat as e:
        raise Refused(str(e))
    if not up_sure:
        warn(f'{ev["by"]}; look at the turntable: if it does not stand, give --up y (it lies in a Y-up file), or stand it up '
             'in a copy of the file')
    fixed = A.turn is not None or (cat_turn is not None and cat_turn[1] == 'rig-in')
    turn = {'geometry': geo if sure or not fixed else None, 'evidence': by}
    if cat_turn is not None and cat_turn[1] == 'catalogue':
        turn['catalogue'] = cat_turn[0]
    if A.turn is not None:
        turn.update(rule='given', deg=A.turn)
    elif fixed:
        deg = cat_turn[0]
        turn.update(rule='rig-in', deg=deg, agrees=abs(meshfit.apart(geo, deg)) <= meshfit.MIRROR_SNAP if sure else None)
        if turn['agrees'] is False:
            warn(f'the rig-in file the rigging job rigged faces -Y (turn {deg:g}), the mesh says {geo:g} ({by["by"]}); the '
                 'rig-in\'s is used (give --turn to choose)')
    else:
        turn.update(rule='creature', deg=0 if geo is None else geo, sure=sure)
        if geo is None:
            warn(f'{by["by"]}: it is left as it is; give --turn <deg> if it does not face -Y in the turntable')
        elif not sure:
            warn(f'{by["by"]}: turned {geo:g} degrees; check the turntable\'s front view: if it shows the tail, import it '
                 f'again with --turn {meshfit.half_turn(geo):g}')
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


def drop_strays(meshes):
    """--own from a paid rigging job's file: the small loose pieces away from the body (meshfit.islands: a generator's
    stray bits) deleted, the body measured across every deformed mesh in the world (a separate eye or collar mesh on
    it is kept), with a WARN; {mesh: [{vertices, off}] each piece dropped}"""
    world, edges, starts = [], [], [0]
    for o in meshes:
        M = np.array(o.matrix_world)
        world.append(verts(o) @ M[:3, :3].T + M[:3, 3])
        e = np.empty(len(o.data.edges) * 2, dtype=np.int64)
        o.data.edges.foreach_get('vertices', e)
        edges.append(e.reshape(-1, 2) + starts[-1])
        starts.append(starts[-1] + len(o.data.vertices))
    drop, pieces = meshfit.islands(np.vstack(world), np.vstack(edges))
    out = {}
    for k, o in enumerate(meshes):
        mine = [int(i) - starts[k] for i in drop if starts[k] <= i < starts[k + 1]]
        got = [{'vertices': c['vertices'], 'off': c['off']} for c in pieces if starts[k] <= c['first'] < starts[k + 1]]
        if not got:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in mine], context='VERTS')
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
        out[o.name] = got
        warn(f'{o.name}: {len(got)} loose piece{"s" if len(got) > 1 else ""} away from the body dropped ({len(mine)} '
             f'vertices, under {meshfit.ISLAND_SHARE:.0%} of the mesh each): a generator\'s stray bits (--keep-strays keeps them)')
    return out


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


def place(mesh, height, middle=False):
    """Scaled to height, feet on z 0, x centred on the box, the ankles (meshfit's leg_y) on y 0 (middle: y centred on
    the box too, an own rig's or --kind creature's: a creature has no ankles to read); returns the surface points, placed as
    the mesh"""
    v = verts(mesh)
    lo, hi = v.min(0), v.max(0)
    s = height / (hi[2] - lo[2])
    transform(mesh, move=(-(lo[0] + hi[0]) / 2 * s, -(lo[1] + hi[1]) / 2 * s if middle else -lo[1] * s, -lo[2] * s), scale=s)
    p = points(mesh)
    if middle:
        return p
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


def turntable(mesh, path, height, v=None):
    """Front, three-quarter, side and back in a 2x2 grid, VIEW px each: the model turned under a fixed orthographic
    camera and neutral_scene()'s light, on a neutral grey (mesh: the object turned, at the origin; v: the model's
    vertices in the world, else mesh's own). Returns each view's share of non-background pixels"""
    sc = neutral_scene(VIEW)
    v = verts(mesh) if v is None else v
    reach = float(np.max(np.hypot(v[:, 0], v[:, 1])))
    camera(sc, 'turntable', 1.08 * max(height, 2 * reach), (0, -10 * max(height, reach), height / 2), 30 * max(height, reach))
    tmp = path + '.views'
    os.makedirs(tmp, exist_ok=True)
    tiles, filled = [], {}
    mesh.rotation_mode = 'XYZ'                                  # glTF's objects turn by quaternion
    for name, deg in VIEWS:
        mesh.rotation_euler = (0, 0, math.radians(-deg))
        px = render(sc, os.path.join(tmp, name + '.png'), VIEW)
        filled[name] = round(float(np.mean(np.abs(px[..., :3] - px[0, 0, :3]).max(axis=2) > 0.02)), 4)
        tiles.append(px)
    mesh.rotation_euler = (0, 0, 0)
    grid(path, [tiles[:2], tiles[2:]])
    shutil.rmtree(tmp, ignore_errors=True)
    return filled


def camera(sc, name, scale, at, clip):
    """An orthographic camera looking along +Y, the scene's"""
    cd = bpy.data.cameras.new(name); cd.type = 'ORTHO'; cd.ortho_scale = scale
    cam = bpy.data.objects.new(name, cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = at
    cam.rotation_euler = (math.radians(90), 0, 0)
    cd.clip_end = clip
    return cam


def render(sc, path, res):
    """The scene rendered to path, its pixels (res, res, 4), rows bottom up"""
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(sc.render.filepath)
    px = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(res, res, 4)


def grid(path, rows):
    """Tiles (rows top down, each a list of render()'s pixels) written as one PNG"""
    px = np.concatenate([np.concatenate(r, axis=1) for r in reversed(rows)], axis=0)   # rows bottom up
    out = bpy.data.images.new(os.path.splitext(os.path.basename(path))[0], px.shape[1], px.shape[0], alpha=True)
    out.pixels.foreach_set(px.ravel())
    out.filepath_raw = path
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)


def clip_sheet(spin, arm, every, clips, path, height):
    """clips.png: each clip (clips: [(verb, its action)], the table's order) at PHASES of its frames, side on (the model
    turned as the turntable's side view), SHEET px each, one row a clip, framed on every tile's posed meshes, under the
    turntable's camera kind and light (turntable() set the scene up). Returns [[verb, action, [frames]]]"""
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = SHEET
    spin.rotation_mode = 'XYZ'
    spin.rotation_euler = (0, 0, math.radians(-90))
    rows, seen = [], []
    for verb, action in clips:
        f0, f1 = action.frame_range
        frames = [int(round(f0 + k * (f1 - f0))) for k in PHASES]
        with playing(arm, action):
            for f in frames:
                sc.frame_set(f)
                seen.append(posed(every))
        rows.append([verb, action.name, frames])
    v = np.concatenate(seen)
    lo, hi = v.min(0), v.max(0)
    size = 1.1 * max(hi[0] - lo[0], hi[2] - lo[2], height * 0.5)          # turned side on: its length along x
    camera(sc, 'clips', size, ((lo[0] + hi[0]) / 2, -10 * size, (lo[2] + hi[2]) / 2), 30 * size)
    tmp = path + '.tiles'
    os.makedirs(tmp, exist_ok=True)
    tiles = []
    for verb, name, frames in rows:
        with playing(arm, bpy.data.actions[name]):
            row = []
            for k, f in enumerate(frames):
                sc.frame_set(f)
                row.append(render(sc, os.path.join(tmp, f'{verb}-{k}.png'), SHEET))
            tiles.append(row)
    grid(path, tiles)
    shutil.rmtree(tmp, ignore_errors=True)
    spin.rotation_euler = (0, 0, 0)
    return rows


# ---------------------------------------------------------------- the measures, the record
def fit(p, height, st, kept=False):
    """(the facts, the proportions record or None, checks.proportions, the reason it fails or None); kept: a rig kept
    (--keep-rig), whose not-a-T-pose line names #76, not the kit's paths"""
    L = meshfit.landmarks(p)
    angle = meshfit.tpose_angle(p, L)
    h2h = round(meshfit.head_to_height(L), 3)
    want = st['modelling'].get('head_to_height')
    band = [round(want * (1 - H2H_BAND), 3), round(want * (1 + H2H_BAND), 3)] if want else None
    facts = {'landmarks': {k: (round(v, 5) if isinstance(v, float) else v) for k, v in L.items()}, 'arm_angle_deg': angle,
             'head_to_height': {'value': h2h, 'style': want, 'band': band, 'head_by': L['head_by']}}
    if angle > meshfit.TPOSE:
        why = (f'not a T-pose (arms {angle:.0f}° down): no landmark proportions for this kept rig (a creature, or a rig '
               'with its own clips, is #76\'s)' if kept else
               f'not a T-pose (arms {angle:.0f}° down): the rig paths need one; remake it with the style\'s prompt, or use '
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


def pivot(root):
    """An empty at the origin with root under it, for the turntable to turn (root's own matrix is the import's N)"""
    e = bpy.data.objects.new('turntable', None)
    bpy.context.collection.objects.link(e)
    root.parent = e
    return e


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
    if (getattr(A, 'lift', False) or getattr(A, 'keep_strays', False)) and not getattr(A, 'own', False):
        raise Refused('--lift and --keep-strays are --own\'s (an animal or a creature with its own clips)')
    if is_creature(A) and (A.keep_rig or getattr(A, 'own', False)):
        raise Refused('--kind creature is for a mesh with no bones (the rig is dropped): a creature with its rig and clips is --own\'s, '
                      'which finds its up and its facing from the bones')
    if getattr(A, 'own', False):
        A.keep_rig = True
        try:
            models.pairs(A.clip, '--clip'), models.pairs(A.stride, '--stride', float)
        except models.ModelError as e:
            raise Refused(str(e))
    height, tag = (A.height, None) if A.height else cast_height(film, A.cid)
    if not height:
        raise Refused(f'no height for {A.cid}: give --height <m> (or pin it in blender/cast.json to a tag with a film.json cast height)')
    try:
        st = film_style(film, A.style)[0]
    except (models.styles.NoStyle, models.styles.StyleError) as e:
        raise Refused(str(e))
    prov, cat_turn, prov_from = provenance(src, A.provenance, A.cid)
    record = {'id': A.cid, 'name': models.cast_name(os.path.dirname(d))[:40], 'kind': 'character', 'version': 1,
              'made': datetime.date.today().isoformat(), 'height': round(height, 4),
              'style': {'id': st['id'], 'version': st['version']}, 'provenance': prov, 'rig': None, 'face': None,
              'proportions': None, 'checks': {'proportions': 'not_run', 'weights': 'not_run', 'mouth': 'not_run'},
              'notes': f'imported from source/{os.path.basename(src)} by tools/blender/import_model.py'}
    probs = models.problems(record) + [f'{key}: no source/{name} in {os.path.relpath(d, film)}/'
                                       for key, name in models.missing_sources(record, d)]
    if probs:
        raise Refused('the record would have problems: ' + '; '.join(probs))
    if not (is_creature(A) or A.keep_rig) and prompts.CREATURE in str(prov.get('prompt') or ''):
        warn('the prompt that made this mesh is a creature\'s (generate.py --kind creature), but it is imported as a character: '
             'its up and its facing are a person\'s rules; import it with --kind creature')
    sha_before = models.file_sum(src)
    n = models.reserve_version(film, A.cid)
    part = models.part_folder(film, A.cid, n)
    os.makedirs(part)
    try:
        return build(A, film, src, part, n, height, tag, st, record, prov_from, cat_turn, sha_before, t0)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise


def plain(A, new, height, st, cat_turn):
    """The import's steps on the file's meshes joined into one (join(): the rig dropped): {the facts build() writes, the
    objects to save, the object the turntable turns}"""
    mesh = join(new, f'{A.cid}-model')
    tris_in = tris(mesh)
    creature = is_creature(A)
    up, turn = (orient_creature if creature else orient)(mesh, A, cat_turn)
    merged = merge(mesh, MERGE_M * float(np.ptp(verts(mesh)[:, 2])) / height)
    merged_open = openness(mesh)
    budget = int(st['modelling']['poly_budget'])
    passes = decimate(mesh, budget)
    opened = open_warn(openness(mesh))
    p = place(mesh, height, creature)
    tex = textures(mesh, st['materials']['texture_filter'])
    return dict(tris_in=tris_in, up=up, turn=turn, merged=merged, merged_open=merged_open, budget=budget, passes=passes,
                opened=opened, p=p, tex=tex, v=verts(mesh), tris_out=tris(mesh), shape_keys=key_moves(mesh), saved={mesh},
                spin=mesh, rig=None)


def rigged(A, new, height, st, cat_turn, actions, fps=None, paid=None):
    """--keep-rig's steps (keep_rig()), with the rig at rest: the up and turn, the box and the landmarks measured on the
    meshes in the world (rest_copy()); merged by distance as plain() merges; never decimated (a WARN over the poly
    budget); the normalising matrix N (the turn, the scale to the height, the move) set on a new top Empty,
    <CID>-root, with the armature under it at its own matrix (an FBX's 0.01 and turn), applied to nothing: a clip that
    keys the armature object keys it under the root. --own (fps: the file's): the armature <CID>-rig, its NLA and
    action cleared, faced by its head bone, y centred, its clips measured and made in place (own_clips()) and its
    record (own_record()). Returns plain()'s dict, with the rig block (and own: (the rig record, size), clips: the
    table's [(verb, action)], arm, every)"""
    own_rig = getattr(A, 'own', False)
    arm, meshes, riders = keep_rig(new, f'{A.cid}-model', os.path.basename(A.source))
    every = meshes + riders
    clipped = [a for a in actions if curves(a)]
    if own_rig:
        if not clipped:
            raise Refused(f'the file has no animation clips (actions) keying its armature {arm.name}: an own rig plays its '
                          'own clips, idle at least; import it with --keep-rig for path C, or animate it first')
        arm.name = arm.data.name = f'{A.cid}-rig'
        for o in [arm] + every:
            ad = o.animation_data
            for t in list(ad.nla_tracks) if ad else ():
                ad.nla_tracks.remove(t)
            if ad:
                ad.action = None
    arm.data.pose_position = 'REST'                            # a mesh parented to a bone at its rest place
    bpy.context.view_layer.update()
    tris_in = sum(tris(o) for o in every)
    probe = rest_copy(every, 'probe')
    hb = head_bone(arm) if own_rig else None
    w = arm.matrix_world
    ends = [[np.array(w @ arm.data.bones[b].head_local), np.array(w @ arm.data.bones[b].tail_local)] for b in foot_bones(arm)]
    up, turn = orient(probe, A, cat_turn, None if hb is None else np.array(w @ hb.head_local), ends)
    R3 = meshfit.rot_z(turn['deg']) @ meshfit.rot_x(up['deg'])
    far = MERGE_M * float(np.ptp(verts(probe)[:, 2])) / height  # in the file's world; each mesh's own units below
    merged = sum(merge(o, far / float(o.matrix_world.to_scale()[0])) for o in every)
    drop(probe)
    merged_open = summed(openness(o) for o in every)
    strays = drop_strays(meshes) if own_rig and paid and not getattr(A, 'keep_strays', False) else {}
    budget = int(st['modelling']['poly_budget'])
    n = sum(tris(o) for o in every)
    if n > budget:
        warn(f'{n:,} triangles, over the style\'s poly budget of {budget:,}, kept: a rigged mesh (decimating would change '
             'its weights)')
    opened = open_warn(summed(openness(o) for o in every))
    probe = rest_copy(every, 'probe')
    transform(probe, R3)
    vr = verts(probe)
    p = place(probe, height, own_rig)
    v = verts(probe)
    drop(probe)
    s = float(np.ptp(v[:, 2]) / np.ptp(vr[:, 2]))
    root = bpy.data.objects.new(f'{A.cid}-root', None)
    bpy.context.collection.objects.link(root)
    root.matrix_world = (Matrix.Translation(v.min(0) - s * vr.min(0)) @ Matrix.Diagonal((s, s, s, 1.0))
                         @ Matrix([list(r) for r in R3]).to_4x4())
    own = arm.matrix_world.copy()
    arm.parent = root
    arm.matrix_parent_inverse = Matrix.Identity(4)
    arm.matrix_basis = own
    bpy.context.view_layer.update()
    got = [textures(o, st['materials']['texture_filter']) for o in every]
    keys = {key: round(m * float(o.matrix_world.to_scale()[0]), 6) for o in every for key, m in key_moves(o).items()}   # in metres, as plain()'s
    if own_rig:
        try:
            verbs = {c['action']: v for v, c in models.draft_clips({a.name: {} for a in clipped}, models.pairs(A.clip, '--clip')).items()}
        except models.ModelError as e:
            raise Refused(str(e))
        clips, guess = own_clips(arm, every, clipped, height, fps, verbs)
    lift = (floor_lift(root, clips, next((a for a, v in verbs.items() if v == 'idle'), None))
            if own_rig and (paid or getattr(A, 'lift', False)) else 0.0)
    if lift:
        v, p = v + (0.0, 0.0, lift), p + (0.0, 0.0, lift)        # every rest point stands where the lifted root puts it
        if guess[2]:
            guess[2]['eyes'] = meshfit.lifted(guess[2]['eyes'], lift)
    rig = rig_facts(root, arm, meshes, riders, actions, dict(scale=s, turn_z=turn['deg'], up_x=up['deg'], lift=lift))
    record = None
    if own_rig:
        rig['strays_dropped'] = strays
        for name, f in clips.items():
            rig['actions'][name].update(f)
        record = own_record(A, arm, clips, guess, v)
    rest_pose(arm)                                             # the .blend's pose is the rest pose, no clip's frame
    arm.data.pose_position = 'POSE'
    return dict(tris_in=tris_in, up=up, turn=turn, merged=merged, merged_open=merged_open, budget=budget, passes=[],
                opened=opened, p=p, tex=(sum(g[0] for g in got), sum(g[1] for g in got), [m for g in got for m in g[2]]),
                v=v, tris_out=n, shape_keys=keys, saved={root, arm, *every, *actions}, spin=root, rig=rig, own=record,
                clips=[(verb, bpy.data.actions[c['action']]) for verb, c in record[0]['clips'].items()] if own_rig else None,
                arm=arm, every=every)


def summed(counts):
    """openness() of several meshes, added"""
    return tuple(sum(x) for x in zip(*counts))


def open_warn(opened):
    """The open-mesh WARN when more than OPEN of the edges are open; returns opened (boundary, edges, loose parts)"""
    boundary, edges, loose = opened
    if boundary > OPEN * edges:
        warn(f'open mesh (holes will show): {boundary:,} of {edges:,} edges are open, {loose:,} loose parts; '
             'for a character, remake it with Tripo or Meshy')
    return opened


def rig_facts(root, arm, meshes, riders, actions, norm):
    """check/import.json's rig block (#13's path C and #76's own rigs read it): the root Empty's and the armature's
    names, its bones (parent, rest head and tail in the world, m, deform), the meshes it deforms (vertices, shape keys,
    skinning: dqs when the Armature modifier preserves volume) and those parented to it (the bone each rides), the
    actions (frame range, the channels keying the armature object itself, how many bones they key, the root bone's
    motion over it in the world: forward (-y), side (x) and up, m), and normalise: the root's scale, turn about z, up
    turn about x and offset (m), its matrix, the armature's own matrix under it, and metres per mesh unit"""
    w = arm.matrix_world.copy()
    pt = lambda c: [round(float(x), 5) for x in c]
    rows = lambda M: [[round(float(x), 6) for x in r] for r in M]
    deform = lambda o: next((md for md in o.modifiers if md.type == 'ARMATURE' and md.object == arm), None)
    return {'root': root.name, 'armature': arm.name,
            'bones': {b.name: {'parent': b.parent.name if b.parent else None, 'head': pt(w @ b.head_local),
                               'tail': pt(w @ b.tail_local), 'deform': b.use_deform} for b in arm.data.bones},
            'meshes': {o.name: {'vertices': len(o.data.vertices), 'shape_keys': len(key_names(o)),
                                'skinning': 'dqs' if deform(o).use_deform_preserve_volume else 'lbs'} for o in meshes},
            'riders': {o.name: {'vertices': len(o.data.vertices), 'shape_keys': len(key_names(o)),
                                'rides': o.parent_bone if o.parent_type == 'BONE' else arm.name} for o in riders},
            'actions': {a.name: dict(channels(a), frames=list(meshfit.frame_span(*a.frame_range)),
                                     root_motion=root_motion(arm, a)) for a in actions},
            'normalise': {'scale': round(norm['scale'], 6), 'turn_z': norm['turn_z'], 'up_x': norm['up_x'],
                          'lift': round(norm.get('lift', 0.0), 4),
                          'offset': pt(root.matrix_world.translation), 'matrix': rows(root.matrix_world),
                          'armature_matrix': rows(arm.matrix_basis),
                          'metres_per_unit': round(float(w.to_scale()[0]), 6)}}


def curves(action):
    """The action's F-curves that key an object (the armature): Blender 5's slotted actions keep them in channel bags,
    one per slot (only the OBJECT slots' are the armature's: a shape-key slot's paths are not), an older one in
    action.fcurves"""
    try:
        return list(action.fcurves)
    except AttributeError:
        return [fc for layer in action.layers for strip in layer.strips for cb in strip.channelbags
                if getattr(cb.slot, 'target_id_type', 'OBJECT') == 'OBJECT' for fc in cb.fcurves]


def moves(fc):
    """The F-curve's keys are not all one value"""
    k = [kp.co[1] for kp in fc.keyframe_points]
    return bool(k) and max(k) - min(k) > 1e-6


def channels(action):
    """{object_channels: the data paths keying the armature object itself (location, rotation ...: under the root, so
    they stay valid), bones_keyed: how many bones it keys, bones: those it moves (a key not all one value: an FBX
    keys every bone), by name}"""
    cs = curves(action)
    paths = {fc.data_path for fc in cs}
    bone = lambda p: p.split('"')[1]
    return {'object_channels': sorted(p for p in paths if not p.startswith('pose.bones[')),
            'bones_keyed': len({bone(p) for p in paths if p.startswith('pose.bones["')}),
            'bones': sorted({bone(fc.data_path) for fc in cs if fc.data_path.startswith('pose.bones["') and moves(fc)})}


def rest_pose(arm):
    """Every pose bone at rest: no location, no rotation (quaternion, Euler and axis-angle), a scale of 1"""
    for pb in arm.pose.bones:
        pb.location, pb.scale = (0, 0, 0), (1, 1, 1)
        pb.rotation_quaternion, pb.rotation_euler, pb.rotation_axis_angle = (1, 0, 0, 0), (0, 0, 0), (0, 0, 1, 0)


@contextlib.contextmanager
def playing(arm, action):
    """The armature playing action alone (its NLA off; Blender 4.4+: through its OBJECT slot), in its pose, from the
    rest pose (a bone the action does not key is not left where another action put it); its own action, NLA, frame,
    pose position and matrix put back after, and the pose at rest again (no clip's last frame is left in the pose)"""
    sc, basis, pos = bpy.context.scene, arm.matrix_basis.copy(), arm.data.pose_position
    ad = arm.animation_data or arm.animation_data_create()
    was, nla, frame = ad.action, ad.use_nla, sc.frame_current
    rest_pose(arm)
    arm.data.pose_position = 'POSE'
    ad.use_nla = False
    ad.action = action
    if getattr(ad, 'action_slot', True) is None:               # Blender 4.4+: a slotted action plays through a slot
        ad.action_slot = next((x for x in action.slots if x.target_id_type == 'OBJECT'), None)
    try:
        yield ad
    finally:
        ad.action, ad.use_nla = was, nla
        rest_pose(arm)
        sc.frame_set(frame)
        arm.matrix_basis, arm.data.pose_position = basis, pos
        bpy.context.view_layer.update()


def frames(action):
    f0, f1 = meshfit.frame_span(*action.frame_range)
    return list(range(f0, f1 + 1))


def posed(objs):
    """The objects' evaluated (deformed) vertices in the world, at the scene's frame, as one (n, 3)"""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objs:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get('co', co)
        e.to_mesh_clear()
        M = np.array(e.matrix_world)
        out.append(co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
    return np.concatenate(out)


def root_path(arm, action, bone=None):
    """The bone's head (default: the armature's first top bone) in the world, the kit's frame, at each of the action's
    frames: (frames, 3); None for an armature with no bone"""
    pb = arm.pose.bones.get(bone) if bone else next((pb for pb in arm.pose.bones if pb.parent is None), None)
    if pb is None:
        return None
    sc = bpy.context.scene
    with playing(arm, action):
        out = []
        for f in frames(action):
            sc.frame_set(f)
            out.append(np.array(arm.matrix_world @ pb.head))
    return np.array(out)


def root_motion(arm, action, bone=None):
    """The bone's head (root_path()) over the action, first frame to last, in the world, the kit's frame (the root
    Empty's N above the armature, so the armature object's own keys are measured too; m): {forward (-y), side (x), up}"""
    path = root_path(arm, action, bone)
    if path is None:
        return None
    a, b = path[0], path[-1]
    return {'forward': round(float(a[1] - b[1]), 5), 'side': round(float(b[0] - a[0]), 5), 'up': round(float(b[2] - a[2]), 5)}


# ---------------------------------------------------------------- --own: a character with its own clips (#76)
def head_bone(arm):
    """The bone named head (its name's words, model.action_words) nearest the top, or None"""
    heads = sorted((b for b in arm.data.bones if 'head' in models.action_words(b.name)),
                   key=lambda b: (len(b.parent_recursive), b.name))
    return heads[0] if heads else None


def foot_bones(arm, height=None):
    """meshfit.foot_names of the armature's leaf bones (height: the kit's frame, the rig at rest, each bone's lower end
    against the floor; None: by name only)"""
    w = arm.matrix_world
    low = lambda b: min((w @ b.head_local).z, (w @ b.tail_local).z) if height else None
    return meshfit.foot_names({b.name: (models.action_words(b.name), low(b)) for b in arm.data.bones if not b.children}, height)


def own_bones(arm, meshes, actions, height):
    """The guesses an own rig's record starts from: (the body bone: from the top bone down, the first that branches or
    whose location a clip moves; the feet: foot_bones(); the look: {bone, neck, eyes} for the bone named head nearest the top (its neck the nearest parent
    named neck, else its parent; the eyes two thirds up the vertices weighted 0.5 or more to it, at the front of the band
    about that height and their middle, meshfit.eyes_guess(), m, the kit's frame, at rest, a WARN when that is off their
    surface: else its tail), or None)"""
    keyed = {fc.data_path.split('"')[1] for a in actions for fc in curves(a)
             if fc.data_path.startswith('pose.bones["') and fc.data_path.endswith('].location') and moves(fc)}
    tops = sorted((b for b in arm.data.bones if b.parent is None), key=lambda b: -len(b.children_recursive))
    body = tops[0]
    while len(body.children) == 1 and body.name not in keyed:
        body = body.children[0]
    w = arm.matrix_world
    feet = foot_bones(arm, height)
    head = head_bone(arm)
    if head is None:
        return body.name, feet, None
    neck = next((b for b in head.parent_recursive if 'neck' in models.action_words(b.name)), head.parent)
    p = bone_points(meshes, head.name)
    eyes = w @ head.tail_local if p is None else meshfit.eyes_guess(p)[0]
    if p is not None:
        gap, size = off_surface(meshes, eyes), float(np.linalg.norm(np.ptp(p, axis=0)))
        if gap > meshfit.EYES_GAP * size:
            warn('the look\'s eyes guess (%s) is %s: look at it in a close shot and correct rig.look.eyes in model.json by '
                 'hand' % (', '.join('%.3f' % v for v in eyes), 'off the head (no surface found)' if math.isinf(gap) else
                           '%.1f cm off the head\'s surface (%.0f %% of its size)' % (gap * 100, 100 * gap / size)))
    return body.name, feet, {'bone': head.name, 'neck': neck.name if neck else None, 'eyes': [round(float(x), 4) for x in eyes]}


def off_surface(meshes, p):
    """How far the world point p is from the nearest surface of the meshes as they are now (evaluated), m"""
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get(); best = math.inf
    for o in meshes:
        e = o.evaluated_get(dg); M = e.matrix_world
        ok, loc, nrm, i = e.closest_point_on_mesh(M.inverted() @ Vector(p))
        if ok: best = min(best, (M @ loc - Vector(p)).length)
    return best


def bone_points(meshes, bone):
    """The vertices weighted 0.5 or more to the bone, where the meshes are now (posed()), as one (n, 3); None: none"""
    out = []
    for o in meshes:
        g = o.vertex_groups.get(bone)
        idx = [v.index for v in o.data.vertices if g and any(x.group == g.index and x.weight >= 0.5 for x in v.groups)]
        if idx:
            out.append(posed([o])[idx])
    return np.concatenate(out) if out else None


def bag(action, ad):
    """The F-curves of the slot the armature plays action through (ad: its animation data, playing()'s), where a new
    one is made: Blender 4.4+'s channel bag (made when there is none), else action.fcurves"""
    try:
        return action.fcurves
    except AttributeError:
        strip = action.layers[0].strips[0]
        return strip.channelbag(ad.action_slot, ensure=True).fcurves


def strip_motion(arm, action, bone, drift):
    """The action made in place: drift (x y z, m, the world: the motion over it, first frame to last; z is not used, the
    up and down kept) less, by a straight line from the first frame (0) to the last (all of it), off the armature
    object's location keys when a clip moves them, else off the bone's. Each key and both its handles (made free) take
    the line's value at their frame off, so a Bezier between them is the curve less the line, exactly. Returns what it keyed
    ("object" or the bone's name)"""
    f0, f1 = action.frame_range
    per = np.array([drift[0], drift[1], 0.0]) / (f1 - f0)
    sc = bpy.context.scene
    with playing(arm, action) as ad:
        sc.frame_set(int(round(f0)))
        on_object = any(fc.data_path == 'location' and moves(fc) for fc in curves(action))
        if on_object:
            path, M = 'location', arm.parent.matrix_world.to_3x3()
        else:
            pb = arm.pose.bones[bone]
            rest = (pb.parent.matrix @ pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local if pb.parent
                    else pb.bone.matrix_local)
            path, M = f'pose.bones["{bone}"].location', arm.matrix_world.to_3x3() @ rest.to_3x3()
        step = np.array(M.inverted()) @ per                     # per frame, in the channel's own space
        fcs = bag(action, ad)
        for i, c in enumerate(step):
            if abs(c) < 1e-12:
                continue
            fc = fcs.find(path, index=i)
            if fc is None:
                fc = fcs.new(path, index=i)
                for f in (f0, f1):
                    fc.keyframe_points.insert(f, 0.0).interpolation = 'LINEAR'
            for kp in fc.keyframe_points:
                kp.handle_left_type = kp.handle_right_type = 'FREE'     # kept where they are: no auto handle recalculated
                for pt in (kp.co, kp.handle_left, kp.handle_right):
                    pt[1] -= c * (pt[0] - f0)
    return 'object' if on_object else bone


def seam(arm, action, bone):
    """The action's last frame against its first, and its largest step: {deg: the most any bone turns between them
    (armature space), m: the body bone's head's move (the world), step_deg and step_m: the most between two frames in
    a row}"""
    sc = bpy.context.scene
    with playing(arm, action):
        pose = []
        for k in frames(action):
            sc.frame_set(k)
            pose.append(({pb.name: pb.matrix.to_quaternion() for pb in arm.pose.bones},
                         np.array(arm.matrix_world @ arm.pose.bones[bone].head)))
    turn = lambda a, b: max((min(d, 360 - d) for d in (math.degrees(q.rotation_difference(b[0][k]).angle)
                                                         for k, q in a[0].items())), default=0.0)
    move = lambda a, b: float(np.linalg.norm(b[1] - a[1]))
    pairs = list(zip(pose, pose[1:]))
    return {'deg': round(turn(pose[0], pose[-1]), 3), 'm': round(move(pose[0], pose[-1]), 5),
            'step_deg': round(max((turn(a, b) for a, b in pairs), default=0.0), 3),
            'step_m': round(max((move(a, b) for a, b in pairs), default=0.0), 5)}


def loop_point(sm):
    """Where a clip's loop point is, by its seam: "last" (its last frame is its first's pose), "after" (a frame after
    its last: within OPEN_LOOP of its largest step), or None (not a cycle)"""
    if sm['deg'] <= SEAM_DEG:
        return 'last'
    return 'after' if sm['deg'] <= OPEN_LOOP * sm['step_deg'] else None


def own_clips(arm, every, actions, height, fps, verbs):
    """--own's facts of each clip (an action that keys the armature), the version's in-place copies made: {action:
    {fps, seconds, slot (the armature's slot in it, Blender 4.4+), body (the bone measured), root_motion (before the
    strip), stripped (off what, the m taken off: forward, side) or None, root_drift (after it, m), stride (the strip's
    distance, else the planted feet's: each foot's end nearer the floor at rest, its tail, or a glTF leaf's head, m)
    and stride_by, seam (after the strip), loops, over (a layer: moves neither the
    body bone nor its parents, nor the object, and at most a third of the bones), lowest (the posed meshes' lowest z at
    each frame, m), loop_point, cycle_frames and cycle_seconds (loop_point(): its loop point on its last frame, or a
    frame after it; one cycle's frames and seconds: stride is over one cycle, so speed is stride / cycle_seconds)}}, and the guesses (own_bones()). verbs: {action: the verb the table gives it}. Only a walk or
    a run that is a cycle is stripped (its bones end as they start, or a frame before: not a sit, whose hips move back
    over its feet), when it moved more than STRIP of the height; its stride is the move over one cycle. A clip that
    travels and is not stripped is a WARN when it is a walk or run, or a cycle (a sit that moves its hips is not), and
    so is a strip that leaves more than SEAM_M"""
    body, feet, look = own_bones(arm, [o for o in every if o.parent_type == 'OBJECT'], actions, height)
    ups = {body} | {b.name for b in arm.data.bones[body].parent_recursive}
    sc, out, w = bpy.context.scene, {}, arm.matrix_world
    ends = {b: 'head' if (w @ arm.data.bones[b].head_local).z < (w @ arm.data.bones[b].tail_local).z else 'tail' for b in feet}
    for a in actions:
        motion = root_motion(arm, a, body)
        moved = (motion['forward'], motion['side'])
        travel, verb = math.hypot(*moved), verbs.get(a.name)
        before = seam(arm, a, body)
        point = loop_point(before)
        n = len(frames(a)) - 1                                  # frames apart, first to last
        cycle = n + (point == 'after')                          # frames apart, first to the loop point
        stripped = None
        if travel > STRIP * height and point and verb in models.STRIDED:
            off = strip_motion(arm, a, body, (motion['side'], -motion['forward']))
            stripped = {'off': off, 'forward': moved[0], 'side': moved[1]}
        elif travel > STRIP * height and (verb in models.STRIDED or point):     # a sit that moves its hips: no WARN
            warn(f'{a.name} travels {travel:.3f} m (more than {STRIP:g} of the height) but is not stripped: '
                 + (f'it is {verb}, not walk or run (give --clip walk={a.name} if it is a walk)' if point else
                    f'its last frame is {before["deg"]:g} degrees off its first, more than {OPEN_LOOP:g} times its largest '
                    f'step ({before["step_deg"]:g} degrees): not a cycle'))
        after = root_motion(arm, a, body)
        drift = math.hypot(after['forward'], after['side'])
        if stripped and drift > SEAM_M:
            warn(f'{a.name}: {drift:.3f} m of root motion is left after the strip (more than {SEAM_M:g} m)')
        tails = []
        lowest = []
        with playing(arm, a) as ad:
            slot = getattr(getattr(ad, 'action_slot', None), 'identifier', None)
            for f in frames(a):
                sc.frame_set(f)
                lowest.append(round(float(posed(every)[:, 2].min()), 4))
                tails.append([np.array(arm.matrix_world @ getattr(arm.pose.bones[b], ends[b])) for b in feet])
        planted = meshfit.planted_stride(tails, height, cycle) if feet and not stripped else None
        planted = planted if planted and planted >= 0.001 else None              # under 1 mm: it does not travel
        sm = seam(arm, a, body)
        ch = channels(a)
        out[a.name] = {'fps': fps, 'seconds': round(n / fps, 4), 'slot': slot, 'body': body,
                       'loop_point': point, 'cycle_frames': cycle if point else None,
                       'cycle_seconds': round(cycle / fps, 4) if point else None,
                       'root_motion': motion, 'stripped': stripped, 'root_drift': round(drift, 5),
                       'stride': round(travel * cycle / n, 4) if stripped else (round(planted, 4) if planted else None),
                       'stride_by': 'root motion' if stripped else ('planted feet' if planted else None),
                       'seam': sm, 'loops': bool(loop_point(sm)) and sm['m'] <= max(SEAM_M, OPEN_LOOP * sm['step_m']),
                       'over': (not (set(ch['bones']) & ups) and len(ch['bones']) <= len(arm.data.bones) / 3
                                and not any(not fc.data_path.startswith('pose.bones[') and moves(fc) for fc in curves(a))),
                       'lowest': lowest}
    return out, (body, feet, look)


def own_record(A, arm, facts, guess, v):
    """--own's rig record and size: the guesses, the clip table (model.draft_clips: --clip, --stride). Refused with no
    idle, or a walk or run with no stride"""
    body, feet, look = guess
    try:
        clips = models.draft_clips(facts, models.pairs(A.clip, '--clip'), models.pairs(A.stride, '--stride', float))
    except models.ModelError as e:
        raise Refused(str(e))
    if 'idle' not in clips:
        raise Refused(f'no clip for idle in the actions\' names (every character can stand): give --clip idle=<action> '
                      f'(its actions: {", ".join(sorted(facts))})')
    flat = [v for v in models.STRIDED if v in clips and 'stride' not in clips[v]]
    if flat:
        raise Refused(f'{" and ".join(flat)}: no stride measured (no root motion, no planted feet): give '
                      + ' '.join(f'--stride {v}=<m>' for v in flat))
    rig = {'kind': 'own', 'armature': arm.name, 'root': body, **({'feet': feet} if feet else {}),
           **({'look': dict(look, max_yaw=60, max_pitch=35)} if look else {}), 'hold': None, 'clips': clips, 'paid': None}
    return rig, {'length': round(float(np.ptp(v[:, 1])), 4), 'width': round(float(np.ptp(v[:, 0])), 4)}


def floor_lift(root, clips, idle):
    """--own from a paid rigging job's file (or --lift): when the idle clip stands under the floor (meshfit.floor_lift: a
    rig whose clips stand lower than its rest pose, Hyper3D's stock clips, #96), the root (its N) lifted by that much,
    every clip with it, their lowest points too, with a WARN; the lift (m), 0 when none"""
    lift = meshfit.floor_lift(clips[idle]['lowest']) if idle in clips else 0.0
    if not lift:
        return 0.0
    root.matrix_world = Matrix.Translation((0.0, 0.0, lift)) @ root.matrix_world
    bpy.context.view_layer.update()
    for f in clips.values():
        f['lowest'] = [round(z + lift, 4) for z in f['lowest']]
    warn(f'idle ({idle}) stands {lift:.4f} m under the floor: the root is lifted {lift:.4f} m, every clip and the eyes '
         'with it (check/import.json rig.normalise.lift)')
    return lift


def file_fps(path):
    """The frames per second the file's actions are keyed at: a .blend's first scene's (loaded, read and removed with
    all it brought), else this scene's (the glTF and FBX importers key at it)"""
    if os.path.splitext(path)[1].lower() == '.blend':
        before = set(bpy.data.user_map())
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.scenes = list(src.scenes)[:1]
        got = dst.scenes[0] if dst.scenes and dst.scenes[0] is not None else None
        fps = got.render.fps / got.render.fps_base if got else None
        bpy.data.batch_remove([i for i in bpy.data.user_map() if i not in before])   # the scene and all it brought
        if fps:
            return round(fps, 3)
    r = bpy.context.scene.render
    return round(r.fps / r.fps_base, 3)


def build(A, film, src, part, n, height, tag, st, record, prov_from, cat_turn, sha_before, t0):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    had = set(bpy.data.actions)
    new, importer = import_file(src)
    own = getattr(A, 'own', False)
    receipt = receipt_of(src)
    paid = models.paid_from_receipt(receipt) if own and os.path.isfile(receipt) else None
    S = (rigged(A, new, height, st, cat_turn, [a for a in bpy.data.actions if a not in had], file_fps(src) if own else None,
                paid) if A.keep_rig else plain(A, new, height, st, cat_turn))
    if S['rig'] is not None:
        S['rig']['receipt'] = os.path.basename(receipt) if os.path.isfile(receipt) else None
    tris_in, up, turn, merged, budget, passes, p, v = (S[k] for k in ('tris_in', 'up', 'turn', 'merged', 'budget', 'passes', 'p', 'v'))
    merged_open = dict(zip(('boundary_edges', 'edges', 'loose_parts'), S['merged_open']))
    boundary, edges, loose = S['opened']
    filt = st['materials']['texture_filter']
    filtered, packed, missing = S['tex']
    no_body = own or is_creature(A)                                 # no T-pose to measure: neither landmarks nor proportions
    facts, rec, check, why = (fit(p, height, st, S['rig'] is not None) if not no_body else
                              ({'landmarks': None, 'arm_angle_deg': None, 'head_to_height': None}, None, 'n/a',
                               None if own else CREATURE_WHY))
    record.update(version=n, proportions=rec, checks=dict(record['checks'], proportions=check))
    if own:
        record.update(rig=dict(S['own'][0], paid=paid), size=S['own'][1])
    blend = os.path.join(part, f'{A.cid}-model-v{n}.blend')
    bpy.data.libraries.write(blend, S['saved'], fake_user=True)
    if S['rig'] is not None:
        for o in S['saved']:
            if getattr(o, 'type', None) == 'ARMATURE':
                o.data.pose_position = 'REST'                   # the turntable shows the rig at rest
    spin = S['spin'] if S['rig'] is None else pivot(S['spin'])
    views = turntable(spin, os.path.join(part, 'turntable.png'), height, v)
    for name, share in views.items():
        if share < 0.01:
            warn(f'the turntable\'s {name} view is empty')
    if own:
        S['rig']['clips_sheet'] = clip_sheet(spin, S['arm'], S['every'], S['clips'], os.path.join(part, 'clips.png'), height)
    sha_after = models.file_sum(src)
    if sha_after != sha_before:
        raise Refused(f'source/{os.path.basename(src)} changed while it was imported')
    write_json(os.path.join(part, 'model.json'), record)
    info = {'cid': A.cid, 'version': n, 'source': {'name': os.path.basename(src), 'sha256_before': sha_before, 'sha256_after': sha_after},
            'importer': importer, 'provenance_from': prov_from, 'style': record['style'], 'up': up, 'turn': turn,
            'triangles_in': tris_in, 'triangles_out': S['tris_out'], 'budget': budget, 'decimate_passes': passes,
            'vertices_merged': merged, 'merge_distance_m': MERGE_M,
            'height': height, 'height_from': '--height' if A.height else f'film.json cast {tag}',
            'box': {'min': [round(float(x), 5) for x in v.min(0)], 'max': [round(float(x), 5) for x in v.max(0)]},
            'toe_offset_y': None if no_body else round(meshfit.toes(p, 1), 5), **facts,
            'proportions': {'check': check, 'why': why},
            'boundary_edges': boundary, 'edges': edges, 'loose_parts': loose, 'open': boundary > OPEN * edges,
            'after_merge': merged_open,
            'texture_filter': filt, 'textures_filtered': filtered, 'images_packed': packed, 'images_missing': missing,
            'turntable': {'views': views}, 'shape_keys': S['shape_keys'], 'shape_keys_at': dict(KEYS_AT), 'rig': S['rig'],
            'warnings': list(WARNINGS), 'seconds': round(time.time() - t0, 1)}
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
    if S['rig'] is not None:
        rig = S['rig']
        acts = {a: {k: x for k, x in f.items() if k != 'lowest'} for a, f in rig['actions'].items()}   # (a number a frame)
        print(f'IMPORT rig {json.dumps(dict(root=rig["root"], armature=rig["armature"], bones=len(rig["bones"]), meshes=rig["meshes"], riders=rig["riders"], actions=acts, normalise={k: rig["normalise"][k] for k in ("scale", "turn_z", "up_x", "offset", "metres_per_unit")}), ensure_ascii=False)}')
    if own:
        print(f'IMPORT own {json.dumps({k: x for k, x in record["rig"].items() if k != "clips"}, ensure_ascii=False)} size {json.dumps(record["size"])}')
        for verb, c in record['rig']['clips'].items():
            print(f'IMPORT clip {models.clip_line(verb, c)}')
    print(f'IMPORT folder {os.path.relpath(final, film)}')
    if problems:
        raise Refused('the written model.json has problems: ' + '; '.join(problems))
    print(f'IMPORT {A.cid} v{n} ' + ('ok' if check in ('pass', 'n/a') else f'fail {why}'))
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
