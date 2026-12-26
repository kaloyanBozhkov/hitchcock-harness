"""A figure built from proportions, measured against #14's limits: a scene script and its measurer in one. Run through the
slot wrapper (from the sandbox, through the Mac's runner: python3 scripts/blender-runner/submit.py blender --script
studio/tools/blender/figure_check.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/figure_check.py -- --film <scratch film> [--name <label>]
        [--proportions <fixture.json | mannequin> | --glb <file.glb> --turn <deg> --path A|B [--budget <tris>]]
        [--height <m>] [--res 240] [--samples 4] [--make-model] [--beauty draft] [--model <CID>@<N> | --preview <CID>@<N>]
        [--extents <v<N>/check/extents.json>]
The figure (BAKER): the plain mannequin (neither flag: the control), a grey mannequin in a fixture's proportions
(tools/previz/fixtures/proportions/, fitted by kit/body.py at --height), or a GLB loaded, measured (spike/rig_fit.py's
helpers, used here as fixtures), fitted (body.from_landmarks), built (figure(proportions=)), its mesh turned to the kit's rest
pose and bound to the kit's armature (path A every vertex on its nearest bone, B automatic weights).
--make-model: also saves that GLB's mesh as a test model, <film>/cast/C01-baker/model/v1/ (C01-model-v1.blend and a
model.json with the proportions, rig_parts), and pins it in <film>/blender/cast.json; a run with --beauty draft and neither
flag then takes BAKER from the cast list (kit/cast.py: the swap) and measures the bound character.
--model C01@N: pins BAKER to v<N> of the film's own C01 in <film>/blender/cast.json (rewritten, its other pins kept) and
runs in --beauty draft (the swap: a rigged version, tools/blender/rig.py). Its figure-check.json and rig-sheet.png are
copied to v<N>/check/.
A path C version (rig.kind external, #13) needs no control: the hidden mannequin is the control, in the same run. Its
own rig is bound and driven by kit/cast.py (swap_rig, retarget) and baked once by run(); it gates follow.worst_deg <= 3
(each driven bone's turn from its corrected rest against its kit bone's from rest, every 12 frames of the take, after
the bake: cast.follow()), follow.hips_m <= 0.01 (the driven hips' head from the kit's), follow.constraints_left 0 and
beauty.mannequin_parts_visible 0, with the kit's own measures (the mannequin's bones) as ever. The author's skin is
reported, never gated (#13 Q2, meshfit.skin_reported()): its edge stretch (rig.edge_stretch_p99, _p999 and _max, worst and
at each sheet pose, beside path B's limits) and the measures on its mesh (walk.lowest_point, sit.thigh_low,
sit.hanging_foot, stand.mesh_top, eyes.ray_to_face), each one past the kit's limit printed as FIGURE CHECK WARN
<measure> ... and marked past_limit. What the kit plans from the version's extents (rig.py --extents) is gated as on
paths A, B and D (#105): the lies' lowest points (lie.*_lowest) and the lap (hands.lap_*_to_thigh_top); a version without
the file has them reported too, the WARN naming the command. Once face.py has measured its eyes on the face (#106),
eyes.ray_to_face is gated at 0.02 m as on the other paths. The measures by bone read its vertex groups as the kit bone
each rig bone rides, their weights added up (rigs.skin_weights()).
A bound character, on any path, whose lowest point in a lie stands more than 0.03 x height / 1.70 above the floor (an own
rig's float limit) prints FIGURE CHECK WARN lie.<side>_lowest ... floats above the floor: a line, never a fail, and no
measure of its own. A lap with no vertex mostly a thigh's (a robe) cannot be measured: its value is None, and it fails,
but on a path C version without extents, whose lap is reported, it is reported with the same WARN.
Every beauty run gates beauty.mannequin_parts_visible 0 (cast.mannequin(): no grey part renders).
--preview C01@N: a rig preview (rig.py --preview: v<N>/preview/, bound even past its gates) looked at, never cast: the
figure is built in the preview's proportions and its mesh swapped in by kit/cast.py's swap() (bind() refuses a preview;
blender/cast.json is not touched), in --beauty draft, measured as --model is; its figure-check.json says "preview" (the
gates it failed), nothing is copied to the version, and besides the sheet it writes still-<pose>.png,
still-<pose>-hips.png and still-<pose>-shoulders.png at the walk, the sit, the kneel and the reach.
A bound character's face meshes (face.py's: hh_face, named <KEY>.model.<CID>-mouth or -lids) are left out of every body measure; face.follows_head holds their
four corners within 1 mm of where the head carries them, at the sheet's poses and every 12 frames (a record with a
texture mouth and no face mesh fails it); the lids are hidden at hh_blink 0 at those frames (face.lids_open: every
vertex at one point) and show at 1 (face.lids_closed), so their driver came through the swap; closed, each lid's
middle stays within face.LID_AT of its painted eye (face.json's eyes.points) carried by the head, at the sheet's
poses (face.lids_to_eyes; straight out it may stand further, by the relief allowance face.py gave its gap). On path C (#106) the head is the rig's own (its bone map's), from where it stands at the rest
correction (carry()), and the corners' places at rest are face.json's (the card's corners, the lids' hidden_at): the
mesh's own vertices are in the author's rest, so a face put on the rig wrongly fails face.follows_head. A shape-key face (#89): face.keys, every key its face.shapes, face.blink_key and face.moods name on the
swapped body; face.keys_at_rest, those keys at 0 every 12 frames (a clip of the file's own on them would play over the
cues); face.keys_move, cue D's mix (else the first cue that names keys) at its weights moves it MOVED or more.
The eyes: eyes.ray_to_face (from the eyes along the head's centre to them, to the face) is held to 0.06 m, and to 0.02
when the version's check/face.json says face.py measured its eyes (found_by painted or given; face.eyes_of()); then
eyes.to_painted holds the kit's eyes within 0.01 m of the face's point between the painted eyes.
A bound character also gets the rig.* measures (rig.py's tear metrics, with meshfit.LIMITS for its rig kind): the
static ones once, the posed ones at the six sheet poses and every 12 frames, each the worst of them (the bent-joint
ones, meshfit.IN_JOINT_TEST, are rig.py's alone); path A's rig.seam_detach is reported, not a limit
(meshfit.REPORTED_IN_SCENE: a capped gap at a bent joint, by design), and its rig.penetration_outside_joint is split as
rig.py splits it (rig.at_bend(), meshfit.AT_BEND): the knees' (rigid parts always meet deeper at a bent knee) are
rig.penetration_outside_joint_at_bend, held to its own ceiling (0.04 m, so a gross knee fault still fails), the other
joints' gated at 0.02; path B has no seams, so no seam measures, and
reports some of its stretch apart (meshfit.APART, each with its note): edge_stretch_p99 of the lower body's edges
(meshfit.lower_edges) while seated or kneeling (DOWN, rig.edge_stretch_p99_seated) and in the walk (WALK, _swing), the
rest of the body still gated; every other frame, the lies and the crossed arms included, is gated whole by
edge_stretch_p99 and edge_stretch_p999.
The kit's bends: the most each knee, hip, shoulder and elbow swings against its parent bone (degrees; the swing of a
swing-twist split, its twist about the bone left out) at the sit, in the walk, at the kneels, at the reaches and in the
HANDS presets, written as "bends" ({sit.knee, sit.hip, walk.knee, walk.hip, walk.shoulder, kneel.knee, kneel.hip,
reach.elbow, hands.elbow}: {deg, where}); rig.py --path B bends a model's joints by a control's (--bends).
A bound character's worst rig.edge_stretch_max frame also gets its 20 most stretched edges in "worst_edges" (each one's
ratio, rest length, rest middle and the two ends' bones). --still <seconds>: also still-<s>.png (the sheet's framing,
from the other side), still-<s>-hips.png and still-<s>-shoulders.png (close), to look at a fault's frame.
A version's grey control is this run with its proportions (--proportions <the model.json> --height <h>, with --extents
when it has them): its "bends" are rig.py's --bends. Nothing is waived: --control (a control's run, whose failures a
bound run's matched) is gone with #88, every bound fixture passing whole.
--extents <v<N>/check/extents.json> (with --proportions): the grey control takes its version's extents (rig.py
--extents), as the version's grey previz in a film does (kit/cast.py), so it keys the moves the bound run keys and its
parts are as thick as the body (#99): its lie.*_lowest are within 0.02 of the bound run's. Give --proportions the version's
model.json: a rigid-parts version's grey skull is a box, which a bare proportions record does not say. The run gates
lie.keys_apart_from_shape: the lowest point lie() plans on stays the same when every stretched part is drawn 3 times as big,
and the mesh each keeps for it is the part of the same figure built without extents.
hands.lap_*_to_thigh_top above +0.05 (the hand too high) is out_of_reach, not a failure, when the
figure's arm cannot reach any point of its thigh's top (body.lap()), the kit said so (its lap WARN line) and the posed
arm is at full stretch (its fingertip at least 0.97 of REACH of the arm's length from the shoulder): the gap is the
measure's out_of_reach (m), and figure-check.json lists them in "out_of_reach". Its "extents" names the --extents file.
The scene: the spike's kitchen (stand, walk, sit, look at the cup, reach for it, look away) with the spike's two shots aimed
at hard-coded points and two aimed at the figure's eyes; then stand, kneel (both, left, right), lie (back, front, left,
right), every HANDS preset, a reach in reach and one out of it, a turn and a look. The turn's feet: a planted foot's slide
(turn.feet_from_start, the walk's planted runs: the ankle still within 1 mm a frame), each foot moving in one step of at most
half the turn's frames (so a foot carried round, shuffle=False, fails), and each ankle's end at its stance at the new facing,
as wide as it stood (turn.feet_end); the figure turns on 0.4 s after it (a stand at a later facing), which must not move the
turn's feet (a root keyed only at the turn's ends would bend the turn toward that key, and the planted feet with it). framing.hard_coded_*: the moments of the hard-coded shots the facts call out of frame (neither the
eyes nor the head's centre inside: kit/facts.py's in_frame).
walk.foot_turn_after (reported): the largest frame-to-frame turn of a foot against its shin in the 0.6 s after the
walk, as its feet blend back to the sit's (a snap would be the walk's whole foot pitch in one frame). The grey figures'
level feet stand 2 to 4 mm above the floor in the walk (walk.lowest_point +0.002 to +0.004): their foot parts' rest pose,
not a fault.
It writes <film>/previz/FIGCHK-<name>/figure-check.json (each measure: value, limit, pass), the facts (a beauty run's in beauty/), and six stills
(sheet-<pose>.png: stand, walk, sit, reach, look, kneel) tiled 3 by 2 in rig-sheet.png, and prints FIGURE CHECK PASS or
FAIL <n failed> (exit 1); out_of_reach measures are named, and pass."""
import datetime, json, math, os, shutil, statistics, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(TOOLS, 'previz'))
sys.path.insert(0, os.path.join(HERE, 'spike'))
sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector
from kit import *  # noqa: F401,F403
from kit import beauty, body, core, output, cast as kcast
import face as faces, meshfit, model as models, rig as rigs
from kit.figures import FIGS, _body, _lowest, remove_figure
from kit.cameras import fill_of
from bpy_extras.object_utils import world_to_camera_view as w2c

KITCHEN = {"floor": [0, 0, 4, 3], "height": 2.6, "wall": 0.15,
           "openings": [{"name": "window", "wall": "E", "at": 1.5, "w": 1.2, "h": 1.1, "sill": 0.95}],
           "furniture": [{"name": "table", "kind": "table", "at": [2.4, 1.6], "size": [1.2, 0.8, 0.75]},
                         {"name": "chair", "kind": "chair", "at": [2.4, 2.25], "size": [0.45, 0.45, 0.46], "facing": 270}],
           "lights": [{"kind": "window", "opening": "window", "power": 600, "target": [2.4, 1.6, 0.75], "cone": 70},
                      {"kind": "point", "name": "lamp", "at": [2.0, 1.5, 2.4], "power": 40}]}
CUP, AWAY, SPOT = (2.25, 1.55, 0.80), (3.6, 0.4, 1.4), (1.0, 0.8)
PRESETS = ('side', 'front', 'behind', 'hips', 'lap', 'crossed', 'pockets', 'wrists_front')
T_END = 27.0
GLB, PROP, H_ARG, MODEL = arg('--glb'), arg('--proportions'), arg('--height'), arg('--model')
if arg('--control'): sys.exit('figure_check: --control is gone (#88): nothing is waived, every measure passes on its own')
PREVIEW, EXTENTS = arg('--preview'), arg('--extents')
NAME = arg('--name') or ('model-' + MODEL.replace('@', '-v') if MODEL else 'preview-' + PREVIEW.replace('@', '-v') if PREVIEW else 'glb-' + os.path.basename(GLB)[:-4] if GLB else
                         os.path.basename(PROP or 'mannequin').replace('.json', '')) + ('-%s' % H_ARG if H_ARG else '')
WALK_T, SIT_T = (0.3, 2.9), 3.5     # the schedule (seconds): the walk's start and end, the sit,
UP_T = (8.5, 12.5, 17.5)            # the stands between the moves,
KNEEL_T = (9.5, 10.5, 11.5)         # the kneels (both, left, right),
LIE = (13.5, 14.5, 15.5, 16.5)      # the lies (back, front, left, right),
HANDS_T = lambda i: 18.0 + 0.5 * i  # and the HANDS presets, one after the other
SHEET = (('stand', UP_T[0]), ('walk', 1.6), ('sit', 4.8), ('reach', 5.2), ('look', 6.5), ('kneel', KNEEL_T[0]))
EVERY = 12                   # the rig.* measures: every this many frames, besides the sheet's poses
# path B's split windows (meshfit.APART), open at both ends: the stands between are not in them
DOWN = ((WALK_T[1], UP_T[0]), (UP_T[0], UP_T[1]))    # _seated: into the chair, reaching and looking from it; the kneels
WALK = WALK_T                                        # _swing: the walk (a short-torso chibi's hip swing)


class Tee(object):
    def __init__(self, out): self.out = out; self.lines = []
    def write(self, s): self.lines.append(s); return self.out.write(s)
    def flush(self): self.out.flush()
    def __getattr__(self, k): return getattr(self.out, k)


TEE = Tee(sys.stdout); sys.stdout = TEE
fj = os.path.join(os.path.abspath(arg('--film')), 'previz', 'film.json')
if not os.path.exists(fj):
    os.makedirs(os.path.dirname(fj), exist_ok=True)
    shutil.copyfile(os.path.join(TOOLS, 'previz', 'examples', 'minimal', 'film.json'), fj)


def pin(film, spec):
    """--model C01@N: BAKER pinned to that version in the film's blender/cast.json, which is rewritten (its other pins
    kept; made when there is none), and the beauty pass's swap on. Returns (cid, n, the version folder)"""
    cid, _, n = spec.partition('@')
    if not models.CID.fullmatch(cid) or not n.isdigit():
        sys.exit('figure_check: --model is <CID>@<N>, such as C01@4 (got %r)' % spec)
    f = models.version_file(film, cid, int(n))
    if not f or not os.path.isfile(f):
        sys.exit('figure_check: the film has no %s v%s' % (cid, n))
    path = models.cast_file(film)
    cast = json.load(open(path)) if os.path.isfile(path) else {}
    cast.setdefault('cast', {})['BAKER'] = {'cid': cid, 'version': int(n)}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.part', 'w') as fh: json.dump(cast, fh, indent=1)
    os.replace(path + '.part', path)
    if not kcast.beauty(): core.ARGV.extend(['--beauty', 'draft'])
    return cid, int(n), os.path.dirname(f)


def preview(film, spec):
    """--preview C01@N: rig.py --preview's record (v<N>/preview/preview.json) and its .blend, and the beauty pass's look
    on (nothing pinned). Returns (the record, the .blend)"""
    if MODEL or GLB or PROP:
        sys.exit('figure_check: --preview takes no --model, --glb or --proportions (the preview has its own)')
    cid, _, n = spec.partition('@')
    if not models.CID.fullmatch(cid) or not n.isdigit():
        sys.exit('figure_check: --preview is <CID>@<N>, such as C01@4 (got %r)' % spec)
    f = models.version_file(film, cid, int(n))
    pj = os.path.join(os.path.dirname(f), rigs.PREVIEW, 'preview.json') if f else None
    if not pj or not os.path.isfile(pj):
        sys.exit('figure_check: the film has no %s v%s preview (rig.py --preview)' % (cid, n))
    data = json.load(open(pj))
    if not kcast.beauty(): core.ARGV.extend(['--beauty', 'draft'])
    return data, os.path.join(os.path.dirname(pj), data['blend'])


PINNED = pin(os.path.abspath(arg('--film')), MODEL) if MODEL else None
PV = preview(os.path.abspath(arg('--film')), PREVIEW) if PREVIEW else None
setup('FIGCHK-' + NAME, T_END, title='figure check ' + NAME)
R = room(KITCHEN, name='L01')
M = {}                       # the measures: name -> dict(value, limit, pass[, note])
PAINTED = None               # the eyes face.py measured on the face (face.eyes_of()), once the figure is bound
C_RIG = None                 # a path C figure's kit/cast.py RIGGED entry: meshfit.skin_reported() says which measures it reports


def measure(name, value, limit, ok, note=None):
    why = meshfit.skin_reported(name, P['extents'], PAINTED) if C_RIG else None
    past = bool(why) and not ok
    if past: print('FIGURE CHECK WARN %s %s is past the kit\'s limit %s (reported on path C: %s)' % (name, value, limit, why))
    if why: limit, ok = 'reported (%s for the kit\'s own rigs; path C: %s)' % (limit, why), True
    M[name] = dict(value=None if value is None else (round(value, 4) if isinstance(value, float) else value), limit=limit, ok=bool(ok))
    if past: M[name]['past_limit'] = True
    if note: M[name]['note'] = note


# ---------------------------------------------------------------- the figure
def bands(mesh, L):
    """the landmarks with the band widths from_landmarks takes when given (rig_fit's spike landmarks have none), measured
    on the mesh's vertices by meshfit.bands (their home): thigh_r, half_width and half_depth"""
    out = meshfit.bands(rig_fit._verts(mesh), L)
    print('FIGURE CHECK bands thigh_r %s half_width %s half_depth %s (m at %.2f)' % tuple([round(out.get(k_, 0), 3) for k_ in ('thigh_r', 'half_width', 'half_depth')] + [L['H']]))
    return out


rec = fig_rec = None; h = float(H_ARG) if H_ARG else None; mesh = None; t_build = {}
if PROP:
    rec = body.load(PROP, h)
if EXTENTS:                  # a grey control keys as its version's grey previz does: with the version's extents
    if not PROP: sys.exit('figure_check: --extents goes with --proportions (the grey control of a version that has them)')
    rigid = os.path.isfile(PROP) and body.rigid_parts(json.load(open(PROP)))     # (the version's model.json: a blocky one's head is a box)
    try: fig_rec = body.from_record(rec, h, kcast.read_extents(EXTENTS, h or body.record_height(rec)), rigid)
    except kcast.CastError as e: sys.exit('figure_check: %s' % e)
    print('FIGURE CHECK extents %s (thigh_top %.4f m)' % (EXTENTS, fig_rec['thigh_top'] * (h or body.record_height(rec)) / body.H))
if PV:
    rec, h = PV[0]['proportions'], h or float(PV[0]['height'])
if GLB:
    import rig_fit
    mesh, ext, imp = rig_fit.load(GLB, float(arg('--turn', 0)), h or 1.70, int(arg('--budget')) if arg('--budget') else None)
    rec = body.from_landmarks(bands(mesh, rig_fit.landmarks(mesh)), h or 1.70)
if rec is not None:          # a proportioned figure builds in about the mannequin's time (each built five times, the fastest kept)
    for kind, kw in (('mannequin', {}), ('proportioned', dict(proportions=fig_rec or rec))):
        ts = []
        for i in range(5):
            t0 = time.time(); a_ = figure('TIME%s%d' % (kind[0].upper(), i), height=h or 1.70, **kw); ts.append(time.time() - t0); remove_figure(a_)
        t_build[kind] = min(ts)
    measure('speed.build_ratio', t_build['proportioned'] / t_build['mannequin'], '<= 1.2', t_build['proportioned'] <= 1.2 * t_build['mannequin'],
            '%.3f s against %.3f s' % (t_build['proportioned'], t_build['mannequin']))
arm, T = figure('BAKER', height=h or (body.record_height(rec) if fig_rec else None), proportions=fig_rec or rec)
P = _body(arm); s = arm.scale[0]; HT = FIGS['BAKER']['height']; C_RIG = kcast.RIGGED.get('BAKER')
KIT_W = {}                   # a path C figure's meshes: each vertex's share on each kit bone (rigs.skin_weights), once worked out


def kit_rest(mesh):
    """the T-pose mesh turned to the kit's rest pose (its arms hanging as the kit's, as body.from_landmarks fits them): a
    spike char_rig bound rigidly, its arm bones turned to the kit's rest directions, the pose applied"""
    crig, _ = rig_fit.char_rig(mesh, 'BAKER-fit'); rig_fit.bind_rigid(mesh, crig)
    rig_fit._repose_to_kit(crig, {b: b for b in body.BONES if b.startswith(('uarm', 'farm', 'hand'))})
    rig_fit._active(mesh)
    for md in [md for md in mesh.modifiers if md.type == 'ARMATURE']: bpy.ops.object.modifier_apply(modifier=md.name)
    mw = mesh.matrix_world.copy(); mesh.parent = None; mesh.matrix_world = mw
    bpy.data.objects.remove(crig)


if GLB:
    kit_rest(mesh)
    if has('--make-model'):
        film = S.film_dir; vd = os.path.join(film, 'cast', 'C01-baker', 'model', 'v1'); os.makedirs(vd, exist_ok=True)
        rig_fit.bind_rigid(mesh, arm)                 # the vertex groups by the kit bones (the model's contract)
        for md in [md for md in mesh.modifiers if md.type == 'ARMATURE']: mesh.modifiers.remove(md)
        bpy.data.libraries.write(os.path.join(vd, 'C01-model-v1.blend'), {mesh}, fake_user=True)
        mesh.modifiers.new('Armature', 'ARMATURE').object = arm
        model = dict(id='C01', name='Baker', kind='character', version=1, made=datetime.date.today().isoformat(), height=round(h or 1.70, 3),
                     style=dict(id='blocky', version=1), provenance=dict(kind='built', by='figure_check', base=None),
                     rig=dict(kind='rigid_parts'), face=None, proportions=rec,
                     checks=dict(proportions='pass', weights='not_run', mouth='not_run'), notes='a test model made by tools/blender/figure_check.py')
        with open(os.path.join(vd, 'model.json'), 'w') as fh: json.dump(model, fh, indent=1)
        os.makedirs(os.path.join(film, 'blender'), exist_ok=True)
        with open(os.path.join(film, 'blender', 'cast.json'), 'w') as fh: json.dump({'cast': {'BAKER': {'cid': 'C01', 'version': 1}}}, fh, indent=1)
        print('FIGURE CHECK MODEL %s' % vd)
    if (arg('--path') or 'A').upper() == 'A':
        if not has('--make-model'): rig_fit.bind_rigid(mesh, arm)
        mw = mesh.matrix_world.copy(); mesh.parent = arm; mesh.matrix_world = mw
    else:
        for md in [md for md in mesh.modifiers if md.type == 'ARMATURE']: mesh.modifiers.remove(md)
        mesh.vertex_groups.clear(); rig_fit.bind_auto(mesh, arm)
    mesh.name = 'BAKER.model.mesh'; mesh['character'] = 'BAKER'
    rig_fit.hide_mannequin(arm)
if PV:
    kcast.swap(arm, 'BAKER', PV[1], PV[0], 'preview %s v%d (%s)' % (PV[0]['id'], PV[0]['version'], PV[0]['preview']), PV[0]['rig']['kind'])
for o in arm.children:
    if o.type == 'MESH' and o.parent_type == 'BONE' and o.hide_render: o.hide_viewport = True
CHAR = [o for o in arm.children_recursive if o.get('character') and not faces.is_face(o)]   # the body: face.py's meshes apart
FACE = [o for o in arm.children_recursive if o.get('character') and faces.is_face(o)]
PARTS = CHAR or [o for o in arm.children if o.type == 'MESH' and not o.hide_render]
PAINTED = faces.eyes_of(PINNED[2]) if PINNED and CHAR else None


# ---------------------------------------------------------------- the scene
hold = lambda t: sit(arm, t, R.seat('chair'), hands=None)
stand(arm, 0.0, loc=(0.6, 0.5), facing=45, hands='side')
walk(arm, [(0.6, 0.5), (1.3, 1.6), (1.95, 2.35)], *WALK_T)
sit(arm, SIT_T, R.seat('chair'), hands='lap')
look_at(arm, 4.2, CUP)
hands(arm, 4.4, 'lap')
reach(arm, 5.2, 'R', CUP)
look_at(arm, 6.2, AWAY, hold=7.9)
hands(arm, 6.6, 'lap')
hold(7.9)
stand(arm, UP_T[0], loc=SPOT, facing=90)
for t_, st in zip(KNEEL_T, ('both', 'left', 'right')): kneel(arm, t_, SPOT, 90, style=st)
stand(arm, UP_T[1], loc=SPOT, facing=90)
for t_, sd in zip(LIE, ('back', 'front', 'left', 'right')): lie(arm, t_, SPOT, 0, side=sd)
stand(arm, UP_T[2], loc=SPOT, facing=90)
for i, pr in enumerate(PRESETS): hands(arm, HANDS_T(i), pr)
stand(arm, 22.0, loc=SPOT, facing=90, hands='side')
sh = bone_world(arm, 'uarm.R', 22.0); fwd = heading(90); A = P['arm'] * s
IN_REACH = sh + fwd * 0.6 * A + Vector((0, 0, -0.5 * A))
OUT_REACH = sh + fwd * 2.0 * A
reach(arm, 22.5, 'R', IN_REACH)
reach(arm, 23.5, 'R', OUT_REACH)
stand(arm, 24.0, loc=SPOT, facing=90, hands='side')
turn(arm, 24.5, 25.2, 120)
stand(arm, 25.6, loc=SPOT, facing=150, hands=None)    # turning on soon after the turn: its feet stay planted all the same
e0 = eyes_world(arm, 25.2); d_ = heading(120 + 30); LOOK = e0 + d_ * 1.5 + Vector((0, 0, -0.25))
look_at(arm, 25.8, LOOK, hold=T_END)

shot('1', 0.0, 3.5, 63, (3.7, 0.3, 1.5), (1.4, 1.5, 0.9), in_frame=['BAKER'])                  # the spike's, aimed at hard-coded points
shot('2', 3.5, 8.0, 47, (3.4, 0.6, 1.3), (2.3, 2.0, 0.85), in_frame=['BAKER'])
shot('1E', 0.0, 3.5, 63, (3.7, 0.3, 1.5), eyes_world(arm, 0.3), in_frame=['BAKER'], move=dict(pt=eyes_world(arm, 2.9), t0=0.3, t1=2.9))
shot('2E', 3.5, 8.0, 47, (3.4, 0.6, 1.3), eyes_world(arm, 5.0), in_frame=['BAKER'])
shot('3', 8.0, T_END, 63, ring(eyes_world(arm, 8.5), 300, 2.4 * HT / 1.7 + 0.8), eyes_world(arm, 8.5), in_frame=['BAKER'], focus='BAKER')
shot_plan([('1', '1', 0.0, 3.5), ('2', '2', 3.5, 8.0), ('1E', '1E', 0.0, 3.5), ('2E', '2E', 3.5, 8.0), ('3', '3', 8.0, T_END)])
if '--facts' not in core.ARGV: core.ARGV.append('--facts')
try:
    run(moves=[dict(who='BAKER', what='walks to the chair, sits, reaches for the cup', t=[0.3, 5.2])])
except SystemExit as e:
    if e.code not in (0, None): raise
with open(os.path.join(beauty.out_dir(), '%s-facts.json' % S.gen)) as fh: FACTS = json.load(fh)


# ---------------------------------------------------------------- the measures (world metres)
def at(t): S.sc.frame_set(F(t))
def bw(b, tail=False):
    pb = arm.pose.bones[b]; return arm.matrix_world @ (pb.tail if tail else pb.head)
def verts(objs):
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in objs:
        e = o.evaluated_get(dg); me = e.to_mesh(); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co)
        m = np.array(e.matrix_world); out.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]); e.to_mesh_clear()
    return np.vstack(out) if out else np.zeros((0, 3))
def lowest(objs): v = verts(objs); return float(v[:, 2].min()) if len(v) else None
def lowest_part(objs):
    """(the lowest point, what it is: a part's name, or a character mesh's name and the bone its lowest vertex rides)"""
    out = []
    for o in objs:
        v = verts([o])
        if not len(v): continue
        i = int(v[:, 2].argmin()); name = o.name
        if o.get('character'):
            g = max(o.data.vertices[i].groups, key=lambda g_: g_.weight, default=None)
            if g is not None: name += ' ' + o.vertex_groups[g.group].name
        out.append((float(v[i, 2]), name))
    return min(out, default=(None, None))
def most_on(o, bones):
    """the character mesh's vertices with more than half their weight on one of these kit bones (their indices); a path C
    rig's weights added up by the kit bone each of its bones rides, as rig.py --extents counts them"""
    if C_RIG:
        if o.name not in KIT_W: KIT_W[o.name] = rigs.skin_weights(o, C_RIG['rig'], C_RIG['kit_of'])
        return np.nonzero((KIT_W[o.name][:, [meshfit.ZONES.index(b) for b in bones]] > meshfit.MOST).any(1))[0].tolist()
    idx = {g.index for g in o.vertex_groups if g.name in bones}
    return [i for i, v in enumerate(o.data.vertices) if any(g.group in idx and g.weight > 0.5 for g in v.groups)]
def group_parts(bones):
    """the parts (or the character's vertices) that ride these bones"""
    if CHAR:
        out = []
        for o in CHAR:
            keep = most_on(o, bones)
            dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh()
            co = np.array([tuple(e.matrix_world @ me.vertices[i].co) for i in keep]) if keep else np.zeros((0, 3)); e.to_mesh_clear(); out.append(co)
        return np.vstack(out)
    return verts([o for o in PARTS if o.parent_bone in bones])
def ankle_h(): return P['ankle_h'] * s
seat = R.seat('chair')

# sit (5.2: the spike's reach; 4.0 and 7.9 settled)
for t_ in (4.0, 7.9):
    at(t_)
    hip = (bw('thigh.L') + bw('thigh.R')) / 2
    measure('sit.hip_z@%g' % t_, hip.z - (seat[2] + P['thigh_r'] * s), '+-0.01', abs(hip.z - (seat[2] + P['thigh_r'] * s)) <= 0.01)
    th = group_parts(('thigh.L', 'thigh.R'))
    if len(th):
        low = float(th[:, 2].min()) - seat[2]
        measure('sit.thigh_low@%g' % t_, low, '+-0.03 of the cushion', abs(low) <= 0.03)
    a = math.radians(seat[3]); want = Vector((seat[0] + math.cos(a) * 0.05 * P['lk'] * s, seat[1] + math.sin(a) * 0.05 * P['lk'] * s))
    measure('sit.hip_xy@%g' % t_, (hip.xy - want).length, '<= 0.03', (hip.xy - want).length <= 0.03)
    fz = (0.0 - body.sit_root_z(P, seat[2], s)) / s + P['ankle_h']; hang = body.sit_feet(P, 1, 0.11, 0.42, fz)[1]
    for sd in ('L', 'R'):
        an = bw('shin.' + sd, True)
        if not hang: measure('sit.ankle_%s@%g' % (sd, t_), an.z - ankle_h(), '+-0.02', abs(an.z - ankle_h()) <= 0.02)
        else:
            ft = group_parts(('foot.' + sd, 'shin.' + sd)); lo_ = float(ft[:, 2].min()) if len(ft) else an.z
            measure('sit.hanging_foot_%s@%g' % (sd, t_), lo_, '>= 0 and <= the seat %.2f' % seat[2], 0.0 <= lo_ <= seat[2])
    measure('sit.hips_above_seat@%g' % t_, hip.z - seat[2], '>= 0', hip.z >= seat[2])

# stand
for t_ in (0.0,) + UP_T:
    at(t_)
    for sd in ('L', 'R'):
        z = bw('shin.' + sd, True).z
        measure('stand.ankle_%s@%g' % (sd, t_), z - ankle_h(), '+-0.005', abs(z - ankle_h()) <= 0.005)
    top = bw('head', True).z
    measure('stand.head_top@%g' % t_, top - HT, '+-0.02', abs(top - HT) <= 0.02)
    if CHAR:
        mt = float(verts(CHAR)[:, 2].max()); measure('stand.mesh_top@%g' % t_, mt - HT, '+-0.02', abs(mt - HT) <= 0.02)

# walk: planted runs (the ankle still within 1 mm a frame), the lowest planted ankle, the slide, the lowest point
at(0.0); lp = lowest_part(PARTS)
measure('stand.lowest_point@0', lp[0], 'reported', True, lp[1])
def planted(t0, t1, each=None):
    """each ankle's planted runs from t0 to t1 s (the ankle still within 1 mm a frame), those of 3 frames or more:
    {side: [[(frame, ankle), ...], ...]}, and the frames it moved (more than 1 mm): {side: [frame, ...]}; each(frame) is
    called at every frame too"""
    runs = {'L': [], 'R': []}; prev = {}; moved = {'L': [], 'R': []}
    for fr in range(F(t0), F(t1) + 1):
        S.sc.frame_set(fr)
        if each: each(fr)
        for sd in ('L', 'R'):
            p = bw('shin.' + sd, True).copy()
            if sd in prev and (p.xy - prev[sd].xy).length < 0.001:
                if not runs[sd] or runs[sd][-1][-1][0] != fr - 1: runs[sd].append([(fr - 1, prev[sd])])
                runs[sd][-1].append((fr, p))
            elif sd in prev: moved[sd].append(fr)
            prev[sd] = p
    return {sd: [r for r in rs if len(r) >= 3] for sd, rs in runs.items()}, moved
def blocks(frames):
    """runs of consecutive frames: their lengths"""
    out = []
    for i, fr in enumerate(frames):
        if i and fr == frames[i - 1] + 1: out[-1] += 1
        else: out.append(1)
    return out
def slide_of(runs):
    """the farthest a planted ankle moves from where its run began (m)"""
    return max([(q.xy - r[0][1].xy).length for rs in runs.values() for r in rs for _, q in r], default=0.0)


low_walk = [(9.0, None)]
def walk_low(fr):
    if fr % 2 == 0: low_walk[0] = min(low_walk[0], lowest_part(PARTS) + (fr,))
runs = planted(*WALK_T, each=walk_low)[0]; low_walk = low_walk[0]
slide = slide_of(runs); plant = [min(q.z for _, q in r) - ankle_h() for rs in runs.values() for r in rs]
measure('walk.planted_ankle', max(plant, key=abs) if plant else None, '+-0.015 (the lowest of each planted run)', bool(plant) and all(abs(v) <= 0.015 for v in plant),
        '%d planted runs' % len(plant))
measure('walk.slide_per_step', slide, '<= 0.03', slide <= 0.03)
measure('walk.lowest_point', low_walk[0], '>= %.3f' % (-0.06 * HT / 1.7), low_walk[0] >= -0.06 * HT / 1.7, '%s at frame %s' % low_walk[1:])
# the feet blending out of the walk: the largest frame-to-frame turn of a foot against its shin in the 0.6 s after it (a
# foot snapping from the walk's level key back to its rest turn would turn its whole pitch in one frame); reported
def foot_turn(sd):
    pb = arm.pose.bones; return (pb['shin.' + sd].matrix.to_3x3().normalized().inverted() @ pb['foot.' + sd].matrix.to_3x3().normalized()).to_quaternion()
prev, turn_after = {}, (0.0, None)
for fr in range(F(WALK_T[1]), F(WALK_T[1] + 0.6) + 1):
    S.sc.frame_set(fr)
    for sd in ('L', 'R'):
        q = foot_turn(sd); a_ = math.degrees(prev[sd].rotation_difference(q).angle) if sd in prev else 0.0; a_ = min(a_, 360 - a_)
        if a_ > turn_after[0]: turn_after = (a_, '%s at frame %d' % (sd, fr))
        prev[sd] = q
measure('walk.foot_turn_after', turn_after[0], 'reported (deg a frame)', True, turn_after[1])

# turn (shuffle on): a planted foot does not slide (its runs, as the walk's), each foot moves in one step (one block of
# frames, at most half the turn's: a foot carried round with the body, shuffle=False, or skating after its step fails);
# each ankle ends at its stance at the new facing (stand()'s), as wide as it stood
below = [0.0]
def turn_low(fr): below[0] = min([below[0]] + [bw('shin.' + sd, True).z - (ankle_h() - 0.01) for sd in ('L', 'R')])
runs, moved = planted(24.5, 25.2, each=turn_low); slide = slide_of(runs); below = below[0]
steps = {sd: blocks(fs) for sd, fs in moved.items()}; half = (F(25.2) - F(24.5)) / 2.0
measure('turn.feet_from_start', slide, '<= 0.03 (a planted foot\'s slide); each foot moves in one step of at most half the turn',
        slide <= 0.03 and all(runs.values()) and all(len(b) == 1 and b[0] <= half for b in steps.values()),
        'planted runs: %s; moving frames: %s' % (', '.join('%s %d' % (sd, len(rs)) for sd, rs in sorted(runs.items())),
                                                  ', '.join('%s %s' % (sd, b) for sd, b in sorted(steps.items()))))
at(24.5); wide = {sd: abs((arm.matrix_world.inverted() @ bw('shin.' + sd, True)).x) for sd in ('L', 'R')}   # as wide as it stood
at(25.2); end = max((bw('shin.' + sd, True) - arm.matrix_world @ Vector((x * wide[sd], body.fy(P, 0.01), P['ankle_h']))).length
                    for sd, x in (('L', 1), ('R', -1)))
measure('turn.feet_end', end, '+-0.02 of the stance (each ankle as wide as it stood)', end <= 0.02)
measure('turn.ankle_below_floor_limit', below, '>= 0', below >= 0)

# reach and hands
at(22.5); tip = bw('hand.R', True)
measure('reach.in_reach_tip_to_target', (tip - IN_REACH).length, '<= 0.02', (tip - IN_REACH).length <= 0.02)
at(23.5); shp, tip = bw('uarm.R'), bw('hand.R', True)
ang = math.degrees((tip - shp).angle(OUT_REACH - shp))
measure('reach.out_of_reach_arm_angle', ang, '<= 10 deg', ang <= 10)
warns = [l for l in ''.join(TEE.lines).splitlines() if 'reach at 23.50s' in l and 'WARN BAKER' in l]
measure('reach.out_of_reach_warn', len(warns), '1 WARN line', len(warns) == 1, warns[0] if warns else None)
at(5.2); measure('reach.spike_cup_tip_to_cup', (bw('hand.R', True) - Vector(CUP)).length, 'reported', True,
                 'a WARN when the cup is out of reach: %s' % any('reach at 5.20s' in l for l in ''.join(TEE.lines).splitlines()))
for i, pr in enumerate(PRESETS):
    at(HANDS_T(i))
    for sd in ('L', 'R'):
        g = (bw('hand.' + sd, True) - T['hand.' + sd].matrix_world.translation).length
        measure('hands.%s_%s_tip_to_target' % (pr, sd), g, '<= 0.02 (in reach, IK not stretched)', g <= 0.02)
at(4.4)                                   # the lap key (the right hand leaves for the cup after it)
th = group_parts(('thigh.L', 'thigh.R')); top_th = float(th[:, 2].max()) if len(th) else None
lines = ''.join(TEE.lines).splitlines()
for sd, x in (('L', 1), ('R', -1)):
    z = bw('hand.' + sd, True).z
    k_ = 'hands.lap_%s_to_thigh_top' % sd
    if top_th is None:                    # (a robe, a skirt: the lap cannot be measured, so it does not pass)
        measure(k_, None, '+-0.05', False, 'no vertex has more than half its weight on a thigh: no thigh\'s top to measure to'); continue
    measure(k_, z - top_th, '+-0.05', abs(z - top_th) <= 0.05)
    short = body.lap(P, x)[1] * s if not P['mannequin'] else 0.0          # no point of the thigh's top in the arm's reach
    said = any('WARN BAKER lap at 4.40s' in l and ('its left' if sd == 'L' else 'its right') in l for l in lines)
    stretched = (bw('hand.' + sd, True) - bw('uarm.' + sd)).length >= 0.97 * body.REACH * P['arm'] * s   # the arm measured at full stretch
    if z - top_th > 0.05 and short > 0 and said and stretched:
        M[k_]['out_of_reach'] = round(short, 4); M[k_]['note'] = 'its arm cannot reach its lap: the thigh\'s top is %.3f m past it' % short

# head, eyes, look, focus
at(0.0)
e = eyes_world(arm, 0.0); hb = P['bones']['head'][0] if not P['mannequin'] else body.BONES['head'][0]
want = arm.matrix_world @ Vector((hb[0], hb[1] - P['eyes'][1], hb[2] + P['eyes'][0]))
measure('eyes.to_proportions', (e - want).length, '<= 0.01', (e - want).length <= 0.01)
fit_rec = rec or ((kcast.pinned(S.film, 'BAKER') or {}).get('data') or {}).get('proportions')
if CHAR and fit_rec:                 # the fit's eye height, in the record (metres at the figure's height)
    ez = fit_rec['eyes'][2] * HT / body.record_height(fit_rec)
    measure('eyes.to_fit_eye_height', abs(e.z - ez), '<= 0.03', abs(e.z - ez) <= 0.03)
if CHAR:
    dg = bpy.context.evaluated_depsgraph_get(); face = (e - head_world(arm, 0.0)).normalized()
    hit, loc, *_ = S.sc.ray_cast(dg, e, face, distance=1.0); lim_ = 0.02 if PAINTED else 0.06
    measure('eyes.ray_to_face', (loc - e).length if hit else None, '<= %g' % lim_, hit and (loc - e).length <= lim_,
            'the eyes measured on the face (face.py, found_by %s)' % PAINTED['found_by'] if PAINTED else None)
TO_BODY = None                       # the pinned record's metres to body units
if (PAINTED or C_RIG) and fit_rec:
    TO_BODY = body.H / float((kcast.pinned(S.film, 'BAKER') or {}).get('data', {}).get('height') or body.record_height(fit_rec))
HEAD = (C_RIG['rig'], C_RIG['drive']['head'], C_RIG['head0']) if C_RIG else (arm, 'head', arm.data.bones['head'].matrix_local)
def carry():
    """how the head carries the face now: a point of the figure's rest (body units) to the world. The bone the face rides,
    from where it stands at rest: the kit's head, or on path C the rig's own (its bone map's), from its place at the rest
    correction (kit/cast.py retarget()'s head0)"""
    who, bone, rest = HEAD; return who.matrix_world @ who.pose.bones[bone].matrix @ rest.inverted()
if PAINTED and fit_rec:              # the face's point between the painted eyes, from the record's frame to the head's
    g_ = (e - carry() @ (Vector(PAINTED['surface']) * TO_BODY)).length
    measure('eyes.to_painted', g_, '<= 0.01', g_ <= 0.01, 'from the face between the painted eyes (check/face.json, found_by %s)' % PAINTED['found_by'])
for t_, tg, nm in ((4.2, Vector(CUP), 'cup'), (6.2, Vector(AWAY), 'away'), (25.8, LOOK, 'ahead')):
    at(t_); ey = eyes_world(arm, t_); fc = ey - head_world(arm, t_)
    a_ = math.degrees(fc.angle(tg - ey))
    measure('look.%s_angle' % nm, a_, '<= 5 deg', a_ <= 5)
fo = bpy.data.objects.get('BAKER-focus')
if fo is not None:
    g = 0.0
    for t_ in (8.5, 13.5, 20.0):
        at(t_); g = max(g, (fo.matrix_world.translation - eyes_world(arm, t_)).length)
    measure('focus.to_eyes', g, '<= 0.005', g <= 0.005)

# kneel and lie
for i, st in enumerate(('both', 'left', 'right')):
    at(KNEEL_T[i])
    for sd in ('L', 'R'):
        down = st == 'both' or (st == 'left') == (sd == 'L')
        if down:
            z = bw('shin.' + sd).z; lim = body.KNEE_R * s + 0.02
            measure('kneel.%s_knee_%s' % (st, sd), z, '<= %.3f' % lim, z <= lim)
        else:
            z = bw('shin.' + sd, True).z - ankle_h(); measure('kneel.%s_planted_ankle_%s' % (st, sd), z, '+-0.02', abs(z) <= 0.02)
for t_, sd in zip(LIE, ('back', 'front', 'left', 'right')):
    at(t_); lo_, what = lowest_part(PARTS); pel = bw('hips')
    measure('lie.%s_lowest' % sd, lo_, '>= -0.02', lo_ >= -0.02, what)
    over_ = meshfit.lie_float(lo_, HT) if CHAR else None       # (a grey control floats as its bound character does)
    if over_ is not None: print('FIGURE CHECK WARN lie.%s_lowest %.4f floats above the floor, past %g (reported, never a fail: %s)' % (sd, lo_, over_, what))
    d_ = (pel.xy - Vector(SPOT)).length; measure('lie.%s_pelvis_to_loc' % sd, d_, '<= 0.05', d_ <= 0.05)

if EXTENTS:                  # how the grey parts are drawn must not reach the keys (#99): lie() measures each stretched part's o['plan']
    co_ = lambda me: np.array([v.co for v in me.vertices]); plain = figure('PLAIN', height=HT, proportions=body.from_record(rec, HT))[0]
    drawn = [(o, o.data) for o in arm.children if o.get('plan')]; f_ = F(LIE[0]); low_ = _lowest(arm, f_)
    other = [o.name for o, _ in drawn if not np.array_equal(co_(o['plan']), co_(bpy.data.objects['PLAIN' + o.name[len('BAKER'):]].data))]
    for o, me in drawn: o.data = me.copy(); o.data.transform(Matrix.Scale(3, 4))
    moved = abs(_lowest(arm, f_) - low_)
    for o, me in drawn: o.data = me
    remove_figure(plain); clear_probes()
    measure('lie.keys_apart_from_shape', moved, '0 (the stretched parts drawn 3 times as big), each keeping its unstretched mesh',
            bool(drawn) and moved == 0 and not other, 'not the unstretched mesh: ' + ', '.join(other[:5]) if other else '%d stretched parts' % len(drawn))

# the kit's bends (rig.py's path B joint test takes them from a control's run)
BENDS = {}                   # name -> (degrees, where)
def turned(b):
    """how far pose bone b swings against its parent, from their rest (degrees): the swing of a swing-twist split about
    the bone's own axis, the angle its axis turns in the parent's frame (a twist about the bone moves no joint)"""
    pb = arm.pose.bones[b]; pa = pb.parent; y = Vector((0, 1, 0))
    now = (pa.matrix.inverted() @ pb.matrix).to_3x3() @ y; was = (pa.bone.matrix_local.inverted() @ pb.bone.matrix_local).to_3x3() @ y
    return math.degrees(now.angle(was))
def most(name, bone, where):
    for sd in ('L', 'R'):
        d = turned(bone + sd)
        if name not in BENDS or d > BENDS[name][0]: BENDS[name] = (d, '%s %s' % (where, sd))
for t_ in (4.0, 7.9):
    at(t_); most('sit.knee', 'shin.', 'sit@%g' % t_); most('sit.hip', 'thigh.', 'sit@%g' % t_)
for fr in range(F(WALK_T[0]), F(WALK_T[1]) + 1):
    S.sc.frame_set(fr); most('walk.knee', 'shin.', 'walk frame %d' % fr); most('walk.hip', 'thigh.', 'walk frame %d' % fr)
    most('walk.shoulder', 'uarm.', 'walk frame %d' % fr)
for t_ in (5.2, 22.5, 23.5):
    at(t_); most('reach.elbow', 'farm.', 'reach@%g' % t_)
for i, pr in enumerate(PRESETS):
    at(HANDS_T(i)); most('hands.elbow', 'farm.', 'hands %s' % pr)
for t_ in KNEEL_T:
    at(t_); most('kneel.knee', 'shin.', 'kneel@%g' % t_); most('kneel.hip', 'thigh.', 'kneel@%g' % t_)
for k_, (d, where) in sorted(BENDS.items()): print('FIGURE CHECK bend %s %.1f deg (%s)' % (k_, d, where))

# facts and framing
w = S.sc.render.resolution_x; bad = 0
for sh_ in FACTS['shots']:
    cam_ = bpy.data.objects['cam-' + sh_['id']]
    for m in sh_['moments']:
        d = m['figures'].get('BAKER')
        if not d: continue
        at(m['t']); hw, ew = head_world(arm, m['t']), eyes_world(arm, m['t'])
        for k_, p_ in (('head', hw), ('eyes', ew)):
            x, y, z = w2c(S.sc, cam_, p_)
            if abs(x - d[k_][0]) > 0.002 or abs(1 - y - d[k_][1]) > 0.002: bad += 1
measure('facts.head_eyes_projection', bad, '0 off by more than 0.002', bad == 0)
measure('facts.height', FACTS['people']['BAKER']['height'], '%.3f' % HT, abs(FACTS['people']['BAKER']['height'] - HT) < 1e-3)
from kit.output import _in_frame_check
n0 = len(TEE.lines); _in_frame_check(); inf = ''.join(TEE.lines[n0:]).splitlines()
for sh_ in FACTS['shots']:
    out_ = [m['t'] for m in sh_['moments'] if 'BAKER' in m['figures'] and not m['figures']['BAKER']['in_frame']]
    warned = any(('shot %s ' % sh_['id']) in l and 'WARN' in l for l in inf)
    if sh_['id'] in ('1', '2'):        # the facts say where the head is; the in-frame check warns when the camera never sees it
        seen = [m['t'] for m in sh_['moments'] if m['figures'].get('BAKER', {}).get('in_frame') or m['figures'].get('BAKER', {}).get('body_in_frame')]
        measure('framing.hard_coded_%s' % sh_['id'], len(out_), 'out of frame in the facts (eyes and head); a WARN when never seen',
                bool(seen) or warned,
                'out of frame at %s; WARN %s' % (out_, warned))
    elif sh_['id'] in ('1E', '2E'):
        inside = all(0.1 <= m['figures']['BAKER']['head'][0] <= 0.9 and 0.1 <= m['figures']['BAKER']['head'][1] <= 0.9 for m in sh_['moments'] if 'BAKER' in m['figures'])
        measure('framing.eyes_aimed_%s' % sh_['id'], inside and not warned, 'head inside 0.1-0.9, no WARN', inside and not warned)
if kcast.beauty():
    vis = [o.name for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render and (any(m and m.name.startswith('grey-figure') for m in o.data.materials) or o.name.startswith(('BAKER-skull', 'BAKER-face', 'BAKER-chest')))]
    measure('swap.no_grey_parts_visible', len(vis), '0', not vis, ', '.join(vis[:5]) or None)
    measure('swap.bound', len(CHAR), '>= 1 character mesh', len(CHAR) >= 1)
    seen_ = kcast.mannequin(arm, 'BAKER')
    measure('beauty.mannequin_parts_visible', len(seen_), '0 (its grey parts)', not seen_, ', '.join(seen_[:5]) or None)
FOLLOW = (C_RIG or {}).get('baked')          # path C: the bake's follow (kit/cast.py), every FOLLOW_EVERY frames of the take
if C_RIG:
    f_ = FOLLOW or {}
    measure('follow.worst_deg', f_.get('worst_deg'), '<= 3 (each driven bone\'s turn against its kit bone\'s, every %d frames)' % kcast.FOLLOW_EVERY,
            bool(f_) and f_['worst_deg'] <= 3, '%s at frame %s' % (f_.get('bone'), f_.get('frame')) if f_ else 'not baked')
    measure('follow.hips_m', f_.get('hips_m'), '<= 0.01 (the driven hips\' head from the kit\'s)', bool(f_) and f_['hips_m'] <= 0.01,
            'at frame %s' % f_.get('hips_frame') if f_ else None)
    measure('follow.constraints_left', f_.get('constraints_left'), '0 after the bake', bool(f_) and f_['constraints_left'] == 0,
            'keys %s' % f_.get('keys') if f_ else None)

# ---------------------------------------------------------------- the rig: a bound character's tear metrics
PIN = kcast.pinned(S.film, 'BAKER') if CHAR and not GLB and not PV else None
KIND = ((PIN['data'].get('rig') or {}).get('kind') if PIN else PV[0]['rig']['kind'] if PV else
        rigs.KIND[(arg('--path') or 'A').upper()]) if CHAR else None
RIG = {}                     # metric -> (worst value, where, joint)


def worst(k, v, where, joints=None, fr=None):
    if v is None: return                              # no seams to measure by (no rig_seam): left None
    if k not in RIG or v > RIG[k][0]:
        base = k[:-len('_at_bend')] if k.endswith('_at_bend') else k
        bend = None if base in meshfit.REPORTED_IN_SCENE.get(KIND, ()) else meshfit.AT_BEND.get(KIND, {}).get(base)   # reported whole: every joint
        per = {j_: x for j_, x in (joints or {}).get(base, {}).items() if bend is None or (j_ in bend) == (k != base)} \
            if isinstance((joints or {}).get(base), dict) else {}
        RIG[k] = (v, where, max(per, key=per.get) if per else None, fr)


if CHAR and fit_rec and KIND in meshfit.LIMITS:
    lays = [rigs.Layout(o) for o in CHAR]
    for lay in lays:
        for k_, v in lay.static(fit_rec, KIND).items(): worst(k_, v, 'rest')
    for where, fr in [(pose, F(t_)) for pose, t_ in SHEET] + [('frame %d' % f_, f_) for f_ in range(F(0.0), F(T_END) + 1, EVERY)]:
        S.sc.frame_set(fr)
        t_ = core.sec(fr)
        end = ('' if KIND != 'auto_weights' else '_seated' if any(a < t_ < b for a, b in DOWN) else
               '_swing' if WALK[0] < t_ < WALK[1] else '')
        for lay in lays:
            got = rigs.tear(lay, arm, fit_rec, KIND, end)
            got = dict(rigs.at_bend(got, KIND), **{k_: got[k_] for k_ in meshfit.REPORTED_IN_SCENE.get(KIND, ()) if k_ in got})
            for k_, v in got.items():
                if k_ in meshfit.LIMITS[KIND]: worst(k_, v, where, got['joints'], fr)
    for k_, lim in meshfit.LIMITS[KIND].items():
        if k_ in meshfit.IN_JOINT_TEST: continue                              # rig.py's alone
        if k_.endswith('_at_bend') and k_[:-len('_at_bend')] in meshfit.REPORTED_IN_SCENE.get(KIND, ()): continue   # reported whole
        if k_ not in RIG:
            measure('rig.' + k_, None, 'reported' if lim is None else '<= %g' % lim, False, 'no seams (the mesh has no rig_seam)'); continue
        v, where, j = RIG[k_][:3]
        shown = k_ in meshfit.REPORTED_IN_SCENE.get(KIND, ())       # path A: a capped gap at a bent joint, by design
        if shown: lim = None
        measure('rig.' + k_, v, 'reported' if lim is None else '<= %g' % lim, lim is None or v <= lim,
                'worst at %s%s%s%s' % (where, ', ' + j if j else '', '; ' + meshfit.AT_BEND_NOTE if shown or k_.endswith('_at_bend') else '',
                                       ''.join('; ' + n for e, n in meshfit.APART.items() if k_.endswith(e)) +
                                       ('; ' + meshfit.NOTES[k_] if k_ in meshfit.NOTES else '')))


# ---------------------------------------------------------------- the face: its meshes ride the head
def rests(o):
    """on path C, whether face.json says where the face mesh was measured (face.measured_at())"""
    return not C_RIG or bool(FACE_AT.get(o['hh_face']))


def head_local(o, fr):
    """The face mesh's four corners at frame fr, in world metres where the head's rest frame puts them (rest: where
    they are at rest; posed: where the head carries them). On path C at rest is where face.py measured them on the face
    (face.json: the card's corners, the open lids' hidden_at), not the mesh's own vertices: those are in the author's rest"""
    S.sc.frame_set(fr); co = rigs.posed_verts(o); ends = faces.corner_ids(len(co))
    if C_RIG:
        rest = [Vector(p_) * TO_BODY for p_ in FACE_AT[o['hh_face']]]; to_rest = carry()
    else:
        rest = [o.matrix_world @ o.data.vertices[i].co for i in ends]; to_rest = carry() @ arm.matrix_world.inverted()
    return [(to_rest @ p_, o.matrix_world @ Vector(co[i])) for p_, i in zip(rest, ends)]


PIN_FACE = (kcast.pinned(S.film, 'BAKER') or {}).get('data', {}).get('face') if CHAR and not GLB and not PV else None
FACE_AT = faces.measured_at(kcast.pinned(S.film, 'BAKER')['dir']) if C_RIG and FACE else {}
if FACE or (PIN_FACE or {}).get('mouth') == 'texture':
    far, where, LIDS, spread = 0.0, None, [o for o in FACE if o.get('hh_face') == 'lids'], 0.0; SHY = [o for o in FACE if o.get('hh_face') != 'mouth']
    span = lambda o: float(np.ptp(rigs.posed_verts(o) * o.matrix_world.to_scale()[0], axis=0).max())   # m, its vertices' spread
    for pose, fr in [(pose, F(t_)) for pose, t_ in SHEET] + [('frame %d' % f_, f_) for f_ in range(F(0.0), F(T_END) + 1, EVERY)]:
        for o in FACE:
            if not rests(o): continue
            d_ = max((a - b).length for a, b in head_local(o, fr))
            if d_ > far: far, where = d_, '%s at %s' % (o.name, pose)
        spread = max([spread] + [span(o) for o in SHY])
    lost_ = [o.name for o in FACE if not rests(o)]
    measure('face.follows_head', far if FACE and not lost_ else None, '<= 0.001 (its corners from where the head carries them)', bool(FACE) and not lost_ and far <= 0.001,
            'check/face.json does not say where %s was measured: run face.py again (--again)' % ', '.join(lost_) if lost_ else
            ('worst %s' % where if where else None) if FACE else 'the record has a texture mouth, but no face mesh was swapped in')
    if SHY: measure('face.lids_open', spread, '<= 0.0001 (at rest: every vertex of the lids, and of what a mood brings, at one point inside the head)', spread <= 0.0001)
    if LIDS:
        at(0.0)
        def blink(v):                # a property set from Python tags nothing: the lids and their keys tagged
            for o in LIDS: o['hh_blink'] = v; o.update_tag(); o.data.shape_keys.update_tag()
            bpy.context.view_layer.update()
        blink(1); shut_ = min(span(o) for o in LIDS); off_, where_ = 0.0, None
        if PAINTED and TO_BODY and PAINTED.get('points'):   # each closed lid's middle against its painted eye, both carried by the head
            proud_ = ((faces.old_info(PINNED[2]).get('blink') or {}).get('gap_m') or {}).get('relief_allowance') or 0.0
            n_ = (faces.ROWS + 1) * (faces.COLS + 1); mid_ = faces.ROWS // 2 * (faces.COLS + 1) + faces.COLS // 2
            for pose, t_ in SHEET:
                at(t_); back_ = carry().inverted()
                for o in LIDS:
                    co_ = rigs.posed_verts(o)
                    for i_, pt in enumerate(PAINTED['points']):
                        d_ = faces.lid_off((back_ @ (o.matrix_world @ Vector(co_[i_ * n_ + mid_]))) / TO_BODY - Vector(pt), proud_)      # (metres, as the record)
                        if d_ > off_: off_, where_ = d_, '%s eye at %s' % ('left' if i_ == 0 else 'right', pose)
        blink(0)
        measure('face.lids_closed', shut_, '>= 0.01 (hh_blink 1: the lids over the eyes)', shut_ >= 0.01)
        if where_:
            measure('face.lids_to_eyes', off_, '<= %g (each closed lid\'s middle from its painted eye, posed, but for how far the eye stands proud)' % faces.LID_AT,
                    off_ <= faces.LID_AT, 'worst the %s' % where_)
    MOODED = {o['hh_face']: o for o in SHY if o not in LIDS}      # (#158) what a mood brings, shown and hidden again
    if MOODED:
        at(0.0); least = []
        for o in MOODED.values():
            keys_ = o.data.shape_keys.key_blocks[1:] if o['hh_face'] == 'brows' else [None]
            for kb_ in keys_:
                by_, on_ = ('hh_tear', o.get('hh_still')) if 'hh_tear' in o else ('hh_blink', 1)
                if kb_ is None: o[by_] = on_
                else: kb_.value = 1.0
                o.update_tag(); o.data.shape_keys.update_tag(); bpy.context.view_layer.update(); least.append((span(o), o['hh_face'] + (' ' + kb_.name if kb_ else '')))
                if kb_ is None: o[by_] = 0
                else: kb_.value = 0.0
                o.update_tag(); o.data.shape_keys.update_tag()
        bpy.context.view_layer.update()
        measure('face.moods', min(least)[0], '>= 0.01 (the laughing eyes, the patches over the brows, each pose of the drawn ones and the tears show when asked)', min(least)[0] >= 0.01, 'least: %s' % min(least)[1])

if (PIN_FACE or {}).get('mouth') == 'shape_keys':     # the shape-key route (#89): the keys came through the swap
    have_ = {kb.name for o in CHAR if o.data.shape_keys for kb in o.data.shape_keys.key_blocks}
    miss_ = [k for k in faces.keys_named(PIN_FACE) if k not in have_]
    measure('face.keys', len(miss_), '== 0 (every key face.shapes, face.blink_key and face.moods name, on the swapped body)', not miss_,
            'missing ' + ', '.join(miss_) if miss_ else None)
    named_ = set(faces.keys_named(PIN_FACE)); own_ = (0.0, None)
    for fr in range(F(0.0), F(T_END) + 1, EVERY):         # nothing plays them but the scene: a clip of the file's own would show here
        S.sc.frame_set(fr)
        own_ = max([own_] + [(abs(kb.value), '%s at frame %d' % (kb.name, fr)) for o in CHAR if o.data.shape_keys for kb in o.data.shape_keys.key_blocks if kb.name in named_],
                   key=lambda t: t[0])
    measure('face.keys_at_rest', own_[0], '<= 0.0001 (no clip of the file\'s own plays the face\'s keys)', own_[0] <= 1e-4, own_[1] if own_[0] else None)
    cue_ = next((c for c in 'DCEFBAGH' if faces.mix_of(PIN_FACE['shapes'][c])), None)   # the wide-open cue, else the first that moves
    if cue_ and not miss_:
        at(0.0); keyed_ = [o for o in CHAR if o.data.shape_keys]; mix_ = faces.mix_of(PIN_FACE['shapes'][cue_])
        def keys_(vals):             # a value set from Python tags nothing: the meshes and their keys tagged
            faces.set_keys(keyed_, set(mix_), vals)
            for o in keyed_: o.update_tag(); o.data.shape_keys.update_tag()
            bpy.context.view_layer.update()
            return np.vstack([np.asarray(rigs.posed_verts(o)) * o.matrix_world.to_scale()[0] for o in keyed_])
        rest_ = keys_({}); moved_ = float(np.linalg.norm(keys_(mix_) - rest_, axis=1).max()); keys_({})
        measure('face.keys_move', moved_, '>= %g (cue %s\'s mix at its weights moves the swapped body)' % (faces.MOVED, cue_),
                moved_ >= faces.MOVED, 'cue %s: %s' % (cue_, faces.key_label(PIN_FACE['shapes'][cue_])))


if C_RIG and CHAR:            # path C: the author's skin, its stretch reported beside path B's limits (#13 Q2), worst and at each sheet pose
    LIM_B = meshfit.LIMITS['auto_weights']; short_ = meshfit.SHORT['auto_weights']
    skin = [(o, rigs.verts(o) * o.matrix_world.to_scale()[0], rigs.edges_of(o.data)) for o in CHAR]
    for where, fr in [(pose, F(t_)) for pose, t_ in SHEET] + [('frame %d' % f_, f_) for f_ in range(F(0.0), F(T_END) + 1, EVERY)]:
        S.sc.frame_set(fr)
        got = {k_: 1.0 for k_ in ('edge_stretch_max', 'edge_stretch_p999', 'edge_stretch_p99')}
        for o, rest_, edges_ in skin:
            posed_ = np.asarray(rigs.posed_verts(o)) * o.matrix_world.to_scale()[0]
            for k_, q_ in (('edge_stretch_max', 100), ('edge_stretch_p999', 99.9), ('edge_stretch_p99', 99)):
                got[k_] = max(got[k_], meshfit.edge_stretch(rest_, posed_, edges_, q_, least=short_))
        for k_, v in got.items():
            worst(k_, v, where, fr=fr)
        if not where.startswith('frame '):
            measure('rig.edge_stretch_p99@%s' % where, got['edge_stretch_p99'], '<= %g' % LIM_B['edge_stretch_p99'], got['edge_stretch_p99'] <= LIM_B['edge_stretch_p99'])
    for k_ in ('edge_stretch_max', 'edge_stretch_p999', 'edge_stretch_p99'):
        lim = LIM_B.get(k_)
        measure('rig.' + k_, RIG[k_][0], 'reported' if lim is None else '<= %g' % lim, lim is None or RIG[k_][0] <= lim,
                'worst at %s; the author\'s weights' % RIG[k_][1])

WORST_EDGES = None           # the worst rig.edge_stretch_max frame's 20 most stretched edges
if CHAR and fit_rec and not C_RIG and RIG.get('edge_stretch_max', (0, 0, 0, None))[3]:
    fr = RIG['edge_stretch_max'][3]; S.sc.frame_set(fr)
    rows = [x for lay in lays for x in rigs.worst_edges(lay, rigs.posed_verts(lay.mesh), KIND)]
    WORST_EDGES = dict(frame=fr, edges=sorted(rows, key=lambda x: -x['ratio'])[:20])
    print('FIGURE CHECK worst edges at frame %d: %s' % (fr, ', '.join('%.2f (%.1f mm)' % (x['ratio'], x['rest_mm']) for x in WORST_EDGES['edges'])))

# ---------------------------------------------------------------- the stills and the record
sd_ = os.path.join(S.outdir, 'check'); stills = {}
cd = bpy.data.cameras.new('sheet'); c = bpy.data.objects.new('sheet', cd); S.sc.collection.objects.link(c); cd.lens = 35
for o in bpy.data.objects:          # the walls, the ceiling and the table out of the way, the chair kept
    if '-wall' in o.name or '-ceiling' in o.name or o.name.split('-')[0] == 'table': o.hide_render = True
for pose, t_ in SHEET:
    at(t_); mid = bw('hips'); mid.z = (mid.z + bw('head', True).z) / 2; fac = math.radians(facing_now(arm, t_) - 35)
    d_ = 2.6 * HT / 1.7 + 0.6
    c.location = mid + Vector((math.cos(fac) * d_, math.sin(fac) * d_, 0.25 * HT))
    c.rotation_euler = (mid - c.location).to_track_quat('-Z', 'Y').to_euler()
    stills[pose] = output.still(c, t_, os.path.join(sd_, 'sheet-%s.png' % pose))
def close(t_, name):
    """A fault's frame: the sheet's framing from the other side, then close on the hips and the shoulders
    (still-<name>.png, -hips, -shoulders)"""
    at(t_); fac = math.radians(facing_now(arm, t_) + 35)
    whole = bw('hips'); whole.z = (whole.z + bw('head', True).z) / 2
    for tag, mid, d_ in (('', whole, 2.6 * HT / 1.7 + 0.6), ('-hips', bw('hips'), 0.9 * HT / 1.7 + 0.25),
                         ('-shoulders', (bw('uarm.L') + bw('uarm.R')) / 2, 0.9 * HT / 1.7 + 0.25)):
        c.location = mid + Vector((math.cos(fac) * d_, math.sin(fac) * d_, 0.1 * HT))
        c.rotation_euler = (mid - c.location).to_track_quat('-Z', 'Y').to_euler()
        stills['still-%s%s' % (name, tag)] = output.still(c, t_, os.path.join(sd_, 'still-%s%s.png' % (name, tag)))


if arg('--still'):
    close(float(arg('--still')), '%g' % float(arg('--still')))
for pose, t_ in (SHEET if PV else ()):
    if pose in ('walk', 'sit', 'kneel', 'reach'): close(t_, pose)


def tile(paths, out, cols=3):
    """the stills in a grid, cols across, first row on top"""
    imgs = [bpy.data.images.load(p_) for p_ in paths]
    w, h = imgs[0].size; px = []
    for im in imgs:
        a = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(a); px.append(a.reshape(h, w, 4)); bpy.data.images.remove(im)
    rows = [np.concatenate(px[r:r + cols], axis=1) for r in range(0, len(px), cols)]
    grid = np.concatenate(rows[::-1], axis=0)          # Blender's pixel rows run bottom up
    im = bpy.data.images.new('rig-sheet', grid.shape[1], grid.shape[0], alpha=True); im.pixels.foreach_set(grid.ravel())
    im.filepath_raw = out; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
    return out


sheet = tile([stills[p_] for p_, _ in SHEET], os.path.join(sd_, 'rig-sheet.png'))
out_of_reach = sorted(k_ for k_, v in M.items() if v.get('out_of_reach'))
failed = sorted(k_ for k_, v in M.items() if not v['ok'] and not v.get('out_of_reach'))
outj = os.path.join(S.outdir, 'figure-check.json')
with open(outj, 'w') as fh:
    json.dump(dict(name=NAME, figure='glb %s path %s' % (os.path.basename(GLB), arg('--path') or 'A') if GLB else 'model %s' % MODEL if MODEL else
                   'preview %s' % PREVIEW if PREVIEW else (PROP or 'mannequin'), **({'preview': PV[0]['preview'], 'preview_failed': PV[0]['failed']} if PV else {}),
                   height=HT, scale=s, proportions=None if P['mannequin'] else {k_: P[k_] for k_ in ('hip_h', 'leg', 'arm', 'ankle_h', 'thigh_r', 'head_len', 'eyes')},
                   rig_kind=KIND, extents=EXTENTS, build_s=t_build,
                   bends={k_: dict(deg=round(d, 2), where=w_) for k_, (d, w_) in BENDS.items()}, worst_edges=WORST_EDGES, follow=FOLLOW, failed=failed, out_of_reach=out_of_reach, measures=M, stills=stills, sheet=sheet), fh, indent=1)
if PINNED:
    vck = os.path.join(PINNED[2], 'check'); os.makedirs(vck, exist_ok=True)
    for f_ in (outj, sheet): shutil.copyfile(f_, os.path.join(vck, os.path.basename(f_)))
    print('FIGURE CHECK copied figure-check.json and rig-sheet.png to %s' % vck)
for k_ in sorted(M): print('MEASURE %-42s %-10s %-40s %s' % (k_, M[k_]['value'], M[k_]['limit'], 'ok' if M[k_]['ok'] else 'out_of_reach' if M[k_].get('out_of_reach') else 'FAIL'))
print('FIGURE CHECK %s -> %s' % (('PASS' + (' (out of reach: %s)' % ', '.join(out_of_reach) if out_of_reach else '')) if not failed else
                                 'FAIL %d failed: %s' % (len(failed), ', '.join(failed)), outj))
sys.stdout = TEE.out
sys.exit(1 if failed else 0)
