"""Tests of the numbers from a take's own scene file (take_check.py, measures.py), the parts that are plain Python: what is in a body and what is in
front of it, an arm turned about itself, who stands still and for how long, a body that slides, a jump, a mouth that isn't its cues', and how
a number says which frames are past its limit. What needs Blender was run on built scenes (README, The take's own numbers).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_take_check.py [-v]"""
import math, os, sys, unittest
from types import SimpleNamespace
from unittest import mock
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import measures as m, take_check as tc
from kit import beauty, faces


def box(lo, hi):
    """a closed box's triangles, their fronts outside"""
    c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
    return c[np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])]
CHEST = box((-0.2, -0.1, 1.0), (0.2, 0.1, 1.5))      # its front at y -0.1


def body(tri, quick=lambda p: None):
    """measures.solid() without Blender: the distance to the chest's front, side or end, whichever is nearest"""
    lo, hi = tri.min((0, 1)), tri.max((0, 1))
    def far(p): out = np.maximum(np.maximum(lo - p, p - hi), 0); return float(np.linalg.norm(out)) if out.any() else float(min((p - lo).min(), (hi - p).min()))
    return SimpleNamespace(tri=tri, far=far, holds=quick)


class Bodies(unittest.TestCase):
    HAND = np.array([[0.0, 0.0, 1.2], [0.02, -0.01, 1.22], [0.0, -0.03, 1.19]])
    def test_in_a_body_and_in_front_of_it(self):
        """the acceptance of J5: 5 cm in fails, 2 cm in front doesn't; also when the arm's hole is open, and through two shells"""
        deep = lambda y, tri=CHEST: m.depth(body(tri), self.HAND + [0, y, 0])
        self.assertAlmostEqual(deep(-0.05), 0.05); self.assertAlmostEqual(deep(-0.12), -0.02)      # the hand's deepest point is at y 0 of its own
        self.assertAlmostEqual(deep(-0.05, CHEST[2:]), 0.05); self.assertAlmostEqual(deep(-0.12, CHEST[2:]), -0.02)      # one side is open
        coat = np.concatenate([box((-0.2, -0.1, 1.0), (0.2, 0.1, 1.5)), box((-0.17, -0.07, 1.0), (0.17, 0.07, 1.5))]); self.assertAlmostEqual(deep(-0.05, coat), 0.05)
        lim = m.scaled(m.INSIDE, 1.0); self.assertAlmostEqual(lim, 0.02 / 1.7)
        N = tc.number('hand_depth', 'ANNA', 'hand-through-body', [(deep(y), f, None) for f, y in enumerate((-0.14, -0.12, -0.06, -0.05, -0.12), 1)], lim, 'm'); self.assertEqual((N['ok'], N['frame'], N['frames'], N['value']), (False, 4, [[3, 4]], 0.05))

    def test_a_rod_through_a_body(self):
        """its corners are outside on both sides: what lies between them counts"""
        rod = box((-0.01, -0.4, 1.2), (0.01, 0.4, 1.22)); v, tris = rod.reshape(-1, 3), np.arange(36).reshape(-1, 3)
        self.assertLess(m.depth(body(CHEST), v), 0); pts = m.skin(v, tris); self.assertTrue((pts == m.skin(v, tris)).all()); self.assertGreater(m.depth(body(CHEST), pts), 0.08); self.assertLess(m.depth(body(CHEST), pts + [0, 0.52, 0]), 0)

    def test_the_quick_answer_is_taken_where_there_is_one(self):
        asked = []; quick = lambda p: asked.append(tuple(p)) or None if p[1] < -0.06 else p[1] < 0.5
        self.assertAlmostEqual(m.depth(body(CHEST, quick), self.HAND + [0, -0.05, 0]), 0.05); self.assertEqual(asked, [])      # the deepest first, and no more than needed
        self.assertAlmostEqual(m.depth(body(CHEST, lambda p: False), self.HAND), -0.07)

    def test_an_arm_turned_about_its_own_length(self):
        axis = np.array([0.1, 0.05, -1.0]); axis /= np.linalg.norm(axis); turn = lambda deg, ax: np.array([math.cos(math.radians(deg) / 2), *(math.sin(math.radians(deg) / 2) * np.asarray(ax))])
        def times(a, b): w, v, x, u = a[0], a[1:], b[0], b[1:]; return np.array([w * x - v @ u, *(w * u + x * v + np.cross(v, u))])
        side = np.cross(axis, [1, 0, 0]); side /= np.linalg.norm(side)
        for deg in (0, 40, 66, -74): self.assertAlmostEqual(m.twist(turn(deg, axis), axis), deg); self.assertAlmostEqual(m.twist(times(turn(35, side), turn(deg, axis)), axis), deg)      # a swing is none
        self.assertAlmostEqual(m.twist(-turn(66, axis), axis), 66)

    def test_past_the_lens_and_past_the_other(self):
        way = lambda deg: (math.sin(math.radians(deg)), -math.cos(math.radians(deg)), 0.0); lens, other = way(0), way(70)
        self.assertAlmostEqual(m.off(way(35), lens), 35); self.assertLess(m.off(way(35), lens, [other]), 2); self.assertAlmostEqual(m.off(way(-35), lens, [other]), 35); self.assertAlmostEqual(m.off(way(95), lens, [other]), 25)


class Moving(unittest.TestCase):
    def test_a_number_and_its_frames(self):
        each = [(v, f, f'w{f}') for f, v in enumerate((1, 9, 1, 6, 7, 6, 1), 1)]
        N = tc.number('x', 'A', 'k', each, 5, ''); self.assertEqual((N['value'], N['frame'], N['frames'], N['ok'], N['note']), (9, 2, [[2, 2], [4, 6]], False, 'w2'))
        N = tc.number('x', 'A', 'k', each, 5, '', least=3); self.assertEqual((N['value'], N['frame'], N['frames'], N['ok']), (7, 5, [[4, 6]], False))       # one frame past it is none, and isn't the worst
        N = tc.number('x', 'A', 'k', each, 5, '', least=4); self.assertEqual((N['value'], N['frames'], N['ok']), (9, [], True))
        N = tc.number('x', 'A', 'k', [(0.2, 1, None), (0.05, 2, None)], 0.08, '', ok=lambda v, lim: v >= lim, worst=min); self.assertEqual((N['value'], N['frame'], N['ok']), (0.05, 2, False)); self.assertNotIn('note', N)
        self.assertEqual(tc.said(dict(name='hand_depth', who='ANNA', value=0.05, limit=0.0118, unit='m', ok=False, frame=81, frames=[[80, 83], [90, 90]], note='the left hand, in their own body')),
                         'hand_depth · ANNA · 0.05 m at frame 81 (limit 0.0118): past it in frames 80 to 83, 90 · the left hand, in their own body')

    def test_a_jump_and_a_cut(self):
        way = {f: np.array([0.01 * f + (0.2 if f >= 6 else 0) + (0.5 if f >= 11 else 0), 0, 0]) for f in range(1, 21) if f != 15}      # it jumps at 6; a cut at 11; out of the picture at 15
        got = {f: round(d, 3) for d, f in tc.jumps(way, [1, 11])}; self.assertEqual({f for f, d in got.items() if d > 0.055}, {5, 6}); self.assertFalse({10, 11, 14, 15, 16} & set(got))

    def still(self, n, moves=(), size=0.02): w = np.zeros((n, 1, 2)); w[list(moves), 0, 0] = size; return w
    def test_who_stands_still(self):
        ANNA, BEN = {'head': self.still(96), 'hands': np.full((96, 2, 2), np.nan)}, {'head': self.still(96, range(1, 96, 2))}; shots = [('1', 1, 40), ('2', 41, 96)]
        self.assertEqual([(s['first'], s['last'], s['end']) for s in tc.still_parts(shots, {'ANNA': ANNA}, 72)], [(1, 40, False), (41, 96, False)])                       # never over a cut
        self.assertEqual(tc.still_parts(shots, {'ANNA': ANNA, 'BEN': BEN}, 72), [])                                                                                     # somebody moves
        self.assertEqual(tc.talking_still(shots, ANNA, [(11, 60, 'as they say "x"')]), [(30, 11, 'as they say "x"'), (20, 41, 'as they say "x"')]); self.assertEqual(tc.talking_still(shots, BEN, [(11, 60, 'x')])[0][0], 1)      # …but not the one who speaks
        S = tc.still_parts([('1', 1, 96)], {'ANNA': {'head': self.still(96, range(80), 0.003) + np.linspace(0, 0.001, 96)[:, None, None], 'hands': self.still(96, range(10), 0.5)}}, 72)[0]; self.assertEqual((S['first'], S['last'], sorted(S['moved']['ANNA'])), (11, 96, ['hands', 'head']))      # a breath is no movement
        slow = {'head': np.stack([np.linspace(0, 0.05, 96), np.zeros(96)], 1)[:, None]}; self.assertEqual(tc.still_parts([('1', 1, 96)], {'A': slow}, 72), [])           # slowly all the way is
        self.assertTrue(tc.still_parts([('1', 1, 96)], {'A': {'head': self.still(96, range(1, 76, 2))}}, 72)[0]['end'])

    def test_a_body_that_slides(self):
        self.assertEqual([(a, b, round(d, 3)) for a, b, d in m.slides({f: 0.01 if 10 <= f < 16 else 0.0002 for f in range(2, 40)})], [(10, 15, 0.06)]); self.assertAlmostEqual(m.slides({f: 0.002 for f in range(2, 42)})[0][2], 0.08)      # slowly, all the way

    def test_a_mouth_that_is_not_its_cues(self):
        """named as the tools' fault: a redo would repeat it"""
        face = dict(mouth='texture', shapes={c: c.lower() for c in 'ABCDEFGHX'}); cues = dict(lines=[dict(id='V01', sound=[0.0, 1.0], method='rhubarb')], cues=[dict(start=0.0, end=0.5, value='D'), dict(start=0.5, end=1.0, value='A')])
        right = faces.play(face, cues, 24, 24, 2)[1]; self.assertEqual((right[0], right[-1]), ('d', 'a'))
        def ask(shown, J={}):
            missing = []
            with mock.patch('model.load', lambda p: dict(face=face)), mock.patch('model.version_file', lambda *a: 'x'), mock.patch('style.load', lambda *a, **k: dict(face=dict(min_hold_frames=2))), mock.patch.object(faces, 'spoken', lambda B, F: ({'ANNA': cues}, set())):
                return tc.mouth_numbers('/film', 'S1', '/film/generations/S1', dict(lines=[dict(who='ANNA', t=[0, 1])], beauty=dict(cast={'ANNA': dict(cid='C01', version=1)}, lipsync=dict(mode='visemes'))), J, {'ANNA': 1}, {'ANNA': shown}, 24, 24, missing), missing
        (N,), _ = ask(right); self.assertTrue(N['ok']); late = right[:1] * 2 + right[:-2]; self.assertTrue(ask(late)[0][0]['ok'])
        (N,), _ = ask(['x'] * 24); self.assertEqual((N['ok'], N['fault'], N['value'], N['frames']), (False, None, 24, [[1, 24]])); self.assertIn('a fault of the tools', N['note'])
        got, missing = ask(right, dict(cues_sha1={'gone.json': 'x'})); self.assertEqual(got, []); self.assertIn('gone.json was made again since', missing[0])       # another run's cues would call a right mouth wrong


if __name__ == '__main__': unittest.main()
