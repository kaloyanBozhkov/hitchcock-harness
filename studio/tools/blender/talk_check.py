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
  rest.moved           how far an arm at rest is turned from the pose the scene gave it: <= 45 degrees (it hangs, it is no T)
  control.*            the middle of the torso and of the head read as inside: > 0
  reach                how far a fingertip is from its target: <= 0.02 (past it, the arm is stretched)
  jump                 the most a fingertip's speed changes from one frame to the next, a cut aside: <= 0.055 (a pop)
  seeds.jump           the same over --seeds performances (default 12) with the gestures talk() picks
                       itself: other lines each time, in the close_up() sizes, and for two in a two_shot() and alone; from the
                       pose's numbers, nothing rendered
  cut                  how far the face turns from a shot's first frame to its second: <= 4 degrees (it is on the new lens at once)
  waist                a rigid-parts body only: how far the edges that meet across its waist at rest come apart: <= 0.005
                       (talk() leans such a body whole, about the hips; a bent waist opens a crack across it)
  repeat               the share of the talk's seconds that look like another one of them (the pose's channels within a tenth
                       of their spread): 0 (no loop)
  rest.roll            how far an upper arm or a forearm at rest is rolled about its own length from the pose the scene gave it,
                       the close-ups' tucked arms too: <= 30 degrees (a hand moved without its elbow's pole came to 56: cube
                       joints tear and the arm reads as broken; a soft arm that leans on a wide body comes to 26)
  lens                 how far the face is from its shot's lens in the close-ups, the middle of the frames without a glance: <= 9 degrees
  hands.*              the frames of a close_up() size with a resting or a held-up hand cut by its edge (its box 12 to 88 %
                       in the frame): 0
  feet.*               where the highest foot is in it: >= 1 (below the picture), but for a body whose head is too big (its WARN)
  frame.*              the framing rule on a close_up() size (talk.framing()): top >= 0.08, chin <= 0.65, the head's sides in frame
--only seeds: that one alone.
--with <TAG>: instead, NAME and that one side by side (stand_together()), each saying two lines: both in a two_shot(), each alone
in a close_up(), both again. The two-shots judged in the camera's picture, every third frame (in frame widths, and heights
for the feet), and every shot for who is in it and where each looks:
  own_side.<TAG>       how far a hand or a forearm goes over the other's body, when it is the nearer to the lens: <= 0.03
  heads_apart          the gap between the two heads: >= 0
  apart                the nearest the two come in space (m, a third of the vertices): >= 0.02
  feet                 where the highest foot is: >= 1 (below the picture)
  frame.<TAG>          the framing rule for each head (its side may touch the picture's: 0.05)
  seen.<shot>          who is in the picture on its first and its last frame: those it is of, no one else
  looks.<TAG>          how far off the lens it looks toward the other, the least of its lines and the other's (the middle of a
                       line's frames, + toward where the other stands, or stood in the shot of both): 5 to 42 degrees
                       (30 is the most it looks aside, CHEAT; its own posture turns the head and chest up to some 10 more)
  roll.<TAG>           rest.roll for each of them, in every shot it is in
Writes <film>/previz/TALKCHK/talk-check.json, prints TALK CHECK PASS, or TALK CHECK FAIL <the measures> (exit 1)."""
import contextlib, io, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'previz')); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from kit import *  # noqa: F401,F403
from kit import cast as kcast
from kit.cameras import SHOTS, cam_state, project
from kit.figures import FIGS, _body, _rig, clear_probes
import face as faces, meshfit, rig as rigs
K = sys.modules['kit.talk']

NAME = (arg('--name') or 'BAKER').upper(); SEED = int(arg('--seed', 1))
SAID = ('Look at this bread and tell me honestly.', 'Nobody ever told me about the butter.', 'We always bake everything in the morning.',
        'You know what I really want to say?', 'Maybe it was somebody from the kitchen.')
M = {}; WITH = (arg('--with') or '').upper(); Z = meshfit.ZONES; ARMS = [Z.index(b + sd) for b in ('uarm.', 'farm.', 'hand.') for sd in 'LR']


def measure(name, value, limit, ok, note=None):
    M[name] = dict(value=None if value is None else round(float(value), 4), limit=limit, ok=bool(ok), **({'note': note} if note else {}))


def report():
    clear_probes(); bad = [k for k, m in M.items() if not m['ok']]
    with open(os.path.join(S.outdir, 'talk-check.json'), 'w') as fh: json.dump(dict(name=NAME, with_=WITH or None, height=HT, seed=SEED, measures=M, ok=not bad), fh, indent=1)
    for k, m in M.items(): print('TALK CHECK %-18s %s %s%s%s' % (k, m['value'], m['limit'], '' if m['ok'] else '  FAIL', '  (%s)' % m['note'] if m.get('note') else ''))
    print('TALK CHECK PASS' if not bad else 'TALK CHECK FAIL %d: %s' % (len(bad), ', '.join(bad))); sys.exit(1 if bad else 0)


def meshes(arm):
    """a figure's body: its model's meshes, the face's apart, else its grey parts"""
    return [o for o in arm.children_recursive if o.get('character') and not faces.is_face(o)] or [o for o in arm.children if o.type == 'MESH' and not o.hide_render]


def weights(o, C=None):
    """(n, 16): each vertex's weight on each kit bone"""
    if o.parent_type == 'BONE' and not o.get('character'): return np.tile(np.eye(16)[Z.index(o.parent_bone)], (len(o.data.vertices), 1))
    if C: return rigs.skin_weights(o, C['rig'], C['kit_of'])
    W = np.zeros((len(o.data.vertices), 16)); idx = {g.index: Z.index(g.name) for g in o.vertex_groups if g.name in Z}
    for v in o.data.vertices:
        for g in v.groups:
            if g.group in idx: W[v.index, idx[g.group]] = g.weight
    return W


def verts(body_):
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in body_:
        e = o.evaluated_get(dg); me = e.to_mesh(); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co)
        m = np.array(e.matrix_world); out.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]); e.to_mesh_clear()
    return np.vstack(out)


def hand_box(sh, t, arm_, P, sd):
    """the share of a hand's box in the picture"""
    M_ = arm_.matrix_world; b = arm_.pose.bones['hand.' + sd]; r_ = K.thick(P, 'hand') * arm_.scale[0]; a = S.aspect[1] / S.aspect[0]; xs, ys = [], []
    for p in (M_ @ b.head, M_ @ b.tail):
        x, y, _ = project(sh, t, p); h = abs(project(sh, t, p + Vector((0, 0, r_)))[1] - y); xs += [x - h * a, x + h * a]; ys += [y - h, y + h]
    return max(0.0, min(1, max(xs)) - max(0, min(xs))) * max(0.0, min(1, max(ys)) - max(0, min(ys))) / ((max(xs) - min(xs)) * (max(ys) - min(ys)))


def off_lens(sh, t, arm_):
    """(how far the face is from the lens; its turn from the lens and the way to point p's, + to the picture's right (deg)) at t"""
    b = arm_.pose.bones['head']; e = eyes_world(arm_, t); lens = (cam_state(sh, t)[0] - e).normalized()
    look = ((arm_.matrix_world @ b.matrix).to_3x3() @ (b.bone.matrix_local.to_3x3().inverted() @ Vector((0, -1, 0)))).normalized()
    turn = lambda v: (math.degrees(math.atan2(v.y, v.x) - math.atan2(lens.y, lens.x)) + 180) % 360 - 180
    return math.degrees(look.angle(lens)), turn(look), lambda p: turn(Vector(p) - e)


def stood(arm_):
    """the upper arms' and forearms' matrices in the pose the scene gave the figure"""
    S.sc.frame_set(1); bpy.context.view_layer.update(); return {b + sd: arm_.pose.bones[b + sd].matrix.copy() for b in ('uarm.', 'farm.') for sd in 'LR'}


def rolled_by(arm_, was):
    """(how far its arm bones are rolled about their own length from stood()'s, the swing left out (deg); the worst one)"""
    def roll(m, n):
        a, b = m.to_3x3().normalized(), n.to_3x3().normalized(); return math.degrees((a.col[1].rotation_difference(b.col[1]) @ a.col[0]).angle(b.col[0]))
    return max((roll(m, arm_.pose.bones[b].matrix), b) for b, m in was.items())


SAY = SAID + ('That is terrible. Who would do such a thing?', 'Somebody ate all of my bread. Every single one!', 'No. That is snow. It never stops snowing in here.',
              'I baked these at four in the morning, and I was so proud of them.', 'You have flour on your nose.', "I don't even want to know who it was.", 'Just bring me more butter. And maybe, a very big apology.')


def seeds():
    """seeds.jump: the worst change of speed of a fingertip (m a frame, over its figure's height / 1.70)"""
    worst = (0.0, None); n = int(arg('--seeds', 12))
    for seed in range(1, n + 1):
        R = random.Random(seed); names = [NAME] + [WITH] * bool(WITH)
        with contextlib.redirect_stdout(io.StringIO()):
            setup('TALKCHK', 14.0, title='talk check'); who = [figure(t, height=float(arg('--height')) if arg('--height') and not WITH else None)[0] for t in names]
            if WITH: stand_together(*who, facing=270); two_shot(*who, 0.0, 4.4, id='1'); close_up(who[1], R.choice(list(K.CLOSE)), 4.4, 7.6, id='2'); close_up(who[0], R.choice(list(K.CLOSE)), 7.6, 10.2, id='3'); two_shot(*who, 10.2, 14.0, id='4')
            else:
                stand(who[0], 0.0, loc=(0, 0), facing=270)
                for i, size in enumerate(R.sample(list(K.CLOSE), 3) + ['medium']): close_up(who[0], size, 3.5 * i, 3.5 * i + 3.5, id=str(i + 1), side=R.choice((-20, 0, 15)))
            t = 0.5; lines = []
            for i, x in enumerate(R.sample(SAY, 4)): d = 0.24 * len(x.split()) + 0.4; lines.append(dict(who=names[i % len(names)], text=x, t=[t, t + d])); t += d + R.uniform(0.3, 0.9)
            for a in who: talk(a, lines, seed=seed)
        cuts = {F(s_['t0']) for s_ in SHOTS}
        for a in who:
            p = {}
            for f in range(1, S.nf + 1):
                e = _rig(a, f)
                for sd in 'LR': p.setdefault(sd, []).append(np.array(e.matrix_world @ e.pose.bones['hand.' + sd].tail))
            for sd, v in p.items():
                for i, x in enumerate(np.linalg.norm(np.diff(np.array(v), 2, axis=0), axis=1)):
                    if not cuts & {i + 2, i + 3}: worst = max(worst, (float(x) * 1.70 / FIGS[a.name]['height'], '%s %s hand, seed %d at %.2fs' % (a.name, sd, seed, sec(i + 2))))
        clear_probes()
    measure('seeds.jump', worst[0], '<= 0.055 (at 1.70 m)', worst[0] <= 0.055, worst[1])


def pair():
    """--with: the two in one picture"""
    global HT
    setup('TALKCHK', 14.0, title='talk check %s and %s' % (NAME, WITH)); who = [figure(NAME)[0], figure(WITH)[0]]; HT = max(FIGS[a.name]['height'] for a in who)
    stand_together(*who, facing=270)
    lines = [dict(who=n, text=x, t=[t, t + 2.6]) for n, x, t in ((NAME, SAID[1], 0.5), (WITH, SAID[0], 3.8), (NAME, SAID[3], 7.2), (WITH, SAID[4], 10.6))]
    was = {a.name: stood(a) for a in who}; rolled = {a.name: (0.0, None) for a in who}; two_shot(*who, 0.0, 7.0, id='1'); close_up(who[0], 'medium close-up', 7.0, 8.7, id='2'); close_up(who[1], 'close-up', 8.7, 10.5, id='3'); two_shot(*who, 10.5, 14.0, id='4')
    scores = {a.name: talk(a, lines, seed=SEED) for a in who}
    make_cameras(); clear_probes()
    if kcast.beauty(): kcast.bake_all()
    P_ = {a.name: (meshes(a), None) for a in who}; P_ = {n: (o, np.vstack([weights(x, kcast.RIGGED.get(n)) for x in o])) for n, (o, _) in P_.items()}
    has_ = lambda W, bones: W[:, [Z.index(b) for b in bones]].sum(1) > 0.5; worst = {NAME: (-9.0, None), WITH: (-9.0, None)}; gap = (9.0, None); foot = near = (9.0, None)
    for fr in range(1, S.nf + 1, 3):
        S.sc.frame_set(fr); t = sec(fr); sh = next(s for s in SHOTS if F(s['t0']) <= fr < F(s['t1']) or s is SHOTS[-1])
        for a in who:
            if a.name in sh['close_up'] and K.frame(scores[a.name], t)['w'] < 0.03: v = rolled_by(a, was[a.name]); rolled[a.name] = max(rolled[a.name], (v[0], '%s at %.2fs' % (v[1], t)))
        if len(sh['close_up']) < 2: continue
        V = {n: verts(o) for n, (o, _) in P_.items()}; X = {n: np.array([project(sh, t, p) for p in v]) for n, v in V.items()}
        tree = KDTree(len(V[NAME][::3]))
        for i, p in enumerate(V[NAME][::3]): tree.insert(p, i)
        tree.balance(); near = min(near, (min(tree.find(p)[2] for p in V[WITH][::3]), 'at %.2fs' % t))
        for n, m, left in ((NAME, WITH, 1), (WITH, NAME, -1)):
            hand = X[n][has_(P_[n][1], ('hand.L', 'hand.R', 'farm.L', 'farm.R'))]; torso = X[m][has_(P_[m][1], ('spine', 'hips'))]
            for y in np.arange(0.3, 1.0, 0.05):                   # band by band down the picture: past the other's near edge, and nearer to the lens than it is there
                h, b = (q[(q[:, 1] >= y) & (q[:, 1] < y + 0.05)] for q in (hand, torso))
                if len(b) < 3: continue
                edge = b[:, 0].min() if left > 0 else b[:, 0].max(); h = h[h[:, 2] < np.median(b[:, 2])]
                if len(h) and (d := float(((h[:, 0] - edge) * left).max())) > worst[n][0]: worst[n] = (d, 'at %.2fs, %.0f %% down' % (t, 100 * y))
        a, b = (X[n][has_(P_[n][1], ('head',))][:, 0] for n in (NAME, WITH)); gap = min(gap, (float(b.min() - a.max()), 'at %.2fs' % t))
        foot = min(foot, min((float(X[n][has_(P_[n][1], ('foot.L', 'foot.R'))][:, 1].min()), '%s at %.2fs' % (n, t)) for n in P_))
    for n, (d, note) in rolled.items(): measure('roll.' + n, d, '<= 30 deg', d <= 30, note)
    for n, (d, note) in worst.items(): measure('own_side.' + n, d, '<= 0.03', d <= 0.03, note)
    measure('heads_apart', gap[0], '>= 0', gap[0] >= 0, gap[1]); measure('apart', near[0], '>= 0.02', near[0] >= 0.02, near[1]); measure('feet', foot[0], '>= 1', foot[0] >= 1, foot[1])
    for sh in SHOTS:                                              # who is there
        got = []
        for f in (F(sh['t0']), F(sh['t1']) - 1): S.sc.frame_set(f); got.append(sorted(n for n, (o, _) in P_.items() if any(not x.hide_render for x in o)))
        measure('seen.' + sh['id'], len(got[0]), ', '.join(sh['close_up']), got == [sorted(sh['close_up'])] * 2, ' then '.join(', '.join(g) or 'no one' for g in got))
    for a, b in (who, who[::-1]):                                 # and where each looks: toward the other, not past CHEAT, the glances aside
        lines_ = []
        for l in lines:
            v = []
            for f in range(F(l['t'][0] + 0.8), F(l['t'][1]) + 1, 2):
                t = sec(f); sh = next(s for s in SHOTS if F(s['t0']) <= f < F(s['t1']) or s is SHOTS[-1])
                if a.name not in sh['close_up'] or any(g['on'] < t < g['back'] + 0.3 for g in scores[a.name]['glances']): continue
                S.sc.frame_set(f); _, x, to = off_lens(sh, t, a); v.append(math.copysign(1, to(eyes_world(b, t))) * x)
            if v: lines_.append((float(np.median(v)), 'as %s says "%s"' % (l['who'], l['text'][:24])))
        least, most = min(lines_), max(lines_); measure('looks.' + a.name, least[0], '5 to 42 deg', least[0] >= 5 and most[0] <= 42, '%s; the most %.1f' % (least[1], most[0]))
    for n in (NAME, WITH):
        f = K.framing('1', n); measure('frame.' + n, f['chin'], 'top >= 0.08, chin <= 0.65, sides in', f['top'] >= K.TOP and f['chin'] <= K.CHIN and f['left'] >= -0.05 and f['right'] <= 1.05, ', '.join('%s %.2f' % kv for kv in f.items()))
    report()


seeds()
if arg('--only') == 'seeds': HT = None; report()
if WITH: pair()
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
STOOD = stood(arm); given = {sd: ((T['hand.' + sd].location - arm.data.bones['uarm.' + sd].head_local).normalized()) for sd in 'LR'}                 # the arms as the scene left them
score = talk(arm, LINES, seed=SEED)
make_cameras(); clear_probes(); C = kcast.RIGGED.get(NAME)
if kcast.beauty(): kcast.bake_all()
body_ = meshes(arm)
W = np.vstack([weights(o, C) for o in body_]); base = np.cumsum([0] + [len(o.data.vertices) for o in body_])
tris = []
for o, b in zip(body_, base):
    o.data.calc_loop_triangles(); tris += [tuple(v + b for v in t.vertices) for t in o.data.loop_triangles]
arms = np.isin(W.argmax(1), ARMS); BODY = np.array([t for t in tris if not arms[list(t)].any()])            # the torso, the legs and the head, the arms off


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


S.sc.frame_set(1); clear_probes(); v = verts(body_); at = lambda b, u: arm.matrix_world @ arm.pose.bones[b].head.lerp(arm.pose.bones[b].tail, u)
for k, b in (('body', 'spine'), ('head', 'head')):        # the measure's own control: a point in the middle of each reads as deep inside
    d = depth(v, np.array([at(b, 0.5)])); measure('control.%s' % k, d, '> 0', d > 0)
waist = None
if P.get('rigid'):                                            # the vertices that meet across the waist at rest
    up, low = (np.nonzero(W[:, Z.index(b)] > 0.5)[0] for b in ('spine', 'hips')); rest = np.vstack([np.array([(o.matrix_basis @ q.co)[:] for q in o.data.vertices]) for o in body_]); tree = KDTree(len(low))
    for i in low: tree.insert(rest[i], int(i))
    tree.balance(); near = [(int(i), tree.find(rest[i])) for i in up]; waist = [(i, q[1]) for i, q in near if q[2] < 2e-3]; opened = (0.0, None)
worst = {}; moved = rolled = (0.0, None); lens = []; cut_ = {s['id']: 0 for s in SHOTS[1:]}; feet = {s['id']: 9.0 for s in SHOTS[1:]}; tips = {'L': [], 'R': []}; gap = (0.0, None); limb = {}
for sd in 'LR':
    h, f = Z.index('hand.' + sd), Z.index('farm.' + sd); limb[sd] = (np.nonzero(W[:, h] > 0.5)[0], np.nonzero(W[:, f] > 0.5)[0])
for fr in range(1, S.nf + 1):
    S.sc.frame_set(fr); t = sec(fr)
    for sd in 'LR':
        tip = arm.matrix_world @ arm.pose.bones['hand.' + sd].tail; tips[sd].append(np.array(tip)); gap = max(gap, ((tip - T['hand.' + sd].matrix_world.translation).length, '%s hand at %.2fs' % (sd, t)))
    if fr % 3: continue
    sh = next((x for x in SHOTS[1:] if F(x['t0']) <= fr < F(x['t1'])), None); w = K.frame(score, t)['w']
    if w < 0.03: rolled = max(rolled, (lambda v: (v[0], '%s at %.2fs' % (v[1], t)))(rolled_by(arm, STOOD)))
    if sh is None and w < 0.03:
        for sd in 'LR': b = arm.pose.bones; moved = max(moved, (math.degrees((b['hand.' + sd].tail - b['uarm.' + sd].head).angle(given[sd])), '%s arm at %.2fs' % (sd, t)))
    if sh:
        if not any(g['on'] < t < g['back'] + 0.3 for g in score['glances']): lens.append(off_lens(sh, t, arm)[0])
        cut_[sh['id']] += sum(0.12 < hand_box(sh, t, arm, P, sd) < 0.88 for sd in 'LR') if w < 0.03 or w > 0.95 else 0
        feet[sh['id']] = min([feet[sh['id']]] + [project(sh, t, arm.matrix_world @ arm.pose.bones['foot.' + sd].head)[1] for sd in 'LR'])
    v = verts(body_)
    if waist: opened = max(opened, (max(float(np.linalg.norm(v[a] - v[b])) for a, b in waist), 'at %.2fs' % t))
    for sd in 'LR':
        g = next((g['name'] for g in score['gestures'] if sd in g['hands'] and g['on'] <= t <= g['off'] + g['down']), 'rest')
        hand, fore = limb[sd]; fore = fore[along(v[fore], sd) > 0.5]; pts = v[np.concatenate([hand, fore])][::4]; d = depth(v, pts)
        if d > worst.get(g, (-99,))[0]: worst[g] = (d, '%s hand at %.2fs' % (sd, t))
lim = 0.02 * HT / 1.70
for g, (d, note) in sorted(worst.items()): measure('%s.inside' % g, d, 'reported' if g == 'rest' else '<= %.3f' % lim, g == 'rest' or d <= lim, note)
measure('rest.moved', moved[0], '<= 45 deg', moved[0] <= 45, moved[1]); measure('rest.roll', rolled[0], '<= 30 deg', rolled[0] <= 30, rolled[1]); measure('lens', np.median(lens), '<= 9 deg', np.median(lens) <= 9)
short = [g for g in PLAYED if g not in worst]
measure('gestures_played', len(PLAYED) - len(short), 'all %d its arms make' % len(PLAYED), not short, ', '.join(short) or None)
measure('reach', gap[0], '<= 0.02', gap[0] <= 0.02, gap[1])
cut = lambda f: any(abs(f - F(x['t0'])) <= 1 for x in SHOTS)                       # (the shot changes there: the hands may be elsewhere)
acc = max((float(a), '%s hand at %.2fs' % (sd, sec(i + 2))) for sd, p in tips.items() for i, a in enumerate(np.linalg.norm(np.diff(np.array(p), 2, axis=0), axis=1)) if not cut(i + 2))
if waist: measure('waist', opened[0], '<= 0.005', opened[0] <= 0.005, opened[1])
measure('jump', acc[0], '<= %.3f' % (0.055 * HT / 1.70), acc[0] <= 0.055 * HT / 1.70, acc[1])
def face(f): S.sc.frame_set(f); return (arm.matrix_world @ arm.pose.bones['head'].matrix).to_3x3() @ Vector((0, 0, 1))
turned = max((math.degrees(face(F(x['t0'])).angle(face(F(x['t0']) + 1))), 'shot ' + x['id']) for x in SHOTS[1:])
measure('cut', turned[0], '<= 4 deg', turned[0] <= 4, turned[1])
X = [K.frame(score, i / 12) for i in range(int(S.dur * 12))]; X = np.array([[x[k] for k in ('lean', 'twist', 'sway', 'nod', 'turn', 'tilt', 'shift')] + list(x['hands']['L'][0] + x['hands']['R'][0]) for x in X]); X = X / (X.std(0) + 1e-9)
w = np.stack([X[i:i + 12].ravel() for i in range(len(X) - 12)]); same = sum(any(np.abs(w[i] - w[j]).mean() < 0.1 for j in range(i + 12, len(w))) for i in range(len(w))) / len(w)
measure('repeat', same, '0', same == 0)
for size in K.CLOSE:
    f = K.framing(size.replace(' ', '-')); ok = f['top'] >= K.TOP and f['chin'] <= K.CHIN and f['left'] >= 0 and f['right'] <= 1
    n = size.replace(' ', '-'); measure('hands.' + n, cut_[n], '0', cut_[n] == 0); big = next(x for x in SHOTS if x['id'] == n).get('feet'); measure('feet.' + n, feet[n], 'reported' if big else '>= 1', big or feet[n] >= 1)
    measure('frame.' + n, f['chin'], 'top >= 0.08, chin <= 0.65, sides in', ok, ', '.join('%s %.2f' % kv for kv in f.items()))
report()
