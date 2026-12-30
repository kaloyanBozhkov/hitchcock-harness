"""Ears and tails that move along by themselves, in a beauty run (path C: a model with a rig of its own).

rig.py --path C finds them by name among the bones the kit does not drive and writes them in the model's record, rig.trails:
    {"tail": {"kind": "tail", "bones": ["Tail1", ...], "rest": [[turn, lift], ...]}, "ear.L": {"kind": "ear", "bones": [...]}, ...}
rest is how the chain is held, in degrees for each bone: to the character's left, and up (left out: as the file has it). play() runs
once per take, after the rig is baked (kit/cast.py bake_all()), and writes the chains' own keys; a model with no trails is not touched.

Each bone hangs on a damped spring (simulate()): its tip is drawn to where its parent would hold it, so it comes a little late when
the body speeds up or stops, and is still with it at an even pace. On top:
    a small sway of its own, and now and then an ear twitches (KINDS), from a seed made of the scene and the character
    what the character feels (feel(), as strong as it is): FELT; sad and crying let the ears down and the tail hang, happy and laughing
    raise the ears and wag the tail, anger lays the ears back; surprise raises them and holds the tail still. Ears that hang already stay down; a short round tail wags a little
Nothing jumps. The spring follows the path of the body evened out over SMOOTH seconds (evened()), or every step of a walk would shake a tail; a bone bends
at most its kind's `most` degrees off its place, softly, however fast the head turns. And it is never pushed: where the whole bend would take a part of it that
stands clear into the head, the torso or the thighs (Body), or under the floor (z 0), it is only bent as far as there is room (room()), and it comes there
and goes back over half a second, before it is needed. An ear is then nearer to its rest; a tail more straight behind, as it is in the file.
What stands on the set, and the character's own arms, it does not know. The same scene gives the same keys.

All but play() and Body is plain numpy: tools/previz/test_trails.py."""
import math, random

import numpy as np

KINDS = {       # hz: how fast its spring is, from the first bone to the last; damp: 1 is no swing at all; most: degrees off its place; sway: degrees and Hz of its own; twitch: degrees (these, and FELT's, for the whole chain: share())
    'ear': dict(hz=(3.4, 2.8), damp=0.62, most=9.0, sway=(2.2, 0.23), twitch=14.0),
    'tail': dict(hz=(2.4, 1.5), damp=0.55, most=12.0, sway=(12.0, 0.31), twitch=0.0),
    'hair': dict(hz=(2.8, 2.0), damp=0.45, most=12.0, sway=(3.0, 0.27), twitch=0.0)}         # a loose strand, a bun: rig.py --trail hair...=<bones>; it feels nothing
# what a feeling does to a chain at full strength. to: which way it leans (WAYS) and by how many degrees; wag: degrees and Hz; sway: times its own
FELT = {
    'ear': {'happy': dict(to='up', by=9), 'laugh': dict(to='up', by=6), 'sad': dict(to='down', by=38), 'cry': dict(to='down', by=50), 'angry': dict(to='back', by=36), 'surprised': dict(to='up', by=14)},
    'tail': {'happy': dict(wag=(24, 1.5)), 'laugh': dict(wag=(32, 2.1)), 'sad': dict(to='down', by=34, sway=0.4), 'cry': dict(to='down', by=44, sway=0.3), 'angry': dict(wag=(12, 2.6), sway=0.5), 'surprised': dict(sway=0.2)}}
FELT['hair'] = {m: {} for m in FELT['ear']}
WAYS = {'up': (0.0, 0.0, 1.0), 'down': (0.85, 0.15, -0.5), 'back': (0.25, 1.0, 0.1)}      # for the left side of the head: outward is mirrored for the right; a chain in the middle hangs straight down
TWITCH, EVERY = 0.30, (3.5, 8.0)        # s it takes; s from one to the next
HANGS = 0.25                            # over the last so much of the way down (of its length) an ear leans less and less: no edge its own sway could cross
STUB = 3                                # bones a tail needs to wag as far as FELT says; a shorter one (a rabbit's, one bone) wags by its share
LAG = 0.55                              # rad a bone swings and wags after the one before it: a wave down the tail
STEPS = 4                               # of the spring in a frame
JUMP = 0.5                              # chain lengths its base goes in one frame: that is no movement but a new place, and it starts anew there
SMOOTH = 0.5                            # s: over how long the body's path, what is felt and the room there is are evened out
SOFT = 0.25                             # s: the same for the chain's own turns, at the end
SHARES = tuple(1 - i / 8 for i in range(9))    # of its whole bend, that room() tries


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
    short = min(1.0, n / STUB) if chain['kind'] == 'tail' else 1.0                         # (one bone would take a whole tail's wag)
    wave = lambda hz: math.sin(2 * math.pi * hz * t + own['phase'] - LAG * i); side = part * k['sway'][0] * calm * short * wave(k['sway'][1])
    for v, f in feels:
        if 'wag' in f: side += part * v * f['wag'][0] * short * wave(f['wag'][1])
    for s in own['twitch']: side += part * k['twitch'] * math.sin(math.pi * min(1.0, max(0.0, (t - s) / TWITCH))) ** 2
    up = axes[:, 2]; level = np.cross(along, up); R = about(up, math.radians(-turn)) @ (about(level, math.radians(lift)) if np.linalg.norm(level) > 1e-3 else np.eye(3))
    swing = {'ear': np.cross(axes[:, 1], along), 'tail': up, 'hair': axes[:, 1]}[chain['kind']]          # (an ear sways in the head's own plane, a tail and loose hair from side to side)
    R = (about(swing, math.radians(side)) if np.linalg.norm(swing) > 1e-3 else np.eye(3)) @ R
    for v, f in feels:
        if 'to' in f:
            out, back, high = WAYS[f['to']]; goal = axes @ unit(np.array([out * chain.get('side', 0), back, high if chain.get('side') or f['to'] != 'down' else -1.0]))
            over = min(1.0, max(0.0, float((R @ along - goal) @ up) / HANGS)) if f['to'] == 'down' and chain['kind'] == 'ear' else 1.0       # an ear that hangs as low already (a dog's) is left
            R = between(R @ along, goal, most=math.radians(v * part * f['by'] * over)) @ R
    return R


def bell(fps, wide=SMOOTH):
    """the weights things are evened out with: so many seconds wide, the middle most"""
    n = max(1, round(wide * fps / 2)); w = np.cos(np.linspace(-math.pi / 2, math.pi / 2, 2 * n + 3)[1:-1]) ** 2; return w / w.sum()


def along(values, fps, wide=SMOOTH):
    """a row of numbers or matrices evened out over time (bell()); its ends go on as they are"""
    v, w = np.asarray(values, float), bell(fps, wide); n = len(w) // 2; v = np.concatenate([np.repeat(v[:1], n, 0), v, np.repeat(v[-1:], n, 0)]); return sum(k * v[i:len(v) - 2 * n + i] for i, k in enumerate(w))


def places(carry, reach):
    """the frames a bone's path (frames, 4, 4) starts anew on, 0 the first: it goes farther than any movement does in one"""
    return [0] + [f for f in range(1, len(carry)) if np.linalg.norm(carry[f][:3, 3] - carry[f - 1][:3, 3]) > JUMP * reach]


def evened(carry, starts, fps, wide=SMOOTH):
    """a bone's path (frames, 4, 4), or its turns (frames, 3, 3), without the shakes: evened out in each stretch between two starts, a turn still a turn"""
    out = np.array(carry, float)
    for a, b in zip(starts, starts[1:] + [len(carry)]):
        m = along(out[a:b], fps, wide); size = np.linalg.norm(carry[a][:3, 0]); u, _, v = np.linalg.svd(m[:, :3, :3]); m[:, :3, :3] = u @ v * size; out[a:b] = m
    return out


def simulate(chain, carry, first, rel, felt, seed, fps):
    """The chain over a take, as if nothing were in its way. carry: the matrices (frames, 4, 4), in the world, of the bone it hangs on; first: that bone's own
    turn at rest (3 x 3, its columns in the character's axes: left, back, up); rel: each bone's matrix at rest in the one before it (the first's in the bone it
    hangs on), and its length: [(4 x 4, length)]; felt: {mood: strength} a frame. Returns the bones' own turns (frames, bones, 3, 3), each on top of its
    rest: what a pose bone's rotation is"""
    k, n = KINDS[chain['kind']], len(rel); R = random.Random(seed); own = dict(phase=R.uniform(0, 2 * math.pi), twitch=twitches(seed + '.', len(carry) / fps) if k['twitch'] else [])
    ends = lambda pair, i: pair[0] + (pair[1] - pair[0]) * i / max(1, n - 1); size = float(np.linalg.norm(carry[0][:3, 0])); starts = places(carry, size * sum(l for _, l in rel)); carry = evened(carry, starts, fps)
    moods = sorted({m for f in felt for m in f}); strong = {m: along([f.get(m, 0.0) for f in felt], fps) for m in moods}; rests = []; T = np.asarray(first, float)
    for m, _ in rel: T = T @ even(m); rests.append(T)                                     # each bone's turn at rest, in the character's axes
    held = [np.asarray(first, float)] + rests[:-1]; tip, speed, goal = [None] * n, [None] * n, [None] * n; out = np.zeros((len(carry), n, 3, 3)); h = 1 / (fps * STEPS)
    for f in range(len(carry)):
        new = f in starts; was = carry[f if new else f - 1]; feels = [{m: float(strong[m][g]) for m in moods if strong[m][g] > 1e-3} for g in (max(0, f - 1), f)]
        for s in range(1 if new else STEPS):
            q = 1.0 if new else (s + 1) / STEPS; M = was * (1 - q) + carry[f] * q; M = np.block([[even(M) * size, M[:3, 3:]], [np.zeros((1, 3)), np.ones((1, 1))]]); t = (f + q - 1) / fps
            now = {m: feels[0].get(m, 0.0) * (1 - q) + feels[1].get(m, 0.0) * q for m in {**feels[0], **feels[1]}}
            for i, (m, length) in enumerate(rel):
                H = M @ m; root, turned, l = H[:3, 3], even(H), size * length; points = turned[:, 1]; axes = even(M) @ held[i].T; W = wish(chain, i, t, now, axes, points, own); want = W @ points; aim = root + l * want
                if new: p = aim
                else:
                    w, moved = 2 * math.pi * ends(k['hz'], i), (aim - goal[i]) / h; had = moved if speed[i] is None else speed[i]; v = had + h * (w * w * (aim - tip[i]) - 2 * k['damp'] * w * (had - moved)); p = tip[i] + h * v
                off = angle(want, unit(p - root)); most = math.radians(k['most']); bent = between(want, unit(p - root), share=most * math.tanh(off / most) / off if off > 1e-6 else 0.0); p = root + l * (bent @ want)
                speed[i] = None if new else (p - tip[i]) / h; tip[i], goal[i] = p, aim; own_turn = bent @ W; N = np.eye(4); N[:3, :3] = own_turn @ turned * size; N[:3, 3] = root
                out[f, i] = turned.T @ own_turn @ turned; M = N
    return np.stack([evened(out[:, i], starts, fps, SOFT) for i in range(n)], 1)          # (what a very fast turn whips up in the last bones)


def part_of(turn, share):
    """a share of a turn (3 x 3): 0 none of it, 1 all"""
    if share >= 1: return turn
    axis = np.array([turn[2, 1] - turn[1, 2], turn[0, 2] - turn[2, 0], turn[1, 0] - turn[0, 1]]); s = float(np.linalg.norm(axis)) / 2; w = math.atan2(s, (float(np.trace(turn)) - 1) / 2)
    if s > 1e-6: return about(axis, w * share)
    if w < 1: return np.eye(3)
    m = (turn + np.eye(3)) / 2; return about(m[:, int(np.argmax(np.diag(m)))], w * share)      # (half round: no axis in the difference)


def posed(turns, M, rel):
    """the chain's bones (4 x 4, world) with their own turns, where it hangs on M"""
    out = []
    for (m, _), T in zip(rel, turns): M = M @ m; M[:3, :3] = M[:3, :3] @ T; out.append(M)
    return out


def room(deep, frames, starts, fps):
    """how much of its whole bend there is room for on each frame, 0 to 1. deep(f, share): how much too deep in the body or under the floor the chain is with that
    share of it (m; 0 or less: it is not); what it is without any bend, a thigh that swings back against the tail's root, is no reason to bend less. The least there is room for within half of SMOOTH before and after, evened out: it is there when it is needed, and comes and goes slowly"""
    def most(f):
        under, least = [], max(0.0, deep(f, 0.0))
        for i, k in enumerate(SHARES):
            under.append(deep(f, k) - least)
            if under[-1] > 0: continue
            if not i: return k
            low, high = k, SHARES[i - 1]
            for _ in range(4): mid = (low + high) / 2; low, high = (mid, high) if deep(f, mid) <= least else (low, mid)
            return low
        return 0.0
    need = np.array([most(f) for f in range(frames)]); n = len(bell(fps)) // 2; out = np.ones(frames)
    for a, b in zip(starts, starts[1:] + [frames]): pad = np.pad(need[a:b], n, 'edge'); out[a:b] = along([pad[f:f + 2 * n + 1].min() for f in range(b - a)], fps)
    return out


def over_floor(turns, M, rel, thick):
    """a chain's own turns on one frame with every bone kept over the floor (z 0): one whose end would be lower than it is thick (m) is lifted until it lies on it"""
    out = []; size = float(np.linalg.norm(M[:3, 0]))
    for (m, length), T, r in zip(rel, turns, thick):
        H = M @ m; B = even(H) @ T; way = B[:, 1]; need = min(0.95, (r - H[2, 3]) / (size * length))
        if way[2] < need: flat = np.array([way[0], way[1], 0.0]) + 0.25 * np.array([*even(M)[:2, 1], 0.0]); flat = unit(flat) * math.sqrt(1 - need * need); B = between(way, np.array([flat[0], flat[1], need])) @ B; T = even(H).T @ B
        out.append(T); M = H.copy(); M[:3, :3] = B * size
    return np.array(out)


def fastest(turns, starts=(0,)):
    """the most any bone turns against the one it hangs on from one frame to the next, in degrees (not where it starts anew)"""
    d = np.einsum('fbji,fbjk->fbik', turns[:-1], turns[1:]); a = np.degrees(np.arccos(np.clip((np.trace(d, axis1=2, axis2=3) - 1) / 2, -1, 1))); a[[f - 1 for f in starts if f]] = 0; return float(a.max()) if len(a) else 0.0


def still(chain, M, first, rel):
    """the chain's bones (4 x 4, world) where it hangs on M without moving or feeling anything"""
    out, T = [], np.asarray(first, float); size = float(np.linalg.norm(M[:3, 0]))
    for i, (m, _) in enumerate(rel):
        H = M @ m; H[:3, :3] = wish(chain, i, 0.0, {}, even(M) @ T.T, even(H)[:, 1], dict(phase=LAG * i, twitch=[])) @ H[:3, :3]; out.append(H); T = T @ even(m); M = H
    return out


def spread(points, n):
    """n of the points (k, 3) that lie as far from each other as they can: the outermost first"""
    if len(points) <= n: return points
    got = [int(np.argmax(np.linalg.norm(points - points.mean(0), axis=1)))]; near = np.linalg.norm(points - points[got[0]], axis=1)
    while len(got) < n: got.append(int(near.argmax())); near = np.minimum(near, np.linalg.norm(points - points[got[-1]], axis=1))
    return points[got]


class Body:
    """What a chain must not go through, and where its own skin is: read off the model's meshes at rest. The head's faces ride its bone, the torso's and the
    thighs' theirs. What stands clear of them at rest, by CLEAR, may not go in, but for SLACK. The skin round the root is planted there: as the chain turns, it slides
    in on one side and out on the other, ROOT deep at most"""
    PARTS, POINTS, SLACK, CLEAR, ROOT = ('head', 'spine', 'hips', 'thigh.L', 'thigh.R'), 48, 0.004, 0.02, 0.04      # shares of the body's height

    def __init__(self, rig, meshes, kit_of, drive, own, height):
        from mathutils.bvhtree import BVHTree
        self.trees, self.skins, self.at, self.may, self.tall = {}, {}, {}, {}, height; own = set(own); faces = {k: ([], []) for k in self.PARTS}; skins = {b: [] for b in own}; back = rig.matrix_world.inverted()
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
        """how deep each point (n, 4; world) is in the body on a frame (m)"""
        out = np.zeros(len(points))
        for b, tree, low, high in self.trees.values():
            M, I, size = self.at[b][frame]; at = (points @ I.T)[:, :3]
            for j in np.where((at > low).all(1) & (at < high).all(1))[0]:
                on, n, _, _ = tree.find_nearest(at[j].tolist())
                if on is None: continue
                d = at[j] - np.array(on); far = float(np.linalg.norm(d)) * size
                if far > out[j] and np.dot(d, n) < -0.8 * np.linalg.norm(d) and far < 0.25 * self.tall: out[j] = far       # (straight behind a face: beside an open rim is not inside)
        return out

    def planted(self, points, frame):
        """how much each point (n, 4; world) belongs to the root: 1 in the body or nearer to it than CLEAR, down to 0 at three times that"""
        out = np.zeros(len(points))
        for b, tree, _, _ in self.trees.values():
            _, I, size = self.at[b][frame]
            for j, p in enumerate((points @ I.T)[:, :3]):
                on, n, _, far = tree.find_nearest(p.tolist()); far = (far or 0.0) * size / (self.CLEAR * self.tall); out[j] = max(out[j], 1.0 if far < 3 and np.dot(p - np.array(on), n) < 0 else (3 - far) / 2)
        return np.clip(out, 0, 1)

    def resting(self, bones, mats):
        """how deep each point may go, from where the chain is at rest: SLACK, and ROOT more than it is there for what is planted"""
        for b, M in zip(bones, mats): pts = self.skins[b] @ M.T; self.may[b] = np.maximum(self.may.get(b, 0.0), self.depths(pts, 0) + (self.SLACK + self.ROOT * self.planted(pts, 0)) * self.tall)

    def deeper(self, bones, mats, frame):
        """how much deeper than it may any of a chain's skin is in the body on a frame, or under the floor (m; under 0: there is room)"""
        worst = -np.inf
        for b, M in zip(bones, mats): pts = self.skins[b] @ M.T; worst = max(worst, float((self.depths(pts, frame) - self.may[b]).max()), -float(pts[:, 2].min()) - self.SLACK * self.tall)
        return worst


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
    """the chains of a baked rig (kit/cast.py RIGGED's r) keyed over the take. Returns {chains, bones, deepest_mm: how much
    deeper in the body than it may be (Body), or under the floor, any of it is; fastest_deg: the most a bone turns from one frame to the next}"""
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
    body.at = {b: [(M, np.linalg.inv(M), float(np.linalg.norm(M[:3, 0]))) for M in seen[b]] for b in need}; curves = {(fc.data_path, fc.array_index): fc for fc in fcurves(rig)}; frames = np.arange(f0, f1 + 1, dtype=float); deepest = quickest = 0.0
    for name, c in chains.items():
        on = parents[c['bones'][0]]; rel = [(mats(bones[parents[b]].matrix_local.inverted() @ bones[b].matrix_local), bones[b].length) for b in c['bones']]; turned = even(mats(r['arm'].matrix_world.inverted() @ rig.matrix_world)); first = turned @ even(mats(bones[on].matrix_local))
        tip = turned @ mats(bones[c['bones'][-1]].tail_local); mid = turned @ mats(bones[on].head_local); c = dict(c, side=int(np.sign(tip[0] - mid[0])) if abs(tip[0] - mid[0]) > 0.15 * sum(l for _, l in rel) else 0)
        for quiet in (dict(c, rest=None), c): body.resting(c['bones'], still(quiet, seen[on][0], first, rel))          # how deep its own skin is in the body as the file has it, and as it is held
        path = np.array(seen[on]); starts = places(path, float(np.linalg.norm(path[0][:3, 0])) * sum(l for _, l in rel)); turns = simulate(c, path, first, rel, felt, '%s %s %s' % (seed, key, name), fps)
        bend = lambda f, share: [part_of(T, share) for T in turns[f]]; deep = lambda f, share: body.deeper(c['bones'], posed(bend(f, share), path[f], rel), f)
        kept = room(deep, len(frames), starts, fps); thick = [float(np.quantile(np.linalg.norm(body.skins[b][:, [0, 2]], axis=1), 0.9)) * body.at[on][0][2] for b in c['bones']]
        free = np.array([bend(f, kept[f]) for f in range(len(frames))]); turns = np.array([over_floor(T, M, rel, thick) for T, M in zip(free, path)])
        if np.abs(turns - free).max() > 1e-6: turns = np.stack([evened(turns[:, i], starts, fps) for i in range(len(rel))], 1)          # (who lies down on a tail: it gives way slowly)
        quickest = max(quickest, fastest(turns, starts)); deepest = max(deepest, *(deep(f, 1.0) for f in range(len(frames))))
        for i, b in enumerate(c['bones']): _key(rig, b, turns[:, i], frames, curves)
    return dict(chains=sorted(chains), bones=len(own), deepest_mm=round(1000 * max(0.0, deepest), 1), fastest_deg=round(quickest, 1))


def _tall(meshes):
    z = [(o.matrix_world @ v.co).z for o in meshes for v in list(o.data.vertices)[::7]]; return max(z) - min(z)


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
