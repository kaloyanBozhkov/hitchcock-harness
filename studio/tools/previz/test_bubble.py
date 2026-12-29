"""Offline tests of the thought bubble's place and timing, kit/bubble.py's plain half: over the head and off every face, inside the safe part of the
picture, several together in one cut, and left out rather than cut.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_bubble.py [-v]
No Blender: the heads are made up here."""
import math, os, sys, unittest
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import bubble as B

SHORT = 9 / 16                      # an upright picture's width, of its height


def head(x, top, wide=0.24, n=48, sway=0.0): return [(x - wide / 2 + d, x + wide / 2 + d, top + d / 2) for d in (sway * math.sin(i / 5) for i in range(n))]
def want(who, size=1.0, lean=None): return dict(who=who, size=size, wide=size * B.WIDE, high=size * B.WIDE * B.HIGH * SHORT, gap=size * B.WIDE * B.GAP * SHORT, lean=lean)
def laid(w, heads, got): k = got[0]; return [B.boxes(*p, k * w['wide'], k * w['high']) for p in B.lay(heads[w['who']], w['wide'], w['high'], w['gap'], *got)]


class Place(unittest.TestCase):
    def sound(self, wants, heads, got):
        """every bubble that has a place: in the safe part, off all heads, and nothing of one over another"""
        all_ = {w['who']: laid(w, heads, got[w['who']]) for w in wants if w['who'] in got}
        for who, frames in all_.items():
            for i, (cloud, *dots) in enumerate(frames):
                self.assertTrue(cloud[0] >= B.SAFE[1] - 0.01 and cloud[1] <= 1 - B.SAFE[1] + 0.01 and cloud[2] >= B.SAFE[0] - 0.01, (who, i, cloud))
                self.assertLess(cloud[3], heads[who][i][2], 'over its own head')
                for other, h in heads.items():
                    if other != who: self.assertFalse(any(B.crossed(b, (h[i][0] + 0.01, h[i][1] - 0.01, h[i][2] + 0.01, 9)) for b in (cloud, *dots)), (who, 'over the head of', other))
                for other, f in all_.items():
                    if other != who: self.assertFalse(any(B.crossed(a, b) for a in (cloud, *dots) for b in f[i] if min(a[1] - b[0], b[1] - a[0], a[3] - b[2], b[3] - a[2]) > 0.01), (who, other))

    def test_one_alone_has_its_full_size(self):
        for x, top, sway in ((0.5, 0.45, 0.0), (0.4, 0.5, 0.02), (0.6, 0.42, 0.0)):
            heads = {'A': head(x, top, sway=sway)}; w = [want('A')]; got, no = B.fits(w, heads); self.assertEqual((got['A'][0], no), (1.0, {})); self.sound(w, heads, got)

    def test_it_leans_to_the_middle_or_where_it_is_told(self):
        side = lambda x, lean=None: math.copysign(1, B.fits([want('A', lean=lean)], {'A': head(x, 0.5)})[0]['A'][1])
        self.assertEqual((side(0.35), side(0.65), side(0.5), side(0.5, -1), side(0.45, 1)), (1, -1, 1, -1, 1))

    def test_smaller_with_little_room_and_then_not_at_all(self):
        tall = lambda k: B.SAFE[0] + k * B.WIDE * SHORT * (B.HIGH + B.GAP); at = lambda top: B.fits([want('A')], {'A': head(0.5, top)})
        self.assertAlmostEqual(at(tall(0.8) + 1e-6)[0]['A'][0], 0.8); self.assertEqual(at(tall(0.9 * B.LEAST)), ({}, {'A': 'no room over its head'}))
        self.assertIn('not in the picture', B.fits([want('A')], {'A': head(1.2, 0.5)})[1]['A']); self.assertIn('safe part', B.fits([want('A')], {'A': head(0.5, 0.9)})[1]['A'])

    def test_never_over_a_neighbours_face(self):
        heads = {'A': head(0.3, 0.5), 'B': head(0.62, 0.36)}; w = [want('A')]; got, _ = B.fits(w, heads); self.sound(w, heads, got)

    def test_four_on_a_sofa_all_have_one_of_the_same_size(self):
        heads = {n: head(x, top) for n, x, top in (('A', 0.13, 0.476), ('B', 0.375, 0.41), ('C', 0.64, 0.485), ('D', 0.86, 0.476))}; w = [want(n) for n in heads]
        got, no = B.fits(w, heads); self.assertEqual(no, {}); self.assertEqual(len({g[0] for g in got.values()}), 1); self.sound(w, heads, got)

    def test_where_all_can_not_one_goes_and_the_rest_stay(self):
        heads = {'A': head(0.3, 0.5), 'B': head(0.7, 0.5), 'C': head(0.5, 0.15)}; w = [want(n) for n in heads]; got, no = B.fits(w, heads); self.assertEqual((set(got), set(no)), ({'A', 'B'}, {'C'})); self.sound(w, heads, got)


class Look(unittest.TestCase):
    def test_the_dots_lead_from_the_head_to_the_bubble(self):
        (_, y1, d1), (_, y2, d2) = B.dots(0.6, 0.2, 0.5, 0.5, 0.4, 0.2); self.assertTrue(0.2 < y2 < y1 < 0.5 and d1 < d2, 'the small one by the head')

    def test_the_outline_is_one_wide_and_goes_round_its_middle(self):
        ring = B.cloud(); xs, ys = zip(*ring); self.assertAlmostEqual(max(xs) - min(xs), 1.0, 1); self.assertAlmostEqual(max(ys) - min(ys), B.HIGH, 1); self.assertGreater(min(math.hypot(*p) for p in ring), 0.3)
        self.assertTrue(all(math.hypot(*b) > math.hypot(*a) for a, b in zip(ring, B.cloud(0.02))), 'the line shows all the way round')
        w, h = B.HELD; self.assertTrue(all(abs(x) * 2 > 0.8 * w or abs(y) * 2 > 0.8 * h for x, y in ring), 'what it holds is inside')

    def test_it_springs_up_and_goes(self):
        up = [B.sprung(f, 10) for f in range(8, 24)]; self.assertEqual((up[0], up[-1]), (0.0, 1.0)); self.assertGreater(max(up), 1.03); self.assertLess(max(up), 1.4)
        self.assertEqual(B.burst(5, 20), 1.0); self.assertGreater(B.burst(20, 20), 1.1)


if __name__ == '__main__':
    unittest.main()
