"""A talking figure measured on its real mesh (#19, story R6): every gesture of kit/talk.py, each hand, and a whole talk, a
scene script and its measurer in one, as figure_check.py is for the moves. Through the slot wrapper (from the sandbox, the
Mac's runner: python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/talk_check.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/talk_check.py -- --film <film> --name <BAKER> [--height <m>] [--seed <n>] [--beauty draft]
The figure: --name, a tag blender/cast.json pins (its model bound in --beauty draft, on any rig path), else the mannequin.
It says a made-up line (timed from its text) for each gesture, each asking twice for one gesture its arms make, under a wide
shot; then one line under the three close_up() sizes, 15 degrees to its left and right.
The measures (world metres; a limit times height / 1.70 where it says so):
  <gesture>.inside     how deep a hand's or a forearm's vertices go into the body, the head and the legs while it plays (a
                       fourth of the vertices with more than half their weight there, every third frame; inside: by the
                       winding number of the mesh without its arms; the forearm's half toward the elbow left out, it lies
                       against the side at rest): <= 0.02. Below 0 it is outside, that far from the body at its nearest
  rest.inside          the same between the gestures: reported (the pose the scene gave it)
  control.*            the middle of the torso and of the head read as inside: > 0
  reach                how far a fingertip is from its target: <= 0.02 (past it, the arm is stretched)
  jump                 the most a fingertip's speed changes from one frame to the next, a cut aside: <= 0.055 (a pop)
  cut                  how far the face turns from a shot's first frame to its second: <= 4 degrees (it is on the new lens at once)
  repeat               the share of the talk's seconds that look like another one of them (the pose's channels within a tenth
                       of their spread): 0 (no loop)
  frame.*              the framing rule on a close_up() size (talk.framing()): top >= 0.08, chin <= 0.65, the head's sides in frame
Writes <film>/previz/TALKCHK/talk-check.json, prints TALK CHECK PASS, or TALK CHECK FAIL <the measures> (exit 1)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'previz')); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from kit import *  # noqa: F401,F403
from kit import cast as kcast
from kit.cameras import SHOTS
from kit.figures import FIGS, _body, clear_probes
import face as faces, meshfit, rig as rigs
K = sys.modules['kit.talk']

NAME = (arg('--name') or 'BAKER').upper(); SEED = int(arg('--seed', 1))
SAID = ('Look at this bread and tell me honestly.', 'Nobody ever told me about the butter.', 'We always bake everything in the morning.',
        'You know what I really want to say?', 'Maybe it was somebody from the kitchen.')
setup('TALKCHK', 4.2 * len(K.GESTURES) + 7.0, title='talk check ' + NAME)
arm, T = figure(NAME, height=float(arg('--height')) if arg('--height') else None); P = _body(arm); s = arm.scale[0]; HT = FIGS[NAME]['height']
stand(arm, 0.0, loc=(0, 0), facing=270)
LINES = []
PLAYED = [g for g in K.GESTURES if K.can(P, g)]               # short arms do not reach the chest: talk() never picks it for them
for i, (g, text) in enumerate(zip(PLAYED, SAID)):
    t = 0.8 + 4.2 * i; n = len(text.split()); LINES.append(dict(who=NAME, text=text, t=[t, t + 3.0], gestures={2: g, n - 1: g}))
END = 4.2 * len(PLAYED) + 0.5; S.dur = END + 6.0; S.nf = int(S.dur * S.fps)
LINES.append(dict(who=NAME, text='And now the same again, close to the lens. How does that look? Not bad at all.', t=[END + 0.3, END + 5.7]))
e = eyes_world(arm, 0.0); shot('0', 0.0, END, 63, ring(e, 270, 3.0 * HT), e, in_frame=[NAME])       # wide: it holds every gesture
for i, size in enumerate(K.CLOSE): close_up(arm, size, END + 2 * i, END + 2 * i + 2, id=size.replace(' ', '-'), side=(0, 15, -15)[i])
score = talk(arm, LINES, seed=SEED)
M = {}


def measure(name, value, limit, ok, note=None):
    M[name] = dict(value=None if value is None else round(float(value), 4), limit=limit, ok=bool(ok), **({'note': note} if note else {}))


make_cameras(); clear_probes(); C = kcast.RIGGED.get(NAME)
if kcast.beauty(): kcast.bake_all()
body_ = [o for o in arm.children_recursive if o.get('character') and not faces.is_face(o)] or [o for o in arm.children if o.type == 'MESH' and not o.hide_render]
Z = meshfit.ZONES; ARMS = [Z.index(b + sd) for b in ('uarm.', 'farm.', 'hand.') for sd in 'LR']


def weights(o):
    """(n, 16): each vertex's weight on each kit bone"""
    if o.parent_type == 'BONE' and not o.get('character'): return np.tile(np.eye(16)[Z.index(o.parent_bone)], (len(o.data.vertices), 1))
    if C: return rigs.skin_weights(o, C['rig'], C['kit_of'])
    W = np.zeros((len(o.data.vertices), 16)); idx = {g.index: Z.index(g.name) for g in o.vertex_groups if g.name in Z}
    for v in o.data.vertices:
        for g in v.groups:
            if g.group in idx: W[v.index, idx[g.group]] = g.weight
    return W


W = np.vstack([weights(o) for o in body_]); base = np.cumsum([0] + [len(o.data.vertices) for o in body_])
tris = []
for o, b in zip(body_, base):
    o.data.calc_loop_triangles(); tris += [tuple(v + b for v in t.vertices) for t in o.data.loop_triangles]
arms = np.isin(W.argmax(1), ARMS); BODY = np.array([t for t in tris if not arms[list(t)].any()])            # the torso, the legs and the head, the arms off


def verts():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in body_:
        e = o.evaluated_get(dg); me = e.to_mesh(); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co)
        m = np.array(e.matrix_world); out.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]); e.to_mesh_clear()
    return np.vstack(out)


def along(v, sd):
    """how far along the forearm each vertex is, 0 the elbow, 1 the wrist"""
    pb = arm.pose.bones['farm.' + sd]; h, t = (np.array(arm.matrix_world @ p) for p in (pb.head, pb.tail)); d = t - h; return (v - h) @ d / (d @ d)


def inside(tri, p):
    """which points p (n, 3) lie in the triangles tri (m, 3, 3): the winding number, the solid angle they are seen under over
    4 pi, past a half: it holds for a mesh with holes (a torso without its arms), and for shells in or through one another"""
    out = np.zeros(len(p), bool)
    for i in range(0, len(p), 200):
        a, b, c = (tri[None, :, k] - p[i:i + 200, None] for k in range(3)); la, lb, lc = (np.linalg.norm(x, axis=2) for x in (a, b, c))
        top = np.einsum('ijk,ijk->ij', a, np.cross(b, c)); low = la * lb * lc + (a * b).sum(2) * lc + (b * c).sum(2) * la + (c * a).sum(2) * lb
        out[i:i + 200] = np.abs(np.arctan2(top, low).sum(1) / (2 * np.pi)) > 0.5
    return out


def depth(v, pts):
    """how deep the deepest of pts is in the body (BODY's faces); none inside: minus the nearest one's distance to it"""
    tree = BVHTree.FromPolygons(v.tolist(), BODY.tolist()); d = np.array([tree.find_nearest(p)[3] for p in pts]); tri = v[BODY]
    near = np.nonzero(((pts >= tri.min((0, 1))) & (pts <= tri.max((0, 1)))).all(1))[0]                # (a point outside the mesh's box is outside it)
    deep = near[inside(tri, pts[near])] if len(near) else near
    return float(d[deep].max()) if len(deep) else -float(d.min())


S.sc.frame_set(1); clear_probes(); v = verts(); at = lambda b, u: arm.matrix_world @ arm.pose.bones[b].head.lerp(arm.pose.bones[b].tail, u)
for k, b in (('body', 'spine'), ('head', 'head')):        # the measure's own control: a point in the middle of each reads as deep inside
    d = depth(v, np.array([at(b, 0.5)])); measure('control.%s' % k, d, '> 0', d > 0)
worst = {}; tips = {'L': [], 'R': []}; gap = (0.0, None); limb = {}
for sd in 'LR':
    h, f = Z.index('hand.' + sd), Z.index('farm.' + sd); limb[sd] = (np.nonzero(W[:, h] > 0.5)[0], np.nonzero(W[:, f] > 0.5)[0])
for fr in range(1, S.nf + 1):
    S.sc.frame_set(fr); t = sec(fr)
    for sd in 'LR':
        tip = arm.matrix_world @ arm.pose.bones['hand.' + sd].tail; tips[sd].append(np.array(tip)); gap = max(gap, ((tip - T['hand.' + sd].matrix_world.translation).length, '%s hand at %.2fs' % (sd, t)))
    if fr % 3: continue
    v = verts()
    for sd in 'LR':
        g = next((g['name'] for g in score['gestures'] if sd in g['hands'] and g['on'] <= t <= g['off'] + g['down']), 'rest')
        hand, fore = limb[sd]; fore = fore[along(v[fore], sd) > 0.5]; pts = v[np.concatenate([hand, fore])][::4]; d = depth(v, pts)
        if d > worst.get(g, (-99,))[0]: worst[g] = (d, '%s hand at %.2fs' % (sd, t))
lim = 0.02 * HT / 1.70
for g, (d, note) in sorted(worst.items()): measure('%s.inside' % g, d, 'reported' if g == 'rest' else '<= %.3f' % lim, g == 'rest' or d <= lim, note)
short = [g for g in PLAYED if g not in worst]
measure('gestures_played', len(PLAYED) - len(short), 'all %d its arms make' % len(PLAYED), not short, ', '.join(short) or None)
measure('reach', gap[0], '<= 0.02', gap[0] <= 0.02, gap[1])
cut = lambda f: any(abs(f - F(x['t0'])) <= 1 for x in SHOTS)                       # (the shot changes there: the hands may be elsewhere)
acc = max((float(a), '%s hand at %.2fs' % (sd, sec(i + 2))) for sd, p in tips.items() for i, a in enumerate(np.linalg.norm(np.diff(np.array(p), 2, axis=0), axis=1)) if not cut(i + 2))
measure('jump', acc[0], '<= %.3f' % (0.055 * HT / 1.70), acc[0] <= 0.055 * HT / 1.70, acc[1])
def face(f): S.sc.frame_set(f); return (arm.matrix_world @ arm.pose.bones['head'].matrix).to_3x3() @ Vector((0, 0, 1))
turned = max((math.degrees(face(F(x['t0'])).angle(face(F(x['t0']) + 1))), 'shot ' + x['id']) for x in SHOTS[1:])
measure('cut', turned[0], '<= 4 deg', turned[0] <= 4, turned[1])
X = [K.frame(score, i / 12) for i in range(int(S.dur * 12))]; X = np.array([[x[k] for k in ('lean', 'twist', 'sway', 'nod', 'turn', 'tilt', 'shift')] + list(x['hands']['L'][0] + x['hands']['R'][0]) for x in X]); X = X / (X.std(0) + 1e-9)
w = np.stack([X[i:i + 12].ravel() for i in range(len(X) - 12)]); same = sum(any(np.abs(w[i] - w[j]).mean() < 0.1 for j in range(i + 12, len(w))) for i in range(len(w))) / len(w)
measure('repeat', same, '0', same == 0)
for size in K.CLOSE:
    f = K.framing(size.replace(' ', '-')); ok = f['top'] >= K.TOP and f['chin'] <= K.CHIN and f['left'] >= 0 and f['right'] <= 1
    measure('frame.' + size.replace(' ', '-'), f['chin'], 'top >= 0.08, chin <= 0.65, sides in', ok, ', '.join('%s %.2f' % kv for kv in f.items()))
clear_probes(); bad = [k for k, m in M.items() if not m['ok']]
with open(os.path.join(S.outdir, 'talk-check.json'), 'w') as fh: json.dump(dict(name=NAME, height=HT, seed=SEED, measures=M, ok=not bad), fh, indent=1)
for k, m in M.items(): print('TALK CHECK %-18s %s %s%s%s' % (k, m['value'], m['limit'], '' if m['ok'] else '  FAIL', '  (%s)' % m['note'] if m.get('note') else ''))
print('TALK CHECK PASS' if not bad else 'TALK CHECK FAIL %d: %s' % (len(bad), ', '.join(bad))); sys.exit(1 if bad else 0)
