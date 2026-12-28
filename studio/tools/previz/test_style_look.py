"""Offline tests of the look's rules, kit/style.py (#17): no key of a style's materials, lighting or render is passed over, what
is refused, how the light is set, how whites are found and balanced, what colour a material has, the skin behind a face mesh's
drawing, and the numbers of a still (kit/stills.py). style_check.py reads the look back in Blender; look_check.py's stills show it.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_style_look.py [-v]"""
import copy, os, re, sys, unittest
from types import SimpleNamespace
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(STUDIO, 'tools', 'blender')]
from kit import cast, stills
from kit import style as look
import mouths

styles = cast._model().styles
CUTE, BLOCKY = (styles.load(s) for s in ('cute', 'blocky'))


def style(base=CUTE, **keys):
    """a style with keys changed: materials__shader='flat'"""
    s = copy.deepcopy(base)
    for k, v in keys.items():
        *path, last = k.split('__'); at = s
        for p in path: at = at[p]
        at[last] = v
    return s


def lum(c): return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


class Keys(unittest.TestCase):
    def test_every_key_is_read(self):
        src = ''.join(open(os.path.join(HERE, 'kit', f), encoding='utf-8').read() for f in ('style.py', 'beauty.py')).replace("'samples_' + level", "['samples_draft'] ['samples_final']")
        def keys(block, at=''):
            for k, v in block.items(): yield k; yield from keys(v) if isinstance(v, dict) else ()
        for block in ('materials', 'lighting', 'render'):
            for k in keys(styles.DEFAULTS[block]): self.assertRegex(src, r"\['%s'\]" % re.escape(k), '%s.%s is in the schema and the look never reads it' % (block, k))

    def test_refused_by_name(self):
        self.assertEqual([look.refusals(s) for s in (CUTE, BLOCKY, style(render__view_transform='AgX', render__look='AgX - Punchy'))], [[], [], []])
        for s, key in ((style(render__look='AgX - Punchy'), 'render.look'), (style(render__view_transform='AgX', render__look='Punchy'), 'render.look')):
            self.assertEqual(len(look.refusals(s)), 1); self.assertIn(key, look.refusals(s)[0])

    def test_keys_without_effect_are_named(self):
        self.assertEqual(look.unused(CUTE), [])
        self.assertEqual(look.unused(BLOCKY), ['materials.toon', 'materials.outline.width_px', 'materials.outline.color'])
        self.assertIn('materials.white_balance', look.unused(style(materials__shader='principled')))
        self.assertEqual([look.unused(style(materials__outline__redraw=3, materials__outline__uneven=u)) for u in (0, 0.5)], [['materials.outline.redraw'], []])      # (an even line is the same, drawn again)


class Drawn(unittest.TestCase):
    def test_only_the_word_itself_names_a_part(self):
        for name, part in (('line', 'line'), ('line-arm', 'line'), ('line.001', 'line'), ('ink_eye', 'ink'), ('ink', 'ink'), ('Line green shirt', ''), ('Line', ''), ('linen', ''), ('line green', ''), ('pink', ''), ('', '')): self.assertEqual(look.part_of(name), part, name)


class Light(unittest.TestCase):
    def test_a_face_to_the_lens_is_lit_a_little_under_white(self):
        for rig, r in look.RIGS.items():
            for fill in (0.0, 0.5, 1.0):
                for turn in (None, 0, -36):
                    L = look.levels(style(BLOCKY, lighting__rig=rig, lighting__fill_ratio=fill), turn=turn); front = np.cos(np.radians(r['up'])) * np.cos(np.radians(r['side'] if turn is None else turn))
                    self.assertAlmostEqual(L['key'] * front + L['ambient'], look.LIT, places=6)
        self.assertTrue(all(c <= look.LIT + 1e-9 for c in look.levels(CUTE, dict(rgb=[4.0, 3.0, 2.0]))['lit']))

    def test_the_toon_shadow_is_a_tint_of_the_light(self):
        L = look.levels(CUTE); self.assertLess(lum(L['dark']), 0.75 * lum(L['lit'])); self.assertGreater(L['dark'][2], L['dark'][1])
        self.assertGreater(lum(look.levels(style(lighting__fill_ratio=1.0))['dark']), lum(L['dark']))

    def test_the_rim_has_its_own_colour_on_top_of_the_lights(self):
        warm = style(materials__toon__rim_color=[1.0, 0.8, 0.5]); self.assertEqual(look.levels(CUTE)['rim_tint'], [0.95] * 3); np.testing.assert_allclose(look.levels(warm, dict(rgb=[0.5, 1.0, 1.0]))['rim_tint'], [0.475, 0.76, 0.475])
        self.assertEqual(look.levels(warm)['lit'], look.levels(CUTE)['lit'], 'only the rim'); self.assertEqual(look.unused(warm), [])
        self.assertEqual(look.unused(style(materials__toon__rim_color=[1.0, 0.8, 0.5], materials__toon__rim=0)), ['materials.toon.rim_color'])

    def test_how_much_of_the_backdrops_colour_the_light_takes(self):
        sky = dict(rgb=[0.6, 0.8, 1.0], fill=[0.3, 0.6, 1.0]); all_, half, none = (look.levels(style(lighting__backdrop_tint=k), sky) for k in (1.0, 0.5, 0.0))
        self.assertEqual(all_['tint'], [0.6, 0.8, 1.0]); np.testing.assert_allclose(half['tint'], [0.8, 0.9, 1.0]); self.assertEqual(none['tint'], [1.0] * 3); self.assertEqual(len(set(none['lit'])), 1, 'white is white')
        self.assertLess(all_['dark'][0], none['dark'][0]); self.assertEqual(look.levels(style(lighting__backdrop_tint=0.0))['tint'], look.levels(CUTE)['tint'])

    def test_the_rim_is_stronger_before_the_dark(self):
        rim = [look.levels(CUTE, dict(behind=b))['rim'] for b in (0.0, 0.5, 1.0)]
        self.assertEqual(rim, sorted(rim, reverse=True)); self.assertEqual(look.levels(CUTE)['rim'], CUTE['materials']['toon']['rim'])

    def test_flat_is_darker_before_the_bright(self):
        key = [look.levels(BLOCKY, dict(behind=b))['key'] for b in (0.05, 0.25, 0.9)]
        self.assertEqual(key[0], look.levels(BLOCKY)['key']); self.assertEqual(key[0], key[1]); self.assertAlmostEqual(key[2] / key[0], 1 - look.DIM)
        self.assertEqual(look.levels(CUTE, dict(behind=0.9))['lit'], look.levels(CUTE)['lit'])

    def test_the_key_stays_beside_a_talking_face(self):
        def near(way, lens, faces, at, off):
            got = look.faced(way, lens, faces); self.assertTrue(abs(look.between(got[0], at)) < 0.01 and abs(got[1] - off) < 0.01, (got, at, off))
        near(300, 270, [270], 300, 30)                          # near enough: as it came
        near(199, 248, [270], 270 - look.MOST, look.MOST); near(10, 0, [330], 330 + look.MOST, look.MOST)       # (across north)
        near(200, 270, [250, 290], 254, look.MOST)              # two, and one light that is near both
        near(304, 90, [0, 180], 90, 90); near(304, 270, [225, 315], 270, 45)       # nobody can be near both: the cameras' side, alike
        near(330, 270, [], 330, 60)                             # no face seen: as it came

    def test_a_warm_backdrop_does_not_blow_skin_out(self):
        for light in (None, dict(rgb=[1.0, 0.85, 0.75], fill=[1.0, 0.59, 0.4]), dict(rgb=[0.8, 0.9, 1.0], fill=[0.4, 0.7, 1.0])):
            L = look.levels(BLOCKY, light); front = np.cos(np.radians(36)) * np.cos(np.radians(32)); self.assertLessEqual(L['key'] * front * L['tint'][0] + L['ambient'] * L['sky'][0], look.LIT + 1e-9)

    def test_the_key_takes_the_backgrounds_colour(self):
        L = look.levels(BLOCKY, dict(rgb=[1.0, 0.8, 0.6], fill=[0.2, 0.4, 1.0])); self.assertEqual(L['tint'], [1.0, 0.8, 0.6])
        self.assertGreater(L['sky'][2] / L['sky'][0], 1.0); self.assertEqual(look.levels(BLOCKY)['tint'], [1.0, 1.0, 1.0])


class Frozen(unittest.TestCase):
    def test_an_older_style_is_told_of(self):
        old = style(version=CUTE['version'] - 1, materials__white_balance=0); got = look.newer_style(old, 'films/a')
        self.assertEqual((got['version'], got['changed']), (CUTE['version'], ['materials.white_balance 0, now %s' % CUTE['materials']['white_balance']]))
        self.assertEqual(got['command'], '.venv/bin/python tools/blender/style.py copy --film films/a --replace')
        self.assertIn("--film 'my films/a' --replace", look.newer_style(old, 'my films/a')['command'])
        for s in (CUTE, style(version=CUTE['version'] - 1), style(id='no-such-style', version=1)): self.assertIsNone(look.newer_style(s))


class Whites(unittest.TestCase):
    CREAM, SKIN, NAVY = (0.99, 0.85, 0.64), (0.95, 0.58, 0.40), (0.1, 0.12, 0.3)

    def out(self, rgb, gains): return [look.srgb(min(1.0, look.linear(c) * g)) for c, g in zip(rgb, gains)]

    def test_cream_goes_to_white_and_skin_stays_skin(self):
        g = look.balance([self.CREAM] * 40 + [self.SKIN] * 60, 0.7); cream, skin = self.out(self.CREAM, g), self.out(self.SKIN, g)
        self.assertGreater(min(cream), 0.8); self.assertLess(min(skin), 0.62); self.assertEqual(g[0], 1.0)

    def test_skin_is_no_cloth(self):
        rng = np.random.default_rng(1)
        def skin(h, n=2000): c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]); return np.clip(c * rng.uniform(0.8, 1, (n, 1)) * np.c_[np.ones(n), 1 - rng.uniform(0, 0.08, n), 1 - rng.uniform(0, 0.16, n)], 0, 1)
        for h in ('FFDBAC', 'FFE0BD', 'FADCC8', 'EB958C'):       # light and warm skins (the last is the X Bot's), with their shades
            t = skin(h); tone = np.median(t, axis=0); self.assertEqual(look.balance(np.r_[t, [self.NAVY] * 2000], 0.7, tone), [1.0, 1.0, 1.0], h)
            white = look.balance(np.r_[t, [(0.98, 0.98, 0.97)] * 2000], 0.7, tone); self.assertLess(max(white), 1.2, h)          # a white shirt beside it
        baker = [(0.99, 0.81, 0.64)] * 40 + [(0.93, 0.57, 0.38)] * 60; self.assertEqual(look.balance(baker, 0.7, (0.93, 0.57, 0.38)), look.balance(baker, 0.7))      # the baker's cloth, as before
        self.assertEqual(look.balance([(0.93, 0.58, 0.67)] * 50 + [self.NAVY] * 50, 0.7), [1.0, 1.0, 1.0])      # a pink bow

    def test_skin_keeps_its_warmth_beside_cream(self):
        tone = np.array((0.98, 0.86, 0.78)); g = look.balance(np.r_[[tone] * 50, [(0.99, 0.80, 0.55)] * 50], 0.7, tone); a, b = look.oklab(tone)[1:], look.oklab(self.out(tone, g))[1:]
        self.assertGreaterEqual(b @ a, look.WARM * (a @ a) - 1e-6)

    def test_nothing_to_balance(self):
        for texels, amount in (([self.SKIN] * 50 + [self.NAVY] * 50, 0.7), ([self.CREAM] * 100, 0), ([self.SKIN] * 98 + [self.CREAM] * 2, 0.7), (np.zeros((0, 3)), 0.7)):
            self.assertEqual(look.balance(texels, amount), [1.0, 1.0, 1.0])


class Drawing(unittest.TestCase):
    def cell(self):
        """a lid's image: skin that grows redder to the right, a speck of the eye (a cell of the face map, drawn large: no sharp edge), a dark lash line"""
        c = np.ones((64, 64, 4), np.float32); c[..., :3] = (0.9, 0.65, 0.5); c[..., 0] += np.linspace(0, 0.08, 64); y, x = np.mgrid[:64, :64]; c[..., :3] -= 0.12 * np.clip(1 - np.hypot(y - 21, x - 13) / 6, 0, 1)[..., None]; c[31:34, 12:52, :3] = (0.1, 0.06, 0.08); return c

    def test_specks_go_and_the_line_stays(self):
        c = self.cell(); drawn = look.clean(c); self.assertLess(abs(c[21, 13, :3] - (0.9 + 0.08 * 13 / 63, 0.65, 0.5)).max(), 0.02)
        self.assertLess(c[32, 32, :3].max(), 0.15); self.assertGreater(drawn[32, 32], 0.99); self.assertEqual(drawn[21, 13], 0)

    def test_a_mouth_keeps_its_colours_on_any_skin(self):
        """The tongue on a chin as red as itself, the line and the black inside on dark skin or a beard: all of it is the drawing. Nothing
        outside its line is"""
        beard = np.ones((128, 256, 3)) * (0.99, 0.67, 0.42); beard[64:] = (0.30, 0.17, 0.10)
        for name, skin in dict(pale=(0.98, 0.88, 0.82), orange=(0.99, 0.67, 0.42), chin=(0.88, 0.53, 0.35), brown=(0.50, 0.32, 0.22), dark=(0.26, 0.16, 0.11), beard=beard).items():
            for shape in mouths.LETTERS.lower():
                c, other = (mouths.draw(shape, 'smooth', back, (0.12, 0.08, 0.10)).astype(np.float32) for back in (skin, (np.asarray(skin) + 0.5) % 1)); drawing = np.abs(c - other)[..., :3].max(-1) < 0.004
                was = c.copy(); drawn = look.clean(c)
                with self.subTest(skin=name, shape=shape):
                    self.assertLess(np.abs(c - was)[drawing][:, :3].max(), 0.01); self.assertTrue((drawn[drawing] > 0.99).all()); self.assertEqual(drawn[2:8].max(), 0)
                    if name == 'beard': self.assertLess(np.abs(c - was)[..., :3].max(), 0.01)        # skin and beard as they are: no plane across both

    def test_it_fades_out_round(self):
        c = self.cell(); look.clean(c); self.assertEqual((c[0, 0, 3], c[63, 63, 3]), (0, 0)); self.assertEqual(c[32, 32, 3], 1)

    def test_a_wider_lid_keeps_its_drawing(self):
        c = self.cell(); drawn = look.clean(c, 1.25); across = np.where(drawn[32] > 0.5)[0]; self.assertAlmostEqual((across.max() - across.min() + 1) * 1.25, 40, delta=3)
        self.assertGreater(c[32, 4, 3], 0.9)

    def test_even_leaves_the_odd_ones_out(self):
        x = np.linspace(0, 1, 40); X = np.stack([np.ones(40), x], -1); Y = (2 + 3 * x)[:, None]; Y[::9] += 5
        self.assertTrue(np.allclose(look.even(X, Y)[:, 0], (2, 3), atol=1e-6))


class Socket:
    """a stand-in for a colour or number socket: its value, and the node it comes from"""
    def __init__(self, value=(0, 0, 0, 1), node=None): self.default_value = value; self.links = [SimpleNamespace(from_node=node, from_socket=None)] if node else []


class Colour(unittest.TestCase):
    PICTURE = SimpleNamespace(type='TEX_IMAGE', name='t', image=SimpleNamespace(size=(4, 4)), inputs=[])
    def mix(self, a, b, f=1.0, how='MULTIPLY'): return Socket(node=SimpleNamespace(type='MIX', name='m', data_type='RGBA', blend_type=how, inputs=[Socket(f), *[Socket()] * 5, a, b]))

    def test_a_tint_is_read_through(self):
        tint, image = Socket((0.9, 0.5, 0.2, 1)), Socket(node=self.PICTURE)
        for s, want in ((image, (1, 1, 1)), (self.mix(image, tint), (0.9, 0.5, 0.2)), (self.mix(tint, image), (0.9, 0.5, 0.2)), (self.mix(image, tint, 0.5), (0.95, 0.75, 0.6))):
            got = look.colour_of(s); self.assertIs(got[0], self.PICTURE.image); self.assertTrue(np.allclose(got[1], want), got)
        self.assertEqual(look.colour_of(tint), (None, (0.9, 0.5, 0.2)))
        self.assertIs(look.colour_of(Socket(node=SimpleNamespace(type='GAMMA', name='g', inputs=[image])))[0], self.PICTURE.image)

    def test_what_cannot_be_read_is_unknown(self):
        noise = Socket(node=SimpleNamespace(type='TEX_NOISE', name='n', inputs=[])); lost = Socket(node=SimpleNamespace(type='TEX_IMAGE', name='l', image=None, inputs=[]))
        for s in (noise, lost, self.mix(noise, Socket((1, 1, 1, 1)))): self.assertEqual(look.colour_of(s), (None, None)); self.assertIsNone(look.Texture(s).at(0, 0))


class Alpha(unittest.TestCase):
    def test_a_masks_alpha_is_worked_out(self):
        """a glTF's alphaMode MASK: 1 - (alpha < 0.5), on a picture clear in its lower half"""
        px = np.ones((4, 4, 4), np.float32); px[:2, :, 3] = 0.2; image = SimpleNamespace(size=(4, 4), channels=4, pixels=SimpleNamespace(foreach_get=lambda out: out.__setitem__(slice(None), px.ravel()))); where = np.array([(0.5, 0.1), (0.5, 0.9)])
        def link(node, name='Value'): return SimpleNamespace(default_value=0.0, links=[SimpleNamespace(from_node=node, from_socket=SimpleNamespace(name=name))])
        def sum_(op, a, b): return SimpleNamespace(type='MATH', operation=op, inputs=[a, b])
        alpha = link(SimpleNamespace(type='TEX_IMAGE', image=image), 'Alpha'); mask = link(sum_('SUBTRACT', Socket(1.0), link(sum_('LESS_THAN', alpha, Socket(0.5)))))
        self.assertTrue(np.allclose(look.number_at(alpha, where), (0.2, 1), atol=0.01)); self.assertTrue(np.allclose(look.number_at(mask, where), (0, 1)))
        self.assertIsNone(look.number_at(link(SimpleNamespace(type='TEX_NOISE')), where)); self.assertTrue(np.allclose(look.number_at(Socket(0.25), where), 0.25))


class Stills(unittest.TestCase):
    """the check's numbers on drawn stills: an oval head on two halves of background"""
    HEAD, BLUE = (0.8, 0.6, 0.5), (0.1, 0.2, 0.4)

    def still(self, left, right, ink=0.0):
        W, H = 270, 480; px = np.zeros((H, W, 3)); px[:, :W // 2] = left; px[:, W // 2:] = right; what = np.zeros((H, W), int); y, x = np.mgrid[0:H, 0:W]; r = np.hypot((x - W / 2 + 0.5) / 80, (y - 300) / 110)
        if ink: px[r < 1 + ink / 80] = (0.12, 0.08, 0.1); what[r < 1 + ink / 80] = -1
        px[r < 1] = self.HEAD; what[r < 1] = 2; what[(r < 1) & (np.hypot(x - W / 2, y - 280) < 40)] = 3; f = what == 3; px[f] = (0.8, 0.55, 0.45); px[f & ((x // 3 + y // 3) % 2 == 0)] = (0.75, 0.5, 0.4)
        n = stills.measure(px, what); n.update(chin=0.64, top=0.1); return n, stills.verdict(n, True)

    def test_every_side_must_stand_off(self):
        self.assertEqual(self.still(self.BLUE, self.BLUE)[1], [])
        n, bad = self.still(self.HEAD, self.BLUE); self.assertEqual(n['side'], 'left'); self.assertEqual(len(bad), 1); self.assertIn('left side', bad[0])

    def test_an_ink_line_is_neither_head_nor_background(self):
        for back in (self.HEAD, self.BLUE, (0.6, 0.75, 0.7)):
            plain, inked = self.still(back, back)[0], self.still(back, back, ink=2.5)[0]; self.assertAlmostEqual(plain['edge'], inked['edge'], places=3); self.assertAlmostEqual(plain['edge_light'], inked['edge_light'], places=3)
        self.assertIn('melts', self.still(self.HEAD, self.HEAD, ink=2.5)[1][0])

    def test_a_face_drawn_without_light_cannot_burn(self):
        yellow, pale, eye = np.array([1.0, 0.86, 0.1]), np.array([0.98, 0.9, 0.85]), np.array([1.0, 1.0, 1.0]); flat = [(yellow, True)] * 50 + [(np.zeros(3), True)] * 13; lit = [(pale, False)] * 45 + [(eye, True)] * 18
        self.assertEqual([stills.unlit(s, look.tone_of(s)) for s in (flat, lit)], [True, False]); self.assertFalse(stills.unlit([], look.tone_of([]))); np.testing.assert_array_equal(look.tone_of(flat), yellow)
        self.HEAD = tuple(yellow); px = np.ones((48, 27, 3)) * yellow; what = np.full((48, 27), 3); self.assertEqual([stills.measure(px, what, w)['blown'] for w in (True, False)], [0.0, 1.0])

    def test_a_calm_background_is_never_too_busy(self):
        self.assertEqual([stills.white(c) for c in ((1.0, 1.0, 1.0), (0.96, 0.97, 0.95), (1.0, 0.9, 0.8), None)], [True, True, False, False])
        n = dict(blown=0.0, edge=0.2, edge_light=0.2, side='left', detail=1.4, busy=0.0005, chin=0.6, top=0.1); self.assertEqual(stills.verdict(n, True), []); self.assertEqual(len(stills.verdict({**n, 'busy': 0.03}, True)), 1)


if __name__ == '__main__': unittest.main()
