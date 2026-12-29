"""Offline tests of the name tag's place, kit/nametag.py's plain half: over the head all through a cut, whole in the picture, beside another
one's head, smaller when it has to be, and left out rather than cut.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_nametag.py [-v]
No Blender: the heads are made up here, from the figures there (_heads())."""
import math, os, sys, unittest
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import nametag as N

W, H, GAP = 0.4, 0.11, 0.025        # a tag of two lines, at its full size, and what it keeps clear


def head(x, top, wide=0.3, n=72, sway=0.0): return [(x - wide / 2 + d, x + wide / 2 + d, top + d / 2) for d in (sway * math.sin(i / 5) for i in range(n))]
def put(h, others=(), wide=W, ink=0.0, **k):
    """(how much of its size, where on every frame), or (None, why not)"""
    got, why = N.fits(h, others, wide, H, GAP, ink, **k); return (got, N.lay(h, others, wide, H, GAP, got, ink)) if got else (None, why)


class Place(unittest.TestCase):
    def whole(self, got, heads, wide=W, ink=0.0):
        k, at = got
        for (x, foot), (l, r, top) in zip(at, heads):
            self.assertGreaterEqual(x - k * wide / 2, N.EDGE - 1e-9); self.assertLessEqual(x + k * wide / 2, 1 - N.EDGE + 1e-9); self.assertGreaterEqual(foot - k * H, N.EDGE - 1e-9); self.assertLessEqual(foot, top - ink - k * GAP + 1e-9, 'clear of the head and its line on every frame')

    def test_over_the_head_and_whole(self):
        for x, top, sway in ((0.5, 0.3, 0.0), (0.5, 0.3, 0.03), (0.12, 0.4, 0.02), (0.9, 0.2, 0.0)):
            for ink in (0.0, 0.02): h = head(x, top, sway=sway); got = put(h, ink=ink); self.assertEqual(got[0], 1.0); self.whole(got, h, ink=ink)
        self.assertAlmostEqual(put(head(0.5, 0.3))[1][0][0], 0.5)

    def test_it_goes_softly(self):
        h = head(0.5, 0.3, sway=0.03); at = put(h)[1]; step = lambda v: max(abs(a - 2 * b + c) for a, b, c in zip(v, v[1:], v[2:])); mid = [(l + r) / 2 for l, r, _ in h]
        self.assertLess(step([x for x, _ in at]), step(mid)); self.assertGreater(max(x for x, _ in at) - min(x for x, _ in at), 0.03, 'but it goes along')

    def test_smaller_where_there_is_little_room_and_then_not_at_all(self):
        h = head(0.5, N.EDGE + 0.8 * (H + GAP)); got = put(h); self.assertAlmostEqual(got[0], 0.8); self.whole(got, h); self.assertLess(put(h, ink=0.01)[0], 0.8, 'the line takes some of it')
        low = head(0.5, N.EDGE + 0.9 * N.LEAST * (H + GAP)); self.assertIn('no room over', put(low)[1]); self.assertIsNotNone(put(low, least=N.LEAST / 1.4)[0], 'a large one can get as small as any other')
        dips = head(0.5, 0.3); dips[40] = (0.35, 0.65, 0.05); self.assertIsNone(put(dips)[0], 'one frame without room, and the cut has none')
        self.assertAlmostEqual(put(head(0.5, 0.4), wide=1.2)[0], (1 - 2 * N.EDGE) / 1.2); self.assertIn('too long', put(head(0.5, 0.4), wide=2.0)[1])

    def test_never_under_the_subtitles_nor_for_a_head_that_leaves(self):
        self.assertIn('subtitles', put(head(0.5, 0.7))[1]); self.assertIn('not in the picture', put(head(1.2, 0.3))[1])

    def test_two_keep_to_their_own_sides(self):
        a, b = head(0.25, 0.3), head(0.75, 0.42)
        for wide in (W, 0.6):
            A, B = put(a, [(b, True)], wide), put(b, [(a, True)], wide)
            for got, h in ((A, a), (B, b)): self.whole(got, h, wide)
            self.assertLess(max(x + A[0] * wide / 2 for x, _ in A[1]), min(x - B[0] * wide / 2 for x, _ in B[1]), 'two long names never lie over each other')
        A = put(a, [(b, False)], 0.7); self.assertLess(A[0], 1.0); self.assertLessEqual(max(x + A[0] * 0.35 for x, _ in A[1]), 0.6, 'nor one over the other\'s head')

    def test_a_raised_hand_passes_behind_it(self):
        at = [(0.5, 0.2)] * 48; far = [2.0] * 48; under, over, beside = (0.4, 0.5, 0.25, 0.4, 1.4), (0.4, 0.5, 0.12, 0.3, 1.5), (0.0, 0.2, 0.05, 0.3, 1.2)
        self.assertEqual(N.before(at, W, H, [[under, beside]] * 48, far), far, 'nothing comes across it: where the lens is sharp')
        arms = [[under]] * 48; arms[20] = [under, over]; arms[30] = [(0.45, 0.5, 0.15, 0.3, 3.0)]; got = N.before(at, W, H, arms, far); self.assertTrue(all(0 < d < 1.5 for d in got)); self.assertEqual(len(set(got)), 1, 'all through the cut, not only then')

    def test_a_wider_line_takes_more_room(self):
        tag = dict(size=1.0, second=''); self.assertAlmostEqual(N.tall(dict(tag, rim=3)) - N.tall(tag), 4 * N.RIM * N.SIZE)

    def test_a_pop_stays_in_the_picture(self):
        for x, foot, wide, high in ((0.5, 0.3, 0.9, 0.05), (0.12, 0.3, 0.2, 0.05), (0.9, 0.3, 0.17, 0.05), (0.5, 0.05, 0.3, 0.045)):
            k = N.held(1.2, x, foot, wide, high); self.assertLess(k, 1.2); self.assertGreaterEqual(k, 1.0); self.assertTrue(x - k * wide / 2 >= 0 and x + k * wide / 2 <= 1 and foot - k * high >= 0, (x, foot))
        self.assertEqual(N.held(1.2, 0.5, 0.3, 0.3, 0.05), 1.2)

    def test_a_turn_beside_a_cut_is_on_the_cut(self):
        at = lambda *ts: [(q['name'], q.get('t', 0.0)) for q in N.at_cuts([dict(who='A', name='???')] + [dict(who='A', name='n%d' % i, t=t) for i, t in enumerate(ts)], [0.0, 2.0, 5.0], 24)]
        self.assertEqual([at(t)[1][1] for t in (1.96, 2.1, 3.0, 4.96)], [2.0, 2.0, 3.0, 4.96], 'not at the end, where it would never show')

    def test_one_character_never_has_two_tags_at_once(self):
        """two that a cut brings to the same second: the last one said stays, from the first frame on"""
        cuts = [0.0, 2.0, 5.0]; q = lambda *ts: [dict(who='A', name='???'), dict(who='B', name='b')] + [dict(who='A', name='n%d' % i, t=t) for i, t in enumerate(ts)]
        for ts, names in (((0.2,), ['n0']), ((0.04,), ['n0']), ((1.9, 2.1), ['???', 'n1']), ((1.9, 3.0), ['???', 'n0', 'n1'])):
            left = [t for t in N.spans(N.at_cuts(q(*ts), cuts, 24)) if t[0]['who'] == 'A']; self.assertEqual([t['name'] for t, _, _ in left], names, ts)
            for i in range(120): self.assertEqual(sum(a <= i / 24 < b for _, a, b in left), 1, (ts, i))
        self.assertEqual([t['name'] for t in N.at_cuts(q(0.2), cuts, 24) if t['who'] == 'B'], ['b'])

    def test_a_tag_that_turns_over(self):
        q = [dict(who='A', name='???'), dict(who='B', name='b'), dict(who='A', name='Ann', t=4.0), dict(who='A', name='Anna', t=6.0)]; self.assertEqual([(t['name'], a, b) for t, a, b in N.spans(q)], [('???', 0.0, 4.0), ('b', 0.0, math.inf), ('Ann', 4.0, 6.0), ('Anna', 6.0, math.inf)])
        wide = [N.turned(f, 10, 40, True, True) for f in range(10, 41)]; self.assertLess(max(wide[0], wide[-1]), 0.4); big = [N.popped(f, 10, True) for f in range(10, 41)]; self.assertAlmostEqual(max(big), 1 + N.POP[0], 1); self.assertEqual((big[0], big[-1], N.popped(14, 10, False)), (1.0, 1.0, 1.0)); self.assertEqual(wide[N.FLIP:-N.FLIP], [1.0] * (31 - 2 * N.FLIP)); self.assertEqual([N.turned(f, 10, 40, False, False) for f in (10, 40)], [1.0, 1.0], 'a cut is no turn')

    def test_a_shot_leaves_room_for_it(self):
        for size in N.SIZES.values():
            for second in ('', 'group'):
                t = dict(second=second, size=size); got, why = N.fits(head(0.5, N.room(t, 0.01)), [], W, N.tall(t), N.clear(t), 0.01, N.LEAST / size); self.assertIsNone(why); self.assertGreaterEqual(got, N.ROOMY - 1e-6)
        self.assertGreater(N.room(dict(second='group', size=1.0)), N.room(dict(second='', size=1.0))); small, large = (N.room(dict(second='', size=q)) - N.EDGE for q in (1.0, 1.6)); self.assertAlmostEqual(large, 1.6 * small, 6, 'a larger one gets as much more')


if __name__ == '__main__':
    unittest.main()
