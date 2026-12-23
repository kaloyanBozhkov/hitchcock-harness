"""An own rig's clip check (#76, story 76d #95): every clip of a version's clip table played on its own rig and measured
against meshfit.LIMITS['own'], a scene script and its measurer in one, as figure_check.py is for a humanoid. From the
sandbox, through the Mac's runner:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/clip_check.py -- --film <film> \\
        --model <CID>@<N> [--name <label>] [--res 240] [--beauty draft]
The version (rig.kind own, tools/blender/import_model.py --own) is built as kit/clips.py builds it in a scene (cast.own_figure:
its root, armature and meshes, its clips' actions appended), at its own height, in --beauty draft (its own materials),
WITHOUT a pin: blender/cast.json is not touched, so model.py clips can still edit the table after a failed check.
The film needs its previz/film.json (its fps and ratio); none is made here.
The measures (meshfit.own_limits(): the floor limits times the height / 1.70, a gait's and the drift times the height):
  clips.missing        a clip whose action keys none of the armature's bones (an action not in the .blend stops the build)
  <verb>.lowest        the lowest vertex of every mesh over the clip, played alone (its action on the armature, the NLA
                       off: no crossfade; a loop one cycle to its loop point): no sinking. Grounded clips only. A gait
                       (walk, run) has its own floor, -0.045 of the height but never past -3 cm (meshfit.floor_limit)
  <verb>.float         the lowest of those lowest points (the clip comes down to the floor at least once, a gallop's
                       flight apart), and for a one-shot held at its end the end's too: no hovering. Grounded clips only;
                       grounded false (a fly) skips both with a note
  <verb>.root_drift    how far the root bone's head moves across the floor from the clip's first frame to its last (the
                       import's root_drift): gated for a loop (in place after the import's strip), reported for a one-shot
                       (a sit moves its hips back over its feet by design); <verb>.root_reach, the farthest it goes from
                       the first frame, reported
  <verb>.loop_seam_deg, _m   a loop's pop at its wrap: the most a bone turns (armature space) and the root bone's head moves
                       between its first frame and its loop point; for a loop whose loop point is a frame after its last
                       (the import's "after", closed by cast.close_loop), the wrap step's excess over the steps beside it
                       (meshfit.seam_excess). The note names the bone nearest the root with the most (meshfit.seam_worst)
  walk.slide, run.slide      the mean planted step's slide (examples/own-rig/feet.py: at each foot's contact point on
                       every skinned mesh, its lowest vertices' middle) along a 6 m straight path at the clip's own speed
                       (rate 1); _worst, and _curve on the 90 degree curve after it, reported. Without rig.feet the slide
                       is skipped with a note. A walk with no planted step or no contact vertices fails walk.slide; a run
                       with none (a gallop at feet.py's 1 % band) is reported, not measured, with a WARN
  speed.walk_rate, run_rate  the rate the path needed (reported)
  turn.slide           the walk's shuffle in a 90 degree turn of 2 s (reported)
  rig.zero_weight      the vertices no bone moves, of every mesh with an Armature modifier (one with no vertex group: all
                       of them): no weight on a bone a clip moves (check/import.json's bones) or one under it (a glTF
                       exporter gives an unweighted vertex to its neutral_bone). A bone moved only by IK or a constraint
                       is not among them: its vertices count, falsely
  rig.edge_stretch_p99, _p999, _max, rig.joint_stretch_p99, rig.joint_collapse   rig.py's tear metrics over the rig's own
                       bones (meshfit.edge_stretch, joint_region, joint_collapse; edges of meshfit.SHORT['own'] or longer)
                       at every EVERY-th frame of every clip, against the rest mesh; joint_collapse is the worst share of
                       meshfit.collapse_ceiling() at each joint's bend (the parent and child bone's swing from rest).
                       Reported, as path C's skin is (an author's weights): each past path B's limit prints CLIP CHECK
                       WARN rig.<measure> ... and is marked past_limit
  look.aim             with a rig.look: look_at() left, right and up, inside its clamps (2/3 of max_yaw, 1/2 of
                       max_pitch from the clip's own gaze), the gaze's worst angle off the point at the look and in its hold
Every clip is measured before any look_at(): the scene's look Damped Tracks ('previz look') are not the clips'.
None of figure_check.py's humanoid gates run (sit, kneel, lap, reach, hands, proportions, bends).
It writes, in <film>/previz/CLIPCHK-<name>/ and copied to v<N>/check/: clip-check.json (each measure: value, limit, ok,
note; the per-clip rows; the limits), clip-sheet.png (each clip at 0, 1/4, 1/2 and 3/4 of its frames, side on, a row a
clip: the own rig's approval card) and clip-<verb>.mp4 (each clip played alone, 480 px high: a loop one cycle, so it
loops); and checks.weights in v<N>/model.json, pass or fail (that key alone). Prints a CLIP row per clip, MEASURE lines and
CLIP CHECK PASS or CLIP CHECK FAIL <n> failed: <measures> (exit 1)."""
import json, math, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(TOOLS, 'previz'))
sys.path.insert(0, os.path.join(TOOLS, 'previz', 'examples', 'own-rig'))
sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector
from kit import *  # noqa: F401,F403
from kit import body, core, clips as kclips, cast as kcast
from kit.figures import FIGS
from kit.film import Film
from schema import replace_whole
import feet as kfeet, meshfit, model as models, rig as rigs
from import_model import camera, grid, neutral_scene, playing, posed, render, verts

TAG = 'ANIMAL'
EVERY = 12                          # the stretch: every this many frames of each clip, and its last
PHASES = (0, 0.25, 0.5, 0.75)       # the sheet: each clip at these shares of its frames
MP4_H = 480                         # clip-<verb>.mp4: px high, 16:9
STRAIGHT, RADIUS = 6.0, 1.5         # the walk's and the run's path: m straight, then a 90 degree curve of this radius
TURN_S = 2.0                        # the turn: 90 degrees in this many seconds
LOOKS = ((2 / 3, 0, 'left'), (-2 / 3, 0, 'right'), (0, 0.5, 'up'))   # shares of max_yaw and max_pitch from the clip's gaze
LOOK_HOLD = 0.8                     # s each look is held


def model_of(film, spec):
    """--model C02@N: the version as kit/cast.py's pinned() gives it ({cid, version, file, dir, data}); an own rig only"""
    cid, _, n = (spec or '').partition('@')
    if not models.CID.fullmatch(cid) or not n.isdigit():
        sys.exit('clip_check: --model is <CID>@<N>, such as C02@1 (got %r)' % spec)
    f = models.version_file(film, cid, int(n))
    if not f or not os.path.isfile(f): sys.exit('clip_check: the film has no %s v%s' % (cid, n))
    data = models.load(f)
    if (data.get('rig') or {}).get('kind') != 'own':
        sys.exit('clip_check: %s v%s is not an own rig (rig %s): figure_check.py checks the kit\'s rigs' % (cid, n, (data.get('rig') or {}).get('kind')))
    return dict(cid=cid, version=int(n), file=f, dir=os.path.dirname(f), data=data)


FILM = os.path.abspath(arg('--film') or sys.exit('clip_check: --film <film folder> is required'))
MODEL = model_of(FILM, arg('--model'))
NAME = arg('--name') or 'model-%s-v%d' % (MODEL['cid'], MODEL['version'])
REC, H = MODEL['data']['rig'], float(MODEL['data']['height'])
LIM = meshfit.own_limits(H)
FACTS = kcast.own_facts(TAG, MODEL)
CL = {v: kclips.clip(TAG, REC, FACTS, v) for v in REC['clips']}
if not os.path.isfile(os.path.join(FILM, 'previz', 'film.json')):      # (never made here: a real film's is its own)
    sys.exit('clip_check: %s has no previz/film.json (its fps and ratio): make the film first, or copy '
             'tools/previz/examples/own-rig/film.json into a scratch film' % FILM)
if not kcast.beauty(): core.ARGV.extend(['--beauty', 'draft'])
FPS = Film(FILM).fps                # the scene's frames are the clips' own: a clip alone plays at its action's frames


# ---------------------------------------------------------------- the schedule (seconds), worked out before the scene
def speed(cl): return cl['stride'] * cl['rate'] / cl['seconds']          # m/s at rate 1 (the figure at the model's height)
def arc(c, r, a0, a1, n=12): return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(1, n + 1)]
def length(p): return sum(math.dist(a, b) for a, b in zip(p, p[1:]))


A = (0.5, 0.5)
WALK = [A, (A[0] + STRAIGHT, A[1])] + arc((A[0] + STRAIGHT, A[1] + RADIUS), RADIUS, -90, 0)     # east, then round to the north
RUN = [WALK[-1], (WALK[-1][0] - STRAIGHT, WALK[-1][1])] + arc((WALK[-1][0] - STRAIGHT, WALK[-1][1] - RADIUS), RADIUS, 90, 180)   # west, then south
T_IN = (max(max(FACTS[c['action']]['frames'][1], CL[v]['a1']) for v, c in REC['clips'].items()) + 2) / FPS + 0.5
GAITS, t_ = {}, T_IN                # the clips alone are measured in the first T_IN s (the figure stands at A, facing east)
for gait, path in (('walk', WALK), ('run', RUN)):
    if gait not in CL or not CL[gait]['stride']: continue
    v_ = speed(CL[gait]); GAITS[gait] = dict(path=path, t0=t_, t1=t_ + length(path) / v_, t_straight=t_ + STRAIGHT / v_); t_ = GAITS[gait]['t1'] + 0.5
    if gait == 'walk': TURN = (t_, t_ + TURN_S); t_ += TURN_S + 0.5
LOOK_T = [t_ + 1.0 + 1.5 * i for i in range(len(LOOKS))]
T_END = LOOK_T[-1] + LOOK_HOLD + 1.0

setup('CLIPCHK-' + NAME, T_END, title='clip check ' + NAME)
R = room({'floor': [-0.5, -0.5, 9.0, 5.0], 'height': 3.0, 'wall': 0.15,
          'lights': [{'kind': 'area', 'name': 'sky', 'at': [4.0, 2.0, 2.9], 'target': [4.0, 2.0, 0.0], 'power': 900, 'size': 4.0},
                     {'kind': 'point', 'name': 'fill', 'at': [3.0, -1.0, 1.6], 'power': 120}]}, name='L01')
M = {}                              # name -> {value, limit, ok[, note]}
ROWS = {}                           # verb -> its row of the table


def measure(name, value, limit, ok, note=None):
    M[name] = dict(value=None if value is None else (round(value, 5) if isinstance(value, float) else value), limit=limit, ok=bool(ok))
    if note: M[name]['note'] = note


BLEND = os.path.join(MODEL['dir'], '%s-model-v%d.blend' % (MODEL['cid'], MODEL['version']))
with bpy.data.libraries.load(BLEND, link=False) as (src, dst): HAVE = set(src.actions)
gone = sorted(c['action'] for c in REC['clips'].values() if c['action'] not in HAVE)
if gone:                            # own_figure() would stop on it: said here as a measure
    measure('clips.missing', len(gone), '0', False, 'not in the .blend: ' + ', '.join(gone))
    print('CLIP CHECK FAIL 1 failed: clips.missing (%s)' % ', '.join(gone)); sys.exit(1)
fig, _ = kclips.figure(TAG, dict(P=body.MANNEQUIN, height=H, model=MODEL, own=True), H, False, None)
E = FIGS[TAG]; RIG = E['rig']; MESHES = kclips._meshes(E)
SKIN = [o for o in MESHES if any(md.type == 'ARMATURE' for md in o.modifiers)]   # (with no vertex group: nothing moves it)
BONES = {b.name for b in RIG.data.bones}
keyed = {v: {fc.data_path.split('"')[1] for fc in kcast.action_curves(E['actions'][v]) if fc.data_path.startswith('pose.bones["')} & BONES for v in CL}
none_ = sorted(v for v, b in keyed.items() if not b)
measure('clips.missing', len(none_), '0 (every clip\'s action keys the armature\'s bones)', not none_, ', '.join(none_) or None)

# ---------------------------------------------------------------- the scene: stand, walk, turn, run, then the looks
stand(fig, 0.0, loc=A, facing=0)
for gait, g in GAITS.items():
    walk(fig, g['path'], g['t0'], g['t1'], gait=gait)
    if gait == 'walk': turn(fig, TURN[0], TURN[1], 180)
bpy.context.view_layer.update()


# ---------------------------------------------------------------- the rig's own weights, at rest (metres)
class Skin(object):
    """a skinned mesh's rest arrays by the rig's deform bones: rest, W (n, bones), names, edges, scale (m a unit)"""
    def __init__(self, o):
        self.mesh = o; self.k = o.matrix_world.to_scale()[0]
        self.names = [g.name for g in o.vertex_groups if g.name in BONES and RIG.data.bones[g.name].use_deform]
        col = {o.vertex_groups[n].index: i for i, n in enumerate(self.names)}
        self.W = np.zeros((len(o.data.vertices), len(self.names)))
        for v in o.data.vertices:
            for g in v.groups:
                if g.group in col: self.W[v.index, col[g.group]] = g.weight
        self.rest = verts(o) * self.k; self.edges = rigs.edges_of(o.data)
        self.joints = [(b.parent.name, b.name) for b in (RIG.data.bones[n] for n in self.names) if b.parent and b.parent.name in self.names]
        self.regions = {j: meshfit.joint_region(self.W, j[0], j[1], names=self.names) for j in self.joints}
        dqs = any(md.type == 'ARMATURE' and md.use_deform_preserve_volume for md in o.modifiers)
        self.skinning = 'dqs' if dqs else 'lbs'


def swing(parent, child):
    """the child bone's swing against its parent's from rest (degrees)"""
    P, C = RIG.pose.bones[parent], RIG.pose.bones[child]
    rest = P.bone.matrix_local.to_3x3().inverted() @ C.bone.matrix_local.to_3x3() @ Vector((0, 1, 0))
    now = P.matrix.to_3x3().normalized().inverted() @ C.matrix.to_3x3().normalized() @ Vector((0, 1, 0))
    return math.degrees(rest.angle(now, 0.0))


def tear(sk):
    """the stretch metrics of a skinned mesh as the rig poses it now: {edge_stretch_*, joint_stretch_p99 and
    joint_collapse (the worst joint's share of its ceiling), the joints they are at}"""
    posed_ = rigs.posed_verts(sk.mesh) * sk.k; short = meshfit.SHORT['own']
    out = {'edge_stretch_max': meshfit.edge_stretch(sk.rest, posed_, sk.edges, least=short),
           'edge_stretch_p999': meshfit.edge_stretch(sk.rest, posed_, sk.edges, 99.9, least=short),
           'edge_stretch_p99': meshfit.edge_stretch(sk.rest, posed_, sk.edges, 99, least=short),
           'joint_stretch_p99': (1.0, None), 'joint_collapse': (1.0, None)}
    m = sk.mesh.matrix_world.inverted() @ RIG.matrix_world
    for (p, c), region in sk.regions.items():
        if np.count_nonzero(region) < 3: continue
        pb = [RIG.pose.bones[p], RIG.pose.bones[c]]
        rest_b = [tuple(np.array(m @ q) * sk.k for q in (b.bone.head_local, b.bone.tail_local)) for b in pb]
        now_b = [tuple(np.array(m @ q) * sk.k for q in (b.head, b.tail)) for b in pb]
        js = meshfit.edge_stretch(sk.rest, posed_, meshfit.region_edges(sk.edges, region), 99, least=short)
        share = meshfit.joint_collapse(sk.rest, posed_, region, rest_b, now_b) / meshfit.collapse_ceiling(swing(p, c), sk.skinning)
        if js > out['joint_stretch_p99'][0]: out['joint_stretch_p99'] = (js, c)
        if share < out['joint_collapse'][0]: out['joint_collapse'] = (share, c)
    return out


SKINS = [Skin(o) for o in SKIN]
MOVING = {b for c in REC['clips'].values() for b in FACTS[c['action']].get('bones') or ()}   # the bones a clip moves,
MOVING |= {d.name for b in list(MOVING) if b in BONES for d in RIG.data.bones[b].children_recursive}   # and those under them
idle_ = {sk.mesh.name: meshfit.zero_weight(sk.W[:, [n in MOVING for n in sk.names]]) for sk in SKINS}
still_ = sorted({n for sk in SKINS for n in sk.names if n not in MOVING and sk.W[:, sk.names.index(n)].max() > 1e-4})
measure('rig.zero_weight', sum(idle_.values()), '0 (vertices no bone moves: no weight on a bone a clip moves, or one under it)',
        sum(idle_.values()) <= LIM['zero_weight'], ('; '.join('%s %d' % kv for kv in idle_.items() if kv[1]) +
                                                    ('; weighted to bones no clip moves: %s' % ', '.join(still_) if still_ else '')) or None)
WORST = {}                          # stretch metric -> (value, where, verb, frame)


def worst(k, v, where, verb, f):
    if k not in WORST or (v < WORST[k][0] if k in meshfit.AT_LEAST else v > WORST[k][0]): WORST[k] = (v, where, verb, f)


def worst_edges(sk, n=10):
    """the n most stretched edges of a skinned mesh as the rig poses it now (edges of meshfit.SHORT['own'] or longer):
    each one's ratio, rest length (mm) and the bones its two ends ride most"""
    if not sk.names: return []
    a, r = meshfit.edge_ratios(sk.rest, rigs.posed_verts(sk.mesh) * sk.k, sk.edges); zone = sk.W.argmax(1)
    return [dict(ratio=round(float(r[i]), 3), rest_mm=round(float(a[i]) * 1000, 2), bones=[sk.names[zone[x]] for x in sk.edges[i]])
            for i in np.argsort(-np.where(a > meshfit.SHORT['own'], r, 0))[:n]]


# ---------------------------------------------------------------- each clip alone (its action, the NLA off)
def turn_deg(a, b): d = math.degrees(a.rotation_difference(b).angle); return min(d, 360 - d)


root_pb = RIG.pose.bones.get(REC.get('root') or '')
DEPTH = {b.name: len(b.parent_recursive) for b in RIG.data.bones}
for verb, cl in CL.items():
    act = E['actions'][verb]; f0, f1 = int(round(cl['a0'])), int(round(cl['a1']))
    after = cl['loop'] and FACTS[cl['action']].get('loop_point') == 'after'
    frames = list(range(f0, f1 + (0 if after else 1)))                   # an open loop's loop point is its first frame again
    low, Q, Rt, row = [], {}, {}, dict(action=cl['action'], loop=cl['loop'], grounded=cl['grounded'], layer=cl['layer'], frames=[f0, f1])
    with playing(RIG, act):
        for f in frames:
            S.sc.frame_set(f)
            low.append(float(posed(MESHES)[:, 2].min()))
            Q[f] = {pb.name: pb.matrix.to_quaternion() for pb in RIG.pose.bones}
            Rt[f] = np.array(RIG.matrix_world @ root_pb.head) if root_pb else np.zeros(3)
            if (f - f0) % EVERY == 0 or f == frames[-1]:
                for sk in SKINS:
                    for k_, v in tear(sk).items():
                        v, j = v if isinstance(v, tuple) else (v, None)
                        worst(k_, v, '%s frame %d%s' % (verb, f, ', ' + j if j else ''), verb, f)
                        row[k_] = round(min(row.get(k_, v), v) if k_ in meshfit.AT_LEAST else max(row.get(k_, v), v), 4)
    # the floor
    if cl['grounded']:
        fl = max(min(low), low[-1]) if cl['hold'] else min(low)
        lo_ = meshfit.floor_limit(verb, LIM)                             # a gait's paws roll through the floor
        measure('%s.lowest' % verb, min(low), '>= %g (the lowest vertex, m%s)' % (lo_, ', a gait' if verb in meshfit.GAITS else ''), min(low) >= lo_,
                'at frame %d' % frames[int(np.argmin(low))])
        measure('%s.float' % verb, fl, '<= %g (its lowest point%s, m)' % (LIM['float'], ' and its held end' if cl['hold'] else ''), fl <= LIM['float'])
        row.update(lowest=round(min(low), 4), float=round(fl, 4))
    else:
        M['%s.lowest' % verb] = dict(value=None, limit='skipped', ok=True, note='grounded false: the floor gates skipped')
    # the drift
    far = float(np.linalg.norm((Rt[frames[-1]] - Rt[f0])[:2]))          # first frame to last, as the import's root_drift
    measure('%s.root_drift' % verb, far, '<= %g (m across the floor from its first frame)' % LIM['root_drift'] if cl['loop'] else 'reported (a one-shot)',
            far <= LIM['root_drift'] or not cl['loop'], None if root_pb else 'no rig.root bone: not measured')
    reach = max(float(np.linalg.norm((Rt[f] - Rt[f0])[:2])) for f in frames)
    measure('%s.root_reach' % verb, reach, 'reported (m: the farthest across the floor from its first frame)', True)
    row['root_drift'] = round(far, 4)
    # the seam
    if cl['loop'] and len(frames) >= 3:
        if after:                    # the wrap step (last frame to first) past the larger of the steps beside it
            a, b, c, d = frames[-2], frames[-1], f0, f0 + 1
            per = {n: meshfit.seam_excess(turn_deg(Q[b][n], Q[c][n]), turn_deg(Q[a][n], Q[b][n]), turn_deg(Q[c][n], Q[d][n])) for n in Q[c]}
            step = lambda x, y: float(np.linalg.norm(Rt[x] - Rt[y]))
            m_ = meshfit.seam_excess(step(b, c), step(a, b), step(c, d))
        else:
            per = {n: turn_deg(Q[f1][n], Q[f0][n]) for n in Q[f0]}; m_ = float(np.linalg.norm(Rt[f1] - Rt[f0]))
        how = 'the wrap step past its neighbours (a loop point after its last frame)' if after else 'its loop point against its first frame'
        deg, bone_ = meshfit.seam_worst(per, DEPTH)
        measure('%s.loop_seam_deg' % verb, deg, '<= %g (the most a bone turns: %s)' % (LIM['loop_seam_deg'], how), deg <= LIM['loop_seam_deg'], 'most at %s' % bone_)
        measure('%s.loop_seam_m' % verb, m_, '<= %g (the root bone\'s head)' % LIM['loop_seam_m'], m_ <= LIM['loop_seam_m'])
        row.update(seam_deg=round(deg, 3), seam_m=round(m_, 4))
    ROWS[verb] = row
WORST_EDGES = None                  # the worst edge_stretch_max frame's most stretched edges
if 'edge_stretch_max' in WORST:
    v_, _, verb_, f_ = WORST['edge_stretch_max']
    with playing(RIG, E['actions'][verb_]):
        S.sc.frame_set(f_); WORST_EDGES = dict(clip=verb_, frame=f_, edges=sorted((x for sk in SKINS for x in worst_edges(sk)), key=lambda x: -x['ratio'])[:10])
    print('CLIP CHECK worst edges at %s frame %d: %s' % (verb_, f_, ', '.join('%.2f (%.1f mm, %s)' % (x['ratio'], x['rest_mm'], '/'.join(x['bones'])) for x in WORST_EDGES['edges'])))
LIM_B = meshfit.LIMITS['auto_weights']
for k_ in ('edge_stretch_p99', 'edge_stretch_p999', 'edge_stretch_max', 'joint_stretch_p99', 'joint_collapse'):
    lim = LIM[k_]; v, where = WORST.get(k_, (None, None))[:2]
    if v is None: measure('rig.' + k_, None, 'reported', True, 'no skinned mesh or no joint'); continue
    say = 'reported' if lim is None else ('>= %g of the ceiling at its bend' if k_ in meshfit.AT_LEAST else '<= %g') % lim
    measure('rig.' + k_, v, say, not meshfit.past_limit(k_, v, lim), 'worst at ' + where)
    b_ = LIM_B.get(k_)                    # reported: path B's limit beside it, a WARN past it (figure_check's path C)
    if lim is None and b_ is not None:
        M['rig.' + k_]['limit'] = 'reported (path B\'s %s %g)' % ('>=' if k_ in meshfit.AT_LEAST else '<=', b_)
        if meshfit.past_limit(k_, v, b_):
            M['rig.' + k_]['past_limit'] = True
            print('CLIP CHECK WARN rig.%s %.4g is past path B\'s limit %g (reported for an own rig: its author\'s weights), worst at %s' % (k_, v, b_, where))

# ---------------------------------------------------------------- the paths: the slide at the clip's own speed
for gait, g in GAITS.items():
    p_ = next(p for p in E['plays'] if p['verb'] == gait and abs(p['t0'] - g['t0']) < 1e-6)
    measure('speed.%s_rate' % gait, p_['rate'], 'reported (the rate the path needed)', True)
    if not REC.get('feet'):
        M['%s.slide' % gait] = dict(value=None, limit='skipped', ok=True, note='no rig.feet: the slide skipped'); continue
    for k_, (a, b), lim in (('slide', (g['t0'], g['t_straight']), LIM['slide']), ('slide_curve', (g['t_straight'], g['t1']), None)):   # the straight's gated
        got = kfeet.report(TAG, a, b)
        if got is None and gait == 'walk' and lim is not None:             # a walk plants its feet: a fault
            measure('walk.slide', None, '<= %g (m, the mean step)' % lim, False, 'no planted step, or no contact vertices, found (feet.py\'s 1 % band)')
            continue
        if got is None:                                                      # a gallop may have none: not measured
            print('CLIP CHECK WARN %s.%s: no planted step found (feet.py\'s 1 %% band): not measured' % (gait, k_))
            M['%s.%s' % (gait, k_)] = dict(value=None, limit='reported', ok=True, not_measured=True, note='no planted step found at feet.py\'s 1 % band')
            continue
        note = '%d steps, worst %.4f m; planted feet drift %+.1f %% of the root\'s speed' % (got['steps'], got['slide_worst'], got['match_pct'])
        measure('%s.%s' % (gait, k_), got['slide_mean'], 'reported' if lim is None else '<= %g (m, the mean step)' % lim, lim is None or got['slide_mean'] <= lim, note)
        measure('%s.%s_worst' % (gait, k_), got['slide_worst'], 'reported (m, the worst step)', True)
        if k_ == 'slide': ROWS[gait].update(slide=round(got['slide_mean'], 4), slide_worst=round(got['slide_worst'], 4))
if 'walk' in GAITS and REC.get('feet'):
    got = kfeet.report(TAG, TURN[0] - 0.5, TURN[1] + 0.5)
    measure('turn.slide', got['slide_worst'] if got else None, 'reported (the shuffle, m)', True, None if got else 'no planted step found')

# ---------------------------------------------------------------- the looks (after every clip measure: their Damped Tracks)
look = REC.get('look') or {}
if look.get('bone') and look.get('eyes'):
    my, mp = look.get('max_yaw', 60), look.get('max_pitch', 35)
    aims = []
    for t, (sy, sp, side) in zip(LOOK_T, LOOKS):
        S.sc.frame_set(F(t)); bpy.context.view_layer.update(); h, ey, g = kclips._gaze(E)
        Er = E['arm'].matrix_world.to_3x3().normalized(); by, bp = kclips.yaw_pitch(Er.inverted() @ g)
        y_, p_ = math.radians(by + sy * my), math.radians(bp + sp * mp)
        aims.append((t, side, ey + Er @ Vector((math.sin(y_) * math.cos(p_), -math.cos(y_) * math.cos(p_), math.sin(p_))) * 2.0))
    for t, side, P in aims: look_at(fig, t, P, hold=t + LOOK_HOLD)
    off = []
    for t, side, P in aims:
        for tt in (t, t + LOOK_HOLD / 2):
            S.sc.frame_set(F(tt)); bpy.context.view_layer.update(); h, ey, g = kclips._gaze(E)
            off.append((math.degrees(g.angle(P - ey, 0.0)), '%s at %.2f s' % (side, tt)))
    w_ = max(off)
    measure('look.aim', w_[0], '<= %g (deg off the point, inside its clamps)' % LIM['look_aim'], w_[0] <= LIM['look_aim'], 'worst %s' % w_[1])
else:
    M['look.aim'] = dict(value=None, limit='skipped', ok=True, note='no rig.look bone and eyes: the look skipped')

# ---------------------------------------------------------------- the sheet and the mp4s (each clip alone, side on)
out = os.path.join(S.outdir, 'check'); os.makedirs(out, exist_ok=True)
for o in bpy.data.objects:
    if '-wall' in o.name or '-ceiling' in o.name: o.hide_render = True
TILE = int(arg('--res', 240)); sc = neutral_scene(TILE)
seen = []
for verb, cl in CL.items():
    with playing(RIG, E['actions'][verb]):
        for k in PHASES:
            S.sc.frame_set(int(round(cl['a0'] + k * (cl['a1'] - cl['a0'])))); seen.append(posed(MESHES))
v = np.concatenate(seen); lo, hi = v.min(0), v.max(0); mid = (lo + hi) / 2
size = 1.1 * max(hi[0] - lo[0], hi[2] - lo[2], 0.5 * H)                 # it faces east: side on from -Y
tiles = []
for verb, cl in CL.items():
    camera(sc, 'clip-sheet', size, (mid[0], lo[1] - 10 * size, mid[2]), 30 * size)
    with playing(RIG, E['actions'][verb]):
        row = []
        for i, k in enumerate(PHASES):
            S.sc.frame_set(int(round(cl['a0'] + k * (cl['a1'] - cl['a0']))))
            row.append(render(sc, os.path.join(out, '.tile-%s-%d.png' % (verb, i)), TILE)); os.remove(os.path.join(out, '.tile-%s-%d.png' % (verb, i)))
        tiles.append(row)
SHEET = os.path.join(out, 'clip-sheet.png'); grid(SHEET, tiles)
sc.render.resolution_x, sc.render.resolution_y = int(round(MP4_H * 16 / 9 / 2)) * 2, MP4_H
MP4 = {}
for verb, cl in CL.items():
    camera(sc, 'clip-mp4', size * 16 / 9, (mid[0], lo[1] - 10 * size, mid[2]), 30 * size)
    fd = os.path.join(out, '.frames-%s' % verb); os.makedirs(fd, exist_ok=True)
    f0, f1 = int(round(cl['a0'])), int(round(cl['a1']))
    with playing(RIG, E['actions'][verb]):
        for i, f in enumerate(range(f0, f1 if cl['loop'] else f1 + 1)):  # a loop to a frame before its loop point: it loops
            S.sc.frame_set(f); sc.render.filepath = os.path.join(fd, 'f%04d.png' % i); bpy.ops.render.render(write_still=True)
    MP4[verb] = os.path.join(out, 'clip-%s.mp4' % verb)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', '%g' % cl['fps'], '-i', os.path.join(fd, 'f%04d.png'), '-c:v', 'libx264', '-crf', '18',
                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', MP4[verb]], check=True)
    shutil.rmtree(fd, ignore_errors=True)

# ---------------------------------------------------------------- the record
failed = sorted(k_ for k_, m_ in M.items() if not m_['ok'])
J = os.path.join(out, 'clip-check.json')
with open(J, 'w') as fh:
    json.dump(dict(name=NAME, model='%s v%d' % (MODEL['cid'], MODEL['version']), height=H, limits=LIM, clips=ROWS, worst_edges=WORST_EDGES, failed=failed,
                   not_measured=sorted(k_ for k_, m_ in M.items() if m_.get('not_measured')),
                   past_limit=sorted(k_ for k_, m_ in M.items() if m_.get('past_limit')), measures=M,
                   sheet=SHEET, mp4=MP4), fh, indent=1)
vck = os.path.join(MODEL['dir'], 'check'); os.makedirs(vck, exist_ok=True)
for f_ in [J, SHEET] + list(MP4.values()): shutil.copyfile(f_, os.path.join(vck, os.path.basename(f_)))
with open(MODEL['file'], encoding='utf-8') as fh: before = fh.read()
data = json.loads(before); data['checks'] = dict(data['checks'], weights='fail' if failed else 'pass')
probs = models.problems(data, MODEL['file'])
if probs: sys.exit('clip_check: model.json would have problems: ' + '; '.join(probs))
replace_whole(MODEL['file'], before, json.dumps(data, indent=1, ensure_ascii=False) + '\n')
print('CLIP CHECK copied clip-check.json, clip-sheet.png and %d mp4s to %s; checks.weights %s' % (len(MP4), vck, data['checks']['weights']))
cols = (('lowest', 'lowest'), ('float', 'float'), ('root_drift', 'drift'), ('seam_deg', 'seam_deg'), ('seam_m', 'seam_m'),
        ('slide', 'slide'), ('slide_worst', 'slide_max'), ('edge_stretch_p99', 'p99'), ('edge_stretch_p999', 'p999'),
        ('joint_stretch_p99', 'joint_p99'), ('joint_collapse', 'collapse'))
print('CLIP %-10s %-10s %s' % ('verb', 'action', ' '.join('%-10s' % c for _, c in cols)))
for verb, r in ROWS.items(): print('CLIP %-10s %-10s %s' % (verb, r['action'][:10], ' '.join('%-10s' % ('-' if r.get(c) is None else r[c]) for c, _ in cols)))
for k_ in sorted(M): print('MEASURE %-30s %-10s %-50s %s' % (k_, M[k_]['value'], M[k_]['limit'], 'ok' if M[k_]['ok'] else 'FAIL'))
print('CLIP CHECK %s -> %s' % ('PASS' if not failed else 'FAIL %d failed: %s' % (len(failed), ', '.join(failed)), J))
sys.exit(1 if failed else 0)
