"""Offline tests of a phone in the hand, kit/phone.py's plain half; with a Blender here also a small scene.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_phone.py [-v]"""
import json, math, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from kit import body, movements as M, phone as Q, talk as K
from test_talk import BODIES

BLENDER = os.environ.get('BLENDER_BIN') or shutil.which('blender')
LENSES = (0.0, -4.0, 1.3), (1.5, -3.0, 1.0), (-1.5, -3.0, 1.8), (0.2, -2.0, 0.4)


class Screen(unittest.TestCase):
    def test_the_phone_has_the_pictures_shape_and_a_picture_fills_it_uncut_where_it_can(self):
        self.assertAlmostEqual(Q.shape(1080, 2340), 2.1667, 3); self.assertEqual(Q.shape(1000, 1000), Q.SHAPES[0]); self.assertEqual(Q.shape(100, 900), Q.SHAPES[1])
        self.assertEqual(Q.cover(50, 100, 0.1, 0.2), (0, 1, 0, 1))
        for across, up in ((200, 100), (50, 400)): u0, u1, v0, v1 = Q.cover(across, up, 0.1, 0.2); self.assertAlmostEqual((u1 - u0) * across / ((v1 - v0) * up), 0.5); self.assertAlmostEqual(u0, 1 - u1); self.assertAlmostEqual(v0, 1 - v1); self.assertEqual(max(u1 - u0, v1 - v0), 1)

    def test_it_is_turned_to_the_lens_as_far_as_two_hands_do(self):
        for way in ((0.3, -2, 0.2), (-0.4, -1, 0.0)): n, r, up = Q.facing(way); self.assertGreater(K._dot(n, K._unit(way)), 0.9999)
        n, r, up = Q.facing((5, -0.1, 0)); self.assertAlmostEqual(math.degrees(math.atan2(n[0], -n[1])), Q.ASIDE)
        for n, r, up in (Q.facing((0.3, -2, 0.4)), Q.facing((-0.2, 1, 1), True)):
            self.assertAlmostEqual(K._dot(n, up), 0); self.assertGreater(up[2], 0.3); self.assertLess(math.dist(M._cross(r, up), n), 1e-9, 'nothing is mirrored on it')
        self.assertLess(Q.facing((0, -1, 0))[0][1], -0.9); self.assertGreater(Q.facing((0, 1, 1), True)[0][1], 0.3)


class Held(unittest.TestCase):
    def test_before_the_chest_under_the_chin_and_the_hands_round_its_sides(self):
        for name in ('mannequin', 'cute'):
            for lens in LENSES:
                P = BODIES[name]; g = Q.held(P, 0.12, 0.26, lens); n, right, up = g['axes']; front = K.regions(P)[0]; self.assertLess(g['at'][2] + 0.13 * up[2], K.chin(P), name); self.assertLess(g['at'][1], front['c'][1] - front['half'][1], name)
                for s, x in (('L', 1), ('R', -1)): d = K._sub(g['tips'][s], g['at']); self.assertAlmostEqual(x * K._dot(d, right), 0.06 - Q.EDGES * K.thick(P, 'hand')); self.assertLess(K._dot(d, n), 0); self.assertLess(abs(K._dot(d, up)), 0.13)

    def test_a_chin_far_down_stays_free(self):
        with mock.patch.object(K, 'chin', lambda P: 0.9): g = Q.held(BODIES['mannequin'], 0.12, 0.26, LENSES[0]); self.assertLess(g['at'][2] + 0.13 * g['axes'][2][2], 0.9)

    def test_in_reach_of_both_arms_or_it_says_how_far_not(self):
        for name, P in BODIES.items():
            g = Q.held(P, 0.12, 0.26, LENSES[0]); far = max(math.dist(g['tips'][s], body.shoulder(P, s)) for s in 'LR') / P['arm']; self.assertLessEqual(far, Q.REACH + g['short'] / P['arm'] + 1e-6, name)
        self.assertEqual(Q.held(BODIES['mannequin'], 0.12, 0.26, LENSES[0])['short'], 0); self.assertGreater(Q.held(BODIES['mannequin'], 0.12, 0.26, LENSES[0], at=(0.0, -0.8))['short'], 0.05)

    def test_ones_own_lies_flatter_and_looks_at_the_eyes(self):
        for P in BODIES.values(): e = body.bones(P)['head'][1]; n = Q.held(P, 0.12, 0.26, e, True)['axes'][0]; self.assertGreater(n[1], 0.3); self.assertGreater(n[2], 0.5)


class Hand(unittest.TestCase):
    """what counts as the hand that holds it, and when it doesn't"""
    def setUp(self):
        try: import numpy
        except ImportError: self.skipTest('needs numpy')
        self.a = numpy.array

    def test_what_lies_before_the_wrist_is_the_arms(self):
        v = self.a([(-0.05, 0.02, 0.0), (-0.001, 0.0, 0.0), (0.0, 0.02, 0.0), (0.1, 0.05, 0.0), (0.22, 0.0, 0.0), (0.1, 0.2, 0.0), (0.4, 0.0, 0.0)])
        self.assertEqual(Q.of_hand(v, (0, 0, 0), (0.2, 0, 0), 0.06).tolist(), v[2:5].tolist())

    def test_of_two_hands_the_farther_one_counts(self):
        on, off = self.a([(0.05, 0.0, 0.0), (0.3, 0.0, 0.0)]), self.a([(-0.1, 0.0, 0.0), (-0.4, 0.0, 0.0)]); self.assertEqual(Q.farthest([on], 0.1, 0.2), 0); self.assertAlmostEqual(Q.farthest([on, off], 0.1, 0.2), 0.05); self.assertAlmostEqual(Q.farthest([off, on], 0.1, 0.2), 0.05); self.assertGreater(Q.farthest([on, off[:0]], 0.1, 0.2), 1)


class Raised(unittest.TestCase):
    """in one hand, on every body, to show it and to read it"""
    def each(self):
        for name, P in BODIES.items():
            for s in 'LR':
                for lens in LENSES:
                    for own in (False, True): eyes = K._add(body.bones(P)['head'][0], (0.0, -P['eyes'][1], P['eyes'][0])); yield (name, s, lens, own), P, Q.raised(P, s, 0.14, 0.3, eyes if own else lens, own, lens)

    def test_clear_of_the_body_and_the_bent_head_and_not_before_the_face(self):
        for at, P, g in self.each():
            self.assertIsNotNone(g, at); torso, _, head = K.regions(P); pts = Q._grid(g['at'], g['axes'], 0.14, 0.3); at_head = Q.on_bowed(P, Q.bowed(P, g['at']) if at[3] else (0, 0), pts)
            for p, q in zip(pts, at_head): self.assertEqual(K.push(torso, p, 0.01), (0, 0, 0), at); self.assertEqual(K.push(head, q, 0.01), (0, 0, 0), at)
            self.assertFalse(Q.hides(P, g['at'], g['axes'], 0.14, 0.3, at[2]), at)

    def test_who_reads_it_turns_to_it_and_never_away(self):
        big = dict(BODIES['cute'], eyes=(BODIES['cute']['eyes'][0], 0.6))
        for P in (*BODIES.values(), big):
            for x in (-0.6, -0.45, -0.3, 0.3, 0.45, 0.6):
                for far in (0.25, 0.35, 0.5, 0.65): neck = body.bones(P)['neck'][0]; turn, nod = Q.bowed(P, (x, neck[1] - far, neck[2] - 0.1)); self.assertGreater(turn * x, 0); self.assertGreater(abs(turn), 10); self.assertLess(abs(turn), 80); self.assertGreater(nod, -5.1)

    def test_shown_it_lies_on_the_palm_and_read_it_stands_on_it_in_reach(self):
        for at, P, g in self.each():
            tip = g['tips'][at[1]]; d = K._sub(tip, g['at']); n, r, up = g['axes']; long = math.dist(*body.bones(P)['hand.L'][:2]); thick = K.thick(P, 'hand'); self.assertAlmostEqual(K._dot(d, up) + 0.15, -0.5 * thick if at[3] else Q.GRIP * long, 2, at); self.assertAlmostEqual(K._dot(d, r), 0, 2); self.assertAlmostEqual(K._dot(d, n), 0 if at[3] else Q.PALM * thick, 2); far = math.dist(tip, body.shoulder(P, at[1])) / P['arm']; self.assertLessEqual(far, 1.0 + 1e-6 if P.get('rigid') else Q.REACH + 1e-6, at)

    def test_before_the_face_is_seen_as_that(self):
        P = BODIES['mannequin']; eye = body.bones(P)['head'][0][2] + P['eyes'][0]; axes = Q.facing((0, -1, 0)); self.assertTrue(Q.hides(P, (0, -0.5, eye), axes, 0.12, 0.26, (0, -4, eye))); self.assertFalse(Q.hides(P, (0.5, -0.5, eye), axes, 0.12, 0.26, (0, -4, eye))); self.assertFalse(Q.hides(P, (0, -0.5, eye - 0.6), axes, 0.12, 0.26, (0, -4, eye)))

    def test_when_it_is_turned_round(self):
        self.assertEqual(Q._turns('us', 1.0), [(1.0, 'us')]); self.assertEqual(Q._turns([(3, 'us'), (0, 'self')], 0.0), [(0.0, 'self'), (3.0, 'us')]); self.assertEqual(Q._turns([(0, 'self'), (1, 'us'), (4, 'self')], 2.0), [(2.0, 'us'), (4.0, 'self')])
        for bad in ('her', [], [(0, 'her')], [('x', 'us')], [(0, 'us'), (0.3, 'self')], 7): self.assertRaises(SystemExit, Q._turns, bad, 0.0)


SCENE = """import json, os, sys; sys.path.insert(0, os.environ['KIT']); sys.path.insert(0, os.path.dirname(os.environ['KIT'])); from kit import *
from kit.output import still; from test_talk import BODIES
setup('S1', 5.0); world((1, 1, 1), 1); a, b, c = figure('ANNA'), figure('BEN'), figure('CUTE', proportions=BODIES['cute']); thick = [figure(n, proportions=BODIES[p]) for n, p in (('READER', 'cute'), ('CUBE', 'blocky'))]; dog = figure('DOG', own=True, size=(0.7, 0.25, 0.5))
def refused(*x, **k):
    try: phone(*x, **k)
    except SystemExit as e: return str(e)
no = [refused(a, 'a.png')]
for f, x in ((a, -0.6), (b, 0.6), (c, 1.8)):
    for t in (0, 4.9): stand(f, t, (x, 0), 270)
    idle(f, 0, 4.9)
for f, x in zip(thick, (3.2, 4.6)):
    for t in (0, 4.9): stand(f, t, (x, 0), 270)
shot('1', 0, 3, 80, (0, -4, 1.0), (0, 0, 0.8), in_frame=[]); shot('2', 3, 5, 7, (-0.6, -4, 1.0), (-0.6, 0, 0.98), in_frame=[])
hand = lambda f, t: [tuple(bone_world(f, 'hand.' + s, t, tail=True)) for s in 'LR']; before = {t: hand(a, t) for t in (0.4, 4.8)}
p = phone(a, [(0, 'a.png'), (2.0, 'b.png')], t=0.5, until=3.5); q = phone(b, 'a.png', to=[(0, 'self'), (3.0, 'us')]); r = phone(c, 'wide.png'); read = [phone(f, 'a.png', to='self') for f in thick]; case, one, two = (next(o for o in S.sc.objects if o.name == p.name + w) for w in ('-case', '-screen-1', '-screen-2'))
def there(t): S.sc.frame_set(F(t)); return [not o.hide_render for o in (case, one, two)]
from kit.phone import _surface
def reach(root, f, t, s):
    # how far (mm) the surface of that hand is from the phone, and how many points of it are before the phone and behind it
    wr, tip = (bone_world(f, 'hand.' + s, t, tail=e) for e in (False, True)); S.sc.frame_set(F(t)); bpy.context.view_layer.update(); W = root.matrix_world.inverted(); v = [W @ Vector(x) for x in _surface(f[0].name, f[0], [(tuple(wr), tuple(tip))], 0.12)[0]]; m = next(o for o in root.children if o.name.endswith('-case')).data.vertices; w, h = (max(abs(q.co[i]) for q in m) for i in (0, 1))
    return [1000 * min(math.dist(x, (max(-w, min(w, x.x)), max(-h, min(h, x.y)), max(-.0055, min(.0055, x.z)))) for x in v), *(sum(abs(x.x) < w and abs(x.y) < h and k * x.z > .0055 for x in v) for k in (1, -1))]
S.sc.frame_set(F(2.5)); lens = (Vector((0, -4, 1.0)) - p.matrix_world.translation).normalized(); aim = math.degrees(lens.angle(p.matrix_world.to_3x3().col[2]))
S.sc.frame_set(F(2.5)); look = (eyes_world(b, 2.5) - q.matrix_world.translation); S.sc.frame_set(F(2.5)); own = math.degrees(look.angle(q.matrix_world.to_3x3().col[2]))
no += [refused(a, 'c.png'), refused(a, '../x.png'), refused('CARL', 'a.png'), refused(a, 'a.png', t=9), refused(a, 'a.png', to='her'), refused(a, 7), refused(dog, 'a.png'), refused(a, 'a.png', size='x'), refused(a, 'a.png', at=3), refused(a, 'a.png', at=(float('nan'), 0)), refused(a, [('x', 'a.png')]), refused(a, 'a.png', t=True), refused(c, 'a.png', hands='both')]
from kit.beauty import grey_left; bare = sorted({n for _, n in grey_left(S.sc, S.nf, {1, 30, 60, 118}) if n.startswith('phone')}); dark = [one.data.materials[0].name, two.data.materials[0].name]; sys.modules['kit.phone'].build(); from kit.phone import record
turned = math.degrees((Vector((0, -4, 1.0)) - (S.sc.frame_set(F(2.9)), q.matrix_world.translation.copy())[1]).angle(q.matrix_world.to_3x3().col[2])), math.degrees((Vector((-0.6, -4, 1.0)) - (S.sc.frame_set(F(3.6)), q.matrix_world.translation.copy())[1]).angle(q.matrix_world.to_3x3().col[2])); there_all = all((S.sc.frame_set(f), not q.children[0].hide_render)[1] for f in range(1, 121))
print('SAID', json.dumps(dict(no=no, turned=turned, there_all=there_all, bare=bare, swapped=[o.data.materials[0].name != d for o, d in zip((one, two), dark)], seen=[there(t) for t in (0.4, 1.6, 2.5, 4.0)], hands={'ANNA': [reach(p, a, 1.6, s) for s in 'LR'], 'BEN': [reach(q, b, t, s) for t in (0.0, 2.9, 3.6) for s in 'LR'], 'CUTE': [reach(r, c, t, record()[2]['hands']) for t in (0.0, 2.0, 4.9)], **{f[0].name: [reach(o, f, 2.0, record()[3 + i]['hands'])] for i, (o, f) in enumerate(zip(read, thick))}}, aim=aim, own=own, back=max(math.dist(x, y) for t in before for x, y in zip(before[t], hand(a, t))), record=record(), painted=[len(o.data.materials) for o in (one, two)])))
Q = sys.modules['kit.phone']; real = Q._surface            # (one of the two hands a little off, by less and by more than FREE)
for off in (0.5 * Q.FREE, 3 * Q.FREE):
    Q._surface = lambda who, arm, lines, far: [v - (0 if i == 0 else [off * arm.scale[0], 0, 0]) for i, v in enumerate(real(who, arm, lines, far))] if len(lines) == 2 else real(who, arm, lines, far)
    print('STOP %.1f' % (off / Q.FREE), refused(b, 'a.png'))
"""


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); os.makedirs(os.path.join(t.name, 'previz'))
        with open(os.path.join(t.name, 'previz', 'film.json'), 'w') as fh: json.dump(dict(title='T', prefix='T', ratio='9:16', fps=24, res=216, cast=dict(ANNA=dict(height=1.6), BEN=dict(height=1.6))), fh)
        import struct, zlib
        chunk = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
        for n, c, w, h in (('a', b'\xff\x40\x40', 9, 19), ('b', b'\x40\x40\xff', 9, 19), ('wide', b'\x40\x40\xff', 24, 14)):
            with open(os.path.join(t.name, n + '.png'), 'wb') as fh: fh.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress((b'\0' + c * w) * h)) + chunk(b'IEND', b''))
        with open(os.path.join(t.name, 'S1.py'), 'w') as fh: fh.write(SCENE)
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(t.name, 'S1.py'), '--', '--film', t.name], env=dict(os.environ, KIT=HERE, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
        cls.log = r.stdout + r.stderr; line = next((x for x in cls.log.split('\n') if x.startswith('SAID ')), None); cls.said = json.loads(line[5:]) if line else None

    def setUp(self): self.assertIsNotNone(self.said, self.log[-3000:])

    def test_it_comes_changes_and_goes(self): self.assertEqual(self.said['seen'], [[False] * 3, [True, True, False], [True, False, True], [False] * 3]); self.assertEqual(self.said['painted'], [1, 1])

    def test_a_finished_take_finds_nothing_grey_on_it(self): self.assertEqual((self.said['bare'], self.said['swapped']), ([], [True, True]))

    def test_the_hand_has_it(self):
        """on the figure's own surface: two hands are before its sides and behind them; one, of thick arms that don't come together, is before it as it is shown, the phone on its palm"""
        self.assertEqual([r['hands'] for r in self.said['record'][:2]], ['LR', 'LR']); self.assertEqual(len(self.said['record'][2]['hands']), 1)
        for n, rows in self.said['hands'].items(): self.assertLess(max(q[0] for q in rows), 25.0 if n in ('READER', 'CUBE') else 2.0, (n, rows)); self.assertTrue(n not in ('ANNA', 'BEN') or all(q[1] and q[2] for q in rows), (n, rows))

    def test_it_is_read_and_then_shown_without_leaving_the_hands(self): self.assertGreater(self.said['turned'][0], 90); self.assertLess(self.said['turned'][1], 20); self.assertTrue(self.said['there_all'])

    def test_a_hand_that_does_not_get_to_it_stops_the_run(self): self.assertRegex(self.log, r'STOP 0.5 None'); self.assertRegex(self.log, r'STOP 3.0 previz kit: phone\(\): the hand of BEN doesn.t get to it at 0.00 s \(\d+ mm\)')

    def test_a_picture_that_lies_on_its_side_is_named(self): self.assertRegex(self.log, r'only \d\d % of the width of wide.png is seen')

    def test_the_screen_is_turned_to_the_lens_or_to_its_own_eyes(self): self.assertLess(self.said['aim'], 8); self.assertLess(self.said['own'], 25)

    def test_before_and_after_the_hands_do_what_they_did(self): self.assertLess(self.said['back'], 1e-4)

    def test_the_take_says_what_is_on_it(self): r = self.said['record'][0]; self.assertEqual((r['who'], [s['picture'] for s in r['screens']], r['t']), ('ANNA', ['a.png', 'b.png'], [1.05, 3.5]))

    def test_a_shot_that_cuts_it_is_named(self): self.assertRegex(self.log, r'WARN phone\(\): shot 2 cuts the phone of ANNA')

    def test_what_makes_no_sense_is_refused_in_a_line(self):
        for line, why in zip(self.said['no'], ('say it after the shots', 'no picture c.png', 'no picture ../x.png', 'there is no CARL', 'a second of the scene', "'us' or 'self'", 'a list of (second, path)', 'has no hands', 'size is', 'at is', 'at is', 'a list of (second, path)', 'a second of the scene', 'both hands of CUTE'), strict=True): self.assertIn('phone(): ', line or ''); self.assertIn(why, line)


if __name__ == '__main__': unittest.main()
