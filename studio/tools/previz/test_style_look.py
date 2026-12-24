"""Offline tests of the look's rules, kit/style.py (#17): no key of a style's materials, lighting or render is passed over, what
is refused, how the light is set, how whites are found and balanced, and the skin behind a face mesh's drawing. What needs
Blender is checked by look_check.py's stills.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_style_look.py [-v]"""
import copy, os, re, sys, unittest
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE]
from kit import cast
from kit import style as look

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

    def test_the_rim_is_stronger_before_the_dark(self):
        rim = [look.levels(CUTE, dict(behind=b))['rim'] for b in (0.0, 0.5, 1.0)]
        self.assertEqual(rim, sorted(rim, reverse=True)); self.assertEqual(look.levels(CUTE)['rim'], CUTE['materials']['toon']['rim'])

    def test_flat_is_darker_before_the_bright(self):
        key = [look.levels(BLOCKY, dict(behind=b))['key'] for b in (0.05, 0.25, 0.9)]
        self.assertEqual(key[0], look.levels(BLOCKY)['key']); self.assertEqual(key[0], key[1]); self.assertAlmostEqual(key[2] / key[0], 1 - look.DIM)
        self.assertEqual(look.levels(CUTE, dict(behind=0.9))['lit'], look.levels(CUTE)['lit'])

    def test_the_key_stays_beside_a_talking_face(self):
        near = lambda got, want: self.assertTrue(all(abs(look.between(a, b)) < 0.01 for a, b in zip(got, want)), (got, want))
        near(look.faced(300, 270, [270]), (300, 270))                       # near enough: as it came
        near(look.faced(199, 248, [270, 268, 272]), (270 - look.MOST, 270)); near(look.faced(350, 292, [270]), (270 + look.MOST, 270))
        near(look.faced(10, 0, [350, 355, 345]), (10, 350))                 # across north
        near(look.faced(330, 270, [200, 340]), (330, 270)); near(look.faced(330, 270, [90]), (330, 270)); near(look.faced(330, 270, []), (330, 270))   # two who face each other, a back, nobody

    def test_the_key_takes_the_backgrounds_colour(self):
        L = look.levels(BLOCKY, dict(rgb=[1.0, 0.8, 0.6], fill=[0.2, 0.4, 1.0])); self.assertEqual(L['tint'], [1.0, 0.8, 0.6])
        self.assertGreater(L['sky'][2] / L['sky'][0], 1.0); self.assertEqual(look.levels(BLOCKY)['tint'], [1.0, 1.0, 1.0])


class Frozen(unittest.TestCase):
    def test_an_older_style_is_told_of(self):
        old = style(version=CUTE['version'] - 1, materials__white_balance=0); got = look.newer_style(old, 'films/a')
        self.assertEqual((got['version'], got['changed']), (CUTE['version'], ['materials.white_balance 0, now %s' % CUTE['materials']['white_balance']]))
        self.assertEqual(got['command'], '.venv/bin/python tools/blender/style.py copy --film films/a --replace')
        for s in (CUTE, style(version=CUTE['version'] - 1), style(id='no-such-style', version=1)): self.assertIsNone(look.newer_style(s))


class Whites(unittest.TestCase):
    CREAM, SKIN, NAVY = (0.99, 0.85, 0.64), (0.95, 0.58, 0.40), (0.1, 0.12, 0.3)

    def out(self, rgb, gains): return [look.srgb(min(1.0, look.linear(c) * g)) for c, g in zip(rgb, gains)]

    def test_cream_goes_to_white_and_skin_stays_skin(self):
        g = look.balance([self.CREAM] * 40 + [self.SKIN] * 60, 0.7); cream, skin = self.out(self.CREAM, g), self.out(self.SKIN, g)
        self.assertGreater(min(cream), 0.8); self.assertLess(min(skin), 0.62); self.assertEqual(g[0], 1.0)

    def test_nothing_to_balance(self):
        for texels, amount in (([self.SKIN] * 50 + [self.NAVY] * 50, 0.7), ([self.CREAM] * 100, 0), ([self.SKIN] * 98 + [self.CREAM] * 2, 0.7), (np.zeros((0, 3)), 0.7)):
            self.assertEqual(look.balance(texels, amount), [1.0, 1.0, 1.0])


class Drawing(unittest.TestCase):
    def cell(self):
        """a lid's image: skin that grows redder to the right, specks of the eye, a dark lash line"""
        c = np.ones((64, 64, 4), np.float32); c[..., :3] = (0.9, 0.65, 0.5); c[..., 0] += np.linspace(0, 0.08, 64); c[20:23, 12:15, :3] -= 0.12; c[31:34, 12:52, :3] = (0.1, 0.06, 0.08); return c

    def test_specks_go_and_the_line_stays(self):
        c = self.cell(); drawn = look.clean(c); self.assertLess(abs(c[21, 13, :3] - (0.9 + 0.08 * 13 / 63, 0.65, 0.5)).max(), 0.02)
        self.assertLess(c[32, 32, :3].max(), 0.15); self.assertGreater(drawn[32, 32], 0.99); self.assertEqual(drawn[21, 13], 0)

    def test_it_fades_out_round(self):
        c = self.cell(); look.clean(c); self.assertEqual((c[0, 0, 3], c[63, 63, 3]), (0, 0)); self.assertEqual(c[32, 32, 3], 1)

    def test_a_wider_lid_keeps_its_drawing(self):
        c = self.cell(); drawn = look.clean(c, 1.25); across = np.where(drawn[32] > 0.5)[0]; self.assertAlmostEqual((across.max() - across.min() + 1) * 1.25, 40, delta=3)
        self.assertGreater(c[32, 4, 3], 0.9)

    def test_even_leaves_the_odd_ones_out(self):
        x = np.linspace(0, 1, 40); X = np.stack([np.ones(40), x], -1); Y = (2 + 3 * x)[:, None]; Y[::9] += 5
        self.assertTrue(np.allclose(look.even(X, Y)[:, 0], (2, 3), atol=1e-6))


if __name__ == '__main__': unittest.main()
