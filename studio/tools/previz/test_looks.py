"""Offline tests of everybody turning to one, kit/looks.py's plain half; with a Blender here also a small scene: the eyes are on the one, and
before and after each does what it did.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_looks.py [-v]"""
import json, math, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from kit import looks as L, talk as K
from test_talk import BODIES
BLENDER = os.environ.get('BLENDER_BIN') or shutil.which('blender')


class Who(unittest.TestCase):
    def test_one_after_the_other_the_nearest_first(self):
        for seed in range(6):
            far = [2.0, 0.5, 3.0, 1.0, 2.5]; got = L.starts(far, 1.0, 0.6, seed); order = sorted(range(5), key=lambda i: got[i])
            self.assertEqual(order, [1, 3, 0, 4, 2]); self.assertEqual(got[1], 1.0); self.assertAlmostEqual(max(got), 1.6); ts = sorted(got); self.assertGreater(min(b - a for a, b in zip(ts, ts[1:])), 1 / 24)
        self.assertEqual(L.starts(far, 1.0, 0.6, 3), L.starts(far, 1.0, 0.6, 3)); self.assertNotEqual(L.starts(far, 1.0, 0.6, 3), L.starts(far, 1.0, 0.6, 4)); self.assertEqual(L.starts([1.0], 2.0), [2.0])


class Turn(unittest.TestCase):
    def test_the_shoulders_come_along_with_a_large_one(self):
        for yaw in range(-180, 181, 5): s, h = L.shared(yaw); self.assertLessEqual(abs(s), L.TWIST); self.assertLessEqual(abs(h), L.TURN); self.assertEqual((s, h), tuple(-v for v in L.shared(-yaw)))
        self.assertAlmostEqual(sum(L.shared(90)), 90, msg='two beside each other on a sofa'); self.assertLess(L.shared(20)[0], 7); self.assertLess(sum(L.shared(170)), 110)

    def test_the_eyes_meet_the_point_on_every_body(self):
        for name, P in BODIES.items():
            for to in ((0.0, -2.0, 0.3), (1.5, -1.0, 0.0), (-1.8, -0.2, -0.4), (0.7, -0.9, 0.9), (2.0, 0.5, 0.2)):
                e, way = L.eyes(P, *L.aim(P, to)); self.assertGreater(K._dot(way, K._unit(K._sub(to, e))), math.cos(math.radians(0.5)), (name, to))

    def test_a_head_goes_round_behind_a_back_and_never_whips(self):
        ways = [170.0 + 5 * i for i in range(20)]; told = [None]                          # somebody passes behind, told as -180 to 180
        for w in ways: told.append(L.nearer((w + 180) % 360 - 180, told[-1]))
        self.assertEqual(told[1:9], ways[:8]); turns = L.followed([L.shared(w)[1] for w in told[1:]]); self.assertEqual((turns[0], turns[-1] < 0), (L.TURN, True)); self.assertLessEqual(max(abs(a - b) for a, b in zip(turns, turns[1:])), L.FAST)


# a cube body, one with a big head on short arms, a grey one and an animal without a model, in a half circle; the one walks a little and sits talking
SCENE = """import json, os, sys; sys.path.insert(0, os.environ['KIT']); sys.path.insert(0, os.path.dirname(os.environ['KIT'])); from kit import *
from kit.figures import _gaze; from test_talk import BODIES
setup('S1', 6.0); world((1, 1, 1), 1); one = figure('ONE'); others = {n: figure(n, proportions=P) for n, P in BODIES.items()}; others = {f[0].name: f for f in others.values()}; dog = figure('DOG', own=True, size=(0.7, 0.25, 0.5))
stand(one, 0, (0, 0), 270); walk(one, [(0, 0), (0, -0.6)], 2.4, 3.4); stand(one, 5.9, (0, -0.6), 270); k = 0
for n, f in others.items():
    a = math.radians(200 + 140 * k / max(1, len(others) - 1)); k += 1; p = (1.6 * math.cos(a), 1.6 * math.sin(a))
    for t in (0, 5.9): stand(f, t, p, math.degrees(a) + 180 + (50 if k % 2 else -50))
    idle(f, 0, 5.9, seed=k)
stand(dog, 0, (-1.2, 0.6), 270); shot('1', 0, 6, 74, (0, -5, 1.3), (0, 0, 0.9), in_frame=['ONE'])
def gaze(f, t): e, g = _gaze(f[0], F(t)); return e, g.normalized()
was = {n: [tuple(gaze(f, t)[1]) for t in (0.0, 0.9, 5.5, 5.8)] for n, f in others.items()}; feet = {n: tuple(bone_world(f, 'foot.L', 3.0)) for n, f in others.items()}
stand(dog, 5.9, (-1.2, 0.6), 270); head = sys.modules['kit.figures'].FIGS['DOG']['head']
def beast(t): S.sc.frame_set(F(t)); g = head.matrix_world.to_3x3() @ Vector((0, -1, 0)); return math.degrees(g.angle(Vector(eyes_world(one, t)) - (S.sc.frame_set(F(t)), head.matrix_world.translation)[1])), tuple(round(v, 4) for v in g)
calm = [beast(t)[1] for t in (0.5, 5.6)]; got = all_look_at(one, 1.0, until=4.6); dogs = dict(off=[beast(t)[0] for t in (got['DOG'], 2.6, 3.6, 4.5)], back=max(abs(u - v) for a, b in zip(calm, [beast(t)[1] for t in (0.5, 5.6)]) for u, v in zip(a, b)))
off = {n: [math.degrees(gaze(f, t)[1].angle(eyes_world(one, t) - gaze(f, t)[0])) for t in (got[n], 2.4, 3.0, 3.6, 4.5)] for n, f in others.items()}
same = {n: max(abs(a - b) for t, w in zip((0.0, 0.9, 5.5, 5.8), was[n]) for a, b in zip(w, gaze(f, t)[1])) for n, f in others.items()}; stay = {n: (Vector(bone_world(f, 'foot.L', 3.0)) - Vector(feet[n])).length for n, f in others.items()}
def refused(*a, **k):
    try: all_look_at(*a, **k)
    except SystemExit as e: return str(e)
no = [refused('NOBODY', 1.0), refused(one, 9.0), refused(one, 1.0, until=1.2), refused(one, 1.0, whom=[one]), refused(one, 'x'), refused(one, 1.0, spread=-1), refused((0, float('nan'), 1), 1.0)]
stand(figure('BACK'), 0, (0, 1.4), 90); point = all_look_at((0, -3, 1), 5.0, whom='BACK')
late = all_look_at(one, 5.7, whom=('BACK', 'CUTE'), spread=0.2); clips = sys.modules['kit.clips']; can = clips.looks; clips.looks = lambda f: False; rest = all_look_at(one, 5.0); clips.looks = can
print('SAID', json.dumps(dict(dogs=dogs, late=list(late), rest=sorted(rest), got=got, off=off, same=same, stay=stay, no=no, point=point)))
"""


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); os.makedirs(os.path.join(t.name, 'previz'))
        with open(os.path.join(t.name, 'previz', 'film.json'), 'w') as fh: json.dump(dict(title='T', prefix='T', ratio='9:16', fps=24, res=216, cast=dict(ONE=dict(height=1.2))), fh)
        with open(os.path.join(t.name, 'S1.py'), 'w') as fh: fh.write(SCENE)
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(t.name, 'S1.py'), '--', '--film', t.name], env=dict(os.environ, KIT=HERE, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
        cls.log = r.stdout + r.stderr; line = next((x for x in cls.log.split('\n') if x.startswith('SAID ')), None); cls.said = json.loads(line[5:]) if line else None

    def setUp(self): self.assertIsNotNone(self.said, self.log[-3000:])

    def test_the_eyes_are_on_the_one_and_go_along(self):
        for n, off in self.said['off'].items(): self.assertLess(off[0], 1.0, n); self.assertLess(max(off), 4.0, (n, off))
        self.assertEqual(set(self.said['got']), {*(n.upper() for n in BODIES), 'DOG'})

    def test_before_and_after_each_does_what_it_did_and_the_feet_stay(self):
        for n in self.said['same']: self.assertLess(self.said['same'][n], 1e-4, n); self.assertLess(self.said['stay'][n], 1e-4, n)

    def test_an_animal_follows_and_goes_back(self): d = self.said['dogs']; self.assertLess(max(d['off']), 10, d); self.assertLess(d['back'], 1e-3, d)

    def test_an_animal_without_a_look_is_named_and_the_others_turn(self): self.assertIn('DOG has no look of its own', self.log); self.assertEqual(self.said['rest'], sorted(['BACK', *(n.upper() for n in BODIES)]))

    def test_one_who_does_not_get_there_before_the_end_is_named(self): self.assertEqual(sorted(self.said['late']), ['BACK', 'CUTE']); self.assertRegex(self.log, r'the scene ends \(6.00 s\) before .*CUTE')

    def test_what_makes_no_sense_is_refused_in_a_line(self):
        for line, why in zip(self.said['no'], ('there is no NOBODY', 'outside the scene', 'until is at least 2.00 s', 'the one they look at', 'the start is a number', 'spread is 0 or more', 'a point is three numbers'), strict=True): self.assertIn('all_look_at(): ', line or ''); self.assertIn(why, line)

    def test_one_with_its_back_to_it_is_named(self): self.assertIn('WARN all_look_at(): past their necks\' turn: BACK by', self.log); self.assertEqual(list(self.said['point']), ['BACK'])


if __name__ == '__main__': unittest.main()
