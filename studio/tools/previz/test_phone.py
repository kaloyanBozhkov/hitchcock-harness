"""Offline tests of a phone in both hands, kit/phone.py's plain half; with a Blender here also a small scene.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_phone.py [-v]"""
import json, math, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from kit import body, phone as Q, talk as K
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
        for n, r, up in (Q.facing((0.3, -2, 0.4)), Q._flat((0, 1, 1))): self.assertAlmostEqual(K._dot(n, up), 0); self.assertGreater(up[2], 0.3); self.assertAlmostEqual(K._dot(K._sub((r[1] * up[2] - r[2] * up[1], r[2] * up[0] - r[0] * up[2], r[0] * up[1] - r[1] * up[0]), n), n), 0, 6, 'nothing is mirrored on it')


class Held(unittest.TestCase):
    def test_hands_that_stay_apart_turn_it_with_them(self):
        g = Q.facing((0.5, -1, 0)); self.assertEqual(Q.along(g, (0.02, -0.4, 1), (-0.02, -0.4, 1), 0.2), g); n, r, up = Q.along(g, (0.2, -0.4, 1), (-0.2, -0.4, 1), 0.2); self.assertAlmostEqual(r[0], 1); self.assertAlmostEqual(n[1], -1)

    def test_before_the_chest_under_the_chin_and_the_hands_behind_it(self):
        for name, P in BODIES.items():
            for lens in LENSES:
                g = Q.held(P, 0.12, 0.26, lens); n, right, up = g['axes']; front = K.regions(P)[0]; self.assertLess(g['at'][2] + 0.13 * up[2], K.chin(P), name); self.assertLess(g['at'][1], front['c'][1] - front['half'][1], name)
                for s, x in (('L', 1), ('R', -1)): d = K._sub(g['tips'][s], g['at']); self.assertGreater(x * K._dot(d, right), 0.01); self.assertLess(x * K._dot(d, right), 0.06); self.assertLess(K._dot(d, n), -Q.DEEP / 2); self.assertLess(abs(K._dot(d, up)), 0.13)

    def test_a_chin_far_down_stays_free(self):
        with mock.patch.object(K, 'chin', lambda P: 0.9): g = Q.held(BODIES['mannequin'], 0.12, 0.26, LENSES[0]); self.assertLess(g['at'][2] + 0.13 * g['axes'][2][2], 0.9)

    def test_in_reach_of_both_arms_or_it_says_how_far_not(self):
        for name, P in BODIES.items():
            g = Q.held(P, 0.12, 0.26, LENSES[0]); far = max(math.dist(g['tips'][s], body.shoulder(P, s)) for s in 'LR') / P['arm']; self.assertLessEqual(far, Q.REACH[bool(P.get('rigid'))] + g['short'] / P['arm'] + 1e-6, name)
        self.assertEqual(Q.held(BODIES['mannequin'], 0.12, 0.26, LENSES[0])['short'], 0); self.assertGreater(Q.held(BODIES['mannequin'], 0.12, 0.26, LENSES[0], at=(0.0, -0.8))['short'], 0.05)

    def test_ones_own_lies_flatter_and_looks_at_the_eyes(self):
        for P in BODIES.values(): e = body.bones(P)['head'][1]; n = Q.held(P, 0.12, 0.26, e, True)['axes'][0]; self.assertGreater(n[1], 0.3); self.assertGreater(n[2], 0.5)


SCENE = """import json, os, sys; sys.path.insert(0, os.environ['KIT']); sys.path.insert(0, os.path.dirname(os.environ['KIT'])); from kit import *
from kit.output import still; from test_talk import BODIES
setup('S1', 5.0); world((1, 1, 1), 1); a, b, c = figure('ANNA'), figure('BEN'), figure('CUTE', proportions=BODIES['cute']); dog = figure('DOG', own=True, size=(0.7, 0.25, 0.5))
def refused(*x, **k):
    try: phone(*x, **k)
    except SystemExit as e: return str(e)
no = [refused(a, 'a.png')]
for f, x in ((a, -0.6), (b, 0.6), (c, 1.8)):
    for t in (0, 4.9): stand(f, t, (x, 0), 270)
    idle(f, 0, 4.9)
shot('1', 0, 3, 80, (0, -4, 1.0), (0, 0, 0.8), in_frame=[]); shot('2', 3, 5, 7, (-0.6, -4, 1.0), (-0.6, 0, 0.98), in_frame=[])
hand = lambda f, t: [tuple(bone_world(f, 'hand.' + s, t, tail=True)) for s in 'LR']; before = {t: hand(a, t) for t in (0.4, 4.8)}
p = phone(a, [(0, 'a.png'), (2.0, 'b.png')], t=0.5, until=3.5); q = phone(b, 'a.png', to='self'); r = phone(c, 'a.png'); case, one, two = (next(o for o in S.sc.objects if o.name == p.name + w) for w in ('-case', '-screen-1', '-screen-2'))
def there(t): S.sc.frame_set(F(t)); return [not o.hide_render for o in (case, one, two)]
def reach(root, f, t):
    h = hand(f, t); S.sc.frame_set(F(t)); M = root.matrix_world.inverted(); wide = next(o for o in root.children if o.name.endswith('-case')).data; w = max(v.co.x for v in wide.vertices); return [[round(x, 3) for x in M @ Vector(v)] + [round(w, 3)] for v in h]
S.sc.frame_set(F(2.5)); lens = (Vector((0, -4, 1.0)) - p.matrix_world.translation).normalized(); aim = math.degrees(lens.angle(p.matrix_world.to_3x3().col[2]))
S.sc.frame_set(F(2.5)); look = (eyes_world(b, 2.5) - q.matrix_world.translation); S.sc.frame_set(F(2.5)); own = math.degrees(look.angle(q.matrix_world.to_3x3().col[2]))
no += [refused(a, 'c.png'), refused(a, '../x.png'), refused('CARL', 'a.png'), refused(a, 'a.png', t=9), refused(a, 'a.png', to='her'), refused(a, 7), refused(dog, 'a.png')]
from kit.beauty import grey_left; bare = sorted({n for _, n in grey_left(S.sc, S.nf, {1, 30, 60, 118}) if n.startswith('phone')}); dark = [one.data.materials[0].name, two.data.materials[0].name]; sys.modules['kit.phone'].build(); from kit.phone import record
print('SAID', json.dumps(dict(no=no, bare=bare, swapped=[o.data.materials[0].name != d for o, d in zip((one, two), dark)], seen=[there(t) for t in (0.4, 1.6, 2.5, 4.0)], hands={'ANNA': reach(p, a, 1.6), 'BEN': reach(q, b, 0.0), 'CUTE': reach(r, c, 2.0)}, aim=aim, own=own, back=max(math.dist(x, y) for t in before for x, y in zip(before[t], hand(a, t))), record=record(), painted=[len(o.data.materials) for o in (one, two)])))
"""


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); os.makedirs(os.path.join(t.name, 'previz'))
        with open(os.path.join(t.name, 'previz', 'film.json'), 'w') as fh: json.dump(dict(title='T', prefix='T', ratio='9:16', fps=24, res=216, cast=dict(ANNA=dict(height=1.6), BEN=dict(height=1.6))), fh)
        import struct, zlib
        chunk = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
        for n, c in (('a', b'\xff\x40\x40'), ('b', b'\x40\x40\xff')):
            with open(os.path.join(t.name, n + '.png'), 'wb') as fh: fh.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 9, 19, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress((b'\0' + c * 9) * 19)) + chunk(b'IEND', b''))
        with open(os.path.join(t.name, 'S1.py'), 'w') as fh: fh.write(SCENE)
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(t.name, 'S1.py'), '--', '--film', t.name], env=dict(os.environ, KIT=HERE, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
        cls.log = r.stdout + r.stderr; line = next((x for x in cls.log.split('\n') if x.startswith('SAID ')), None); cls.said = json.loads(line[5:]) if line else None

    def setUp(self): self.assertIsNotNone(self.said, self.log[-3000:])

    def test_it_comes_changes_and_goes(self): self.assertEqual(self.said['seen'], [[False] * 3, [True, True, False], [True, False, True], [False] * 3]); self.assertEqual(self.said['painted'], [1, 1])

    def test_a_finished_take_finds_nothing_grey_on_it(self): self.assertEqual((self.said['bare'], self.said['swapped']), ([], [True, True]))

    def test_a_hand_is_behind_it_on_either_side(self):
        for n, (left, right) in self.said['hands'].items():
            for x, y, z, w in (left, right): self.assertLess(z, 0, n); self.assertLess(abs(x), w + 0.14, n); self.assertLess(abs(y), 2.4 * w, n)
            self.assertLess(left[0] * right[0], 0, n)

    def test_the_screen_is_turned_to_the_lens_or_to_its_own_eyes(self): self.assertLess(self.said['aim'], 8); self.assertLess(self.said['own'], 25)

    def test_before_and_after_the_hands_do_what_they_did(self): self.assertLess(self.said['back'], 1e-4)

    def test_the_take_says_what_is_on_it(self): r = self.said['record'][0]; self.assertEqual((r['who'], [s['picture'] for s in r['screens']], r['t']), ('ANNA', ['a.png', 'b.png'], [1.05, 3.5]))

    def test_a_shot_that_cuts_it_is_named(self): self.assertRegex(self.log, r'WARN phone\(\): shot 2 cuts the phone of ANNA')

    def test_what_makes_no_sense_is_refused_in_a_line(self):
        for line, why in zip(self.said['no'], ('say it after the shots', 'no picture c.png', 'no picture ../x.png', 'there is no CARL', 'a second of the scene', "'us' or 'self'", 'a list of (second, path)', 'has no hands'), strict=True): self.assertIn('phone(): ', line or ''); self.assertIn(why, line)


if __name__ == '__main__': unittest.main()
