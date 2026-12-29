"""Offline tests of the thought bubble's place and timing, kit/bubble.py's plain half: over the head and off every face, inside the safe part of the
picture, several together in one cut, and left out rather than cut.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_bubble.py [-v]
The places and the timing need no Blender: the heads are made up here. What a bubble holds is looked at in one (InBlender), where there is one."""
import json, math, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import bubble as B

HERE = os.path.dirname(os.path.abspath(__file__)); BLENDER = next((p for p in (os.environ.get('BLENDER_BIN'), '/Applications/Blender.app/Contents/MacOS/Blender', shutil.which('blender')) if p and os.path.isfile(p)), None)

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

    def test_it_does_not_shake_with_the_head(self):
        h = [(l + d, r + d, t + d) for i, (l, r, t) in enumerate(head(0.5, 0.5)) for d in [0.012 * (-1) ** i]]; w = want('A'); at = B.lay({'A': h}['A'], w['wide'], w['high'], w['gap'], 1.0, 0.3)
        jerk = lambda v: max(abs(a - 2 * b + c) for a, b, c in zip(v, v[1:], v[2:])); self.assertLess(jerk([p[0] for p in at]), 0.1 * jerk([(l + r) / 2 for l, r, _ in h]))

    def test_a_neighbour_who_moves_fast_is_seen_on_every_frame(self):
        dash = head(0.9, 0.5); dash[21] = (0.45, 0.75, 0.2); heads = {'A': head(0.4, 0.5), 'B': dash}; w = [want('A')]; got, _ = B.fits(w, heads)
        if got: self.sound(w, heads, got)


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


SCENE = """import json, os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *
from kit import cameras; from mathutils import Vector
setup('S1', 4.0); a, b = figure('ANNA'), figure('BEN'); world((1, 1, 1), 1)
for f, x in ((a, -0.5), (b, 0.5)): stand(f, 0, (x, 0), 270); stand(f, 3.9, (x + 0.15, 0), 300)
gift = prop_box('GIFT', (0.3, 0.3, 0.3)); setmat(gift.children[0], mat('red', (0.7, 0.05, 0.08)))
c = bpy.data.curves.new('HI', 'FONT'); c.body = 'HI'; c.size = 0.12; c.align_x = 'CENTER'; c.materials.append(mat('red')); hi = bpy.data.objects.new('HI', c); S.sc.collection.objects.link(hi); hi.parent = gift; point('GLOW', (0, 0, 0), 5); glow = bpy.data.objects['GLOW']; glow.parent = gift
bubble(a, gift, t=0.3); bubble(a, 'empty', t=1.2); bubble(a, gift, t=2.0); bubble(b, gift, t=0.3); bubble(b, 'wide.png', t=2.5, blur=0.5)
shot('1', 0, 4, 63, (0, -3.2, 1.2), (0.1, 0, 1.1), in_frame=['ANNA', 'BEN'], move=dict(pos=(0.8, -2.4, 1.1))); shot_plan(); first = {o.name: o.hide_render for o in (gift.children[0], hi, glow)}
from kit.bubble import build
out = build(); seen = lambda o: not o.hide_render; say = {}; lens = S.sc.camera = cam('1')
for t in (0.1, 0.9, 1.6, 2.4, 3.8):
    S.sc.frame_set(F(t)); V_ = lens.matrix_world.inverted(); at = lambda o: V_ @ (sum((o.matrix_world @ Vector(q) for q in o.bound_box), Vector()) / 8); flat = lambda p: (p.x / -p.z, p.y / -p.z); say[t] = {}
    for n in ('ANNA', 'BEN'):
        body = next(o for o in S.sc.objects if o.name.startswith('bubble-%s-1-paper' % n)); wide = body.scale[0] / -at(body).z; mine = [o for o in body.parent.children_recursive if o != body and not o.name.startswith('bubble-%s-1-dot' % n) and seen(o)]
        say[t][n] = [dict(kind=o.type, off=max(abs(p - q) for p, q in zip(flat(at(o)), flat(at(body)))) / wide, size=o.dimensions.x / -at(o).z / wide, shape=o.scale.y / o.scale.x, shadow=o.visible_shadow) for o in mine if o.type != 'EMPTY']
    say[t]['loose'] = [o.name for o in S.sc.objects if seen(o) and o.type in ('FONT', 'LIGHT') and not (o.parent and o.parent.parent)]
print('SAID', json.dumps(dict(first=first, out=out, say=say)))
"""


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    """one thing that two characters think of, and one of them twice; then a blurry picture"""
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); os.makedirs(os.path.join(t.name, 'previz')); from PIL import Image; Image.new('RGB', (80, 40), (60, 90, 200)).save(os.path.join(t.name, 'wide.png'))
        with open(os.path.join(t.name, 'previz', 'film.json'), 'w') as fh: json.dump(dict(title='T', prefix='T', ratio='9:16', fps=24, res=216, cast=dict(ANNA=dict(height=1.0), BEN=dict(height=1.0))), fh)
        with open(os.path.join(t.name, 'S1.py'), 'w') as fh: fh.write(SCENE)
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(t.name, 'S1.py'), '--', '--film', t.name], env=dict(os.environ, KIT=HERE, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
        cls.log = r.stdout + r.stderr; line = next((x for x in cls.log.split('\n') if x.startswith('SAID ')), None); cls.said = json.loads(line[5:]) if line else None

    def setUp(self): self.assertIsNotNone(self.said, self.log[-3000:]); self.say = self.said['say']

    def test_the_same_thing_again_is_there_each_time_and_as_large(self):
        for t, n in (('0.9', 'ANNA'), ('0.9', 'BEN'), ('2.4', 'ANNA'), ('2.4', 'BEN'), ('3.8', 'ANNA')):
            box = [q for q in self.say[t][n] if q['kind'] == 'MESH']; self.assertEqual(len(box), 1, (t, n, self.say[t][n])); self.assertGreater(box[0]['size'], 0.35, (t, n))
        self.assertEqual([self.say[t]['ANNA'] for t in ('0.1', '1.6')], [[], []], 'nothing before it comes, and nothing in an empty one')

    def test_it_stays_in_the_middle_while_head_and_camera_move(self):
        off = [q['off'] for t in ('0.9', '2.4', '3.8') for n in ('ANNA', 'BEN') for q in self.say[t][n] if q['kind'] == 'MESH']; self.assertEqual(len(off), 6); self.assertLess(max(off), 0.06)

    def test_what_hangs_on_it_comes_and_goes_with_it_and_throws_no_shadow(self):
        self.assertEqual(set(self.said['first'].values()), {True}, 'hidden till its bubble comes'); self.assertEqual([q['loose'] for q in self.say.values()], [[]] * 5)
        for t, n in (('0.9', 'ANNA'), ('0.9', 'BEN'), ('2.4', 'ANNA')): self.assertEqual(sorted(q['kind'] for q in self.say[t][n]), ['FONT', 'LIGHT', 'MESH'], (t, n)); self.assertFalse(any(q['shadow'] for q in self.say[t][n] if q['kind'] != 'LIGHT'))

    def test_a_blurry_picture_keeps_its_shape(self):
        q, = self.say['3.8']['BEN']; self.assertAlmostEqual(q['shape'], 1.0, 3)


if __name__ == '__main__':
    unittest.main()
