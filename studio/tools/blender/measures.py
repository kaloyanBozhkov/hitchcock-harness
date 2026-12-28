"""What talk_check.py (a character in a scene of its own) and take_check.py (a take's own scene file) measure on a posed body, one home for
both. Lengths in metres, points in the world's; a limit that is for a body 1.70 m tall is times height / 1.70 (scaled()).

    weights(o, rig, kit_of), points(objects), faces(objects)   a body's meshes: each vertex's share on each kit bone, the vertices as they are
                                            posed at the scene's frame, the triangles (these need Blender)
    inside(tri, p)                          which points lie in the triangles: the winding number
    skin(v, tris, most)                     points spread over a mesh's faces, the same on every frame: a rod has corners at its ends alone
    outside(v, tris)                        which triangles are its outside, and not between two of its parts
    solid(v, tris, skin)                    a body to ask: how far a point is from it, and whether it is in it (needs Blender)
    depth(body, pts), deepest(body, pts)    how deep the deepest point is in a body; none in it: minus the nearest one's distance to it. And which one
    along(v, a, b)                          how far along a bone each point is, 0 its head, 1 its tail
    twist(q, axis)                          how far a turn goes round an axis (deg), -180 to 180
    off(face, lens, others)                 degrees a face looks past the lens and past the others
    runs(frames)                            [(first, last)] of the frames that follow one another
    longest_still(way, most)                (first, last) of the longest stretch in which no point goes farther than most
    slides(steps)                           what a foot on the floor slid, a stretch at a time
The rest is plain Python: tools/blender/test_take_check.py."""
import math
from types import SimpleNamespace
import numpy as np
import meshfit

ZONES = meshfit.ZONES
TALL = 1.70
# the limits both hold to
INSIDE = 0.02            # m, a hand or a held thing in a body
RESTS = 0.04             # m on any body, big or small: a hand that lies still on one (on the hips, round somebody) presses in as far
JUMP = 0.055             # m a frame, the change of a fingertip's speed from one frame to the next
LOOKS = (26, 30)         # degrees off the lens: alone, and with others in the shot


def scaled(limit, height): return limit * height / TALL


# ---- a body's meshes, in Blender

def weights(o, rig=None, kit_of=None):
    """(n, 16): each vertex's weight on each kit bone; rig, kit_of: a path C body's (rig.skin_weights())"""
    if o.parent_type == 'BONE' and not o.get('character'): return np.tile(np.eye(16)[ZONES.index(o.parent_bone)], (len(o.data.vertices), 1))
    if kit_of:
        import rig as rigs
        return rigs.skin_weights(o, rig, kit_of)
    W = np.zeros((len(o.data.vertices), 16)); idx = {g.index: ZONES.index(g.name) for g in o.vertex_groups if g.name in ZONES}
    for v in o.data.vertices:
        for g in v.groups:
            if g.group in idx: W[v.index, idx[g.group]] = g.weight
    return W


def points(objects, dg=None):
    """(n, 3): the objects' vertices as they are posed at the frame the scene is on (dg: another scene's)"""
    import bpy
    dg = dg or bpy.context.evaluated_depsgraph_get(); out = [np.zeros((0, 3))]
    for o in objects:
        e = o.evaluated_get(dg); me = e.to_mesh(); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co)
        m = np.array(e.matrix_world); out.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]); e.to_mesh_clear()
    return np.vstack(out)


def faces(objects):
    """(m, 3): the objects' triangles, by the rows of points()"""
    out, base = [np.zeros((0, 3), int)], 0
    for o in objects:
        o.data.calc_loop_triangles(); t = np.empty(len(o.data.loop_triangles) * 3, int); o.data.loop_triangles.foreach_get('vertices', t)
        out.append(t.reshape(-1, 3) + base); base += len(o.data.vertices)
    return np.vstack(out)


def skin(v, tris, most=300):
    a, b, c = (v[tris[:, k]] for k in range(3)); area = np.cumsum(np.linalg.norm(np.cross(b - a, c - a), axis=1)); R = np.random.default_rng(1)      # (the same places on every frame)
    if not len(area) or area[-1] <= 0: return v
    i = np.searchsorted(area, R.random(most) * area[-1]); x, y = R.random((2, most)); over = x + y > 1; x[over], y[over] = 1 - x[over], 1 - y[over]
    return a[i] + (b - a)[i] * x[:, None] + (c - a)[i] * y[:, None]


WAYS = ((0.31, 0.52, 0.79), (-0.83, 0.21, -0.52), (0.44, -0.87, 0.23))      # three ways out of a body, none of them along an axis


def outside(v, tris):
    """(m,): which triangles are a body's outside: a point just before their face is in none of its parts. Where two blocks meet, or a shirt lies under a
    coat, the faces between them are none, and a hand near one is no less deep"""
    body = solid(v, tris); a, b, c = (v[tris[:, k]] for k in range(3)); n = np.cross(b - a, c - a); long_ = np.linalg.norm(n, axis=1, keepdims=True)
    at = (a + b + c) / 3 + n / np.maximum(long_, 1e-12) * 1e-3; return np.array([not body.holds(p) for p in at], bool)


def solid(v, tris, skin=None):
    """a posed body to ask (depth()): far(p) the distance from p to its surface (skin: which triangles that is, all of them without it); holds(p) whether p is in it, None when that can't be told quickly: along a ray the
    surfaces passed outward less those passed inward are the winding number of a closed mesh, and a ray that leaves through a hole disagrees"""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons(v.tolist(), tris.tolist()); ways = [Vector(w).normalized() for w in WAYS]
    def count(p, d):
        n, o = 0, Vector(p)
        for _ in range(64):
            q, normal, _, _ = tree.ray_cast(o, d)
            if q is None: return n
            n += 1 if normal.dot(d) > 0 else -1; o = q + d * 1e-5
    def holds(p):
        got = {count(p, d) for d in ways}; return None if len(got) > 1 or None in got else got != {0}
    out = tree if skin is None or skin.all() or not skin.any() else BVHTree.FromPolygons(v.tolist(), tris[skin].tolist())
    return SimpleNamespace(tri=v[tris], far=lambda p: out.find_nearest(p)[3], holds=holds)


# ---- through a body, or in front of it

def along(v, a, b): d = np.subtract(b, a); return (v - a) @ d / (d @ d)


def inside(tri, p):
    """which points p (n, 3) lie in the triangles tri (m, 3, 3): the winding number, the solid angle they are seen under over
    4 pi, past a half: it holds for a mesh with holes (a torso without its arms), and for shells in or through one another"""
    out = np.zeros(len(p), bool)
    for i in range(0, len(p), 200):
        a, b, c = (tri[None, :, k] - p[i:i + 200, None] for k in range(3)); la, lb, lc = (np.linalg.norm(x, axis=2) for x in (a, b, c))
        top = np.einsum('ijk,ijk->ij', a, np.cross(b, c)); low = la * lb * lc + (a * b).sum(2) * lc + (b * c).sum(2) * la + (c * a).sum(2) * lb
        out[i:i + 200] = np.abs(np.arctan2(top, low).sum(1) / (2 * np.pi)) > 0.5
    return out


def depth(body, pts):
    return deepest(body, pts)[0]


def deepest(body, pts):
    """(how deep the deepest of pts is in the body (solid()), which one it is); none inside: minus the nearest one's distance to it"""
    d = np.array([body.far(p) for p in pts]); lo, hi = body.tri.min((0, 1)), body.tri.max((0, 1))
    for i in sorted(np.nonzero(((pts >= lo) & (pts <= hi)).all(1))[0], key=lambda i: -d[i]):      # (a point outside the mesh's box is outside it; the deepest first)
        got = body.holds(pts[i])
        if inside(body.tri, pts[i:i + 1])[0] if got is None else got: return float(d[i]), i
    return -float(d.min()), int(d.argmin())


# ---- how a limb is turned

def twist(q, axis):
    """the part of a turn (w, x, y, z) that goes round a unit axis, in degrees"""
    a = 2 * math.degrees(math.atan2(sum(x * y for x, y in zip(q[1:], axis)), q[0])); return (a + 180) % 360 - 180


def out(d, side):
    """degrees an upper arm stands out to its own side (L the body's +x) from straight down, d its direction in the body's own space; under 0: across the body"""
    return math.degrees(math.atan2(d[0] if side == 'L' else -d[0], -d[2]))


def off(face, lens, others=()):
    """degrees a face looks past the lens and past the others: 0 toward one of them, or anywhere on the way from the lens to one"""
    unit = lambda v: np.asarray(v, float) / np.linalg.norm(v); f, l = unit(face), unit(lens)
    ways = [l] + [unit((1 - u) * l + u * unit(o)) for o in others for u in np.linspace(0.05, 1, 20) if np.linalg.norm((1 - u) * l + u * unit(o)) > 1e-6]
    return min(math.degrees(math.acos(max(-1.0, min(1.0, float(f @ w))))) for w in ways)


# ---- over the frames

def outline(q):
    """the corners of the outline round points of the picture (n, 2), in order (their convex hull); None for fewer than three"""
    pts = sorted(map(tuple, np.asarray(q)[np.isfinite(q).all(1)])); half = []
    for row in (pts, pts[::-1]):
        out = []
        for p in row:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]): out.pop()
            out.append(p)
        half += out[:-1]
    return np.array(half) if len(half) > 2 else None


def covered(what, by, n=48):
    """the share of one outline that another one lies over"""
    if what is None or by is None: return 0.0
    x, y = (np.linspace(lo, hi, 2 * n + 1)[1::2] for lo, hi in zip(what.min(0), what.max(0))); g = np.stack(np.meshgrid(x, y), -1).reshape(-1, 2)
    def within(o): d = np.roll(o, -1, 0) - o; return (d[:, 0] * (g[:, None, 1] - o[:, 1]) - d[:, 1] * (g[:, None, 0] - o[:, 0]) >= 0).all(1)
    a = within(what); return float((a & within(by)).sum() / max(1, a.sum()))


def runs(frames):
    out = []
    for f in sorted(frames):
        if out and f == out[-1][1] + 1: out[-1][1] = f
        else: out.append([f, f])
    return [tuple(r) for r in out]


def longest_still(way, most):
    """(first, last), rows of way (frames, points, 2 or 3; nan: not in the picture), of the longest stretch in which every point that is there stays
    within a ball of diameter most; None when no point is ever there"""
    if not np.isfinite(way).any(): return None
    best = (0, 0); i = 0
    def moved(a, b):
        w = way[a:b + 1]; lo, hi = np.fmin.reduce(w), np.fmax.reduce(w); return float(np.nanmax(np.linalg.norm(hi - lo, axis=-1), initial=0.0))
    for j in range(len(way)):
        while moved(i, j) > most: i += 1
        if j - i > best[1] - best[0]: best = (i, j)
    return best


def slides(steps):
    """[(first, last, m)] of the stretches in which a foot that touches the floor slid. steps: {frame: how far that part of its sole that moved least
    went since the frame before}; under half a millimetre is none"""
    moving = {f: d for f, d in steps.items() if d > 5e-4}
    return [(a, b, sum(moving[f] for f in range(a, b + 1))) for a, b in runs(moving)]
