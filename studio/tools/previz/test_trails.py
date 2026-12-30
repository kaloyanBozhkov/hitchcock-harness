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


def turns(chain, carry, rel, felt=None, seed='s'):
    carry = np.array(carry); felt = felt if isinstance(felt, list) else [felt or {}] * len(carry); return trails.simulate(chain, carry, HEAD, rel, felt, seed, FPS)


def run(chain, carry, rel, felt=None, seed='s'): return tips(turns(chain, carry, rel, felt, seed), carry, rel)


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
        self.assertLess(late[26:31].min(), -0.1, 'it stays behind as he starts'); self.assertGreater(late[32:44].max(), 0.1, 'and swings on as he stops'); self.assertLess(np.abs(late[80:]).max(), 0.01); np.testing.assert_allclose(late[:12], 0, atol=1e-9)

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
        way = {m: run(EAR, [matrix()] * 60, LUG, {m: 1.0} if m else None)[0][30:, -1].mean(0) for m in (None, 'happy', 'sad', 'cry', 'angry', 'surprised')}
        self.assertLess(way['cry'][2], way['sad'][2]); self.assertLess(way['sad'][2], way[None][2] - 0.3); self.assertGreater(way['happy'][2], way[None][2]); self.assertGreater(way['angry'][1], way[None][1] + 0.3, 'back'); self.assertGreater(way['surprised'][2], way[None][2], 'up'); self.assertGreater(way['sad'][0], way[None][0], 'outward')
        right = [(np.diag([-1.0, 1, 1, 1]) @ m @ np.diag([-1.0, 1, 1, 1]), l) for m, l in LUG]; self.assertLess(run(dict(EAR, side=-1), [matrix()] * 60, right, {'sad': 1.0})[0][30:, -1, 0].mean(), -way[None][0], 'the right one to the right')

    def test_loose_hair_swings_and_feels_nothing(self):
        hang = [(matrix(trails.about([1, 0, 0], -math.pi / 2), (0.1, 0, 0.1)), 0.1), LUG[1]]; hair = dict(kind='hair', bones=['a', 'b'], side=1); still = run(hair, [matrix()] * 96, hang)[1][:, -1]
        np.testing.assert_allclose(run(hair, [matrix()] * 96, hang, {'cry': 1.0})[1][:, -1], still); self.assertGreater(np.ptp(still[:, 0]), 0.002, 'a little, from side to side')
        nod = [matrix(trails.about([1, 0, 0], 0.3 * math.sin(f / 5))) for f in range(96)]; t = turns(hair, nod, hang); self.assertLess(max(trails.fastest(t[f:f + 2]) for f in range(95)), 7.0)

    def test_ears_that_hang_already_stay_down(self):
        hang = [(matrix(trails.about([1, 0, 0], math.pi)) @ LUG[0][0], LUG[0][1])] + LUG[1:]; way = {m: run(EAR, [matrix()] * 60, hang, {m: 1.0} if m else None)[0][30:, -1].mean(0) for m in (None, 'sad', 'cry')}
        self.assertLess(way[None][2], -0.6); [self.assertLess(np.degrees(trails.angle(way[None], way[m])), 4, m) for m in ('sad', 'cry')]

    def test_as_strong_as_it_is_felt(self):
        z = [run(EAR, [matrix()] * 60, LUG, {'sad': v})[0][30:, -1, 2].mean() for v in (0.0, 0.5, 1.0)]; self.assertGreater(z[0] - z[1], 0.1); self.assertGreater(z[1] - z[2], 0.1)

    def test_a_tail_wags_and_hangs(self):
        x = lambda m: np.ptp(run(TAIL, [matrix()] * 72, CHAIN, {m: 1.0} if m else None)[1][24:, -1, 0]); self.assertGreater(x('laugh'), x('happy')); self.assertGreater(x('happy'), 2 * x(None)); self.assertLess(x('sad'), x(None)); self.assertLess(x('surprised'), x(None), 'held still')
        self.assertLess(run(TAIL, [matrix()] * 72, CHAIN, {'sad': 1.0})[1][24:, -1, 2].max(), -0.05)


class Smooth(unittest.TestCase):
    """what a bone turns against the one it hangs on from one frame to the next: no jump, whatever the body does"""
    MOST, SUDDEN = 7.0, 3.0           # degrees a frame; how much faster than the frame before

    def smooth(self, name, carry, felt=None):
        for chain, rel in ((dict(TAIL, rest=[[-40, -10], [-30, 0], [0, 15], [0, 20]]), CHAIN), (EAR, LUG)):
            t = turns(chain, carry, rel, felt); each = [trails.fastest(t[f:f + 2]) for f in range(len(t) - 1)]; self.assertLess(max(each), self.MOST, (name, chain['kind'])); self.assertLess(np.abs(np.diff(each)).max(), self.SUDDEN, (name, chain['kind']))

    def test_an_ear_about_as_low_as_a_sad_one_does_not_twitch(self):
        for low in range(20, 46, 5):                                            # degrees under level: out to the side and a little forward, a cow's
            a, l = math.radians(40), math.radians(-low); way = np.array([math.cos(a) * math.cos(l), -math.sin(a) * math.cos(l), math.sin(l)]); ear = [(matrix(trails.between(np.array([0, 1.0, 0]), way) @ np.eye(3), (0.1, 0, 0.1)), 0.1), LUG[1]]
            t = turns(EAR, [matrix()] * 240, ear, {'sad': 1.0}); self.assertLess(max(trails.fastest(t[f:f + 2]) for f in range(len(t) - 1)), 3.0, low)

    def test_a_tail_of_one_bone(self):
        t = turns(dict(TAIL, bones=['a']), [matrix()] * 120, CHAIN[:1], {'laugh': 1.0}); each = [trails.fastest(t[f:f + 2]) for f in range(len(t) - 1)]; self.assertLess(max(each), self.MOST); self.assertGreater(max(each), 1.5, 'it still wags')

    def test_standing(self): self.smooth('standing', [matrix()] * 240)

    def test_talking(self):
        R = np.random.default_rng(3); nod = sum(a * np.sin(np.arange(200) / FPS * 2 * math.pi * f + p) for a, f, p in zip((6, 4, 3), (0.6, 1.3, 2.4), R.uniform(0, 6, 3))); self.smooth('talking', [matrix(trails.about([1, 0, 0], math.radians(x)) @ trails.about([0, 0, 1], math.radians(1.5 * x))) for x in nod])

    def test_walking(self):
        for speed, steps in ((0.16, 1.6), (0.57, 3.2)):                     # m and steps in a second: the hips go up and down with every step, and turn from side to side
            step = lambda f: 2 * math.pi * steps * f / FPS; self.smooth('walking %g m/s' % speed, [matrix(trails.about([0, 0, 1], 0.12 * math.sin(step(f) / 2)), (0, -speed * f / FPS, 0.02 * abs(math.sin(step(f) / 2)))) for f in range(200)])

    def test_turning_round_and_feeling(self):
        self.smooth('turning', [matrix(trails.about([0, 0, 1], math.radians(90) * min(1, max(0, (f - 24) / 12)))) for f in range(96)]); self.smooth('moods', [matrix()] * 200, [{'sad': 1.0} if f // 50 % 2 else {'laugh': 1.0} for f in range(200)])


class Room(unittest.TestCase):
    def test_only_as_far_as_there_is_room_and_never_at_once(self):
        def deep(f, share): return share - 0.4 if 40 <= f < 80 else -1.0
        got = trails.room(deep, 120, [0], FPS); self.assertLessEqual(got[40:80].max(), 0.4); self.assertGreater(got[45:75].min(), 0.35); np.testing.assert_allclose([got[0], got[119]], 1); self.assertLess(np.abs(np.diff(got)).max(), 0.12)
        np.testing.assert_allclose(trails.room(lambda f, share: 0.1 - 0.05 * share, 9, [0], FPS), 1, err_msg='what is there without any bend is no reason')

    def test_a_share_of_a_turn(self):
        t = trails.about([1, 2, 3], 1.2); np.testing.assert_allclose(trails.part_of(t, 0.25), trails.about([1, 2, 3], 0.3), atol=1e-9); np.testing.assert_allclose(trails.part_of(t, 0), np.eye(3), atol=1e-9); np.testing.assert_array_equal(trails.part_of(t, 1), t); np.testing.assert_allclose(trails.part_of(np.diag([1.0, -1, -1]), 0.5), trails.about([1, 0, 0], math.pi / 2), atol=1e-9)

    def test_over_the_floor(self):
        down = [(matrix(trails.about([1, 0, 0], -math.pi / 2)), 0.1)] + CHAIN[1:]; M = matrix(at=(0, 0, 0.12)); held = trails.over_floor([np.eye(3)] * 4, M, down, [0.03] * 4); _, end = tips(held[None], [M], down); self.assertGreater(end[0, :, 2].min(), 0.03 - 1e-6)
        high = matrix(at=(0, 0, 2)); np.testing.assert_allclose(trails.over_floor([np.eye(3)] * 4, high, down, [0.03] * 4), [np.eye(3)] * 4)

    def test_the_outermost_points_stand_for_the_skin(self):
        p = np.random.default_rng(1).normal(size=(500, 3)); got = trails.spread(p, 20); self.assertEqual(len(got), 20); self.assertGreater(np.ptp(got[:, 2]), 0.9 * np.ptp(p[:, 2])); self.assertEqual(len(trails.spread(p[:5], 20)), 5)


if __name__ == '__main__': unittest.main()
