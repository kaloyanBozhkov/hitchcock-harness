"""Offline tests of meshfit.py, the numpy core of import_model.py: box figures built with numpy (a T-pose in blocky and
chibi proportions, blocky with the style's 0.25 head, and a head box wider than the body; lying, sideways and
back-to-front; a symmetric blob; arms down), measured as Blender would hand them over: which way is up and which way
they face, the landmarks and the head base against the joints they were built with, the arm line's angle, and an
arms-down figure refused. Rig path A: a blocky figure as one voxel mesh (every head-box vertex on the head, the lower
face and the back corners too; each face across a cut gets that cut), a 6-part loose figure (the head goes whole, a
piece across zones is cut), and a figure of one box per bone (each joint on its seam's middle) posed rigidly (every tear
metric 0) and broken by hand (a head vertex on the spine, a cracked duplicate, a stretched edge, a moved head vertex, a
detached seam). Rig path B: a smooth chibi as one welded mesh, its weights cleaned (the head clamp and its band, a raised
hand left alone, the leg clamp and its band, a split pair tied, 6 influences adding up to 1, the zero fill and its refusal past 0.5 %), and a
two-bone cylinder bent 90 degrees, its joint_collapse and joint_stretch_p99 against the values worked out by hand
(and at 60 and 90 degrees joint_collapse on the LBS ceiling, cos^2 of half the bend). The extents (rig.py --extents): a
box thigh about its bone, each side's distance and past each end, its half-weight vertices left out, a bone with none 0,
and the keys kit/body.py reads; and what figure_check.py gates on a path C figure once it has them (its measure() too), a path C mesh's groups as shares
of the kit's bones, and a lie that floats. A model's shape keys through the rig (#89): a lost, a flattened and a never-moving key,
and a key's mean move turned with its part. A creature (#76): a box dog's facing by its head bone, turned and back, unsure
with its head in the middle or off the long axis; a box lizard's up from its bones (kept, and turned back when it lies
in a Y-up file), and an in-place walk's stride from its planted feet (a still foot ignored, a cycle a frame short); the
clip check's limits (#95): scaled by the height, a gait's floor and its cap, the seam's pop and bone, past a limit, a joint
region by an own rig's bone names. A creature with no bones (#118): box dogs, a cat, a lizard, a horse, a stride, a
raised bushy tail, a table, legs that lean, three feet, a flat mesh, a snake, one on a base, on two legs or lying along X, stood on their feet and faced by their mirror
plane, toes and head, or unsure and why.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_meshfit.py [-v]
No Blender, no files: numpy only."""
import ast, contextlib, io, math, os, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import meshfit

CM = 0.01
# a cube's 8 corners (0/1 per axis) and its 12 triangles
CORNERS = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
CUBE = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1],
                 [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
# the built joints, at a height of 1 m: blocky (a head box a third of the height) and chibi (a big head, short legs)
BLOCKY = dict(head=0.33, neck=0.0, crotch=0.36, arm_z=0.6, arm_t=0.08, shoulder_x=0.12, hand_x=0.44, torso_d=0.1,
              head_w=0.13, head_d=0.13, leg_x=0.08, leg_w=0.08)
CHIBI = dict(head=0.45, neck=0.03, crotch=0.2, arm_z=0.45, arm_t=0.07, shoulder_x=0.11, hand_x=0.36, torso_d=0.12,
             head_w=0.22, head_d=0.2, leg_x=0.08, leg_w=0.08)

WIDE = dict(BLOCKY, head_w=0.26, head_d=0.22)    # a head box wider and deeper than the body under it
BLOCKY25 = dict(BLOCKY, head=0.25, arm_z=0.65)    # the blocky style's v2 head (0.25), as Tripo and Meshy make it
# the cute style's v2 (#75): about 3 heads tall, on a neck, legs 2 cm apart (the back's middle reaches the feet)
CUTE2 = dict(head=0.32, neck=0.03, crotch=0.32, arm_z=0.59, arm_t=0.07, shoulder_x=0.12, hand_x=0.44, torso_d=0.12,
             head_w=0.2, head_d=0.18, leg_x=0.05, leg_w=0.08)


def box(lo, hi):
    """A box's vertices and triangles from its two corners"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    return lo + CORNERS * (hi - lo), CUBE.copy()


def turned(part, about, deg):
    v, t = part
    v = v - about
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.c_[v[:, 0] * c - v[:, 2] * s, v[:, 1], v[:, 0] * s + v[:, 2] * c] + about, t


def figure(f, arms=0.0, hang=False):
    """A figure of boxes, 1 m tall, facing -Y, feet on z 0, x centred, ankles at y 0: feet that reach 6 cm forward of
    the leg and 1 cm back, legs, a torso, a neck when f has one, a head box, and arms turned `arms` degrees below
    horizontal at the shoulder (or hanging down the body with hang). Returns (vertices, triangles)"""
    return joined(boxes(f, arms, hang))


def joined(parts):
    verts, tris, k = [], [], 0
    for v, t in parts:
        verts.append(v); tris.append(t + k); k += len(v)
    return np.vstack(verts), np.vstack(tris)


def boxes(f, arms=0.0, hang=False):
    """figure()'s boxes, [(vertices, triangles)]: 2 feet, 2 legs, 2 arms, the torso, the neck when f has one, the head"""
    base = 1.0 - f['head']
    top = base - f['neck']
    parts = []
    for x in (1, -1):
        cx = x * f['leg_x']
        parts.append(box((cx - f['leg_w'] / 2, -0.07, 0), (cx + f['leg_w'] / 2, 0.02, 0.03)))
        parts.append(box((cx - f['leg_w'] / 2, -0.03, 0.03), (cx + f['leg_w'] / 2, 0.03, f['crotch'])))
        sx, hx, az, at = f['shoulder_x'], f['hand_x'], f['arm_z'], f['arm_t']
        if hang:
            parts.append(box((x * sx, -0.03, az - 0.4) if x > 0 else (-sx - at, -0.03, az - 0.4),
                             (sx + at, 0.03, az + at / 2) if x > 0 else (-sx, 0.03, az + at / 2)))
        else:
            arm = box((sx, -at / 2, az - at / 2), (hx, at / 2, az + at / 2))
            arm = turned(arm, np.array([sx, 0, az]), -arms)
            parts.append((arm[0] * [x, 1, 1], arm[1]))
    parts.append(box((-f['shoulder_x'], -f['torso_d'] / 2, f['crotch']), (f['shoulder_x'], f['torso_d'] / 2, top)))
    if f['neck']:
        parts.append(box((-0.03, -0.03, top), (0.03, 0.03, base)))
    parts.append(box((-f['head_w'] / 2, -f['head_d'] / 2, base), (f['head_w'] / 2, f['head_d'] / 2, 1.0)))
    return parts


def points(f, **kw):
    return meshfit.surface(*figure(f, **kw))


def turn(p, m):
    return p @ m.T


class Orientation(unittest.TestCase):
    def stood(self, p):
        """p stood up and turned as up_axis and facing say: (points, up, turn)"""
        up, _ = meshfit.up_axis(p)
        p = turn(p, meshfit.rot_x(up))
        t, ev = meshfit.facing(p)
        return turn(p, meshfit.rot_z(t or 0)), up, t

    def test_upright_needs_nothing(self):
        for f in (BLOCKY, CHIBI):
            p = points(f)
            self.assertEqual(meshfit.up_axis(p)[0], 0)
            self.assertEqual(meshfit.facing(p)[0], 0)

    def test_each_variant_turned_back(self):
        for f in (BLOCKY, CHIBI):
            want = points(f)
            variants = {'lying, feet at -Y (a Y-up file)': (meshfit.rot_x(-90), 90, 0),
                        'lying, feet at +Y': (meshfit.rot_x(90), -90, 0),
                        'sideways, facing +X (Tripo)': (meshfit.rot_z(90), 0, -90),
                        'sideways, facing -X': (meshfit.rot_z(-90), 0, 90),
                        'back to front': (meshfit.rot_z(180), 0, 180),
                        'lying and back to front': (meshfit.rot_x(-90) @ meshfit.rot_z(180), 90, 180)}
            for name, (m, up, t) in variants.items():
                got, got_up, got_t = self.stood(turn(want, m))
                self.assertEqual((got_up, got_t % 360), (up, t % 360), name)
                self.assertTrue(np.allclose(got, want, atol=1e-6), name)

    def test_unsure_on_a_symmetric_blob(self):
        blob = meshfit.surface(*box((-0.2, -0.12, 0), (0.2, 0.12, 1.0)))
        t, ev = meshfit.facing(blob)
        self.assertIsNone(t)
        self.assertTrue(ev['by'].startswith('facing unsure'), ev)

    def test_parts(self):
        v, t = figure(BLOCKY)
        edges = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        self.assertEqual(meshfit.parts(len(v), edges), 8)         # 2 feet, 2 legs, 2 arms, the torso and the head
        self.assertEqual(meshfit.parts(3, [(0, 1), (1, 2)]), 1)
        self.assertEqual(meshfit.parts(4, []), 4)

    def test_islands_away_from_the_body_only(self):
        body = [(x, y, z) for x in range(10) for y in range(10) for z in range(10)]    # 1000 vertices, 0 to 9 m
        edges = [(i, i + 1) for i in range(999)]
        v = body + [(4, 4, 9.05), (4.1, 4, 9.05)] + [(4, 4, -1), (4.1, 4, -1)] + [(20, 20, 20)] * 6
        edges += [(1000, 1001), (1002, 1003)] + [(1004 + k, 1005 + k) for k in range(5)]
        drop, pieces = meshfit.islands(v, edges, share=0.004)
        self.assertEqual(drop.tolist(), [1002, 1003])                 # 1 m under it; the eye 5 cm off its top is kept
        self.assertEqual(pieces, [{'first': 1002, 'vertices': 2, 'off': round(1 / 21, 4)}])   # 21 m: the largest extent
        drop, _ = meshfit.islands(v, edges)                            # the 6 far away are small at the 1 % share
        self.assertEqual(drop.tolist(), [1002, 1003] + list(range(1004, 1010)))
        self.assertEqual(meshfit.islands(body, edges[:999])[0].tolist(), [])

    def test_islands_dog_sized_near_the_line(self):
        """#96's dog: a 14,580-vertex body 0.78 m long, a stray of 81 vertices (0.55 %) 4.7 cm under its belly; at 147 it is
        1.0 % and kept, and one 5 mm off the body (under 1 % of 0.78 m) is kept"""
        rng = np.random.default_rng(0)
        body = rng.uniform((-0.25, -0.39, 0.0), (0.25, 0.39, 0.6), (14580, 3))
        chain = lambda n, at: [(at + k, at + k + 1) for k in range(n - 1)]
        low = body[np.argmin(body[:, 2])]                              # the body's lowest vertex
        def mesh(n, z):
            stray = np.column_stack([low[0] + np.linspace(0, 0.002, n), np.full(n, low[1]), np.full(n, low[2] + z)])
            return np.vstack([body, stray]), chain(14580, 0) + chain(n, 14580)
        v, e = mesh(81, -0.047)
        drop, pieces = meshfit.islands(v, e)
        self.assertEqual((len(drop), pieces[0]['vertices'], pieces[0]['first']), (81, 81, 14580))
        self.assertEqual(meshfit.islands(*mesh(148, -0.047))[1], [])      # 148 of 14,728: 1.005 %, not small
        self.assertEqual(meshfit.islands(*mesh(81, -0.005))[1], [])       # 5 mm off: close to the body

    def test_floor_lift_and_the_eyes_lifted_with_it(self):
        self.assertEqual(meshfit.floor_lift([0.0, -0.0204, -0.01]), 0.0204)
        self.assertEqual((meshfit.floor_lift([-0.0009, 0.0]), meshfit.floor_lift([0.01]), meshfit.floor_lift([])), (0.0, 0.0, 0.0))
        self.assertEqual(meshfit.lifted([-0.0154, -0.3441, 0.4793], 0.0204), [-0.0154, -0.3441, 0.4997])


class Creature(unittest.TestCase):
    """An own rig's facing and an in-place walk's stride (#76): a box dog, 0.6 m tall and 1 m long, its head at -Y"""

    def dog(self):
        parts = [box((-0.12, -0.3, 0.28), (0.12, 0.3, 0.44)), box((-0.07, -0.5, 0.44), (0.07, -0.3, 0.6))]
        parts += [box((x - 0.03, y - 0.03, 0), (x + 0.03, y + 0.03, 0.28)) for x in (-0.08, 0.08) for y in (-0.22, 0.22)]
        return meshfit.surface(*joined(parts)), np.array([0, -0.32, 0.52])

    def test_the_head_end_is_forward(self):
        p, head = self.dog()
        self.assertEqual(meshfit.facing_head(p, head)[0], 0)
        for deg, want in ((90, -90), (-90, 90), (180, 180)):            # the dog turned: the turn that brings it back
            m = meshfit.rot_z(deg)
            t, ev = meshfit.facing_head(turn(p, m), m @ head)
            self.assertEqual(t % 360, want % 360, (deg, ev))
        t, ev = meshfit.facing_head(p, np.array([0, -0.098, 0.52]))    # a head bone at the box's middle: unsure
        self.assertIsNone(t)
        self.assertTrue(ev['by'].startswith('facing unsure'), ev)
        self.assertIsNone(meshfit.facing_head(p, np.array([0.2, -0.1, 0.5]))[0])   # off the long axis: unsure

    def test_up_from_the_bones(self):
        """A box lizard, 1 m long, 0.3 m wide and 0.14 m tall (Z its smallest extent: the humanoid rule would stand it on
        its end): its feet lowest and its head above them keep the importer's up; lying in a Y-up file, it is turned back"""
        parts = [box((-0.1, -0.5, 0.05), (0.1, 0.5, 0.12)), box((-0.05, -0.62, 0.06), (0.05, -0.5, 0.14))]
        parts += [box((x - 0.02, y - 0.02, 0), (x + 0.02, y + 0.02, 0.06)) for x in (-0.15, 0.15) for y in (-0.3, 0.3)]
        p = meshfit.surface(*joined(parts))
        feet = np.array([[(x, y, 0.06), (x, y - 0.03, 0.0)] for x in (-0.15, 0.15) for y in (-0.3, 0.3)])
        head = np.array([0, -0.52, 0.11])
        self.assertEqual(meshfit.up_axis(p)[0], -90)                   # the humanoid rule: lying, stood on its end
        deg, ev = meshfit.up_bones(p, feet, head)
        self.assertEqual(deg, 0, ev)
        m = meshfit.rot_x(-90)                                         # lying as a Y-up file leaves it: up along +Y
        deg, ev = meshfit.up_bones(turn(p, m), feet @ m.T, m @ head)
        self.assertEqual(deg, 90, ev)
        self.assertTrue(np.allclose(turn(turn(p, m), meshfit.rot_x(deg)), p, atol=1e-9))
        self.assertIsNone(meshfit.up_bones(p, None, head)[0])
        self.assertIsNone(meshfit.up_bones(p, feet, np.array([0, -0.52, 0.01]))[0])   # a head down at the feet: no turn fits

    def test_feet_by_name_and_the_floor(self):
        """A quadruped's Hand bones at the floor are feet (the Fox's front paws); an upright creature's raised hands and
        fingers are not"""
        fox = {'b_LeftFoot02_018': (['b', 'left', 'foot', '02', '018'], 0.004), 'b_RightFoot02_022': (['b', 'right', 'foot', '02', '022'], 0.004),
               'b_LeftHand_011': (['b', 'left', 'hand', '011'], 0.022), 'b_RightHand_08': (['b', 'right', 'hand', '08'], 0.022),
               'b_Tail03_014': (['b', 'tail', '03', '014'], 0.025), 'b_Head_05': (['b', 'head', '05'], 0.38)}
        self.assertEqual(meshfit.foot_names(fox, 0.5), ['b_LeftFoot02_018', 'b_LeftHand_011', 'b_RightFoot02_022', 'b_RightHand_08'])
        upright = {'FootL': (['foot', 'l'], 0.0), 'FootR': (['foot', 'r'], 0.0), 'HandL': (['hand', 'l'], 0.9),
                   'HandR': (['hand', 'r'], 0.9), 'HandL.Index': (['hand', 'l', 'index'], 0.85)}
        self.assertEqual(meshfit.foot_names(upright, 1.8), ['FootL', 'FootR'])
        self.assertEqual(meshfit.foot_names(fox), ['b_LeftFoot02_018', 'b_RightFoot02_022'])      # no kit frame yet: by name
        self.assertEqual(meshfit.foot_names({'HandL': (['hand', 'l'], None)}), ['HandL'])
        self.assertEqual(meshfit.foot_names({'Toe1': (['toe', '1'], 0.3), 'Claw': (['claw'], 0.01)}, 1.0), ['Toe1'])
        self.assertEqual(meshfit.foot_names({'Claw': (['claw'], 0.01), 'Tip': (['tip'], 0.5)}, 1.0), ['Claw'])   # the floor

    def test_eyes_on_a_snout_and_ears_head(self):
        """the eyes guess two thirds up a head with a snout below and ears above lands on its brow, not in the air in
        front of it (#94: the Fox's landed at its snout's tip, two thirds up: 8 cm off its face)"""
        g = lambda lo, hi, n=6: np.stack(np.meshgrid(*[np.linspace(a, b, n) for a, b in zip(lo, hi)]), -1).reshape(-1, 3)
        skull = g((-0.05, -0.10, 0.30), (0.05, 0.0, 0.44)); snout = g((-0.02, -0.20, 0.30), (0.02, -0.10, 0.34))
        ears = np.concatenate([g((x - 0.01, -0.03, 0.44), (x + 0.01, 0.0, 0.48), 3) for x in (-0.04, 0.04)])
        (x, y, z), band = meshfit.eyes_guess(np.concatenate([skull, snout, ears]))
        self.assertTrue(band)
        self.assertAlmostEqual(z, 0.30 + 2 / 3 * 0.18)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, -0.10)                    # the brow's front, not the snout's (-0.20)

    def test_eyes_with_no_band_at_the_front(self):
        """a head whose vertices miss the band (a box's corners only) falls back to the front of them all"""
        corners = np.array([[x, y, z] for x in (-0.07, 0.07) for y in (-0.5, -0.3) for z in (0.44, 0.6)])
        (x, y, z), band = meshfit.eyes_guess(corners)
        self.assertFalse(band)
        self.assertAlmostEqual(y, -0.5)
        self.assertAlmostEqual(z, 0.44 + 2 / 3 * 0.16)

    def test_frame_span_rounds_as_the_samples(self):
        """an action's frames are the whole frames it is sampled at: the Fox's Run, 0 to 27.6, is 0 to 28 (#93: it was
        recorded as [0, 27] while its 29 samples and its 28-frame cycle ran to 28)"""
        self.assertEqual(meshfit.frame_span(0.0, 27.6), (0, 28))
        self.assertEqual(meshfit.frame_span(1.0, 25.0), (1, 25))
        self.assertEqual(meshfit.frame_span(0.4, 17.2), (0, 17))

    def test_planted_stride(self):
        """Four feet in an in-place walk of 25 frames: each on the floor half the cycle, sliding back 0.5 m over the
        cycle at the walk's speed while planted, swung forward in the air the other half"""
        frames, stride = 25, 0.5
        tails = np.zeros((frames, 4, 3))
        for k in range(4):
            for f in range(frames):
                ph = ((f / (frames - 1)) + k / 4) % 1.0
                down = ph < 0.5
                tails[f, k] = (0, -0.25 * stride + stride * ph if down else 0.25 * stride - stride * (ph - 0.5), 0 if down else 0.05)
        self.assertAlmostEqual(meshfit.planted_stride(tails, 0.6), stride, delta=0.01)
        self.assertIsNone(meshfit.planted_stride(np.zeros((frames, 4, 3)), 0.6))      # standing: no foot moves
        still = np.concatenate([tails, np.zeros((frames, 1, 3))], axis=1)           # a fifth foot that never steps
        self.assertAlmostEqual(meshfit.planted_stride(still, 0.6), stride, delta=0.01)
        self.assertAlmostEqual(meshfit.planted_stride(tails[:-1], 0.6, cycle=frames - 1), stride, delta=0.01)   # a frame short
        lifted = tails.copy(); lifted[:, :, 2] = np.arange(frames)[:, None] * 0.02     # never two frames on the floor
        self.assertIsNone(meshfit.planted_stride(lifted, 0.6))
        both = tails.copy(); both[:, :2, 1] *= -1                     # two feet slide forward, two back: they disagree
        self.assertIsNone(meshfit.planted_stride(both, 0.6))


def beast(length=0.6, legs=0.28, width=0.24, tall=0.16, toe=0.05, head=(0.16, 0.42, 0.62), muzzle=0.08, look=0,
          tail=(0.06, 0.4, 0.46, 0.25), step=0.0, foot=0.06):
    """A creature of boxes facing -Y, its feet on z 0, its body centred: the body length long on legs legs tall, each
    foot reaching toe forward of its leg, the front left and back right leg swung step ahead, the others behind; the
    head (its width, bottom and top) at the front with a muzzle, looking look degrees aside; the tail (its thickness,
    bottom, top and length) at the back; None: no head, no tail"""
    y, t = length / 2, foot
    parts = [box((-width / 2, -y, legs), (width / 2, y, legs + tall))]
    for sx, sy in ((1, -1), (-1, -1), (1, 1), (-1, 1)):
        x, at, swing = sx * (width / 2 - t / 2), sy * (y - t / 2), step * sx * sy
        v, f = box((x - t / 2, at - t / 2, 0), (x + t / 2, at + t / 2, legs))
        parts.append((v + np.c_[0 * v[:, 0], swing * (1 - v[:, 2] / legs), 0 * v[:, 0]] if step else v, f))
        parts.append(box((x - t / 2, at - t / 2 - toe + swing, 0), (x + t / 2, at + t / 2 + swing, 0.035)))
    if head:
        w, lo, hi = head
        c, s = math.cos(math.radians(look)), math.sin(math.radians(look))
        for v, f in (box((-w / 2, -y - w * 0.8, lo), (w / 2, -y + w * 0.2, hi)),
                     box((-w / 4, -y - w * 0.8 - muzzle, lo), (w / 4, -y - w * 0.8, lo + (hi - lo) / 2))):
            v = v - (0, -y, 0)
            parts.append((np.c_[v[:, 0] * c - v[:, 1] * s, v[:, 0] * s + v[:, 1] * c, v[:, 2]] + (0, -y, 0), f))
    if tail:
        w, lo, hi, n = tail
        parts.append(box((-w / 2, y, lo), (w / 2, y + n, hi)))
    return joined(parts)


BEASTS = {'dog': beast(), 'dog looking aside': beast(look=60), 'dog walking': beast(step=0.05),
          'dog, a big head': beast(length=0.4, head=(0.5, 0.42, 0.7)), 'dog, head down': beast(head=(0.14, 0.1, 0.3)),
          'cat, tail up': beast(head=(0.14, 0.4, 0.56), tail=(0.04, 0.42, 0.85, 0.04))}
HORSE = beast(length=0.7, legs=0.5, toe=0, head=(0.12, 0.8, 1.05), muzzle=0.15, tail=(0.04, 0.35, 0.65, 0.05))
LIZARD = beast(length=0.9, legs=0.05, width=0.3, tall=0.06, toe=0.03, foot=0.04, head=(0.12, 0.05, 0.12), tail=(0.05, 0.05, 0.09, 0.5))
SQUIRREL = beast(toe=0, head=(0.12, 0.3, 0.42), muzzle=0.04, tail=(0.2, 0.4, 0.85, 0.15))      # a bushy tail held up, no toes


COW = beast(length=0.9, legs=0.4, toe=0, head=(0.16, 0.45, 0.6), muzzle=0.1, tail=(0.04, 0.3, 0.6, 0.04))   # its head level


def leaning(mesh, deg, legs):
    """The mesh with its legs (legs tall) leaning, its feet moved back along +Y, its body as it was"""
    v, t = mesh
    return v + np.c_[0 * v[:, 0], math.tan(math.radians(deg)) * np.clip(legs - v[:, 2], 0, None), 0 * v[:, 0]], t


def sampled(verts, tris):
    return meshfit.surface(verts, tris, 50000)


class CreatureMesh(unittest.TestCase):
    """--kind creature's up and facing (#118): meshes with no bones, of several bodies and poses"""

    def stood(self, p):
        """p stood up and turned as creature_up and creature_facing say: (points, up, sure, turn, sure, its evidence)"""
        up, up_sure, _ = meshfit.creature_up(p)
        p = turn(p, meshfit.rot_x(up))
        deg, sure, ev = meshfit.creature_facing(p)
        return turn(p, meshfit.rot_z(deg or 0)), up, up_sure, deg, sure, ev

    def test_stood_up_and_facing_front(self):
        """each body, at any angle about Z, as the importer leaves it, lying in a Y-up file or on its back: turned back"""
        for name, mesh in BEASTS.items():
            want = sampled(*mesh)
            for heading, lie in ((0, 0), (45, 0), (-135, 0), (90, -90), (180, 180), (30, 90)):
                got, up, up_sure, deg, sure, ev = self.stood(turn(want, meshfit.rot_x(lie) @ meshfit.rot_z(heading)))
                self.assertEqual(((up + lie) % 360, up_sure, sure), (0, True, True), (name, heading, lie, ev))
                self.assertLessEqual(abs((deg + heading + 180) % 360 - 180), 3, (name, heading, ev))

    def test_the_humanoid_rules_would_not(self):
        """#96's case: a dog 45 degrees off, taller than neither way across it, was laid on its side"""
        p = turn(sampled(*beast(length=0.7, tail=(0.06, 0.4, 0.46, 0.15))), meshfit.rot_z(45))
        self.assertNotEqual(meshfit.up_axis(p)[0], 0)
        self.assertEqual(self.stood(p)[1:5], (0, True, -45, True))

    def test_no_toes_is_a_guess(self):
        """no toes to read: stood up for sure, but its front is a guess (a horse's hooves: its head's end; a lizard's low
        feet, its head level with its back: the smaller turn; a bushy tail held up rises like a head, so a head alone is
        never sure)"""
        for name, mesh, heading, want in (('horse', HORSE, 135, -135), ('lizard', LIZARD, 135, 45), ('squirrel', SQUIRREL, 0, 180)):
            _, up, up_sure, deg, sure, ev = self.stood(turn(sampled(*mesh), meshfit.rot_z(heading)))
            self.assertEqual((up, up_sure, sure), (0, True, False), (name, ev))
            self.assertLessEqual(abs((deg - want + 180) % 360 - 180), 3, (name, ev))
            said = 'facing unsure' if name == 'lizard' else 'faced by its raised head (no toes to confirm it)'
            self.assertTrue(ev['by'].startswith(said), ev)

    def test_leaning_legs_are_not_toes(self):
        """a leg that leans back puts its hoof behind it, as toes pointing back would: with no toes it is never sure, and a
        raised head still says which end is the front; real toes on a leg that leans a little still say it"""
        for deg in (3, 5, 8, 15, -5, -8):
            _, sure, ev = meshfit.creature_facing(sampled(*leaning(COW, deg, 0.4)))
            self.assertFalse(sure, (deg, ev))
            self.assertEqual(meshfit.creature_facing(sampled(*leaning(HORSE, deg, 0.5)))[:2], (0, False), deg)
        self.assertEqual(meshfit.creature_facing(sampled(*leaning(beast(), 5, 0.28)))[:2], (0, True))

    def test_three_feet_are_unsure(self):
        """a raised paw stands on three feet, but so does a lying dog's paws and hip: the importer's up, unsure"""
        three = joined([box((-0.12, -0.3, 0.28), (0.12, 0.3, 0.44)),
                        *(box((x - 0.03, y - 0.03, 0), (x + 0.03, y + 0.03, 0.28)) for x, y in ((0, -0.25), (-0.09, 0.25), (0.09, 0.25)))])
        deg, sure, ev = meshfit.creature_up(sampled(*three))
        self.assertEqual((deg, sure, ev['stands']['0']), (0, False, {'feet': 3, 'over_feet': True}))
        self.assertIn('only three feet', ev['by'])

    def test_facing_waits_for_the_up(self):
        """toes and head agree, but the up was a guess: so is the facing, the same turn kept"""
        deg, sure, ev = meshfit.creature_facing(turn(sampled(*beast()), meshfit.rot_z(90)), up_sure=False)
        self.assertEqual((deg, sure), (-90, False))
        self.assertIn('settle the up first', ev['by'])

    def test_a_flat_mesh_is_refused(self):
        p = np.random.default_rng(0).random((1000, 3))
        for axis in range(3):
            q = p.copy(); q[:, axis] = 0.5
            for f in (meshfit.creature_up, meshfit.creature_facing):
                self.assertRaisesRegex(meshfit.Flat, 'the mesh is flat', f, q)

    def test_no_feet_is_unsure(self):
        """nothing to stand on: the importer's up is kept, unsure (a snake, one lying on its belly, one on a base, one
        lying along X, which no turn about X stands up, one on two legs)"""
        dog, flat = beast(), beast(legs=0.0)
        base = joined([beast(), box((-0.4, -0.7, -0.03), (0.4, 0.7, 0.0))])
        two = joined([box((-0.1, -0.2, 0.3), (0.1, 0.4, 0.5)), *(box((x - 0.03, -0.05, 0), (x + 0.03, 0.05, 0.3)) for x in (-0.07, 0.07))])
        for name, mesh in {'snake': box((-0.03, -0.6, 0), (0.03, 0.6, 0.06)), 'belly': flat, 'base': base, 'two legs': two}.items():
            deg, sure, ev = meshfit.creature_up(sampled(*mesh))
            self.assertEqual((deg, sure), (0, False), (name, ev))
            self.assertTrue(ev['by'].startswith('up unsure'), ev)
        along_x = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]])
        self.assertEqual(meshfit.creature_up(turn(sampled(*dog), along_x))[:2], (0, False))

    def test_no_axis_is_unsure(self):
        """a body the same both ways across (a table's), or legs in a stride wider than its shape says: no plane is
        clearly its middle, so there is no turn to guess"""
        for mesh in (beast(length=0.5, width=0.5, toe=0, head=None, tail=None), beast(step=0.2)):
            self.assertEqual(meshfit.creature_facing(sampled(*mesh))[:2], (None, False))

    def test_the_end_decided(self):
        """creature_end on its plain numbers: (head, toes, turn) -> (turn, sure)"""
        for args, want in (((1, 1, -45), (-45, True)), ((0, 1, -45), (-45, True)), ((0, -1, -45), (135, True)),
                           ((-1, -1, 90), (-90, True)), ((1, 0, -45), (-45, False)), ((-1, 0, -45), (135, False)),
                           ((-1, 1, 0), (0, False)), ((1, -1, 0), (180, False)),               # they disagree: the toes, unsure
                           ((0, 0, -30), (-30, False)), ((0, 0, -170), (10, False))):          # neither: the smaller turn
            self.assertEqual(meshfit.creature_end(*args)[:2], want, args)

    def test_over_its_feet(self):
        feet = np.array([(1, 1), (-1, 1), (1, -1), (-1, -1)], float)
        self.assertTrue(meshfit.over_feet(feet, (0.5, 0.2)))
        self.assertTrue(meshfit.over_feet(feet, (1.2, 0)))               # a big head's overhang
        self.assertFalse(meshfit.over_feet(feet, (1.5, 0)))
        self.assertFalse(meshfit.over_feet(feet[:2], (0, 1)))            # two feet: nothing on every side


class Landmarks(unittest.TestCase):
    def test_joints_within_a_centimetre(self):
        for name, f in (('blocky', BLOCKY), ('blocky 0.25', BLOCKY25), ('chibi', CHIBI), ('wide head', WIDE), ('cute v2', CUTE2)):
            L = meshfit.landmarks(points(f))
            built = dict(H=1.0, arm_z=f['arm_z'], hand_x=f['hand_x'], shoulder_x=f['shoulder_x'], crotch=f['crotch'],
                         leg_x=f['leg_x'], head=1.0 - f['head'])
            for k, v in built.items():
                self.assertAlmostEqual(L[k], v, delta=CM, msg=f'{name} {k}: {L[k]:.4f}, built {v}')
            self.assertLess(abs(L['leg_y']), CM, name)
            self.assertAlmostEqual(meshfit.head_to_height(L), f['head'], delta=CM, msg=name)
            self.assertEqual(L['head_by'], 'neck notch' if f['neck'] else 'head box step', name)
            self.assertLessEqual(L['arm_z'], L['neck'])
            self.assertLess(L['neck'], L['head'])

    def test_legs_close_together_split_where_their_gap_closes(self):
        p = points(CUTE2)
        self.assertAlmostEqual(meshfit.leg_gap_top(p, 1.0, 0.44), CUTE2['crotch'], delta=CM)
        self.assertIsNone(meshfit.leg_gap_top(points(dict(CUTE2, leg_x=0.04)), 1.0, 0.44))   # legs touching: no gap
        self.assertAlmostEqual(meshfit.landmarks(points(dict(CUTE2, leg_x=0.04)))['crotch'], 0.12)  # the floor it had
        self.assertIsNone(meshfit.leg_gap_top(p, 1.0, 0.2))                                  # no closing below top

    def test_bands(self):
        L = meshfit.bands(points(BLOCKY), meshfit.landmarks(points(BLOCKY)))
        self.assertAlmostEqual(L['half_width'], BLOCKY['shoulder_x'], delta=CM)
        self.assertAlmostEqual(L['half_depth'], BLOCKY['torso_d'] / 2, delta=CM)
        self.assertAlmostEqual(L['thigh_r'], 0.03, delta=CM)

    def test_fallback_when_no_head_shows(self):
        blob = meshfit.surface(*box((-0.2, -0.12, 0), (0.2, 0.12, 1.0)))
        L = {'H': 1.0, 'arm_z': 0.6, 'shoulder_x': 0.15, 'hand_x': 0.2}
        self.assertIsNone(meshfit.head_base(blob, L)[0])


class TPose(unittest.TestCase):
    def test_angle_within_two_degrees(self):
        for f in (BLOCKY, CHIBI):
            for deg in (0, 5, 10, 20, 30):
                p = points(f, arms=deg)
                got = meshfit.tpose_angle(p, meshfit.landmarks(p))
                self.assertAlmostEqual(got, deg, delta=2, msg=f'{deg}: {got}')

    def test_arms_down_refused(self):
        for f in (BLOCKY, CHIBI):
            for kw in ({'hang': True}, {'arms': 35}, {'arms': 60}):
                p = points(f, **kw)
                self.assertGreater(meshfit.tpose_angle(p, meshfit.landmarks(p)), meshfit.TPOSE, kw)


def voxels(parts, cell=0.01):
    """Boxes filled on a grid of cell-sized cubes, as one mesh: the outer faces of the filled cubes, quads on shared
    corners (one connected surface, as a blocky model's). Returns (vertices, start, verts): face f is
    verts[start[f]:start[f + 1]]"""
    lo = np.min([v.min(0) for v, _ in parts], 0) - cell
    hi = np.max([v.max(0) for v, _ in parts], 0) + cell
    n = np.ceil((hi - lo) / cell).astype(int)
    mid = lo + (np.indices(n).reshape(3, -1).T + 0.5) * cell
    full = np.zeros(len(mid), bool)
    for v, _ in parts:
        full |= np.all((mid > v.min(0)) & (mid < v.max(0)), axis=1)
    full = full.reshape(n)
    quads = []
    for a in range(3):
        b, c = [k for k in range(3) if k != a]
        for d in (0, 1):
            other = np.roll(full, -1 if d else 1, axis=a)
            idx = np.argwhere(full & ~other)
            corner = idx.copy(); corner[:, a] += d
            ring = []
            for db, dc in ((0, 0), (1, 0), (1, 1), (0, 1)):
                q = corner.copy(); q[:, b] += db; q[:, c] += dc; ring.append(q)
            quads.append(np.stack(ring, 1))
    q = np.concatenate(quads).reshape(-1, 3)
    keys, verts = np.unique(q, axis=0, return_inverse=True)
    return lo + keys * cell, np.arange(0, len(verts.ravel()) + 1, 4), verts.ravel()


def edges_of(start, verts):
    k = np.diff(start)
    f = np.repeat(np.arange(len(k)), k)
    nxt = verts[start[f] + (np.arange(len(verts)) - start[f] + 1) % k[f]]
    return np.unique(np.sort(np.c_[verts, nxt], axis=1), axis=0)


def tris_faces(t):
    t = np.asarray(t)
    return np.arange(0, 3 * len(t) + 1, 3), t.ravel()


def in_head(v, f):
    """The head box's vertices (its lower face too)"""
    return ((v[:, 2] >= 1.0 - f['head'] - 1e-9) & (np.abs(v[:, 0]) <= f['head_w'] / 2 + 1e-9)
            & (np.abs(v[:, 1]) <= f['head_d'] / 2 + 1e-9))


class RigidZones(unittest.TestCase):
    def setUp(self):
        self.parts = boxes(BLOCKY25)
        self.p = meshfit.surface(*joined(self.parts))
        self.mesh = voxels(self.parts)
        self.L = meshfit.clearance(self.p, meshfit.snap_head(*self.mesh, meshfit.bands(self.p, meshfit.landmarks(self.p))))

    def test_the_whole_head_box_rides_the_head(self):
        v, start, verts = self.mesh
        self.assertEqual(meshfit.parts(len(v), edges_of(start, verts)), 1)
        base = 1.0 - BLOCKY25['head']
        self.assertAlmostEqual(self.L['head'], base, places=9)      # snapped onto the box's lower face
        self.assertNotEqual(self.L['head_snap'], 0)
        head = in_head(v, BLOCKY25)
        zones = meshfit.rigid_zones(v, self.L)
        self.assertTrue((zones[head] == meshfit.ZONES.index('head')).all())
        fz = meshfit.face_zones(v, start, verts, self.L)[0]
        mid = meshfit.faces(v, start, verts)[0]
        self.assertTrue((fz[mid[:, 2] > base] == meshfit.ZONES.index('head')).all())        # every face of the box
        top = np.abs(mid[:, 2] - base) < 1e-9                                 # the body's top, under the head
        self.assertTrue(top.any() and (fz[top] == meshfit.ZONES.index('neck')).all())
        low = head & (np.abs(v[:, 2] - base) < 1e-9)            # the lower face
        back = head & (v[:, 1] >= v[head][:, 1].max() - 1e-9) & (np.abs(v[:, 0]) >= v[head][:, 0].max() - 1e-9)
        self.assertGreater(low.sum(), 8)
        self.assertEqual(back.sum(), 2 * len(np.unique(v[back][:, 2])))   # both back corners, all the way up
        names = {meshfit.ZONES[z] for z in np.unique(zones)}
        self.assertEqual(names, set(meshfit.ZONES))

    def test_each_face_across_a_cut_gets_that_cut(self):
        v, start, verts = self.mesh
        fz, axis, at = meshfit.face_zones(v, start, verts, self.L)
        mixed = np.nonzero(fz < 0)[0]
        self.assertGreater(len(mixed), 0)
        for f in mixed:
            d = v[verts[start[f]:start[f + 1]], axis[f]] - at[f]
            self.assertTrue((d > 0).any() and (d < 0).any(), (f, axis[f], at[f]))
        z = meshfit.rigid_zones(v, self.L)
        cuts = {(a, round(abs(at), 9)) for a, at in meshfit.cuts(self.L)}
        for f in np.nonzero(fz >= 0)[0]:          # a face in one zone has a corner in it, or lies flat on a cut
            c = v[verts[start[f]:start[f + 1]]]
            flat = any(np.ptp(c[:, a]) < 1e-9 and (a, round(abs(float(c[0, a])), 9)) in cuts for a in (0, 2))
            self.assertTrue(flat or fz[f] in set(z[verts[start[f]:start[f + 1]]]), f)

    def test_the_shoulder_moves_out_by_the_arms_half_thickness(self):
        L = self.L
        self.assertAlmostEqual(L['arm_half'], BLOCKY25['arm_t'] / 2, delta=0.003)
        self.assertAlmostEqual(L['shoulder_x'] - L['torso_x'], L['arm_half'])

    def test_an_arm_above_the_head_base_stays_an_arm(self):
        v, start, verts = self.mesh
        L = dict(self.L, head=BLOCKY25['arm_z'] + 0.01)       # a head base under the arm's top
        z = meshfit.rigid_zones(v, L)
        self.assertAlmostEqual(self.L['head_x'], BLOCKY25['head_w'] / 2 + 0.02, delta=0.002)
        arm = (np.abs(v[:, 0]) > max(L['torso_x'], L['head_x'])) & (v[:, 2] > L['head'] + 1e-6) & (v[:, 2] < 1.0 - BLOCKY25['head'])
        self.assertGreater(arm.sum(), 0)
        self.assertTrue(np.isin(z[arm], [meshfit.ZONES.index(f'{b}.{d}') for b in ('uarm', 'farm', 'hand') for d in 'LR']).all())
        self.assertTrue((z[in_head(v, BLOCKY25)] == meshfit.ZONES.index('head')).all())
        self.assertIn((0, max(L['torso_x'], L['head_x'])), meshfit.cuts(L))
        wide = meshfit.clearance(*(lambda p: (p, meshfit.landmarks(p)))(points(WIDE)))
        self.assertGreater(wide['head_x'], wide['torso_x'])                  # a head wider than the body stays whole
        vw, sw, tw = voxels(boxes(WIDE))
        self.assertTrue((meshfit.rigid_zones(vw, wide)[in_head(vw, WIDE)] == meshfit.ZONES.index('head')).all())

    def test_seam_planes(self):
        L = self.L
        self.assertEqual(meshfit.seam_plane('spine', 'uarm.L', L), (0, L['torso_x']))
        self.assertEqual(meshfit.seam_plane('uarm.R', 'neck', L), (0, -L['torso_x']))
        self.assertEqual(meshfit.seam_plane('thigh.L', 'thigh.R', L), (0, 0.0))
        self.assertEqual(meshfit.seam_plane('hips', 'thigh.R', L), (2, L['hip']))
        self.assertEqual(meshfit.seam_plane('neck', 'head', L), (2, L['head']))
        self.assertEqual(meshfit.seam_plane('uarm.L', 'farm.L', L)[1], L['shoulder_x'] + 0.45 * (L['hand_x'] - L['shoulder_x']))

    def test_loose_pieces_go_whole_or_are_cut(self):
        P = self.parts                       # 2 feet, 2 legs, 2 arms, the torso, the head: 2 legs with their feet as one
        six = [[P[0], P[1]], [P[3], P[4]], [P[2]], [P[5]], [P[6]], [P[7]]]
        zone, part = [], []
        for k, piece in enumerate(six):
            mid = meshfit.faces(*voxels(piece, cell=0.005))[0]
            zone.append(meshfit.rigid_zones(mid, self.L)); part.append(np.full(len(mid), k))
        got = meshfit.loose_zones(np.concatenate(zone), np.concatenate(part))
        head = meshfit.ZONES.index('head')
        self.assertEqual(got, {0: -1, 1: -1, 2: -1, 3: -1, 4: -1, 5: head})
        self.assertEqual(meshfit.loose_zones(np.r_[[head] * 9, [2]], np.zeros(10, int)), {0: head})    # a tenth off: whole


# one box per bone, at a height of 1 m (the joints as zone_tree's cuts put them), for the tear metrics
JL = dict(H=1.0, head=0.75, neck=0.72, arm_z=0.65, torso_x=0.12, shoulder_x=0.15, hand_x=0.44, hip=0.30, knee=0.17, ankle=0.06)
ELBOW, WRIST = (JL['shoulder_x'] + f * (JL['hand_x'] - JL['shoulder_x']) for f in meshfit.ARM_SPLIT)


def bone_boxes():
    """{bone: (lo, hi)} on the left, mirrored for the right"""
    out = {'head': ((-0.1, -0.1, 0.75), (0.1, 0.1, 1.0)), 'neck': ((-0.04, -0.04, 0.72), (0.04, 0.04, 0.75)),
           'spine': ((-0.12, -0.06, 0.37), (0.12, 0.06, 0.72)), 'hips': ((-0.12, -0.06, 0.30), (0.12, 0.06, 0.37))}
    left = {'uarm': ((0.12, -0.03, 0.62), (ELBOW, 0.03, 0.68)), 'farm': ((ELBOW, -0.03, 0.62), (WRIST, 0.03, 0.68)),
            'hand': ((WRIST, -0.03, 0.62), (0.44, 0.03, 0.68)), 'thigh': ((0.02, -0.04, 0.17), (0.10, 0.04, 0.30)),
            'shin': ((0.02, -0.04, 0.06), (0.10, 0.04, 0.17)), 'foot': ((0.02, -0.10, 0.0), (0.10, 0.04, 0.06))}
    for b, (lo, hi) in left.items():
        out[b + '.L'] = (lo, hi)
        out[b + '.R'] = ((-hi[0], lo[1], lo[2]), (-lo[0], hi[1], hi[2]))
    return out


def turn_about(v, pivot, axis, deg):
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    R = np.eye(3) + s * K + (1 - c) * K @ K
    M = np.eye(4); M[:3, :3] = R; M[:3, 3] = pivot - R @ pivot
    return v @ R.T + M[:3, 3], M


class Extents(unittest.TestCase):
    def test_box_thigh_about_its_bone(self):
        bones = {b: ((0.0, 0.0, 1.0), (0.0, 0.0, 0.9)) for b in meshfit.ZONES}
        bones['thigh.L'] = ((0.1, 0.0, 0.5), (0.1, 0.0, 0.3))                       # straight down, 0.2 long
        th = box((0.05, -0.03, 0.25), (0.17, 0.08, 0.52))[0]                       # 3 cm in front, 8 behind, 5 in, 7 out; 5 cm past the knee, 2 above the hip
        k = meshfit.ZONES.index('thigh.L'); W = np.zeros((len(th) + 1, len(meshfit.ZONES))); W[:len(th), k] = 1.0
        W[len(th), k] = 0.5                                                       # half its weight: not the thigh's
        rest = np.vstack([th, [[0.1, -0.5, 0.4]]])
        E = meshfit.bone_extents(rest, W, bones)
        want = dict(front=0.03, back=0.08, left=0.07, right=0.05, up=0.0, down=0.0, past_head=0.02, past_tail=0.05, vertices=len(th))
        for k_, v in want.items(): self.assertAlmostEqual(E['thigh.L'][k_], v, delta=1e-9, msg=k_)
        self.assertEqual(E['head'], dict(front=0.0, back=0.0, left=0.0, right=0.0, up=0.0, down=0.0, past_head=0.0, past_tail=0.0, vertices=0))
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'previz')); from kit import body
        self.assertEqual(set(E['thigh.L']), set(body.EXTENT_KEYS) | {'vertices'})
        self.assertEqual(set(E), set(body.BONES))

    def test_path_c_gates_the_lie_and_the_lap_once_it_has_extents(self):
        """skin_reported(): with the version's extents the lies' lowest points and the lap are gated on path C as on the
        others; without them they are reported, the reason naming the command; the author's skin is reported either way"""
        contacts = ['lie.%s_lowest' % s for s in ('back', 'front', 'left', 'right')] + ['hands.lap_%s_to_thigh_top' % s for s in 'LR']
        for name in contacts:
            self.assertIsNone(meshfit.skin_reported(name, {'spine': {}}), name)
            self.assertIn('rig.py --extents', meshfit.skin_reported(name, None), name)
        for name in ('walk.lowest_point', 'sit.thigh_low@4', 'stand.mesh_top@0', 'eyes.ray_to_face', 'rig.edge_stretch_p99@sit'):
            for E in (None, {'spine': {}}): self.assertIn('the author\'s skin', meshfit.skin_reported(name, E), name)
        self.assertIsNone(meshfit.skin_reported('eyes.ray_to_face', None, {'found_by': 'painted'}))   # face.py's eyes: gated (#106)
        self.assertIn('the author\'s skin', meshfit.skin_reported('stand.mesh_top@0', None, {'found_by': 'painted'}))
        for name in ('lie.back_pelvis_to_loc', 'hands.lap_L_tip_to_target', 'follow.worst_deg', 'sit.hip_z@4', 'eyes.to_proportions'):
            self.assertIsNone(meshfit.skin_reported(name, None), name)                     # the kit's own: always gated


    def test_a_path_c_mesh_groups_as_shares_of_the_kit_bones(self):
        """kit_shares(): a twist bone's weight added to its limb's, the sum made 1, a control bone's leftover group and a
        group that is no bone's not counted, a vertex on no deform bone the hips'"""
        kit_of = {'Arm': 'uarm.L', 'ArmTwist': 'uarm.L', 'Chest': 'spine', 'CTRL-hand': 'hand.L'}
        names = ['Arm', 'ArmTwist', 'Chest', 'CTRL-hand', 'pinned']
        G = [[0.3, 0.3, 0.4, 0.0, 0.0], [0.4, 0.4, 1.2, 0.0, 0.0], [0.5, 0.0, 0.0, 1.0, 1.0], [0.0, 0.0, 0.0, 1.0, 1.0]]
        W = meshfit.kit_shares(G, names, kit_of, {'Arm', 'ArmTwist', 'Chest'})
        Z = meshfit.ZONES.index
        np.testing.assert_allclose(W[:, [Z('uarm.L'), Z('spine'), Z('hand.L'), Z('hips')]],
                                   [[0.6, 0.4, 0, 0], [0.4, 0.6, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1]])
        np.testing.assert_allclose(W.sum(1), 1.0)

    def test_a_lie_that_floats_is_past_an_own_rig_s_limit(self):
        self.assertIsNone(meshfit.lie_float(-0.05, 1.7))
        self.assertIsNone(meshfit.lie_float(0.03, 1.7))
        self.assertEqual(meshfit.lie_float(0.031, 1.7), 0.03)
        self.assertEqual(meshfit.lie_float(0.02, 1.0), 0.01765)                       # by the height

    def test_figure_check_records_a_measure_by_the_figure_s_own_extents(self):
        """figure_check.py's measure(), taken out of the scene script (it runs in Blender alone): a path C lie past its limit
        fails once the figure has extents, and is reported with a WARN without; a lap with nothing to measure to fails;
        a figure of the kit's own rigs is gated either way"""
        with open(os.path.join(HERE, 'figure_check.py'), encoding='utf-8') as fh: src = ast.parse(fh.read())
        code = compile(ast.Module([n for n in src.body if isinstance(n, ast.FunctionDef) and n.name == 'measure'], []), 'figure_check.py', 'exec')
        def run(c_rig, extents, name, value):
            env = dict(meshfit=meshfit, C_RIG=c_rig, PAINTED=None, P={'extents': extents}, M={}); exec(code, env); out = io.StringIO()
            with contextlib.redirect_stdout(out): env['measure'](name, value, '>= -0.02', False)
            return env['M'][name], out.getvalue()
        for name, value in (('lie.back_lowest', -0.15), ('hands.lap_L_to_thigh_top', None)):
            got, said = run({'rig': 1}, {'spine': {}}, name, value)
            self.assertEqual((got['value'], got['ok'], got.get('past_limit'), said), (value, False, None, ''), name)
            got, said = run({'rig': 1}, None, name, value)
            self.assertEqual((got['ok'], got['past_limit']), (True, True), name)
            self.assertIn('FIGURE CHECK WARN %s' % name, said)
            for E in (None, {'spine': {}}): self.assertFalse(run(None, E, name, value)[0]['ok'], name)


class TearMetrics(unittest.TestCase):
    def setUp(self):
        parts, zone = [], []
        for b, (lo, hi) in bone_boxes().items():
            parts.append(box(lo, hi)); zone += [meshfit.ZONES.index(b)] * 8
        v, t = joined(parts)                                                   # the head box first
        v = np.vstack([v, v[0]])                                               # a duplicate of a head corner (one point)
        self.dup = (0, len(v) - 1)
        zone = np.array(zone + [meshfit.ZONES.index('head')])
        self.rest, self.t, self.zone = v, t, zone
        self.W = np.eye(16)[zone]
        self.start, self.verts = tris_faces(t)
        self.edges = np.unique(np.sort(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1), axis=0)
        Z = meshfit.ZONES.index
        self.seam = np.zeros(len(v), int)
        self.seam[(zone == Z('uarm.L')) & np.isclose(v[:, 0], ELBOW)] = Z('farm.L') + 1
        self.seam[(zone == Z('farm.L')) & np.isclose(v[:, 0], ELBOW)] = Z('uarm.L') + 1
        self.pivots = {c: np.zeros(3) for c in meshfit.PARENT}
        self.pivots['farm.L'] = np.array([ELBOW, 0.0, 0.65])
        # posed rigidly: the head and neck turned 60 degrees about the neck joint, the left forearm and hand bent 90
        # degrees at the elbow, the left leg raised 90 degrees at the hip
        p = v.copy()
        on = lambda *bs: np.isin(zone, [Z(b) for b in bs])
        p[on('neck', 'head')], self.M = turn_about(v[on('neck', 'head')], np.array([0, 0, 0.72]), (0, 0, 1), 60)
        p[on('farm.L', 'hand.L')] = turn_about(v[on('farm.L', 'hand.L')], self.pivots['farm.L'], (0, 0, 1), -90)[0]
        p[on('thigh.L', 'shin.L', 'foot.L')] = turn_about(v[on('thigh.L', 'shin.L', 'foot.L')], np.array([0.06, 0, 0.30]), (1, 0, 0), -90)[0]
        self.posed = p

    def metrics(self, posed=None, W=None):
        p, W = self.posed if posed is None else posed, self.W if W is None else W
        return dict(zero_weight=meshfit.zero_weight(W), disjoint_faces=meshfit.disjoint_faces(W, self.start, self.verts),
                    head_flaps=meshfit.head_flaps(self.rest, W, 0.75, 1.0), edge_stretch_max=meshfit.edge_stretch(self.rest, p, self.edges),
                    crack_max=meshfit.crack_max(self.rest, p, W), head_rigid=meshfit.head_rigid(self.rest, p, self.M, 0.75),
                    seam_detach=meshfit.seam_detach(self.rest, p, self.zone, self.seam)['farm.L'])

    def test_rigid_pose_tears_nothing(self):
        m = self.metrics()
        self.assertEqual([m[k] for k in ('zero_weight', 'disjoint_faces', 'head_flaps')], [0, 0, 0])
        self.assertAlmostEqual(m['edge_stretch_max'], 1.0, places=9)
        for k in ('crack_max', 'head_rigid', 'seam_detach'):
            self.assertLess(m[k], 1e-9, k)
        lim = meshfit.LIMITS['rigid_parts']
        self.assertTrue(all(lim[k] is None or m[k] <= lim[k] for k in m))
        self.assertEqual(lim['penetration_outside_joint_at_bend'], 0.04)      # the knees' ceiling: a gross fault still fails
        self.assertIsNone(lim['seam_detach_at_bend'])
        pairs = meshfit.coincident(self.rest)
        self.assertEqual([tuple(p) for p in pairs if self.zone[p[0]] == self.zone[p[1]]], [self.dup])
        self.assertGreater(len(pairs), 1)                                     # the boxes' shared corners too
        self.assertEqual(set(meshfit.seam_detach(self.rest, self.posed, self.zone, self.seam)), {'farm.L'})
        self.assertAlmostEqual(meshfit.joint_balls(self.rest, self.zone, self.seam, self.pivots)['farm.L'], math.hypot(0.03, 0.03))

    def test_a_seams_own_corner_is_not_past_its_ball(self):
        ball = meshfit.joint_balls(self.rest, self.zone, self.seam, self.pivots)['farm.L']
        out = lambda d: meshfit.past_ball(self.pivots['farm.L'] + np.array([[0, ball + d, 0]]), self.pivots['farm.L'], ball)[0]
        self.assertEqual([bool(out(d)) for d in (-0.001, 0, 4e-7, 5e-5, 2e-4)], [False, False, False, False, True])   # 4e-7: #36's rounding

    def test_a_belly_cut_off_with_the_arm_fails(self):
        # a cut face at the shoulder line x 0.13, the joint 0.05 (the arm's half thickness) farther out, at 0.65 up
        Z, half, pivots = meshfit.ZONES.index, 0.05, {**self.pivots, 'uarm.L': np.array([0.18, 0, 0.65]), 'uarm.R': np.array([-0.18, 0, 0.65])}
        face = lambda x, y, lo, hi: np.array([(x, a, b) for a in (-y, y) for b in (lo, hi)])
        arms = [face(0.13, half, 0.6, 0.7), face(-0.13, half, 0.6, 0.7)]
        def share(*more):                                                    # more: faces of the left arm's seam
            v = np.vstack(arms + list(more))
            zone = np.array([Z('uarm.L')] * 4 + [Z('uarm.R')] * 4 + [Z('uarm.L')] * 4 * len(more))
            return meshfit.shoulder_ball(meshfit.joint_balls(v, zone, np.full(len(v), Z('spine') + 1), pivots), half)
        limit = meshfit.LIMITS['rigid_parts']['shoulder_ball']
        self.assertAlmostEqual(share(), math.sqrt(3))                        # an arm as deep as it is thick
        self.assertLess(share(), limit)
        self.assertGreater(share(face(0.13, 0.08, 0.5, 0.56)), limit)        # a belly under it, past the line on one side
        self.assertGreater(limit, 2.08)                                      # blocky-meshy v12's, a healthy rig
        self.assertIn('shoulder_ball', meshfit.IN_JOINT_TEST)                # figure_check.py does not look for it
        self.assertNotIn('shoulder_ball', meshfit.LIMITS['auto_weights'])
        self.assertIsNone(meshfit.shoulder_ball({'uarm.L': 0.1, 'uarm.R': 0.1}, 0.0))   # no arm measured: never a pass

    def test_joints_sit_on_their_seams(self):
        L = dict(JL, arm_y=0.02, arm_z=0.66, leg_x=0.07, leg_y=0.01, toe_y=-0.09, crotch=0.27)
        Z, seam = meshfit.ZONES.index, self.seam.copy()
        seam[(self.zone == Z('uarm.R')) & np.isclose(self.rest[:, 0], -ELBOW)] = Z('farm.R') + 1
        seam[(self.zone == Z('farm.R')) & np.isclose(self.rest[:, 0], -ELBOW)] = Z('uarm.R') + 1
        J = meshfit.seam_joints(self.rest, self.zone, seam, L)
        self.assertEqual(set(J), set(meshfit.ZONES))
        self.assertTrue(np.allclose(J['farm.L'][0], (ELBOW, 0.0, 0.65)))          # on the seam's middle, not on L's arm line
        self.assertTrue(np.allclose(J['uarm.L'][1], J['farm.L'][0]))
        self.assertTrue(np.allclose(J['farm.R'][0], (-ELBOW, 0.0, 0.65)))         # mirrored
        self.assertTrue(np.allclose(J['shin.L'][0], (0.07, 0.0, JL['knee'])))      # the leg line: from_landmarks' place
        self.assertTrue(np.allclose(J['uarm.L'][0], (JL['shoulder_x'], 0.02, 0.66)))
        self.assertEqual(J['head'][0][:2], J['head'][1][:2])                         # upright

    def test_an_apron_does_not_pull_the_hip_joint(self):
        Z = meshfit.ZONES.index
        L = dict(JL, arm_y=0.0, arm_z=0.65, leg_x=0.06, leg_y=0.0, toe_y=-0.09, crotch=0.27)
        rest, zone, seam = self.rest.copy(), self.zone.copy(), self.seam.copy()
        for d, x in (('L', 1), ('R', -1)):
            hip = (zone == Z('thigh.' + d)) & np.isclose(rest[:, 2], JL['hip'])
            ankle = (zone == Z('foot.' + d)) & np.isclose(rest[:, 2], JL['ankle'])
            seam[hip], seam[ankle] = Z('hips') + 1, Z('shin.' + d) + 1
            apron = np.array([[x * 0.06 + dx, -0.12, JL['hip']] for dx in (-0.04, -0.02, 0.0, 0.02, 0.04)] * 4)
            rest = np.vstack([rest, apron]); zone = np.r_[zone, [Z('thigh.' + d)] * len(apron)]
            seam = np.r_[seam, [Z('hips') + 1] * len(apron)]
        J = meshfit.seam_joints(rest, zone, seam, L)
        self.assertTrue(np.allclose(J['thigh.L'][0], (0.06, 0.0, JL['hip'])), J['thigh.L'][0])    # the leg line, not the apron
        self.assertTrue(np.allclose(J['shin.L'][0], (0.06, -0.01, JL['knee'])))
        self.assertLess(max(meshfit.chain_bends(J).values()), meshfit.BENT)          # the landmarks' knee: 1 cm forward
        self.assertEqual(meshfit.seam_gaps(self.rest, self.zone, self.seam), {'farm.L': 0.0})
        bent = dict(J, **{'thigh.L': (J['thigh.L'][0], (0.06, 0.05, JL['knee']))})
        self.assertGreater(meshfit.chain_bends(bent)['leg.L'], meshfit.BENT)

    def test_each_metric_catches_its_fault(self):
        Z = meshfit.ZONES.index
        top = int(np.argmax(np.where(self.zone == Z('head'), self.rest[:, 2], -1)))
        W = self.W.copy(); W[top] = np.eye(16)[Z('spine')]                  # a head vertex on the spine
        m = self.metrics(W=W)
        self.assertEqual(m['head_flaps'], 1)
        self.assertGreater(m['disjoint_faces'], 0)
        W0 = self.W.copy(); W0[top] = 0
        self.assertEqual(self.metrics(W=W0)['zero_weight'], 1)
        p = self.posed.copy(); p[self.dup[1]] += (0.01, 0, 0)                   # a cracked duplicate
        self.assertAlmostEqual(self.metrics(posed=p)['crack_max'], 0.01, places=9)
        p = self.posed.copy(); p[top, 2] += 0.025                               # a stretched edge (the head box is 0.25 tall)
        m = self.metrics(posed=p)
        self.assertAlmostEqual(m['edge_stretch_max'], 1.1, places=9)
        self.assertAlmostEqual(m['head_rigid'], 0.025, places=9)
        p = self.posed.copy(); p[self.zone == Z('farm.L')] += (0, 0, 0.03)       # the forearm off its seam
        self.assertAlmostEqual(self.metrics(posed=p)['seam_detach'], 0.03, places=9)


class AutoWeights(unittest.TestCase):
    """Path B's cleanup on a smooth chibi (a big head, short limbs, one welded mesh), its weights each vertex's zone with
    arm weight bled into the cheeks, as heat weights leave a chibi's"""
    def setUp(self):
        self.v, self.start, self.verts = voxels(boxes(CHIBI))
        p = meshfit.surface(*joined(boxes(CHIBI)))
        self.L = meshfit.landmarks(p)
        self.edges = edges_of(self.start, self.verts)
        Z = meshfit.ZONES.index
        W = np.eye(16)[meshfit.rigid_zones(self.v, meshfit.clearance(p, self.L))]
        cheek = (self.v[:, 2] > self.L['head']) & (np.abs(self.v[:, 0]) > 0.08)
        W[cheek] = 0.6 * np.eye(16)[Z('head')] + 0.4 * np.eye(16)[Z('uarm.L')]
        self.W, self.base, self.top, self.sx = W, self.L['head'], 1.0, CHIBI['shoulder_x']
        self.hips = (self.L['hip'], self.L['hip'] + meshfit.HIPS)     # the hip joint and the waist (the hips bone's top)
        az, sx, hx = CHIBI['arm_z'], CHIBI['shoulder_x'], CHIBI['hand_x']            # the T-pose arm bones, and the head's
        self.arm_bones = [((x * sx, 0, az), (x * hx, 0, az)) for x in (1, -1)]
        self.head_bone = ((0, 0, self.base), (0, 0, 1.0))

    def test_one_welded_mesh(self):
        self.assertEqual(meshfit.parts(len(self.v), self.edges), 1)
        self.assertEqual(len(meshfit.coincident(self.v)), 0)

    def test_the_head_clamp_and_its_band(self):
        v, W, Z = self.v.copy(), self.W, meshfit.ZONES.index
        hand = (np.abs(v[:, 0]) > CHIBI['hand_x'] - 0.03)
        v[hand, 2] += 0.12                                       # a hand raised above the head base, still the arm's
        got, clamped, blended = meshfit.head_clamp(v, W, self.base, self.top, self.sx, self.arm_bones, self.head_bone)
        line = self.base + meshfit.HEAD_CLAMP * (self.top - self.base)
        above, band = (v[:, 2] > line) & ~hand, (v[:, 2] > self.base) & (v[:, 2] < line) & ~hand
        self.assertTrue(above.any() and band.any() and (hand & (v[:, 2] > self.base)).any())
        self.assertTrue(np.allclose(got[above], np.eye(16)[Z('head')]))
        a = (v[band, 2] - self.base) / (line - self.base)
        self.assertTrue(np.allclose(got[band, Z('head')], a + (1 - a) * W[band, Z('head')]))
        self.assertTrue(np.allclose(got[band].sum(1), 1.0))
        self.assertTrue(np.array_equal(got[hand], W[hand]))
        self.assertTrue(np.array_equal(got[v[:, 2] <= self.base], W[v[:, 2] <= self.base]))
        self.assertEqual((clamped, blended), (int(np.count_nonzero(above)), int(np.count_nonzero(band))))
        self.assertEqual(meshfit.head_flaps(v[~hand], got[~hand], self.base, self.top, *meshfit.FLAPS['auto_weights']), 0)
        self.assertGreater(meshfit.head_flaps(v[~hand], W[~hand], self.base, self.top, *meshfit.FLAPS['auto_weights']), 0)

    def test_six_influences_adding_up_to_one(self):
        rng = np.random.default_rng(1)
        W = rng.random((500, 16)) * (rng.random((500, 16)) < 0.45)
        W[:50] = 0
        W[:50, :8] = [0.4, 0.2, 0.15, 0.1, 0.06, 0.04, 0.03, 0.02]    # the 7th and 8th largest dropped
        W[50] = 0
        got = meshfit.limit(W)
        self.assertTrue(((got > 0).sum(1) <= meshfit.INFLUENCES).all())
        self.assertTrue((got[got > 0] >= meshfit.LEAST).all())
        self.assertTrue(np.allclose(got[:50, :8], np.array([0.4, 0.2, 0.15, 0.1, 0.06, 0.04, 0, 0]) / 0.95))
        self.assertLess(np.abs(np.delete(got, 50, 0).sum(1) - 1).max(), 1e-6)
        self.assertEqual(got[50].sum(), 0)

    def test_a_cheek_on_the_arm_is_still_the_heads(self):
        """a cheek out past the shoulder line whose bled weight is mostly the arm's, nearer the head bone than the arm's,
        is clamped; a hand raised as far, nearer its arm, is not"""
        Z = meshfit.ZONES.index
        line = self.base + meshfit.HEAD_CLAMP * (self.top - self.base)
        v = np.array([[CHIBI['shoulder_x'] + 0.01, 0.0, line + 0.05], [CHIBI['hand_x'], 0.0, line + 0.05]])
        W = np.tile(0.3 * np.eye(16)[Z('head')] + 0.7 * np.eye(16)[Z('farm.L')], (2, 1))
        got = meshfit.head_clamp(v, W, self.base, self.top, self.sx, self.arm_bones, self.head_bone)[0]
        self.assertTrue(np.allclose(got[0], np.eye(16)[Z('head')]))
        self.assertTrue(np.array_equal(got[1], W[1]))

    def test_weak_bones_and_the_lower_edges(self):
        Z = meshfit.ZONES.index
        W = meshfit.limit(self.W)
        self.assertEqual(meshfit.weak_bones(W), [b for b in meshfit.ZONES if W[:, Z(b)].max() < meshfit.WEAK])
        W2 = W.copy(); W2[:, Z('neck')] = np.minimum(W2[:, Z('neck')], 0.4)
        self.assertIn('neck', meshfit.weak_bones(W2))
        zone, e = W.argmax(1), self.edges
        low = meshfit.lower_edges(e, zone, self.v, self.hips[1])
        lower = np.isin(zone, [Z(b) for b in meshfit.LOWER]) | (self.v[:, 2] < self.hips[1])
        self.assertTrue(np.array_equal(low, lower[e[:, 0]] & lower[e[:, 1]]))
        self.assertTrue(low.any() and (~low).any())
        self.assertFalse(low[(self.v[e[:, 0], 2] > self.base) & (self.v[e[:, 1], 2] > self.base)].any())   # the head: gated

    def test_short_bones_are_not_weak_gates(self):
        """a bone under 8 % of the height (a chibi's hips, neck, shins) is short: its weakness is reported, not gated"""
        bones = {b: ((0, 0, 0), (0, 0, 0.2)) for b in meshfit.ZONES}
        bones.update({'hips': ((0, 0, 0.15), (0, 0, 0.22)), 'neck': ((0, 0, 0.45), (0, 0, 0.48)),
                      'shin.L': ((0.1, 0, 0.105), (0.1, 0, 0.06)), 'shin.R': ((-0.1, 0, 0.105), (-0.1, 0, 0.06))})
        self.assertEqual(meshfit.short_bones(bones, 1.0), ['hips', 'neck', 'shin.L', 'shin.R'])
        self.assertEqual(meshfit.short_bones(bones, 0.5), ['neck'])     # at 0.5 m the line is 4 cm: hips and shins pass
        self.assertIn('weak_bones_short', meshfit.NOTES)
        self.assertIsNone(meshfit.LIMITS['auto_weights']['weak_bones_short'])
        self.assertEqual(meshfit.LIMITS['auto_weights']['weak_bones'], 0)

    def test_only_the_seated_and_the_swing_are_reported_apart(self):
        """the lie and the crossed arms are gated whole again (#66): no end of theirs, the p99 and p999 their gates"""
        self.assertEqual(set(meshfit.APART), {'_seated', '_swing'})
        self.assertEqual(set(meshfit.LOCAL), set(meshfit.APART))
        lim = meshfit.LIMITS['auto_weights']
        self.assertEqual([k for k in lim if k.endswith(('_lie', '_crossed'))], [])
        self.assertEqual((lim['edge_stretch_p99'], lim['edge_stretch_p999']), (1.35, 2.0))
        self.assertEqual(sorted(k for k, v in lim.items() if v is None),
                         ['edge_stretch_max', 'edge_stretch_p99_seated', 'edge_stretch_p99_swing', 'joint_stretch_p99_seated',
                          'joint_stretch_p99_swing', 'weak_bones_short'])

    def test_the_leg_clamp_and_its_band(self):
        v, Z = self.v, meshfit.ZONES.index
        hip, waist = self.hips
        W = self.W.copy()
        body = (v[:, 2] > hip) & (np.abs(v[:, 0]) < CHIBI['shoulder_x']) & (v[:, 2] < self.base)
        W[body] = 0.7 * np.eye(16)[Z('spine')] + 0.2 * np.eye(16)[Z('thigh.L')] + 0.1 * np.eye(16)[Z('shin.L')]
        lone = int(np.nonzero(body & (v[:, 2] > waist))[0][0])        # a body vertex on the legs alone
        W[lone] = np.eye(16)[Z('thigh.R')]
        got, cleared, faded = meshfit.leg_clamp(v, W, hip, waist)
        legs = got[:, meshfit.LEGS].sum(1)
        above, band = (v[:, 2] >= waist), (v[:, 2] > hip) & (v[:, 2] < waist)
        self.assertTrue(above.any() and band.any() and (band & body).any())
        self.assertEqual(float(legs[above].max()), 0.0)                  # no leg weight above the waist
        a = (v[band & body, 2] - hip) / (waist - hip)
        self.assertTrue(np.allclose(legs[band & body], 0.3 * (1 - a)))   # fading linearly across the band
        self.assertTrue(np.allclose(got[band & body, Z('spine')], 1 - 0.3 * (1 - a)))   # given to the upper body
        self.assertTrue(np.allclose(got.sum(1), W.sum(1)))
        self.assertTrue(np.allclose(got[lone], np.eye(16)[Z('hips')]))   # nothing else on it: the hips take it
        below = v[:, 2] <= hip
        self.assertTrue(np.array_equal(got[below], W[below]))
        self.assertEqual((cleared, faded), (int(np.count_nonzero(above & (W[:, meshfit.LEGS].sum(1) > 0))),
                                            int(np.count_nonzero(band & (W[:, meshfit.LEGS].sum(1) > 0)))))

    def test_a_split_pair_moves_as_one(self):
        v = np.vstack([self.v, self.v[:1]])
        W = np.vstack([self.W, np.eye(16)[meshfit.ZONES.index('spine')]])
        got, pairs = meshfit.tie(W, v)
        self.assertEqual(pairs, 1)
        self.assertTrue(np.allclose(got[0], got[-1]) and np.allclose(got[0], (W[0] + W[-1]) / 2))
        self.assertTrue(np.array_equal(got[1:-1], W[1:-1]))

    def test_the_zero_fill(self):
        W, v, e = meshfit.limit(self.W), self.v, self.edges
        nb = {i: set() for i in range(len(v))}
        for a, b in e:
            nb[a].add(b); nb[b].add(a)
        zero, taken = [], set()
        for i in np.random.default_rng(2).permutation(len(v)):        # vertices with no zero neighbour
            if len(zero) >= int(meshfit.FILL * len(v)) - 1:
                break
            if not (nb[i] | {i}) & taken:
                zero.append(int(i)); taken |= nb[i] | {i}
        v = np.vstack([v, [[0.0, 0.0, 2.0]]])                          # a lone vertex on no edge, above the head
        W0 = np.vstack([W, np.zeros(16)]); W0[zero] = 0
        got, n = meshfit.fill_zero(W0, v, e)
        self.assertEqual(n, len(zero) + 1)
        for i in zero:
            near = min(nb[i], key=lambda j: np.linalg.norm(v[j] - v[i]))
            self.assertTrue(np.array_equal(got[i], W[near]), i)
        have = np.nonzero(W0.sum(1) > 0)[0]
        self.assertTrue(np.array_equal(got[-1], W0[have[np.argmin(np.linalg.norm(v[have] - v[-1], axis=1))]]))
        self.assertEqual(meshfit.zero_weight(got), 0)
        many = W.copy(); many[:int(0.01 * len(W))] = 0                 # 1 %: refused, as it was
        got, n = meshfit.fill_zero(many, self.v, e)
        self.assertEqual(n, int(0.01 * len(W)))
        self.assertTrue(np.array_equal(got, many))
        self.assertEqual(meshfit.clean(self.v, many, e, self.base, self.top, self.sx, self.arm_bones, self.head_bone,
                                       *self.hips)[1]['filled'], 0)

    def test_a_bent_cylinder_against_the_hand_worked_values(self):
        """A cylinder of radius r along x, 0 to 2, two bones meeting at x 1 (uarm.L, farm.L), the forearm's weight rising
        linearly from 0 at x 0.9 to 1 at 1.1; the forearm turned 90 degrees towards +z, skinned linearly. The joint's
        region is the rings at 0.95, 1.0 and 1.05 (t = (x - 1) / 0.1 at -0.5, 0, 0.5). On the inner side a vertex lands
        at r (1 + t^2) / 2 from the bones: joint_collapse is 0.5, at t 0. On the outer side an edge from t 0 to +-0.5
        stretches sqrt(2 + 0.5^2 / 2) = sqrt(2.125); those two are the region's longest of its 40 edges, so p99 is that"""
        r, xs, k, Z = 0.1, (0, 0.5, 0.9, 0.95, 1.0, 1.05, 1.1, 1.5, 2.0), 8, meshfit.ZONES.index
        v = np.array([[x, r * math.cos(2 * math.pi * j / k), r * math.sin(2 * math.pi * j / k)] for x in xs for j in range(k)])
        at = lambda i, j: i * k + j % k
        e = np.array([(at(i, j), at(i, j + 1)) for i in range(len(xs)) for j in range(k)] +
                     [(at(i, j), at(i + 1, j)) for i in range(len(xs) - 1) for j in range(k)])
        w = np.clip((v[:, 0] - 0.9) / 0.2, 0, 1)
        W = np.zeros((len(v), 16)); W[:, Z('uarm.L')], W[:, Z('farm.L')] = 1 - w, w
        J = np.array([1.0, 0, 0])
        posed = (1 - w)[:, None] * v + w[:, None] * turn_about(v, J, (0, 1, 0), -90)[0]
        region = meshfit.joint_region(W, 'uarm.L', 'farm.L')
        self.assertEqual(int(region.sum()), 3 * k)
        edges = meshfit.region_edges(e, region)
        self.assertEqual(len(edges), 40)
        self.assertAlmostEqual(meshfit.edge_stretch(v, posed, edges, 99), math.sqrt(2.125), delta=0.01 * math.sqrt(2.125))
        bones = [((0, 0, 0), (1, 0, 0)), ((1, 0, 0), (2, 0, 0))]
        bent = [bones[0], ((1, 0, 0), (1, 0, 1))]
        self.assertAlmostEqual(meshfit.joint_collapse(v, posed, region, bones, bent), 0.5, delta=0.005)
        self.assertEqual(meshfit.joint_collapse(v, v, region, bones, bones), 1.0)
        for deg in (60, 90):                    # the joint plane's inner vertex sets it: cos^2(deg / 2), the LBS ceiling
            p = (1 - w)[:, None] * v + w[:, None] * turn_about(v, J, (0, 1, 0), -deg)[0]
            tip = tuple(turn_about(np.array([[2.0, 0, 0]]), J, (0, 1, 0), -deg)[0][0])
            got = meshfit.joint_collapse(v, p, region, bones, [bones[0], ((1, 0, 0), tip)])
            self.assertAlmostEqual(got, meshfit.collapse_ceiling(deg, 'lbs'), delta=1e-9)
        self.assertAlmostEqual(meshfit.collapse_ceiling(90, 'dqs'), math.sqrt(0.5))
        lim = meshfit.LIMITS['auto_weights']
        self.assertLessEqual(meshfit.edge_stretch(v, posed, edges, 99), lim['joint_stretch_p99'])
        self.assertIn('joint_collapse', meshfit.AT_LEAST)



class TestShapeKeys(unittest.TestCase):
    def test_keys_lost(self):
        before = {'jawOpen': 0.012, 'viseme_sil': 0.0, 'eyeBlinkLeft': 0.024}
        self.assertEqual(meshfit.keys_lost(before, dict(before)), [])
        self.assertEqual(meshfit.keys_lost(before, {'viseme_sil': 0.0, 'eyeBlinkLeft': 0.024}), ['jawOpen'])      # lost
        self.assertEqual(meshfit.keys_lost(before, dict(before, jawOpen=0.005)), ['jawOpen'])                     # flattened
        self.assertEqual(meshfit.keys_lost(before, dict(before, jawOpen=0.0061)), [])                             # half kept
        self.assertEqual(meshfit.keys_lost(before, dict(before, viseme_sil=0.0)), [])        # never moved: kept as it is
        self.assertEqual(meshfit.keys_lost(before, {'jawOpen': 0.012, 'eyeBlinkLeft': 0.024}), ['viseme_sil'])    # but not dropped

    def test_key_shift(self):
        ref = np.zeros((4, 3))
        co = ref.copy()
        co[:2, 2] = 0.01                                   # two vertices up 1 cm, two still
        self.assertEqual(meshfit.key_shift(ref, co), [0.0, 0.0, 0.01])
        self.assertEqual(meshfit.key_shift(ref, ref), [0.0, 0.0, 0.0])
        turned = co[:, [2, 1, 0]]                          # the same key after the arm hangs: its move turned onto x
        self.assertEqual(meshfit.key_shift(ref, turned), [0.01, 0.0, 0.0])



class TestOwnLimits(unittest.TestCase):
    """an own rig's clip check (#95): its limits scaled by the height, a gait's floor and its cap, the seam's pop and its
    bone, a value past its limit, and joint_region over an own rig's bone names"""

    def test_the_keys(self):
        self.assertEqual(sorted(meshfit.LIMITS['own']), sorted([
            'zero_weight', 'edge_stretch_p99', 'edge_stretch_p999', 'edge_stretch_max', 'joint_stretch_p99', 'joint_collapse',
            'lowest', 'float', 'lowest_gait', 'lowest_gait_cap', 'root_drift', 'loop_seam_deg', 'loop_seam_m', 'slide', 'look_aim']))
        for k in ('edge_stretch_p99', 'edge_stretch_p999', 'edge_stretch_max', 'joint_stretch_p99', 'joint_collapse'):
            self.assertIsNone(meshfit.LIMITS['own'][k], k)                 # reported: path B's beside them

    def test_scaled_by_the_height_and_rounded(self):
        q = meshfit.own_limits(0.6)
        self.assertEqual((q['lowest'], q['float'], q['lowest_gait'], q['root_drift']), (-0.00706, 0.01059, -0.027, 0.03))
        self.assertEqual((q['loop_seam_deg'], q['loop_seam_m'], q['slide'], q['look_aim'], q['zero_weight']), (2.0, 0.01, 0.03, 5.0, 0))
        f = meshfit.own_limits(0.5)
        self.assertEqual((f['lowest'], f['lowest_gait'], f['root_drift']), (-0.00588, -0.0225, 0.025))
        self.assertEqual(meshfit.own_limits(1.7)['lowest'], -0.02)
        self.assertEqual(meshfit.own_limits(1 / 3)['lowest'], -0.00392)    # (5 places)
        self.assertEqual(meshfit.LIMITS['own']['lowest'], -0.02)          # the table itself untouched

    def test_a_gaits_floor_and_its_cap(self):
        self.assertEqual(meshfit.own_limits(0.66)['lowest_gait'], -0.0297)
        for h in (0.67, 1.0, 1.7, 3.0):                                    # -0.045 of 1.70 m is -7.65 cm: capped
            self.assertEqual(meshfit.own_limits(h)['lowest_gait'], -0.03, h)
        q = meshfit.own_limits(0.6)
        self.assertEqual([meshfit.floor_limit(v, q) for v in ('walk', 'run', 'idle', 'sit', 'trot')], [-0.027, -0.027, -0.00706, -0.00706, -0.00706])

    def test_the_seam(self):
        self.assertEqual(meshfit.seam_excess(6.0, 5.0, 4.0), 1.0)
        self.assertEqual(meshfit.seam_excess(4.0, 5.0, 4.5), 0.0)          # no larger than its neighbours: no pop
        depth = {'Root': 0, 'Spine': 1, 'Neck': 2, 'Head': 3, 'Tail': 1}
        self.assertEqual(meshfit.seam_worst({'Root': 0.0, 'Spine': 9.99996, 'Neck': 10.0, 'Head': 9.99997, 'Tail': 2.0}, depth),
                         (10.0, 'Spine'))                                  # the turned spine, not a bone it carries (the Mac's noise)
        self.assertEqual(meshfit.seam_worst({'Root': 0.0, 'Spine': 9.9, 'Neck': 10.0}, depth), (10.0, 'Neck'))
        self.assertEqual(meshfit.seam_worst({'Root': 1.0, 'Tail': 3.0}, depth), (3.0, 'Tail'))

    def test_past_limit(self):
        self.assertTrue(meshfit.past_limit('edge_stretch_p99', 1.4, 1.35))
        self.assertFalse(meshfit.past_limit('edge_stretch_p99', 1.35, 1.35))
        self.assertTrue(meshfit.past_limit('joint_collapse', 0.69, 0.70))  # a floor
        self.assertFalse(meshfit.past_limit('joint_collapse', 0.9, 0.70))
        self.assertFalse(meshfit.past_limit('edge_stretch_max', 9.0, None))

    def test_the_rigs_own_joints_stand_in_for_a_t_pose_the_import_did_not_find(self):
        new = {'head_top': 1.0, 'bones': {'head': [[0, 0, 0.6], [0, 0, 1.0]]}}
        judge = lambda check, record, want: meshfit.rig_check(check, record, new, want, meshfit.H2H_BAND)
        self.assertEqual(judge('fail', None, None), 'pass')                          # a style that asks for no head size
        self.assertEqual(judge('fail', None, 0.45), 'pass')
        self.assertEqual(judge('fail', None, 0.2), 'fail')                           # a head far off the style's
        self.assertEqual(judge('fail', {'bones': {}}, None), 'fail')                 # the import measured it and said no: that stands
        self.assertEqual(judge('pass', {'bones': {}}, 0.2), 'pass')

    def test_joint_region_by_an_own_rigs_bones(self):
        W = np.array([[1.0, 0.0, 0.0], [0.5, 0.5, 0.0], [0.0, 0.6, 0.4], [0.0, 0.05, 0.95]])
        names = ['Root', 'Leg', 'Paw']
        self.assertEqual(meshfit.joint_region(W, 'Root', 'Leg', names=names).tolist(), [False, True, False, False])
        self.assertEqual(meshfit.joint_region(W, 'Leg', 'Paw', names=names).tolist(), [False, False, True, False])
        kit = np.zeros((2, len(meshfit.ZONES))); kit[0, [0, 1]] = 0.5                # the kit's bones by default
        self.assertEqual(meshfit.joint_region(kit, 'hips', 'spine').tolist(), [True, False])


if __name__ == '__main__':
    unittest.main()
