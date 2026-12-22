"""Offline tests of meshfit.py, the numpy core of import_model.py: box figures built with numpy (a T-pose in blocky and
chibi proportions, blocky with the style's 0.25 head, and a head box wider than the body; lying, sideways and
back-to-front; a symmetric blob; arms down), measured as Blender would hand them over: which way is up and which way
they face, the landmarks and the head base against the joints they were built with, the arm line's angle, and an
arms-down figure refused.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_meshfit.py [-v]
No Blender, no files: numpy only."""
import math, os, sys, unittest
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
    verts, tris, k = [], [], 0
    for v, t in parts:
        verts.append(v); tris.append(t + k); k += len(v)
    return np.vstack(verts), np.vstack(tris)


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


class Landmarks(unittest.TestCase):
    def test_joints_within_a_centimetre(self):
        for name, f in (('blocky', BLOCKY), ('blocky 0.25', BLOCKY25), ('chibi', CHIBI), ('wide head', WIDE)):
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


if __name__ == '__main__':
    unittest.main()
