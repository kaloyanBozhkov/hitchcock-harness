"""Offline tests of the confetti, kit/cheer.py's plain half; with a Blender here also a small scene in which two cheer.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_cheer.py [-v]"""
import json, math, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from kit import cheer as C, pour as P
from test_talk import BODIES

BLENDER = os.environ.get('BLENDER_BIN') or shutil.which('blender')
NEAR, HIGH = ((0, -2.8, 1.25), (0, 1, 0), (1, 0, 0), (0, 0, 1), 0.45, 0.8), ((0.9, -2.2, 1.6), (0, 1, 0), (1, 0, 0), (0, 0, 1), 0.45, 0.8)
view = lambda f: NEAR if f < 60 else HIGH                                                # (a cut on frame 60)
faces = lambda f: [((-0.4 + 0.002 * f, 0.6, 0.9), 0.2), ((0.4, 0.6, 0.9), 0.2)]          # (one of the two leans over)
body = lambda x, y: any(math.hypot(x - a, y - 0.7) < 0.25 for a in (-0.4, 0.4))
cushion = lambda x, y, z: 0.4 - 0.3 * x * x if abs(x) < 0.5 and -0.4 < y < 0.0 and z > 0.35 else 0.0          # (round, and steep at its edges)
table = lambda x, y, z: 0.4 if abs(x) < 0.5 and -0.4 < y < 0.0 and z > 0.4 else 0.0
ROOM = (-2.5, -2.3, -0.1), (2.5, 2.3, 2.7); MIDDLE = 0.0, 0.6, 0.9
def planned(bits=150, seed=1, last=120, **k): return C.plan(bits, 12, view, faces, MIDDLE, table, body, ROOM, last=last, seed=seed, **k)


class Way(unittest.TestCase):
    def test_the_air_stops_the_throw_and_it_sinks(self):
        at = lambda s: C.fall((0, 0, 1.0), (2.6, 0, 6.0), 0.8, s); self.assertEqual(at(0), (0, 0, 1.0)); self.assertAlmostEqual(at(9)[0], 1.0, 3); self.assertAlmostEqual(at(8)[2] - at(9)[2], 0.8, 3)
        for apex in (1.5, 2.5): push = C.thrown((0, 0, 1.0), apex, 0.8); self.assertAlmostEqual(max(C.fall((0, 0, 1.0), (0, 0, push), 0.8, i / 200)[2] for i in range(600)), apex, 3)


class Bits(unittest.TestCase):
    def test_never_before_a_face_and_in_nobody(self):
        """as the heads move, also after the cut, on its way and where it lies"""
        for seed in (1, 2, 3):
            ones, lost = planned(seed=seed); self.assertGreater(len(ones), 135); self.assertEqual(len(ones) + lost, 150)
            for q in ones:
                for f in range(min(q['path']), 121): p = q['path'].get(f, (q['path'][max(q['path'])][0],))[0]; self.assertFalse(P.covers(view(f)[0], faces(f), p, C.SIZE[0]), (seed, f)); self.assertFalse(body(*p[:2]))

    def test_up_first_then_down_onto_the_floor_and_the_table_in_the_room(self):
        ones, _ = planned(last=400); on = set()
        for q in ones:
            if q['gone']: continue
            z = [p[2] for p, _ in q['path'].values()]; self.assertLess(max(z), 2.7); self.assertEqual(q['lies'], max(q['path'])); self.assertGreater(max(z), z[-1] + 0.3); x, y, last = q['path'][q['lies']][0]; self.assertAlmostEqual(last, table(x, y, last + 0.04) + C.THIN); on.add(round(last, 1))
            self.assertTrue(all(abs(p[0]) < 2.5 and abs(p[1]) < 2.3 for p, _ in q['path'].values()))
        self.assertEqual(on, {0.0, 0.4})

    def test_in_a_small_room_none_goes_through_a_wall(self):
        ones, _ = C.plan(80, 12, view, faces, MIDDLE, table, body, ((-0.9, -0.8, -0.1), (0.9, 1.2, 2.7)), last=200); self.assertGreater(len(ones), 40); self.assertTrue(all(abs(p[0]) < 0.9 and -0.8 < p[1] < 1.2 for q in ones for p, _ in q['path'].values()))

    def test_one_that_lies_there_is_before_no_face_in_a_later_shot_from_low_down(self):
        low = (0, -1.2, 0.45), (0, 1, 0), (1, 0, 0), (0, 0, 1), 0.45, 0.8; one = lambda f: [((0.0, 0.6, 0.42), 0.25)] if f >= 110 else []; ones, _ = C.plan(300, 12, lambda f: NEAR if f < 110 else low, one, MIDDLE, table, lambda x, y: False, ROOM, last=130); lie = [q['path'][q['lies']][0] for q in ones if q['lies'] and q['lies'] < 110]
        self.assertGreater(len(lie), 100); self.assertFalse(any(P.covers(low[0], one(110), p, C.SIZE[0]) for p in lie))

    def test_they_are_over_the_heads_as_well_not_only_at_the_sides(self):
        """big heads all over the middle, a wall behind them: what falls there comes down behind them, or is gone before a face"""
        crowd = lambda f: [((x, y, z), 0.3) for x, y, z in ((-0.5, 0.0, 0.7), (0.5, 0.0, 0.7), (-0.6, 0.8, 1.0), (0.0, 0.8, 0.9), (0.6, 0.8, 1.0))]; ones, lost = C.plan(220, 12, lambda f: NEAR, crowd, (0.0, 0.5, 0.86), table, lambda x, y: False, ROOM, last=96); self.assertLess(lost, 15); gone = [q for q in ones if q['gone']]
        for f in (36, 48, 60): at = [P.seen(NEAR, q['path'][f][0])[0] / NEAR[4] for q in ones if f in q['path']]; self.assertGreater(sum(abs(u) < 0.5 for u in at), 0.3 * len(at), f)
        self.assertLess(len(gone), 90); self.assertTrue(all(len(q['path']) >= 24 and q['lies'] is None for q in gone))

    def test_none_goes_into_the_ceiling(self): self.assertLess(max(p[2] for q in planned()[0] for p, _ in q['path'].values()), ROOM[1][2] - 0.1 - C.SIZE[0] / 2)

    def test_on_a_round_cushion_it_lies_as_the_cushion_is(self):
        """none of its corners goes into it"""
        ones, _ = C.plan(300, 12, view, lambda f: [], MIDDLE, cushion, lambda x, y: False, ROOM, last=300); on = [q for q in ones if q['lies'] and q['path'][q['lies']][0][2] > 0.2]; self.assertGreater(len(on), 5); self.assertTrue(any(abs(q['tilt'][0]) > 0.05 for q in on))
        for q in on:
            x, y, z = q['path'][q['lies']][0]
            for a in (-1, 1): self.assertGreater(z + a * 0.4 * C.SIZE[0] * q['tilt'][0], cushion(x + a * 0.4 * C.SIZE[0], y, 9) - 0.003)

    def test_an_arm_with_a_neighbour_beside_it_goes_up_before_the_body(self):
        P = BODIES['cute']; data = dict(moments=[dict(t=1, hand=dict(at=[0.7, 0.3, 0.6]), other=dict(at=[0.7, 0.3, 0.6]))]); self.assertIsNone(C.beside(P, [])); self.assertIsNone(C.beside(P, [(4.0, 0.0, 0.3)])); m = C.beside(P, [(1.0, 0.1, 0.3)])(data)['moments'][0]
        self.assertLess(m['hand']['at'][0], 0.6); self.assertGreater(m['hand']['at'][1], 0.5); self.assertEqual(m['other'], data['moments'][0]['other']); self.assertEqual(data['moments'][0]['hand']['at'], [0.7, 0.3, 0.6])

    def test_small_hops_from_the_ground_and_back(self): at = [C.hop(i / 100, 0.06) for i in range(200)]; self.assertAlmostEqual(max(at), 0.06, 3); self.assertEqual(min(at), 0); self.assertAlmostEqual(C.hop(3 * C.LONG, 0.06), 0, 6)

    def test_all_are_out_soon_and_come_from_where_they_are_asked_to(self):
        first = [min(q['path']) for q in planned()[0]]; self.assertGreaterEqual(min(first), 12); self.assertLessEqual(max(first), 12 + C.OUT * 24 + 1); start = lambda q: q['path'][min(q['path'])][0]
        self.assertTrue(all(start(q)[2] > 2.0 for q in planned(ways=('top',))[0])); self.assertTrue(all(abs(start(q)[0]) > 0.8 and start(q)[2] < 0.6 for q in planned(ways=('sides',))[0]))

    def test_the_same_seed_is_the_same_confetti(self): self.assertEqual(planned(40), planned(40)); self.assertNotEqual(planned(40), planned(40, seed=2))


SCENE = """import json, os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *
setup('S1', 4.0); a, b, dog = figure('ANNA'), figure('BEN'), figure('DOG', own=True, size=(0.7, 0.25, 0.5)); world((1, 1, 1), 1)
def refused(f, *a, **k):
    try: f(*a, **k)
    except SystemExit as e: return str(e)
no = [refused(confetti, 1.0)]
for f, x in ((a, -0.4), (b, 0.4)): stand(f, 0, (x, 0), 270); stand(f, 3.9, (x, 0), 270)
stand(dog, 0, (1.2, 0), 270); shot('1', 0, 4, 80, (0, -3.4, 1.2), (0, 0, 0.8), in_frame=['ANNA', 'BEN'])
hand = lambda t: [round(bone_world(f, 'hand.' + s, t, tail=True).z - eyes_world(f, t).z, 3) for f in (a, b) for s in 'LR']
still = [round(bone_world(f, 'hips', 0.2).z, 4) for f in (a, b)]; low = hand(0.4); done = cheer(0.5, bits=60, colours=['#ff0000', '#00ff00']); bits = [o for o in S.sc.objects if o.name.startswith('confetti-')]
seen = lambda t: [S.sc.frame_set(F(t)), sum(not o.hide_render for o in bits)][1]; n = [seen(0), seen(0.4), seen(1.2), seen(3.9)]
no += [refused(confetti, 9), refused(confetti, 1, bits=0), refused(confetti, 1, ways='up'), refused(confetti, 1, size=0), refused(confetti, 1, colours=['red-ish']), refused(cheer, 1, whom='CARL'), refused(cheer, 'x'), refused(cheer, 1, spread='x'), refused(cheer, 1, bits=-1), refused(confetti, 1, size='x')]
hips = [[bone_world(f, 'hips', i / 24).z - h for i in range(1, 96)] for f, h in zip((a, b), still)]
print('SAID', json.dumps(dict(hops=[(max(h), min(h), abs(h[-1])) for h in hips], no=no, low=low, high=[max(v) for v in zip(*(hand(1.3 + i / 12) for i in range(12)))], done=done, n=n, all=len(bits), sheets=len({o.data.name for o in bits}))))
"""


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); os.makedirs(os.path.join(t.name, 'previz', 'movements')); shutil.copy(os.path.join(HERE, '..', '..', 'movements', 'cheer', 'cheer.json'), os.path.join(t.name, 'previz', 'movements'))
        with open(os.path.join(t.name, 'previz', 'film.json'), 'w') as fh: json.dump(dict(title='T', prefix='T', ratio='9:16', fps=24, res=216, cast=dict(ANNA=dict(height=1.0), BEN=dict(height=1.0))), fh)
        with open(os.path.join(t.name, 'S1.py'), 'w') as fh: fh.write(SCENE)
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(t.name, 'S1.py'), '--', '--film', t.name], env=dict(os.environ, KIT=HERE, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
        cls.log = r.stdout + r.stderr; line = next((x for x in cls.log.split('\n') if x.startswith('SAID ')), None); cls.said = json.loads(line[5:]) if line else None

    def setUp(self): self.assertIsNotNone(self.said, self.log[-3000:])

    def test_the_arms_go_up_not_all_at_once(self):
        s = self.said; self.assertLess(max(s['low']), -0.2); self.assertGreater(min(s['high']), 0.0); self.assertEqual(set(s['done']), {'ANNA', 'BEN'}); self.assertNotEqual(*s['done'].values()); self.assertIn('DOG has no arms to raise', self.log)

    def test_they_hop_a_little_and_come_down_again(self):
        for most, least, end in self.said['hops']: self.assertTrue(0.04 < most < 0.08, most); self.assertGreater(least, -0.02); self.assertLess(end, 1e-3)

    def test_none_is_there_before_and_nearly_all_stay(self): s = self.said; self.assertEqual(s['n'][:2], [0, 0]); self.assertGreater(s['n'][2], 50); self.assertGreater(s['n'][3], 0.6 * s['all']); self.assertEqual(s['sheets'], 2)

    def test_what_makes_no_sense_is_refused_in_a_line(self):
        for line, why in zip(self.said['no'], ('say it after the shots', 'is no time of the scene', 'bits is a number', 'ways are any of sides, top', 'size is more than 0', 'is not a colour', 'there is no CARL', 't is a second', 'spread is 0 or more', 'bits is a number', 'size is more than 0'), strict=True): self.assertIn(why, line or '')


if __name__ == '__main__': unittest.main()
