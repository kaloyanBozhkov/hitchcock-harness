"""A model version rigged to the kit's skeleton: path A, rigid parts (#11), path B, automatic weights (#12), and path D,
Meshy's weights through fal (#34); or path C, the model's own humanoid rig kept and mapped onto the kit by its bone map
(#13). A Blender script, run through the slot wrapper (from the sandbox through the Mac's runner: python3
scripts/blender-runner/submit.py blender --script studio/tools/blender/rig.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/rig.py -- --film <film> --cid C01 [--version N] [--path A|B|C|D]
        [--bends <figure-check.json>] [--skinning lbs|dqs] [--preview] [--export | --rigged <file in model/source/>] [--map <id>] [--trail <name>=<bone>,...] [--rest <name>=<turn>:<lift>,...]
    .venv/bin/python tools/previz/blender_run.py tools/blender/rig.py -- --film <film> --cid C01 --version N --extents
--extents: a rigged version (any path) measured once: each kit bone's thickness on its mesh in the kit's rest pose
(meshfit.bone_extents, over the vertices with more than half their weight on it; face.py's meshes, hh_face, left out)
written to v<N>/check/extents.json, the
only file it writes (the version is not re-rigged, model.json is untouched). The kit's moves read it (kit/cast.py: the
lap's hands on the thighs' top), in the grey previz and the beauty pass alike. Paths A, B and D: the mesh at rest, by its
kit-bone groups. Path C (external_skin(); #105): the author's mesh posed at check/rig.json's rest_correction, each of its
deform bones' weights added to the kit bone it rides in a scene (kit/cast.py kit_of(): a finger the hand's, a twist bone its
limb's, hair the head's, a skirt bone the hips'; a bone that rides none stays with the figure, the hips'), a mesh
parented to a bone that bone's; a vertex shared so that no kit bone has more than half of it is no bone's, as on the
other paths (how many is printed). Refused for an own rig or an unrigged version, for a path C rig whose posed joints do
not stand at the record's (bonemap.misposed()), and for one that has the file already (a version is measured once).
Prints RIG <CID> v<N> extents <file>.
--version: the newest by default. --path: C for a version that kept its rig (import_model.py --keep-rig), else the
style's rig.default (the film's frozen style, else the model's; never D).
Paths B and D: --bends, a grey control's figure_check.py run at the path's proportions and height (figure_check.py
--proportions v<N>/path-b/proportions.json, path D's v<N>/meshy/proportions.json, --height <h>), whose "bends" are the
kit's; without it, the path's first run writes that file and names the control (exit 0); --skinning, the Armature
modifier's linear blend (lbs, the default) or preserve volume (dqs, dual quaternions), recorded as rig.skinning and used
by the beauty pass's bind(); --preview (paths B and D, with --bends, a film under studio/scratch.nosync/ only): the rig bound even past a limit and written only to
v<N>/preview/ (preview(): its .blend, rig.json and preview.json marked "preview": "failed gates"), never to model.json,
the version's .blend or check/, for figure_check.py --preview to look at; no film can cast or bind it.
A model's own shape keys (face.py's shape-key route, #89) are kept by paths A and B (checked on the Mac; path D shares
B's weight transfer and turn but has not been run with keys): the turn to rest deforms each key with the mesh
(import_model.apply), the proxy's copy drops its keys before the remesh, path D's --export leaves them out of the GLB
Meshy rigs (it rigs the shape), and check/rig.json's shape_keys gives each key's farthest move before and after
(shape_keys_dir its mean move, turned with its part); a path that drops a key, or flattens one, is refused ("the rig
(path B) dropped the shape keys ...").
Refused, one line each: a version already rigged (re-import for a new version: the T-pose mesh is gone once it is
rigged); checks.proportions not pass (the import's reason, and the fallbacks; the open-mesh line when the import found
it open; path C does not need it); a version that kept its rig on a kit path (path C rigs it), and one that kept none
on path C (re-import with --keep-rig); landmarks rebuilt from the mesh more than 1 mm from check/import.json's (the
version changed since its import).
Path A, in this order:
  1. the landmarks as the import measured them (meshfit.landmarks and bands), the head base moved down under the whole
     head box (meshfit.snap_head: all of it rides the head) and the shoulder joint moved out by the arm's half
     thickness (meshfit.clearance: a rigid arm hung about it clears the torso);
  2. cut(): each loose piece goes whole to its majority zone, or is bisected along the zones' planes (each face across
     a cut by the cut meshfit.face_zones names) when 20 % or more of its faces are in other zones; the edges on every
     seam split, so each face is one bone's; both sides of each seam capped, one cap per plane (the caps that meet at a
     corner share its edge); every vertex 1.0 in its bone's group, and each seam vertex's rig_seam attribute the bone
     across the seam + 1 (the tear measures find the seams by it);
  3. the joints on the seams (meshfit.seam_joints: a rigid part turns about the middle of its seam, so the seam stays
     shut), the arms turned to hang as the kit's (body.hang_arms: the shoulder and the lengths kept) and the proportions
     rewritten from them (body.from_rest_bones; source landmarks, fit "rig A shoulder clearance, joints on seams v1",
     the torso's measured half breadths, thigh_r the thigh part's back behind the hip joint: seated, it is under it);
     to_kit_rest() turns the mesh's arms from the T-pose onto them about their joints;
  4. joint_test(): each elbow and knee bent 90 degrees the way the kit's IK bends them, each shoulder raised 90 degrees
     forward, the neck turned 60 degrees; the tear metrics on each (tear(); meshfit.LIMITS), and the static ones, with
     shoulder_ball: a chest or a belly cut off with the arm, and the line it must stay inside (path A's alone). The
     hips' and knees' seam gaps and the knees' depth are reported apart, not limits (meshfit.AT_BEND: on the leg line
     their seams part at a bend, capped, by design);
  5. contract(), #14's bind contract (kit/cast.py) on the objects save() writes: an identity transform, the top within
     0.02 m of the height, every vertex in exactly one kit-bone group at 1.0 and no other group, the mesh alone, the
     turned rig's rest bones within 1 mm of the record. A broken contract is refused, nothing written;
  6. save(): the images packed, the mesh alone written over <CID>-model-v<N>.blend, model.json with rig {kind:
     rigid_parts}, the new proportions and checks.weights (pass when every limit holds, the hip joint is within 2 cm
     of the landmarks' leg line and each rest leg leans and bends 15 degrees or less; else fail), checked by model.py,
     and check/rig.json (the facts, each joint's seam gap at rest, the static metrics and the joint test, each with
     its limit).
Path B, in this order, on the T-pose mesh:
  0. the proportions (b_record()): the import's landmarks with the shoulder joint at the arm's root, moved out by the
     arm's half thickness as path A moves it (meshfit.clearance; fit "rig B shoulder clearance v1"), so a swung arm
     turns about the arm and not the armpit. Without --bends they are written to v<N>/path-b/proportions.json, with the
     grey control to make from them, and that is all;
  1. welded: vertex pairs one point at rest (meshfit.coincident) merged as the import merges (a user .blend that skipped
     it), the pairs before and after counted;
  2. the weights: the record's bones laid out in the T-pose, the arms along the mesh's arm line (meshfit.tpose_angle),
     and Blender's bone heat on the mesh. A try fails when a vertex has no weight, a kit bone has no vertex at 0.5 or
     more (weak_bones), or a face's corners share no bone (disjoint_faces); then the proxy: a voxel remesh of a copy
     (its largest dimension / 90), heat weights on it, a Data Transfer to the mesh (nearest face, interpolated; groups by
     name), and, while it still fails, once more at / 60. The try with the fewest faults is kept, heat on a tie;
     check/rig.json says which (heat, proxy/90 or proxy/60) and weak_bones_after, the cleaned weights' (a static gate);
  3. cleaned (meshfit.clean): the head clamp (a hand left alone when nearer its arm's bones than the head bone), the leg
     clamp, coincident vertices tied, 6 influences, the zero-weight fill;
  4. to_kit_rest() turns the arms to the record's rest pose with those weights and the skinning; the groups are kept;
  5. the joint test at the kit's bends (kit_tests(): --bends' sit and kneel knee and hip, walk knee, hip and shoulder,
     reach and hands elbow, on both sides, the way the kit bends it), with joint_stretch_p99 and joint_collapse at each
     (meshfit.LIMITS auto_weights: joint_collapse at least 0.70 of meshfit.collapse_ceiling at that bend and skinning;
     the p99 stretch of the lower body's edges is reported at the sit and kneel bends, _seated, and the walk's hip
     bends, _swing: meshfit.APART);
  6. the contract (every vertex's weights add up to 1, at most 6 bones) and save(): the mesh, model.json with rig
     {kind: auto_weights, skinning}, step 0's proportions and checks.weights pass. Past a limit nothing is rigged: rig stays null and the .blend the
     unrigged import (so the beauty pass's bind() refuses it); model.json gets checks.weights fail and check/rig.json
     the facts.
Prints the facts, then RIG <CID> v<N> ok, or RIG <CID> v<N> fail <why> (both exit 0: written; path B's fail exits 1, each
measure past its limit with its value, then NEXT, and OPEN for an open mesh); RIG <CID> refused: <why> (exit 1; also on
an error), or no such film, model or version (exit 2). figure_check.py measures a bound character with tear(), from here.
Path B's fail adds path D's three commands for the version (--export, rig_meshy.py quote, then run and --rigged).
Path D (the paid fallback for a humanoid path B refuses; tools/blender/rig_meshy.py is its fal step and its bone map):
  --export: the T-pose mesh written as v<N>/meshy/<CID>-v<N>-rig-in.glb (glTF binary facing +Z, the kit's -Y; its
    textures in the file; refused over Meshy's 380k triangles), after the same refusals and the landmarks' check;
  --rigged <CID>-meshy-rig-v<N>.glb (in model/source/, its fal receipt beside it): steps 1 to 3, then without --bends
    the new proportions written to v<N>/meshy/proportions.json and the grey control to make from them named (exit 0,
    nothing else written); with --bends (that control's figure-check.json) every step:
  1. Meshy's file imported, its armature at rest; refused, naming the kit bones left unmapped, when its bones are not
     bonemaps/meshy.json's family; its meshes' groups merged onto the kit's 16 bones by the map (fingers on the hand);
  2. its box fitted to the version's (one scale: Meshy works in centimetres at the height asked), and its weights
     copied onto the version's own mesh by a Data Transfer (each vertex from the nearest face, interpolated; groups by
     name). Refused, "Meshy changed the mesh", when the version's vertices lie more than 5 mm (p99) from its surface;
  3. Meshy's joints mapped to kit bones (each head a named joint, a chain's end tail a joint or the bone's extent; the
     head's tail straight up to the mesh's top), symmetrised past 1 cm (body.check), and the proportions made from
     them as path A makes its own (rest_record(): body.from_rest_bones, source rig, fit "rig D Meshy's joints v1", the
     arms hung as the kit's, the torso's measured half breadths, thigh_r the back of Meshy's thighs behind its hip
     joint; #72). Each head's distance from the landmarks' joints (the import's record, its arms on the mesh's arm
     line) is reported as joints_from_landmarks_m, both sets of heads in meshy; the raw weights' faults (weights.raw);
  4. path B's steps 3 to 6 about Meshy's joints: the cleanup, the turn to the new proportions' rest pose, the joint
     test at --bends, the contract and the save, with meshfit.LIMITS auto_weights. A pass writes the new
     proportions and rig {kind auto_weights, skinning, map meshy, paid {service, endpoint,
     job_id, cost}} and check/rig.json with path D, meshy {file, sha256, job_id, rig_task_id, the armature, joints,
     landmark_joints}, transfer {p99_m, max_m}, joints_from_landmarks_m and weights.raw. It prints RIG <CID> v<N> ok
     (meshy); a fail is written as path B's (rig null, the .blend untouched), with NEXT a rig of your own (path C, #13).
Path C (a version import_model.py --keep-rig made: its armature, the meshes it deforms, their shape keys and actions;
the author's rest pose and weights are never applied or rewritten), in this order:
  1. the family: bonemap.detect over every bonemaps/*.json (each map's strip first; a .vrm's names through its own
     humanoid table, refused without one), or --map's. A rig no map fits is refused: "the rig is no family the kit
     knows (closest: <id>: kit bones ... unmapped (no ...)); add a bone map (bonemaps/<id>.json), or keep it as its own
     rig: import the file again with --own (#76: animals, creatures, own clips)"; the bones the map leaves out are kept, riding their parents, but
     (bonemap.helpers) a .vrm's aim bone (its VRMC_node_constraint, which the importer drops: VRoid's J_Aim_) joins its
     source's parent's kit bone and a bone riding none but by the map's counterpart (Rigify's ORG- to DEF-: the fingers
     and the face) joins that one; a .vrm's roll bones (J_Roll_) keep riding their parents; a weighted deform bone
     riding no bone of the map is a WARN;
  2. the meshes at rest in the world (import_model.rest_copy, a copy measured and thrown away): the landmarks against
     check/import.json's; each vertex's kit bone by the map's groups (a bone left out rides its nearest mapped parent);
  3. the rig's joints read by the map (bonemap.kit_joints) and the kit's rest pose made from them: the arms hung as the
     kit's (body.hang_arms), the legs straight down (bonemap.hang_legs); the proportions from that pose as path D makes
     its own (rest_record(): source rig, fit "rig C bone map v1", the head upright to the height, the pairs mirrored
     past 1 cm for the kit's record, a WARN naming them: the rig is left as it is); body.check refuses bad ones.
     Refused first when the rig's left is not on +x (bonemap.sides: "the rig's left is on -x: it faces +Y; re-import
     with --turn 180"), and when a pair is more than 0.03 of the height from mirrored (a joint mapped to the wrong bone);
  4. the rest correction (rest_correction()): the pose that turns the rig's rest pose into the kit's, each driven bone's
     (bonemap.drive) as a quaternion with its degrees, and each loose bone's (bonemap.loose: the hips' top, a Rigify DEF
     bone hung from an ORG one, a helper) turned with its kit bone; the rig still meanwhile (its pose cleared, its
     action, NLA, constraints and drivers off); the posed joints within 1 mm of the kit's (the contract); the pose
     cleared after;
  5. the joint test, reported and never gated (#13 Q2: the weights are the author's): the copy weighted to the kit's
     bones by the map, turned to the kit's rest pose and bent as path A bends (TESTS), each measure beside path B's
     limit (past_path_b_limits);
  6. the contract (c_contract(): the <CID>-root Empty at the top holding the import's N, the armature under it at its
     own matrix, each mesh it deforms its child at an identity transform, a mesh parented to it kept so, feet on z 0
     and the top at the height, every deformed vertex weighted to a deform bone, the rest correction) and the save: the
     armature renamed <CID>-rig and written with the root, its meshes and actions over the version's .blend, model.json
     with rig {kind: external, map, armature, skinning (dqs when the Armature modifier preserves volume, else lbs; no
     --skinning), paid (the rigging job's receipt, Meshy's)}, the new proportions and checks.weights pass
     (checks.proportions stays the import's landmark check, which path C does not need; where the import found no T-pose, the rig's own joints are
     judged in its place, meshfit.rig_check()); check/rig.json with path C, the source file and its sha256, family, bones_unmapped, joints (the rig's, at
     its rest), rest_correction, mirrored_m, the joint test and its static measures. It prints RIG <CID> v<N> ok
     (external, <map>). The beauty pass binds and bakes it (kit/cast.py swap_rig, retarget, bake_all; #13b)."""
import contextlib, json, math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SCRATCH = os.path.join(os.path.dirname(TOOLS), 'scratch.nosync')   # --preview: only in a scratch film under here
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(TOOLS, 'previz'))
import bmesh, bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import bonemap, meshfit, model as models, rig_meshy
from import_model import (MERGE_M, NoSuch, Refused, _active, apply, drop, key_moves, key_shifts, keys_kept, merge, points,
                          rest_copy, verts, write_json)
from kit import body, cast as kcast

KIND = {'A': 'rigid_parts', 'B': 'auto_weights', 'C': 'external', 'D': 'auto_weights'}
NEXT = ('Next: path D, Meshy rigging through fal (#34; paid, a quote card first), or a rig of your own (path C, #13: '
        'import the rigged file with --keep-rig, then --path C).')
NEXT_D = 'Next: a rig of your own (path C, #13: import the rigged file with --keep-rig, then --path C).'
MESHY_TRIS = 380000             # path D: the most triangles Meshy rigs
TRANSFER = 0.005                # path D: the version's vertices this close (m, p99) to Meshy's surface: the same mesh
RECORD = {'B': os.path.join('path-b', 'proportions.json'),   # path B: the record with its shoulder clearance, for its control
          'D': os.path.join('meshy', 'proportions.json')}    # path D: the record from Meshy's joints, for its control
CONTROL = {'B': 'b', 'D': 'meshy'}                           # the control's name, <this>-<CID>-v<N>
PREVIEW = 'preview'                                          # --preview: v<N>/preview/, a scratch copy no film can cast
OPEN = 'open mesh: remake with Tripo or Meshy'
FIT_A = 'rig A shoulder clearance, joints on seams v1'
FIT_B = 'rig B shoulder clearance v1'
FIT_D = 'rig D Meshy\'s joints v1'
FIT_C = 'rig C bone map v1'
SKINNING = ('lbs', 'dqs')       # path B: the Armature modifier's linear blend, or preserve volume (dual quaternions)
SAME = 0.001                    # landmarks and rest bones: this close (m) is the same
TOP = 0.02                      # the mesh's top within this of the height (#14's contract)
ARM = ('uarm.', 'farm.', 'hand.')
LEG = ('thigh.', 'shin.', 'foot.')
TURNED = tuple(n + s for s, _ in body.SIDES for n in ARM + LEG)     # path C: the chains its rest correction turns
FORWARD, BACK, UP = (0.0, -1.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
TESTS = (('elbow.L', 'farm.L', FORWARD, 90), ('elbow.R', 'farm.R', FORWARD, 90),    # (name, bone, towards, degrees)
         ('knee.L', 'shin.L', BACK, 90), ('knee.R', 'shin.R', BACK, 90),
         ('shoulder.L', 'uarm.L', FORWARD, 90), ('shoulder.R', 'uarm.R', FORWARD, 90), ('neck', 'neck', UP, 60))
# a kit bend (figure_check.py's bends): its bone, and the way the kit turns it
BENT = {'knee': ('shin.', BACK), 'hip': ('thigh.', FORWARD), 'elbow': ('farm.', FORWARD), 'shoulder': ('uarm.', FORWARD)}


def argv():
    import argparse
    ap = argparse.ArgumentParser(prog='rig.py', description=__doc__.split('\n')[0])
    ap.add_argument('--film', required=True)
    ap.add_argument('--cid', required=True)
    ap.add_argument('--version', type=int, help='the version to rig (the newest by default)')
    ap.add_argument('--path', type=str.upper, choices=('A', 'B', 'C', 'D'), help='A rigid parts, B auto weights, C the '
                    'model\'s own rig by its bone map, D Meshy\'s weights (paid, through rig_meshy.py); the style\'s '
                    'rig.default by default (C for a version that kept its rig)')
    ap.add_argument('--map', help='path C: the bone map to use (bonemaps/<id>.json), else the family found from the bone names')
    ap.add_argument('--trail', action='append', metavar='<name>=<bone>,...', help='path C: an ear or a tail whose bones are called something else (ear.L=Lug1,Lug2), '
                    '"<name>=" for one found by name that is none, or none for none at all')
    ap.add_argument('--rest', action='append', metavar='<name>=<turn>:<lift>,...', help='path C: how a tail or an ear the rig has is held, in degrees to '
                    'the character\'s left and up, one pair a bone from its root on (tail=-30:-10,-25:0,-15:10); as in the file without it')
    ap.add_argument('--bends', help='paths B and D: a grey control\'s figure-check.json at these proportions (the kit\'s bends)')
    ap.add_argument('--skinning', choices=SKINNING, help='paths B and D: linear (lbs, the default) or preserve volume (dqs); '
                    'path C takes the file\'s')
    ap.add_argument('--preview', action='store_true', help='paths B and D: the rig bound even past a limit, written only to '
                    'v<N>/preview/ (never model.json or the version\'s .blend), for figure_check.py --preview to look at')
    ap.add_argument('--export', action='store_true', help='path D: write the T-pose mesh Meshy rigs (v<N>/meshy/)')
    ap.add_argument('--rigged', help='path D: Meshy\'s rigged file in model/source/ (rig_meshy.py run downloads it)')
    ap.add_argument('--extents', action='store_true', help='a rigged version\'s bone extents (any path) from its mesh in the kit\'s rest pose, written once '
                    'to v<N>/check/extents.json (the kit\'s moves read them)')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


# ---------------------------------------------------------------- the version and its path
def version(film, cid, n):
    """(n, model.json path, record): the version asked, or the newest"""
    d = models.model_dir(film, cid)
    if not d:
        raise NoSuch(f'no single cast folder for {cid} (cast/{cid}-<name>/) in the film')
    have = models.versions(d)
    if not have:
        raise NoSuch(f'{cid} has no model version (import one: tools/blender/import_model.py)')
    n = n or have[-1]
    if n not in have:
        raise NoSuch(f'{cid} has no v{n} (it has {", ".join(f"v{k}" for k in have)})')
    f = models.version_file(film, cid, n)
    return n, f, models.load(f)


def rig_path(film, rec, given, folder):
    """The rig kind: --path, else external for a version that kept its rig (import_model.py --keep-rig), else the
    style's rig.default (the film's frozen style, else the model's own)"""
    if given:
        return KIND[given]
    if imported(folder).get('rig'):
        return 'external'
    try:
        try:
            st = models.styles.load(None, film)
        except models.styles.NoStyle:
            st = models.styles.load(rec['style']['id'])
    except (models.styles.NoStyle, models.styles.StyleError) as e:
        raise Refused(f'no style to take rig.default from (give --path): {e}')
    return st['rig']['default']


def imported(folder):
    """check/import.json, or {} when it cannot be read"""
    try:
        with open(os.path.join(folder, 'check', 'import.json'), encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def refusal(rec, kind, folder):
    """Why this version cannot be rigged this way, or None: model.rig_refusal's, the proportions' with the import's
    reason and the fallbacks; path C: rigged already, or no rig kept at the import (its proportions are not needed: the
    rig's own joints make them)"""
    if kind == 'external':
        if rec.get('rig') is not None:
            return models.rig_refusal(rec)
        if not imported(folder).get('rig'):
            return (f'v{rec["version"]} kept no rig at its import: re-import the rigged file with --keep-rig '
                    '(tools/blender/import_model.py), then rig that version')
        return None
    if rec.get('rig') is None and imported(folder).get('rig'):
        return (f'v{rec["version"]} kept its own rig (import_model.py --keep-rig): rig it with --path C, or re-import the file '
                'without --keep-rig for the kit\'s paths')
    why = models.rig_refusal(rec)
    if why and rec.get('rig') is None:
        imp = imported(folder)
        said = imp['proportions'].get('why') if isinstance(imp.get('proportions'), dict) else None
        fallback = 'use path D (#34) or a rig of your own (path C, #13)'
        return (f'{why}: {said or "no reason in check/import.json"}'
                + ('' if said and 'path D' in said else '; the rig paths need a measured T-pose: ' + fallback)
                + ('; ' + OPEN if imp.get('open') else ''))
    return why


def same_landmarks(L, folder):
    """The landmark furthest from check/import.json's, as (key, metres); refused past SAME"""
    with open(os.path.join(folder, 'check', 'import.json'), encoding='utf-8') as fh:
        was = json.load(fh)['landmarks']
    far = max(((k, abs(float(L[k]) - float(v))) for k, v in was.items()
               if isinstance(v, (int, float)) and not isinstance(v, bool) and k in L), key=lambda kv: kv[1])
    if far[1] > SAME:
        raise Refused(f'the mesh changed since its import: landmark {far[0]} is {far[1] * 1000:.1f} mm from '
                      'check/import.json\'s; re-import for a new version')
    return far


# ---------------------------------------------------------------- the mesh as arrays, the armatures
def faces_of(me):
    """(start, verts): face f's corners are verts[start[f]:start[f + 1]]"""
    start = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get('loop_start', start)
    loops = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get('vertex_index', loops)
    return np.r_[start, len(loops)], loops


def edges_of(me):
    e = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get('vertices', e)
    return e.reshape(-1, 2)


def weights(mesh):
    """(n, 16): each vertex's weight in each kit bone's group, by meshfit.ZONES"""
    col = {g.index: meshfit.ZONES.index(g.name) for g in mesh.vertex_groups if g.name in meshfit.ZONES}
    W = np.zeros((len(mesh.data.vertices), len(meshfit.ZONES)))
    for v in mesh.data.vertices:
        for g in v.groups:
            if g.group in col:
                W[v.index, col[g.group]] = g.weight
    return W


def seams(me):
    """Each vertex's rig_seam (0 when the mesh has none)"""
    a = me.attributes.get('rig_seam')
    out = np.zeros(len(me.vertices), dtype=np.int64)
    if a is not None and a.domain == 'POINT':
        a.data.foreach_get('value', out)
    return out


def posed_verts(mesh):
    """The evaluated (deformed) vertices, in the mesh's own coordinates"""
    dg = bpy.context.evaluated_depsgraph_get()
    e = mesh.evaluated_get(dg)
    me = e.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    e.to_mesh_clear()
    return co.reshape(-1, 3)


def armature(name, bones):
    """An armature at the origin with the kit's bones {bone: (head, tail)} (its parents, roll 0)"""
    ad = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, ad)
    bpy.context.collection.objects.link(arm)
    _active(arm)
    bpy.ops.object.mode_set(mode='EDIT')
    for b, (_, _, parent) in body.BONES.items():
        e = ad.edit_bones.new(b)
        e.head, e.tail = bones[b]
        e.roll = 0
        if parent:
            e.parent = ad.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    return arm


def deform(mesh, arm, skinning='lbs'):
    md = mesh.modifiers.new('Armature', 'ARMATURE')
    md.object = arm
    md.use_deform_preserve_volume = skinning == 'dqs'
    return md


def tpose_bones(rec, tilt=0.0):
    """The record's bones, each arm laid out straight along x from its shoulder (each bone's length kept): the T-pose
    joints body.from_landmarks places before it turns the arms; with tilt, the arms that many degrees below horizontal
    (path B: along the mesh's arm line)"""
    b = {n: (tuple(h), tuple(t)) for n, (h, t) in rec['bones'].items()}
    c, d = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    for s, x in body.SIDES:
        p = b['uarm.' + s][0]
        for n in ARM:
            k = math.dist(*rec['bones'][n + s])
            q = (p[0] + x * c * k, p[1], p[2] - d * k)
            b[n + s], p = (p, q), q
    return b


def turn_bone(arm, name, M):
    """The pose bone (its children with it) moved by M (4x4, armature space) about nothing else"""
    pb = arm.pose.bones[name]
    pb.matrix = M @ pb.matrix
    bpy.context.view_layer.update()


def about(point, axis, deg):
    """The turn by deg about axis through point, as a 4x4"""
    p = Vector(point)
    return Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis)) @ Matrix.Translation(-p)


def bones_off(arm, rec):
    """The farthest a pose bone's head or tail is from the record's (m)"""
    far = 0.0
    for n, (h, t) in rec['bones'].items():
        pb = arm.pose.bones[n]
        far = max(far, (arm.matrix_world @ pb.head - Vector(h)).length, (arm.matrix_world @ pb.tail - Vector(t)).length)
    return far


# ---------------------------------------------------------------- path A: the cut
def _arrays(bm):
    bm.verts.index_update()
    v = np.array([x.co[:] for x in bm.verts])
    k = np.array([len(f.verts) for f in bm.faces])
    verts = np.array([x.index for f in bm.faces for x in f.verts], dtype=np.int64)
    return v, np.r_[0, np.cumsum(k)], verts


def _chain_ends(edges):
    """The vertices at the ends of open chains of these edges (on one edge of them)"""
    n = {}
    for e in edges:
        for x in e.verts:
            n[x] = n.get(x, 0) + 1
    return {x for x, k in n.items() if k == 1}


def cut(mesh, L):
    """Path A's cut of the T-pose mesh (the docstring's step 2); returns its facts"""
    tree = meshfit.zone_tree(L)
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    part, zl = bm.faces.layers.int.new('rig_part'), bm.faces.layers.int.new('rig_zone')
    mark, seam = bm.edges.layers.int.new('rig_cut'), bm.verts.layers.int.new('rig_seam')
    bm.verts.index_update()
    lab = meshfit.part_labels(len(bm.verts), np.array([[e.verts[0].index, e.verts[1].index] for e in bm.edges]).reshape(-1, 2))
    for f in bm.faces:
        f[part] = int(lab[f.verts[0].index])
    v, start, vs = _arrays(bm)
    whole = meshfit.loose_zones(meshfit.rigid_zones(meshfit.faces(v, start, vs)[0], L, tree), [f[part] for f in bm.faces])
    passes, planes = 0, set()
    for passes in range(1, 9):
        v, start, vs = _arrays(bm)
        fz, axis, at = meshfit.face_zones(v, start, vs, L, tree)
        fs = list(bm.faces)
        groups = {}
        for i in np.nonzero(fz < 0)[0]:
            if whole[fs[i][part]] < 0:
                groups.setdefault((int(axis[i]), float(at[i])), []).append(fs[i])
        if not groups:
            break
        for (ax, a), group in groups.items():
            co, no = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
            co[ax], no[ax] = a, 1.0
            geom = set(group) | {e for f in group for e in f.edges} | {x for f in group for x in f.verts}
            bmesh.ops.bisect_plane(bm, geom=list(geom), dist=meshfit.EPS, plane_co=co, plane_no=no)
            planes.add((ax, a))
    v, start, vs = _arrays(bm)
    fz, axis, at = meshfit.face_zones(v, start, vs, L, tree)
    cz = meshfit.rigid_zones(meshfit.faces(v, start, vs)[0], L, tree)
    left = 0                                         # faces still across a cut after the passes: by their middle
    for i, f in enumerate(bm.faces):
        z = whole[f[part]]
        if z < 0:
            z, left = (int(fz[i]), left) if fz[i] >= 0 else (int(cz[i]), left + 1)
        f[zl] = z
    # the seams: every edge between two zones, marked with the pair, then split
    edges = []
    for e in bm.edges:
        zs = sorted({f[zl] for f in e.link_faces})
        if len(zs) > 1:
            e[mark] = 1 + zs[0] * len(meshfit.ZONES) + zs[1]
            edges.append(e)
    bmesh.ops.split_edges(bm, edges=edges)
    lone = [x for x in bm.verts if len({f[zl] for f in x.link_faces}) > 1]     # zones that touch at a corner only
    for x in lone:
        bmesh.utils.vert_separate(x, [])
    # the caps: the open seam edges of each zone, one group per plane (the cut the edge lies on); the chains that end where two planes meet closed
    # along the line they share (their ends there in pairs along y: the line is x and z fixed), then each plane filled
    groups, every = {}, meshfit.cuts(L, tree)
    for e in bm.edges:
        if e[mark] and len(e.link_faces) == 1:
            a, b = divmod(e[mark] - 1, len(meshfit.ZONES))
            z = e.link_faces[0][zl]
            on = [c for c in every if all(abs(x.co[c[0]] - c[1]) < 10 * meshfit.EPS for x in e.verts)]
            axis, at = meshfit.seam_plane(meshfit.ZONES[a], meshfit.ZONES[b], L, tree)
            if on and (axis, at) not in on:          # two zones can meet on more than one cut (an arm above the head's)
                axis, at = on[0]
            groups.setdefault((z, axis, round(at, 7)), []).append(e)
            for x in e.verts:
                x[seam] = (b if z == a else a) + 1
    ends = {k: _chain_ends(es) for k, es in groups.items()}
    uv = bm.loops.layers.uv.active
    caps, unclosed = 0, {}
    for (z, axis, at), es in groups.items():
        mine, extra = ends[(z, axis, at)], set()
        for k, other in ends.items():                # the ends on the line where this plane meets another, in pairs
            on = sorted(other & mine, key=lambda x: x.co.y) if k[0] == z and k[1] != axis else []
            for pair in zip(on[0::2], on[1::2]):
                extra.add(bm.edges.get(pair) or bm.edges.new(pair))
        loose = len(mine - {x for e in extra for x in e.verts})
        if loose:
            unclosed[f'{meshfit.ZONES[z]} {"xz"[axis // 2]}={at:.4f}'] = loose
        near = es[0].link_faces[0]                   # the part's side, before its cap is there
        out = -1.0 if sum(e.link_faces[0].calc_center_median()[axis] - at for e in es) > 0 else 1.0
        no = Vector((1, 0, 0) if axis == 0 else (0, 0, 1))
        made = [f for f in bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=es + list(extra), normal=no)['geom']
                if isinstance(f, bmesh.types.BMFace)]
        for f in made:
            f[zl], f[part], f.material_index, f.smooth = z, near[part], near.material_index, False
            f.normal_update()
            if f.normal[axis] * out < 0:
                f.normal_flip()
            if uv:
                for lp in f.loops:
                    src = next((o for o in lp.vert.link_loops if o.face not in made), None)
                    if src:
                        lp[uv].uv = src[uv].uv
        caps += len(made)
    bm.verts.index_update()
    zone = np.array([x.link_faces[0][zl] if x.link_faces else -1 for x in bm.verts])
    bare = np.nonzero(zone < 0)[0]
    if len(bare):
        zone[bare] = meshfit.rigid_zones(np.array([bm.verts[int(i)].co[:] for i in bare]), L, tree)
    for layer in (part, zl):
        bm.faces.layers.int.remove(layer)
    bm.edges.layers.int.remove(mark)
    n_parts = len(whole)
    bm.to_mesh(mesh.data)
    bm.free()
    mesh.data.update()
    mesh.vertex_groups.clear()
    for k, name in enumerate(meshfit.ZONES):
        idx = np.nonzero(zone == k)[0].tolist()
        g = mesh.vertex_groups.new(name=name)
        if idx:
            g.add(idx, 1.0, 'REPLACE')
    return {'loose_parts': n_parts, 'parts_whole': sum(1 for z in whole.values() if z >= 0),
            'parts_cut': sum(1 for z in whole.values() if z < 0), 'cut_passes': passes, 'planes': len(planes),
            'faces_left_across': left, 'seam_edges': len(edges), 'corners_separated': len(lone), 'cap_faces': caps,
            'open_seam_ends': unclosed, 'vertices': len(zone),
            'zones': {name: int(np.count_nonzero(zone == k)) for k, name in enumerate(meshfit.ZONES)}}


def to_kit_rest(mesh, tpose, rec, skinning='lbs', chains=ARM):
    """The cut T-pose mesh turned to the record's rest pose (the docstring's step 3): an armature in the T-pose, each arm
    bone (each of chains': path C's legs too) turned onto the record's, the pose applied. Returns how far the turned
    rig's bones are from the record's (m)"""
    arm = armature('rig-tpose', tpose)
    md = deform(mesh, arm, skinning)
    for s, _ in body.SIDES:
        for n in chains:
            pb = arm.pose.bones[n + s]
            h, t = (Vector(p) for p in rec['bones'][n + s])
            q = (pb.tail - pb.head).normalized().rotation_difference((t - h).normalized())
            turn_bone(arm, n + s, about(pb.head, q.axis, math.degrees(q.angle)))
    far = bones_off(arm, rec)
    apply(mesh, md)                                  # each shape key turned with it (import_model.apply)
    bpy.data.objects.remove(arm)
    return far


# ---------------------------------------------------------------- the tear measures (rig.py's joint test, figure_check.py)
class Layout(object):
    """A bound mesh's rest arrays, read once: rest, W, zone (its bone), seam, edges, (start, verts)"""
    def __init__(self, mesh):
        me = mesh.data
        self.mesh, self.rest = mesh, verts(mesh)
        self.W = weights(mesh)
        self.zone, self.seam = self.W.argmax(1), seams(me)
        self.edges, (self.start, self.verts) = edges_of(me), faces_of(me)
        self.face_zone = self.zone[self.verts[self.start[:-1]]]

    def static(self, rec, kind):
        """zero_weight, weak_bones and weak_bones_short (how many: the weak bones at least, and under, meshfit.SHORT_BONE
        of the height long), disjoint_faces, head_flaps (the head base and top from the record, metres)"""
        under, above = meshfit.FLAPS[kind]
        hb = rec['bones']['head'][0][2]
        weak, short = meshfit.weak_bones(self.W), meshfit.short_bones(rec['bones'], rec['head_top'])
        return {'zero_weight': meshfit.zero_weight(self.W), 'weak_bones': len([b for b in weak if b not in short]),
                'weak_bones_short': len([b for b in weak if b in short]),
                'disjoint_faces': meshfit.disjoint_faces(self.W, self.start, self.verts),
                'head_flaps': meshfit.head_flaps(self.rest, self.W, hb, rec['head_top'], under, above)}


def _local(mesh, arm):
    """armature space to the mesh's own coordinates, and back (the Armature modifier's frame)"""
    m = mesh.matrix_world.inverted() @ arm.matrix_world
    return m, m.inverted()


def inside(bvh, p):
    """p inside the closed surface bvh holds: an odd number of crossings along at least two of +x, +y and +z (a ray
    through an edge can count twice; the vote outweighs one such ray)"""
    votes = 0
    for d in (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))):
        o, n = p, 0
        for _ in range(64):
            loc = bvh.ray_cast(o, d)[0]
            if loc is None:
                break
            n, o = n + 1, loc + d * 1e-6
        votes += n % 2
    return votes >= 2


def at_bend(got, kind):
    """got with each AT_BEND metric split: <metric> over the other joints, <metric>_at_bend over those (reported)"""
    out = dict(got)
    for k, joints in meshfit.AT_BEND.get(kind, {}).items():
        per = got['joints'].get(k) if isinstance(got['joints'].get(k), dict) else None
        if per is None:
            continue
        out[k] = max((v for j, v in per.items() if j not in joints), default=0.0)
        out[k + '_at_bend'] = max((v for j, v in per.items() if j in joints), default=0.0)
    return out


def stretch99(lay, posed, edges, key, end, rec, kind):
    """{key: the 99th percentile stretch over edges (the kind's SHORT floor)}; for a split end (meshfit.LOCAL: seated,
    swung) key over the edges it leaves gated and key + end over the lower ones (meshfit.lower_edges)"""
    short = meshfit.SHORT.get(kind, meshfit.COINCIDENT)
    p99 = lambda e: meshfit.edge_stretch(lay.rest, posed, e, 99, least=short)
    if end not in meshfit.LOCAL:
        return {key: p99(edges)}
    low = meshfit.lower_edges(edges, lay.zone, lay.rest, rec['bones']['hips'][1][2])
    return {key: p99(edges[~low]), key + end: p99(edges[low])}


def tear(lay, arm, rec, kind='rigid_parts', end=''):
    """The posed tear metrics of lay's mesh as arm poses it now: edge_stretch_max, edge_stretch_p999 and _p99, crack_max,
    head_rigid (the vertices above the head base by the kind's FLAPS share of the head: path B's head clamp),
    seam_detach, penetration_outside_joint and joint_overlap (each joint's in "joints"); the last three None for a mesh
    with no rig_seam attribute (no seams to find the joints' balls and loops by: path B's). end: path B's split of the
    pose (meshfit.APART), '' for none"""
    mesh = lay.mesh
    posed = posed_verts(mesh)
    m, mi = _local(mesh, arm)
    hd = arm.pose.bones['head']
    M = np.array(m @ hd.matrix @ hd.bone.matrix_local.inverted() @ mi)
    pivot = {c: np.array(m @ arm.pose.bones[c].head) for c in meshfit.PARENT}
    rest_pivot = {c: np.array(m @ arm.pose.bones[c].bone.head_local) for c in meshfit.PARENT}
    hb = rec['bones']['head'][0][2]
    short = meshfit.SHORT.get(kind, meshfit.COINCIDENT)
    got = {'edge_stretch_max': meshfit.edge_stretch(lay.rest, posed, lay.edges, least=short),
           'edge_stretch_p999': meshfit.edge_stretch(lay.rest, posed, lay.edges, 99.9, least=short),
           **stretch99(lay, posed, lay.edges, 'edge_stretch_p99', end, rec, kind),
           'crack_max': meshfit.crack_max(lay.rest, posed, lay.W),
           'head_rigid': meshfit.head_rigid(lay.rest, posed, M, hb + meshfit.FLAPS[kind][1] * (rec['head_top'] - hb))}
    if not lay.seam.any():                           # no rig_seam (not cut by path A): no seams to measure by
        return dict(got, seam_detach=None, penetration_outside_joint=None, joint_overlap=None, joints={'note': 'no seams'})
    detach = meshfit.seam_detach(lay.rest, posed, lay.zone, lay.seam)
    balls = meshfit.joint_balls(lay.rest, lay.zone, lay.seam, rest_pivot)
    co = posed.tolist()
    beyond, within = {}, {}
    for child, parent in meshfit.PARENT.items():
        ci, pi = meshfit.ZONES.index(child), meshfit.ZONES.index(parent)
        polys = [lay.verts[lay.start[f]:lay.start[f + 1]].tolist() for f in np.nonzero(lay.face_zone == pi)[0]]
        kids = np.nonzero(lay.zone == ci)[0]
        if not polys or not len(kids):
            continue
        bvh = BVHTree.FromPolygons(co, polys)
        box = posed[np.unique(np.concatenate(polys))]
        lo, hi = box.min(0), box.max(0)
        deep = np.zeros(len(kids))
        for j in np.nonzero(np.all((posed[kids] > lo) & (posed[kids] < hi), axis=1))[0]:
            p = Vector(co[kids[j]])
            if inside(bvh, p):
                deep[j] = bvh.find_nearest(p)[3]
        far = meshfit.past_ball(posed[kids], pivot[child], balls[child])
        beyond[child] = float(deep[far].max()) if far.any() else 0.0
        within[child] = float(deep[~far].max()) if (~far).any() else 0.0
    top = lambda d: max(d.values(), default=0.0)
    return dict(got, seam_detach=top(detach), penetration_outside_joint=top(beyond), joint_overlap=top(within),
                joints={'seam_detach': detach, 'penetration_outside_joint': beyond, 'joint_overlap': within,
                        'seam_radius': balls})


def worst_edges(lay, posed, kind, n=20):
    """The n most stretched edges (longer than the kind's meshfit.SHORT at rest): each one's ratio, rest length (mm),
    rest middle and the bones its two ends ride most"""
    a, r = meshfit.edge_ratios(lay.rest, posed, lay.edges)
    out = []
    for i in np.argsort(-np.where(a > meshfit.SHORT.get(kind, meshfit.COINCIDENT), r, 0))[:n]:
        e = lay.edges[i]
        out.append(dict(ratio=round(float(r[i]), 3), rest_mm=round(float(a[i]) * 1000, 2),
                        at=np.round((lay.rest[e[0]] + lay.rest[e[1]]) / 2, 3).tolist(), bones=[meshfit.ZONES[lay.zone[x]] for x in e]))
    return out


def bend(lay, arm, child, rec, kind, end=''):
    """joint_stretch_p99 (split as stretch99 splits) and joint_collapse at the joint of child (its parent's and its own
    bone) as arm poses it now, over the joint's region (meshfit.joint_region; its vertices counted in joint_region)"""
    parent = meshfit.PARENT[child]
    m, _ = _local(lay.mesh, arm)
    region = meshfit.joint_region(lay.W, parent, child)
    posed = posed_verts(lay.mesh)
    pb = [arm.pose.bones[parent], arm.pose.bones[child]]
    rest = [tuple(np.array(m @ p) for p in (b.bone.head_local, b.bone.tail_local)) for b in pb]
    now = [tuple(np.array(m @ p) for p in (b.head, b.tail)) for b in pb]
    return {**stretch99(lay, posed, meshfit.region_edges(lay.edges, region), 'joint_stretch_p99', end, rec, kind),
            'joint_collapse': meshfit.joint_collapse(lay.rest, posed, region, rest, now),
            'joint_region': int(np.count_nonzero(region))}


def judged(values, kind, limits=None):
    """{metric: {value, limit, ok}} for the metrics LIMITS has, or limits (a None limit: reported, ok; a None value: not
    measured, "no seams", never a pass; a meshfit.AT_LEAST limit is a floor)"""
    out = {}
    for k, lim in (limits or meshfit.LIMITS[kind]).items():
        if k in values and values[k] is None:
            out[k] = {'value': None, 'limit': lim, 'ok': False, 'note': 'no seams'}
        elif k in values:
            v = values[k]
            ok = lim is None or (v >= lim if k in meshfit.AT_LEAST else v <= lim)
            out[k] = {'value': round(v, 6) if isinstance(v, float) else v, 'limit': lim, 'ok': ok}
            if k.endswith('_at_bend'):
                out[k]['note'] = meshfit.AT_BEND_NOTE
            for end, note in meshfit.APART.items():
                if k.endswith(end):
                    out[k]['note'] = note
            if k in meshfit.NOTES:
                out[k]['note'] = meshfit.NOTES[k]
    return out


def split_of(name):
    """A path B joint test's split (meshfit.APART): the sit and the kneel _seated, the walk's hip _swing, else none"""
    return '_seated' if name.startswith(('sit.', 'kneel.')) else '_swing' if name.startswith('walk.hip.') else ''


def kit_tests(bends):
    """Path B's joint test from a control's figure-check.json "bends": each on both sides, (name, bone, towards,
    degrees), bent the way the kit bends that joint; a bend the same as one before it (bone, degrees and split) once.
    Refused, one line, for a bend path B does not know"""
    out, seen = [], set()
    for k, b in sorted(bends.items()):
        joint = k.split('.')[-1]
        if joint not in BENT:
            raise Refused(f'--bends: {k} is not a bend path B knows (its joint is one of {", ".join(sorted(BENT))})')
        bone, towards = BENT[joint]
        deg = round(float(b['deg']), 1)
        if (bone, deg, split_of(k + '.')) in seen:
            continue
        seen.add((bone, deg, split_of(k + '.')))
        out += [(f'{k}.{s}', bone + s, towards, deg) for s in 'LR']
    return tuple(out)


CONTROL_KEYS = ('hip_h', 'leg', 'arm', 'ankle_h', 'thigh_r', 'head_len', 'eyes')   # a control's proportions, checked
SAME_BODY = 1e-3                # body units (1.70 m tall): a control's proportion this close is the version's


def control_bends(path, height, P, made):
    """The "bends" of a grey control's figure-check.json made at this height and the version's proportions P (the record;
    made: the file they are in, path D's v<N>/meshy/proportions.json); Refused when it has none, is the mannequin's, or
    its proportions differ"""
    try:
        with open(path, encoding='utf-8') as fh:
            ctl = json.load(fh)
    except (OSError, ValueError) as e:
        raise Refused(f'--bends: cannot read {path} ({e})')
    if not ctl.get('bends') or ctl.get('figure', '').startswith(('model ', 'glb ')):
        raise Refused(f'--bends: {os.path.basename(path)} is not a grey control\'s run with bends (figure_check.py '
                      '--proportions <model.json> --height <h>)')
    if abs(float(ctl.get('height') or 0) - height) > 0.01:
        raise Refused(f'--bends: the control is {ctl.get("height")} m tall, the model {height} m')
    if not ctl.get('proportions'):
        raise Refused(f'--bends: {os.path.basename(path)} is the mannequin\'s run; make the control with the version\'s '
                      f'proportions (figure_check.py --proportions {made} --height <h>)')
    want = body.from_record(P, height)
    off = [k for k in CONTROL_KEYS if not np.allclose(np.asarray(ctl['proportions'].get(k, np.nan), float),
                                                       np.asarray(want[k], float), atol=SAME_BODY)]
    if off:
        raise Refused(f'--bends: the control\'s proportions are not this version\'s ({", ".join(off)} differ); make it '
                      f'with --proportions {made}')
    return ctl['bends']


def joint_test(mesh, rec, kind, tests=TESTS, skinning='lbs'):
    """The bends (path A's step 4: TESTS; path B's: kit_tests()), each measured, and at each elbow, knee and hip its
    bend(); the mesh bound to an armature from the record for it, unbound after"""
    arm = armature('rig-test', {n: tuple(map(tuple, b)) for n, b in rec['bones'].items()})
    md = deform(mesh, arm, skinning)
    bpy.context.view_layer.update()
    lay = Layout(mesh)
    out = {'rest': judged(at_bend(tear(lay, arm, rec, kind), kind), kind)}
    for name, bone, towards, deg in tests:
        pb = arm.pose.bones[bone]
        d = (pb.tail - pb.head).normalized()
        axis = Vector(towards) if bone == 'neck' else d.cross(Vector(towards)).normalized()
        turn_bone(arm, bone, about(pb.head, axis, deg))
        end = split_of(name) if kind == 'auto_weights' else ''
        got = tear(lay, arm, rec, kind, end)
        if bone.startswith(('farm.', 'shin.', 'thigh.')) or (bone.startswith('uarm.') and kind == 'auto_weights'):
            got.update(bend(lay, arm, bone, rec, kind, end))
            got['joints'] = dict(got['joints'], joint_region=got.pop('joint_region'))
        lim = dict(meshfit.LIMITS[kind])
        if 'joint_collapse' in got and kind == 'auto_weights':   # a share of the skinning's ceiling at this bend
            lim['joint_collapse'] = round(lim['joint_collapse'] * meshfit.collapse_ceiling(deg, skinning), 4)
        if kind == 'auto_weights':                              # the true max is reported: its edges beside it
            got['joints'] = dict(got['joints'], worst_edges=worst_edges(lay, posed_verts(mesh), kind, 5))
        out[name] = dict(judged(at_bend(got, kind), kind, lim), joints=got['joints'])
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
    mesh.modifiers.remove(md)
    bpy.data.objects.remove(arm)
    return out, lay


# ---------------------------------------------------------------- the contract, the save
def contract(mesh, rec, height, saved, far, kind):
    """#14's bind contract (kit/cast.py) for saved, the objects save() writes: one plain line per problem ([] when it
    holds). Each path's own rule too: A every vertex in exactly one kit-bone group, at 1.0; B every vertex's weights
    adding up to 1, on at most meshfit.INFLUENCES bones"""
    out = []
    if not identity(mesh.matrix_world):
        out.append('the mesh is not at an identity transform')
    top = float(verts(mesh)[:, 2].max())
    if abs(top - height) > TOP:
        out.append(f'its top is at {top:.3f} m, not within {TOP} of the height {height:.3f}')
    other = sorted(g.name for g in mesh.vertex_groups if g.name not in meshfit.ZONES)
    if other:
        out.append(f'vertex groups that are not kit bones: {", ".join(other)}')
    W = weights(mesh)
    bare = meshfit.zero_weight(W)
    if bare:
        out.append(f'{bare} vertices in no kit-bone group')
    if kind == 'rigid_parts':
        loose = int(np.count_nonzero(((W > 0).sum(1) != 1) | (np.abs(W.max(1) - 1.0) > 1e-6)) - bare)
        if loose:
            out.append(f'{loose} vertices not in exactly one kit-bone group at 1.0')
    else:
        off = int(np.count_nonzero(np.abs(W.sum(1) - 1.0) > 1e-4) - bare)
        many = int(np.count_nonzero((W > 0).sum(1) > meshfit.INFLUENCES))
        if off:
            out.append(f'{off} vertices whose weights do not add up to 1')
        if many:
            out.append(f'{many} vertices on more than {meshfit.INFLUENCES} bones')
    if any(o.type != 'MESH' for o in saved) or len(saved) != 1:
        out.append(f'the file would hold {", ".join(sorted(o.name for o in saved))}, not the one mesh')
    if far > SAME:
        out.append(f'the turned rig\'s rest bones are {far * 1000:.1f} mm from the record\'s')
    return out


def identity(M):
    """M (4x4) is the identity, within 1e-6"""
    return not any(abs(a - b) > 1e-6 for r, s in zip(M, Matrix.Identity(4)) for a, b in zip(r, s))


def pack_images(info):
    """Every file image packed into the .blend about to be written (a warning for one that cannot be)"""
    for img in bpy.data.images:
        if img.source == 'FILE' and not img.packed_file:
            try:
                img.pack()
            except RuntimeError:
                info['warnings'].append(f'texture image {img.name} could not be packed')


def write_blend(path, saved):
    """saved written to path, through a part file beside it"""
    part = os.path.join(os.path.dirname(path), f'.{os.path.basename(path)[:-6]}.rig-{os.getpid()}.blend')
    bpy.data.libraries.write(part, saved, fake_user=True)
    os.replace(part, path)


def save(saved, folder, cid, n, record, info):
    """The images packed, saved (the mesh alone, as contract() checked) over the version's .blend, model.json (checked
    first) and check/rig.json; with nothing saved (path B failed) the .blend is left as it is"""
    if saved:
        pack_images(info)
    path = os.path.join(folder, 'model.json')
    problems = models.problems(record, path)
    if problems:
        raise Refused('the record would have problems: ' + '; '.join(problems))
    if saved:
        write_blend(os.path.join(folder, f'{cid}-model-v{n}.blend'), saved)
    write_json(path + '.part', record)
    os.replace(path + '.part', path)
    write_json(os.path.join(folder, 'check', 'rig.json'), info)
    problems = models.problems(record, path)
    if problems:
        raise Refused('the written model.json has problems: ' + '; '.join(problems))


def path_a(mesh, height, folder, info):
    """Steps 1 to 3 on the T-pose mesh; returns (the new proportions, the turned rig's distance from them)"""
    p = points(mesh)
    L = meshfit.bands(p, meshfit.landmarks(p))
    info['landmarks_from_import'] = dict(zip(('key', 'm'), same_landmarks(L, folder)))
    L = meshfit.clearance(p, meshfit.snap_head(verts(mesh), *faces_of(mesh.data), L))
    info.update(head_snap=round(L['head_snap'], 5), arm_half=round(L['arm_half'], 5),
                shoulder_x={'line': round(L['torso_x'], 5), 'joint': round(L['shoulder_x'], 5)})
    info['cut'] = cut(mesh, L)
    v, zone, seam = verts(mesh), weights(mesh).argmax(1), seams(mesh.data)
    tpose = meshfit.seam_joints(v, zone, seam, L)
    info['joints_off_seams_m'] = {}
    for c in meshfit.PARENT:                         # mirroring, the midline and the leg's column move a joint off its seam
        m = meshfit.seam_mask(v, zone, seam, c, L)
        if m.any() and not c.startswith('uarm'):
            info['joints_off_seams_m'][c] = round(math.dist(v[m].mean(0), tpose[c][0]), 4)
    hip = tpose['thigh.L'][0]
    info['shape'] = {'hip_off_leg_m': round(math.hypot(hip[0] - L['leg_x'], hip[1] - L['leg_y']), 4),
                     'leg_bend_deg': meshfit.chain_bends(tpose)}
    ball = meshfit.shoulder_ball(meshfit.joint_balls(v, zone, seam, {c: tpose[c][0] for c in meshfit.PARENT}), L['arm_half'])
    info['shoulder_ball'] = {'value': ball, 'cut_off_with_the_arm': {'past_x': round(L['torso_x'], 3),
                             'from_z': round(L['hip'] + meshfit.HIPS * L['H'], 3), 'to_z': round(L['head'], 3)}}
    was = tpose_bones(body.from_landmarks(L, L['H']))
    info['joints_from_landmarks_m'] = {b: round(math.dist(tpose[b][0], was[b][0]), 4) for b in body.BONES}
    new = rest_record(tpose, height, 'landmarks', FIT_A, L, v, zone, 'A')
    return new, to_kit_rest(mesh, tpose, new)


def rest_record(tpose, height, source, fit, L, v, zone, letter):
    """The proportions from a rig's T-pose joints (paths A and D): the arms turned to hang as the kit's (body.hang_arms),
    the torso's measured half breadths, thigh_r the thigh's back behind the hip joint (its vertices by zone: seated, it
    is under it); refused when body.check finds problems"""
    bands = {k: L[k] for k in ('half_width', 'half_depth') if k in L}
    thighs = np.isin(zone, [meshfit.ZONES.index('thigh.' + d) for d in 'LR'])
    if thighs.any():
        bands['thigh_r'] = float(v[thighs, 1].max()) - tpose['thigh.L'][0][1]
    new = dict(body.from_rest_bones(body.hang_arms(tpose), height, source), fit=fit, **{k: round(x, 5) for k, x in bands.items()})
    probs = body.check(new, height)
    if probs:
        raise Refused(f'the path {letter} proportions have problems: ' + '; '.join(probs))
    return new


# ---------------------------------------------------------------- path B: the weights
def unbind(mesh):
    """The mesh off its armature: no Armature modifier, no parent (its place kept)"""
    for md in [md for md in mesh.modifiers if md.type == 'ARMATURE']:
        mesh.modifiers.remove(md)
    mw = mesh.matrix_world.copy()
    mesh.parent = None
    mesh.matrix_world = mw


def heat(mesh, arm):
    """Blender's automatic weights (bone heat) for mesh from arm's bones, a vertex group each; the mesh left unbound"""
    _active(mesh)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    unbind(mesh)


def proxy(mesh, arm, cells):
    """The proxy route: a voxel remesh of a copy of mesh (its largest dimension / cells), heat weights on it, copied to
    mesh by a Data Transfer (each vertex from the nearest face, interpolated; the groups by name). Returns the proxy's
    vertices"""
    p = mesh.copy()
    p.data = mesh.data.copy()
    bpy.context.collection.objects.link(p)
    p.modifiers.clear()
    p.vertex_groups.clear()
    p.shape_key_clear()                              # a remesh is not applied to a mesh with shape keys
    r = p.modifiers.new('voxel', 'REMESH')
    r.mode, r.voxel_size = 'VOXEL', max(p.dimensions) / cells
    apply(p, r)
    heat(p, arm)
    mesh.vertex_groups.clear()
    for g in p.vertex_groups:
        mesh.vertex_groups.new(name=g.name)
    dt = mesh.modifiers.new('weights', 'DATA_TRANSFER')
    dt.object, dt.use_vert_data, dt.data_types_verts = p, True, {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'
    dt.layers_vgroup_select_src, dt.layers_vgroup_select_dst = 'ALL', 'NAME'
    apply(mesh, dt)
    n, me = len(p.data.vertices), p.data
    bpy.data.objects.remove(p)
    bpy.data.meshes.remove(me)
    return n


def failure(mesh):
    """How the weights failed: zero_weight, the kit bones with no vertex at 0.5 or more (weak_bones), disjoint_faces;
    and failed, any of them"""
    W = weights(mesh)
    out = {'zero_weight': meshfit.zero_weight(W), 'weak_bones': [b for k, b in enumerate(meshfit.ZONES) if W[:, k].max() < 0.5],
           'disjoint_faces': meshfit.disjoint_faces(W, *faces_of(mesh.data))}
    return dict(out, failed=bool(out['zero_weight'] or out['weak_bones'] or out['disjoint_faces']))


def set_weights(mesh, W):
    """The mesh's vertex groups made from W (n, 16): one per kit bone, a vertex in those it has weight on"""
    mesh.vertex_groups.clear()
    for k, name in enumerate(meshfit.ZONES):
        g = mesh.vertex_groups.new(name=name)
        for i in np.nonzero(W[:, k])[0]:
            g.add([int(i)], float(W[i, k]), 'REPLACE')


def b_record(mesh, height, folder, info):
    """Path B's proportions: the import's landmarks with the shoulder joint at the arm's root, moved out by the arm's half
    thickness as path A moves it (meshfit.clearance), so a swung arm turns about the arm, not the armpit; refused when
    body.check finds problems. Returns (them, the mesh's points, the landmarks)"""
    p = points(mesh)
    L = meshfit.bands(p, meshfit.landmarks(p))
    info['landmarks_from_import'] = dict(zip(('key', 'm'), same_landmarks(L, folder)))
    L = meshfit.clearance(p, L)
    info.update(arm_half=round(L['arm_half'], 5), shoulder_x={'line': round(L['torso_x'], 5), 'joint': round(L['shoulder_x'], 5)})
    new = body.from_landmarks(L, height, FIT_B)
    probs = body.check(new, height)
    if probs:
        raise Refused('the path B proportions have problems: ' + '; '.join(probs))
    return new, p, L


def path_b(mesh, P, p, L, info, skinning):
    """Steps 1 to 4 of path B on the T-pose mesh, at b_record()'s proportions P; returns the turned rig's distance from
    their rest bones"""
    pairs = len(meshfit.coincident(verts(mesh)))
    info['weld'] = {'pairs': pairs, 'merged': merge(mesh, MERGE_M) if pairs else 0}
    info['weld']['pairs_after'] = len(meshfit.coincident(verts(mesh))) if pairs else 0
    tilt = meshfit.tpose_angle(p, L)
    tpose = tpose_bones(P, tilt)
    arm = armature('rig-heat', tpose)
    heat(mesh, arm)
    tries, Ws = [dict(route='heat', **failure(mesh))], [weights(mesh)]
    for cells in (90, 60):                           # the proxy while a try fails, at / 90 then / 60
        if not tries[-1]['failed']:
            break
        n = proxy(mesh, arm, cells)
        tries.append(dict(route=f'proxy/{cells}', proxy_vertices=n, **failure(mesh)))
        Ws.append(weights(mesh))
    bpy.data.objects.remove(arm)
    faults = lambda t: t['zero_weight'] + len(t['weak_bones']) + t['disjoint_faces']
    best = min(range(len(tries)), key=lambda i: faults(tries[i]))     # the fewest faults; heat first on a tie
    info['weights'] = dict(route=tries[best]['route'], tries=tries, arm_tilt_deg=tilt, **cleaned(mesh, Ws[best], P, tpose))
    return to_kit_rest(mesh, tpose, P, skinning)


def cleaned(mesh, W, P, tpose):
    """Path B's step 3 (paths B and D): W cleaned (meshfit.clean) and made the mesh's groups; its facts, with
    weak_bones_after"""
    W, facts = meshfit.clean(verts(mesh), W, edges_of(mesh.data), P['bones']['head'][0][2], P['head_top'], P['bones']['uarm.L'][0][0],
                             [tpose[n + s] for n in ARM for s, _ in body.SIDES], tpose['head'],
                             P['bones']['hips'][0][2], (P['bones']['hips'][1][2] + P['bones']['uarm.L'][0][2]) / 2)
    set_weights(mesh, W)
    return dict(weak_bones_after=meshfit.weak_bones(W), **facts)


# ---------------------------------------------------------------- path D: Meshy's weights (#34)
def export(A, n, folder, mesh):
    """Path D's --export: the T-pose mesh as glTF binary (facing +Z, glTF's front, the kit's -Y; textures in the file)
    to v<N>/meshy/<CID>-v<N>-rig-in.glb, for rig_meshy.py quote. Returns the exit code"""
    p = points(mesh)
    far = same_landmarks(meshfit.bands(p, meshfit.landmarks(p)), folder)
    tris = sum(len(f.vertices) - 2 for f in mesh.data.polygons)
    if tris > MESHY_TRIS:
        raise Refused(f'{tris} triangles, over the {MESHY_TRIS} Meshy rigs; re-import it under the style\'s poly budget')
    out = os.path.join(folder, rig_meshy.rig_in(A.cid, n))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    part = os.path.join(os.path.dirname(out), f'.rig-in-{os.getpid()}.glb')
    _active(mesh)
    bpy.ops.export_scene.gltf(filepath=part, export_format='GLB', use_selection=True, export_morph=False)   # Meshy rigs the shape, not its keys
    os.replace(part, out)
    film = os.path.relpath(os.path.abspath(A.film))
    print(f'RIG landmarks_from_import {json.dumps(dict(zip(("key", "m"), far)))}')
    print(f'RIG {A.cid} v{n} export {os.path.relpath(out, os.path.abspath(A.film))} ({tris} triangles, facing +Z)')
    print(f'RIG {A.cid} v{n} next: tools/blender/rig_meshy.py quote {film} --cid {A.cid} --version {n} (a card asks for the go)')
    return 0


def rigged_file(A, folder):
    """--rigged's file in model/source/ and (rig.paid, its facts for check/rig.json) from its receipt beside it"""
    src = os.path.join(os.path.dirname(folder), 'source', os.path.basename(A.rigged))
    if not os.path.isfile(src):
        raise Refused(f'--rigged: no {os.path.basename(A.rigged)} in model/source/ (rig_meshy.py run downloads it there)')
    try:
        paid, task = rig_meshy.paid_from_receipt(os.path.splitext(src)[0] + '.fal.json')
    except rig_meshy.MapError as e:
        raise Refused(f'--rigged: {e}')
    return src, paid, {'file': os.path.basename(src), 'sha256': models.file_sum(src), 'job_id': paid['job_id'],
                       'rig_task_id': task}


def meshy_rig(src):
    """Meshy's file imported: (its armature, its meshes at the armature's rest pose, the datablocks the import added).
    Its meshes are those the armature deforms (the importer adds a bone-shape sphere, deformed by nothing)"""
    kinds = ('objects', 'meshes', 'armatures', 'materials', 'images', 'actions')
    before = {k: set(getattr(bpy.data, k)) for k in kinds}
    bpy.ops.import_scene.gltf(filepath=src)
    added = {k: [x for x in getattr(bpy.data, k) if x not in before[k]] for k in kinds}
    arms = [o for o in added['objects'] if o.type == 'ARMATURE']
    meshes = [o for o in added['objects'] if o.type == 'MESH' and len(arms) == 1
              and any(md.type == 'ARMATURE' and md.object == arms[0] for md in o.modifiers)]
    if len(arms) != 1 or not meshes:
        raise Refused(f'--rigged: {os.path.basename(src)} holds {len(arms)} armatures and {len(meshes)} meshes, not a '
                      'rigged character (one armature and its mesh)')
    arms[0].data.pose_position = 'REST'
    bpy.context.view_layer.update()
    return arms[0], meshes, added


def forget(added):
    """The datablocks an import added, removed"""
    for k in ('objects', 'meshes', 'armatures', 'materials', 'images', 'actions'):
        for x in added[k]:
            if x.users == 0 or k == 'objects':
                getattr(bpy.data, k).remove(x)


def kit_weights(m, gmap, meshes):
    """Meshy's meshes as one: (its vertices at rest in the world, its faces, (n, 16) its weights merged onto the kit's
    bones by the map's groups, how many vertices held weight on bones the map leaves out)"""
    V, F, W, stray, at = [], [], [], 0, 0
    col = {b: meshfit.ZONES.index(k) for k, bs in gmap.items() for b in bs}
    for o in meshes:
        co = posed_verts(o)
        V.append(np.c_[co, np.ones(len(co))] @ np.array(o.matrix_world).T)
        start, vs = faces_of(o.data)
        F += [[at + int(i) for i in vs[start[f]:start[f + 1]]] for f in range(len(start) - 1)]
        w = np.zeros((len(co), len(meshfit.ZONES)))
        names = {g.index: g.name for g in o.vertex_groups}
        lost = np.zeros(len(co), dtype=bool)
        for v in o.data.vertices:
            for g in v.groups:
                k = col.get(names.get(g.group))
                if k is not None:
                    w[v.index, k] += g.weight
                elif g.weight > 0:
                    lost[v.index] = True
        W.append(w)
        stray += int(lost.sum())
        at += len(co)
    return np.vstack(V)[:, :3], F, np.vstack(W), stray


def align(v, V):
    """Meshy's vertices V onto the version's v: Meshy scales the model (centimetres, to the height asked) and may move
    it; its box is fitted to the version's, the same scale on every axis. (scale, offset)"""
    lo, hi, Lo, Hi = v.min(0), v.max(0), V.min(0), V.max(0)
    k = float((hi[2] - lo[2]) / (Hi[2] - Lo[2]))
    return k, (lo + hi) / 2 - k * (Lo + Hi) / 2


def transfer(mesh, V, F, W):
    """W (Meshy's weights on the kit's bones) onto the mesh by a Data Transfer from a mesh of V and F (each vertex
    from the nearest face, interpolated; the groups by name), as path B's proxy. Returns how far the mesh's vertices
    are from that surface: {p99_m, max_m}"""
    me = bpy.data.meshes.new('meshy-weights')
    me.from_pydata(V.tolist(), [], F)
    src = bpy.data.objects.new('meshy-weights', me)
    bpy.context.collection.objects.link(src)
    set_weights(src, W)
    bvh = BVHTree.FromPolygons(V.tolist(), F)
    d = np.array([bvh.find_nearest(Vector(p))[3] for p in verts(mesh).tolist()])
    mesh.vertex_groups.clear()
    for g in src.vertex_groups:
        mesh.vertex_groups.new(name=g.name)
    dt = mesh.modifiers.new('weights', 'DATA_TRANSFER')
    dt.object, dt.use_vert_data, dt.data_types_verts = src, True, {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'
    dt.layers_vgroup_select_src, dt.layers_vgroup_select_dst = 'ALL', 'NAME'
    apply(mesh, dt)
    bpy.data.objects.remove(src)
    bpy.data.meshes.remove(me)
    return {'p99_m': round(float(np.percentile(d, 99)), 5), 'max_m': round(float(d.max()), 5)}


def path_d(A, mesh, folder, info):
    """Path D's steps 1 to 3 on the T-pose mesh (README, Rigging, Path D): Meshy's rig mapped (bonemaps/meshy.json), its
    weights copied onto the version's own mesh, its joints mapped to kit bones and the proportions made from them (#72).
    Returns (Meshy's T-pose joints, the new proportions, the record's rig block: auto_weights with its map and paid)"""
    src, paid, info['meshy'] = rigged_file(A, folder)
    p = points(mesh)
    L = meshfit.bands(p, meshfit.landmarks(p))
    info['landmarks_from_import'] = dict(zip(('key', 'm'), same_landmarks(L, folder)))
    try:
        m = rig_meshy.load_map()
        arm, meshes, added = meshy_rig(src)
        gmap, info['meshy']['bones_unmapped'] = rig_meshy.groups(m, [b.name for b in arm.data.bones])
    except rig_meshy.MapError as e:
        raise Refused(str(e))
    V, F, W, stray = kit_weights(m, gmap, meshes)
    heads = {b.name: (arm.matrix_world @ b.head_local)[:] for b in arm.data.bones}
    info['meshy']['armature'] = {'bones': {b.name: b.parent.name if b.parent else None for b in arm.data.bones},
                                 'heads': {k: [round(c, 5) for c in h] for k, h in heads.items()}}
    forget(added)
    v = verts(mesh)
    k, off = align(v, V)
    info['meshy'].update(vertices=len(V), vertices_unmapped_weight=stray, box=np.round([V.min(0), V.max(0)], 5).tolist(),
                         scale=round(k, 6), offset_m=np.round(off, 5).tolist())
    info['transfer'] = transfer(mesh, V * k + off, F, W)
    if info['transfer']['p99_m'] > TRANSFER:
        for key in ('meshy', 'transfer'):
            print(f'RIG {key} {json.dumps(shown(info, key), ensure_ascii=False)}')
        raise Refused(f'Meshy changed the mesh: the version\'s vertices lie {info["transfer"]["p99_m"] * 1000:.1f} mm (p99) '
                      f'from Meshy\'s surface, past {TRANSFER * 1000:.0f} mm; nothing rigged. {NEXT_D}')
    tilt = meshfit.tpose_angle(p, L)
    zone = weights(mesh).argmax(1)
    joints = rig_meshy.kit_joints(m, {n: [c * k + o for c, o in zip(h, off)] for n, h in heads.items()},
                                  lambda b: v[zone == meshfit.ZONES.index(b)].tolist())
    joints, info['meshy']['mirrored_m'] = rig_meshy.symmetrise(rig_meshy.upright(joints, info['height']))
    ours = tpose_bones(body.from_landmarks(L, info['height']), tilt)      # the import's record, its arms on the mesh's arm line
    info['meshy']['joints'] = {b: [np.round(h, 4).tolist(), np.round(t, 4).tolist()] for b, (h, t) in joints.items()}
    info['meshy']['landmark_joints'] = {b: np.round(h, 4).tolist() for b, (h, _) in ours.items()}
    info['joints_from_landmarks_m'] = rig_meshy.joints_off(joints, ours)
    info['weights'] = dict(route='meshy', raw=failure(mesh), arm_tilt_deg=tilt)
    new = rest_record(joints, info['height'], 'rig', FIT_D, L, v, zone, 'D')
    return joints, new, {'kind': 'auto_weights', 'skinning': A.skinning, 'map': m['id'], 'paid': paid}


def meshy_rest(mesh, P, tpose, info, skinning):
    """Path D's steps 4 and 5: path B's cleanup of Meshy's weights about Meshy's joints, and the turn to P's rest pose.
    Returns the turned rig's distance from P's rest bones"""
    info['weights'].update(cleaned(mesh, weights(mesh), P, tpose))
    return to_kit_rest(mesh, tpose, P, skinning)


# ---------------------------------------------------------------- path C: the model's own rig, by its bone map (#13)
def kept_rig(folder, cid, n):
    """The version's .blend as import_model.py --keep-rig wrote it, in the scene, the rig at rest: (the <CID>-root
    Empty, its armature, the meshes it deforms, the meshes parented to it, the actions). Refused, one line, when it is
    not that"""
    blend = os.path.join(folder, f'{cid}-model-v{n}.blend')
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects, dst.actions = list(src.objects), list(src.actions)
    objs = [o for o in dst.objects if o is not None]
    for o in objs:
        bpy.context.collection.objects.link(o)
    roots = [o for o in objs if o.type == 'EMPTY' and o.name == f'{cid}-root' and o.parent is None]
    arms = [o for o in objs if o.type == 'ARMATURE' and roots and o.parent == roots[0]]
    on = lambda o: len(arms) == 1 and any(md.type == 'ARMATURE' and md.object == arms[0] for md in o.modifiers)
    meshes = sorted((o for o in objs if o.type == 'MESH' and on(o)), key=lambda o: o.name)
    riders = sorted((o for o in objs if o.type == 'MESH' and not on(o) and arms and o.parent == arms[0]), key=lambda o: o.name)
    if len(arms) != 1 or not meshes or len(objs) != 2 + len(meshes) + len(riders):
        raise Refused(f'{os.path.basename(blend)} holds {len(roots)} {cid}-root Empties, {len(arms)} armatures under one, '
                      f'{len(meshes) + len(riders)} meshes on it and {len(objs) - len(roots) - len(arms) - len(meshes) - len(riders)} '
                      'other objects, not the rig an import --keep-rig writes')
    arms[0].data.pose_position = 'REST'
    bpy.context.view_layer.update()
    return roots[0], arms[0], meshes, riders, [a for a in dst.actions if a is not None]


def parents_of(arm):
    """{each of the armature's bones: its parent's name, or None}"""
    return {b.name: b.parent.name if b.parent else None for b in arm.data.bones}


def kit_groups(mesh, arm, gmap):
    """(n, 16): each vertex's weight on each kit bone, its rig bones' groups added up by the map's groups (gmap); a
    bone the map leaves out rides its nearest mapped parent's kit bone (bonemap.rides; none: not counted). A mesh
    parented to a bone comes in its bone's group (rest_copy's rides), so it is that bone's kit bone's. And {each of the
    rig's deform bones that rides none: the vertices weighted to it} (they would stay at rest: a WARN)"""
    kit, deform = bonemap.rides(gmap, parents_of(arm)), {b.name for b in arm.data.bones if b.use_deform}
    idx = {g.index: (g.name, meshfit.ZONES.index(kit[g.name]) if kit.get(g.name) else None) for g in mesh.vertex_groups}
    W = np.zeros((len(mesh.data.vertices), len(meshfit.ZONES)))
    stray = {}
    for v in mesh.data.vertices:
        for g in v.groups:
            name, k = idx.get(g.group, (None, None))
            if k is not None:
                W[v.index, k] += g.weight
            elif name in deform and g.weight > 0:
                stray[name] = stray.get(name, 0) + 1
    return W, stray


def silence(blocks):
    """The clips on these data blocks (an armature, a mesh's shape keys) off, action and NLA, so nothing plays into them
    and nothing keyed on them goes into the author's action; what replay() puts back"""
    was = [(b, b.animation_data.action, getattr(b.animation_data, 'action_slot', None), b.animation_data.use_nla) for b in blocks if b.animation_data]
    for b, *_ in was:
        b.animation_data.action, b.animation_data.use_nla = None, False
    return was


def replay(was):
    """silence()'s clips back on their data blocks"""
    for b, action, slot, nla in was:
        b.animation_data.action, b.animation_data.use_nla = action, nla
        if slot is not None:                                   # Blender 5: which part of the action plays here
            b.animation_data.action_slot = slot


@contextlib.contextmanager
def still(arm):
    """A path C rig held still while it is posed: every bone's pose cleared first (a clip's last frame, an importer's
    pose), its action, NLA, constraints and drivers off (a Rigify DEF bone follows its controls); all put back after,
    the pose cleared, also on an error"""
    ad, pos, was = arm.animation_data, arm.data.pose_position, silence([arm])   # nothing keyed turns the bones while they are posed
    muted = [(x, x.mute) for x in [c for pb in arm.pose.bones for c in pb.constraints] + list(ad.drivers if ad else ())]
    try:
        arm.data.pose_position = 'POSE'
        for x, _ in muted:
            x.mute = True
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        yield
    finally:
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        for x, m in muted:
            x.mute = m
        replay(was)
        arm.data.pose_position = pos
        bpy.context.view_layer.update()


def rest_correction(arm, rest, target, drive, at, loose):
    """Path C's rest correction: the pose that turns the rig from its own rest pose (rest: the kit joints read from it)
    into the kit's (target: its arms hung, its legs straight down), each mapped chain turned about its joints, the rest
    left. Each kit bone's turn in the world is its parent's and the least turn that lays its joint line on the target's
    (a thigh's: its hip-to-ankle line, so the leg turns whole and the shin and foot ride it). Each driven bone (drive:
    kit bone to rig bone) and each loose bone (loose: {kit bone: [the bones its own bones do not carry]},
    bonemap.loose) is posed by its kit bone's turn, in the rig's hierarchy order. Returns ({kit bone: {bone,
    quaternion (w, x, y, z: the driven bone's pose rotation, its own frame), deg, loose: {bone: its quaternion}}}, (how
    far the posed joint heads (at: kit bone to the rig bone at its head) are from the target's (m), the kit bone where
    they are farthest)). The rig is still() while it is posed. The author's rest pose and weights are never applied or
    rewritten"""
    depth = lambda b: len(arm.pose.bones[b].parent_recursive)
    with still(arm):
        rot = arm.matrix_world.decompose()[1]                  # the root's N and the armature's own, both
        turn = {}
        for k, (_, _, parent) in body.BONES.items():           # parents first
            up = turn.get(parent, Quaternion())
            if k in TURNED:                                    # a leg turns whole, about the hip-to-ankle line
                end = 'shin.' + k[-1] if k.startswith('thigh.') else k
                d = up @ (Vector(rest[end][1]) - Vector(rest[k][0]))
                turn[k] = d.rotation_difference(Vector(target[end][1]) - Vector(target[k][0])) @ up
            else:
                turn[k] = up
        posing = [(k, drive[k]) for k in body.BONES] + [(k, b) for k in body.BONES for b in loose[k] if b != drive[k]]
        for k, b in sorted(posing, key=lambda kb: depth(kb[1])):  # the rig's own hierarchy order: a parent before its children
            pb = arm.pose.bones[b]
            pb.rotation_mode = 'QUATERNION'
            q = rot.inverted() @ turn[k] @ rot                 # the world's turn in the armature's space
            pb.matrix = Matrix.Translation(pb.matrix.translation) @ (q.to_matrix() @ pb.bone.matrix_local.to_3x3()).to_4x4()
            bpy.context.view_layer.update()
        quat = lambda b: [round(float(x), 6) for x in arm.pose.bones[b].matrix_basis.to_quaternion()]
        out = {}
        for k in body.BONES:
            q = arm.pose.bones[drive[k]].matrix_basis.to_quaternion()
            out[k] = {'bone': drive[k], 'quaternion': quat(drive[k]), 'deg': round(math.degrees(q.angle), 2),
                      'loose': {b: quat(b) for b in loose[k]}}
        posed = {k: arm.matrix_world @ arm.pose.bones[at[k]].head for k in body.BONES}
        far = max(((posed[k] - Vector(target[k][0])).length, k) for k in body.BONES)
    return out, far


def c_contract(root, arm, meshes, riders, height, far):
    """Path C's contract (the beauty pass's bind reads it, #13b): the <CID>-root Empty at the top holding the import's
    N, the armature under it; each mesh it deforms its child at an identity transform, each other mesh parented to it;
    the rest box's top within 0.02 m of the height and its feet on z 0; every vertex of a deformed mesh weighted to at
    least one of its deform bones; the rest correction on the kit's rest pose within 1 mm (far: rest_correction()'s
    distance and kit bone). One plain line per problem ([] when it holds)"""
    out = [] if root.parent is None else [f'{root.name} is parented to {root.parent.name}']
    if arm.parent != root:
        out.append(f'the armature is not {root.name}\'s child')
    for o in meshes:
        if o.parent != arm or not identity(o.matrix_basis) or not identity(o.matrix_parent_inverse):
            out.append(f'{o.name} is not the armature\'s child at an identity transform')
    out += [f'{o.name} is not parented to the armature' for o in riders if o.parent != arm]
    every = meshes + riders
    v = np.vstack([np.c_[verts(o), np.ones(len(o.data.vertices))] @ np.array(o.matrix_world).T for o in every])[:, :3]
    if abs(float(v[:, 2].max()) - height) > TOP or abs(float(v[:, 2].min())) > TOP:
        out.append(f'its rest box is {float(v[:, 2].min()):.3f} to {float(v[:, 2].max()):.3f} m, not feet on z 0 and the '
                   f'height {height:.3f} (within {TOP})')
    deform = {b.name for b in arm.data.bones if b.use_deform}
    for o in meshes:
        on = {g.index for g in o.vertex_groups if g.name in deform}
        bare = sum(1 for x in o.data.vertices if not any(g.group in on and g.weight > 0 for g in x.groups))
        if bare:
            out.append(f'{o.name}: {bare} vertices weighted to none of the armature\'s deform bones')
    if far[0] > SAME:
        out.append(f'the rest correction leaves the joints {far[0] * 1000:.1f} mm from the kit\'s rest pose (at {far[1]})')
    return out


def rig_paid(folder, receipt):
    """rig.paid from the rigged file's receipt (import.json's rig.receipt) when it is a rigging job's (the catalogue's
    kind rig: model.paid_from_receipt); None for none, or another job's"""
    if not receipt:
        return None
    try:
        return models.paid_from_receipt(os.path.join(os.path.dirname(folder), 'source', receipt))
    except models.ModelError as e:
        raise Refused(f'the rigged file\'s receipt {receipt}: {e}')


def skinned(meshes):
    """The names of the bones that move some of the meshes' skin themselves"""
    return {o.vertex_groups[g.group].name for o in meshes for v in o.data.vertices for g in v.groups if g.weight > 1e-4 and g.group < len(o.vertex_groups)}


def path_c(A, n, folder, rec, t0):
    """Path C (README, Rigging, Path C; the docstring's): the version's kept rig mapped by its family, its rest correction
    worked out, the proportions made from its joints, the joint test reported, the contract checked and saved. Returns
    the exit code"""
    film, height, imp = os.path.abspath(A.film), float(rec['height']), imported(folder)
    info = {'cid': A.cid, 'version': n, 'path': 'C', 'kind': 'external', 'folder': os.path.relpath(folder, film),
            'height': height, 'warnings': []}
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    root, arm, meshes, riders, actions = kept_rig(folder, A.cid, n)
    names = [b.name for b in arm.data.bones]
    src = os.path.join(os.path.dirname(folder), 'source', imp['source']['name'])
    table, constraints = None, {}
    try:
        if src.lower().endswith('.vrm'):
            table, constraints = bonemap.vrm_names(src), bonemap.vrm_constraints(src)
            if table is None and not A.map:
                raise Refused(f'{os.path.basename(src)} has no VRM humanoid table (extensions VRM or VRMC_vrm, humanBones): '
                              'its bones cannot be found by it; add a bone map for its names (bonemaps/<id>.json) and give --map <id>')
        m, gmap, extra, alias = bonemap.detect(names, A.map, table)
    except bonemap.MapError as e:
        raise Refused(str(e))
    parents, w = parents_of(arm), arm.matrix_world
    dv = {k: alias[b] for k, b in bonemap.drive(m).items()}
    helper = bonemap.helpers(gmap, parents, {b.name for b in arm.data.bones if b.use_deform}, constraints,
                             bonemap.counterpart(m))
    for b, k in helper.items():                     # a .vrm's aim bone, a Rigify finger or face bone: it turns with its kit bone
        gmap[k].append(b)
    extra = [b for b in extra if b not in helper]
    info['helpers'] = helper
    try:
        info['trails'] = trails = bonemap.held(bonemap.trails(extra, parents, skinned(meshes), A.trail), A.rest)
    except bonemap.MapError as e:
        raise Refused(str(e))
    for a, ns in bonemap.clashes(m, names).items():
        info['warnings'].append(f'the rig\'s bones {", ".join(ns)} are all {a} to the map: {ns[0]} is used')
    info.update(source={'file': os.path.basename(src), 'sha256': models.file_sum(src)},
                family={'map': m['id'], 'family': m.get('family', '')}, bones_unmapped=extra,
                armature={'name': arm.name, 'bones': len(names)}, meshes={o.name: len(o.data.vertices) for o in meshes + riders},
                actions=[a.name for a in actions])
    copy = rest_copy(meshes + riders, 'rig-c', {o: o.parent_bone for o in riders if o.parent_type == 'BONE'})   # a bone's rider weighs on it
    v, p = verts(copy), points(copy)
    L = meshfit.bands(p, meshfit.landmarks(p))
    info['landmarks_from_import'] = dict(zip(('key', 'm'), same_landmarks(L, folder)))
    W, stray = kit_groups(copy, arm, gmap)
    if stray:
        info['warnings'].append(f'the rig\'s bones {", ".join(f"{b} ({n})" for b, n in sorted(stray.items()))} have vertices '
                                f'weighted to them (how many) but ride no bone of the map: they would stay at rest in a '
                                f'scene; add them to bonemaps/{m["id"]}.json')
    zone = W.argmax(1)
    rest = bonemap.kit_joints(m, {a: (w @ arm.data.bones[b].head_local)[:] for a, b in alias.items()},
                              lambda k: v[zone == meshfit.ZONES.index(k)].tolist())
    why = bonemap.sides(rest)
    if why:
        raise Refused(why)
    target = bonemap.hang_legs(body.hang_arms(rest))
    joints, info['mirrored_m'] = bonemap.symmetrise(bonemap.upright(target, height))
    worst = max(info['mirrored_m'].items(), key=lambda kv: kv[1], default=None)
    if worst and worst[1] > bonemap.MIRROR_MAX * height:
        raise Refused(f'the rig\'s {worst[0]} joints are {worst[1]:g} m from mirrored, past {bonemap.MIRROR_MAX:g} of the height: a '
                      f'joint is probably mapped to the wrong bone; check bonemaps/{m["id"]}.json')
    if info['mirrored_m']:
        info['warnings'].append('the rig\'s joints are not mirrored past 1 cm (' + ', '.join(f'{k} {d:g} m' for k, d in info['mirrored_m'].items())
                                + '): the kit\'s record is mirrored, the rig is left as it is')
    new = rest_record(joints, height, 'rig', FIT_C, L, v, zone, 'C')
    info['joints'] = {b: [np.round(h, 4).tolist(), np.round(t, 4).tolist()] for b, (h, t) in rest.items()}
    info['rest_correction'], far = rest_correction(arm, rest, target, dv, {k: alias[j['head']] for k, j in m['joints'].items()},
                                                   bonemap.loose(gmap, parents, dv))
    info['rest_correction_off_m'] = round(far[0], 6)
    skinning = 'dqs' if any(md.use_deform_preserve_volume for o in meshes for md in o.modifiers if md.type == 'ARMATURE') else 'lbs'
    set_weights(copy, W / np.maximum(W.sum(1, keepdims=True), 1e-12))   # the joint test, reported: the author's weights on the kit's bones
    info['rest_bones_off_m'] = round(to_kit_rest(copy, bonemap.upright(rest, height), new, skinning, ARM + LEG), 6)
    tests, lay = joint_test(copy, new, 'auto_weights', TESTS, skinning)
    static = judged(lay.static(new, 'auto_weights'), 'auto_weights')
    drop(copy)
    probs = c_contract(root, arm, meshes, riders, height, far)
    if probs:
        raise Refused('the bind contract does not hold: ' + '; '.join(probs))
    paid = rig_paid(folder, imp['rig'].get('receipt'))
    arm.name = arm.data.name = f'{A.cid}-rig'
    rig = dict({'kind': 'external', 'map': m['id'], 'armature': arm.name, 'skinning': skinning}, **({'paid': paid} if paid else {}), **({'trails': trails} if trails else {}))
    want = (imp.get('head_to_height') or {}).get('style')
    judged_by_rig = meshfit.rig_check(rec['checks']['proportions'], rec['proportions'], new, want, meshfit.H2H_BAND)
    record = dict(rec, rig=rig, proportions=new, checks=dict(rec['checks'], proportions=judged_by_rig, weights='pass'))
    info.update(skinning=skinning, static=static, joint_test=tests, limits=meshfit.LIMITS['auto_weights'],
                past_path_b_limits=over(static, tests), gated='no: the weights are the author\'s, reported beside path B\'s limits (#13 Q2)',
                seconds=round(time.time() - t0, 1))
    arm.data.pose_position = 'POSE'
    save({root, arm, *meshes, *riders, *actions}, folder, A.cid, n, record, info)
    for k in ('landmarks_from_import', 'family', 'bones_unmapped', 'trails', 'helpers', 'mirrored_m', 'rest_correction', 'rest_correction_off_m',
              'rest_bones_off_m', 'skinning', 'static', 'past_path_b_limits', 'warnings', 'seconds'):
        print(f'RIG {k} {json.dumps(info[k], ensure_ascii=False)}')
    for name, ms in tests.items():
        print(f'RIG joint {name} ' + ' '.join(f'{k} {m_["value"]}' for k, m_ in ms.items() if k != 'joints') + ' (reported)')
    print(f'RIG folder {info["folder"]}')
    print(f'RIG {A.cid} v{n} ok (external, {m["id"]})')
    return 0


def control_record(A, n, folder, film, new, info, letter):
    """Paths B and D without --bends: the path's proportions written to v<N>/<RECORD> (B's with its shoulder clearance,
    D's from Meshy's joints), and the grey control to make from them (its figure-check.json is --bends). Returns the
    exit code"""
    out = os.path.join(folder, RECORD[letter])
    write_json(out, new)
    for k in ('landmarks_from_import', 'arm_half', 'shoulder_x', 'meshy', 'transfer', 'joints_from_landmarks_m'):
        if k in info:
            print(f'RIG {k} {json.dumps(shown(info, k), ensure_ascii=False)}')
    shown_film = os.path.relpath(os.path.abspath(A.film))
    name = f'{CONTROL[letter]}-{A.cid}-v{n}'
    print(f'RIG {A.cid} v{n} proportions {os.path.relpath(out, film)} (' + ('Meshy\'s joints' if letter == 'D' else 'the shoulder at the arm\'s root') + ')')
    print(f'RIG {A.cid} v{n} next: its grey control (on the Mac): .venv/bin/python tools/previz/blender_run.py '
          f'tools/blender/figure_check.py -- --film {shown_film} --proportions {os.path.relpath(out)} --height {info["height"]:g} '
          f'--name {name}')
    more = ('--rigged', os.path.basename(A.rigged)) if letter == 'D' else ()
    print(f'RIG {A.cid} v{n} then: ' + rig_meshy.rig_cmd(shown_film, A.cid, n, letter, *more, '--bends', os.path.join(shown_film, 'previz', f'FIGCHK-{name}', 'figure-check.json')))
    return 0


def shown(info, k):
    """info[k] as printed: path D's meshy block without its armature and its two sets of joints (check/rig.json has them)"""
    return {a: b for a, b in info[k].items() if a not in ('armature', 'joints', 'landmark_joints')} if k == 'meshy' else info[k]


def over(static, tests):
    """Each measure past its limit, '<pose> <metric> <value> (limit <limit>)' (the static ones without a pose), with what to
    change in the model when the measure says it (fix)"""
    line = lambda k, m: f'{k} {m["value"]} (limit {">=" if k in meshfit.AT_LEAST else "<="} {m["limit"]}{": " + m["fix"] if "fix" in m else ""})'
    return ([line(k, m) for k, m in static.items() if not m['ok']] +
            [f'{t} ' + line(k, m) for t, ms in tests.items() for k, m in ms.items() if k != 'joints' and not m['ok']])


def run(A):
    t0 = time.time()
    film = os.path.abspath(A.film)
    if not os.path.isdir(film):
        raise NoSuch(f'no such film: {A.film}')
    if not models.CID.fullmatch(A.cid or ''):
        raise Refused(f'--cid is a character id such as C01 (got {A.cid!r})')
    n, path, rec = version(film, A.cid, A.version)
    folder = os.path.dirname(path)
    if A.extents:
        return extents(A, n, folder, rec)
    kind = rig_path(film, rec, A.path, folder)
    why = refusal(rec, kind, folder)
    if why:
        raise Refused(why)
    if (A.rest or A.trail) and kind != 'external':
        raise Refused('--trail and --rest are path C\'s: the ears and tails of the model\'s own rig, and how they are held')
    if A.map and kind != 'external':
        raise Refused('--map is path C\'s (a rig of the model\'s own, by its bone map)')
    if kind == 'external' and (A.bends or A.preview or A.export or A.rigged or A.skinning):
        raise Refused('--bends, --skinning, --preview, --export and --rigged are paths B\'s and D\'s; path C takes --map '
                      '(and its skinning from the file\'s Armature modifier)')
    if kind == 'external':
        return path_c(A, n, folder, rec, t0)
    A.skinning = A.skinning or 'lbs'
    if (A.export or A.rigged) and A.path != 'D':
        raise Refused('--export and --rigged are path D\'s (give --path D)')
    if A.preview and (kind != 'auto_weights' or not A.bends):
        raise Refused('--preview is paths B\'s and D\'s, with --bends (path A writes its rig, pass or fail)')
    if A.preview and os.path.commonpath([os.path.realpath(film), os.path.realpath(SCRATCH)]) != os.path.realpath(SCRATCH):
        raise Refused('--preview is for a scratch film under studio/scratch.nosync/ (a rig past its gates stays out of real films)')
    if A.path == 'D' and bool(A.export) == bool(A.rigged):
        raise Refused('path D takes one of --export (the file Meshy rigs) and --rigged <its rigged file in model/source/>')
    height = float(rec['height'])
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    blend = os.path.join(folder, f'{A.cid}-model-v{n}.blend')
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o is not None]
    meshes = [o for o in objs if o.type == 'MESH']
    if len(meshes) != 1 or len(objs) != 1:
        raise Refused(f'{os.path.basename(blend)} holds {len(objs)} objects, not the one mesh an import writes')
    mesh = meshes[0]
    bpy.context.collection.objects.link(mesh)
    if A.export:
        return export(A, n, folder, mesh)
    letter = A.path or next(k for k, v in KIND.items() if v == kind)
    info = {'cid': A.cid, 'version': n, 'path': letter, 'kind': kind, 'folder': os.path.relpath(folder, film),
            'height': height, 'warnings': [], 'vertices_in': len(mesh.data.vertices), 'faces_in': len(mesh.data.polygons)}
    keys_in, shifts_in = key_moves(mesh), key_shifts(mesh)
    if kind == 'rigid_parts':
        new, far = path_a(mesh, height, folder, info)
    else:
        rig = None
        if letter == 'D':
            tpose, new, rig = path_d(A, mesh, folder, info)
        else:
            new, p, L = b_record(mesh, height, folder, info)
        if not A.bends:
            return control_record(A, n, folder, film, new, info, letter)
        bends = control_bends(A.bends, height, new, os.path.relpath(os.path.join(folder, RECORD[letter]), film))
        info.update(skinning=A.skinning, bends={'from': os.path.relpath(os.path.abspath(A.bends), film), 'deg': bends})
        far = meshy_rest(mesh, new, tpose, info, A.skinning) if letter == 'D' else path_b(mesh, new, p, L, info, A.skinning)
    info['rest_bones_off_m'] = round(far, 6)
    if keys_in:                                      # a model's own shape keys (face.py's shape-key route) come through
        info['shape_keys'] = keys_kept(keys_in, key_moves(mesh), f'the rig (path {letter})')
        out = key_shifts(mesh)
        info['shape_keys_dir'] = {k: [v, out[k]] for k, v in shifts_in.items()}   # each key's mean move, turned with its part
    tests, lay = joint_test(mesh, new, kind, *((kit_tests(info['bends']['deg']), A.skinning) if kind == 'auto_weights' else ()))
    static = judged(dict(lay.static(new, kind), **({'shoulder_ball': info['shoulder_ball']['value']} if kind == 'rigid_parts' else {})), kind)
    info['parts'] = {b: [np.round(lay.rest[lay.zone == k].min(0), 4).tolist(), np.round(lay.rest[lay.zone == k].max(0), 4).tolist()]
                     for k, b in enumerate(meshfit.ZONES) if (lay.zone == k).any()}      # each part's box at rest
    written = {mesh}
    probs = contract(mesh, new, height, written, far, kind)
    if probs:
        raise Refused('the bind contract does not hold: ' + '; '.join(probs))
    if kind == 'auto_weights':
        return auto_weights(A, n, rec, folder, info, static, tests, mesh, t0, rig, new)
    info['seam_rest_gap_m'] = {c: round(g, 5) for c, g in meshfit.seam_gaps(lay.rest, lay.zone, lay.seam).items()}
    shape = info['shape']
    bent = {k: d for k, d in shape['leg_bend_deg'].items() if d > meshfit.BENT}
    if not static['shoulder_ball']['ok']:
        at = info['shoulder_ball']['cut_off_with_the_arm']
        static['shoulder_ball']['fix'] = (f'the chest, the belly or something on them reaches past the shoulder and is cut off with the arm; '
                                          f'between z {at["from_z"]:.3f} and {at["to_z"]:.3f} keep all but the arm within {at["past_x"]:.3f} m of the middle')
    failed = sorted(set(over(static, tests)) |
                    ({f'hip joint {shape["hip_off_leg_m"] * 100:.1f} cm off the leg line'} if shape['hip_off_leg_m'] > meshfit.MOVED else set()) |
                    {f'{k} bent {d:.0f} degrees at rest' for k, d in bent.items()})
    record = dict(rec, rig={'kind': kind}, proportions=new, checks=dict(rec['checks'], weights='fail' if failed else 'pass'))
    info.update(static=static, joint_test=tests, limits=meshfit.LIMITS[kind], failed=failed,
                vertices_out=len(mesh.data.vertices), faces_out=len(mesh.data.polygons), seconds=round(time.time() - t0, 1))
    save(written, folder, A.cid, n, record, info)
    for k in ('landmarks_from_import', 'head_snap', 'arm_half', 'shoulder_x', 'shoulder_ball', 'joints_from_landmarks_m', 'joints_off_seams_m', 'shape',
              'cut', 'rest_bones_off_m', 'shape_keys', 'shape_keys_dir', 'seam_rest_gap_m', 'static', 'seconds'):
        if k in info:
            print(f'RIG {k} {json.dumps(info[k], ensure_ascii=False)}')
    for name, ms in tests.items():
        print(f'RIG joint {name} ' + ' '.join(f'{k} {m["value"]}{"" if m["ok"] else " FAIL"}' for k, m in ms.items() if k != 'joints'))
    print(f'RIG folder {info["folder"]}')
    print(f'RIG {A.cid} v{n} ' + ('ok' if not failed else f'fail {", ".join(failed)} past path A\'s limits'))
    return 0


def skin_weights(mesh, rig, kit_of):
    """(n, 16): the share of each vertex's weight each kit bone has, a path C mesh's: its deform bones' groups added up by the
    kit bone each rides (kit_of: kit/cast.py's, every bone of the rig; meshfit.kit_shares()). A mesh the rig does not
    deform rides what it is parented to: all of it is that bone's, or the hips' (the figure's)"""
    if not any(md.type == 'ARMATURE' and md.object == rig for md in mesh.modifiers):
        k = kit_of[mesh.parent_bone] if mesh.parent_type == 'BONE' else 'hips'
        return np.tile(np.eye(len(meshfit.ZONES))[meshfit.ZONES.index(k)], (len(mesh.data.vertices), 1))
    names = [g.name for g in mesh.vertex_groups]
    G = np.zeros((len(mesh.data.vertices), len(names)))
    for v in mesh.data.vertices:
        for g in v.groups:
            if g.group < len(names):
                G[v.index, g.group] = g.weight
    return meshfit.kit_shares(G, names, kit_of, {b.name for b in rig.data.bones if b.use_deform})


def posed_joints(arm, rc, folder):
    """{kit bone: where its joint's head stands in the world as the rig is posed now}: the joint read at the rig's rest
    (check/rig.json's joints) carried by its driven bone (rc: rest_correction's record)"""
    with open(os.path.join(folder, 'check', 'rig.json'), encoding='utf-8') as fh:
        joints = json.load(fh).get('joints') or {}
    miss = [k for k in body.BONES if not joints.get(k)]
    if miss:
        raise Refused(f'check/rig.json has no joints for {", ".join(miss)}: import the file again and rig it with --path C')
    w = arm.matrix_world
    turn = lambda b: w @ arm.pose.bones[b].matrix @ arm.data.bones[b].matrix_local.inverted() @ w.inverted()
    return {k: (turn(rc[k]['bone']) @ Vector(joints[k][0]))[:] for k in body.BONES}


def kit_skin(cid, n, folder, body_mesh, rec):
    """--extents on paths A, B and D: (the version's vertices as its .blend has them, in the kit's rest pose; their weights
    on the kit's bones), of the meshes body_mesh says yes to"""
    blend = os.path.join(folder, f'{cid}-model-v{n}.blend')
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = list(src.objects)
    meshes = [o for o in dst.objects if o is not None and o.type == 'MESH' and body_mesh(o)]
    if not meshes:
        raise Refused(f'{os.path.basename(blend)} has no mesh')
    return np.vstack([verts(o) for o in meshes]), np.vstack([weights(o) for o in meshes])


def kit_pose(arm, cid, n, folder, rec):
    """A path C rig posed at check/rig.json's rest_correction, as the scene binds it (kit/cast.py pose_corrected()), so in
    the kit's rest pose: (rest_correction's record, {each of its bones: the kit bone it rides}). Its own constraints
    and drivers are off already (kcast.loosen(), or still()). Refused when the posed joints do not stand at the
    record's (rec; bonemap.misposed()): what is measured on a body in another pose would pass figure_check.py, wrong"""
    model = {'cid': cid, 'version': n, 'dir': folder}
    try:
        rc = kcast.rest_correction(cid, model)
        _, _, carry = kcast.pose_corrected(cid, arm, rc, model)
    except kcast.CastError as e:
        raise Refused(str(e))
    arm.data.pose_position = 'POSE'
    bpy.context.view_layer.update()
    why = bonemap.misposed(posed_joints(arm, rc, folder), rec['proportions']['bones'], float(rec['height']))
    if why:
        raise Refused(f'the rig posed at check/rig.json\'s rest_correction does not stand as the kit\'s rest pose: {why}; '
                      'nothing measured. Import the file again and rig it with --path C')
    return rc, kcast.kit_of(carry, parents_of(arm))


def posed_world(o):
    """The mesh's vertices in the world (m) as its rig poses it now, one for each of its own; Refused when a modifier
    besides the armature's makes or drops some (none of those has weights to read)"""
    co = posed_verts(o)
    if len(co) != len(o.data.vertices):
        raise Refused(f'{o.name}: a modifier besides the armature\'s changes its vertices, so none has weights to read; '
                      'apply it in the file and import again')
    return (np.c_[co, np.ones(len(co))] @ np.array(o.matrix_world).T)[:, :3]


def external_skin(cid, n, folder, body_mesh, rec):
    """--extents on path C: (the author's vertices (m) with the rig in the kit's rest pose (kit_pose()); their shares of
    the kit's bones (skin_weights())), of the meshes body_mesh says yes to. The .blend is read, never written"""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    _, arm, meshes, riders, _ = kept_rig(folder, cid, n)
    kcast.loosen(arm)
    kcast.quiet_keys(meshes + riders)                           # measured at rest, not at a frame of the file's face clip
    _, kit_of = kit_pose(arm, cid, n, folder, rec)
    skin = [o for o in meshes + riders if body_mesh(o)]
    if not skin:
        raise Refused(f'{cid}-model-v{n}.blend has no mesh')
    p, W = np.vstack([posed_world(o) for o in skin]), np.vstack([skin_weights(o, arm, kit_of) for o in skin])
    tail = {b for t in ((rec.get('rig') or {}).get('trails') or {}).values() if t['kind'] == 'tail' for b in t['bones']}
    if tail:                                                    # a tail is no part of how thick the hips are: a lie would rest on it, in the air
        keep = ~np.concatenate([_mostly(o, tail) for o in skin])
        p, W = p[keep], W[keep]
    return p, W


def _mostly(mesh, bones):
    """Which of a mesh's vertices have more than half their weight on some of its bones"""
    ours = {g.index for g in mesh.vertex_groups if g.name in bones}
    return np.array([sum(g.weight for g in v.groups if g.group in ours) > 0.5 * max(1e-9, sum(g.weight for g in v.groups)) for v in mesh.data.vertices], bool)


def extents(A, n, folder, rec):
    """--extents: the rigged version's body in the kit's rest pose (kit_skin(), external_skin()) measured by
    meshfit.bone_extents against the record's bones and written to check/extents.json, checked by body.check_extents.
    Returns the exit code"""
    out, kind = os.path.join(folder, models.EXTENTS), (rec.get('rig') or {}).get('kind')
    if kind not in KIND.values():
        raise Refused(f'v{n} is not rigged to the kit (rig.py paths A to D): it has no kit-bone weights to measure')
    if os.path.exists(out):
        raise Refused(f'v{n} has its {models.EXTENTS} already (a version is measured once)')
    from face import is_face                         # here: face.py imports this file
    p, W = (external_skin if kind == 'external' else kit_skin)(A.cid, n, folder, lambda o: not is_face(o), rec)   # face.py's meshes apart
    E = dict(fit='rig.py --extents v1', height=float(rec['height']), made=time.strftime('%Y-%m-%d'), **{'from': f'{A.cid}-model-v{n}.blend'},
             bones=meshfit.bone_extents(p, W, rec['proportions']['bones']))
    probs = body.check_extents(E, rec['height'])
    if probs:
        raise Refused('the extents have problems: ' + '; '.join(probs))
    write_json(out, E)
    for b, e in E['bones'].items():
        print(f'RIG extents {b} ' + ' '.join(f'{k} {e[k]}' for k in body.EXTENT_KEYS + ('vertices',)))
    shared = int((W.max(1) <= meshfit.MOST).sum())
    print(f'RIG extents shared {shared} of {len(W)} vertices (no bone has more than half of one: in no bone\'s extents)')
    print(f'RIG {A.cid} v{n} extents {os.path.relpath(out, os.path.abspath(A.film))}')
    return 0


def offer_d(A, n):
    """Path B's NEXT with path D's three commands for this version"""
    film = os.path.relpath(os.path.abspath(A.film))
    return [NEXT, 'path D, on the Mac: ' + rig_meshy.rig_d(film, A.cid, n, '--export'),
            f'then: tools/blender/rig_meshy.py quote {film} --cid {A.cid} --version {n} (a card asks for the go)',
            f'after the go: tools/blender/rig_meshy.py run {film} --quote <its quote id>, then on the Mac: '
            + rig_meshy.rig_d(film, A.cid, n, '--rigged', rig_meshy.rigged_name(A.cid, n) + '.glb')
            + ' (it names the grey control to make at Meshy\'s proportions: its --bends)']


def auto_weights(A, n, rec, folder, info, static, tests, mesh, t0, rig=None, new=None):
    """Paths B's and D's end (the docstring's step 6): saved rigged (rig, path D's; else B's) when every limit holds, with
    the new proportions (path B's with its shoulder clearance, path D's from Meshy's joints), else only the record (rig
    null, checks.weights fail, the import's proportions kept: the path's stay in v<N>/<RECORD> and check/rig.json) and check/rig.json, the measures past their limits printed
    with NEXT (B's offers D's commands; D's names path C) (and OPEN). Returns the exit code"""
    failed = over(static, tests)
    rig = rig or {'kind': 'auto_weights', 'skinning': A.skinning}
    record = dict(rec, rig=None if failed else rig, proportions=rec['proportions'] if failed or new is None else new,
                  checks=dict(rec['checks'], weights='fail' if failed else 'pass'))
    info.update(static=static, joint_test=tests, limits=meshfit.LIMITS['auto_weights'], failed=failed,
                vertices_out=len(mesh.data.vertices), faces_out=len(mesh.data.polygons), seconds=round(time.time() - t0, 1))
    if A.preview:
        return preview(A, n, folder, dict(record, rig=rig, proportions=new), info, mesh)
    save(set() if failed else {mesh}, folder, A.cid, n, record, info)
    for k in ('landmarks_from_import', 'arm_half', 'shoulder_x', 'weld', 'meshy', 'transfer', 'joints_from_landmarks_m', 'weights', 'skinning', 'bends',
              'rest_bones_off_m', 'shape_keys', 'shape_keys_dir', 'static', 'seconds'):
        if k in info:
            print(f'RIG {k} {json.dumps(shown(info, k), ensure_ascii=False)}')
    for name, ms in tests.items():
        print(f'RIG joint {name} ' + ' '.join(f'{k} {m["value"]}{"" if m["ok"] else " FAIL"}' for k, m in ms.items() if k != 'joints'))
    print(f'RIG folder {info["folder"]}')
    if not failed:
        print(f'RIG {A.cid} v{n} ok ({info["weights"]["route"]})')
        return 0
    print(f'RIG {A.cid} v{n} fail {", ".join(failed)} past path {info["path"]}\'s limits; nothing rigged')
    for line in [NEXT_D] if rig is not None else offer_d(A, n):
        print(f'RIG {A.cid} v{n} {line}')
    if imported(folder).get('open'):
        print(f'RIG {A.cid} v{n} {OPEN}')
    return 1


def preview(A, n, folder, record, info, mesh):
    """--preview: the rig bound whatever the gates said, written only to v<N>/preview/: <CID>-preview-v<N>.blend, rig.json
    (check/rig.json's facts) and preview.json, the record it would have, marked "preview": "failed gates" (or "gates
    pass") with the measures past their limits. model.json, the version's .blend and check/ are never touched. No film
    can cast it: a pin names a version's model.json, model.py refuses the "preview" key, and kit/cast.py refuses a record
    marked preview; figure_check.py --preview alone binds it. Returns the exit code (0: written)"""
    out = os.path.join(folder, PREVIEW)
    os.makedirs(out, exist_ok=True)
    pack_images(info)
    blend = os.path.join(out, f'{A.cid}-preview-v{n}.blend')
    write_blend(blend, {mesh})
    failed = info['failed']
    write_json(os.path.join(out, 'rig.json'), info)
    write_json(os.path.join(out, 'preview.json'), dict(record, preview='failed gates' if failed else 'gates pass',
                                                        failed=failed, blend=os.path.basename(blend)))
    for name, ms in info['joint_test'].items():
        print(f'RIG joint {name} ' + ' '.join(f'{k} {m["value"]}{"" if m["ok"] else " FAIL"}' for k, m in ms.items() if k != 'joints'))
    print(f'RIG {A.cid} v{n} preview {os.path.relpath(out, os.path.abspath(A.film))} ('
          + (f'failed gates: {", ".join(failed)}' if failed else 'gates pass') + '); the version is untouched')
    print(f'RIG {A.cid} v{n} look at it: figure_check.py --preview {A.cid}@{n}')
    return 0


def main():
    A = argv()
    try:
        code = run(A)
    except NoSuch as e:
        print(f'RIG {A.cid} {e}', file=sys.stderr); code = 2
    except models.NoModel as e:
        print(f'RIG {A.cid} {e}', file=sys.stderr); code = 2
    except (Refused, models.ModelError) as e:
        print(f'RIG {A.cid} refused: {e}', file=sys.stderr); code = 1
    sys.stdout.flush()
    sys.exit(code)


if __name__ == '__main__':
    main()
