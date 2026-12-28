"""A standing figure's mesh, measured: which way is up, which way it faces, its joints in the T-pose, its arm line and its
head. numpy only (no bpy): tools/blender/import_model.py hands it the mesh inside Blender, test_meshfit.py box figures
built with numpy. Blender's axes: Z up; a figure faces -Y with its left at +X.

    surface(verts, tris, n=200000, seed=0) -> points   points spread evenly over the surface (by area), so a box's flat
                                                       sides count as a dense sphere does; the measures below take them
    up_axis(p) -> (deg about X, evidence)   0 unless Z is the smallest extent: the model lies (a Y-up file), turned +90 or
                                            -90 about X so that the end where the legs split goes down
    facing(p) -> (deg about Z | None, evidence)   for an upright figure: the turn that makes the toes point -Y; sideways
                                            (X the smallest extent) +-90, else 0 or 180; None when the toes say nothing
                                            (offset under 1 % of the height): facing unsure
    facing_head(p, head) -> (deg about Z | None, evidence)   an own rig (#76, a creature): its long axis faces, the end
                                            its head bone is at forward; None when the head is not off the box's middle
                                            along the long axis (facing unsure)
    planted_stride(tails, height, cycle) -> metres | None   an in-place walk's distance per cycle, from its feet's planted runs
    up_bones(p, feet, head) -> (deg about X | None, evidence)   an own rig's up: its feet lowest, its head above them
    foot_names(leaves, height) -> [bone]    an own rig's feet: named foot, paw, hoof or toe, a hand at the floor
    creature_up(p) -> (deg about X, sure, evidence)   a creature's with no bones (#118): the up that stands it on its feet;
                                            the importer's, unsure, when none does or two do
    creature_facing(p) -> (deg about Z | None, sure, evidence)   its mirror plane's way, at any angle, the end its toes
                                            and head say in front (creature_end: the decision); None: no clear axis
    landmarks(p) -> L                       rig_fit.landmarks' joints of a T-pose figure facing -Y, feet on z 0, x centred
                                            (the thick-arm shoulder kept), with the head base by the area profile
    leg_gap_top(p, H, top) -> z | None      where the gap between legs closer than 0.03 of the height closes: their crotch
    head_base(p, L) -> (z | None, how)      the neck notch, or the step at the bottom of a head box; None: neither
    bands(p, L) -> L                        L with thigh_r, half_width and half_depth (figure_check's bands, lifted here)
    kit_shares(G, names, kit_of, deform)    a path C mesh's own vertex groups as each vertex's shares of the kit's bones
    lie_float(low, height) -> limit | None  the float limit a lie's lowest point is above (a WARN)
    skin_reported(name, extents, eyes) -> str | None   why figure_check.py reports a path C figure's measure, None: gated
    bone_extents(rest, W, bones) -> {bone: {front, back, left, right, up, down, past_head, past_tail, vertices}}
                                            a rigged mesh's thickness about each bone at rest (rig.py --extents)
    tpose_angle(p, L) -> degrees            the arm line's angle below horizontal; 90 when the arms are not out at all
    head_to_height(L) -> ratio              the head (head base to top) over the height
    parts(n, edges) -> int                  the connected pieces of a mesh of n vertices
    part_labels(n, edges) -> labels         each vertex's piece (the smallest vertex index in it)
    islands(v, edges, share, gap) -> (drop, pieces)   the vertices of the small loose pieces away from the body (an own
                                            rig's import drops them, #96): their indices, and [{first, vertices, off}] each
    floor_lift(lowest, least) -> m          the lift that stands a clip on the floor (an own rig's idle, #96), or 0
    lifted(point, lift) -> point            a rest point lifted with the root
Rig path A, rigid parts (tools/blender/rig.py cuts the mesh with bmesh; these say where and measure the result):
    clearance(p, L) -> L                    the shoulder joint moved out by the arm's half thickness (arm_half), so a
                                            rigid arm hung about it clears the torso; torso_x keeps the shoulder line,
                                            head_x the head's half width
    zone_tree(L) -> tree                    the zones as a tree of cuts, (axis, at, below, at or above) down to a bone
    rigid_zones(p, L) -> zone per point     an index into ZONES (the kit's 16 bones)
    faces(v, start, verts) -> (mid, normal, area, z spread)   start: each face's first corner in verts, and the end
    snap_head(v, start, verts, L) -> L      the head base down under the whole head box (onto the flat level there)
    face_zones(v, start, verts, L) -> (zone | -1, axis, at)   each face's zone, or -1 and the first cut it lies across
    seam_plane(a, b, L) -> (axis, at)       the plane zones a and b meet on (axis 0 x, 2 z): where their paths part
    cuts(L) -> [(axis, at)]                 every cut as a plane
    loose_zones(zone, part) -> {part: zone | -1}   each loose piece's majority zone, -1 when LOOSE or more of its
                                            faces are in other zones (it is cut like a single mesh)
    seam_mask(v, zone, seam, child, L)      a joint's child-side seam vertices on its cut
    seam_joints(v, zone, seam, L) -> {bone: (head, tail)}   the T-pose joints of the cut mesh, each on its seam's middle
    chain_bends(bones) -> {leg: degrees}    how far each rest leg chain leans and bends
Rig path B, automatic weights (rig.py makes them in Blender; these clean them), in this order:
    head_clamp(rest, W, base, top, shoulder_x, arm_bones, head_bone) -> (W, clamped, blended)   the head the head's alone above HEAD_CLAMP of
                                            it, blended linearly from its base up to there; an arm's vertices left alone
    leg_clamp(rest, W, hip, top) -> (W, clamped, blended)   no leg weight above top (rig.py: halfway from the waist
                                            to the shoulder line), fading linearly from the hip joint up to it; given to
                                            the upper body's bones
    tie(W, rest) -> (W, pairs)              vertices one point at rest (a split kept for a sharp edge) given one weight
    limit(W) -> W                           the INFLUENCES largest weights, none under LEAST, adding up to 1
    fill_zero(W, rest, edges) -> (W, n)     a vertex with no weight takes its nearest weighted neighbour's, along the
                                            edges then by distance; none filled past FILL of the vertices
    clean(rest, W, edges, base, top, shoulder_x, arm_bones, head_bone, hip, legs_top) -> (W, facts)   the five, in order
The tear metrics (rig.py's joint test and figure_check.py's rig.* measures; LIMITS has each rig kind's): W the weights
by ZONES (n, 16), rest and posed the vertices in the mesh's own coordinates:
    zero_weight(W), weak_bones(W), short_bones(bones, height), disjoint_faces(W, start, verts), head_flaps(rest, W, base, top, under, above),
    lower_edges(edges, zone, rest, waist)
    edge_stretch(rest, posed, edges, q=100, least), crack_max(rest, posed, W), head_rigid(rest, posed, M, base)
    joint_region(W, parent, child, names=ZONES), region_edges(edges, mask), joint_collapse(rest, posed, mask, rest_bones, posed_bones),
    collapse_ceiling(deg, skinning)   path B's joint_collapse limit is LIMITS' share of it
    own_limits(height) -> limits            an own rig's (LIMITS['own'], clip_check.py) in metres at its height
    floor_limit(verb, lim), seam_excess(wrap, before, after), seam_worst(values, depth), past_limit(k, v, lim)   the
                                            clip check's floor for a verb, its open loop's pop, its seam's worst bone, a
                                            value past its limit
    seam_detach(rest, posed, zone, seam), seam_gaps(rest, zone, seam), joint_balls(rest, zone, seam, pivots),
    past_ball(p, pivot, ball), shoulder_ball(balls, arm_half)
    seam: each vertex's seam, the zone across it + 1 (0: none), as rig.py saves it (the rig_seam attribute)
A model's own shape keys through the import and the rig (import_model.keys_kept, rig.py; face.py's shape-key route):
    keys_lost(before, after) -> [key]       the keys ({key: farthest move, m}) a step dropped, or flattened (now under
                                            FLAT of their move before)
    key_shift(ref, co) -> [x, y, z]         a key's mean move (m) over the vertices it moves KEY_STILL or more
Tested by tools/blender/test_meshfit.py and the app's scripts/blender-meshfit-test.ts."""
import math

import numpy as np

UNSURE = 0.01               # facing: a toe offset under this much of the height says nothing
NECK = 0.03                 # the neck joint this much of the height below the head base (the spike's head - neck)
H2H_BAND = 0.25             # head_to_height within +-25 % of the style's
STEP = 1.3                  # the head base: a cross-section area this many times another, above or below it
LEG_GAP = 0.005             # landmarks: legs closer than 0.03 of the height: the crotch is where the gap between them
                            # closes, the first slice (this much of the height thick) with a point this close to x 0
TOP = 0.9                   # the head base is searched between the shoulder line and this much of the height: a head
                            # shorter than 10 % of the height (a realistic adult's is about 13 %) is past it, and the
                            # spike's neck + 0.03 H is the fallback
TPOSE = 25                  # arms further below horizontal than this: not a T-pose (the rig paths need one)
HANGING = 1.4               # tpose_angle: the widest slice under this many times the median slice's width: arms not out
ZONES = ('hips', 'spine', 'neck', 'head', 'uarm.L', 'farm.L', 'hand.L', 'uarm.R', 'farm.R', 'hand.R',
         'thigh.L', 'shin.L', 'foot.L', 'thigh.R', 'shin.R', 'foot.R')      # the kit's bones (kit/body.py BONES)
PARENT = {'spine': 'hips', 'neck': 'spine', 'head': 'neck',
          **{f'{b}.{s}': f'{p}.{s}' if p in ('uarm', 'farm', 'thigh', 'shin') else p
             for s in 'LR' for b, p in (('uarm', 'spine'), ('farm', 'uarm'), ('hand', 'farm'),
                                       ('thigh', 'hips'), ('shin', 'thigh'), ('foot', 'shin'))}}
ARM_SPLIT = (0.45, 0.8)     # the elbow and the wrist along the shoulder-to-hand reach (from_landmarks' segments)
HIPS = 0.07                 # the hips bone this much of the height long (from_landmarks')
LOOSE = 0.2                 # a loose piece with this share of its faces outside its majority zone is cut
EPS = 1e-6                  # a corner this close (m) to a cut lies on it (bmesh's bisect distance)
ON = 5e-4                   # head_flaps: a vertex this far (m) above the head base is above it (the neck's cap is on it)
COINCIDENT = 1e-4           # crack_max: vertices this close (m) at rest are one point
KEY_STILL = 1e-5            # a shape key moving a vertex less than this (m) leaves it where it is
FLAT = 0.5                  # keys_lost: a key whose move falls under this share of what it was is flattened
MOVED, BENT = 0.02, 15.0    # path A fails a hip joint this far (m) off the leg line, or a rest leg bent this many degrees
HEAD_CLAMP = 0.15           # path B: from this share of the head above its base up, a vertex is the head's alone
INFLUENCES, LEAST = 6, 0.01 # path B: a vertex keeps its 6 largest weights, none under 0.01 (4 let neighbours keep
                            # different 4th bones at the crotch, and a bent knee tore the edge between them; Blender's
                            # Armature modifier has no limit; a glTF export would need its own 4-influence pass)
FILL = 0.005                # path B: zero-weight vertices are filled from a neighbour up to this share of the vertices
MOST = 0.5                  # bone_extents: a vertex is a bone's with more than this weight on it
# figure_check.py on a path C figure: the measures of the author's skin, reported and never gated (skin_reported())
ON_SKIN = ('sit.thigh_low', 'sit.hanging_foot', 'stand.mesh_top', 'walk.lowest_point', 'eyes.ray_to_face', 'rig.')
JOINT_REGION = 0.1          # a joint's region: the vertices with this weight or more on both its bones
LIMITS = {'rigid_parts': {'zero_weight': 0, 'disjoint_faces': 0, 'head_flaps': 0, 'edge_stretch_max': 1.01,
                          'crack_max': 0.001, 'head_rigid': 0.002, 'seam_detach': 0.02,
                          'penetration_outside_joint': 0.02, 'joint_overlap': None,      # None: reported only
                          'seam_detach_at_bend': None,
                          'penetration_outside_joint_at_bend': 0.04,    # the knees: they meet deeper bent, by design; a ceiling
                          'shoulder_ball': 2.5},                        # the healthy rigs' 1.7 to 2.1, a belly cut off with
                                                                        # the arm 3.5 (#36): what is inside the ball is not gated
          'auto_weights': {'zero_weight': 0, 'disjoint_faces': 0, 'head_flaps': 0, 'weak_bones': 0, 'weak_bones_short': None,
                           'edge_stretch_p999': 2.0, 'edge_stretch_max': None,   # the max reported, with its worst edges
                           'edge_stretch_p99': 1.35, 'crack_max': 0.001, 'head_rigid': 0.002,   # p99s and collapse: by eye,
                           'joint_stretch_p99': 1.8, 'joint_collapse': 0.70,     # #75 (README); a share of collapse_ceiling()
                           'edge_stretch_p99_seated': None, 'joint_stretch_p99_seated': None,
                           'edge_stretch_p99_swing': None, 'joint_stretch_p99_swing': None},
          # an own rig (#76, clip_check.py; own_limits() scales the floor and the drift by the height). The stretch and
          # the collapse are reported (an author's weights, as path C's, #13 Q2), with a WARN past path B's limits: the
          # Fox's low-poly shoulders stretch 2.6 (p99) in its gallop and look right. The floor and the seam are the DoR's
          # but for a gait (walk, run): a game clip's paws roll through the floor plane (the Fox's run -4.3 % of its
          # height, its walk -2.3 %). The slide is the mean planted step's (the Fox's walk rolls each paw 2.5 cm on
          # average, 3.5 cm at worst, at its exact rate), its worst reported
          'own': {'zero_weight': 0, 'edge_stretch_p99': None, 'edge_stretch_p999': None, 'edge_stretch_max': None,
                  'joint_stretch_p99': None, 'joint_collapse': None,     # reported: path B's beside them (WARN)
                  'lowest': -0.02, 'float': 0.03,                        # m at 1.70 m tall: times height / 1.70
                  'lowest_gait': -0.045, 'lowest_gait_cap': -0.03,       # walk and run: a share of the height, never past
                                                                         # the cap (m: at 1.70 m the share is -7.65 cm)
                  'root_drift': 0.05,                                    # a share of the height
                  'loop_seam_deg': 2.0, 'loop_seam_m': 0.01, 'slide': 0.03, 'look_aim': 5.0}}
AT_LEAST = ('joint_collapse',)                          # a limit that is a floor: the value is that or more
IN_JOINT_TEST = ('shoulder_ball', 'joint_stretch_p99', 'joint_collapse', 'joint_stretch_p99_seated', 'joint_stretch_p99_swing')  # rig.py's
SHORT = {'auto_weights': 0.001, 'own': 0.001}   # path B's stretch: only edges this long (m) or longer (a sliver's ratio shows nothing)
WEAK = 0.5                  # weak_bones: a kit bone with no vertex at this weight or more moves nothing of its own
SHORT_BONE = 0.08           # a bone shorter than this share of the height: no vertex at WEAK expected (weak_bones_short)
NOTES = {'weak_bones_short': 'bone shorter than 8% of height: a vertex at 0.5 or more is not expected'}
# Path B's stretch reported apart (the owner's calls), <metric><end>, by APART's end, each with its note:
#   _seated  seated or kneeling (rig.py's sit and kneel bends, figure_check.py's seated and kneeling frames) and _swing,
#            the walk's hip (rig.py's walk hip bends, figure_check.py's walk frames): only edge_stretch_p99 and
#            joint_stretch_p99, and only over the edges both of whose ends ride LOWER bones or rest below the waist
#            (lower_edges); the rest of the body is gated. Every other pose is gated whole, the lie and the crossed arms
#            included
LOWER = ('hips', 'thigh.L', 'shin.L', 'foot.L', 'thigh.R', 'shin.R', 'foot.R')
SEATED_NOTE = 'seated or kneeling stretch at short legs under an apron or skirt; known limit'
SWING_NOTE = 'short-torso chibi: hip swing stretches the seat region'
APART = {'_seated': SEATED_NOTE, '_swing': SWING_NOTE}   # an end, its note
LOCAL = ('_seated', '_swing')                         # the ends split over lower_edges only
# path A's hip and knee joints sit on the leg line, so the sit and the walk come out right, and an apron in their seams
# rides with the legs: their seams part and their parts meet deeper at a bend, by design. Those joints' values are
# reported apart (<metric>_at_bend, noted AT_BEND), in rig.py and in the kit's scene (figure_check.py), which reports
# rig.seam_detach for them all (REPORTED_IN_SCENE)
AT_BEND = {'rigid_parts': {'seam_detach': ('thigh.L', 'thigh.R', 'shin.L', 'shin.R'),
                           'penetration_outside_joint': ('shin.L', 'shin.R')}}
AT_BEND_NOTE = 'rigid parts: capped gap at bend'
REPORTED_IN_SCENE = {'rigid_parts': ('seam_detach',)}
FLAPS = {'rigid_parts': (1.0, 0.0), 'auto_weights': (0.95, HEAD_CLAMP)}   # head_flaps: a head weight under this, above
                                                                         # the head base by this share of the head


def rot_x(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_z(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def surface(verts, tris, n=200000, seed=0):
    """n points on the triangles (verts (k, 3), tris (m, 3) indices), each triangle getting its share by area; the same
    points for the same mesh and seed"""
    v, t = np.asarray(verts, float), np.asarray(tris, int).reshape(-1, 3)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    rng = np.random.default_rng(seed)
    i = rng.choice(len(t), n, p=area / area.sum())
    s, r = np.sqrt(rng.random(n))[:, None], rng.random(n)[:, None]
    return (1 - s) * a[i] + s * (1 - r) * b[i] + s * r * c[i]


def extents(p):
    return np.ptp(p, axis=0)


def _rnd(x, k=4):
    return round(float(x), k)


def _centre_fill(p, h, w, end):
    """The share of the points of the band 2-12 % of the length in from one end of axis h that lie within 3 % of the
    length of the middle of axis w: legs split leave it empty, a head or a body fills it"""
    lo, hi = p[:, h].min(), p[:, h].max()
    n = hi - lo
    d = (p[:, h] - lo) if end == 'lo' else (hi - p[:, h])
    band = p[(d > 0.02 * n) & (d < 0.12 * n)]
    if not len(band):
        return 1.0
    mid = (p[:, w].min() + p[:, w].max()) / 2
    return float(np.mean(np.abs(band[:, w] - mid) < 0.03 * n))


def _widest(p, h, w):
    """Where along axis h the figure is widest along w (the arm line of a T-pose), as a share of the length from lo"""
    lo, hi = p[:, h].min(), p[:, h].max()
    edges = np.linspace(lo, hi, 41)
    k = np.clip(np.digitize(p[:, h], edges) - 1, 0, 39)
    widths = [np.ptp(p[k == j, w]) if np.any(k == j) else 0 for j in range(40)]
    return (int(np.argmax(widths)) + 0.5) / 40


def up_axis(p):
    """The turn about X (degrees) that stands the figure up, and why. Z not the smallest extent: 0 (it stands). Else it
    lies along Y (a Y-up file): the end where the legs split (its middle empty near that end) goes down, +90 when that is
    -Y; when neither end shows a split, the end away from the arm line (the widest place) does"""
    ext = extents(p)
    ev = {'extents': [_rnd(x) for x in ext]}
    if ext[2] > min(ext[0], ext[1]):
        return 0, {**ev, 'by': 'Z is not the smallest extent: standing'}
    fill = {e: _centre_fill(p, 1, 0, e) for e in ('lo', 'hi')}
    ev['centre_fill'] = {k: _rnd(v, 3) for k, v in fill.items()}
    if min(fill.values()) < 0.02 and max(fill.values()) > 0.05:
        legs = 'lo' if fill['lo'] < fill['hi'] else 'hi'
        ev['by'] = 'lying (Z the smallest extent): the legs split at the %sY end' % ('-' if legs == 'lo' else '+')
    else:
        arm = _widest(p, 1, 0)
        legs = 'hi' if arm < 0.5 else 'lo'
        ev.update(arm_line=_rnd(arm, 3), by='lying (Z the smallest extent): no leg split; the arm line is nearer the %sY end' % ('-' if legs == 'hi' else '+'))
    return (90 if legs == 'lo' else -90), ev


def toes(p, axis):
    """How far the feet reach past the legs towards +axis, less how far towards -axis (the heels): positive when the
    toes point +axis; 0 when the figure shows no ankle. Slices 1 % of the height thick, up to 30 % of it, each with its
    extent along axis: the feet are the slices from the floor up to the ankle, the first slice 10 % narrower than the
    widest below it; the legs the slices from there up while each stays within 10 % of the narrowest of them. A foot as
    deep as its leg (a chibi's round foot) shows no ankle"""
    z0, H = p[:, 2].min(), np.ptp(p[:, 2])
    z = p[:, 2] - z0
    rows = []
    for a in np.arange(0, 0.3, 0.01):
        q = p[(z >= a * H) & (z < (a + 0.01) * H), axis]
        if len(q) < 20:
            break
        lo, hi = np.percentile(q, (1, 99))
        rows.append((lo, hi, hi - lo))
    k = next((j for j in range(1, len(rows)) if rows[j][2] < 0.9 * max(r[2] for r in rows[:j])), None)
    if k is None:
        return 0.0
    legs = []
    for r in rows[k:]:
        if legs and r[2] > 1.1 * min(x[2] for x in legs):
            break
        legs.append(r)
    if len(legs) < 2:
        return 0.0
    f_lo, f_hi = min(r[0] for r in rows[:k]), max(r[1] for r in rows[:k])
    a_lo, a_hi = float(np.median([r[0] for r in legs])), float(np.median([r[1] for r in legs]))
    return float((f_hi - a_hi) - (a_lo - f_lo))


def facing(p):
    """The turn about Z (degrees) that makes an upright figure face -Y, and why; None when the toes say nothing. The
    smaller of the X and Y extents is the depth: X sideways (+-90), Y front or back (0, 180)"""
    ext = extents(p)
    axis = 0 if ext[0] < ext[1] else 1
    t = toes(p, axis)
    ev = {'extents': [_rnd(x) for x in ext], 'depth_axis': 'XY'[axis], 'toe_offset': _rnd(t), 'toe_share': _rnd(t / ext[2], 3)}
    if abs(t) < UNSURE * ext[2]:
        return None, {**ev, 'by': 'facing unsure: the toe offset is under %d %% of the height' % round(UNSURE * 100)}
    sign = '+' if t > 0 else '-'
    turn = (-90 if t > 0 else 90) if axis == 0 else (180 if t > 0 else 0)
    return turn, {**ev, 'by': 'the toes point %s%s' % (sign, 'XY'[axis])}


def facing_head(p, head):
    """The turn about Z (degrees) that makes an upright creature face -Y, and why; None when unsure. Its long axis (the
    larger of the X and Y extents) is the one it faces along, the end its head bone (head: its rest head, x y z, in p's
    frame) lies towards is the front. Unsure when the head lies within UNSURE of the height of the box's middle along
    that axis, or further off it across the axis than along it (the long axis and the head disagree)"""
    ext = extents(p)
    axis = 0 if ext[0] > ext[1] else 1
    mid = (p[:, :2].min(0) + p[:, :2].max(0)) / 2
    off = np.asarray(head[:2], dtype=float) - mid
    ev = {'extents': [_rnd(x) for x in ext], 'long_axis': 'XY'[axis], 'head_off': [_rnd(x) for x in off]}
    if abs(off[axis]) < UNSURE * ext[2] or abs(off[1 - axis]) > abs(off[axis]):
        return None, {**ev, 'by': 'facing unsure: the head bone is not towards one end of the long axis'}
    sign = '+' if off[axis] > 0 else '-'
    turn = (-90 if off[axis] > 0 else 90) if axis == 0 else (180 if off[axis] > 0 else 0)
    return turn, {**ev, 'by': 'the head bone is at the %s%s end of the long axis' % (sign, 'XY'[axis])}


# a creature's mesh with no bones (#118, import_model.py --kind creature): it stands on feet, and mirrors itself about a
# vertical plane it faces along
CONTACT = 0.04              # creature_feet: the points within this share of the height of the floor touch it
PATCH = 0.02                # creature_feet: patches of them closer than about this share of the footprint are one foot
STANDS = 4                  # creature_up: the fewest feet an up needs to be sure, or to be used over the importer's
OVERHANG = 1.25             # over_feet: the middle may be this many times as far out as the feet (a big head hangs past them)
MIRROR_CLEAR = 1.25         # creature_facing: the next best mirror plane is this many times worse, or the axis is unsure
MIRROR_APART = 25           # degrees: a plane nearer than this to the best is the same one
MIRROR_SNAP = 3             # degrees: within this of a multiple of 45, that multiple (a turned head or a stride tilts the
                            # measure a degree or two: #96's dog reads 47; files put their models on such an angle)
HEAD_MOST = 0.5             # head_end: this much more of the body's rise at one end (of all that rises above its back)
HEAD_LEAST = 0.02           # head_end: a rise under this share of the trunk says nothing
HEAD_WIDE = 0.35            # head_end: a rise narrower than this share of the trunk's width is a tail
TOE_LEAST = 0.05            # toe_end: toes reach this share of the height past their legs (real animals' 0.063 to 0.133; a
                            # leg leaning 3 to 10 degrees, 0.01 to 0.04)
TOE_EXTRA = 0.005           # toe_end: and are this much of the height longer than them (real animals' 0.008 to 0.029; a
                            # hoof's 0 when it is no wider than its leg)
SOLID = 1e-4                # a mesh thinner than this share of its largest extent is flat
UP_FIRST = 'facing unsure while its up is: settle the up first (%s)'
SIDE = 24                   # the side view's cells, along the axis and up


class Flat(ValueError):
    """a mesh with no thickness: nothing to stand up"""


def _solid(p):
    ext = extents(p)
    if ext.min() <= SOLID * ext.max():
        raise Flat('the mesh is flat (%s): a creature has a body' % ' by '.join('%.3g' % x for x in ext))


def _patches(q, cell):
    """Each 2D point's patch: the points whose square cells touch, one label"""
    ij = np.floor((q - q.min(0)) / cell).astype(np.int64) + 1
    row = int(ij[:, 1].max()) + 2
    key, inv = np.unique(ij[:, 0] * row + ij[:, 1], return_inverse=True)
    edges = []
    for d in (1, row - 1, row, row + 1):
        at = np.minimum(np.searchsorted(key, key + d), len(key) - 1)
        near = np.flatnonzero(key[at] == key + d)
        edges.append(np.c_[near, at[near]])
    return part_labels(len(key), np.vstack(edges))[inv.ravel()]


def creature_feet(p):
    """Where a creature touches the floor: the middle (x, y) of each patch of its lowest points (CONTACT), those under
    a twenty-fifth of them left out: (n, 2)"""
    z = p[:, 2] - p[:, 2].min()
    q = p[z < CONTACT * z.max(), :2]
    lab = _patches(q, PATCH * float(extents(p)[:2].max()))
    return np.array([q[lab == k].mean(0) for k in np.unique(lab) if np.count_nonzero(lab == k) >= 0.04 * len(q)])


def over_feet(feet, centre):
    """Whether something with its centre there (x, y) stands on these feet: they are on every side of it (no half turn
    about it without one), or nearly (OVERHANG)"""
    if len(feet) < 3:
        return False
    mid = feet.mean(0)
    centre = mid + (np.asarray(centre) - mid) / OVERHANG
    a = np.sort(np.arctan2(feet[:, 1] - centre[1], feet[:, 0] - centre[0]))
    return float(np.diff(np.r_[a, a[0] + 2 * math.pi]).max()) < math.pi


def creature_up(p):
    """The turn about X (degrees: 0, 90, -90 or 180) that stands a creature with no bones on its feet, whether that is
    sure, and why. An up fits when separate feet touch the floor on every side of its middle: a creature on its side,
    its back or its nose touches it with a patch or two. It is sure when one up alone fits, on STANDS feet or more. Else
    the importer's own (0) is kept, unsure: no feet to read (a snake, a bird on two legs, one lying down), two ups that
    fit, or three feet only (a raised paw, or a lying one's paws and hip: it may be on its side). Flat: no body"""
    _solid(p)
    seen = {}
    for deg in (0, 90, -90, 180):
        q = p @ rot_x(deg).T
        feet = creature_feet(q)
        seen[deg] = {'feet': len(feet), 'over_feet': over_feet(feet, q[:, :2].mean(0))}
    fits = [d for d, s in seen.items() if s['over_feet'] and s['feet'] >= STANDS]
    ev = {'extents': [_rnd(x) for x in extents(p)], 'stands': {str(d): s for d, s in seen.items()}}
    if len(fits) == 1:
        d = fits[0]
        return d, True, {**ev, 'by': '%d feet on the floor on every side of its middle%s' % (
            seen[d]['feet'], '' if d == 0 else ', and none as the importer left it')}
    why = ('two or more ups stand it on its feet' if fits else 'only three feet touch the floor (a raised paw, or it lies)'
           if seen[0]['over_feet'] else 'no up stands it on separate feet')
    return 0, False, {**ev, 'by': f'up unsure: {why}; the importer\'s is kept'}


def _side(q):
    """The side view of a creature facing along Y (either way): each point's cell in a SIDE x SIDE grid (Y, then up),
    and the points per cell"""
    lo, size = q[:, 1:].min(0), np.maximum(np.ptp(q[:, 1:], axis=0), 1e-12)
    ij = np.minimum(((q[:, 1:] - lo) / size * SIDE).astype(int), SIDE - 1)
    k = ij[:, 0] * SIDE + ij[:, 1]
    return k, np.bincount(k, minlength=SIDE * SIDE)


def _mirror_off(q):
    """How far a creature is from mirroring itself about the vertical plane along Y: the mean distance of its side
    view's cells' middles (in x) from their plane, over the mean distance of its points from it: 0 a mirror, 1 none. A
    mean, not a square, so a turned head or a stride does not carry the plane off"""
    k, n = _side(q)
    ok = n > 10
    mid = np.bincount(k, q[:, 0], SIDE * SIDE)[ok] / n[ok]
    at = np.median(mid)
    return float(np.average(np.abs(mid - at), weights=n[ok]) / max(np.mean(np.abs(q[:, 0] - at)), 1e-12))


def head_end(q, feet):
    """Which end of a creature facing along Y its head is at, by what rises above its back: +1 the -Y end, -1 the +Y
    end, 0 unsure; and the evidence. The back is the usual top of its side view between its first and last feet. What
    rises over it is weighed by its width in x, so a raised tail, long but thin, weighs little against a head; the end
    with HEAD_MOST more of it is the head's, when it is wide enough to be one"""
    k, n = _side(q)
    lo, hi = np.full(SIDE * SIDE, np.inf), np.full(SIDE * SIDE, -np.inf)
    np.minimum.at(lo, k, q[:, 0]); np.maximum.at(hi, k, q[:, 0])
    wide = np.where(n > 0, hi - lo, 0.0).reshape(SIDE, SIDE)               # (along Y, up)
    y0, size = q[:, 1].min(), max(float(np.ptp(q[:, 1])), 1e-12)
    ends = (feet[:, 1].min(), feet[:, 1].max()) if len(feet) > 1 else (y0 + size / 4, y0 + size * 3 / 4)
    a, b = (min(int((y - y0) / size * SIDE), SIDE - 1) for y in ends)
    tops = np.array([np.flatnonzero(c).max() if c.any() else 0 for c in wide[a:b + 1]])
    back = int(np.median(tops)) + 1                                       # a cell to spare: the back's own unevenness
    trunk = wide[a:b + 1, back // 2:back]
    over, mid = np.where(np.arange(SIDE) > back, wide, 0.0), (a + b + 1) / 2
    front = np.arange(SIDE) + 0.5 < mid
    rise = float(over[front].sum()), float(over[~front].sum())
    total, at = sum(rise), front if rise[0] > rise[1] else ~front
    width = float(np.average(over[at], weights=over[at]) / np.median(trunk[trunk > 0])) if total and (trunk > 0).any() else 0.0
    lean = (rise[0] - rise[1]) / total if total else 0.0
    ev = {'back': _rnd((back + 1) / SIDE, 3), 'rise': _rnd(total / max(trunk.sum(), 1e-12), 3), 'lean': _rnd(lean, 3), 'width': _rnd(width, 3)}
    sure = total >= HEAD_LEAST * trunk.sum() and abs(lean) >= HEAD_MOST and width >= HEAD_WIDE
    return (int(np.sign(lean)) if sure else 0), ev


def toe_end(q, feet):
    """Which way a creature facing along Y points its toes: +1 to -Y, -1 to +Y, 0 unsure; and each foot's [offset, extra]
    as shares of the height: how far it reaches past its leg to -Y less to +Y, and how much longer its longest slice is
    than its leg's (None: no foot and leg apart to read, a low creature's). A leg that leans carries its foot along with
    no toe on it, so the toes speak only when every foot says the same, by UNSURE or more, their median offset is
    TOE_LEAST or more, and their median extra TOE_EXTRA: a hoof on a leaning leg is no longer than the leg"""
    H, offs = float(np.ptp(q[:, 2])), []
    h = q[:, 2] - q[:, 2].min()
    for i, f in enumerate(feet):
        reach = min([0.2 * H] + [float(np.linalg.norm(g - f)) / 2 for j, g in enumerate(feet) if j != i])
        out = np.linalg.norm(q[:, :2] - f, axis=1)
        at = lambda a, b: q[(out < reach) & (h >= a * H) & (h < b * H), 1]
        foot, leg = at(0, CONTACT), at(0.1, 0.15)
        whole = np.count_nonzero((h < CONTACT * H) & (out < reach) & (out > 0.9 * reach)) < 0.02 * len(foot)   # not cut off
        if len(foot) < 20 or len(leg) < 20 or not whole:
            offs.append(None)
            continue
        (f0, f1), (l0, l1) = np.percentile(foot, (2, 98)), np.percentile(leg, (2, 98))
        long = [float(np.ptp(np.percentile(s, (2, 98)))) if len(s) >= 20 else 0.0
                for s in (at(a, a + 0.02) for a in (0, 0.02, 0.04, 0.06, 0.1, 0.12, 0.14))]
        offs.append([_rnd(((l0 - f0) - (f1 - l1)) / H, 3), _rnd((max(long[:4]) - max(long[4:])) / H, 3)])
    if len(offs) < 2 or None in offs:
        return 0, offs
    ways = {0 if abs(o) < UNSURE else int(np.sign(o)) for o, _ in offs}
    off, extra = np.median(np.abs([o for o, _ in offs])), np.median([e for _, e in offs])
    return (ways.pop() if len(ways) == 1 and off >= TOE_LEAST and extra >= TOE_EXTRA else 0), offs


def half_turn(deg):
    """The turn half a turn from deg, in (-180, 180]"""
    return deg - 180 if deg > 0 else deg + 180


def apart(a, b):
    """How far turn a is from turn b, in [-180, 180)"""
    return (a - b + 180) % 360 - 180


def creature_end(head, toes, turn):
    """(turn or the half turn from it, sure, why) from the end the head is at and the end the toes point to (+1: what
    turn brings to -Y, -1 the other end, 0 unsure). Sure only by the toes, when the head does not contradict them: what
    rises at one end may be a raised bushy tail (a skunk's), so the head alone is a guess (a horse's hooves say
    nothing), and with neither the smaller turn is"""
    way = toes or head or (1 if abs(turn) <= 90 else -1)
    deg = turn if way > 0 else half_turn(turn)
    if toes and head and toes != head:
        return deg, False, 'facing unsure: its toes point one way and what rises above its back is at the other end (the toes are used)'
    if toes:
        return deg, True, 'its toes point there' + (' and its head rises above its back there' if head else '')
    if head:
        return deg, False, 'faced by its raised head (no toes to confirm it)'
    return deg, False, 'facing unsure: no toes and nothing rising above its back say which end is the front'


def creature_facing(p, up_sure=True):
    """The turn about Z (degrees) that makes an upright creature with no bones face -Y, whether that is sure, and why.
    Its axis: the vertical plane it mirrors itself about (its longest way across is not it for a bird with its wings
    out, or a dog as wide at the ears as it is long), at any angle. Its front: the end its toes point to (toe_end) and
    its head rises at (head_end): creature_end. Never sure while the up is not (up_sure): it was read standing up so. (None, False, why) when no plane is clearly the best: there is no axis to guess from"""
    _solid(p)
    p = p[::max(1, len(p) // 50000)]
    off = lambda deg, q=p: _mirror_off(q @ rot_z(-deg).T)                   # deg: the heading, from -Y towards +X
    coarse = {d: off(d) for d in range(0, 180, 3)}
    best = min(coarse, key=coarse.get)
    apart = lambda d: min(abs(d - best), 180 - abs(d - best))
    far = min((d for d in coarse if apart(d) > MIRROR_APART), key=coarse.get)
    fine = {d: off(d) for d in np.arange(best - 3, best + 3.01, 0.5)}
    head = min(fine, key=lambda d: (fine[d], abs(d - best)))
    snap = 45 * round(head / 45)
    turn = -(snap if abs(head - snap) <= MIRROR_SNAP else float(head))
    ev = {'extents': [_rnd(x) for x in extents(p)],
          'mirror': {'heading': float(head), 'off': _rnd(fine[head], 3), 'next': _rnd(coarse[far], 3), 'next_heading': far}}
    if coarse[far] < MIRROR_CLEAR * coarse[best]:
        by = 'facing unsure: it mirrors itself about more than one way across, so it has no clear axis'
        return None, False, {**ev, 'by': by if up_sure else UP_FIRST % by}
    q = p @ rot_z(turn).T
    feet = creature_feet(q)
    (h, over), (t, offs) = head_end(q, feet), toe_end(q, feet)
    deg, sure, by = creature_end(h, t, turn)
    return deg, sure and up_sure, {**ev, 'head': over, 'toes': offs, 'by': by if up_sure else UP_FIRST % by}


PLANTED = 0.02              # planted_stride: a foot within this share of the height of its lowest is on the floor
STILL = 1e-4                # planted_stride: a foot moving less than this share of the height a frame stays put
FEET_LOW = 0.1              # up_bones: every foot within this share of the extent of the bottom
HEAD_UP = 0.2               # up_bones: the head at least this share of the extent above the feet


def frame_span(f0, f1):
    """an action's frame range (Blender's floats) as the whole frames its clip is sampled at, first and last, rounded:
    the clip's facts (frames) and its samples agree (a range ending at 27.6 is 28 frames apart, not 27)"""
    return int(round(f0)), int(round(f1))


def planted_stride(tails, height, cycle=None):
    """An in-place walk's metres per cycle: the ground passes under a planted foot at the walk's speed, so each foot's
    move along Y per frame while it is on the floor (within PLANTED of the height of its lowest), its median, times the
    frames of the cycle (cycle: how many frames apart its loop point is from its first; default the frames given less
    one, the last frame the first's pose). tails: (frames, feet, 3). A foot that stays put (its median move under STILL
    of the height a frame: a foot that never steps, a tail tip) says nothing. The feet's median; None when no foot moves
    on the floor for two frames in a row, or the feet disagree on the way (some forward, some back)"""
    T = np.asarray(tails, dtype=float)
    speeds = []
    for k in range(T.shape[1]):
        z, y = T[:, k, 2], T[:, k, 1]
        down = z <= z.min() + PLANTED * height
        dy = [y[i + 1] - y[i] for i in range(len(y) - 1) if down[i] and down[i + 1]]
        if dy and abs(float(np.median(dy))) >= STILL * height:
            speeds.append(float(np.median(dy)))
    if not speeds or (min(speeds) < 0 < max(speeds)):
        return None
    return abs(float(np.median(speeds))) * (T.shape[0] - 1 if cycle is None else cycle)


FEET = 0.1                  # foot_names: a leaf bone whose lower end is within this share of the height of the floor
FOOT_WORDS = ('foot', 'feet', 'paw', 'hoof', 'toe')     # foot_names: a leaf bone with one of these words is a foot


EYES_BAND = (0.1, 0.25)     # an own rig's eyes guess: the band of head vertices this share of the head's height and width about the eyes' height and the middle
EYES_GAP = 0.05             # the guess this share of the head's size off its surface: a WARN asking for a look


def eyes_guess(p):
    """An own rig's eyes guess (#76) from its head's vertices p (n, 3; the kit's frame, facing -Y): two thirds up the
    head, in its middle, at the front of the band of vertices within EYES_BAND of that height and of the middle (so a
    snout below or ears above don't carry it into the air); with no vertex in the band, the front of them all. Returns
    ((x, y, z), whether the band gave it)"""
    p = np.asarray(p, dtype=float)
    z = p[:, 2].min() + 2 / 3 * np.ptp(p[:, 2]); x = (p[:, 0].min() + p[:, 0].max()) / 2
    band = p[(np.abs(p[:, 2] - z) <= EYES_BAND[0] * np.ptp(p[:, 2])) & (np.abs(p[:, 0] - x) <= EYES_BAND[1] * np.ptp(p[:, 0]))]
    y = band[:, 1].min() if len(band) else p[:, 1].min()
    return (float(x), float(y), float(z)), bool(len(band))


def foot_names(leaves, height=None):
    """An own rig's feet (#76), by name: the leaf bones with a word of FOOT_WORDS, and those named hand whose lower end
    is within FEET of the height of the floor at rest (a quadruped's front paw; an upright creature's raised hand is
    not); with neither, the leaves within FEET of the floor. leaves: {name: (its name's lower-case words, its lower
    end's z at rest in the kit's frame, or None)}; height None (no kit frame yet): the named ones, the hands only when
    nothing else is named"""
    low = lambda z: z is not None and height is not None and z < FEET * height
    named = sorted(n for n, (w, _) in leaves.items() if set(w) & set(FOOT_WORDS))
    hands = sorted(n for n, (w, z) in leaves.items() if 'hand' in w and (low(z) if height is not None else not named))
    if named or hands:
        return sorted(named + hands)
    return sorted(n for n, (_, z) in leaves.items() if low(z))


def up_bones(p, feet, head):
    """An own rig's up (#76): the turn about X (degrees: 0, 90, -90 or 180) that puts its feet lowest and its head above
    them, and why; None when no turn does (or there are no feet or no head: the importer's up is kept). p: the mesh's
    points; feet: each foot bone's two ends, (n, 2, 3) (the lower one under each turn counts); head: its head bone's
    head; all in the file's frame. Of the turns that do, the importer's own (0) first: a long, low creature (a lizard,
    Z its smallest extent) is not stood on its end"""
    if feet is None or not len(feet) or head is None:
        return None, {'by': 'no feet or no head bone named: the importer\'s up'}
    feet, head = np.asarray(feet, dtype=float).reshape(len(feet), -1, 3), np.asarray(head, dtype=float)
    fits = {}
    for deg in (0, 90, -90, 180):
        R = rot_x(deg)
        z, fz, hz = (p @ R.T)[:, 2], (feet @ R.T)[:, :, 2].min(axis=1), (R @ head)[2]
        span = float(np.ptp(z))
        if fz.max() <= z.min() + FEET_LOW * span and hz >= fz.mean() + HEAD_UP * span:
            fits[deg] = {'feet_top': _rnd((fz.max() - z.min()) / span, 3), 'head_up': _rnd((hz - fz.mean()) / span, 3)}
    if not fits:
        return None, {'by': 'no turn puts the feet lowest and the head above them: the importer\'s up', 'feet': len(feet)}
    deg = next(d for d in (0, 90, -90, 180) if d in fits)
    return deg, {'by': 'the feet lowest and the head above them', 'fits': {str(d): v for d, v in fits.items()}}


def _slices(z, lo, hi, dz):
    """Slice edges from hi down to lo, dz apart: [(top, bottom)]"""
    k = max(1, int(round((hi - lo) / dz)))
    tops = hi - dz * np.arange(k)
    return [(t, t - dz) for t in tops]


def _area(q):
    if len(q) < 20:
        return None
    x0, x1 = np.percentile(q[:, 0], (1, 99))
    y0, y1 = np.percentile(q[:, 1], (1, 99))
    return float((x1 - x0) * (y1 - y0))


def head_base(p, L):
    """The head base by the cross-section area (x extent by y extent of each slice, the arms left out) from the top down:
    the top of the narrowest run of slices between the shoulder line and TOP of the height, when the head above it is
    clearly bigger (STEP times): a run that widens again below is the neck notch, else the step at the bottom of a head
    box. A head box narrower than the body under it: the biggest step of the area there (STEP times). (None, why) when
    the profile shows neither"""
    H, sx, hx = L['H'], L['shoulder_x'], L['hand_x']
    ax, z = np.abs(p[:, 0]), p[:, 2]
    outer = z[ax > (sx + hx) / 2]
    if len(outer):
        a_lo, a_hi = np.percentile(outer, (2, 98))
        a_hi += 0.25 * (hx - sx) * math.tan(math.radians(25)) if hx > sx else 0
        p = p[~((ax > sx) & (z >= a_lo) & (z <= a_hi))]
    dz = 0.005 * H
    prof = [(t, b, _area(p[(p[:, 2] < t) & (p[:, 2] >= b)])) for t, b in _slices(p[:, 2], L['arm_z'], H, dz)]
    prof = [(t, b, a) for t, b, a in prof if a is not None]
    win = [i for i, (t, b, a) in enumerate(prof) if b >= L['arm_z'] and t <= TOP * H]
    if not win:
        return None, 'no slices between the shoulder line and %d %% of the height' % round(TOP * 100)
    ok = lambda z_: L['arm_z'] + 0.01 * H < z_ < 0.95 * H
    i = min(win, key=lambda j: prof[j][2])
    a_min = prof[i][2]
    top = i
    while top - 1 in win and prof[top - 1][2] <= 1.1 * a_min:
        top -= 1
    head = max((a for _, _, a in prof[:top]), default=0)
    if head >= STEP * a_min and ok(prof[top][0]):
        below = [prof[j][2] for j in win if j > i]
        return float(prof[top][0]), 'neck notch' if below and max(below) > 1.1 * a_min else 'head box step'
    # a head box narrower than the body under it: the biggest step between the 3 slices above and the 3 below
    mean = lambda js: float(np.mean([prof[j][2] for j in js]))
    steps = [(max(mean(range(j - 3, j)) / mean(range(j, j + 3)), mean(range(j, j + 3)) / mean(range(j - 3, j))), j)
             for j in win if j >= 3 and j + 3 <= len(prof)]
    ratio, j = max(steps, default=(0, None))
    if ratio >= STEP and ok(prof[j][0]):
        return float(prof[j][0]), 'head box step'
    return None, 'no neck notch and no head box step'


def leg_gap_top(p, H, top):
    """Where the gap between the legs closes: up from the ankle (0.06 of the height) to top, the first slice (LEG_GAP of
    the height) with a point within LEG_GAP of the height of x 0, after one without; None when no gap shows below top"""
    step, gap = LEG_GAP * H, False
    for z in np.arange(0.06 * H, top, step):
        x = np.abs(p[(p[:, 2] >= z) & (p[:, 2] < z + step), 0])
        if not len(x):
            continue
        if x.min() >= step:
            gap = True
        elif gap:
            return float(z)
    return None


def landmarks(p):
    """Joint places on a T-pose figure facing -Y, its left at +X, feet on z 0, x centred (import_model.py makes it so):
    rig_fit.landmarks' (the spike's), with the head base found by head_base(). head_by says how: 'neck notch', 'head box
    step', or 'fallback' (the spike's neck + 0.03 H)"""
    p = np.asarray(p, float)
    H = float(p[:, 2].max())
    ax = np.abs(p[:, 0])
    half = float(ax.max())
    arms = p[ax > 0.75 * half]
    arm_z, arm_y = float(np.median(arms[:, 2])), float(np.median(arms[:, 1]))
    band = p[(p[:, 2] > arm_z - 0.12 * H) & (p[:, 2] < arm_z - 0.04 * H)]
    sh = float(np.percentile(np.abs(band[:, 0]), 95)) if len(band) else 0.35 * half
    if sh > 0.5 * half:      # thick arms (chibi): the band is arm, not torso; take the widest x that reaches down the body
        body = p[(p[:, 2] > H * 0.1) & (p[:, 2] < arm_z)]
        low_z = (arm_z + 0.15 * H) / 2
        edges = np.linspace(0, half, 80)
        for a, b in zip(edges[:-1], edges[1:]):
            s = body[(np.abs(body[:, 0]) >= a) & (np.abs(body[:, 0]) < b)]
            if len(s) and s[:, 2].min() > low_z:
                sh = float(a)
                break
    back = p[(ax < 0.03 * H) & (p[:, 1] > np.median(p[:, 1]))]
    crotch = float(back[:, 2].min()) if len(back) else 0.45 * H
    if crotch < 0.12 * H:    # the back's middle reaches the feet: legs close together, or none apart (a chibi's, an apron)
        crotch = leg_gap_top(p, H, arm_z - 0.15 * H) or crotch
    crotch = min(max(crotch, 0.12 * H), arm_z - 0.15 * H)
    legs = p[p[:, 2] < 0.25 * crotch]
    shins = p[(p[:, 2] > 0.04 * H) & (p[:, 2] < max(0.25 * crotch, 0.1 * H))]     # above the feet: the ankle line
    leg_x = float(np.median(np.abs(legs[:, 0]))) if len(legs) else 0.1 * H
    leg_y = float(np.median(shins[:, 1])) if len(shins) else 0.0
    toe_y = float(legs[:, 1].min()) if len(legs) else leg_y - 0.08 * H
    hip = crotch + 0.03 * H
    L = {'H': H, 'arm_z': arm_z, 'arm_y': arm_y, 'shoulder_x': sh, 'hand_x': half, 'crotch': crotch, 'hip': hip,
         'ankle': 0.06 * H, 'knee': (hip + 0.06 * H) / 2, 'leg_x': leg_x, 'leg_y': leg_y, 'toe_y': toe_y}
    base, how = head_base(p, L)
    if base is None:
        neck, base, how = arm_z + 0.04 * H, arm_z + 0.07 * H, 'fallback'
    else:
        neck = max(arm_z, base - NECK * H)
    L.update(neck=neck, head=base, head_by=how)
    L.update(head_to_height=round(head_to_height(L), 3), leg_to_height=round(hip / H, 3))
    return L


def bands(p, L):
    """L with the band widths from_landmarks takes: thigh_r, the back of the thigh behind the hip joint (max y - leg_y of
    the points between knee and crotch within the leg's x: seated, it is what rests on the cushion), and the torso's half
    width and half depth, halfway up it"""
    v = np.asarray(p, float)
    H_ = L['H']
    ax = np.abs(v[:, 0])
    thigh = v[(v[:, 2] > L['knee']) & (v[:, 2] < L['crotch']) & (np.abs(ax - L['leg_x']) < 0.5 * L['leg_x'])]
    mid = (np.abs(v[:, 2] - (L['hip'] + L['arm_z']) / 2) < 0.02 * H_) & (ax < L['shoulder_x'])
    out = dict(L)
    if len(thigh):
        out['thigh_r'] = float(thigh[:, 1].max()) - L['leg_y']
    if mid.any():
        out.update(half_width=float(ax[mid].max()), half_depth=float(np.ptp(v[mid][:, 1])) / 2)
    return out


def bone_extents(rest, W, bones, most=MOST):
    """each kit bone's extents (m) in the rest pose, over the vertices with more than `most` of their weight on it (as
    figure_check.py's group_parts takes a bone's): from the bone's line (head to tail) to the farthest of them,
    perpendicular to it along the rest pose's axes (front -Y, back +Y, left +X, right -X, up +Z, down -Z), and along it
    past its head and past its tail; each 0 when no vertex is that side, and vertices, how many. A vertex shared so that no
    bone has more than `most` of it is no bone's (figure_check.py still measures it: the lowest point lying). rest: (n, 3); W: (n, 16)
    by ZONES; bones: {bone: (head, tail)} in the same coordinates (the record's). rig.py --extents writes them; kit/body.py
    reads them (EXTENT_KEYS)"""
    rest, out = np.asarray(rest, float), {}
    for k, b in enumerate(ZONES):
        h, t = np.asarray(bones[b][0], float), np.asarray(bones[b][1], float); n = np.linalg.norm(t - h); d = (t - h) / n
        p = rest[W[:, k] > most] - h; a = p @ d; r = p - np.outer(a, d)
        top = lambda x: _rnd(max(0.0, float(x.max())) if len(x) else 0.0, 5)
        out[b] = dict(front=top(-r[:, 1]), back=top(r[:, 1]), left=top(r[:, 0]), right=top(-r[:, 0]), up=top(r[:, 2]), down=top(-r[:, 2]),
                      past_head=top(-a), past_tail=top(a - n), vertices=int(len(p)))
    return out


def kit_shares(G, names, kit_of, deform):
    """(n, 16) by ZONES: the share of each vertex's weight each kit bone has, from a mesh's own vertex groups. G: (n, groups)
    their weights, names theirs in order; kit_of: {a rig's bone: the kit bone it rides} (kit/cast.py kit_of()). As the
    Armature modifier weighs them: only the groups of the rig's deform bones (deform) count, and their sum is made 1. A
    vertex on none of them is not deformed, it stays with the figure: the hips'"""
    G, W = np.asarray(G, float), np.zeros((len(G), len(ZONES)))
    for i, name in enumerate(names):
        if name in deform:
            W[:, ZONES.index(kit_of[name])] += G[:, i]
    total = W.sum(1)
    W[total <= 0, ZONES.index('hips')] = 1.0
    return W / np.where(total > 0, total, 1.0)[:, None]


def lie_float(low, height):
    """The most a lying figure's lowest point (low, m) may stand above the floor at its height, an own rig's float limit
    (own_limits()), when low is past it; else None. figure_check.py prints a WARN for it, never a fail"""
    lim = own_limits(height)['float']
    return lim if low > lim else None


def skin_reported(name, extents, eyes=None):
    """Why figure_check.py reports a path C figure's measure and does not gate it (one phrase), or None: it is gated, as on
    paths A, B and D. The author's skin is reported (ON_SKIN, #13 Q2); its contacts the kit plans from the version's
    extents (the lies' lowest points, the lap's hands) are reported only for a version without check/extents.json, and
    the ray from its eyes to its face only for one whose eyes face.py has not measured on the face (eyes: face.eyes_of())"""
    if name == 'eyes.ray_to_face' and eyes:
        return None
    if name.startswith(ON_SKIN):
        return 'the author\'s skin (#13 Q2)'
    contact = (name.startswith('lie.') and name.endswith('_lowest')) or (name.startswith('hands.lap_') and name.endswith('_to_thigh_top'))
    return 'the version has no check/extents.json: rig.py --extents measures it' if contact and not extents else None


def tpose_angle(p, L):
    """The arm line's angle below horizontal, in degrees, as the spike's glb_facts.pose measured it: a line through the
    mean height of six slices by distance of the arm points, so a mitten or a sleeve does not tilt it. The arm points are
    those from 60 % to 85 % of the half span (short of the hand's end, whose cut tilts a slice), above 15 % of the height
    and below the head base (a chibi's head reaches past 60 %). 90 when the arms are not out: the widest slice of the
    body under HANGING times the median slice's width (hanging arms fill every slice)"""
    v = np.asarray(p, float)
    H, half = L['H'], L['hand_x']
    ax, z = np.abs(v[:, 0]), v[:, 2]
    widths = [np.percentile(ax[(z >= a) & (z < a + 0.02 * H)], 99) for a in np.arange(0.1, 0.9, 0.02) * H
              if np.count_nonzero((z >= a) & (z < a + 0.02 * H)) >= 20]
    if not widths or max(widths) < HANGING * float(np.median(widths)):
        return 90.0
    arms = (ax > 0.6 * half) & (ax < 0.85 * half) & (z > 0.15 * H) & (z < L['head'])
    if np.count_nonzero(arms) < 50:
        return 90.0
    ad, az = ax[arms], z[arms]
    edges = np.linspace(ad.min(), ad.max(), 7)
    keep = [((ad >= a) & (ad <= b)) for a, b in zip(edges, edges[1:])]
    mids = [(a + b) / 2 for (a, b), k in zip(zip(edges, edges[1:]), keep) if k.any()]
    zs = [az[k].mean() for k in keep if k.any()]
    slope = np.polyfit(mids, zs, 1)[0]
    return round(math.degrees(math.atan(-slope)), 1)


def head_to_height(L):
    return (L['H'] - L['head']) / L['H']


def rig_check(check, record, new, want, band):
    """checks.proportions of a character on a rig of its own (path C): the import's check, unless it had found no T-pose to measure (tall ears taken
    for a neck, an A-pose: record, its proportions, is None). Then the record made from the rig's own joints (new) is judged in its place, by the
    share of its height above the head's base, within band of the style's (want; None: a style that asks for none)"""
    if record is not None: return check
    top = new['head_top']; share = (top - new['bones']['head'][0][2]) / top; return 'pass' if not want or abs(share / want - 1) <= band else 'fail'


def parts(n, edges):
    """The connected pieces of a mesh of n vertices joined by edges [(a, b)]; a vertex on no edge is a piece of its own"""
    return int(len(np.unique(part_labels(n, edges))))


ISLAND_SHARE = 0.01                 # islands(): a loose piece under this share of the mesh's vertices (#96's: 0.55 %)
ISLAND_GAP = 0.01                   # islands(): and farther than this share of the mesh's largest extent from the body


def islands(v, edges, share=ISLAND_SHARE, gap=ISLAND_GAP):
    """The small loose pieces away from the body (a generator's stray bits: Tripo's dog had one at its paws, #96): each
    connected piece but the largest (the body) with under share of the vertices whose nearest vertex is more than gap
    of the mesh's largest extent from the body's. (their vertex indices sorted, [{vertices, off}] each, off its gap as a
    share of that extent, first its smallest vertex index). A small piece on or close to the body (an eye, a nose, a
    collar) is kept"""
    v = np.asarray(v, float)
    lab = part_labels(len(v), edges)
    ids, counts = np.unique(lab, return_counts=True)
    body = v[lab == ids[np.argmax(counts)]]
    size = float(np.ptp(v, 0).max()) or 1.0
    drop, pieces = [], []
    for i, c in zip(ids, counts):
        if i == ids[np.argmax(counts)] or c >= share * len(v):
            continue
        at = np.flatnonzero(lab == i)
        off = min(float(np.sqrt(((body - q) ** 2).sum(1)).min()) for q in v[at]) / size
        if off > gap:
            drop.append(at)
            pieces.append({'first': int(at[0]), 'vertices': int(c), 'off': round(off, 4)})
    return (np.sort(np.concatenate(drop)) if drop else np.empty(0, int)), pieces


LIFT_MIN = 0.001                    # floor_lift(): a clip this far under the floor (m) or more is lifted


def floor_lift(lowest, least=LIFT_MIN):
    """The lift (m) that stands a clip on the floor: minus its lowest point (lowest: per frame, m) when that is more than
    least under it, else 0 (a clip on or above the floor is left)"""
    low = min(lowest, default=0.0)
    return round(-float(low), 4) if low < -least else 0.0


def lifted(point, lift):
    """A rest point [x, y, z] (an own rig's look.eyes) lifted with the root by lift (m)"""
    return [point[0], point[1], round(float(point[2]) + lift, 4)]


def part_labels(n, edges):
    """Each vertex's connected piece, named by the smallest vertex index in it"""
    lab = np.arange(n)
    e = np.asarray(edges, int).reshape(-1, 2)
    while len(e):
        m = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
        new = lab.copy()
        np.minimum.at(new, e[:, 0], m)
        np.minimum.at(new, e[:, 1], m)
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    return lab


# ---------------------------------------------------------------- rig path A: the zones and the cuts
def arm_band(p, L):
    """The upper arm's z spread, the 2nd and 98th percentiles of the points 10 % to 40 % of the shoulder-to-hand reach
    out, above the hips bone and below the head base; None with none"""
    v = np.asarray(p, float)
    ax, z = np.abs(v[:, 0]), v[:, 2]
    sx, r = L['shoulder_x'], L['hand_x'] - L['shoulder_x']
    band = v[(ax > sx + 0.1 * r) & (ax < sx + 0.4 * r) & (z >= L['hip'] + HIPS * L['H']) & (z < L['head'])]
    return tuple(float(x) for x in np.percentile(band[:, 2], (2, 98))) if len(band) >= 20 else None


def clearance(p, L):
    """L for path A: a rigid arm turned down about a joint at the torso's edge digs into it by its half thickness in z
    (the plane it hangs in), so the shoulder joint moves out by that much (arm_half); torso_x keeps the shoulder line,
    where the arm is cut off, and head_x is the head's half width (its widest x above a third of the way up it, within
    0.1 of the height of the shoulder line, so a raised arm is never head; 0.02 of the height to spare): above the head
    base, past it is arm"""
    v = np.asarray(p, float)
    lo, hi = arm_band(v, L) or (L['arm_z'], L['arm_z'])
    up = v[(v[:, 2] >= L['head'] + (L['H'] - L['head']) / 3) & (np.abs(v[:, 0]) < L['shoulder_x'] + 0.1 * L['H'])]
    head_x = float(np.abs(up[:, 0]).max()) + 0.02 * L['H'] if len(up) else L['shoulder_x']
    return dict(L, torso_x=L['shoulder_x'], arm_half=(hi - lo) / 2, head_x=head_x, shoulder_x=L['shoulder_x'] + (hi - lo) / 2)


def zone_tree(L):
    """Path A's zones as a tree of cuts, (axis, at, below, at or above), down to a bone; axis 'z', 'x' or '|x|' (the
    arms' side by the sign of x). The head is everything from the head base up (the whole head box rides it); the legs
    everything below the hip joint (the cut on the joint, so a bent thigh keeps its seam), each side by x, cut at the
    knee and the ankle; the arms everything out from the shoulder line (torso_x) above the hips bone, cut at the elbow
    and the wrist where from_landmarks' segments end; then the neck from the neck joint, the hips bone and the spine"""
    s = L['shoulder_x']
    elbow, wrist = (s + f * (L['hand_x'] - s) for f in ARM_SPLIT)
    leg = lambda d: ('z', L['knee'], ('z', L['ankle'], 'foot' + d, 'shin' + d), 'thigh' + d)
    arm = lambda d: ('|x|', elbow, 'uarm' + d, ('|x|', wrist, 'farm' + d, 'hand' + d))
    arms = ('x', 0.0, arm('.R'), arm('.L'))
    return ('z', L['head'],
            ('z', L['hip'],
             ('x', 0.0, leg('.R'), leg('.L')),
             ('z', L['hip'] + HIPS * L['H'], 'hips', ('|x|', L.get('torso_x', s), ('z', L['neck'], 'spine', 'neck'), arms))),
            ('|x|', max(L.get('torso_x', s), L.get('head_x', 0.0)), 'head', arms))


def _along(axis, p):
    return p[:, 2] if axis == 'z' else (np.abs(p[:, 0]) if axis == '|x|' else p[:, 0])


def rigid_zones(p, L, tree=None):
    """Each point's zone, an index into ZONES"""
    p = np.asarray(p, float).reshape(-1, 3)
    out = np.empty(len(p), int)

    def walk(node, idx):
        if isinstance(node, str):
            out[idx] = ZONES.index(node)
            return
        axis, at, lo, hi = node
        up = _along(axis, p[idx]) >= at
        walk(lo, idx[~up])
        walk(hi, idx[up])
    walk(tree or zone_tree(L), np.arange(len(p)))
    return out


def faces(v, start, verts):
    """Each face's (verts[start[f]:start[f + 1]]) middle, unit normal (Newell's), area, and its corners' z spread"""
    v, start, verts = np.asarray(v, float), np.asarray(start), np.asarray(verts)
    k = np.diff(start)
    f = np.repeat(np.arange(len(k)), k)
    nxt = verts[start[f] + (np.arange(len(verts)) - start[f] + 1) % k[f]]
    mid, n = np.zeros((len(k), 3)), np.zeros((len(k), 3))
    np.add.at(mid, f, v[verts])
    np.add.at(n, f, np.cross(v[verts], v[nxt]))
    size = np.linalg.norm(n, axis=1)
    z = v[verts][:, 2]
    spread = np.maximum.reduceat(z, start[:-1]) - np.minimum.reduceat(z, start[:-1])
    return mid / k[:, None], n / np.maximum(size, 1e-12)[:, None], size / 2, spread


def snap_head(v, start, verts, L, window=0.0075):
    """L with the head base moved down onto the whole head box's underside. The area profile's base is the top of the
    narrowest run of slices (0.005 of the height each), so a head box's lower rim can reach a slice below it, and a
    decimated rim is never one level. The base goes onto the flat level (the most area of faces flat in z) within window
    of the height under it (the top of the body the head stands on, or the box's lower face), else one slice down.
    head_snap says how far (negative: down)"""
    mid, n, area, spread = faces(v, start, verts)
    z = mid[:, 2]
    flat = (np.abs(n[:, 2]) > 0.95) & (spread < 1e-4) & (z >= L['head'] - window * L['H']) & (z <= L['head'] + EPS)
    if flat.any():
        keys, inv = np.unique(np.round(z[flat] / COINCIDENT).astype(np.int64), return_inverse=True)
        to = float(keys[np.argmax(np.bincount(inv.ravel(), weights=area[flat]))] * COINCIDENT)
    else:
        to = L['head'] - 0.005 * L['H']
    return dict(L, head=to, head_snap=to - L['head'])


def face_zones(v, start, verts, L, tree=None):
    """(zone, axis, at) per face (verts[start[f]:start[f + 1]]): its zone, or -1 when it lies across a cut, and then the
    cut, the first one down the tree (axis 0 x or 2 z, at; a face across x = 0 at a cut by |x| is cut at x = 0 first).
    A corner within EPS of a cut lies on it (bmesh's bisect leaves it so); a face that lies on a cut goes with the solid
    behind it (its normal says which side: the top of the body under the head with the body)"""
    v, start, verts = np.asarray(v, float), np.asarray(start), np.asarray(verts)
    k = np.diff(start)
    c = np.full((len(k), int(k.max(initial=1)), 3), np.nan)
    f = np.repeat(np.arange(len(k)), k)
    c[f, np.arange(len(verts)) - start[f]] = v[verts]
    mid, n = faces(v, start, verts)[:2]
    zone, axis_, at_ = np.full(len(k), -1), np.full(len(k), -1), np.zeros(len(k))

    def walk(node, idx):
        if isinstance(node, str):
            zone[idx] = ZONES.index(node)
            return
        axis, at, lo, hi = node
        x, side = c[idx][..., 2 if axis == 'z' else 0], np.where(mid[idx, 0] < 0, -1.0, 1.0)
        d = (np.abs(x) if axis == '|x|' else x) - at
        nn = n[idx, 2] if axis == 'z' else n[idx, 0] * (side if axis == '|x|' else 1.0)
        up, down = (d > EPS).any(1), (d < -EPS).any(1)
        across = up & down
        if across.any():
            j = idx[across]
            axis_[j] = 2 if axis == 'z' else 0
            if axis == '|x|':
                both = (c[j][..., 0] > EPS).any(1) & (c[j][..., 0] < -EPS).any(1)
                at_[j] = np.where(both, 0.0, side[across] * at)
            else:
                at_[j] = at
        on = ~up & ~down
        walk(lo, idx[~across & (down | on & (nn >= 0))])
        walk(hi, idx[~across & (up | on & (nn < 0))])
    walk(tree or zone_tree(L), np.arange(len(k)))
    return zone, axis_, at_


def cuts(L, tree=None):
    """Every cut of the tree as a plane, [(axis 0 for x or 2 for z, at)] (a cut by |x| on both sides)"""
    out, todo = set(), [tree or zone_tree(L)]
    while todo:
        node = todo.pop()
        if isinstance(node, str):
            continue
        axis, at = node[0], float(node[1])
        out |= {(2, at)} if axis == 'z' else {(0, at), (0, -at)} if axis == '|x|' else {(0, at)}
        todo += [node[2], node[3]]
    return sorted(out)


def _path(node, name):
    """[(node, branch 2 or 3)] from the root down to the leaf name, or None"""
    if isinstance(node, str):
        return [] if node == name else None
    for k in (2, 3):
        rest = _path(node[k], name)
        if rest is not None:
            return [(node, k)] + rest
    return None


def seam_plane(a, b, L, tree=None):
    """The plane zones a and b (names) meet on, where their paths down the tree part: (axis 0 for x or 2 for z, at)"""
    t = tree or zone_tree(L)
    for (node, ka), (_, kb) in zip(_path(t, a), _path(t, b)):
        if ka != kb:
            axis, at = node[0], float(node[1])
            if axis == '|x|':
                return 0, at if '.L' in a + b else -at
            return (2 if axis == 'z' else 0), at
    raise ValueError(f'{a} and {b} are one zone')


def loose_zones(zone, part, share=LOOSE):
    """Each loose piece's zone (zone and part: each face's), {part: its faces' majority zone}, or -1 when share or more
    of its faces are in other zones: it is cut like a single mesh"""
    parts_, inv = np.unique(np.asarray(part), return_inverse=True)
    counts = np.zeros((len(parts_), len(ZONES)), int)
    np.add.at(counts, (inv.ravel(), np.asarray(zone)), 1)
    out = 1 - counts.max(1) / counts.sum(1)
    return {int(p): (int(z) if o < share else -1) for p, z, o in zip(parts_, counts.argmax(1), out)}


def seam_mask(v, zone, seam, child, L, tree=None):
    """The child side's seam vertices of a joint (its child bone) that lie on the cut it meets its parent on"""
    axis, at = seam_plane(PARENT[child], child, L, tree)
    return (np.asarray(zone) == ZONES.index(child)) & (np.asarray(seam) > 0) & (np.abs(np.asarray(v)[:, axis] - at) < 10 * EPS)


def chain_bends(bones):
    """{chain: degrees} how far each leg's rest chain bends: the thigh off upright and the knee's bend (hip to knee
    against knee to ankle), the larger"""
    out = {}
    for d in 'LR':
        hip, knee = (np.asarray(p, float) for p in bones['thigh.' + d])
        ankle = np.asarray(bones['shin.' + d][1], float)
        ang = lambda a, b: math.degrees(math.acos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1)))
        out['leg.' + d] = round(max(ang(knee - hip, np.array([0, 0, -1.0])), ang(knee - hip, ankle - knee)), 2)
    return out


def seam_joints(v, zone, seam, L):
    """The T-pose joints {bone: (head, tail)} of a cut mesh (each vertex's zone and seam): a rigid part turns about the
    middle of its seam (the mean of the child side's seam vertices on the cut it meets its parent on, as seam_detach
    measures it), so its seam stays on its parent's. The hip and knee joints stay where from_landmarks puts them, on the
    leg line: an apron or a skirt in front of the legs is part of their seams, and would pull them off the leg. The shoulder sits L's clearance out from the cut, level
    with the arm's seam; the left and right are mirrored (their mean); the spine, neck and head on x 0, the head upright; the tips (hand, toes, head top) as
    from_landmarks puts them, in line with their joint; a joint with no seam (a whole loose piece) where from_landmarks
    puts it"""
    v, zone, seam = np.asarray(v, float), np.asarray(zone), np.asarray(seam)
    H, s = L['H'], L['shoulder_x']
    elbow, wrist = (s + f * (L['hand_x'] - s) for f in ARM_SPLIT)

    def mid(child, x, y, z):
        axis, at = seam_plane(PARENT[child], child, L)
        m = seam_mask(v, zone, seam, child, L)
        c = v[m].mean(0) if m.any() else np.array([x, y, z], float)
        c[axis] = at
        return c

    J = {}
    for d, x in (('L', 1), ('R', -1)):
        J['shoulder' + d] = mid('uarm.' + d, x * s, L['arm_y'], L['arm_z'])
        J['shoulder' + d][0] = x * s
        J['elbow' + d] = mid('farm.' + d, x * elbow, L['arm_y'], L['arm_z'])
        J['wrist' + d] = mid('hand.' + d, x * wrist, L['arm_y'], L['arm_z'])
        J['hip' + d] = np.array([x * L['leg_x'], L['leg_y'], L['hip']])           # on the leg line (an apron is in
        J['knee' + d] = np.array([x * L['leg_x'], L['leg_y'] - 0.01, L['knee']])    # these seams): from_landmarks'
        J['ankle' + d] = mid('foot.' + d, x * L['leg_x'], L['leg_y'], L['ankle'])
    for k in ('shoulder', 'elbow', 'wrist', 'hip', 'knee', 'ankle'):
        a, b = J[k + 'L'], J[k + 'R']
        J[k + 'L'] = np.array([(abs(a[0]) + abs(b[0])) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2])
        J[k + 'R'] = J[k + 'L'] * (-1, 1, 1)
    J['spine'], J['neck'], J['head'] = (mid(b, 0.0, y, z) * (0, 1, 1) for b, y, z in
                                        (('spine', L['leg_y'], L['hip'] + HIPS * H), ('neck', L['arm_y'], L['neck']),
                                         ('head', L['arm_y'], L['head'])))
    t = lambda p: tuple(round(float(c), 6) for c in p)
    out = {'hips': (t((0.0, (J['hipL'][1] + J['hipR'][1]) / 2, J['hipL'][2])), t(J['spine'])),
           'spine': (t(J['spine']), t(J['neck'])), 'neck': (t(J['neck']), t(J['head'])),
           'head': (t(J['head']), t((0.0, J['head'][1], H)))}
    for d, x in (('L', 1), ('R', -1)):
        w, a = J['wrist' + d], J['ankle' + d]
        out.update({'uarm.' + d: (t(J['shoulder' + d]), t(J['elbow' + d])), 'farm.' + d: (t(J['elbow' + d]), t(w)),
                    'hand.' + d: (t(w), t((x * L['hand_x'], w[1], w[2]))),
                    'thigh.' + d: (t(J['hip' + d]), t(J['knee' + d])), 'shin.' + d: (t(J['knee' + d]), t(a)),
                    'foot.' + d: (t(a), t((a[0], L['toe_y'], 0.02 * H)))})
    return out


# ---------------------------------------------------------------- the tear metrics
def own_limits(height):
    """An own rig's clip limits (LIMITS['own']) in metres for a model this tall: lowest and float times height / 1.70,
    lowest_gait and root_drift times the height (lowest_gait never below lowest_gait_cap); the others as they are"""
    lim = dict(LIMITS['own'])
    for k in ('lowest', 'float'):
        lim[k] = round(lim[k] * height / 1.70, 5)
    for k in ('lowest_gait', 'root_drift'):
        lim[k] = round(lim[k] * height, 5)
    lim['lowest_gait'] = max(lim['lowest_gait'], lim['lowest_gait_cap'])
    return lim


GAITS = ('walk', 'run')     # model.py's STRIDED: the clips with a stride, played along a path


def floor_limit(verb, lim):
    """the lowest an own rig's clip may sink (own_limits()' lim): a gait's own floor (its paws roll through the floor
    plane as they push off), any other clip's"""
    return lim['lowest_gait'] if verb in GAITS else lim['lowest']


def seam_excess(wrap, before, after):
    """A loop's pop at a wrap whose loop point is a frame after its last: how much the step across the wrap (last frame
    to first) is larger than the larger of the steps beside it (0: no pop)"""
    return max(0.0, wrap - max(before, after))


SEAM_TIE = 1e-3             # seam_worst: bones within this of the most (deg, m) are as bad (a turned bone's children
                            # turn as much, give or take the float noise of their own matrices)


def seam_worst(values, depth, tie=SEAM_TIE):
    """(the most, the bone it is at) of a loop seam's per-bone values ({bone: value}): of the bones within tie of the
    most, the one nearest the root (depth: {bone: its parents' count}), then by name (a turned spine turns every bone
    under it as much)"""
    top = max(values.values())
    return top, min((b for b, v in values.items() if v >= top - tie), key=lambda b: (depth[b], b))


def past_limit(k, v, lim):
    """whether measure k's value v is past lim (a floor for AT_LEAST's measures, a ceiling for the rest; None: no limit)"""
    return lim is not None and (v < lim if k in AT_LEAST else v > lim)


def zero_weight(W):
    """Vertices whose weights add up to 1e-4 or less"""
    return int(np.count_nonzero(np.asarray(W).sum(1) <= 1e-4))


def weak_bones(W, least=WEAK):
    """The kit bones (names) with no vertex at least this weight: they move nothing of their own"""
    W = np.asarray(W)
    return [b for k, b in enumerate(ZONES) if not len(W) or W[:, k].max() < least]


def short_bones(bones, height, share=SHORT_BONE):
    """The kit bones ({bone: (head, tail)}) shorter than share of the height: a chibi's hips, neck and shins, whose
    vertices all share them with their neighbours (weak_bones_short, reported)"""
    return [b for b in ZONES if math.dist(*bones[b]) < share * height]


def lower_edges(edges, zone, rest, waist):
    """The edges both of whose ends ride a LOWER bone (zone: each vertex's bone with the most weight) or rest below the
    waist (arms left out: a hanging hand rests below the waist but is not lower body): the seated and swung split's edges"""
    e = np.asarray(edges, int).reshape(-1, 2)
    z = np.asarray(zone)
    arms = np.isin(z, [ZONES.index(f'{b}.{s}') for b in ('uarm', 'farm', 'hand') for s in 'LR'])
    ok = np.isin(z, [ZONES.index(b) for b in LOWER]) | ((np.asarray(rest)[:, 2] < waist) & ~arms)
    return ok[e[:, 0]] & ok[e[:, 1]]


def disjoint_faces(W, start, verts, least=0.05):
    """Faces (verts[start[f]:start[f + 1]]) whose corners share no bone with a weight of least or more"""
    B = (np.asarray(W) >= least).astype(int)[np.asarray(verts)]
    k = np.diff(start)
    return int(np.count_nonzero(~(np.add.reduceat(B, start[:-1], axis=0) == k[:, None]).any(1)))


def head_flaps(rest, W, base, top, under=1.0, above=0.0):
    """Vertices above the head base (by ON, and by `above` of the head's length) whose head weight is under `under`"""
    z = np.asarray(rest)[:, 2]
    w = np.asarray(W)[:, ZONES.index('head')]
    return int(np.count_nonzero((z > base + ON + above * (top - base)) & (w < under - 1e-6)))


def edge_ratios(rest, posed, edges):
    """Each edge's rest length, and its posed length over that (an edge of no length: 1)"""
    e = np.asarray(edges, int).reshape(-1, 2)
    a = np.linalg.norm(rest[e[:, 0]] - rest[e[:, 1]], axis=1)
    b = np.linalg.norm(posed[e[:, 0]] - posed[e[:, 1]], axis=1)
    return a, np.divide(b, a, out=np.ones_like(b), where=a > 0)


def edge_stretch(rest, posed, edges, q=100, least=COINCIDENT):
    """How far the edges (longer than least at rest) are stretched, their posed length over their rest length (1:
    none): the most (q 100), or the q-th percentile (edge_stretch_p99: 99)"""
    a, r = edge_ratios(rest, posed, edges)
    ok = a > least                              # a shorter edge (a cut's sliver) is one point: its ratio is noise
    return float(np.percentile(r[ok], q)) if ok.any() else 1.0


def coincident(rest, tol=COINCIDENT):
    """Pairs [i, j], i < j, of vertices closer than tol at rest (found on two grids half a cell apart)"""
    rest = np.asarray(rest, float)
    found = []
    for off in (0.0, 0.5):
        _, inv = np.unique(np.floor(rest / tol + off).astype(np.int64), axis=0, return_inverse=True)
        inv = inv.ravel()
        order = np.argsort(inv, kind='stable')
        first = np.r_[True, inv[order][1:] != inv[order][:-1]]
        lead = order[np.maximum.accumulate(np.where(first, np.arange(len(order)), 0))]
        found.append(np.c_[lead, order][~first])
    p = np.unique(np.sort(np.vstack(found), axis=1), axis=0)
    return p[np.linalg.norm(rest[p[:, 0]] - rest[p[:, 1]], axis=1) < tol]


def crack_max(rest, posed, W):
    """The widest a pair of vertices one at rest that ride the same bone (the most weight) opens once posed"""
    p = coincident(rest)
    dom = np.asarray(W).argmax(1)
    p = p[dom[p[:, 0]] == dom[p[:, 1]]]
    return float(np.linalg.norm(posed[p[:, 0]] - posed[p[:, 1]], axis=1).max()) if len(p) else 0.0


def head_rigid(rest, posed, M, base):
    """The farthest a vertex above the head base (by ON) lies from where the head bone's rigid move M (4x4, rest to
    posed) puts it"""
    m = np.asarray(rest)[:, 2] > base + ON
    if not m.any():
        return 0.0
    M = np.asarray(M, float)
    want = rest[m] @ M[:3, :3].T + M[:3, 3]
    return float(np.linalg.norm(posed[m] - want, axis=1).max())


def _seam_sides(zone, seam, child):
    c, p = ZONES.index(child), ZONES.index(PARENT[child])
    return (zone == p) & (seam == c + 1), (zone == c) & (seam == p + 1)


def seam_detach(rest, posed, zone, seam):
    """{joint (its child bone): how much farther apart the middles of the parent-side and the child-side seam loops are
    once posed than at rest} for each joint with a seam on both sides (a shoulder's part at rest by the clearance)"""
    out = {}
    for child in PARENT:
        a, b = _seam_sides(zone, seam, child)
        if a.any() and b.any():
            gap = lambda v: float(np.linalg.norm(v[a].mean(0) - v[b].mean(0)))
            out[child] = max(0.0, gap(posed) - gap(rest))
    return out


def seam_gaps(rest, zone, seam):
    """{joint: the distance between its two seam loops' middles at rest} (seam_detach measures from it: a shoulder's seams
    part at rest by the clearance, the others are 0)"""
    out = {}
    for child in PARENT:
        a, b = _seam_sides(zone, seam, child)
        if a.any() and b.any():
            out[child] = float(np.linalg.norm(rest[a].mean(0) - rest[b].mean(0)))
    return out


def joint_balls(rest, zone, seam, pivots):
    """{joint: the seam's radius}, the farthest child-side seam vertex from the joint's pivot (the child bone's head,
    pivots {child: point}) at rest; 0 without a seam"""
    out = {}
    for child in PARENT:
        b = _seam_sides(zone, seam, child)[1]
        out[child] = float(np.linalg.norm(rest[b] - np.asarray(pivots[child]), axis=1).max()) if b.any() else 0.0
    return out


def past_ball(p, pivot, ball):
    """Which points lie past the joint's ball (its radius from joint_balls, about its pivot as posed), by more than one
    point's width: the seam's farthest corner is on it, and rounding alone (0.4 micron on a box arm, #36) put it in or out"""
    return np.linalg.norm(np.asarray(p, float) - np.asarray(pivot, float), axis=1) > ball + COINCIDENT


def shoulder_ball(balls, arm_half):
    """The larger shoulder's ball over the arm's half thickness (clearance()'s arm_half). An arm cut off alone has its seam
    close round it; what reaches past the shoulder line under it (a wide chest, a belly) is cut off with it, makes the
    ball large, and moves with the arm where no other measure sees it. None without an arm's thickness"""
    return max(balls['uarm.L'], balls['uarm.R']) / arm_half if arm_half else None


def joint_region(W, parent, child, least=JOINT_REGION, names=ZONES):
    """The joint's vertices: those with least or more weight on both its bones (names: W's columns, the kit's bones
    unless given, an own rig's own)"""
    W = np.asarray(W)
    return (W[:, names.index(parent)] >= least) & (W[:, names.index(child)] >= least)


def region_edges(edges, mask):
    """The edges with both ends in mask"""
    e = np.asarray(edges, int).reshape(-1, 2)
    return e[mask[e[:, 0]] & mask[e[:, 1]]]


def _off_bones(p, bones):
    """Each point's distance from the nearest of the segments bones [(head, tail)]"""
    out = np.full(len(p), np.inf)
    for h, t in bones:
        h, d = np.asarray(h, float), np.asarray(t, float) - np.asarray(h, float)
        s = np.clip((p - h) @ d / max(float(d @ d), 1e-12), 0.0, 1.0)
        out = np.minimum(out, np.linalg.norm(p - (h + s[:, None] * d), axis=1))
    return out


def collapse_ceiling(deg, skinning='lbs'):
    """The most joint_collapse can be at a bend of deg: the inner vertex on the joint's plane, weighted half and half,
    lands at cos^2(deg / 2) of its distance by a linear blend (lbs), cos(deg / 2) preserving volume (dqs)"""
    c = math.cos(math.radians(deg) / 2)
    return c * c if skinning == 'lbs' else c


def joint_collapse(rest, posed, mask, rest_bones, posed_bones):
    """The smallest ratio, over a joint's region (mask), of a vertex's distance from the joint's two bones (the nearer
    segment, [(head, tail)] at rest and posed) once posed to its distance at rest: 1 none; the candy wrapper of a bent
    or twisted joint goes towards 0. 1.0 for an empty region"""
    m = np.asarray(mask, bool)
    a = _off_bones(np.asarray(rest, float)[m], rest_bones)
    b = _off_bones(np.asarray(posed, float)[m], posed_bones)
    ok = a > COINCIDENT
    return float((b[ok] / a[ok]).min()) if ok.any() else 1.0


# ---------------------------------------------------------------- rig path B: the weights cleaned
ARMS = [ZONES.index(f'{b}.{s}') for b in ('uarm', 'farm', 'hand') for s in 'LR']


def head_clamp(rest, W, base, top, shoulder_x, arm_bones, head_bone, share=HEAD_CLAMP):
    """W with the head the head's: a vertex above base + share of the head (base to top) all on `head`, and from the base
    up to that line blended linearly towards it (a chibi's big cheeks take no arm or spine weight). A vertex out past
    the shoulder line whose arm bones hold most of its weight, and that lies nearer the arm's bones (arm_bones, [(head,
    tail)] in the T-pose) than the head bone (head_bone), is left alone: a T-pose hand reaches above a big head's base,
    and a cheek with arm weight bled into it is still the head's. Returns (W, the vertices clamped, the vertices
    blended)"""
    rest, W = np.asarray(rest, float), np.asarray(W, float)
    a = np.clip((rest[:, 2] - base) / (share * (top - base)), 0.0, 1.0)
    out_ = (np.abs(rest[:, 0]) > shoulder_x) & (W[:, ARMS].sum(1) > 0.5 * W.sum(1)) & (a > 0)
    if out_.any():
        p = rest[out_]
        out_[out_] = _off_bones(p, arm_bones) < _off_bones(p, [head_bone])
    a[out_] = 0.0
    out = (1.0 - a)[:, None] * W
    out[:, ZONES.index('head')] += a
    return out, int(np.count_nonzero(a >= 1.0)), int(np.count_nonzero((a > 0.0) & (a < 1.0)))


LEGS = [ZONES.index(f'{b}.{s}') for b in ('thigh', 'shin', 'foot') for s in 'LR']


def leg_clamp(rest, W, hip, top):
    """W with the legs' weight kept to the legs: none above top and fading linearly from the hip joint up to it (rig.py:
    halfway from the waist to the shoulder line; the waist alone squeezed the blend into the seat, which a swung thigh
    then stretched); what a vertex loses goes to its other (upper-body) bones in their
    proportions, or to the hips when it has none. Heat weights spread a short-bodied chibi's legs up to its armpits, and
    a swung thigh then drags the shoulders. Returns (W, the vertices cleared, the vertices faded)"""
    rest, W = np.asarray(rest, float), np.array(W, float)
    a = np.clip((rest[:, 2] - hip) / (top - hip), 0.0, 1.0)
    leg = W[:, LEGS].sum(1)
    cut = a * leg                                       # the leg weight each vertex gives up
    on = cut > 0
    W[np.ix_(on, LEGS)] *= (1.0 - a[on])[:, None]
    rest_w = W[on].sum(1) - W[np.ix_(on, LEGS)].sum(1)  # the upper body's weight it keeps
    up = np.setdiff1d(np.arange(len(ZONES)), LEGS)
    has = rest_w > 0
    idx = np.nonzero(on)[0]
    W[np.ix_(idx[has], up)] *= (1.0 + cut[idx[has]] / rest_w[has])[:, None]
    W[idx[~has], ZONES.index('hips')] += cut[idx[~has]]
    return W, int(np.count_nonzero((a >= 1.0) & (leg > 0))), int(np.count_nonzero((a > 0) & (a < 1.0) & (leg > 0)))


def tie(W, rest, tol=COINCIDENT):
    """W with the vertices that are one point at rest (closer than tol: a split the import kept for a sharp edge) given
    their mean weights, so they move as one and never crack apart. Returns (W, the pairs)"""
    p = coincident(rest, tol)
    W = np.asarray(W, float)
    if not len(p):
        return W.copy(), 0
    lab = part_labels(len(W), p)
    total, n = np.zeros_like(W), np.zeros(len(W))
    np.add.at(total, lab, W)
    np.add.at(n, lab, 1.0)
    return total[lab] / n[lab][:, None], int(len(p))


def _unit(W):
    s = W.sum(1, keepdims=True)
    return np.divide(W, s, out=np.zeros_like(W), where=s > 0)


def limit(W, k=INFLUENCES, least=LEAST):
    """W with each vertex's k largest weights kept, scaled to add up to 1, those then under least dropped and the rest
    scaled again (a vertex with none stays at 0)"""
    W = np.array(W, float)
    if W.shape[1] > k:
        np.put_along_axis(W, np.argsort(-W, axis=1, kind='stable')[:, k:], 0.0, axis=1)
    W = _unit(W)
    W[W < least] = 0.0
    return _unit(W)


def fill_zero(W, rest, edges, most=FILL):
    """W with each vertex that has no weight given its nearest weighted neighbour's weights: along the edges first (the
    fewest edges away, the shortest edge on a tie), then, for a piece with no weight at all, the nearest weighted vertex
    by distance. Only when they are at most `most` of the vertices; past that W is returned as it was. Returns (W, the
    vertices with no weight)"""
    W, rest = np.array(W, float), np.asarray(rest, float)
    bare = W.sum(1) <= 1e-4
    n = int(np.count_nonzero(bare))
    if not n or n > most * len(W):
        return W, n
    e = np.asarray(edges, int).reshape(-1, 2)
    while True:
        m = bare[e[:, 0]] != bare[e[:, 1]]
        if not m.any():
            break
        a, b = e[m, 0], e[m, 1]
        to, src = np.where(bare[a], a, b), np.where(bare[a], b, a)
        order = np.lexsort((np.linalg.norm(rest[to] - rest[src], axis=1), to))
        first = order[np.r_[True, to[order][1:] != to[order][:-1]]]
        W[to[first]] = W[src[first]]
        bare[to[first]] = False
    left, have = np.nonzero(bare)[0], np.nonzero(~bare)[0]
    if len(left):
        near = [have[np.argmin(np.linalg.norm(rest[have] - rest[i], axis=1))] for i in left]
        W[left] = W[near]
    return W, n


def clean(rest, W, edges, base, top, shoulder_x, arm_bones, head_bone, hip, legs_top):
    """Path B's weights cleaned, in this order: head_clamp, leg_clamp, tie, limit, fill_zero. Returns (W, facts)"""
    W, clamped, blended = head_clamp(rest, W, base, top, shoulder_x, arm_bones, head_bone)
    W, legs_cleared, legs_faded = leg_clamp(rest, W, hip, legs_top)
    W, pairs = tie(W, rest)
    W, bare = fill_zero(limit(W), rest, edges)
    return W, {'head_clamped': clamped, 'head_blended': blended, 'legs_cleared': legs_cleared, 'legs_faded': legs_faded,
               'tied_pairs': pairs, 'zero_after_limit': bare,
               'filled': bare if bare <= FILL * len(W) else 0}


def keys_lost(before, after):
    """The keys of before ({key: its farthest move, m}) that after drops, or flattens: one that moved KEY_STILL or more
    now moves less than FLAT of that. A key that never moved is kept whatever it does"""
    return [k for k, m in before.items() if k not in after or m >= KEY_STILL and after[k] < FLAT * m]


def key_shift(ref, co):
    """A shape key's mean move (m, x y z, rounded) over the vertices it moves KEY_STILL or more (ref the reference key's
    vertices, co the key's); [0, 0, 0] when it moves none"""
    d = np.asarray(co, float) - np.asarray(ref, float)
    on = np.linalg.norm(d, axis=1) >= KEY_STILL
    return [round(float(x), 6) for x in (d[on].mean(0) if on.any() else np.zeros(3))]
