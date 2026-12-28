"""Ears and tails that move along by themselves, in a beauty run (path C: a model with a rig of its own).

rig.py --path C finds them by name among the bones the kit does not drive and writes them in the model's record, rig.trails:
    {"tail": {"kind": "tail", "bones": ["Tail1", ...], "rest": [[turn, lift], ...]}, "ear.L": {"kind": "ear", "bones": [...]}, ...}
rest is how the chain is held, in degrees for each bone: to the character's left, and up (left out: as the file has it). play() runs
once per take, after the rig is baked (kit/cast.py bake_all()), and writes the chains' own keys; a model with no trails is not touched.

Each bone hangs on a damped spring (simulate()): its tip is drawn to where its parent would hold it, so it comes a little late when
the body speeds up or stops, and is still with it at an even pace. On top:
    a small sway of its own, and now and then an ear twitches (KINDS), from a seed made of the scene and the character
    what the character feels (feel(), as strong as it is): FELT; sad and crying let the ears down and the tail hang, happy and laughing
    raise the ears and wag the tail, anger lays the ears back
Never far from there: a bone bends at most its kind's `most` degrees, softly, however fast the head turns. Never through the body:
where a part of it would go deeper into the head, the torso or the thighs than it is at rest, it is pushed out again (Body), and it
stays over the floor (z 0; room()). What stands on the set, and the character's own arms, it does not know. The same scene gives the same keys.

All but play() and Body is plain numpy: tools/previz/test_trails.py."""
import math, random

import numpy as np

KINDS = {       # hz: how fast its spring is, from the first bone to the last; damp: 1 is no swing at all; most: degrees off its place; sway: degrees and Hz of its own; twitch: degrees (these, and FELT's, for the whole chain: share())
    'ear': dict(hz=(3.4, 2.8), damp=0.62, most=9.0, sway=(2.2, 0.23), twitch=14.0),
    'tail': dict(hz=(2.4, 1.5), damp=0.55, most=12.0, sway=(12.0, 0.31), twitch=0.0)}
# what a feeling does to a chain at full strength. to: which way it leans (WAYS) and by how many degrees; wag: degrees and Hz; sway: times its own
FELT = {
    'ear': {'happy': dict(to='up', by=9), 'laugh': dict(to='up', by=6), 'sad': dict(to='down', by=38), 'cry': dict(to='down', by=50), 'angry': dict(to='back', by=36)},
    'tail': {'happy': dict(wag=(24, 1.5)), 'laugh': dict(wag=(32, 2.1)), 'sad': dict(to='down', by=34, sway=0.4), 'cry': dict(to='down', by=44, sway=0.3), 'angry': dict(wag=(12, 2.6), sway=0.5)}}
WAYS = {'up': (0.0, 0.0, 1.0), 'down': (0.85, 0.15, -0.5), 'back': (0.25, 1.0, 0.1)}      # for the left side of the head: outward is mirrored for the right; a chain in the middle hangs straight down
TWITCH, EVERY = 0.30, (3.5, 8.0)        # s it takes; s from one to the next
LAG = 0.55                              # rad a bone swings and wags after the one before it: a wave down the tail
STEPS = 4                               # of the spring in a frame
JUMP = 0.5                              # chain lengths its base goes in one frame: that is no movement but a new place, and it starts anew there
SHARES = (1.0, 0.75, 0.5, 0.25, 0.0)    # of the way a chain is held, that room() tries
ROUNDS = 8                              # tries to push a bone out of the body, each step


def unit(v): return v / max(1e-12, float(np.linalg.norm(v)))


def about(axis, a):
    """the turn by a (rad) about an axis, 3 x 3"""
    x, y, z = unit(np.asarray(axis, float)); c, s = math.cos(a), math.sin(a); t = 1 - c
    return np.array([[t * x * x + c, t * x * y - s * z, t * x * z + s * y], [t * x * y + s * z, t * y * y + c, t * y * z - s * x], [t * x * z - s * y, t * y * z + s * x, t * z * z + c]])


def angle(a, b): return math.atan2(float(np.linalg.norm(np.cross(a, b))), float(np.dot(a, b)))


def between(a, b, share=1.0, most=None):
    """the shortest turn from direction a to b, or a share of it, or at most so much of it (rad)"""
    axis = np.cross(a, b); w = angle(a, b) * share
    if np.linalg.norm(axis) < 1e-9: return np.eye(3)
    return about(axis, w if most is None else min(w, most))


def even(M):
    """a matrix's turn without its scale, 3 x 3"""
    return np.array([unit(M[:3, i]) for i in range(3)]).T


def share(i, n):
    """bone i's part of a bend of the whole chain: the root bends twice as much as the tip"""
    w = [2 - j / max(1, n - 1) for j in range(n)]; return w[i] / sum(w)


def twitches(seed, seconds):
    """the seconds an ear starts to twitch at"""
    R = random.Random(seed); out, t = [], R.uniform(*EVERY)
    while t < seconds: out.append(t); t += R.uniform(*EVERY)
    return out


def wish(chain, i, t, felt, axes, along, own):
    """the turn (3 x 3, world) that brings bone i from where its parent holds it to where the character wants it at t: how the chain is held, its
    sway, what is felt. axes: the character's left, back and up as the bone's parent carries them (columns); along: the way it points; own: {phase, twitch: [s]}"""
    k, n = KINDS[chain['kind']], len(chain['bones']); part = share(i, n); feels = [(v, FELT[chain['kind']][m]) for m, v in felt.items() if m in FELT[chain['kind']]]
    turn, lift = (chain.get('rest') or [(0, 0)] * n)[i]; calm = 1.0
    for v, f in feels: calm *= 1 + v * (f.get('sway', 1.0) - 1)
    wave = lambda hz: math.sin(2 * math.pi * hz * t + own['phase'] - LAG * i); side = part * k['sway'][0] * calm * wave(k['sway'][1])
    for v, f in feels:
        if 'wag' in f: side += part * v * f['wag'][0] * wave(f['wag'][1])
    for s in own['twitch']: side += part * k['twitch'] * math.sin(math.pi * min(1.0, max(0.0, (t - s) / TWITCH))) ** 2
    up = axes[:, 2]; level = np.cross(along, up); R = about(up, math.radians(-turn)) @ (about(level, math.radians(lift)) if np.linalg.norm(level) > 1e-3 else np.eye(3))
    swing = np.cross(axes[:, 1], along) if chain['kind'] == 'ear' else up                 # (an ear sways in the head's own plane, a tail from side to side)
    R = (about(swing, math.radians(side)) if np.linalg.norm(swing) > 1e-3 else np.eye(3)) @ R
    for v, f in feels:
        if 'to' in f:
            out, back, high = WAYS[f['to']]; goal = axes @ unit(np.array([out * chain.get('side', 0), back, high if chain.get('side') or f['to'] != 'down' else -1.0]))
            R = between(R @ along, goal, most=math.radians(v * part * f['by'])) @ R
    return R


def simulate(chain, carry, first, rel, felt, seed, fps, touch=None, curl=None):
    """The chain over a take. carry: the matrices (frames, 4, 4), in the world, of the bone it hangs on; first: that bone's own turn at rest (3 x 3, its
    columns in the character's axes: left, back, up); rel: each bone's matrix at rest in the one before it (the first's in the bone it hangs on), and its
    length: [(4 x 4, length)]; felt: {mood: strength} a frame; touch(i, M, f): how to get bone i, at M, out of the body on frame f, (the way out, how far, the
    point from the bone's root), or None; curl: how much of the way it is held (rest) there is room for on each
    frame, 0 to 1 (room()). Returns the bones' own turns (frames, bones, 3, 3), each on top of its rest: what a pose bone's rotation is"""
    k, n = KINDS[chain['kind']], len(rel); R = random.Random(seed); own = dict(phase=R.uniform(0, 2 * math.pi), twitch=twitches(seed + '.', len(carry) / fps) if k['twitch'] else [])
    ends = lambda pair, i: pair[0] + (pair[1] - pair[0]) * i / max(1, n - 1); size = float(np.linalg.norm(carry[0][:3, 0])); reach = size * sum(l for _, l in rel)
    rests = []; T = np.asarray(first, float)
    for m, _ in rel: T = T @ even(m); rests.append(T)                                     # each bone's turn at rest, in the character's axes
    rested = lambda f: chain if curl is None or not chain.get('rest') else dict(chain, rest=[[x * curl[f] for x in p] for p in chain['rest']])
    held = [np.asarray(first, float)] + rests[:-1]; tip, speed, goal = [None] * n, [None] * n, [None] * n; out = np.zeros((len(carry), n, 3, 3)); h = 1 / (fps * STEPS)
    for f in range(len(carry)):
        kept = rested(f); was = carry[max(0, f - 1)]; new = f == 0 or np.linalg.norm(carry[f][:3, 3] - was[:3, 3]) > JUMP * reach
        for s in range(1 if new else STEPS):
            q = 1.0 if new else (s + 1) / STEPS; M = was * (1 - q) + carry[f] * q; M = np.block([[even(M) * size, M[:3, 3:]], [np.zeros((1, 3)), np.ones((1, 1))]]); t = (f + q - 1) / fps
            for i, (m, length) in enumerate(rel):
                H = M @ m; root, turned, l = H[:3, 3], even(H), size * length; along = turned[:, 1]; axes = even(M) @ held[i].T; W = wish(kept, i, t, felt[f], axes, along, own); want = W @ along; aim = root + l * want
                if new: p = aim
                else:
                    w, moved = 2 * math.pi * ends(k['hz'], i), (aim - goal[i]) / h; had = moved if speed[i] is None else speed[i]; v = had + h * (w * w * (aim - tip[i]) - 2 * k['damp'] * w * (had - moved)); p = tip[i] + h * v
                off = angle(want, unit(p - root)); most = math.radians(k['most']); way = between(want, unit(p - root), share=most * math.tanh(off / most) / off if off > 1e-6 else 0.0) @ want
                for _ in range(ROUNDS if touch else 0):
                    B = np.eye(4); B[:3, :3] = between(want, way) @ W @ turned * size; B[:3, 3] = root; hit = touch(i, B, f)
                    if hit is None: break
                    axis = np.cross(hit[2], hit[0]); arm = float(np.linalg.norm(hit[2]))              # turned about its root, the way that brings that point out
                    if np.linalg.norm(axis) < 0.2 * arm: axis = np.cross(hit[2], axes[:, 1]); axis = 0.2 * arm * unit(axis if np.linalg.norm(axis) > 1e-3 * arm else axes[:, 0])      # (pushed straight back along itself: it folds, backward)
                    way = about(axis, min(0.3, hit[1] / max(1e-6, float(np.linalg.norm(axis))))) @ way
                p = root + l * way; speed[i] = None if new else (p - tip[i]) / h; tip[i], goal[i] = p, aim; own_turn = between(want, way) @ W; N = np.eye(4); N[:3, :3] = own_turn @ turned * size; N[:3, 3] = root
                out[f, i] = turned.T @ own_turn @ turned; M = N
    return out


def still(chain, M, first, rel):
    """the chain's bones (4 x 4, world) where it hangs on M without moving or feeling anything"""
    out, T = [], np.asarray(first, float); size = float(np.linalg.norm(M[:3, 0]))
    for i, (m, _) in enumerate(rel):
        H = M @ m; H[:3, :3] = wish(chain, i, 0.0, {}, even(M) @ T.T, even(H)[:, 1], dict(phase=LAG * i, twitch=[])) @ H[:3, :3]; out.append(H); T = T @ even(m); M = H
    return out


def room(low, fps):
    """how much of the way a tail is held there is room for over the floor on each frame, 0 to 1. low(f, share): how far under the floor it would be
    (m) held by that share. Who lies down on the side it is curled to has it straight behind instead; there in half a second, before it is needed"""
    def most(f):
        under = []
        for k in SHARES:
            under.append(low(f, k))
            if under[-1] <= 0: return k
        return SHARES[int(np.argmin(under))]                                             # (none is over the floor: the one least under it)
    need = np.array([most(f) for f in range(low.frames)])
    if need.min() == 1: return None
    n = max(1, round(fps / 4)); pad = np.pad(need, 2 * n, 'edge'); least = np.array([pad[f:f + 2 * n + 1].min() for f in range(len(need) + 2 * n)]); return np.convolve(least, np.ones(2 * n + 1) / (2 * n + 1), 'valid')


def spread(points, n):
    """n of the points (k, 3) that lie as far from each other as they can: the outermost first"""
    if len(points) <= n: return points
    got = [int(np.argmax(np.linalg.norm(points - points.mean(0), axis=1)))]; near = np.linalg.norm(points - points[got[0]], axis=1)
    while len(got) < n: got.append(int(near.argmax())); near = np.minimum(near, np.linalg.norm(points - points[got[-1]], axis=1))
    return points[got]


class Body:
    """What a chain must not go through, and where its own skin is: read off the model's meshes at rest. The head's faces ride its bone, the torso's and the
    thighs' theirs. A point of the chain may be as deep in them as it is at rest (its root is), and SLACK more"""
    PARTS, POINTS, SLACK = ('head', 'spine', 'hips', 'thigh.L', 'thigh.R'), 32, 0.004      # SLACK: of the body's height

    def __init__(self, rig, meshes, kit_of, drive, own, height):
        from mathutils.bvhtree import BVHTree
        self.trees, self.skins, self.at, self.free, self.slack, self.worst = {}, {}, {}, {}, self.SLACK * height, 0.0; own = set(own); faces = {k: ([], []) for k in self.PARTS}; skins = {b: [] for b in own}; back = rig.matrix_world.inverted()
        for o in meshes:
            me, names, M = o.data, {g.index: g.name for g in o.vertex_groups}, np.array(back @ o.matrix_world); co = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('co', co); co = np.c_[co.reshape(-1, 3), np.ones(len(co) // 3)] @ M.T[:, :3]; main = []
            for v in me.vertices:
                g = max(v.groups, key=lambda g: g.weight if names.get(g.group) in kit_of else -1, default=None); main.append(names.get(g.group) if g else None)
            for i, b in enumerate(main):
                if b in own: skins[b].append(co[i])
            part = [None if b in own or b is None else kit_of.get(b) for b in main]; me.calc_loop_triangles(); shared = {k: {} for k in self.PARTS}
            for t in me.loop_triangles:
                k = part[t.vertices[0]]
                if k in faces and all(part[i] == k for i in t.vertices):
                    pts, tris = faces[k]; tri = []
                    for i in t.vertices:
                        if i not in shared[k]: shared[k][i] = len(pts); pts.append(co[i])
                        tri.append(shared[k][i])
                    tris.append(tri)
        inside = lambda b, p: np.array(rig.data.bones[b].matrix_local.inverted()) @ np.r_[p, 1.0]
        for k, (pts, tris) in faces.items():
            if tris: pts = np.array([inside(drive[k], p)[:3] for p in pts]); self.trees[k] = (drive[k], BVHTree.FromPolygons(pts.tolist(), tris), pts.min(0), pts.max(0))
        for b, pts in skins.items():
            self.skins[b] = np.array([inside(b, p) for p in spread(np.array(pts), self.POINTS)]).reshape(-1, 4)

    def depths(self, points, frame):
        """how deep each point (n, 4; world) is in the body on a frame, and the way out: [(m, way or None)]"""
        out = [(-p[2], np.array([0, 0, 1.0])) if p[2] < 0 else (0.0, None) for p in points]            # (the floor)
        for b, tree, low, high in self.trees.values():
            M, I, size = self.at[b][frame]; at = (points @ I.T)[:, :3]
            for j in np.where((at > low).all(1) & (at < high).all(1))[0]:
                on, n, _, _ = tree.find_nearest(at[j].tolist())
                if on is None: continue
                d = at[j] - np.array(on); far = float(np.linalg.norm(d)) * size
                if far > out[j][0] and np.dot(d, n) < -0.8 * np.linalg.norm(d) and far < 0.25 * self.slack / self.SLACK: out[j] = (far, unit(M[:3, :3] @ np.array(n)))       # (straight behind a face: beside an open rim is not inside)
        return out

    def resting(self, bones, mats):
        """how deep each point is where the chain rests: it may be so all along"""
        for b, M in zip(bones, mats): self.free[b] = np.array([max(d, e) for d, e in zip(self.free.get(b, [0.0] * len(self.skins[b])), [d for d, _ in self.depths(self.skins[b] @ M.T, 0)])])

    def touch(self, bones, rel):
        """simulate()'s touch: a bone's own skin and the next one's, as if that went straight on: a tail bends out of the way before its end is there"""
        def one(i, M, frame):
            worst = (1e-5, None, None)
            for b, B in [(bones[i], M)] + ([(bones[i + 1], M @ rel[i + 1][0])] if i + 1 < len(bones) else []):
                pts = self.skins[b] @ B.T
                for (d, way), free, p in zip(self.depths(pts, frame), self.free[b], pts):
                    if d - free - self.slack > worst[0]: worst = (d - free - self.slack, way, p[:3] - M[:3, 3])
            return (worst[1], worst[0], worst[2]) if worst[1] is not None else None
        return one


def hold(rig, trails):
    """a rig at rest with its chains held as the record says (rest), for a picture of the model: nothing moves"""
    from mathutils import Matrix
    held = [c for c in trails.values() if c.get('rest') and all(b in rig.data.bones for b in c['bones'])]
    if not held: return
    rig.animation_data_clear(); rig.data.pose_position = 'POSE'; world = lambda b: np.array(rig.matrix_world @ rig.data.bones[b].matrix_local)
    for pb in rig.pose.bones:
        for c in list(pb.constraints): pb.constraints.remove(c)
        pb.matrix_basis = Matrix.Identity(4)
    for c in held:
        on = rig.data.bones[c['bones'][0]].parent.name; M = world(on); first = even(M); rel = [(np.array(rig.data.bones[b].parent.matrix_local.inverted() @ rig.data.bones[b].matrix_local), rig.data.bones[b].length) for b in c['bones']]
        for b, (m, _), N in zip(c['bones'], rel, still(c, M, first, rel)): pb = rig.pose.bones[b]; pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Matrix((even(M @ m).T @ even(N)).tolist()).to_quaternion(); M = N


def play(key, r, trails, seed, fps, felt):
    """the chains of a baked rig (kit/cast.py RIGGED's r) keyed over the take. Returns {chains, bones, deepest_mm: how much deeper than at rest any of it is in the body}"""
    import bpy
    from .core import S, fcurves
    from . import cast
    rig, sc = r['rig'], S.sc; f0, f1 = sc.frame_start, sc.frame_end; bones = rig.data.bones; meshes = [o for o in rig.children_recursive if o.type == 'MESH' and not o.get('hh_face')]
    chains = {n: c for n, c in trails.items() if all(b in bones for b in c['bones'])}; own = [b for c in chains.values() for b in c['bones']]
    if not chains: return None
    parents = {b.name: b.parent.name if b.parent else None for b in bones}; mats = lambda M: np.array(M)
    body = Body(rig, meshes, r['kit_of'], r['drive'], own, _tall(meshes))
    need = {t[0] for t in body.trees.values()} | {parents[c['bones'][0]] for c in chains.values()}; seen = {b: [] for b in need}
    for f in range(f0, f1 + 1):
        sc.frame_set(f); W = rig.matrix_world
        for b in need: seen[b].append(mats(W @ rig.pose.bones[b].matrix))
    body.at = {b: [(M, np.linalg.inv(M), float(np.linalg.norm(M[:3, 0]))) for M in seen[b]] for b in need}; curves = {(fc.data_path, fc.array_index): fc for fc in fcurves(rig)}; frames = np.arange(f0, f1 + 1, dtype=float); deepest = 0.0
    for name, c in chains.items():
        on = parents[c['bones'][0]]; rel = [(mats(bones[parents[b]].matrix_local.inverted() @ bones[b].matrix_local), bones[b].length) for b in c['bones']]; turned = even(mats(r['arm'].matrix_world.inverted() @ rig.matrix_world)); first = turned @ even(mats(bones[on].matrix_local))
        tip = turned @ mats(bones[c['bones'][-1]].tail_local); mid = turned @ mats(bones[on].head_local); c = dict(c, side=int(np.sign(tip[0] - mid[0])) if abs(tip[0] - mid[0]) > 0.15 * sum(l for _, l in rel) else 0)
        for quiet in (dict(c, rest=None), c): body.resting(c['bones'], still(quiet, seen[on][0], first, rel))          # how deep its own skin is in the body as the file has it, and as it is held
        def low(f, share): return max(float((-(body.skins[b] @ M.T)[:, 2] - body.slack).max()) for b, M in zip(c['bones'], still(dict(c, rest=[[x * share for x in p] for p in c['rest']]), seen[on][f], first, rel)))
        low.frames = len(frames); curl = room(low, fps) if c.get('rest') else None
        turns = simulate(c, np.array(seen[on]), first, rel, felt, '%s %s %s' % (seed, key, name), fps, body.touch(c['bones'], rel), curl); deepest = max(deepest, _deepest(body, c['bones'], turns, seen[on], rel))
        for i, b in enumerate(c['bones']): _key(rig, b, turns[:, i], frames, curves)
    return dict(chains=sorted(chains), bones=len(own), deepest_mm=round(1000 * deepest, 1))


def _tall(meshes):
    z = [(o.matrix_world @ v.co).z for o in meshes for v in list(o.data.vertices)[::7]]; return max(z) - min(z)


def _deepest(body, bones, turns, on, rel):
    """how much deeper than at rest any of a chain's skin is in the body, on every third frame (m)"""
    worst = 0.0
    for f in range(0, len(turns), 3):
        M = on[f]
        for i, (m, _) in enumerate(rel):
            M = M @ m; M[:3, :3] = M[:3, :3] @ turns[f, i]; b = bones[i]
            worst = max(worst, max((d - free for (d, w), free in zip(body.depths(body.skins[b] @ M.T, f), body.free[b])), default=0.0))
    return worst


def _key(rig, bone, turns, frames, curves):
    """a bone's turns as its keys, a quaternion a frame"""
    from mathutils import Matrix
    pb = rig.pose.bones[bone]; pb.rotation_mode = 'QUATERNION'; qs, last = [], None
    for T in turns:
        q = Matrix(T.tolist()).to_quaternion()
        if last is not None and q.dot(last) < 0: q.negate()
        qs.append(list(q)); last = q
    path = pb.path_from_id('rotation_quaternion')
    for i in range(4):
        fc = curves.get((path, i))
        if fc is None or len(fc.keyframe_points) != len(frames):
            for f, q in zip(frames, qs): pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', index=i, frame=f)
            continue
        fc.keyframe_points.foreach_set('co', np.stack([frames, [q[i] for q in qs]], 1).ravel()); fc.update()
