"""Offline tests of a movement played on a body, kit/movements.py's plain half: a track goes through its moments and never past them;
on the mannequin and the two test bakers (fixtures/talking/: a big round head on short arms, a cube one) the shipped movements begin and
end where the person was, never jump, keep their hands out of the head and the body, and are the same on the other side; a cube arm stays
straight; a loop fills the time; a smaller one goes less far; a part is let go of; what play() can't do yet is named.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_movements.py [-v]
No Blender: over a talk, a walk and a seat on real meshes it is measured by tools/blender/take_check.py."""
import math, os, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kit import body, movements as V, talk as K
from test_talk import BODIES
FPS = 24
FILES = V.files(); SHIPPED = {n: FILES.read(os.path.join(FILES.SHIPPED, n, n + '.json'))[0] for n in sorted(os.listdir(FILES.SHIPPED))}
PLAYS = {n: d for n, d in SHIPPED.items() if not V.missing(d)}


def rest(P):
    x = {'L': 1, 'R': -1}; at = {s: (body.hand(P, 'side', k, body.HANDS['side'](k)[0]), body.elbow(P, 'side', k, body.HANDS['side'](k)[1])) for s, k in x.items()}
    return lambda s, t: at[s]


def hands(P, S, s, t0, t1):
    """each frame's (tip, pole, wrist, its turn, w) of hand s"""
    moved = {}; under = rest(P); return [V.hand(S, s, t0 + i / FPS, under, moved) for i in range(round((t1 - t0) * FPS) + 1)]


class Tracks(unittest.TestCase):
    def test_through_its_values_and_never_past_them(self):
        ts, vs = [0.0, 0.3, 0.5, 1.0, 1.4], [0.0, 1.0, 1.2, 0.2, 0.2]; ms = V.slopes(ts, vs); at = lambda t: V.through(ts, vs, ms, t)
        for t, v in zip(ts, vs): self.assertAlmostEqual(at(t), v)
        self.assertGreater(ms[1], 0, 'it does not stop at each moment on its way'); self.assertEqual((ms[0], ms[2], ms[-1]), (0, 0, 0))
        way = [at(i / 100) for i in range(-10, 160)]; self.assertLessEqual(max(way), 1.2 + 1e-9); self.assertGreaterEqual(min(way), -1e-9)
        self.assertTrue(all(abs(at(t - 1e-6) - at(t + 1e-6)) < 1e-4 for t in ts))

    def test_let_go_of_and_taken_up_again(self):
        d = dict(SHIPPED['wave'], loop=None, length=3.0, moments=[{'t': 0.5, 'hand': {'at': [0.3, 0.2, 0.4]}}, {'t': 1.0, 'hand': None}, {'t': 2.0, 'hand': {'at': [0.3, 0.4, 0.0]}}]); d.update({'in': 0.3, 'out': 0.4})
        S = V.plan(body.MANNEQUIN, d, 'L', 10.0); on = lambda t: max(w for w, _ in V.part_at(S['parts']['L'], 10 + t))
        self.assertEqual([round(on(t), 3) for t in (0.0, 0.2, 0.5, 1.0, 1.4, 1.7, 2.0, 2.6, 3.0)], [0, 0, 1, 1, 0, 0, 1, 1, 0])


class Played(unittest.TestCase):
    def each(self):
        for n, d in PLAYS.items():
            for b, P in BODIES.items():
                for s in 'LR': yield n, d, b, P, s

    def test_begins_and_ends_where_the_person_was_and_never_jumps(self):
        for n, d, b, P, s in self.each():
            for size, speed in ((1.0, 1.0), (0.7, 1.0), (1.3, 1.0)):
                S = V.plan(P, d, s, 2.0, size, speed); X = hands(P, S, s, 2.0, S['t1']); home = rest(P)(s, 0); tips = [home[0]] * 2 + [x[0] for x in X] + [home[0]] * 2
                self.assertEqual((X[0][:2], X[-1][4] < 1e-3), (home, True)); self.assertLess(max(math.dist(a, [2 * v - u for u, v in zip(c, q)]) for c, q, a in zip(tips, tips[1:], tips[2:])), 0.055, (n, b, s, size))

    def test_the_hand_is_out_of_the_head_and_the_body(self):
        for n, d, b, P, s in self.each():
            torso, _, head = K.regions(P); r = 0.6 * K.thick(P, 'hand')
            for size in (0.7, 1.0, 1.3):
                for shift in (V.AS_IS, (0.24, 0.16, 1.0)):
                    S = V.plan(P, d, s, 0.0, size); under = rest(P); moved = {}
                    for i in range(int(S['t1'] * FPS)):
                        tip, pole, wrist, _, w = V.hand(S, s, i / FPS, under, moved, shift)
                        if w > 0.8:
                            for q in (tip, K.arm(P, s, tip, pole, wrist)[1]):
                                for R in (torso, head): self.assertLess(math.hypot(*K.push(R, q, r, R is torso)), 0.02, (n, b, s, size, i / FPS))

    def test_the_hand_goes_round_a_head_that_leans_to_it(self):
        """talk() tilts a head by up to 15 degrees: a hand beside it gives way"""
        a = math.radians(-15); R = ((math.cos(a), 0.0, math.sin(a)), (0.0, 1.0, 0.0), (-math.sin(a), 0.0, math.cos(a)))      # to its right
        for n, d in PLAYS.items():
            for b, P in BODIES.items():
                S = V.plan(P, d, 'R', 0.0); head = K.regions(P)[2]; r = 0.9 * K.thick(P, 'hand'); under = rest(P); moved = {}; deep = 0.0
                for i in range(int(S['t1'] * FPS)):
                    tip, pole, wrist, _, w = V.hand(S, 'R', i / FPS, under, moved, (0.24, 0.0, 1.0), lambda t: R)
                    if w > 0.8: deep = max(deep, *(math.hypot(*K.push(head, V.on_head(P, R, q, True), r)) for q in (tip, K.arm(P, 'R', tip, pole, wrist)[1])))
                self.assertLess(deep, 0.035, (n, b))
        self.assertLess(math.dist(V.on_head(P, R, V.on_head(P, R, (0.2, 0.1, 1.6)), True), (0.2, 0.1, 1.6)), 1e-9)

    def test_the_other_side_is_its_mirror(self):
        for n, d in PLAYS.items():
            P = body.MANNEQUIN; L, R = (hands(P, V.plan(P, d, s, 0.0), s, 0.0, 1.5) for s in 'LR')
            for a, b in zip(L, R): self.assertLess(math.dist(a[0], (-b[0][0], *b[0][1:])), 1e-6)
            A, B = (V.angles(V.plan(P, d, s, 0.0), 'head', 0.9) for s in 'LR'); self.assertEqual((A[0], A[1], A[2]), (B[0], -B[1], -B[2]))

    def test_a_cube_arm_stays_straight(self):
        P = BODIES['blocky']; far = lambda x: math.dist(x[0], body.shoulder(P, 'R')) / P['arm']
        for d in PLAYS.values():
            X = hands(P, V.plan(P, d, 'R', 0.0), 'R', 0.0, 2.0); self.assertTrue(all(far(x) > 0.97 for x in X)); self.assertEqual({x[2:4] for x in X}, {(0.0, 0.0)}, 'its hand is neither bent nor turned on it')

    def test_a_palm_faces_where_it_is_told(self):
        """an arm hanging with its elbow back has its palm inward: a quarter turn, one way or the other, and it faces forward or back"""
        P = body.MANNEQUIN
        for s, x in (('L', 1), ('R', -1)):
            tip, pole = (x * 0.19, 0.0, 0.7), (x * 0.19, 0.6, 1.1); turn = lambda *way: V.facing(P, s, tip, pole, 0.0, way)
            self.assertAlmostEqual(turn(-x, 0, 0), 0, delta=8); self.assertAlmostEqual(turn(0, -1, 0), -x * V.PALM, delta=8); self.assertAlmostEqual(turn(0, 1, 0), x * V.PALM, delta=8); self.assertEqual(turn(0, 0, 0), 0)

    def test_a_wave_goes_from_side_to_side_and_a_small_one_less(self):
        for b, P in BODIES.items():
            way = lambda size, speed=1.0: (lambda S: [x[0][0] for x in hands(P, S, 'R', 0.0, S['t1']) if x[4] > 0.95])(V.plan(P, SHIPPED['wave'], 'R', 0.0, size, speed)); X, small = way(1.0), way(0.6)
            turns = sum((b_ - a) * (c - b_) < 0 for a, b_, c in zip(X, X[1:], X[2:])); self.assertGreaterEqual(turns, 3, b); self.assertGreater(max(X) - min(X), 0.18 * P['arm'], b); self.assertLess(max(small) - min(small), max(X) - min(X), b)

    def test_a_loop_fills_the_time(self):
        for until in (3.0, 6.0, 9.7):
            S = V.plan(body.MANNEQUIN, SHIPPED['wave'], 'R', 1.0, until=until); self.assertLess(abs(S['t1'] - until), 0.26)
        self.assertEqual(V.plan(body.MANNEQUIN, SHIPPED['wave'], 'R', 1.0, until=1.1)['t1'], V.plan(body.MANNEQUIN, SHIPPED['wave'], 'R', 1.0)['t1'], 'never less than once')

    def test_what_it_cannot_do_yet_is_named(self):
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'blender'))
        from test_movement import LATER
        self.assertEqual({n: V.missing(d) for n, d in LATER.items()}, {'facepalm': 'a hand on something (brow)', 'jump': None, 'drink': 'a prop in the hand', 'high-five': 'a partner', 'dance': None})
        self.assertEqual(V.missing(dict(LATER['jump'], body='whole')), 'the legs')


if __name__ == '__main__':
    unittest.main()
