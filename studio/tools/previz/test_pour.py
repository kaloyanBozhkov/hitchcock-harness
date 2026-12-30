"""Offline tests of what pours in, kit/pour.py's plain half; with a Blender here also one small scene.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_pour.py [-v]"""
import json, math, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from kit import pour as P

BLENDER = os.environ.get('BLENDER_BIN') or shutil.which('blender')
NEAR, HIGH = ((0, -2.8, 1.25), (0, 1, 0), (1, 0, 0), (0, 0, 1), 0.33, 0.6), ((0.9, -2.2, 1.6), (0, 1, 0), (1, 0, 0), (0, 0, 1), 0.33, 0.6)
ROOM = (-2.5, -2.3, -0.1), (2.5, 2.3, 2.7); LETTER, BUBBLE, PARCEL = (0.27, 0.185, 0.014), (0.36, 0.17, 0.04), (0.24, 0.18, 0.15)
view = lambda f: NEAR if f < 60 else HIGH                                                # (a cut on frame 60)
faces = lambda f: [((-0.4 + 0.002 * f, 0.6, 0.9), 0.2), ((0.4, 0.6, 0.9), 0.2)]          # (one of the two leans over)
sofa = lambda x, y, top: 0.4 if abs(x) < 0.9 and 0.3 < y < 1.1 else 0.0
KINDS = dict(down=LETTER, air=BUBBLE, gone=BUBBLE)
def planned(stay='down', thing=None, many=40, seed=1, **k): return P.plan([thing or KINDS[stay]] * many, [round(24 * t) + 1 for t in P.times(many, 0.3, 3.9, seed=seed)], view, faces, lambda f: 3.3, lambda f: 0.7, sofa, ROOM, stay=stay, last=96, seed=seed, shot=lambda f: f >= 60, **k)
def poured(*a, **k): return [q if isinstance(q, dict) else None for q in planned(*a, **k)[0]]


class When(unittest.TestCase):
    def test_few_at_first_then_many_and_none_after_the_end(self):
        for seed in range(5): t = P.times(60, 1.0, 4.0, seed=seed); self.assertEqual(t, sorted(t)); self.assertTrue(1.0 < t[0] and t[-1] <= 4.0); self.assertLess(3 * sum(q < 2.5 for q in t), 60)
        even = P.times(60, 1.0, 4.0, grow=1); self.assertAlmostEqual(sum(q < 2.9 for q in even), 30, delta=3)


class Ways(unittest.TestCase):
    def test_each_ends_where_it_lies(self):
        for way in P.FLIES: self.assertEqual(P.flight(way, (1, 2, 3), (0.1, 0.2, 0.3), 0.0, 1.0, (1, 0.1, 0.2, 2))[0], (0.1, 0.2, 0.3), way)

    def test_the_same_seed_is_the_same_pouring(self):
        self.assertEqual(poured(), poured()); self.assertNotEqual(poured(), poured(seed=2))

    def test_never_before_a_face_as_they_move_and_after_a_cut(self):
        for stay in P.STAYS:
            for seed in (1, 2):
                ones = [q for q in poured(stay, seed=seed) if q]; self.assertGreater(len(ones), 12, stay); w, h, _ = KINDS[stay]
                for q in ones:
                    for f, (p, _, _) in q['path'].items(): self.assertFalse(P.covers(view(f)[0], faces(f), p, 0.43 * math.hypot(w, h)), (stay, f))
                    for f in range(q['end'], q['gone'] + 1): self.assertFalse(P.covers(view(f)[0], faces(f), q['at'], 0.4 * w), (stay, f))

    def test_none_flies_through_another(self):
        ones = [q for q in poured(many=60) if q]
        for i, a in enumerate(ones):
            for b in ones[:i]:
                for f in a['path'].keys() & b['path'].keys(): self.assertGreater(math.dist(a['path'][f][0], b['path'][f][0]), 0.8 * 2 * 0.43 * math.hypot(*LETTER[:2]) - 1e-9)

    def test_those_that_lie_are_on_the_ground_and_in_the_room(self):
        for thing in (LETTER, PARCEL):
            for q in poured(thing=thing):
                if q: x, y, z = q['at']; self.assertGreaterEqual(z, sofa(x, y, 9) + thing[2] / 2); self.assertLess(z, sofa(x, y, 9) + 0.2); self.assertTrue(abs(x) < 2.5 and abs(y) < 2.3); self.assertLess(z, 0.72, 'under the chins')

    def test_those_in_the_air_are_whole_in_the_picture_and_apart(self):
        ones = [q for q in poured('air', many=14) if q and q['end'] >= 60]; at = [P.seen(HIGH, q['at']) for q in ones]; self.assertGreater(len(at), 3); w, h, _ = BUBBLE
        for i, (x, y, z) in enumerate(at):
            self.assertLess(abs(x) + w / 2 / z, 0.33); self.assertLess(abs(y) + h / 2 / z, 0.6)
            for a, b, c in at[:i]: self.assertTrue(abs(x - a) > w / 2 / z + w / 2 / c - 0.02 or abs(y - b) > h / 2 / z + h / 2 / c - 0.02)

    def test_what_hangs_there_can_be_read(self):
        """a body in the lower half of the picture and a lamp near the lens on the right: nothing hangs before them or behind them, half in the picture, also after the cut"""
        cells = [[0.0 if 10 < i < 30 and j > 35 else 1.0 if i > 38 else math.inf for i in range(45)] for j in range(82)]; ones = [q for q in poured('air', many=30, sight=lambda f: cells) if q]; self.assertGreater(len(ones), 3); w, h, _ = BUBBLE
        for q in ones:
            for f in (q['end'], 59, 60, 96):
                x, y, z = P.seen(view(f), q['at'])
                if f < q['end'] or f in q['hidden'] or abs(x) - w / 2 / z > 0.33 or abs(y) - h / 2 / z > 0.6: continue
                for a in (-1, 0, 1):
                    for b in (-1, 0, 1): u, v = (x + a * w / 2 / z) / 0.33, (y + b * h / 2 / z) / 0.6; self.assertLess(max(abs(u), abs(v)), 1); self.assertGreater(cells[int((1 - v) / 2 * 82)][int((u + 1) / 2 * 45)], z)

    def test_out_of_a_door_slot(self):
        for q in poured(ways=('start',), start=(2.0, 0.0, 1.0), many=12):
            if q and min(q['path']) > 1: self.assertLess(math.dist(q['path'][min(q['path'])][0], (2.0, 0.0, 1.0)), 0.12)

    def test_no_room_has_its_reason_and_the_rest_is_not_tried(self):
        self.assertIn(None, poured('air', many=90)); got = P.plan([LETTER] * 20, list(range(20, 40)), view, lambda f: [((0, 0.6, 0.9), 5.0)], lambda f: 3.3, lambda f: 0.7)[0]; self.assertEqual(got, ['they would lie before a face'] * P.FULL + ['there is no more room'] * (20 - P.FULL))

    def test_a_cut_after_them_hides_only_those_it_cannot_show(self):
        """somebody fills the right half of the second shot"""
        cells = [[0.0 if i > 22 else math.inf for i in range(45)] for _ in range(82)]; ones = [q for q in P.plan([BUBBLE] * 14, list(range(20, 48, 2)), view, faces, lambda f: 3.3, lambda f: 0.7, bounds=ROOM, stay='air', last=96, shot=lambda f: f >= 60, sight=lambda f: cells if f >= 60 else None)[0] if isinstance(q, dict)]; self.assertGreater(len(ones), 7); self.assertEqual({tuple(q['hidden']) for q in ones}, {(), tuple(range(60, 97))})
        for q in ones: self.assertEqual(bool(q['hidden']), not all(P.readable(view(f), q['at'], *BUBBLE[:2], cells) and not P.covers(view(f)[0], faces(f), q['at'], 0.5 * BUBBLE[0]) for f in (60, 66, 72, 78, 84, 90, 96)))

    def test_none_is_on_its_way_too_early(self): self.assertGreaterEqual(min(min(q['path']) for q in poured(first=9) if q), 9)

    def test_thick_things_go_round_a_body(self):
        body = lambda p, r: math.dist(p, (0.0, 0.0, 0.5)) < 0.3 + r
        for thing, stay in ((PARCEL, 'down'), (BUBBLE, 'air')):
            for q in poured(stay, thing=thing, touches=body, many=20):
                for f, (p, _, _) in (q['path'].items() if q else ()): self.assertFalse(q['end'] - f > 4 and body(p, 0.45 * min(thing[:2])))

    def test_a_second_pouring_goes_round_the_first(self):
        a, there = planned(many=25); b = [q for q in poured(many=25, seed=2, there=there) if q]; a = [q for q in a if isinstance(q, dict)]; self.assertGreater(len(b), 8); near = 0.8 * 2 * 0.43 * math.hypot(*LETTER[:2])
        for x in a:
            for y in b:
                self.assertGreater(math.dist(x['at'], y['at']), 0.005)
                for f in x['path'].keys() & y['path'].keys(): self.assertGreaterEqual(math.dist(x['path'][f][0], y['path'][f][0]), near - 1e-9)


# the kit whole, with what only Blender has stood in for, in a Python of its own: here it is loaded without
STOOD_IN = """import sys; from unittest import mock
for m in ('bpy', 'bmesh', 'mathutils'): sys.modules[m] = mock.MagicMock()
sys.path.insert(0, sys.argv[1]); import kit; from kit import core; P = sys.modules['kit.pour']; core.S.dur = 3.0; sys.modules['kit.figures'].FIGS['ANNA'] = dict(arm=1)
def said(**k):
    try: P.pour_in(**k)
    except SystemExit as e: return str(e)
"""


class Asked(unittest.TestCase):
    def python(self, code): r = subprocess.run([sys.executable, '-c', STOOD_IN + code, HERE], env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'), capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-2000:]); return r.stdout.strip().split('\n')

    def test_what_makes_no_sense_is_refused_in_a_line(self):
        got = self.python("for k in (dict(stay='gone', hold=-3), dict(hold=0), dict(colours=['#12']), dict(many=0), dict(t0=2, t1=1), dict(stay='up'), dict(ways='start'), dict(who='CARL'), dict()): print(said(**k))")
        for line, why in zip(got, ('hold is more than 0 (got -3)', 'hold is more than 0 (got 0)', 'is not a colour', 'many is a number from 1 to 400', 't0 to t1 is no time', 'stay is down, air, gone', 'needs start=', 'no figure CARL', 'say it after the shots'), strict=True): self.assertIn('pour_in(): ', line); self.assertIn(why, line)

    def test_a_new_scene_has_nothing_of_the_one_before(self):
        """what lies there is what the next pouring goes round: setup() forgets it, with all the rest of a scene"""
        self.assertEqual(self.python("P.THERE.append(((), ())); [f() for f in core.RESET]; print(P.THERE)"), ['[]'])


class Look(unittest.TestCase):
    def test_a_chat_bubble_and_its_tail_are_one_outline(self):
        """dark ones have the tail on the right, light ones on the left; its line crosses itself nowhere, so nothing shows where the tail begins"""
        cross = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        for paint, side in (((0.1, 0.3, 0.8), 1), ((1, 1, 1), -1)):
            s = P._Shape(); P._chat(s, paint, (0, 0, 0), '...', None); ring = [v[:2] for v in s.v[:len(s.f[0])]]; tip = min(ring, key=lambda q: q[1]); n = len(ring); self.assertGreater(side * tip[0], 0.05); self.assertEqual(s.body, n + 2)
            for k, big in ((0, 0.246), (1, 0.222), (2, 0.04)): self.assertAlmostEqual(max(v[k] for v in s.v[:2 * n]) - min(v[k] for v in s.v[:2 * n]), big, 6, 'its size is what finds it its place: another one, and the bubbles of every scene hang elsewhere')
            for i in range(n):
                self.assertGreater(math.dist(ring[i], ring[i - 1]), 0.005)
                for j in range(i + 2, n - (i == 0)): a, b, c, d = ring[i], ring[(i + 1) % n], ring[j], ring[(j + 1) % n]; self.assertFalse(cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0, (side, i, j))


SCENE = """import json, os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *
setup('S1', 3.0); a, b = figure('ANNA'), figure('BEN'); world((1, 1, 1), 1)
for f, x in ((a, -0.4), (b, 0.4)): stand(f, 0, (x, 0), 270); stand(f, 2.9, (x, 0), 270)
heart = prop_box('HEART', (0.12, 0.05, 0.12)); setmat(heart.children[0], mat('red', (0.7, 0.05, 0.08)))
shot('1', 0, 3, 63, (0, -3.4, 1.2), (0, 0, 0.8), in_frame=['ANNA', 'BEN'])
A = pour_in(['letters', heart, 'parcels'], many=15, t0=0.2, t1=2.4); B = pour_in(['chat', 'notes'], many=8, t0=0.2, t1=2.0, stay='gone', hold=0.4, who=a, seed=3)
C = pour_in('chat', many=12, t0=0.2, t1=2.2, stay='air', seed=5); from kit.figures import fig_objects; from kit.cameras import cam_state, SHOTS; body = {o.name for o in fig_objects()}; cut = []
for t in (1.5, 2.9):                                             # from the lens to every tenth point of each bubble, and on behind it: nobody
    S.sc.frame_set(F(t)); dg = bpy.context.evaluated_depsgraph_get(); lens = Vector(cam_state(SHOTS[0], t)[0])
    for o in C.objects:
        if o.hide_render or C.lands[C.objects.index(o)] > t: continue
        for v in list(o.data.vertices)[::10]:
            p = o.matrix_world @ v.co; way = (p - lens).normalized(); at = lens
            for _ in range(30):
                hit, q, _, _, x, _ = S.sc.ray_cast(dg, at, way)
                if not hit: break
                if x.name in body: cut.append((t, o.name)); break
                at = q + way * 1e-3
from kit.pour import record
seen = lambda t: [S.sc.frame_set(F(t)), [sum(not o.hide_render for o in q.objects) for q in (A, B)]][1]; late = seen(2.9); S.sc.frame_set(F(2.0)); one = [round(v, 5) for o in A.objects for v in o.matrix_world.translation]; seen(0.1); S.sc.frame_set(F(2.0)); same = one == [round(v, 5) for o in A.objects for v in o.matrix_world.translation]
print('SAID', json.dumps(dict(lands=[A.lands, B.lands], lost=[A.lost, B.lost], n=[len(A.objects), len(B.objects)], record=record(), first=seen(0), late=late, meshes=len({o.data.name for o in A.objects}), hangs=len(C.objects), cut=sorted(set(cut)), low=min(o.location.z for o in A.objects), heart=[q.hide_render for q in heart.children], same=same)))
"""


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    """letters, parcels and a thing of the scene that stay, then bubbles that go again"""
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); os.makedirs(os.path.join(t.name, 'previz'))
        with open(os.path.join(t.name, 'previz', 'film.json'), 'w') as fh: json.dump(dict(title='T', prefix='T', ratio='9:16', fps=24, res=216, cast=dict(ANNA=dict(height=1.0), BEN=dict(height=1.0))), fh)
        with open(os.path.join(t.name, 'S1.py'), 'w') as fh: fh.write(SCENE)
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(t.name, 'S1.py'), '--', '--film', t.name], env=dict(os.environ, KIT=HERE, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
        cls.log = r.stdout + r.stderr; line = next((x for x in cls.log.split('\n') if x.startswith('SAID ')), None); cls.said = json.loads(line[5:]) if line else None

    def setUp(self): self.assertIsNotNone(self.said, self.log[-3000:])

    def test_they_come_stay_or_go(self):
        s = self.said; self.assertEqual(s['first'], [0, 0]); self.assertEqual(s['late'], [s['n'][0], 0]); self.assertGreater(s['n'][0], 10); self.assertGreater(s['n'][1], 4); self.assertEqual([n + l for n, l in zip(s['n'], s['lost'])], [15, 8])

    def test_the_sound_knows_when_each_lands(self):
        s = self.said; self.assertEqual([r['lands'] for r in s['record'][:2]], s['lands']); self.assertEqual([len(q) for q in s['lands']], s['n']); self.assertEqual([r['who'] for r in s['record'][:2]], [['ANNA', 'BEN'], ['ANNA']]); self.assertLessEqual(max(s['lands'][0]), 2.41)

    def test_bubbles_that_hang_there_are_clear_of_everybody(self): self.assertGreater(self.said['hangs'], 4); self.assertEqual(self.said['cut'], [])

    def test_a_frame_is_the_same_however_one_comes_to_it(self): self.assertTrue(self.said['same'])

    def test_the_thing_itself_is_not_there_and_its_kind_shares_a_mesh(self): self.assertEqual(self.said['heart'], [True]); self.assertLessEqual(self.said['meshes'], 11); self.assertGreater(self.said['low'], 0)


if __name__ == '__main__':
    unittest.main()
