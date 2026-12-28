"""Offline tests of the ears and tails that move along (kit/trails.py): held as asked, a little late and still again, never far off
however fast it goes, led by what is felt, out of the body, and the same every time.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_trails.py [-v]"""
import math, os, sys, unittest

import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import moods, trails

FPS, HEAD = 24, np.eye(3)
TAIL = dict(kind='tail', bones=['a', 'b', 'c', 'd'], side=0)
EAR = dict(kind='ear', bones=['a', 'b'], side=1)


def matrix(turn=HEAD, at=(0, 0, 0)):
    M = np.eye(4); M[:3, :3] = turn; M[:3, 3] = at; return M


BACK = np.array([[1.0, 0, 0], [0, 1, 0], [0, 0, 1]])                             # a bone's own way is its y: behind him
UP = trails.about([1, 0, 0], math.pi / 2)                                        # and up
CHAIN = [(matrix(BACK, (0, 0.1, 0)), 0.1)] + [(matrix(at=(0, 0.1, 0)), 0.1)] * 3
LUG = [(matrix(trails.about([0, 1, 0], 0.5) @ UP, (0.1, 0, 0.1)), 0.1), (matrix(at=(0, 0.1, 0)), 0.1)]      # outward to his left, and up


def tips(turns, carry, rel):
    """where each bone of a chain points and ends in the world, (frames, bones, 3) twice"""
    way, end = np.zeros((*turns.shape[:2], 3)), np.zeros((*turns.shape[:2], 3))
    for f, M in enumerate(carry):
        for i, (m, l) in enumerate(rel): M = M @ m; M[:3, :3] = M[:3, :3] @ turns[f, i]; way[f, i] = M[:3, 1]; end[f, i] = M[:3, 3] + l * M[:3, 1]
    return way, end


def run(chain, carry, rel, felt=None, seed='s', touch=None):
    carry = np.array(carry); felt = felt if isinstance(felt, list) else [felt or {}] * len(carry); return tips(trails.simulate(chain, carry, HEAD, rel, felt, seed, FPS, touch), carry, rel)


def degrees(a, b): return np.degrees(np.arccos(np.clip((a * b).sum(-1), -1, 1)))


class Still(unittest.TestCase):
    def test_a_body_at_rest_has_only_its_sway(self):
        way, _ = run(TAIL, [matrix()] * 96, CHAIN); off = degrees(way, np.array([0, 1.0, 0])); self.assertLess(off.max(), trails.KINDS['tail']['sway'][0] + 1); self.assertGreater(off.max(), 2)
        self.assertLess(np.abs(np.diff(way, axis=0)).max(), 0.03, 'smoothly')

    def test_held_to_a_side_and_up(self):
        way, end = run(dict(TAIL, rest=[[-40, 0], [-30, 0], [0, 20], [0, 20]]), [matrix()] * 48, CHAIN); self.assertLess(end[:, -1, 0].max(), -0.15, 'to his right'); self.assertGreater(end[:, -1, 2].min(), 0.02, 'its end up')
        way, end = run(dict(TAIL, rest=[[40, 0], [30, 0], [0, 0], [0, 0]]), [matrix()] * 48, CHAIN); self.assertGreater(end[:, -1, 0].min(), 0.15, 'to his left')

    def test_the_same_scene_gives_the_same_keys(self):
        a, b, c = (run(EAR, [matrix()] * 300, LUG, seed=s)[0] for s in ('S1 BAKER ear.L', 'S1 BAKER ear.L', 'S2 BAKER ear.L')); np.testing.assert_array_equal(a, b); self.assertGreater(np.abs(a - c).max(), 1e-3)


class Moving(unittest.TestCase):
    def test_it_comes_late_and_is_still_again(self):
        x = lambda f: 1.2 * moods.smooth((f - 24) / 12); carry = [matrix(at=(x(f), 0, 0)) for f in range(120)]; quiet = [matrix()] * 120
        way, still = run(TAIL, carry, CHAIN)[0], run(TAIL, quiet, CHAIN)[0]; late = way[:, -1, 0] - still[:, -1, 0]
        self.assertLess(late[26:31].min(), -0.1, 'it stays behind as he starts'); self.assertGreater(late[32:44].max(), 0.1, 'and swings on as he stops'); self.assertLess(np.abs(late[80:]).max(), 0.01); np.testing.assert_allclose(late[:24], 0, atol=1e-9)

    def test_a_fast_turn_of_the_head_is_no_whip(self):
        a = lambda f: math.radians(90) * (1 if f % 8 < 4 else -1) * (f > 10); carry = [matrix(trails.about([0, 0, 1], a(f))) for f in range(72)]
        way = run(EAR, carry, LUG)[0]; held = np.array([[(M @ LUG[0][0])[:3, 1], (M @ LUG[0][0] @ LUG[1][0])[:3, 1]] for M in carry]); off = degrees(way, held); k = trails.KINDS['ear']
        self.assertLess(off[:, 0].max(), k['most'] + k['sway'][0] + k['twitch'], 'the first bone'); self.assertLess(off[:, 1].max(), 2 * (k['most'] + k['sway'][0] + k['twitch']))

    def test_a_new_place_is_no_movement(self):
        carry = [matrix(at=(0 if f < 24 else 3, 0, 0)) for f in range(48)]; way, still = run(TAIL, carry, CHAIN)[0], run(TAIL, [matrix()] * 48, CHAIN)[0]
        self.assertLess(degrees(way, still).max(), 3)

    def test_as_large_as_it_stands_there(self):
        big = lambda k, x: matrix(HEAD * k, (k * x, 0, 0)); x = lambda f: 0.4 * math.sin(f / 5)
        a, b = (run(TAIL, [big(k, x(f)) for f in range(60)], CHAIN)[0] for k in (1.0, 2.5)); np.testing.assert_allclose(a, b / np.linalg.norm(b, axis=-1, keepdims=True), atol=1e-6)


class Felt(unittest.TestCase):
    def test_every_mood_moves_every_kind(self):
        for kind in trails.KINDS: self.assertEqual(set(trails.FELT[kind]), set(moods.MOODS), kind)

    def test_ears(self):
        way = {m: run(EAR, [matrix()] * 60, LUG, {m: 1.0} if m else None)[0][30:, -1].mean(0) for m in (None, 'happy', 'sad', 'cry', 'angry')}
        self.assertLess(way['cry'][2], way['sad'][2]); self.assertLess(way['sad'][2], way[None][2] - 0.3); self.assertGreater(way['happy'][2], way[None][2]); self.assertGreater(way['angry'][1], way[None][1] + 0.3, 'back'); self.assertGreater(way['sad'][0], way[None][0], 'outward')
        right = [(np.diag([-1.0, 1, 1, 1]) @ m @ np.diag([-1.0, 1, 1, 1]), l) for m, l in LUG]; self.assertLess(run(dict(EAR, side=-1), [matrix()] * 60, right, {'sad': 1.0})[0][30:, -1, 0].mean(), -way[None][0], 'the right one to the right')

    def test_as_strong_as_it_is_felt(self):
        z = [run(EAR, [matrix()] * 60, LUG, {'sad': v})[0][30:, -1, 2].mean() for v in (0.0, 0.5, 1.0)]; self.assertGreater(z[0] - z[1], 0.1); self.assertGreater(z[1] - z[2], 0.1)

    def test_a_tail_wags_and_hangs(self):
        x = lambda m: np.ptp(run(TAIL, [matrix()] * 72, CHAIN, {m: 1.0} if m else None)[1][24:, -1, 0]); self.assertGreater(x('laugh'), x('happy')); self.assertGreater(x('happy'), 2 * x(None)); self.assertLess(x('sad'), x(None))
        self.assertLess(run(TAIL, [matrix()] * 72, CHAIN, {'sad': 1.0})[1][24:, -1, 2].max(), -0.05)


class Body(unittest.TestCase):
    def test_it_is_turned_out_of_what_it_meets(self):
        wall = 0.05                                                                          # all that is left of it (x over it) is body
        def touch(i, M, f):
            end = M[:3, 3] + 0.1 * M[:3, 1]; deep = end[0] - wall; return (np.array([-1.0, 0, 0]), deep, end - M[:3, 3]) if deep > 1e-5 else None
        to = dict(TAIL, rest=[[40, 0], [20, 0], [0, 0], [0, 0]]); free, held = (run(to, [matrix()] * 48, CHAIN, touch=t)[1][..., 0].max() for t in (None, touch)); self.assertGreater(free, 0.2); self.assertLess(held, wall + 0.004)


    def test_what_points_straight_into_the_floor_folds(self):
        def touch(i, M, f):
            end = M[:3, 3] + 0.1 * M[:3, 1]; return (np.array([0, 0, 1.0]), -end[2], end - M[:3, 3]) if end[2] < -1e-5 else None
        down = [(matrix(trails.about([1, 0, 0], -math.pi / 2)), 0.1)] + CHAIN[1:]; at = [matrix(at=(0, 0, 0.12))] * 48; free, held = (run(TAIL, at, down, touch=t)[1][..., 2].min() for t in (None, touch)); self.assertLess(free, -0.2); self.assertGreater(held, -0.01)

    def test_no_room_for_the_curl(self):
        def low(f, share): return share - 0.4 if 40 <= f < 80 else -1.0
        low.frames = 120; got = trails.room(low, FPS); np.testing.assert_allclose(got[40:80], 0.25, atol=1e-9); np.testing.assert_allclose([got[0], got[119]], 1); self.assertLess(np.abs(np.diff(got)).max(), 0.1); low.frames = 30; self.assertIsNone(trails.room(low, FPS), 'room all along')
        def flat(f, share): return 1.1 - share
        flat.frames = 5; self.assertIsNone(trails.room(flat, FPS), 'on his back it is best held to the side, though under the floor')
        rest = dict(TAIL, rest=[[-40, 0]] * 4); a, b = (tips(trails.simulate(rest, np.array([matrix()] * 48), HEAD, CHAIN, [{}] * 48, 's', FPS, None, c), [matrix()] * 48, CHAIN)[1] for c in (np.zeros(48), None)); self.assertGreater(a[:, -1, 1].min(), 0.35, 'straight behind'); self.assertLess(b[:, -1, 1].max(), 0.3)

    def test_the_outermost_points_stand_for_the_skin(self):
        p = np.random.default_rng(1).normal(size=(500, 3)); got = trails.spread(p, 20); self.assertEqual(len(got), 20); self.assertGreater(np.ptp(got[:, 2]), 0.9 * np.ptp(p[:, 2])); self.assertEqual(len(trails.spread(p[:5], 20)), 5)


if __name__ == '__main__': unittest.main()
