"""Offline tests of the name tag's place, kit/nametag.py's plain half: over the head all through a cut, whole in the picture, beside another
one's head, smaller when it has to be, and left out rather than cut.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_nametag.py [-v]
No Blender: the heads are made up here, from the figures there (_heads())."""
import math, os, sys, unittest
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import nametag as N

W, H = 0.4, 0.11        # a tag of two lines, at its full size


def head(x, top, wide=0.3, n=72, sway=0.0): return [(x - wide / 2 + d, x + wide / 2 + d, top + d / 2) for d in (sway * math.sin(i / 5) for i in range(n))]


class Place(unittest.TestCase):
    def whole(self, got, heads, wide=W, high=H):
        k, at = got
        for (x, foot), (l, r, top) in zip(at, heads):
            self.assertGreaterEqual(x - k * wide / 2, N.EDGE - 1e-9); self.assertLessEqual(x + k * wide / 2, 1 - N.EDGE + 1e-9); self.assertGreaterEqual(foot - k * high, N.EDGE - 1e-9); self.assertLess(foot, top, 'over the head on every frame')

    def test_over_the_head_and_whole(self):
        for x, top, sway in ((0.5, 0.3, 0.0), (0.5, 0.3, 0.03), (0.12, 0.4, 0.02), (0.9, 0.17, 0.0)):
            h = head(x, top, sway=sway); got, why = N.lay(h, [], W, H); self.assertIsNone(why); self.assertEqual(got[0], 1.0); self.whole(got, h)
        self.assertAlmostEqual(N.lay(head(0.5, 0.3), [], W, H)[0][1][0][0], 0.5)

    def test_it_goes_softly(self):
        h = head(0.5, 0.3, sway=0.03); at = N.lay(h, [], W, H)[0][1]; step = lambda v: max(abs(a - 2 * b + c) for a, b, c in zip(v, v[1:], v[2:])); mid = [(l + r) / 2 for l, r, _ in h]
        self.assertLess(step([x for x, _ in at]), step(mid)); self.assertGreater(max(x for x, _ in at) - min(x for x, _ in at), 0.03, 'but it goes along')

    def test_smaller_where_there_is_little_room_and_then_not_at_all(self):
        h = head(0.5, N.EDGE + N.GAP + 0.8 * H); got, _ = N.lay(h, [], W, H); self.assertAlmostEqual(got[0], 0.8); self.whole(got, h)
        got, why = N.lay(head(0.5, N.EDGE + N.GAP + 0.9 * N.LEAST * H), [], W, H); self.assertIsNone(got); self.assertIn('no room over', why)
        dips = head(0.5, 0.3); dips[40] = (0.35, 0.65, 0.05); self.assertIsNone(N.lay(dips, [], W, H)[0], 'one frame without room, and the cut has none')
        self.assertAlmostEqual(N.lay(head(0.5, 0.4), [], 1.2, H)[0][0], (1 - 2 * N.EDGE) / 1.2); self.assertIn('too long', N.lay(head(0.5, 0.4), [], 2.0, H)[1])

    def test_never_under_the_subtitles_nor_for_a_head_that_leaves(self):
        self.assertIn('subtitles', N.lay(head(0.5, 0.7), [], W, H)[1]); self.assertIn('not in the picture', N.lay(head(1.2, 0.3), [], W, H)[1])

    def test_two_keep_to_their_own_sides(self):
        a, b = head(0.25, 0.3), head(0.75, 0.42); A, B = N.lay(a, [b], W, H)[0], N.lay(b, [a], W, H)[0]
        for got, h in ((A, a), (B, b)): self.whole(got, h)
        long = 0.7; A, B = N.lay(a, [b], long, H)[0], N.lay(b, [a], long, H)[0]; self.assertLess(A[0], 1.0); self.assertLess(B[0], 1.0)
        self.assertLessEqual(max(x + A[0] * long / 2 for x, _ in A[1]), 0.6); self.assertGreaterEqual(min(x - B[0] * long / 2 for x, _ in B[1]), 0.4, 'not over the other head')

    def test_a_raised_hand_passes_behind_it(self):
        at = [(0.5, 0.2)] * 48; far = [2.0] * 48; under, over, beside = (0.4, 0.5, 0.25, 0.4, 1.4), (0.4, 0.5, 0.12, 0.3, 1.5), (0.0, 0.2, 0.05, 0.3, 1.2)
        self.assertEqual(N.before(at, W, H, [[under, beside]] * 48, far), far, 'nothing comes across it: where the lens is sharp')
        arms = [[under]] * 48; arms[20] = [under, over]; arms[30] = [(0.45, 0.5, 0.15, 0.3, 3.0)]; got = N.before(at, W, H, arms, far); self.assertTrue(all(0 < d < 1.5 for d in got)); self.assertEqual(len(set(got)), 1, 'all through the cut, not only then')

    def test_a_shot_leaves_room_for_it(self):
        for second in ('', 'group'):
            r = N.room(dict(second=second)); high = N.SIZE * (0.85 + 2 * N.RIM + (N.LINE + 0.2 if second else 0.25)); got, _ = N.lay(head(0.5, r), [], W, high); self.assertGreaterEqual(got[0], N.ROOMY - 1e-6)
        self.assertGreater(N.room(dict(second='group')), N.room(dict(second='')))


if __name__ == '__main__':
    unittest.main()
