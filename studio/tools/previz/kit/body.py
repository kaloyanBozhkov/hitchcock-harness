"""A figure's proportions: where its joints are in the kit's rest pose, and every length the figure helpers take from them.
Plain Python (no bpy, no mathutils): figures.py, facts.py, output.py and cast.py use it inside Blender, tools/blender/model.py
and the tests outside it.

Body units. The kit builds every armature on a 1.70 m scale and scales it evenly by height / 1.70, so in body units every
figure stands 1.70 tall; metres to body units is x 1.70 / height. The rest pose: faces -Y, its left +X, feet on z 0, the
arms hanging as the kit's. MANNEQUIN is the kit's own body with today's numbers, exactly: a figure without proportions
builds and keys as it always has (the golden check, tools/previz/golden.py, holds the kit to that).

The record (model.json's "proportions", in metres at the model's height; the schema's home is tools/blender/README.md):
    {"source": "landmarks" | "rig" | "manual", "fit": "<what wrote it>", "bones": {<kit bone>: [head, tail], ... all 16},
     "eyes": [x, y, z], "head_top": z, "thigh_r": m, "half_width": m, "half_depth": m}
The 16 bones are the truth; every length a helper needs is derived from them.

A pinned model's extents (its version's check/extents.json, written once from the rigged .blend's mesh in the kit's rest pose by
tools/blender/rig.py --extents; metres at the model's height; the file's home is tools/blender/README.md, Models):
    {"fit": "<what wrote it>", "height": m, "made": "<date>", "from": "<the .blend>",
     "bones": {<kit bone>: {"front", "back", "left", "right", "up", "down", "past_head", "past_tail": m, "vertices": n}, ... all 16}}
Each bone's distance from its line (head to tail) to its farthest vertex, perpendicular to the line along the rest pose's
axes (front -Y, back +Y, left +X, right -X, up +Z, down -Z), and along the line past each end, over the vertices with
more than half their weight on it. What the moves read: the thighs' front (thigh_top: seated, the thigh's top above its
joint); the lie, every bone's box (extent_corners: the body's lowest point, lying); the crossed arms, the torso's front
(spine, hips) and the arms' depth (uarm, farm). The farthest vertex each way, not a percentile: figure_check measures the
lowest vertex and the parts' penetration by vertex, so a stray vertex the moves left out would be the one that sinks.
Without the file the moves take the grey parts' radii (thigh_top is thigh_r). The grey parts are drawn as thick as the
extents too (extent_box, figures.py _fill), but no move reads how they are drawn. from_record(block, height, extents)
turns it into body units, P['extents'].

    from_landmarks(L, height, fit=) -> record   rig_fit.landmarks()' dict of a T-pose mesh: the spike's joint formulas, the
                                            arms then turned to hang as the kit's (shoulder kept, lengths kept)
    from_rest_bones(bones, height) -> record   an existing rig's rest bones {kit bone: (head, tail)} in metres (paths A, C, D)
    hang_arms(bones) -> bones               T-pose bones with the arms turned to hang as the kit's (paths A and D, rig.py)
    mannequin_record(height=1.70) -> record    the mannequin as a record (a fitted figure with the mannequin's shape)
    load(path, height=None) -> record       a fixture (landmarks), a record, a model.json's block, or 'mannequin'
    from_record(block, height=None) -> P    body-unit proportions; height: the model's (default the record's head_top)
    own_face(model) -> bool                 its face moves by its own shape keys: from_record()'s own_face
    rigid_parts(model) -> bool              a model.json's rig is rigid parts (from_record's rigid: its grey head a box)
    proportions(x, height=None) -> P        a record or P as P
    check(block, height=None) -> [str]      a record's problems, one plain line each
    check_extents(E, height=None) -> [str]  an extents file's problems, one plain line each
    bones(P) -> {bone: (head, tail, parent)}   the armature to build (the mannequin: BONES itself)
    map(P, p) -> p                          a mannequin body point moved onto this figure (the mannequin: p itself)
    hand(P, preset, x, tip) -> tip          a HANDS fingertip on this figure, inside its reach
    elbow(P, preset, x, pole) -> pole       a HANDS elbow pole on this figure
    crossed(P, x) -> (tip, pole)            'crossed' folded in front of a thick torso (the extents')
    fold(P, x, tip) -> tip                  a fingertip moved toward its own side until within FOLD of the arm
    clear(P, preset, limb) -> offset        front, behind, wrists_front, crossed: a thick arm moved clear of the torso
    extent_corners(P, bone) -> [point]      a bone's extents as the 16 corners of a box about its rest line
    extent_box(P, bone) -> (middle, axes, half) | None   the box a bone's grey parts fill (drawn, never planned on)
    lap(P, x) -> (tip, short)               'lap's fingertip on the thigh's top, slid back toward the hip into reach
    sit_root_z, sit_feet, walk_defaults, walk_drop, toe_pitch, reach_past   the helpers' sums"""
import json, math

H = 1.70                       # the body-unit scale: every armature is built this tall, then scaled
BONES = {
 'hips': ((0, 0, 0.92), (0, 0, 1.04), None), 'spine': ((0, 0, 1.04), (0, 0, 1.36), 'hips'), 'neck': ((0, 0, 1.36), (0, 0, 1.47), 'spine'),
 'head': ((0, 0, 1.47), (0, 0, 1.70), 'neck'),
 'uarm.L': ((0.18, 0, 1.36), (0.21, 0.02, 1.08), 'spine'), 'farm.L': ((0.21, 0.02, 1.08), (0.23, -0.03, 0.84), 'uarm.L'), 'hand.L': ((0.23, -0.03, 0.84), (0.245, -0.06, 0.67), 'farm.L'),
 'uarm.R': ((-0.18, 0, 1.36), (-0.21, 0.02, 1.08), 'spine'), 'farm.R': ((-0.21, 0.02, 1.08), (-0.23, -0.03, 0.84), 'uarm.R'), 'hand.R': ((-0.23, -0.03, 0.84), (-0.245, -0.06, 0.67), 'farm.R'),
 'thigh.L': ((0.09, 0, 0.92), (0.09, -0.02, 0.5), 'hips'), 'shin.L': ((0.09, -0.02, 0.5), (0.09, 0.01, 0.09), 'thigh.L'), 'foot.L': ((0.09, 0.01, 0.09), (0.09, -0.14, 0.03), 'shin.L'),
 'thigh.R': ((-0.09, 0, 0.92), (-0.09, -0.02, 0.5), 'hips'), 'shin.R': ((-0.09, -0.02, 0.5), (-0.09, 0.01, 0.09), 'thigh.R'), 'foot.R': ((-0.09, 0.01, 0.09), (-0.09, -0.14, 0.03), 'shin.R')}
LEG = 0.8315          # hip joint to ankle, straight
THIGH_R = 0.062       # seated, the thighs rest on the cushion: sit() puts the hip joint this far above the seat
KNEE_R = 0.052        # the knee's ball: kneeling, the knee rests on the floor this far below the joint
SIDES = (('L', 1), ('R', -1))
SOURCES = ('landmarks', 'rig', 'manual')
EYES_ON_TOP = 20             # degrees: from_record(), a face of its own shape keys
KEYS = ('source', 'fit', 'bones', 'eyes', 'head_top', 'thigh_r', 'half_width', 'half_depth')   # the record's
REACH = 0.98          # a hand or foot target is kept inside this much of its chain's length
FOLD = 0.85           # the CLEAR presets on a thick body (fold()): the fingertips at most this much of the arm from the shoulder
CLEAR = {'crossed': -1, 'front': -1, 'wrists_front': -1, 'behind': 1}   # the presets whose hands pass the torso: in front (-y) or behind
# the grey figure's parts (figures.py builds them; a fitted figure's keep these radii, its thighs aside): the torso's
# ellipsoids' radii (x, y, z) and the limbs' radii. With extents they are drawn thicker (figures.py _fill); the moves keep these
BODY = dict(chest=(0.16, 0.1, 0.14), belly=(0.135, 0.09, 0.11), pelvis=(0.15, 0.1, 0.1), neck=0.043, uarm=0.045, farm=0.036, thigh=THIGH_R, knee=0.052, shin=0.046)
EXTENT_KEYS = ('front', 'back', 'left', 'right', 'up', 'down', 'past_head', 'past_tail')   # an extents file's, per bone (m)
EXTENT_TOP = ('fit', 'height', 'made', 'from', 'bones')
# the ratios that carry the mannequin's numbers onto a fitted figure, each the mannequin's literal over the length it goes with
EYES_UP, EYES_FWD, HEAD_C = 0.118 / 0.23, 0.085 / 0.23, 0.11 / 0.23
WALK_STEP, WALK_LIFT = 0.6, 0.1
HANDS = {  # hand presets: side -> (fingertips, elbow pole) in the mannequin's body coords (hand() moves them onto a figure); x = +1 for L, -1 for R
    'side': lambda x: ((x * 0.245, -0.05, 0.68), (x * 0.45, 0.35, 1.05)),
    'front': lambda x: ((x * 0.035, -0.17, 0.84), (x * 0.5, 0.15, 1.0)),          # loosely clasped in front of the hips
    'behind': lambda x: ((x * 0.04, 0.16, 0.9), (x * 0.45, 0.4, 1.1)),            # clasped behind the back
    'hips': lambda x: ((x * 0.12, -0.07, 1.0), (x * 0.6, 0.05, 1.1)),             # hands on hips
    'lap': lambda x: ((x * 0.12, -0.38, 1.0), (x * 0.45, 0.25, 1.0)),             # seated, on the thighs
    'crossed': lambda x: ((-x * 0.14, -0.16, 1.2), (x * 0.5, 0.0, 1.05)),         # arms folded across the chest
    'pockets': lambda x: ((x * 0.17, -0.06, 0.86), (x * 0.5, 0.3, 1.0)),          # hands in trouser pockets
    'wrists_front': lambda x: ((x * 0.03, -0.2, 0.86), (x * 0.5, 0.2, 1.0))}       # standing, wrists together in front


def _sub(a, b): return tuple(x - y for x, y in zip(a, b))
def _add(a, b): return tuple(x + y for x, y in zip(a, b))
def _mul(a, k): return tuple(x * k for x in a)
def _len(a): return math.sqrt(sum(x * x for x in a))
def _unit(a):
    n = _len(a); return _mul(a, 1.0 / n) if n > 1e-12 else (0.0, 0.0, 0.0)
def _avg(f): return (f('L') + f('R')) / 2.0
def _bone_len(b, n): return _len(_sub(b[n][1], b[n][0]))
def _tup(v): return tuple(float(x) for x in v)


def _derive(b, eyes, head_top, thigh_r, half_width, half_depth, source, fit, extents=None, rigid=False):
    """body-unit proportions from body-unit bones and the record's other numbers (extents: body units, or None: the grey
    parts' radii)"""
    hip_h = _avg(lambda s: b['thigh.' + s][0][2]); hip_x = _avg(lambda s: abs(b['thigh.' + s][0][0]))
    shoulder_h = _avg(lambda s: b['uarm.' + s][0][2]); shoulder_x = _avg(lambda s: abs(b['uarm.' + s][0][0]))
    leg = _avg(lambda s: _len(_sub(b['shin.' + s][1], b['thigh.' + s][0])))
    hb = b['head'][0]; head_len = _bone_len(b, 'head'); lk = leg / LEG
    return dict(units='body', mannequin=False, source=source, fit=fit, bones={n: (_tup(h), _tup(t)) for n, (h, t) in b.items()},
                hip_h=hip_h, hip_x=hip_x, hip_y=_avg(lambda s: b['thigh.' + s][0][1]), knee_h=_avg(lambda s: b['shin.' + s][0][2]), ankle_h=_avg(lambda s: b['shin.' + s][1][2]),
                leg=leg, shoulder_h=shoulder_h, shoulder_x=shoulder_x,
                arm=_avg(lambda s: sum(_bone_len(b, n + s) for n in ('uarm.', 'farm.', 'hand.'))),
                neck_h=b['neck'][0][2], head_base=hb[2], head_len=head_len, head_top=head_top,
                thigh_r=thigh_r, half_width=half_width, half_depth=half_depth, extents=extents, **({'rigid': True} if extents and rigid else {}),
                thigh_top=_avg(lambda s: extents['thigh.' + s]['front']) if extents and all(extents['thigh.' + s]['vertices'] for s in 'LR') else thigh_r,
                kneel_drop=_avg(lambda s: b['shin.' + s][0][2]) - KNEE_R, lie_pelvis=hip_h + 0.03,
                head_c=(HEAD_C * head_len, 0.0), eyes=(eyes[2] - hb[2], hb[1] - eyes[1]),
                top=((head_top - hb[2]) * 0.235 / 0.23, 0.0), chin=(0.005 / 0.23 * head_len, 0.07 / 0.23 * head_len),
                breadth=(1.05 * half_width, 0.8 * half_width), raised=0.3 * (shoulder_h - hip_h) / 0.44, mid=head_top / 2 - hb[2],
                wk=hip_x / 0.09, lk=lk, dk=half_depth / 0.12, foot_x=1.11 * hip_x, turn_z=_avg(lambda s: b['shin.' + s][1][2]) + 0.06 * lk)


MANNEQUIN = dict(_derive({n: (h, t) for n, (h, t, p) in BONES.items()}, (0, -0.085, 1.588), 1.70, THIGH_R, 0.2, 0.12, 'manual', 'the kit mannequin'),
                 # today's literals, one by one (the derived values above are within 2 % of them; these are what the code keyed)
                 mannequin=True, hip_h=0.92, hip_x=0.09, hip_y=0.0, knee_h=0.5, ankle_h=0.09, leg=LEG, shoulder_h=1.36, shoulder_x=0.18,
                 neck_h=1.36, head_base=1.47, head_len=0.23, head_top=1.70, thigh_r=THIGH_R, thigh_top=THIGH_R, kneel_drop=0.44, lie_pelvis=0.95,
                 head_c=(0.11, 0.0), eyes=(0.118, 0.085), top=(0.235, 0.0), chin=(0.005, 0.07), breadth=(0.21, 0.16),
                 raised=0.3, mid=-0.62, wk=1.0, lk=1.0, dk=1.0, foot_x=0.1, turn_z=0.15, half_width=0.2, half_depth=0.12)


def is_mannequin(P): return P is None or bool(P.get('mannequin'))


# ---------------------------------------------------------------- records (metres)
def _record(j, H_, height, source, fit, eyes=None, head_top=None, thigh_r=None, half_width=None, half_depth=None):
    """a record at `height` from joints j {bone: (head, tail)} in metres of a body H_ tall; what is not given comes from the
    mannequin's ratios (eyes on the head's line, the thighs' radius by the leg, the torso's half breadths by the shoulders)"""
    k = H / H_; b = {n: (_mul(h, k), _mul(t, k)) for n, (h, t) in j.items()}       # body units, to derive the defaults
    head_len = _bone_len(b, 'head'); hb = b['head'][0]
    leg = _avg(lambda s: _len(_sub(b['shin.' + s][1], b['thigh.' + s][0])))
    shoulder = _avg(lambda s: b['uarm.' + s][0][2]) - _avg(lambda s: b['thigh.' + s][0][2])
    d = dict(eyes=_mul(eyes, k) if eyes else (hb[0], hb[1] - EYES_FWD * head_len, hb[2] + EYES_UP * head_len),
             head_top=head_top * k if head_top else b['head'][1][2],
             thigh_r=thigh_r * k if thigh_r else THIGH_R,                  # the grey thighs' own radius
             half_width=half_width * k if half_width else 1.11 * _avg(lambda s: abs(b['uarm.' + s][0][0])),
             half_depth=half_depth * k if half_depth else 0.12 * shoulder / 0.44)
    m = height / H                                                                 # body units -> metres at height
    return dict(source=source, fit=fit, bones={n: [_r(_mul(b[n][0], m)), _r(_mul(b[n][1], m))] for n in BONES},
                eyes=_r(_mul(d['eyes'], m)), head_top=_r1(d['head_top'] * m), thigh_r=_r1(d['thigh_r'] * m),
                half_width=_r1(d['half_width'] * m), half_depth=_r1(d['half_depth'] * m))
def _r1(v): return round(float(v), 5)
def _r(p): return [_r1(v) for v in p]


def from_landmarks(L, height, fit='body.from_landmarks v1'):
    """a record from rig_fit.landmarks()' dict (a T-pose mesh facing -Y, feet on z 0, L['H'] tall): the spike's char_rig
    joints, then each arm turned to hang along the kit's rest arm (the shoulder kept, each segment's length kept). The band
    widths come from L when the mesh was measured: thigh_r (the back of the thigh behind the hip joint, max y - leg_y of the
    band between knee and crotch: seated, the hip joint sits this high above the cushion), half_width and half_depth (the
    torso). Without a mesh, thigh_r falls back to hip - crotch and the half breadths to the mannequin's ratios. fit: what
    wrote it (a rig path that moves a joint names itself: "rig A shoulder clearance v1")"""
    j = {}
    for s, x in SIDES:
        sx, hx = L['shoulder_x'], L['hand_x']; sh = (x * sx, L['arm_y'], L['arm_z']); p = sh
        for n, f in (('uarm.', 0.45), ('farm.', 0.35), ('hand.', 0.2)):
            h0, t0 = BONES[n + s][:2]; q = _add(p, _mul(_unit(_sub(t0, h0)), f * (hx - sx))); j[n + s] = (p, q); p = q
        lx, ly = x * L['leg_x'], L['leg_y']
        j['thigh.' + s] = ((lx, ly, L['hip']), (lx, ly - 0.01, L['knee']))
        j['shin.' + s] = ((lx, ly - 0.01, L['knee']), (lx, ly, L['ankle']))
        j['foot.' + s] = ((lx, ly, L['ankle']), (lx, L['toe_y'], 0.02 * L['H']))
    j['hips'] = ((0, L['leg_y'], L['hip']), (0, L['leg_y'], L['hip'] + 0.07 * L['H']))
    j['spine'] = (j['hips'][1], (0, L['arm_y'], L['neck']))
    j['neck'] = ((0, L['arm_y'], L['neck']), (0, L['arm_y'], L['head']))
    j['head'] = ((0, L['arm_y'], L['head']), (0, L['arm_y'], L['H']))
    return _record(j, L['H'], height, 'landmarks', fit, thigh_r=L.get('thigh_r') or L['hip'] - L['crotch'],
                   half_width=L.get('half_width'), half_depth=L.get('half_depth'))


def from_rest_bones(bones, height, source='rig'):
    """a record from a rig's rest bones {kit bone: (head, tail)} in metres, in the kit's rest pose, `height` tall"""
    return _record({n: (_tup(bones[n][0]), _tup(bones[n][1])) for n in BONES}, float(height), float(height), source, 'body.from_rest_bones v1')


def hang_arms(bones):
    """bones {kit bone: (head, tail)} with each arm turned to hang along the kit's rest arm, the shoulder and each bone's
    length kept (as from_landmarks turns them): a T-pose rig's joints in the kit's rest pose (rig.py, paths A and D)"""
    out = dict(bones)
    for s, _ in SIDES:
        p = _tup(bones['uarm.' + s][0])
        for n in ('uarm.', 'farm.', 'hand.'):
            h0, t0 = BONES[n + s][:2]
            q = _add(p, _mul(_unit(_sub(t0, h0)), _len(_sub(_tup(bones[n + s][1]), _tup(bones[n + s][0])))))
            out[n + s], p = (p, q), q
    return out


def mannequin_record(height=H):
    """the mannequin as a record at `height` (a fitted figure that has the mannequin's shape)"""
    return from_rest_bones({n: (_mul(h, height / H), _mul(t, height / H)) for n, (h, t, p) in BONES.items()}, height, 'manual')


def load(path, height=None):
    """a record from a file: a landmarks fixture (tools/previz/fixtures/proportions/), a model.json, a record; or 'mannequin'"""
    if path == 'mannequin': return mannequin_record(height or H)
    with open(path) as fh: d = json.load(fh)
    if 'landmarks' in d: return from_landmarks(d['landmarks'], height or d['landmarks']['H'])
    return d['proportions'] if 'proportions' in d else d


def from_record(block, height=None, extents=None, rigid=False, own_face=False):
    """body-unit proportions from a record in metres at `height` (the model's; default the record's head_top), with the
    version's extents file (metres at the same height) when it has one; rigid: its rig is rigid parts (rigid_parts()),
    which only its grey head's shape reads, P['rigid'] (kept only with extents). own_face: its face moves by its own shape keys (own_face()),
    so its eyes are where it blinks. When that is below the middle of the head, the middle comes down to their height: straight ahead is
    level then, and look_at() doesn't tip the head up to bring a line that points at the floor onto the lens. Where they sit on top of the head (a frog's:
    seen from the middle, more than EYES_ON_TOP over level), it goes up to theirs, or the head would bow deep to look at anything"""
    h = float(height or block['head_top']); k = H / h
    b = {n: (_mul(_tup(block['bones'][n][0]), k), _mul(_tup(block['bones'][n][1]), k)) for n in BONES}
    E = {n: dict({k_: float(v) * k for k_, v in e.items() if k_ in EXTENT_KEYS}, vertices=int(e['vertices'])) for n, e in extents['bones'].items()} if extents else None
    P = _derive(b, _mul(_tup(block['eyes']), k), float(block['head_top']) * k, float(block['thigh_r']) * k,
                float(block['half_width']) * k, float(block['half_depth']) * k, block.get('source', 'manual'), block.get('fit', ''), E, rigid)
    if not own_face: return P
    (mid, back), (up, ahead) = P['head_c'], P['eyes']; on_top = ahead > back and math.degrees(math.atan2(up - mid, ahead - back)) > EYES_ON_TOP          # (behind the joint there is no ahead to look along)
    return dict(P, head_c=(up if on_top else min(mid, up), back))


def own_face(model):
    """whether a model.json's face moves by its own shape keys (a VRoid's, a doodle's), not by drawn cards"""
    return (model.get('face') or {}).get('mouth') == 'shape_keys'


def rigid_parts(model):
    """whether a model.json's rig is rigid parts (path A, the blocky bodies: cut hard, their heads boxes)"""
    return (model.get('rig') or {}).get('kind') == 'rigid_parts'


def proportions(x, height=None):
    """P from a record (metres) or P itself (units 'body'); None is the mannequin"""
    if x is None: return MANNEQUIN
    return x if x.get('units') == 'body' else from_record(x, height)


def record_height(block):
    return float(block['head_top'])


def check(block, height=None):
    """a record's problems, one plain line each ([] when it is good); height: the model's, when it has one"""
    if not isinstance(block, dict): return ['an object with source, fit, bones, eyes, head_top, thigh_r, half_width, half_depth']
    out = ['%s: not a proportions key (%s)' % (k_, ', '.join(KEYS)) for k_ in sorted(set(block) - set(KEYS))]
    if not isinstance(block.get('fit', ''), str): out.append('fit: a string, what wrote the record (got %r)' % (block.get('fit'),))
    if block.get('source') not in SOURCES: out.append('source: one of %s (got %r)' % (', '.join(SOURCES), block.get('source')))
    bs = block.get('bones')
    if not isinstance(bs, dict): return out + ['bones: an object with the 16 kit bones, each [head, tail]']
    pt = lambda v: isinstance(v, (list, tuple)) and len(v) == 3 and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in v)
    missing = [n for n in BONES if n not in bs]
    if missing: out.append('bones: missing %s (all 16 kit bones are needed)' % ', '.join(missing))
    bad = [n for n in BONES if n in bs and not (isinstance(bs[n], (list, tuple)) and len(bs[n]) == 2 and pt(bs[n][0]) and pt(bs[n][1]))]
    if bad: out.append('bones: %s not [[x, y, z], [x, y, z]]' % ', '.join(bad))
    extra = sorted(set(bs) - set(BONES))
    if extra: out.append('bones: %s not a kit bone' % ', '.join(extra))
    for k_ in ('head_top', 'thigh_r', 'half_width', 'half_depth'):
        v = block.get(k_)
        if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0): out.append('%s: a number above 0 (got %r)' % (k_, v))
    if not pt(block.get('eyes')): out.append('eyes: a point [x, y, z] (got %r)' % (block.get('eyes'),))
    if out: return out
    b = {n: (_tup(bs[n][0]), _tup(bs[n][1])) for n in BONES}
    short = [n for n in BONES if _bone_len(b, n) <= 1e-4]
    if short: out.append('bones: %s has no length' % ', '.join(short))
    for n in [n for n in BONES if n.endswith('.L')]:
        r = n[:-1] + 'R'; far = max(max(abs(b[n][i][0] + b[r][i][0]), abs(b[n][i][1] - b[r][i][1]), abs(b[n][i][2] - b[r][i][2])) for i in (0, 1))
        if far > 0.01: out.append('bones: %s and %s are not mirrored (%.3f m apart)' % (n, r, far))
    top = float(block['head_top']); hh = height if height is not None else top
    z = [('ankle', _avg(lambda s: b['shin.' + s][1][2])), ('knee', _avg(lambda s: b['shin.' + s][0][2])), ('hip', _avg(lambda s: b['thigh.' + s][0][2])),
         ('shoulder', _avg(lambda s: b['uarm.' + s][0][2])), ('neck', b['neck'][0][2]), ('head base', b['head'][0][2]), ('head top', top)]
    order = 0.0 < z[0][1] < z[1][1] < z[2][1] < z[3][1] <= z[4][1] < z[5][1] < z[6][1] <= hh + 0.02
    if not order:
        out.append('bones: the heights are out of order (want 0 < ankle < knee < hip < shoulder <= neck < head base < head top '
                   '<= height + 0.02; got %s)' % ', '.join('%s %.3f' % (n, v) for n, v in z))
    tilt = math.hypot(b['head'][1][0] - b['head'][0][0], b['head'][1][1] - b['head'][0][1])
    if tilt > 0.01: out.append('bones: head leans %.3f m off upright (the rest pose\'s head is upright: the eyes are measured up it)' % tilt)
    if not b['head'][0][2] <= block['eyes'][2] <= top: out.append('eyes: at %.3f m, outside the head (%.3f to %.3f)' % (block['eyes'][2], b['head'][0][2], top))
    if height is not None and abs(top - height) > 0.02: out.append('head_top: %.3f m, not within 0.02 of the height %.3f' % (top, height))
    return out


def check_extents(E, height=None):
    """an extents file's problems, one plain line each ([] when it is good); height: the model's, when it has one"""
    if not isinstance(E, dict): return ['an object with %s' % ', '.join(EXTENT_TOP)]
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    out = ['%s: not an extents key (%s)' % (k_, ', '.join(EXTENT_TOP)) for k_ in sorted(set(E) - set(EXTENT_TOP))]
    if not isinstance(E.get('fit'), str): out.append('fit: a string, what wrote the file (got %r)' % (E.get('fit'),))
    if not (num(E.get('height')) and E['height'] > 0): out.append('height: a number above 0 (got %r)' % (E.get('height'),))
    elif height is not None and abs(E['height'] - float(height)) > 0.01:
        out.append('height: %.3f m, not the model\'s %.3f m (measured from another version?)' % (E['height'], float(height)))
    bs = E.get('bones')
    if not isinstance(bs, dict): return out + ['bones: an object with the 16 kit bones, each {%s, vertices}' % ', '.join(EXTENT_KEYS)]
    missing = [n for n in BONES if n not in bs]
    if missing: out.append('bones: missing %s (all 16 kit bones are needed)' % ', '.join(missing))
    extra = sorted(set(bs) - set(BONES))
    if extra: out.append('bones: %s not a kit bone' % ', '.join(extra))
    for n in [n for n in BONES if n in bs]:
        e = bs[n]
        if not isinstance(e, dict) or set(e) != set(EXTENT_KEYS + ('vertices',)): out.append('bones.%s: {%s, vertices}' % (n, ', '.join(EXTENT_KEYS))); continue
        bad = [k_ for k_ in EXTENT_KEYS if not (num(e[k_]) and e[k_] >= 0)]
        if bad: out.append('bones.%s: %s not a number of 0 or more' % (n, ', '.join(bad)))
        if not (isinstance(e['vertices'], int) and not isinstance(e['vertices'], bool) and e['vertices'] >= 0):
            out.append('bones.%s.vertices: a whole number of 0 or more (got %r)' % (n, e['vertices']))
    return out


# ---------------------------------------------------------------- the figure's armature and its helpers' sums (body units)
# The shot's size from how much of the frame the subject's height fills: fill = the subject's height /
# the height the frame covers at the subject's distance. 6.5 frame heights is a face; 3.4 head and shoulders; 2.3 to the
# chest; 1.45 to the waist or hips; 0.85 the whole figure; below that the place holds the figure.
SIZES = (('extreme close-up', 6.5), ('close-up', 3.4), ('medium close-up', 2.3), ('medium', 1.45), ('full', 0.85), ('wide', 0.0))
ADULT_HEAD, BIG_HEAD = 0.23 / 1.70, 0.20     # the head's share of the height, chin to top: the mannequin's (a model of an adult has up to 0.15), and from where it is a big one
def shot_size(fill, face=None):
    """the size's name. face: how much of the frame's height the face fills, given for a big head alone (big_head()): only it counts
    then, being what a viewer sees first, and the name is that of the shot in which an adult's would be as large. A chibi's medium
    close-up may show it down to the thighs"""
    if face is not None: fill = face / ADULT_HEAD
    return next((w for w, lo in SIZES if fill >= lo), 'wide')
def big_head(P): return (P['head_top'] - P['head_base']) / P['head_top'] >= BIG_HEAD


def bones(P):
    """{bone: (head, tail, parent)}: the armature to build. The mannequin's is BONES itself"""
    if is_mannequin(P): return BONES
    return {n: (tuple(P['bones'][n][0]), tuple(P['bones'][n][1]), BONES[n][2]) for n in BONES}


def _between(xs, ys, v):
    """piecewise-linear through (xs, ys), straight on past both ends at the end segments' slopes"""
    i = 1
    while i < len(xs) - 1 and v > xs[i]: i += 1
    return ys[i - 1] + (ys[i] - ys[i - 1]) * (v - xs[i - 1]) / (xs[i] - xs[i - 1])


def map(P, p):
    """a point in the mannequin's body coords moved onto this figure: z through the anchors floor, ankle, knee, hip,
    shoulder, head base and head top; x by the breadth (the hips' ratio up to the hips, the shoulders' from the shoulders,
    between them in between); y by the depth. The mannequin's is p itself"""
    if is_mannequin(P): return p
    x, y, z = p; M = MANNEQUIN
    zs = (0.0, M['ankle_h'], M['knee_h'], M['hip_h'], M['shoulder_h'], M['head_base'], M['head_top'])
    zf = (0.0, P['ankle_h'], P['knee_h'], P['hip_h'], P['shoulder_h'], P['head_base'], P['head_top'])
    u = min(1.0, max(0.0, (z - M['hip_h']) / (M['shoulder_h'] - M['hip_h'])))
    w = P['wk'] + (P['shoulder_x'] / M['shoulder_x'] - P['wk']) * u
    return (x * w, y * P['dk'], _between(zs, zf, z))


def shoulder(P, side): return tuple(bones(P)['uarm.' + side][0])


def in_reach(P, side, p):
    """p (body coords) kept within REACH of the arm's length from its shoulder"""
    sh = shoulder(P, side); d = _sub(p, sh); n = _len(d); r = REACH * P['arm']
    return p if n <= r else _add(sh, _mul(d, r / n))


def hand(P, preset, x, tip):
    """a HANDS preset's fingertip (mannequin body coords) on this figure, inside its reach; 'lap' lands on the fitted thighs
    (lap()), 'crossed' in front of its torso and arms (crossed()). The mannequin's is tip itself"""
    if is_mannequin(P): return tip
    p = (lap(P, x)[0] if preset == 'lap' else crossed(P, x)[0] if preset == 'crossed' else
         fold(P, x, _add(map(P, tip), clear(P, preset, 'farm'))) if P.get('extents') and preset in CLEAR else map(P, tip))
    return in_reach(P, 'L' if x > 0 else 'R', p)


def elbow(P, preset, x, pole):
    """a HANDS preset's elbow pole (mannequin body coords) on this figure; 'crossed' in front of its torso (crossed()), the
    other presets that pass the torso moved clear of it (clear()). The mannequin's is pole itself"""
    if is_mannequin(P): return pole
    return crossed(P, x)[1] if preset == 'crossed' else _add(map(P, pole), clear(P, preset, 'uarm'))


def clear(P, preset, limb):
    """how far (body coords, along y) a preset whose hands pass the torso (CLEAR: front, back) moves a fitted figure's
    fingertip (limb 'farm') or elbow pole ('uarm') so a thick arm clears it: by as much as the torso's side there (the
    spine's or the hips', the farther) and the limb's depth are past the grey parts' (BODY: the chest's 0.1, the limb's
    diameter). (0, 0, 0) for another preset, or without extents (the grey parts are BODY's)"""
    E, side = P.get('extents'), CLEAR.get(preset)
    if not E or not side: return (0.0, 0.0, 0.0)
    k_ = 'front' if side < 0 else 'back'
    past = max(E['spine'][k_], E['hips'][k_]) + _avg(lambda s: E[limb + '.' + s]['front'] + E[limb + '.' + s]['back']) - BODY['chest'][1] - 2 * BODY[limb]
    return (0.0, side * max(0.0, past), 0.0)


def crossed(P, x):
    """the 'crossed' preset's fingertip and elbow pole on a fitted figure (body coords; x = +1 for L, -1 for R). Without
    extents its grey parts are BODY's and they are the mannequin's moved onto it (map()). With them the arms fold in front
    of its torso, not through it: the fingertip as far below the shoulder as the mannequin's by the arm, its forearm's
    back on the torso's front (the spine's or the hips', the farther), and across the chest only as far as fold() lets
    it; the elbow pole forward by clear()"""
    tip, pole = (map(P, p) for p in HANDS['crossed'](x))
    E = P.get('extents')
    if not E: return tip, pole
    deep = lambda b, k_: _avg(lambda s: E[b + '.' + s][k_])
    front = max(E['spine']['front'], E['hips']['front']); sh = shoulder(P, 'L' if x > 0 else 'R')
    h, t = bones(P)['spine'][:2]
    z = sh[2] - (MANNEQUIN['shoulder_h'] - HANDS['crossed'](x)[0][2]) * P['arm'] / MANNEQUIN['arm']
    y = h[1] + (t[1] - h[1]) * min(1.0, max(0.0, (z - h[2]) / (t[2] - h[2]))) - front - deep('farm', 'back')
    return fold(P, x, (tip[0], y, z)), _add(pole, clear(P, 'crossed', 'uarm'))


def fold(P, x, p):
    """a fingertip p (body coords) moved toward its own side, its height and depth kept, until it is within FOLD of the
    arm from the shoulder (as far across as that; never further across than p): a thick, short arm keeps its elbow bent
    and out at the side, its upper arm clear of the torso, and hands that cannot meet stop short of each other"""
    sh = shoulder(P, 'L' if x > 0 else 'R')
    room = (FOLD * P['arm']) ** 2 - (p[1] - sh[1]) ** 2 - (p[2] - sh[2]) ** 2
    return (x * max(x * p[0], x * sh[0] - math.sqrt(max(0.0, room))), p[1], p[2])


def extent_corners(P, n):
    """bone n's extents (P.extents) as a box about its rest line (body coords): the 16 corners, past its head and its tail
    along the line, and each way across it (left, right, front, back, up, down); every vertex with more than half its
    weight on the bone is inside, so a lie resting on them never sinks (a limb turned diagonally floats on a corner: up to
    3.6 cm on a blocky 0.9 m forearm; a rounded box instead sank a turned blocky head 1.8 cm). [] without extents, or
    with no vertex on the bone"""
    e = (P.get('extents') or {}).get(n)
    if not e or not e['vertices']: return []
    # the up/down extents are measured across the line, yet added here on top of past_head/past_tail along it: on an
    # upright bone (the head, the spine) the box overstates along the bone, erring toward floating, never sinking
    h, t = bones(P)[n][:2]; d = _unit(_sub(t, h))
    return [_add(_add(h, _mul(d, a)), (x_, y_, z_)) for a in (-e['past_head'], _len(_sub(t, h)) + e['past_tail'])
            for x_ in (-e['right'], e['left']) for y_ in (-e['front'], e['back']) for z_ in (-e['down'], e['up'])]


def extent_box(P, n):
    """the box bone n's grey parts fill (figures.py _fill; the moves plan on extent_corners() instead): (its middle, its
    three axes, its half sizes) in body coords. The axes are square to each other: across the bone toward the figure's
    left, across it to the back (a foot's: up), and along it. The hips' and the neck's go at least as far to each side as
    their grey parts (BODY): the skin there is shared with the thighs, the torso and the head, so few vertices are mostly
    theirs and the extents say how far those few go, not how thick the body is. None without extents, or with no vertex on
    the bone (its grey parts keep their own size)"""
    e = (P.get('extents') or {}).get(n)
    if not e or not e['vertices']: return None
    wide, deep = {'hips': BODY['pelvis'][:2], 'neck': (BODY['neck'],) * 2}.get(n, (0.0, 0.0))
    e = dict(e, **{k_: max(e[k_], r) for k_, r in (('left', wide), ('right', wide), ('front', deep), ('back', deep))})
    h, t = bones(P)[n][:2]; w = _unit(_sub(t, h)); u = _unit(_sub((1.0, 0.0, 0.0), _mul(w, w[0])))
    v = (w[1] * u[2] - w[2] * u[1], w[2] * u[0] - w[0] * u[2], w[0] * u[1] - w[1] * u[0])
    i = 1 if abs(v[1]) >= abs(v[2]) else 2                     # an upright bone's other way is front to back, a foot's down to up
    if v[i] < 0: v = _mul(v, -1.0)
    lo = (-e['right'] / u[0], -e[('front', 'down')[i - 1]] / v[i], -e['past_head'])
    hi = (e['left'] / u[0], e[('back', 'up')[i - 1]] / v[i], _len(_sub(t, h)) + e['past_tail'])
    mid = h
    for a, l_, h_ in zip((u, v, w), lo, hi): mid = _add(mid, _mul(a, (l_ + h_) / 2))
    return mid, (u, v, w), tuple((h_ - l_) / 2 for l_, h_ in zip(lo, hi))


def beside(P, p, x):
    """a hand's place on the lap, or where a round belly over short thighs has it instead: in front of the belly and to its side, as far off as the forearm is
    thick, or the hand would be inside it. The belly: the torso's extents as an ellipse; without extents, or outside it, p as it is"""
    E = P.get('extents')
    if not E: return p
    wide, deep = max(E[b][k] for b in ('spine', 'hips') for k in ('left', 'right')), max(E[b]['front'] for b in ('spine', 'hips'))
    if (p[0] / wide) ** 2 + (min(0.0, p[1]) / deep) ** 2 >= 1: return p
    off = _avg(lambda s: E['farm.' + s]['front'] + E['farm.' + s]['back']) / 2
    return (x * (wide + off) * math.sqrt(0.5), -(deep + off) * math.sqrt(0.5), p[2])


def lap(P, x):
    """the 'lap' preset's fingertip on a fitted figure (body coords; x = +1 for L, -1 for R): on the seated thigh's top,
    P.thigh_top above the hip joint (the thigh's front in rest: its top when seated), near the knee as the mannequin's;
    past the arm's reach, slid back along the thigh's top toward the hip until it is inside REACH, so it stays on the lap.
    Returns (tip, short): short is how far (body units) the nearest point of the thigh's top is past the reach (0 when
    the tip is on the lap); then tip is that nearest point, which hand() clamps toward the shoulder (the hand as low as
    the arm goes). Over short thighs a round belly is in the way: beside()"""
    thigh = _avg(lambda s: _bone_len(bones(P), 'thigh.' + s)); px, z = x * P['hip_x'] * 0.12 / 0.09, P['hip_h'] + P['thigh_top']
    far, near = (px, -thigh * 0.38 / 0.4205, z), (px, P['hip_y'], z)
    sh = shoulder(P, 'L' if x > 0 else 'R'); r = REACH * P['arm']
    out = beside(P, far, x)
    if out != far and _len(_sub(out, sh)) <= r: return out, 0.0
    if _len(_sub(far, sh)) <= r: return far, 0.0
    d, q = _sub(far, near), _sub(near, sh); dot = lambda u, v: sum(a_ * b_ for a_, b_ in zip(u, v))
    a = dot(d, d); u0 = min(1.0, max(0.0, -dot(d, q) / a)); c0 = _add(near, _mul(d, u0))   # the thigh's top nearest the shoulder
    if _len(_sub(c0, sh)) > r: return c0, _len(_sub(c0, sh)) - r
    b, c = 2 * dot(d, q), dot(q, q) - r * r                    # from there toward the knee, the farthest point inside the reach
    return _add(near, _mul(d, (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a))), 0.0


def sit_root_z(P, seat_z, s):
    """the root's world z that puts the hip joint P.thigh_r above the cushion top (s: the figure's scale)"""
    return seat_z - (P['hip_h'] - P['thigh_r']) * s


def foot_x(P, width):
    """a foot target's distance from the middle (body units) for the mannequin's `width`: on a fitted figure as far outside
    its hip joint as the mannequin's is outside its own (0.09), scaled by the leg"""
    return width if is_mannequin(P) else P['hip_x'] + (width - 0.09) * P['lk']


def fy(P, y):
    """a foot target's y (body units) for the mannequin's y: on a fitted figure measured from its hip joint (a fitted body's
    hips are often in front of or behind its root)"""
    return y + P['hip_y'] if not is_mannequin(P) and P['hip_y'] else y


def kneel_foot(P, x, down, fz):
    """a kneeling figure's ankle target (body coords): down, the shin along the floor behind the knee; else the planted
    foot in front (fz: the floor's ankle height in body coords). The mannequin's are its literals"""
    if is_mannequin(P): return (x * 0.1, 0.38, fz) if down else (x * 0.12, -0.45, fz)
    if not down: return (x * foot_x(P, 0.12), fy(P, -0.45 * P['lk']), fz)
    shin = _bone_len(bones(P), 'shin.' + ('L' if x > 0 else 'R'))
    return (x * foot_x(P, 0.1), fy(P, 0.38 / 0.41 * shin), P['knee_h'] + 0.038 * P['lk'])


def sit_feet(P, x, width, feet_fwd, fz):
    """a seated figure's ankle target (body coords): feet_fwd forward on the floor (fz: the floor's ankle height in body
    coords). A fitted figure whose legs cannot reach the floor lets its feet hang, at full reach below the knees, never
    below the floor. (The mannequin keys as it always has.) Returns (target, hanging)"""
    t = (x * foot_x(P, width), fy(P, -feet_fwd * P['lk']), fz)
    if is_mannequin(P): return t, False
    hip = (x * P['hip_x'], P['hip_y'], P['hip_h'])
    if _len(_sub(t, hip)) <= REACH * P['leg']: return t, False
    B = bones(P); s_ = 'L' if x > 0 else 'R'
    return (t[0], fy(P, -_bone_len(B, 'thigh.' + s_)), max(fz, P['hip_h'] - REACH * _bone_len(B, 'shin.' + s_))), True


def walk_defaults(P, step=None, lift=None):
    """walk()'s step (m along the path) and foot lift (body units) for this figure: 0.6 and 0.1 scaled by its leg only, so
    a mannequin of any height keeps 0.6 and 0.1"""
    return (WALK_STEP * P['lk'] if step is None else step), (WALK_LIFT * P['lk'] if lift is None else lift)


def walk_drop(P, Lr, feet):
    """how far walk() lowers the hips so both legs (Lr long) reach their feet: feet = [(dx, dy, z)], each foot's offset from
    its hip joint along the floor and its height (body units). 0 when no leg needs it, never negative"""
    need = 0.0
    for dx, dy, z in feet:
        hd = min(math.hypot(dx, dy), Lr * 0.999)
        need = max(need, (P['hip_h'] - math.sqrt(Lr * Lr - hd * hd)) - z)
    return max(0.0, need)


def toe_pitch(foot, rise):
    """walk()'s foot pitch (deg, + the heel up) with the ankle `rise` above its standing height (body units): the foot turned
    about the ankle so its toe (the floor under the foot bone's tail, the front of the foot) stays on the floor. foot: the
    foot bone (head, tail, ...) of bones(P). 0 for no rise; at most the toe straight below the ankle (under 90)"""
    hd, tl = foot[:2]; dy, dz = hd[1] - tl[1], hd[2]
    return max(0.0, math.degrees(math.asin(min(1.0, (dz + rise) / math.hypot(dy, dz))) - math.atan2(dz, dy)))


def reach_past(P, shoulder_pt, p):
    """how far (body units) p is past the arm's reach (REACH of its length) from the shoulder; 0 within it"""
    return max(0.0, _len(_sub(p, shoulder_pt)) - REACH * P['arm'])
