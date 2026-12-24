"""A talking figure measured on its real mesh (#19, story R6): every gesture of kit/talk.py, each hand, and a whole talk, a
scene script and its measurer in one, as figure_check.py is for the moves. Through the slot wrapper (from the sandbox, the
Mac's runner: python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/talk_check.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/talk_check.py -- --film <film> --name <BAKER> [--height <m>] [--seed <n>] [--beauty draft]
The figure: --name, a tag blender/cast.json pins (its model bound in --beauty draft, on any rig path), else the mannequin.
It says four made-up lines (timed from their text), one gesture asked for on each hand of each, in a medium close_up().
The measures (world metres; a limit times height / 1.70 where it says so):
  <gesture>.in_body, .in_head   how deep a hand's or a forearm's vertices go into the torso or the head while it plays (the
                       vertices with more than half their weight there, against the mesh of the other at its nearest point;
                       the forearm's half toward the elbow left out: it lies against the side at rest): <= 0.02. Below 0 it is outside, that
                       far from it at its nearest. control.*: the middle of the torso and of the head read as deep inside
  rest.in_body, rest.in_head    the same between the gestures: reported (the pose the scene gave it)
  reach                how far a fingertip is from its target: <= 0.02 (past it, the arm is stretched)
  jump                 the most a fingertip's speed changes from one frame to the next, a cut aside: <= 0.045 (a pop)
  repeat               the share of the talk's seconds that look like another one of them (the pose's channels within a tenth
                       of their spread): 0 (no loop)
  frame.*              the framing rule on the shot (talk.framing()): top >= 0.08, chin <= 0.65, the head's sides in frame
Writes <film>/previz/TALKCHK/talk-check.json, prints TALK CHECK PASS, or TALK CHECK FAIL <the measures> (exit 1)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'previz')); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from kit import *  # noqa: F401,F403
from kit import cast as kcast
from kit.figures import FIGS, _body, clear_probes
import face as faces, meshfit, rig as rigs
K = sys.modules['kit.talk']

NAME = (arg('--name') or 'BAKER').upper(); SEED = int(arg('--seed', 1))
SAID = ('Look at this bread and tell me honestly.', 'Nobody ever told me about the butter.', 'We always bake everything in the morning.',
        'You know what I really want to say?', 'Maybe it was somebody from the kitchen.')
setup('TALKCHK', 4.2 * len(K.GESTURES) + 1.0, title='talk check ' + NAME)
arm, T = figure(NAME, height=float(arg('--height')) if arg('--height') else None); P = _body(arm); s = arm.scale[0]; HT = FIGS[NAME]['height']
stand(arm, 0.0, loc=(0, 0), facing=270)
close_up(arm, 'medium', 0.0, S.dur, id='1')
LINES = []
for i, (g, text) in enumerate(zip(K.GESTURES, SAID)):
    t = 0.8 + 4.2 * i; n = len(text.split()); LINES.append(dict(who=NAME, text=text, t=[t, t + 3.0], gestures={2: g, n - 1: g}))
score = talk(arm, LINES, seed=SEED)
M = {}


def measure(name, value, limit, ok, note=None):
    M[name] = dict(value=None if value is None else round(float(value), 4), limit=limit, ok=bool(ok), **({'note': note} if note else {}))


make_cameras(); clear_probes(); C = kcast.RIGGED.get(NAME)
if kcast.beauty(): kcast.bake_all()
body_ = [o for o in arm.children_recursive if o.get('character') and not faces.is_face(o)] or [o for o in arm.children if o.type == 'MESH' and not o.hide_render]
Z = meshfit.ZONES; TORSO, HEAD = [Z.index(b) for b in ('hips', 'spine')], [Z.index('head')]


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
zone = W.argmax(1); of = lambda zs: [t for t in tris if all(zone[v] in zs for v in t)]
FACES = {'body': of(TORSO), 'head': of(HEAD)}


def verts():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in body_:
        e = o.evaluated_get(dg); me = e.to_mesh(); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co)
        m = np.array(e.matrix_world); out.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]); e.to_mesh_clear()
    return np.vstack(out)


def along(v, sd):
    """how far along the forearm each vertex is, 0 the elbow, 1 the wrist"""
    pb = arm.pose.bones['farm.' + sd]; h, t = (np.array(arm.matrix_world @ p) for p in (pb.head, pb.tail)); d = t - h; return (v - h) @ d / (d @ d)


def depth(tree, pts):
    """how deep the deepest of pts is behind the mesh's nearest face; none inside: minus the nearest one's distance to it"""
    deep = near = -9.0
    for p in pts:
        co, no, _, d = tree.find_nearest(p)
        if co is None: continue
        near = max(near, -d)
        if (Vector(p) - co).dot(no) < 0 and d > deep:
            up = tree.ray_cast(Vector(p) + no * 1e-5, no)[0]                          # inside: a way out along the face's normal, and one the other way
            if up is not None and tree.ray_cast(Vector(p) - no * 1e-5, -no)[0] is not None: deep = d
    return deep if deep > 0 else near


S.sc.frame_set(1); clear_probes(); v = verts(); at = lambda b, u: arm.matrix_world @ arm.pose.bones[b].head.lerp(arm.pose.bones[b].tail, u)
for k, b in (('body', 'spine'), ('head', 'head')):        # the measure's own control: a point in the middle of each reads as deep inside
    d = depth(BVHTree.FromPolygons(v.tolist(), FACES[k]), [at(b, 0.5)]); measure('control.%s' % k, d, '>= %.3f' % (0.05 * HT / 1.70), d >= 0.05 * HT / 1.70)
worst = {}; tips = {'L': [], 'R': []}; gap = 0.0; limb = {}
for sd in 'LR':
    h, f = Z.index('hand.' + sd), Z.index('farm.' + sd); limb[sd] = (np.nonzero(W[:, h] > 0.5)[0], np.nonzero(W[:, f] > 0.5)[0])
for fr in range(1, S.nf + 1):
    S.sc.frame_set(fr); t = sec(fr)
    for sd in 'LR':
        tip = arm.matrix_world @ arm.pose.bones['hand.' + sd].tail; tips[sd].append(np.array(tip)); gap = max(gap, (tip - T['hand.' + sd].matrix_world.translation).length)
    if fr % 2: continue
    v = verts(); trees = {k: BVHTree.FromPolygons(v.tolist(), f) for k, f in FACES.items() if f}
    for sd in 'LR':
        g = next((g['name'] for g in score['gestures'] if sd in g['hands'] and g['on'] <= t <= g['off'] + g['down']), 'rest')
        hand, fore = limb[sd]; fore = fore[along(v[fore], sd) > 0.5]; pts = v[np.concatenate([hand, fore])]
        for k, tree in trees.items():
            d = depth(tree, pts)
            if d > worst.get((g, k), (-99,))[0]: worst[(g, k)] = (d, '%s hand at %.2fs' % (sd, t))
lim = 0.02 * HT / 1.70
for (g, k), (d, note) in sorted(worst.items()): measure('%s.in_%s' % (g, k), d, 'reported' if g == 'rest' else '<= %.3f' % lim, g == 'rest' or d <= lim, note)
short = [g for g in K.GESTURES if (g, 'body') not in worst and K.can(P, g)]
measure('gestures_played', len(K.GESTURES) - len(short), 'every one the arm makes', not short, ', '.join(short) or None)
measure('reach', gap, '<= 0.02', gap <= 0.02)
acc = max((float(a), '%s hand at %.2fs' % (sd, sec(i + 2))) for sd, p in tips.items() for i, a in enumerate(np.linalg.norm(np.diff(np.array(p), 2, axis=0), axis=1)))
measure('jump', acc[0], '<= %.3f' % (0.045 * HT / 1.70), acc[0] <= 0.045 * HT / 1.70, acc[1])
X = [K.frame(score, i / 12) for i in range(int(S.dur * 12))]; X = np.array([[x[k] for k in ('lean', 'twist', 'sway', 'nod', 'turn', 'tilt', 'shift')] + list(x['hands']['L'][0] + x['hands']['R'][0]) for x in X]); X = X / (X.std(0) + 1e-9)
w = np.stack([X[i:i + 12].ravel() for i in range(len(X) - 12)]); same = sum(any(np.abs(w[i] - w[j]).mean() < 0.1 for j in range(i + 12, len(w))) for i in range(len(w))) / len(w)
measure('repeat', same, '0', same == 0)
fr_ = K.framing('1')
for k, ok in (('top', fr_['top'] >= K.TOP), ('chin', fr_['chin'] <= K.CHIN), ('left', fr_['left'] >= 0), ('right', fr_['right'] <= 1)): measure('frame.' + k, fr_[k], 'the framing rule', ok)
clear_probes(); bad = [k for k, m in M.items() if not m['ok']]
with open(os.path.join(S.outdir, 'talk-check.json'), 'w') as fh: json.dump(dict(name=NAME, height=HT, seed=SEED, measures=M, ok=not bad), fh, indent=1)
for k, m in M.items(): print('TALK CHECK %-18s %s %s%s%s' % (k, m['value'], m['limit'], '' if m['ok'] else '  FAIL', '  (%s)' % m['note'] if m.get('note') else ''))
print('TALK CHECK PASS' if not bad else 'TALK CHECK FAIL %d: %s' % (len(bad), ', '.join(bad))); sys.exit(1 if bad else 0)
