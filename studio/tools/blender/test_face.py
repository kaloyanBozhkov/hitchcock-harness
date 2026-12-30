"""Offline tests of face.py's rules and its numpy core, face_find.py and mouths.py (#15): the features on synthetic face
maps (two eyes and a mouth, a mouth off the centre line, a blank face that falls back to the ratio, noise that is no
feature, a moustache band too wide to be a mouth, brows right over the eyes); the images' sizes, their order (the X
cue's first) and labels, the backing (opaque for pixel art, feathered for smooth), an owner's image over it, the lids'
images; face-front.png's drawing; the refusals (a prop, a locked library version, an unrigged version, a rig of your
own, a path C version without its rest correction, a face already set, mouth bone, an image name the art set cannot
draw); path C's head bone (#106: the rig's own, from check/rig.json); the route and the record,
which model.py checks; the shape-key route (#89): the face maps (each loads, maps every cue, and its record passes
model.py), the match (the order, --keys, keys no map matches named with what the nearest misses, a map's strip: a VRoid
file's prefixed names), the mixes without the keys the mesh lacks, the blink keys, the record and its reasons; the eyes into the proportions (the point, the
fit, --eyes), the blink's mode (no eyes: off with a WARN) and figure_check.py's reading of face.json.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_face.py [-v]
No Blender: face.py's Blender part is not imported outside it."""
import itertools, json, os, random, shutil, sys, tempfile, unittest, unittest.mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from types import SimpleNamespace as NS
from unittest import mock
import numpy as np
import brows, face, face_find, model, mouths, tears
from kit import faces as kfaces

SKIN, DARK, PINK = (0.9, 0.7, 0.55), (0.15, 0.08, 0.05), (0.95, 0.6, 0.6)
N = 80
XS = -0.1 + (np.arange(N) + 0.5) * (0.2 / N)            # a head 0.2 m wide, 0.2 m tall
ZS = 0.2 - (np.arange(N) + 0.5) * (0.2 / N)


def face_map(marks=(), noise=0.0, seed=1):
    """A face map of skin, every cell hit, with rectangles (x0, x1, z0, z1, colour) painted on it, plus noise"""
    rgb = np.tile(np.array(SKIN, float), (N, N, 1))
    X, Z = np.meshgrid(XS, ZS)
    for x0, x1, z0, z1, c in marks:
        rgb[(X >= x0) & (X <= x1) & (Z >= z0) & (Z <= z1)] = c
    if noise:
        rgb = np.clip(rgb + np.random.default_rng(seed).normal(0, noise, rgb.shape), 0, 1)
    return rgb, np.ones((N, N), bool)


EYES = [(-0.06, -0.03, 0.12, 0.14, DARK), (0.03, 0.06, 0.12, 0.14, DARK)]
MOUTH = (-0.03, 0.03, 0.05, 0.065, DARK)


def record(**over):
    rec = {'id': 'C01', 'name': 'Anna', 'version': 3, 'made': '2026-12-22', 'height': 1.0,
           'style': {'id': 'cute', 'version': 2}, 'provenance': {'kind': 'user', 'file': 'anna.glb'},
           'rig': {'kind': 'auto_weights'}, 'face': None, 'proportions': model.bodies.mannequin_record(1.0),
           'checks': {'proportions': 'pass', 'weights': 'pass', 'mouth': 'not_run'}}
    return dict(rec, **over)


OCULUS = ['viseme_' + k for k in 'sil PP FF TH DD kk CH SS nn RR aa E I O U'.split()]
ARKIT = ['jawOpen', 'mouthFunnel', 'mouthPucker', 'mouthClose']
BLOCKY = model.styles.load('blocky')
CUTE = model.styles.load('cute')


class TestFind(unittest.TestCase):
    def test_two_eyes_and_a_mouth(self):
        f = face_find.find(*face_map(EYES + [MOUTH]), XS, ZS, 0.2, 0.2)
        self.assertEqual(len(f['eyes']), 2)
        left, right = f['eyes']
        self.assertGreater(left['x'], 0)
        self.assertLess(right['x'], 0)
        self.assertAlmostEqual(f['mouth']['x'], 0.0, delta=0.003)
        self.assertAlmostEqual(f['mouth']['z'], 0.0575, delta=0.003)
        self.assertAlmostEqual(f['mouth']['w'], 0.06, delta=0.006)
        self.assertEqual(f['below'], min(left['z0'], right['z0']))
        np.testing.assert_allclose(f['skin'], SKIN, atol=1e-6)

    def test_an_off_centre_mouth(self):
        f = face_find.find(*face_map(EYES + [(0.0, 0.04, 0.05, 0.065, DARK)]), XS, ZS, 0.2, 0.2)
        self.assertAlmostEqual(f['mouth']['x'], 0.02, delta=0.003)

    def test_a_mouth_too_far_off_the_centre_line_is_not_one(self):
        f = face_find.find(*face_map(EYES + [(0.045, 0.09, 0.05, 0.065, DARK)]), XS, ZS, 0.2, 0.2)
        self.assertIsNone(f['mouth'])

    def test_the_mouth_is_the_largest_below_the_eyes(self):
        f = face_find.find(*face_map(EYES + [MOUTH, (-0.005, 0.005, 0.085, 0.095, PINK)]), XS, ZS, 0.2, 0.2)
        self.assertAlmostEqual(f['mouth']['z'], 0.0575, delta=0.003)

    def test_cheeks_and_brows_are_pairs_not_mouths(self):
        cheeks = [(-0.07, -0.045, 0.05, 0.08, PINK), (0.045, 0.07, 0.05, 0.08, PINK)]
        brows = [(-0.06, -0.03, 0.155, 0.16, DARK), (0.03, 0.06, 0.155, 0.16, DARK)]
        f = face_find.find(*face_map(EYES + brows + cheeks + [(-0.02, 0.02, 0.06, 0.065, DARK)]), XS, ZS, 0.2, 0.2)
        self.assertAlmostEqual(f['mouth']['x'], 0.0, delta=0.003)
        self.assertAlmostEqual(f['mouth']['z'], 0.0625, delta=0.003)
        g = face_find.find(*face_map(brows + [(-0.06, -0.03, 0.08, 0.11, DARK), (0.03, 0.06, 0.08, 0.11, DARK)]), XS, ZS, 0.2, 0.2)
        self.assertIsNone(g['mouth'])                         # with the brows as the eyes, the eyes are no mouth

    def test_brows_right_over_the_eyes_are_not_the_eyes(self):
        brows = [(-0.06, -0.03, 0.09, 0.097, DARK), (0.03, 0.06, 0.09, 0.097, DARK)]         # thin, just above
        low = [(-0.055, -0.035, 0.052, 0.084, DARK), (0.035, 0.055, 0.052, 0.084, DARK)]       # middles under EYES_UP (0.07)
        f = face_find.find(*face_map(brows + low + [(-0.02, 0.02, 0.03, 0.04, DARK)]), XS, ZS, 0.2, 0.2)
        self.assertAlmostEqual(f['eyes'][0]['z'], 0.068, delta=0.003)
        self.assertAlmostEqual(f['mouth']['z'], 0.035, delta=0.003)
        far = [(-0.055, -0.035, 0.05, 0.065, DARK), (0.035, 0.055, 0.05, 0.065, DARK)]     # under EYES_UP, far below
        g = face_find.find(*face_map([(-0.06, -0.03, 0.16, 0.167, DARK), (0.03, 0.06, 0.16, 0.167, DARK)] + far), XS, ZS, 0.2, 0.2)
        self.assertAlmostEqual(g['eyes'][0]['z'], 0.1635, delta=0.003)      # a thin pair with nothing right under it
        self.assertEqual(f['eyes_rule'], 'under_brows')
        self.assertEqual(g['eyes_rule'], 'best')
        tall = [(-0.06, -0.03, 0.12, 0.145, DARK), (0.03, 0.06, 0.12, 0.145, DARK)]           # eyes, not brows: kept
        h = face_find.find(*face_map(tall + [(-0.06, -0.03, 0.09, 0.11, PINK), (0.03, 0.06, 0.09, 0.11, PINK)]), XS, ZS, 0.2, 0.2)
        self.assertAlmostEqual(h['eyes'][0]['z'], 0.1325, delta=0.003)

    def test_the_brows(self):
        """A pair of its own over the eyes, or the broad top of a pixel eye; none, and why, when there is neither (#158)"""
        def brows(marks):
            rgb, hit = face_map(marks); return face_find.brows(rgb, hit, XS, ZS, face_find.find(rgb, hit, XS, ZS, 0.2, 0.2), 0.2, 0.2)
        got, how = brows(EYES + [(-0.065, -0.025, 0.15, 0.157, DARK), (0.025, 0.065, 0.15, 0.157, DARK)])
        self.assertEqual(how, 'over'); self.assertAlmostEqual(got[0]['z'], 0.1535, delta=0.003); self.assertAlmostEqual(got[0]['tilt'], 0, delta=1)
        np.testing.assert_allclose(got[0]['rgb'], DARK, atol=1e-3)
        got, how = brows([(-0.07, -0.02, 0.13, 0.145, DARK), (0.02, 0.07, 0.13, 0.145, DARK), (-0.055, -0.035, 0.1, 0.13, DARK), (0.035, 0.055, 0.1, 0.13, DARK)])
        self.assertEqual(how, 'joined'); self.assertAlmostEqual(got[1]['z0'], 0.13, delta=0.003)
        self.assertIsNone(brows(EYES)[0]); self.assertIn('nothing over the eyes', brows(EYES)[1])
        self.assertIsNone(brows([MOUTH])[0])
        hair = [(-0.1, 0.1, 0.157, 0.19, DARK), (-0.065, -0.025, 0.148, 0.157, DARK), (0.025, 0.065, 0.148, 0.157, DARK)]
        self.assertIsNone(brows(EYES + hair)[0])                                                # hair right down to them
        self.assertIsNone(brows(EYES + [(-0.065, -0.025, 0.15, 0.157, DARK)])[0])                 # one of them only
        pair = EYES + [(-0.065, -0.025, 0.15, 0.157, DARK), (0.025, 0.065, 0.15, 0.157, DARK)]; self.assertEqual(brows(pair)[1], 'over')
        self.assertIn('no pair', brows(pair[:3] + [(0.035, 0.055, 0.15, 0.157, DARK)])[1])          # half as wide as the other
        self.assertIn('hair or a hat', brows(pair + [(-0.1, 0.1, 0.1625, 0.19, DARK)])[1])          # apart from it by a thread of skin
        self.assertEqual(brows(pair + [(-0.1, 0.1, 0.172, 0.19, DARK)])[1], 'over')                 # and well clear of it

    def test_eyes_under_a_tall_hat(self):
        """Low in the head box, and one of them joined to shade painted on the skin: found by looking again, and said so"""
        shade = [(0.02, 0.1, 0.0, 0.2, (0.72, 0.52, 0.40))]; low = [(-0.06, -0.03, 0.045, 0.065, DARK), (0.03, 0.06, 0.045, 0.065, DARK)]
        f = face_find.find(*face_map(shade + low + [(-0.02, 0.02, 0.02, 0.026, DARK)]), XS, ZS, 0.2, 0.2)
        self.assertEqual(f['eyes_rule'], 'low best'); self.assertEqual([round(e['z'], 2) for e in f['eyes']], [0.06, 0.06]); self.assertAlmostEqual(f['mouth']['z'], 0.023, delta=0.003)
        self.assertIsNone(face_find.find(*face_map(shade), XS, ZS, 0.2, 0.2)['eyes'])

    def test_what_the_first_look_has_right_stays(self):
        """300 painted faces, many with glasses, freckles, slit or dot eyes, or a shade over one side: looking again never takes the eyes the
        first look had for something else, finds more of them, and nothing stumbles over what it finds"""
        R, right = random.Random(3), {'first': 0, 'find': 0}; X, Z = np.meshgrid(XS, ZS)
        for i in range(300):
            x, z, w = R.uniform(0.025, 0.06), R.uniform(0.05, 0.14), R.uniform(0.006, 0.04); h = w * R.uniform(0.5, 3 if w < 0.015 else 1.6); r = R.uniform(1.1, 1.6) * max(w, h) / 2
            rgb, hit = face_map([(0.02, 0.1, 0.0, 0.2, (0.72, 0.52, 0.40))] if R.random() < 0.3 else [])
            def dot(a, b, w, h, c): rgb[((X - a) / w) ** 2 + ((Z - b) / h) ** 2 <= 0.25] = c
            for a in (-x, x):
                if R.random() < 0.6: dot(a, z + h / 2 + 0.008, 1.4 * w, 0.008, (0.3, 0.18, 0.1))
                dot(a, z, w, h, DARK)
            if R.random() < 0.35:
                for a in (-x, x): rgb[np.abs(np.hypot(X - a, Z - z) - r) < 0.002] = DARK
                rgb[(np.abs(X) < x - r) & (np.abs(Z - z) < 0.002)] = DARK
            for _ in range(R.choice((0, 0, 12))): dot(R.uniform(-0.09, 0.09), R.uniform(0.02, z), 0.007, 0.007, (0.45, 0.2, 0.15))
            dot(0, z - 0.04, R.uniform(0.02, 0.05), 0.008, DARK)
            is_right = lambda f: bool(f['eyes']) and all(abs(abs(e['x']) - x) < 0.01 and abs(e['z'] - z) < max(0.01, h / 2) for e in f['eyes'])
            first, found = face_find._find(rgb, hit, XS, ZS, 0.2, 0.2), face_find.find(rgb, hit, XS, ZS, 0.2, 0.2)
            face_find.brows(rgb, hit, XS, ZS, found, 0.2, 0.2)
            self.assertTrue(is_right(found) or not is_right(first), i)
            right['first'] += is_right(first); right['find'] += is_right(found)
        self.assertGreater(right['find'], right['first'] + 20)

    def test_a_speck_is_no_mouth(self):
        speck = [(-0.0025, 0.0, 0.05, 0.0575, DARK)]
        f = lambda w: face_find._find(*face_map(EYES + speck), XS, ZS, w, 0.2)['mouth']; self.assertIsNotNone(f(0.2)); self.assertIsNone(f(0.8))
        low = [(-0.06, -0.03, 0.045, 0.065, DARK), (0.03, 0.06, 0.045, 0.065, DARK)]; g = lambda w: face_find.find(*face_map(low + [(-0.0025, 0.0, 0.02, 0.0275, DARK)]), XS, ZS, w, 0.2)
        self.assertEqual((g(0.2)['eyes_rule'], g(0.8)['eyes_rule']), ('low best', 'low best')); self.assertIsNotNone(g(0.2)['mouth']); self.assertIsNone(g(0.8)['mouth'])        # nor looking again

    def test_specks_at_the_heads_edge(self):
        """no eyes when there is something better; kept when there is not. As small in the middle, they are eyes"""
        small = lambda x: [(-x - 0.0025, -x + 0.0025, 0.12, 0.125, DARK), (x - 0.0025, x + 0.0025, 0.12, 0.125, DARK)]; low = [(-0.06, -0.03, 0.045, 0.065, DARK), (0.03, 0.06, 0.045, 0.065, DARK)]
        at = lambda marks: [round(e['z'], 2) for e in face_find.find(*face_map(marks), XS, ZS, 0.2, 0.2)['eyes']]
        self.assertEqual([at(m) for m in (small(0.095) + low, small(0.095), small(0.05) + low)], [[0.06] * 2, [0.12] * 2, [0.12] * 2])

    def test_the_brows_over_given_eyes(self):
        """--eyes gives points, and boxes round them that no piece has: the same brows"""
        joined = [(-0.07, -0.02, 0.13, 0.145, DARK), (0.02, 0.07, 0.13, 0.145, DARK), (-0.055, -0.035, 0.1, 0.13, DARK), (0.035, 0.055, 0.1, 0.13, DARK)]
        over = EYES + [(-0.065, -0.025, 0.15, 0.157, DARK), (0.025, 0.065, 0.15, 0.157, DARK)]
        for marks, z, way in ((joined, 0.12, 'joined'), (over, 0.13, 'over')):
            rgb, hit = face_map(marks); f = face_find.find(rgb, hit, XS, ZS, 0.2, 0.2); given = [dict(x=x, z=z, w=0.03, h=0.03, x0=x - 0.015, x1=x + 0.015, z0=z - 0.015, z1=z + 0.015) for x in (-0.045, 0.045)]
            a, b = (face_find.brows(rgb, hit, XS, ZS, dict(f, eyes=e), 0.2, 0.2) for e in (f['eyes'], given)); self.assertEqual((a[1], b[1]), (way, way)); self.assertEqual([q['z'] for q in a[0]], [q['z'] for q in b[0]])

    def test_almond_eyes_over_blush_stay_the_eyes(self):
        almond = [(-0.06, -0.03, 0.125, 0.137, DARK), (0.03, 0.06, 0.125, 0.137, DARK)]       # 0.4 as tall as wide
        for gap in (0.005, 0.015):                                                             # blush 5 mm and 1.5 cm under
            top = 0.125 - gap
            blush = [(-0.06, -0.03, top - 0.025, top, PINK), (0.03, 0.06, top - 0.029, top - 0.004, PINK)]   # not quite mirrored
            f = face_find.find(*face_map(almond + blush), XS, ZS, 0.2, 0.2)
            self.assertAlmostEqual(f['eyes'][0]['z'], 0.131, delta=0.003, msg=gap)
            self.assertEqual(f['eyes_rule'], 'best')
        thin = [(-0.06, -0.03, 0.135, 0.142, DARK), (0.03, 0.06, 0.135, 0.142, DARK)]          # brows over a pair not
        low = [(-0.055, -0.035, 0.122, 0.13, DARK), (0.035, 0.055, 0.122, 0.13, DARK)]         # twice as tall: kept
        self.assertEqual(face_find.find(*face_map(thin + low), XS, ZS, 0.2, 0.2)['eyes_rule'], 'best')

    def test_brows_a_little_too_tall_warn(self):
        brows = [(-0.06, -0.03, 0.12, 0.132, DARK), (0.03, 0.06, 0.12, 0.132, DARK)]          # 0.4 as tall as wide
        eyes = [(-0.052, -0.038, 0.085, 0.115, DARK), (0.038, 0.052, 0.085, 0.117, DARK)]     # round, under: not quite mirrored
        f = face_find.find(*face_map(brows + eyes), XS, ZS, 0.2, 0.2)
        self.assertAlmostEqual(f['eyes'][0]['z'], 0.126, delta=0.003)                         # the brows kept as the best
        self.assertEqual(f['eyes_rule'], 'best_near_brows')
        g = face_find.find(*face_map(brows + [(-0.052, -0.038, 0.085, 0.115, PINK), (0.038, 0.052, 0.085, 0.117, PINK)]),
                           XS, ZS, 0.2, 0.2)
        self.assertEqual(g['eyes_rule'], 'best')                                               # paler under them: blush

    def test_a_band_across_the_face_is_not_a_mouth(self):
        f = face_find.find(*face_map(EYES + [(-0.08, 0.08, 0.05, 0.06, DARK)]), XS, ZS, 0.2, 0.2)
        self.assertIsNone(f['mouth'])

    def test_a_blank_face_has_none(self):
        f = face_find.find(*face_map(), XS, ZS, 0.2, 0.2)
        self.assertEqual((f['eyes'], f['mouth'], f['features']), (None, None, 0))
        self.assertEqual(f['below'], face_find.MOUTH_UP * 0.2)
        self.assertEqual(face_find.RATIO, {'pixel': 0.23, 'smooth': 0.30})

    def test_noise_is_no_feature(self):
        f = face_find.find(*face_map(EYES + [MOUTH], noise=0.02), XS, ZS, 0.2, 0.2)
        self.assertEqual(len(f['eyes']), 2)
        self.assertAlmostEqual(f['mouth']['z'], 0.0575, delta=0.003)
        self.assertEqual(face_find.find(*face_map(noise=0.02), XS, ZS, 0.2, 0.2)['features'], 0)

    def test_no_eyes_looks_below_half_the_head(self):
        f = face_find.find(*face_map([MOUTH, (-0.02, 0.02, 0.13, 0.15, DARK)]), XS, ZS, 0.2, 0.2)
        self.assertIsNone(f['eyes'])
        self.assertAlmostEqual(f['mouth']['z'], 0.0575, delta=0.003)

    def test_nothing_hit(self):
        f = face_find.find(np.zeros((N, N, 3)), np.zeros((N, N), bool), XS, ZS, 0.2, 0.2)
        self.assertEqual((f['skin'], f['mouth']), (None, None))

    def test_the_skin_around_the_mouth(self):
        rgb, hit = face_map(EYES + [MOUTH, (-0.1, 0.1, 0.0, 0.03, PINK)])
        f = face_find.find(rgb, hit, XS, ZS, 0.2, 0.2)
        np.testing.assert_allclose(face_find.ring(rgb, hit, f['mask'], f['mouth'], XS, ZS), SKIN, atol=1e-6)

    def test_mouth_depth_against_the_face_shape(self):
        X, Z = np.meshgrid(XS, ZS)
        sphere = -np.sqrt(0.15 ** 2 - X ** 2 - (Z - 0.1) ** 2)               # a round head, y towards the front < 0
        rgb, hit = face_map(EYES + [MOUTH])
        f = face_find.find(rgb, hit, XS, ZS, 0.2, 0.2)
        self.assertAlmostEqual(face_find.mouth_depth(sphere, hit, f['mask'], XS, ZS, f['mouth']), 0.0, delta=0.0002)
        bump = sphere - 0.004 * f['mask'] * (Z < 0.1)                         # the mouth moulded 4 mm proud
        self.assertAlmostEqual(face_find.mouth_depth(bump, hit, f['mask'], XS, ZS, f['mouth']), -0.004, delta=0.0003)
        flat = np.zeros_like(X) + 0.003 * f['mask'] * (Z < 0.1)               # 3 mm engraved on a flat face
        self.assertAlmostEqual(face_find.mouth_depth(flat, hit, f['mask'], XS, ZS, f['mouth']), 0.003, delta=1e-6)
        self.assertIsNone(face_find.mouth_depth(flat, hit, np.zeros_like(hit), XS, ZS, f['mouth']))

    def test_a_moulded_nose(self):
        """Found by its relief, on a round head; a bare face, and a lip that reaches down to the mouth, are none"""
        X, Z = np.meshgrid(XS, ZS); head = -np.sqrt(0.15 ** 2 - X ** 2 - (Z - 0.1) ** 2); hit = np.ones_like(X, bool)
        eyes = face_find.find(*face_map(EYES + [MOUTH]), XS, ZS, 0.2, 0.2)['eyes']
        def nose(z, r=0.012): return face_find.nose(head - np.sqrt(np.clip(r ** 2 - X ** 2 - (Z - z) ** 2, 0, None)), hit, XS, ZS, eyes, 0.0575, 0.2)
        got = nose(0.1)
        self.assertAlmostEqual(got['z0'], 0.088, delta=0.003); self.assertAlmostEqual(got['z1'], 0.112, delta=0.003)
        self.assertIsNone(nose(0.1, 0.0)); self.assertIsNone(nose(0.0575))

    def test_components_four_connected(self):
        m = np.zeros((5, 5), bool)
        m[0, 0] = m[1, 1] = m[3, 3] = m[3, 4] = m[4, 3] = True
        self.assertEqual([len(c) for c in face_find.components(m)], [3, 1, 1])

    def test_delta_e(self):
        self.assertAlmostEqual(float(face_find.lab([1, 1, 1])[0]), 100.0, delta=0.05)
        self.assertAlmostEqual(float(face_find.lab([0, 0, 0])[0]), 0.0, delta=0.05)

    def test_front_image(self):
        rgb, hit = face_map(EYES + [MOUTH])
        f = face_find.find(rgb, hit, XS, ZS, 0.2, 0.2)
        img = face_find.front_image(rgb, hit, XS, ZS, [(f['mouth'], (1, 0, 0))], step=0.05)
        self.assertEqual(img.shape, (N * face_find.SCALE + face_find.MARGIN, N * face_find.SCALE + face_find.MARGIN, 3))
        self.assertTrue(((img == (1, 0, 0)).all(axis=2)).any())


class TestMouths(unittest.TestCase):
    def test_names_x_first_then_cue_order(self):
        self.assertEqual(mouths.names(BLOCKY['face']['shapes']), ['closed', 'half', 'wide', 'open', 'round'])
        self.assertEqual(mouths.names(CUTE['face']['shapes']), ['x', 'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'])
        self.assertEqual(mouths.labels(BLOCKY['face']['shapes'], ['closed', 'half', 'wide', 'open', 'round']),
                         ['A X -> closed', 'B G -> half', 'C H -> wide', 'D -> open', 'E F -> round'])

    def test_art_follows_the_filter(self):
        self.assertEqual((face.art_of(BLOCKY), face.art_of(CUTE)), ('pixel', 'smooth'))

    def test_pixel_images(self):
        rows = {}
        for n in ('closed', 'half', 'open', 'wide', 'round'):
            px = mouths.draw(n, 'pixel', SKIN, None)
            self.assertEqual(px.shape, (8, 16, 4))
            self.assertTrue((px[..., 3] == 1).all())                     # hard-edged: opaque to the card's edge
            dark = np.isclose(px[..., :3], np.array(SKIN) * mouths.DARK).all(axis=2)
            rows[n] = int(dark.any(axis=1).sum())
            self.assertEqual(bool(np.isclose(px[..., :3], mouths.TEETH).all(axis=2).any()), n in ('open', 'wide'))
        self.assertEqual(rows, {'closed': 1, 'half': 2, 'open': 4, 'wide': 3, 'round': 4})          # open: 4 rows, the top one with teeth
        np.testing.assert_allclose(mouths.draw('half', 'pixel', SKIN, None, (32, 16))[::2, ::2], mouths.draw('half', 'pixel', SKIN, None))

    def test_smooth_images(self):
        ink = CUTE['materials']['outline']['color']
        seen = []
        for n in mouths.names(CUTE['face']['shapes']):
            px = mouths.draw(n, 'smooth', SKIN, ink)
            self.assertEqual(px.shape, (128, 256, 4))
            self.assertLess(px[0, 0, 3], 0.1)                             # feathered at the edge
            self.assertEqual(px[64, 128, 3], 1.0)                         # opaque in the middle
            self.assertTrue(np.isclose(px[..., :3], ink).all(axis=2).any(), n)
            seen.append(px)
        for i in range(len(seen)):
            for j in range(i + 1, len(seen)):
                self.assertGreater(np.abs(seen[i] - seen[j]).max(), 0.1, (i, j))

    def test_the_clenched_mouths_have_round_corners(self):
        for n in 'bg':
            w, h = mouths.SMOOTH[n][0] * 128, mouths.SMOOTH[n][1] * 64; px = mouths.draw(n, 'smooth', SKIN, (0, 0, 0))
            np.testing.assert_allclose(px[int(65 - h), int(129 - w), :3], SKIN, err_msg=n)                    # the box's corner: skin
            self.assertLess(px[int(65 - h), 128, :3].max(), 0.1, n)                                          # its edge's middle: the line

    def test_backing_alpha(self):
        self.assertEqual(float(mouths.backing_alpha(0.99, 0, 'pixel')), 1.0)
        self.assertEqual(float(mouths.backing_alpha(0, 0, 'smooth')), 1.0)
        self.assertEqual(float(mouths.backing_alpha(1 - mouths.FEATHER, 0, 'smooth')), 1.0)
        self.assertAlmostEqual(float(mouths.backing_alpha(1 - mouths.FEATHER / 2, 0, 'smooth')), 0.5)
        self.assertEqual(float(mouths.backing_alpha(0, -1, 'smooth')), 0.0)

    def test_own_image_over_the_backing(self):
        own = np.zeros((8, 16, 4))
        own[4, 4] = (1, 0, 0, 1)
        px = mouths.over(own, SKIN, 'pixel')
        np.testing.assert_allclose(px[4, 4], (1, 0, 0, 1))
        np.testing.assert_allclose(px[0, 0], SKIN + (1,))

    def test_a_backing_from_the_face(self):
        rgb, hit = face_map(EYES + [MOUTH, (-0.1, -0.035, 0.0, 0.2, (0.84, 0.64, 0.5))])     # a shade, not a feature
        f = face_find.find(rgb, hit, XS, ZS, 0.2, 0.2)
        back = face_find.patch(rgb, hit, f['mask'], XS, ZS, (f['mouth']['x'], f['mouth']['z']), (0.08, 0.04), (256, 128), SKIN)
        self.assertEqual(back.shape, (128, 256, 3))
        np.testing.assert_allclose(back[64, 200], SKIN, atol=1e-6)         # the face's own colour on the right
        self.assertGreater(np.abs(back[64, 5] - SKIN).max(), 0.05)          # the shaded left edge's colour, not the skin
        self.assertFalse(np.isclose(back, DARK, atol=0.05).all(axis=2).any())   # the painted mouth is not copied
        px = mouths.draw('a', 'smooth', back, CUTE['materials']['outline']['color'])
        np.testing.assert_allclose(px[2, 200, :3], back[2, 200])

    def test_a_beard_behind_the_card_stays(self):
        """The backing fills what is whole behind the card (the painted mouth), not a beard that runs on past it"""
        rgb, hit = face_map([MOUTH, (-0.09, 0.09, 0.0, 0.045, DARK)])
        f = face_find.find(rgb, hit, XS, ZS, 0.2, 0.2); card = (0.0, 0.0575), (0.08, 0.04)
        back = face_find.patch(rgb, hit, face_find.behind(f['mask'], XS, ZS, *card), XS, ZS, *card, (256, 128), SKIN)
        np.testing.assert_allclose(back[125, 128], DARK, atol=1e-6)
        np.testing.assert_allclose(back[64, 128], SKIN, atol=1e-6)
        rgb[53, 40] = rgb[57, 27] = np.array(SKIN) * 0.9                    # the painted mouth's faint edge, one cell round it: filled too
        back = face_find.patch(rgb, hit, face_find.behind(f['mask'], XS, ZS, *card), XS, ZS, *card, (256, 128), SKIN)
        np.testing.assert_allclose(back[20:90, 16:240], np.broadcast_to(SKIN, (70, 224, 3)), atol=1e-6)

    def test_atlas(self):
        a = mouths.atlas([mouths.draw(n, 'pixel', SKIN, None) for n in ('closed', 'half', 'open')])
        self.assertEqual(a.shape, (8, 48, 4))
        np.testing.assert_allclose(a[:, 16:32], mouths.draw('half', 'pixel', SKIN, None))

    def test_lids(self):
        self.assertEqual(mouths.lid_size('pixel', 0.08, 0.06), (16, 12))
        self.assertEqual(mouths.lid_size('smooth', 0.05, 0.01), (256, 51))
        self.assertEqual(mouths.lid_size('pixel', 0.1, 0.001), (16, 2))
        px = mouths.lid('pixel', SKIN, None, (16, 12))
        self.assertEqual(px.shape, (12, 16, 4))
        self.assertTrue((px[..., 3] == 1).all())                          # hard-edged
        dark = np.isclose(px[..., :3], np.array(SKIN) * mouths.DARK).all(axis=2)
        self.assertEqual(dark.any(axis=1).nonzero()[0].tolist(), [6])       # one row, across the middle
        self.assertEqual(int(dark.sum()), 12)                              # over LID_SPAN of each half
        ink = CUTE['materials']['outline']['color']
        sm = mouths.lid('smooth', SKIN, ink, (256, 128))
        self.assertLess(sm[0, 0, 3], 0.1)                                  # feathered
        line = np.isclose(sm[..., :3], ink, atol=0.02).all(axis=2)
        rows = [int(np.nonzero(line[:, c])[0].mean()) for c in (40, 128, 216)]
        self.assertGreater(rows[1], rows[0])                               # a downward arc: its middle lower
        self.assertEqual(rows[0], rows[2])
        self.assertFalse(line[:, :20].any())

    def test_missing_names(self):
        self.assertEqual(mouths.missing(['closed', 'grin', 'smirk'], 'pixel', ['smirk']), ['grin'])
        self.assertEqual(mouths.missing(['x', 'a'], 'pixel'), ['x', 'a'])
        self.assertEqual(mouths.missing(['x', 'a', 'closed'], 'smooth'), [])


class TestRules(unittest.TestCase):
    def test_the_eyes_are_where_the_blink_moves_the_face(self):
        """a lid a side goes down 10 mm, the cheeks under them give 2 mm, a nose doesn't move"""
        lid = [(x + dx, -0.1, 0.9 + dz) for x in (0.05, -0.05) for dx in (-0.01, 0.01) for dz in (-0.005, 0.005)]; cheek = [(0.05, -0.1, 0.8), (-0.05, -0.1, 0.8)]; P = np.array(lid + cheek + [(0.0, -0.12, 0.85)]); d = np.array([0.010] * 8 + [0.002] * 2 + [0.0])
        self.assertEqual([(e['x'], e['z'], e['w'], e['h']) for e in face.blink_boxes(P, d, 0.7)], [(0.05, 0.2, 0.02, 0.01), (-0.05, 0.2, 0.02, 0.01)])      # the figure's left first
        brow = np.array([(0.05 * s, -0.1, 0.94) for s in (1, -1)]); up = [e['z'] for e in face.blink_boxes(np.vstack([P, brow]), np.r_[d, [0.004] * 2], 0.7)]; self.assertTrue(all(0.2 < z < 0.2017 for z in up), up)      # brows 40 mm over the eyes that go along by 40 %
        self.assertIsNone(face.blink_boxes(P, np.where(P[:, 0] > 0, d, 0.0), 0.7)); self.assertIsNone(face.blink_boxes(P, 0 * d, 0.7)); self.assertIsNone(face.blink_boxes(P[:0], d[:0], 0.7))      # a wink says nothing of the other eye

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.folder = os.path.join(self.tmp, 'models', 'anna', 'v3')
        os.makedirs(self.folder)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def refused(self, rec, again=False, folder=None):
        return face.refusal(rec, rec['version'], folder or self.folder, again)

    def test_a_rigged_version_may(self):
        self.assertIsNone(self.refused(record()))
        self.assertEqual(face.head_bone(record()), ('head', None))
        self.assertEqual(face.head_bone(record(rig={'kind': 'rigid_parts'})), ('head', None))

    def test_refusals(self):
        self.assertEqual(self.refused(record(kind='prop')), 'a prop has no face')
        self.assertEqual(self.refused(record(rig=None)),
                         'v3 is not rigged: rig it first (tools/blender/rig.py); the card rides the rig\'s head bone')
        self.assertIn('#76', self.refused(record(rig={'kind': 'own'})))
        self.assertEqual(self.refused(record(face={'mouth': 'texture'})),
                         'v3 has its face already (mouth texture): give --again to do it again')
        self.assertIsNone(self.refused(record(face={'mouth': 'texture'}), again=True))

    def test_path_c_rides_the_rig_s_own_head_bone(self):
        rec = record(rig={'kind': 'external', 'map': 'mixamo', 'armature': 'C01-rig'})
        self.assertIn('check/rig.json cannot be read', self.refused(rec))                 # nothing resolved its bone map
        self.assertIn('rig.py --path C', self.refused(rec))
        self.assertIsNone(face.head_bone(rec)[0])
        os.makedirs(os.path.join(self.folder, 'check'))
        rc = {b: {'bone': 'mixamorig:' + b, 'quaternion': [1, 0, 0, 0], 'deg': 0} for b in model.bodies.BONES}
        with open(os.path.join(self.folder, 'check', 'rig.json'), 'w') as fh:
            json.dump({'rest_correction': dict(rc, head=dict(rc['head'], bone='mixamorig:Head'))}, fh)
        self.assertEqual(face.head_bone(rec, self.folder), ('mixamorig:Head', None))
        self.assertIsNone(self.refused(rec))
        with open(os.path.join(self.folder, 'check', 'rig.json'), 'w') as fh:
            json.dump({'rest_correction': {b: c for b, c in rc.items() if b != 'head'}}, fh)
        self.assertIn('rest_correction has no head', self.refused(rec))

    def test_a_locked_library_version(self):
        meta = {'id': 'anna', 'name': 'Anna', 'type': 'character', 'style': 'cute',
                'rounds': [{'n': 1, 'asked': 'a', 'by': 'owner', 'start': 'build', 'opened': '2026-12-20T10:00:00Z',
                            'v': 3, 'handed': '2026-12-21T10:00:00Z', 'sums': {}}], 'approvals': []}
        with open(os.path.join(os.path.dirname(self.folder), 'meta.json'), 'w') as fh:
            json.dump(meta, fh)
        self.assertEqual(self.refused(record()), 'v3 is handed in and locked: every change goes into a new version (model.py next)')
        self.assertIsNone(face.locked(self.folder.replace('v3', 'v4'), 4))
        with open(os.path.join(os.path.dirname(self.folder), 'meta.json'), 'w') as fh:
            json.dump({'id': 'anna'}, fh)                          # malformed: no rounds
        self.assertEqual(self.refused(record()), 'the model\'s meta.json cannot be read (KeyError: \'rounds\'); check it with model.py check')

    def test_route(self):
        self.assertEqual(face.route(BLOCKY), ('texture', None, None))
        self.assertEqual(face.route(CUTE, 'none'), ('none', None, None))
        self.assertEqual(face.route(dict(CUTE, face=dict(CUTE['face'], mouth='bone'))),
                         (None, None, 'mouth bone needs a jaw bone, and the kit rig has none: give --route texture or shape_keys'))
        self.assertEqual(face.route(CUTE, 'shape_keys')[2], 'the model has no shape keys for the shape-key route: give --route texture')
        self.assertIn('(the style\'s face.mouth)', face.route(dict(CUTE, face=dict(CUTE['face'], mouth='shape_keys')))[2])

    def test_route_shape_keys(self):
        maps = face.load_maps()
        rt, m, why = face.route(BLOCKY, None, OCULUS + ['eyeBlinkLeft'], maps)       # keys win over the style (#1's Q2)
        self.assertEqual((rt, m['id'], why), ('shape_keys', 'oculus', None))
        self.assertEqual(face.route(CUTE, None, OCULUS + ARKIT, maps, 'arkit')[1]['id'], 'arkit')
        self.assertEqual(face.route(CUTE, 'texture', OCULUS, maps), ('texture', None, None))   # --route texture beats keys
        self.assertEqual(face.route(CUTE, 'none', OCULUS, maps), ('none', None, None))
        self.assertEqual(face.route(CUTE, 'texture', OCULUS, maps, 'oculus')[2], '--keys is the shape-key route\'s, not --route texture\'s')
        rt, m, why = face.route(CUTE, None, ['viseme_aa', 'viseme_O', 'jawOpen'], maps)
        self.assertEqual((rt, m), (None, None))
        self.assertTrue(why.startswith('shape keys present but no face map matches: the nearest, oculus, misses viseme_sil, viseme_PP'), why)
        self.assertNotIn('viseme_aa,', why)
        self.assertTrue(why.endswith('give --keys <id> or --route texture'))

    def test_face_maps(self):
        maps = face.load_maps()
        self.assertEqual(list(maps), ['oculus', 'vrchat', 'vroid', 'arkit'])
        for m in maps.values():
            self.assertEqual(sorted(m['shapes']), sorted('ABCDEFGHX'))
            shapes, lost, blink = face.key_face(m, set(m['detect']) | {k for b in m['blink'] for k in b} |
                                                {k for v in m['shapes'].values() for k in face.mix_of(v)})
            self.assertEqual((lost, blink), ([], m['blink'][0]), m['id'])
            f = face.face_record('shape_keys', shapes, blink='shape_keys', preset=m['id'], blink_key=blink)
            self.assertEqual(model.problems(record(face=f, checks={'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'})), [], m['id'])
        self.assertEqual(maps['oculus']['shapes']['D'], 'viseme_aa')
        self.assertEqual(maps['vroid']['shapes']['A'], {})
        self.assertEqual(maps['arkit']['shapes']['D'], {'jawOpen': 0.7})
        with self.assertRaises(ValueError):
            face.load_maps(('nope',))
        self.assertEqual(maps['vroid']['shapes']['B'], {'Fcl_MTH_I': 1})     # at 0.4, a VRM's teeth looked like its closed mouth
        was, face.MAPS = face.MAPS, self.tmp
        try:
            for bad in ('(', 5, None):
                with open(os.path.join(self.tmp, 'x.json'), 'w') as fh:
                    json.dump(dict(maps['vroid'], id='x', strip=bad), fh)
                with self.assertRaisesRegex(ValueError, r'facemaps/x\.json: strip: not a regex'):
                    face.load_maps(('x',))
        finally:
            face.MAPS = was

    def test_match(self):
        maps = face.load_maps()
        self.assertEqual(face.match(['vrc.v_' + k for k in ('sil pp ff th dd kk ch ss nn rr aa e ih oh ou'.split())], maps)[0]['id'], 'vrchat')
        self.assertEqual(face.match(['Fcl_MTH_' + v for v in 'AIUEO'] + ['Fcl_EYE_Close'], maps)[0]['id'], 'vroid')
        self.assertEqual(face.match(ARKIT, maps)[0]['id'], 'arkit')
        self.assertEqual(face.match(OCULUS + ARKIT, maps)[0]['id'], 'oculus')                 # the order
        self.assertEqual(face.match(OCULUS, maps, 'arkit'), (None, 'the arkit face map needs jawOpen, mouthFunnel, mouthPucker, mouthClose: not on the mesh'))
        self.assertIn('no face map zzz', face.match(OCULUS, maps, 'zzz')[1])

    def test_a_vroid_file_s_prefixed_keys(self):
        """pixiv's VRM sample names its keys Face_Blendshape.Fcl_MTH_A: matched after the map's strip, and recorded by the
        mesh's own names, which figure_check.py and the scene look for"""
        maps = face.load_maps()
        for pre in ('', 'Face_Blendshape.', 'Face.M_F00_000_00_'):
            keys = [pre + k for k in ['Fcl_ALL_Neutral', 'Fcl_EYE_Close', 'Fcl_EYE_Close_L'] + ['Fcl_MTH_' + v for v in 'AIUEO']]
            rt, m, why = face.route(CUTE, None, keys, maps)
            self.assertEqual((rt, m['id'], why), ('shape_keys', 'vroid', None), pre)
            shapes, lost, blink = face.key_face(m, keys)
            self.assertEqual((shapes['D'], shapes['X'], lost, blink), ({pre + 'Fcl_MTH_A': 1}, {}, [], [pre + 'Fcl_EYE_Close']), pre)
            f = face.face_record('shape_keys', shapes, blink='shape_keys', preset='vroid', blink_key=blink)
            self.assertLessEqual(set(face.keys_named(f)), set(keys))
            self.assertEqual(model.problems(record(face=f, checks={'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'})), [])
        clean = ['Face.' + k for k in m['detect'] + ['Fcl_EYE_Close']]
        self.assertEqual(face.key_clashes(m, clean), [])
        shown = ['Hidden_Fcl_MTH_A'] + m['detect'] + ['Fcl_EYE_Close', 'Hidden_Fcl_HA_Hide', 'Fcl_HA_Hide']
        shapes, _, blink = face.key_face(m, shown)                                   # the mesh's exact name wins, wherever it is
        self.assertEqual((shapes['D'], blink), ({'Fcl_MTH_A': 1}, ['Fcl_EYE_Close']))
        self.assertEqual(face.key_clashes(m, shown), ['the shape keys Fcl_MTH_A, Hidden_Fcl_MTH_A are all Fcl_MTH_A to the vroid face '
                                                      'map: Fcl_MTH_A is used'])       # not of a key the map does not name
        two = ['FaceTongue.Fcl_MTH_A', 'Body.Fcl_EYE_Close'] + clean                 # neither exact: the first, and said so
        self.assertEqual(face.key_face(m, two)[0]['D'], {'FaceTongue.Fcl_MTH_A': 1})
        self.assertEqual([w.rsplit(': ', 1)[1] for w in face.key_clashes(m, two)], ['FaceTongue.Fcl_MTH_A is used', 'Body.Fcl_EYE_Close is used'])
        self.assertEqual(face.key_clashes(maps['oculus'], OCULUS + OCULUS), [])      # a map without a strip
        some = ['Face_Blendshape.Fcl_MTH_' + v for v in 'AIU']
        self.assertIn('the nearest, vroid, misses Fcl_MTH_E, Fcl_MTH_O ', face.match(some, maps)[1])
        self.assertEqual(face.match(['x.viseme_aa'] + ['x.' + k for k in OCULUS], maps)[0], None)      # only a map with a strip

    def test_the_mixes_and_the_blink_keys(self):
        maps = face.load_maps()
        keys = ARKIT + ['mouthStretchLeft', 'mouthStretchRight', 'mouthRollLower', 'eyeBlinkLeft', 'eyeBlinkRight']
        shapes, lost, blink = face.key_face(maps['arkit'], keys)
        self.assertEqual(lost, ['mouthShrugUpper', 'mouthUpperUpLeft', 'mouthUpperUpRight'])
        self.assertEqual(shapes['A'], {'mouthClose': 0.3, 'jawOpen': 0.05})
        self.assertEqual(shapes['H'], {'jawOpen': 0.25})                                    # a missing key leaves the mix
        self.assertEqual(shapes['G'], {'mouthRollLower': 0.6})
        self.assertEqual(blink, ['eyeBlinkLeft', 'eyeBlinkRight'])
        o_shapes, o_lost, o_blink = face.key_face(maps['oculus'], OCULUS)
        self.assertEqual((o_shapes['X'], o_lost, o_blink), ('viseme_sil', [], None))
        self.assertEqual(face.key_face(maps['oculus'], [k for k in OCULUS if k != 'viseme_aa'])[0]['D'], {})   # a lost name: the rest
        self.assertEqual(face.key_face(maps['vrchat'], ['vrc.blink'])[2], ['vrc.blink'])   # the first list there
        self.assertEqual(face.keys_named({'shapes': {'A': 'a', 'B': {'b': 0.5, 'a': 1}}, 'blink_key': 'blink'}), ['a', 'b', 'blink'])
        self.assertEqual(face.keys_named({'shapes': {'A': {}}, 'blink_key': ['l', 'r']}), ['l', 'r'])
        self.assertEqual(face.key_label({'mouthPucker': 0.8, 'jawOpen': 0.1}), 'mouthPucker 0.8 + jawOpen 0.1')
        self.assertEqual((face.key_label('viseme_aa'), face.key_label({})), ('viseme_aa', 'rest'))

    def test_the_moods_of_a_shape_key_face(self):
        """from the first mood map whose keys are there, by the mesh's own names, and mood by mood the model's own in place of it"""
        maps = face.load_moods(); ok = {'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'}; self.assertEqual(list(maps), list(face.MOOD_ORDER))
        shapes = face.key_face(face.load_maps()['oculus'], OCULUS)[0]; every = lambda i: OCULUS + sorted(set(maps[i]['detect']) | {k for v in maps[i]['moods'].values() for p in kfaces.PARTS for k in v[p]})
        def holds(moods, keys, by):
            f = face.face_record('shape_keys', shapes, preset='oculus', moods=moods); self.assertEqual(model.problems(record(face=f, checks=ok)), [], by); self.assertLessEqual(set(face.keys_named(f)), set(keys), by)
            self.assertTrue({k for m in moods.values() for p in kfaces.PARTS for k in m[p]} <= set(face.keys_named(f)))
        for i, m in maps.items():
            self.assertEqual(list(m['moods']), list(model.styles.MOODS), i); moods, by, said = face.key_moods(every(i), maps)
            self.assertEqual((by, said, moods['laugh']['eyes'], moods['sad']['eyes']), (i, [], 'up', 'open')); holds(moods, every(i), i)
            for v in moods.values(): self.assertTrue(v['mouth'] and v['talk'] and v['mouth'] != v['talk'])
            for v in m['moods'].values(): self.assertFalse([k for k in v['lids'] if 'eye' not in k.lower()], 'off in a blink: the eyes alone')
        for m, v in maps['arkit']['moods'].items(): self.assertTrue([k for k in v['brows'] if k.startswith('brow')], m)
        real = {'Fcl_%s_%s' % (p, n) for p in ('BRW', 'EYE', 'MTH') for n in ('Angry', 'Fun', 'Joy', 'Sorrow', 'Surprised')} | {'Fcl_EYE_Close', *('Fcl_MTH_' + v for v in 'AIUEO')}                    # VRoid Studio's own names: a misspelt one would be left out of the face with a word only
        self.assertEqual({k for v in maps['vroid']['moods'].values() for p in kfaces.PARTS for k in v[p]} - real, set())
        self.assertEqual(face.key_moods(OCULUS, maps), ({}, None, [])); self.assertNotIn('moods', face.face_record('shape_keys', shapes, preset='oculus', moods={}))
        moods, by, said = face.key_moods(every('vroid') + ['mood_happy_mouth', 'mood_laugh_mouth', 'mood_laugh_rest', 'mood_laugh_eyes'], maps); holds(moods, every('vroid') + list(face.OWN_MOOD), by)
        self.assertEqual((by, list(moods), said, moods['sad']), ('vroid + own', list(model.styles.MOODS), [], face.key_moods(every('vroid'), maps)[0]['sad']))
        self.assertEqual((moods['happy']['mouth'], moods['happy']['talk'], moods['happy']['brows'], moods['happy']['eyes']), ({'mood_happy_mouth': 1.0}, {'mood_happy_mouth': 1.0}, {}, 'open'))
        self.assertEqual((moods['laugh']['mouth'], moods['laugh']['talk'], moods['laugh']['eyes']), ({'mood_laugh_rest': 1.0}, {'mood_laugh_mouth': 1.0}, 'up'))
        for bad in (dict(moods['happy'], brows='a'), {k: v for k, v in moods['happy'].items() if k != 'talk'}, dict(moods['happy'], eyes='shut'), dict(moods['happy'], lids={'a': 2})):
            self.assertTrue(model.problems(record(face=face.face_record('shape_keys', shapes, preset='oculus', moods={'happy': bad}), checks=ok)), bad)

    def test_mood_keys_that_are_not_right(self):
        """none is dropped without a word: an own name that isn't one, a map a key short, keys named another way, a mix's key that lacks"""
        maps = face.load_moods(); detect = maps['vroid']['detect']
        moods, by, said = face.key_moods(['Face.' + k for k in detect], maps); self.assertEqual((by, moods['angry']['brows'], moods['laugh']['lids'], moods['laugh']['eyes']), ('vroid', {'Face.Fcl_BRW_Angry': 1.0}, {}, 'open'))
        self.assertEqual(len(said), 1); self.assertIn('Fcl_EYE_Joy', said[0]); self.assertIn('go without', said[0])
        for keys, by, names, words in ((['mood_hapy_mouth', 'mood_sad_brow', 'Mood_Angry_Mouth', 'moody'], None, [], ('Mood_Angry_Mouth, mood_hapy_mouth, mood_sad_brow are not understood', 'mood_<mood>_<part>')),
                                       ([k for k in detect if k != 'Fcl_BRW_Joy'], None, [], ('the vroid mood map nearly fits, but lacks Fcl_BRW_Joy',)),
                                       (detect[:(len(detect) + 1) // 2], None, [], ('nearly fits',)), ([f'Face.mood_{m}_mouth' for m in ('happy', 'hapy')], 'own', ['happy'], ('Face.mood_hapy_mouth',)),
                                       ([k for k in detect if k != 'Fcl_BRW_Joy'] + ['mood_sad_mouth'], 'own', ['sad'], ('lacks Fcl_BRW_Joy', 'only its own')),
                                       ([k.replace('Left', '_L').replace('Right', '_R') for k in maps['arkit']['detect']], None, [], ('the arkit mood map nearly fits, but lacks', 'mouthSmileLeft', 'by that name'))):
            got = face.key_moods(OCULUS + keys, maps); self.assertEqual((got[1], list(got[0]), len(got[2])), (by, names, 1), keys)
            for w in words: self.assertIn(w, got[2][0])
        for keys in (detect[:len(detect) // 2 - 1], detect[1:] + [f'mood_{m}_mouth' for m in model.styles.MOODS]): self.assertEqual(face.key_moods(OCULUS + keys, maps)[2], [], keys)      # less than half is no near fit; no word when no mood is missing
        self.assertEqual(face.key_moods(['Face.mood_sad_mouth'], maps)[0]['sad']['mouth'], {'Face.mood_sad_mouth': 1.0})
        moods = {m: maps['vroid']['moods'][m] for m in model.styles.MOODS}; faults = face.mood_faults(moods, [0.01, 0.0001, 0.01, 0.01, 0.01], {'Fcl_BRW_Angry'})
        self.assertEqual([m for m, w in faults.items() if not w], ['happy', 'laugh', 'cry']); self.assertIn('move the face less', faults['sad']); self.assertIn('drives', faults['angry'])

    def test_the_key_blink(self):
        maps = face.load_maps()
        self.assertEqual(face.key_blink(CUTE, False, ['eyeBlinkLeft', 'eyeBlinkRight'], maps['oculus']), ('shape_keys', None, None))
        mode, why, warn = face.key_blink(CUTE, False, None, maps['oculus'])
        self.assertEqual((mode, why == warn), ('none', True))
        self.assertIn('eyeBlinkLeft + eyeBlinkRight or eyesClosed', warn)
        self.assertEqual(face.key_blink(CUTE, True, ['x'], maps['oculus']), ('none', 'off: --no-blink', None))

    def test_the_shape_key_record(self):
        maps = face.load_maps()
        shapes, _, blink = face.key_face(maps['oculus'], OCULUS + ['eyeBlinkLeft', 'eyeBlinkRight'])
        f = face.face_record('shape_keys', shapes, blink='shape_keys', preset='oculus', blink_key=blink)
        self.assertEqual(f, {'mouth': 'shape_keys', 'preset': 'oculus', 'shapes': maps['oculus']['shapes'], 'blink': 'shape_keys',
                             'blink_key': ['eyeBlinkLeft', 'eyeBlinkRight']})
        self.assertNotIn('blink_key', face.face_record('shape_keys', shapes, blink='none', preset='oculus', blink_key=None))
        ok = {'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'}
        self.assertEqual(model.problems(record(face=f, checks=ok)), [])
        a_shapes = face.key_face(maps['arkit'], ARKIT)[0]
        self.assertEqual(model.problems(record(face=face.face_record('shape_keys', a_shapes, preset='arkit'), checks=ok)), [])

    def test_keys_the_file_drives(self):
        self.assertEqual(face.driven_reason('the cues\' keys', []), [])
        self.assertIn('the cues\' keys jawOpen: driven by the file itself', face.driven_reason('the cues\' keys', ['jawOpen'])[0])

    def test_key_reasons(self):
        shapes = face.load_maps()['vroid']['shapes']
        moves = dict.fromkeys('ABCDEFGHX', 0.004) | {'A': 0.0, 'X': 0.0}
        shown = dict.fromkeys('ABCDEFGHX', 0.05) | {'A': 0.0, 'X': 0.0}
        self.assertEqual(face.key_reasons(shapes, moves, shown), [])                         # A and X {}: the rest by design
        got = face.key_reasons(shapes, dict(moves, D=0.0005), dict(shown, E=0.001))
        self.assertEqual(got, ['the cues D move the mouth less than 1 mm (their keys do next to nothing)',
                               'the sheet\'s cues E look like the rest (X)'])
        self.assertEqual(face.key_blink_reasons({'moves_m': 0.004, 'differs_from_rest': 0.03}), [])
        self.assertIn('0.20 mm', face.key_blink_reasons({'moves_m': 0.0002, 'differs_from_rest': 0.03})[0])
        self.assertEqual(face.key_blink_reasons({'moves_m': 0.004, 'differs_from_rest': 0.0}), ['the sheet\'s blink looks like the open eyes'])

    def test_unknown_image_names(self):
        shapes = dict(BLOCKY['face']['shapes'], C='grin', D='grin')
        names = mouths.names(shapes)
        self.assertEqual(face.images_refusal(names, 'pixel', []),
                         'the pixel art has no image named grin: give --images <folder> with grin.png')
        self.assertIsNone(face.images_refusal(names, 'pixel', ['grin']))

    def test_shapes_in_effect(self):
        self.assertEqual(face.shapes_of(record(), CUTE), (CUTE['face']['shapes'], None))
        keyed = model.styles.resolve({'id': 'mine', 'version': 1, 'name': 'Mine', 'face': {'mouth': 'shape_keys', 'lipsync': 'visemes'}}); self.assertNotIn('shapes', keyed['face'])
        self.assertEqual(face.shapes_of(record(), keyed), (model.styles.DEFAULT_SHAPES["visemes"], None))                    # a style whose mouth is no texture
        own = {c: 'open' if c in 'CD' else 'closed' for c in 'ABCDEFGHX'}
        self.assertEqual(face.shapes_of(record(face={'mouth': 'texture', 'shapes': own}), CUTE), (own, None))
        three = model.styles.DEFAULT_SHAPES['shapes']                       # what blocky v1 to v3 gave: --again brings v4's five
        old = record(style={'id': 'blocky', 'version': 2}, face={'mouth': 'texture', 'shapes': three})
        five, v3 = BLOCKY['face']['shapes'], dict(BLOCKY, version=3, face=dict(BLOCKY['face'], shapes=three))
        self.assertEqual(face.shapes_of(old, BLOCKY), (five, None))
        self.assertEqual(face.shapes_of(record(style={'id': 'blocky', 'version': 4}, face={'mouth': 'texture', 'shapes': five}), v3), (five, None))   # a v3 film takes none away
        for pictures, want in ((['closed', 'half', 'open'], three), (['closed', 'half'], five), (['closed', 'half', 'open', 'round', 'wide'], five)):
            self.assertEqual(face.shapes_of(old, BLOCKY, pictures), (want, None), pictures)                    # the owner's three stay three
        with unittest.mock.patch.object(model.styles, 'MODELS', 'none.json'):
            kept, said = face.shapes_of(old, BLOCKY); self.assertEqual(kept, three); self.assertIn('no models.json', said)

    def test_ink(self):
        self.assertEqual(face.ink_of(CUTE, [1, 1, 1]), CUTE['materials']['outline']['color'])
        np.testing.assert_allclose(face.ink_of(BLOCKY, [1, 0.5, 0]), [0.3, 0.15, 0])

    def test_the_record_passes_model_check(self):
        for st in (BLOCKY, CUTE):
            shapes = face.shapes_of(record(), st)[0]
            f = face.face_record('texture', shapes, mouths.names(shapes))
            self.assertEqual(model.problems(record(face=f, checks={'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'})), [])
            moods = face.with_tears(face.moods_of(st, face.art_of(st), shapes), {'tear-l': 1}); self.assertEqual([m for m, v in moods.items() if v.get('tears')], ['cry']); self.assertNotIn('tears', face.with_tears(face.moods_of(st, face.art_of(st), shapes), {})['cry'])
            f = face.face_record('texture', shapes, mouths.names(shapes) + face.mood_images(shapes, face.art_of(st)), moods=moods); ok = {'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'}; self.assertEqual(model.problems(record(face=f, checks=ok)), [])
            self.assertTrue(model.problems(record(face=dict(f, moods=dict(moods, cry=dict(moods['cry'], tears='yes'))), checks=ok)))
        self.assertEqual(face.face_record('texture', BLOCKY['face']['shapes'], ['closed', 'half', 'open'])['images'], ['closed', 'half', 'open'])
        self.assertEqual(model.problems(record(face=face.face_record('none'), checks={'proportions': 'pass', 'mouth': 'n/a'})), [])

    def test_the_card_hugs_the_face_and_nothing_pokes_through(self):
        R, C = face.ROWS * face.SUB + 1, face.COLS * face.SUB + 1
        flat = np.zeros((R, C))
        bump = flat.copy()
        bump[10:14, 21:27] = -0.004                          # a moulded moustache 4 mm in front, between vertices
        for Y in (flat, bump):
            D, misses = face.hug(Y, 0.0)
            self.assertEqual((D.shape, misses), ((face.ROWS + 1, face.COLS + 1), 0))
            t = np.arange(face.SUB + 1) / face.SUB
            for r in range(face.ROWS):
                for c in range(face.COLS):
                    a, b, d, e = D[r, c], D[r, c + 1], D[r + 1, c], D[r + 1, c + 1]
                    card = (a * (1 - t)[None, :] + b * t[None, :]) * (1 - t)[:, None] + (d * (1 - t)[None, :] + e * t[None, :]) * t[:, None]
                    self.assertTrue((card <= Y[r * 4:(r + 1) * 4 + 1, c * 4:(c + 1) * 4 + 1] + 1e-12).all())
        D, _ = face.hug(bump, 0.0)
        self.assertEqual(float(D[0, 0]), 0.0)                 # away from the bump the card stays on the face
        self.assertGreater(float(D.min()), -0.008)             # a step mid-quad: its corners go at most about twice as far
        sphere = -np.sqrt(np.maximum(0.15 ** 2 - (np.linspace(-0.04, 0.04, C)[None, :] ** 2 + np.linspace(-0.02, 0.02, R)[:, None] ** 2), 0))
        D, _ = face.hug(sphere, 0.0)
        self.assertLess(float(np.abs(D - sphere[::face.SUB, ::face.SUB]).max()), 0.0002)   # a round face: on it
        Y = flat.copy()
        Y[:, :8] = np.nan
        self.assertEqual(face.hug(Y, 0.01)[1], (face.ROWS + 1) * 2)

    def test_the_gap_limit_allows_a_proud_mouth(self):
        self.assertEqual(face.gap_limit(None, 0.004), (0.003, 0.0))
        self.assertEqual(face.gap_limit(0.002, 0.004), (0.003, 0.0))    # a mouth behind the skin: no allowance
        self.assertEqual(face.gap_limit(-0.00373, 0.0044), (0.006, 0.003))    # 6.7 mm, capped at 6
        self.assertEqual(face.gap_limit(-0.001, 0.004), (0.004, 0.001))
        self.assertEqual(face.gap_limit(-0.002, 0.0005), (0.0035, 0.0005))  # no more than the card was pushed
        self.assertEqual(face.gap_limit(-0.002, None), (0.003, 0.0))
        self.assertEqual(face.gap_limit(-0.02, 0.02), (face.GAP_MOST, 0.003))   # capped: a badly placed card still fails

    def test_reasons(self):
        info = {'gap_m': {'rest': 0.002, 'look': 0.0025, 'nod': 0.002, 'limit': 0.003}, 'card': {'misses': 0},
                'uncovered': 0, 'sheet': {'same': []}}
        self.assertEqual(face.reasons(info), [])
        self.assertEqual(face.reasons(dict(info, uncovered=None)), [])     # nothing painted to cover
        bad = dict(info, gap_m=dict(info['gap_m'], nod=0.0045), card={'misses': 2}, uncovered=5, sheet={'same': [[0, 1]]})
        got = face.reasons(bad)
        self.assertEqual(len(got), 4)
        self.assertTrue(got[0].startswith('the card is 4.5 mm from the face (limit 3.0 mm'), got[0])
        self.assertIn('2 of the card', got[1])
        self.assertIn('5 cells of the painted mouth', got[2])
        self.assertIn('[[0, 1]] look the same', got[3])
        self.assertEqual(face.reasons(dict(info, gap_m=dict(info['gap_m'], rest=0.0045, limit=0.006))), [])

    def test_the_blink(self):
        self.assertEqual(face.blink_of(CUTE, False, EYES), ('texture', None, None))
        mode, why, warn = face.blink_of(BLOCKY, False, None)
        self.assertEqual((mode, why == warn), ('none', True))               # #15's Q4: off, with a WARN
        self.assertIn('no painted eyes', warn)
        self.assertEqual(face.blink_of(CUTE, True, EYES), ('none', 'off: --no-blink', None))
        self.assertEqual(face.blink_of(dict(CUTE, face=dict(CUTE['face'], blink=False)), False, EYES)[:2],
                         ('none', 'off: the style cute has face.blink false'))
        f = face.face_record('texture', BLOCKY['face']['shapes'], mouths.names(BLOCKY['face']['shapes']), 'texture')
        self.assertEqual(f['blink'], 'texture')
        self.assertEqual(model.problems(record(face=f, checks={'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'})), [])

    def test_the_card_s_width(self):
        eyes = [dict(x0=0.03, x1=0.06), dict(x0=-0.06, x1=-0.03)]
        thin, moustache = dict(w=0.02, h=0.004), dict(w=0.12, h=0.03)
        self.assertEqual(face.card_width(0.29, 0.34, 2.0, thin, None), (0.29 * 0.34, 'style'))
        self.assertEqual(face.card_width(0.22, 0.2, 2.0, moustache, eyes), (0.12 * face.GROW, 'painted'))
        self.assertEqual(face.card_width(0.29, 0.8, 2.0, thin, eyes), (0.12, 'style'))       # a wide hat is no wide face

    def test_the_card_stays_under_the_eyes(self):
        """It goes down as far as it still covers the painted mouth, and only then gets smaller; what is given is kept"""
        eyes = [dict(x0=0.03, x1=0.06, x=0.045, z0=0.09, z1=0.13), dict(x0=-0.06, x1=-0.03, x=-0.045, z0=0.092, z1=0.13)]
        line = dict(z0=0.071, z1=0.075, w=0.023, h=0.004)
        def top(at): x, z, w = at; return round(z + w / 4, 5)
        self.assertEqual(face.under_eyes((0, 0.073), 0.05, 2.0, eyes, line), (0, 0.073, 0.05))              # between the eyes: as it is
        self.assertEqual(face.under_eyes((0, 0.073), 0.1, 2.0, None, line), (0, 0.073, 0.1))
        low = face.under_eyes((0, 0.073), 0.1, 2.0, eyes, line)
        self.assertEqual((low[2], top(low)), (0.1, 0.09))                                                    # down, as wide
        high = dict(z0=0.083, z1=0.087, w=0.023, h=0.004)
        got = face.under_eyes((0, 0.085), 0.1, 2.0, eyes, high)
        self.assertLess(got[2], 0.1); self.assertEqual(top(got), 0.09)                                       # smaller, and it covers the mouth
        self.assertGreaterEqual(got[1] + (1 - mouths.FEATHER) * got[2] / 4, high['z1'] - 1e-9)
        at = face.under_eyes((0, 0.073), 0.1, 2.0, eyes, line, move=False)
        self.assertEqual((at[1], top(at)), (0.073, 0.09))                                                    # --mouth: smaller there
        self.assertEqual(face.under_eyes((0, 0.085), 0.1, 2.0, eyes, high, shrink=False)[2], 0.1)             # --mouth-w: its size
        self.assertEqual(face.under_eyes((0, 0.088), 0.1, 2.0, eyes, line, move=False), (0, 0.088, 0.06))    # --mouth close under them: between them
        big = dict(z0=0.05, z1=0.0899, w=0.08, h=0.04)
        self.assertAlmostEqual(face.under_eyes((0, 0.07), 0.1, 2.0, eyes, big)[2], 0.08 * face.GROW)          # never too small for the mouth
        self.assertEqual(face.over_eyes(0, 0.073, 0.1, 0.05, eyes), 0.008)
        self.assertEqual(face.over_eyes(*low, 0.05, eyes), 0.0); self.assertEqual(face.over_eyes(0, 0.088, 0.06, 0.03, eyes), 0.0)

    def test_where_the_card_is_tried(self):
        """The style's width first, then narrower down to the default; under the eyes and a nose, but where a hand puts it it stays"""
        eyes = [dict(x0=0.03, x1=0.09, x=0.06, z0=0.12, z1=0.16), dict(x0=-0.09, x1=-0.03, x=-0.06, z0=0.12, z1=0.16)]
        nose, line = dict(x0=-0.01, x1=0.01, x=0.0, z0=0.08, z1=0.1), dict(z0=0.069, z1=0.071, w=0.02, h=0.002)
        at = (0, 0.07); head = 0.34
        spots, by = face.places(CUTE, at, head, 2.0, eyes, None, line)
        self.assertEqual((by, [round(w / head, 4) for _, _, w in spots]), ('style', [0.29, 0.2667, 0.2433, 0.22]))
        self.assertEqual([round(w / head, 4) for _, _, w in face.places(BLOCKY, at, head, 2.0, eyes, None, line)[0]], [0.22])
        self.assertTrue(all(z == 0.07 for _, z, _ in spots))
        under, _ = face.places(CUTE, at, head, 2.0, eyes, nose, line)
        self.assertTrue(all(z + w / 4 <= nose['z0'] + 1e-9 for _, z, w in under)); self.assertLess(under[0][1], 0.07)
        by_hand, _ = face.places(CUTE, at, head, 2.0, eyes, nose, None, given=True)
        self.assertEqual({(x, z) for x, z, _ in by_hand}, {at}); self.assertAlmostEqual(by_hand[0][2], 0.29 * head)
        self.assertEqual(face.places(CUTE, at, head, 2.0, eyes, nose, line, given_w=0.05)[1], 'given')
        self.assertEqual([w for *_, w in face.places(CUTE, at, head, 2.0, eyes, None, line, given_w=0.05)[0]], [0.05])
        close = (0, 0.11)                                                    # right under the eyes, where a wide card would reach over them
        self.assertEqual({(x, z) for x, z, _ in face.places(CUTE, close, head, 2.0, eyes, None, None, given=True)[0]}, {close})
        self.assertEqual([w for *_, w in face.places(CUTE, close, head, 2.0, eyes, None, None, given_w=0.09)[0]], [0.09])
        self.assertEqual(face.places(CUTE, close, head, 2.0, eyes, None, None, given=True, given_w=0.09)[0], [(*close, 0.09)])

    def test_which_eyes_the_card_is_held_against(self):
        """Those found, and those given by hand that are the found ones; a guessed size gives no number, never 0"""
        found = [dict(x0=0.03, x1=0.06, z0=0.09, z1=0.13), dict(x0=-0.06, x1=-0.03, z0=0.09, z1=0.13)]
        given = [[dict(e, measured=m) for e in found] for m in (True, False)]; mixed = [given[0][0], given[1][1]]
        over, clear = (0, 0.08, 0.1, 0.05), (0, 0.05, 0.1, 0.05)
        for eyes, at_over, at_clear in ((found, 0.015, 0.0), (given[0], 0.015, 0.0), (given[1], None, None), (mixed, 0.015, None), (None, 0.0, 0.0)):
            self.assertEqual((face.held_eyes(*over, eyes), face.held_eyes(*clear, eyes)), (at_over, at_clear))

    def test_a_wide_head_gets_a_narrower_mouth(self):
        """The first width the check itself passes: a wide head's holds at rest and stands off in a nod, and a width between may fail
        where a narrower one passes; with none the widest, for the check to say why"""
        spots = [(0, 0.05, w) for w in (0.12, 0.11, 0.1, 0.09)]; asked = []
        def nod(worst): return lambda s: asked.append(s[2]) or not face.too_far({'rest': 0.0025, 'look': 0.0026, 'nod': worst[s[2]], 'limit': 0.003})
        self.assertEqual(face.settle(spots, nod({0.12: 0.0036, 0.11: 0.0029, 0.1: 0.002, 0.09: 0.002})), spots[1])
        self.assertEqual(face.settle(spots, nod({0.12: 0.0057, 0.11: 0.004, 0.1: 0.0031, 0.09: 0.0029})), spots[3])
        self.assertEqual(face.settle(spots, lambda s: False), spots[0])
        asked.clear(); face.settle([spots[0]] * 2, nod({})); self.assertEqual(asked, [])                      # one place: nothing to choose

    def test_mouth_reasons(self):
        good = {'gap_m': {'rest': 0.002, 'look': 0.002, 'nod': 0.003, 'limit': 0.003}, 'card': {'misses': 0, 'over_eyes_m': 0.0}, 'uncovered': 0, 'sheet': {'same': []}}
        self.assertEqual(face.reasons(good), [])
        self.assertEqual(face.reasons(dict(good, card={'misses': 0, 'over_eyes_m': None})), [])               # eyes of a guessed size
        for changed, said in (({'gap_m': dict(good['gap_m'], nod=0.0036)}, 'the card is 3.6 mm from the face'), ({'card': {'misses': 2, 'over_eyes_m': 0.0}}, 'no face behind them'),
                              ({'card': {'misses': 0, 'over_eyes_m': 0.004}}, 'the card covers the lowest 4.0 mm of the eyes'),
                              ({'uncovered': 3}, '3 cells of the painted mouth'), ({'sheet': {'same': [[0, 1]]}}, 'look the same')):
            got = face.reasons(dict(good, **changed)); self.assertEqual(len(got), 1, said); self.assertIn(said, got[0])

    def test_the_moods_a_face_gets(self):
        """Each of the style's that the art (or the owner's own pictures) has both mouths for; laughing eyes need lids. The record passes model.py's
        check, and one that names a picture it has not does not"""
        for st in (CUTE, BLOCKY):
            art, shapes = face.art_of(st), st['face']['shapes']; moods = face.moods_of(st, art, shapes)
            self.assertEqual(list(moods), list(model.styles.MOODS))
            self.assertEqual((moods['laugh']['eyes'], moods['sad']['eyes'], face.moods_of(st, art, shapes, lids=False)['laugh']['eyes']), ('up', 'open', 'open'))
            names = mouths.names(shapes); every = names + face.mood_images(shapes, art); self.assertEqual(len(set(every)), len(every)); self.assertEqual(mouths.missing(every, art), [])
            for m, v in moods.items():                                       # as it talks: open is its open mouth, no letter shows another mood's rest
                self.assertEqual((v['shapes']['D'], list(v['shapes'])), (m + '-open', list('ABCDEFGH')))
                self.assertGreaterEqual(sum(v['shapes'][c] != shapes[c] for c in 'ABCDEFGH'), 4, (art, m))
            f = face.face_record('texture', shapes, every, 'texture', moods=moods, brows='texture')
            ok = {'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'}
            self.assertEqual(model.problems(record(face=f, checks=ok)), [])
            self.assertTrue(any('face.moods.happy.mouth: not in face.images' in p for p in model.problems(record(face=dict(f, images=names), checks=ok))))
            old = {m: {k: w for k, w in v.items() if k != 'shapes'} for m, v in moods.items() if m != 'cry'}       # a face made before moods had shapes
            self.assertEqual(model.problems(record(face=dict(f, moods=old), checks=ok)), [])
            for bad in (dict(moods['sad']['shapes'], B='gone'), {'A': 'sad'}): self.assertTrue(model.problems(record(face=dict(f, moods=dict(moods, sad=dict(moods['sad'], shapes=bad))), checks=ok)))
        self.assertNotIn('moods', face.face_record('texture', shapes, names))

    def test_every_mood_s_picture_is_its_own(self):
        """no two alike; a smile bends up and a sad mouth down; the eye of a laugh curves up, a blink's down"""
        ink = (0.2, 0.1, 0.1)
        for st in (CUTE, BLOCKY):
            art = face.art_of(st); shapes = st['face']['shapes']; names = face.mood_images(shapes, art)
            px = {n: mouths.draw(n, art, SKIN, ink)[..., :3] for n in names + mouths.names(shapes)}
            for a, b in itertools.combinations(names, 2): self.assertGreater(float(np.mean(np.abs(px[a] - px[b]).max(-1) > 0.1)), 0.01, (art, a, b))
            for n in names: self.assertTrue(all(np.abs(px[n] - px[x]).max() > 0.1 for x in mouths.names(shapes)), (art, n))
            def bend(image, skin=np.array(SKIN)):
                """how much lower the drawing is in its middle than at its ends, rows"""
                on = np.abs(image[..., :3] - skin).max(-1) > 0.1; cols = np.where(on.any(0))[0]; row = lambda c: np.where(on[:, c])[0].mean()
                return np.mean([row(c) for c in cols[len(cols) * 2 // 5:len(cols) * 3 // 5]]) - (row(cols[0]) + row(cols[-1])) / 2
            self.assertGreater(bend(px['happy']), 0, art); self.assertLess(bend(px['sad']), 0, art)
            for c, n in shapes.items():                                    # and so are those it talks with
                for m, way in (('happy', 1), ('sad', -1)):
                    if mouths.said(art, m, n) not in (n, m): self.assertGreater(way * bend(px[mouths.said(art, m, n)]), 0, (art, m, c))
            up, down = (bend(mouths.lid(art, SKIN, ink, (16, 8) if art == 'pixel' else (256, 256), up=u)) for u in (True, False)); self.assertLess(up, 0, art); self.assertGreaterEqual(down, 0, art)

    def test_a_mouth_is_solid_where_it_is_drawn(self):
        """none reaches into the card's faded edge, whatever the picture's size; and the line grows with it"""
        for art in ('smooth', 'pixel'):
            for n in mouths.SHAPES[art]:
                for k in (1, 4) if art == 'smooth' else (1,):
                    w, h = (k * v for v in mouths.SIZE[art]); px = mouths.draw(n, art, SKIN, DARK, (w, h)); on = np.abs(px[..., :3] - SKIN).max(-1) > 0.1
                    self.assertTrue(on.any()); self.assertGreaterEqual(float(px[on][:, 3].min()), 0.98, (art, n, k))
        ink = (0.0, 0.0, 1.0); line = lambda k: np.mean(np.abs(mouths.draw('laugh-open', 'smooth', SKIN, ink, (256 * k, 128 * k))[..., :3] - ink).max(-1) < 0.1)
        self.assertAlmostEqual(line(4) / line(1), 1.0, delta=0.15)

    def test_what_each_mood_says_a_letter_with(self):
        """an open letter is never the mouth of the pause; the wider the letter, the more it opens; each is its own letter's, bent; a cry trembles"""
        dark = lambda art, n: float(np.mean(np.abs(mouths.draw(n, art, SKIN, DARK)[..., :3] - SKIN).max(-1) > 0.1))
        for st in (CUTE, BLOCKY):
            art = face.art_of(st); moods = face.moods_of(st, art, st['face']['shapes'])
            for m, v in moods.items():
                for c in 'CDH': self.assertNotEqual(v['shapes'][c], v['mouth'], (art, m, c))
                self.assertGreater(dark(art, v['shapes']['D']), dark(art, v['shapes']['C']), (art, m))
        for art in ('smooth', 'pixel'):                                          # a surprise is round: narrower than a smile, open and in the pause; pressed lips stay pressed
            wide = lambda n: int(np.sum((np.abs(mouths.draw(n, art, SKIN, DARK)[..., :3] - SKIN).max(-1) > 0.1).any(0)))
            for n in ('', '-open'): self.assertLess(wide('surprised' + n), 0.8 * wide('happy' + n), (art, n))
            for n in ('a', 'closed'): self.assertEqual(mouths.said(art, 'surprised', n), n)
        for m in ('happy', 'sad', 'angry'):
            for c in 'ceg': self.assertEqual(mouths.said('smooth', m, c), f'{m}-{c}')
            self.assertGreater(mouths.FEEL[f'{m}-c'][0], 1.2 * mouths.FEEL[f'{m}-e'][0])                       # (C is broad, E round)
        for art, turns in (('smooth', 3), ('pixel', 3)):
            on = np.abs(mouths.draw('cry', art, SKIN, DARK)[..., :3] - SKIN).max(-1) > 0.1; cols = np.where(on.any(0))[0]; y = np.array([np.where(on[:, c])[0].mean() for c in cols])
            way = np.sign(np.diff(y)); way = way[way != 0]; self.assertGreaterEqual(int(np.sum(way[1:] != way[:-1])), turns, art)

    def test_the_patch_over_a_brow(self):
        """it covers the old brow with room to spare where it is opaque; it will not do when some of the brow shows, or it has no face behind it"""
        for art in ('smooth', 'pixel'):
            for w, h in ((0.05, 0.012), (0.03, 0.004), (0.02, 0.018)):
                c = face.cover_box(dict(x=0.04, z=0.1, w=w, h=h), art); W, H = (face.LID_GROW * c[k] for k in 'wh')
                self.assertGreaterEqual(float(mouths.backing_alpha(1.05 * w / W, 1.05 * h / H, art)), 0.99 if art == 'pixel' else face.OPAQUE, (art, w, h)); self.assertTrue(W > 1.1 * w and H > 1.1 * h)
        near, far = ({p: d for p, _ in face.POSES} | {'limit': 0.003} for d in (0.001, 0.01))
        self.assertIsNone(face.unlike_cover('pixel', near, 0, 0)); self.assertIsNone(face.unlike_cover('smooth', far, 0, 0))
        for args, words in ((('pixel', far, 0, 0), '10.0 mm from the face'), (('smooth', near, 3, 0), '3 cells of them show'), (('smooth', near, 0, 2), 'no face behind')): self.assertIn(words, face.unlike_cover(*args))

    def test_what_the_owner_is_told_of_the_moods(self):
        moods = face.moods_of(BLOCKY, 'pixel', BLOCKY['face']['shapes']); every = set(face.mood_images(BLOCKY['face']['shapes'], 'pixel'))
        self.assertEqual((face.moods_warnings(moods, {}, None, True), face.moods_warnings(moods, every | {'closed'}, None, True)), ([], []))
        said, = face.moods_warnings(moods, every - {'sad', 'laugh-open', 'happy-half'}, None, True); self.assertIn('--images has no happy-half.png, sad.png, laugh-open.png', said)
        for lids, where in ((True, 'in its mouth and eyes only: why'), (None, 'in its mouth only: why')):
            said, = face.moods_warnings(moods, {}, 'why', lids); self.assertIn('its own eyebrows', said); self.assertIn(where, said)

    def test_what_the_owner_is_told_of_a_shape_key_face_s_moods(self):
        """every line key_moods() has, a mood that doesn't hold, and no moods at all; those that hold are shown, the crying one with its tears"""
        mix = lambda k: dict(brows={k: 1.0}, lids={}, mouth={}, talk={}, eyes='open'); shapes = dict.fromkeys('ABCDEFGHX', {}); weep = {'tear-l': 1, 'tear-r': 2}
        def told(moods, far, said=(), weeps=lambda looks, mouths: (weep, {'mode': 'texture'})):
            info = {'warnings': []}
            with mock.patch.object(face, 'key_moves', lambda *a: (far, [])), mock.patch.object(face, 'key_zone', lambda *a: None), mock.patch.object(face, 'key_tiles') as tiles: held = face.show_moods([], set(), moods, 'own', list(said), shapes, {}, {}, set(), 'x.png', info, weeps)
            return held, info['warnings'], tiles.call_args and tiles.call_args.args[-1]
        held, words, cries = told({'happy': mix('a'), 'angry': mix('b'), 'cry': mix('c')}, [0.01, 0.0, 0.01], ['a word of the map'])
        self.assertEqual((list(held[0]), held[0]['cry']['tears'], 'tears' in held[0]['happy'], held[1], cries), (['happy', 'cry'], True, False, weep, [False] * 3 + [True] * 2)); self.assertEqual((words[0], len(words)), ('a word of the map', 2)); self.assertIn('no mood "angry": its keys move the face less', words[1])
        held, words, _ = told({'cry': mix('c')}, [0.01], weeps=lambda looks, mouths: ({}, {'mode': 'none', 'why': 'its eyes are not found'})); self.assertEqual((held, words), (({'cry': mix('c')}, {}), ['it cries without tears: its eyes are not found']))
        held, words, tiles = told({}, []); self.assertEqual((held, tiles, len(words)), (({}, {}), None, 1)); self.assertIn('no moods', words[0])

    def test_the_tears_pictures(self):
        """nothing, then the water comes, drop after drop falls and it dries: each goes on from the one before, also where the drops go round"""
        names = [tears.step(k)[0] for k in range(1, tears.COUNT)]; self.assertEqual([(n, names.count(n)) for n in dict.fromkeys(names)], list(tears.STEPS)); run, dry = names.index('run') + 1, names.index('dry') + 1; self.assertEqual(tears.FPS, kfaces.WEPT)
        for art, size in (('smooth', (80, 120)), ('pixel', (3, 9)), ('smooth', (80, 480)), ('pixel', (5, 4))):
            every = [tears.draw(k, art, size) for k in range(tears.COUNT)]; wet = [float(p[..., 3].sum()) for p in every]; self.assertEqual({p.shape for p in every}, {(size[1], size[0], 4)}); self.assertEqual(wet[0], 0.0); self.assertTrue(all(0 <= p.min() and p.max() <= 1 for p in every)); self.assertGreater(min(wet[3:-1]), 0)
            if art == 'smooth':
                jump = lambda a, b: float(np.abs(every[a][..., 3] - every[b][..., 3]).sum()) / max(wet); self.assertLess(max([jump(k, k + 1) for k in range(1, tears.COUNT - 1)] + [jump(dry - 1, run), jump(run - 1, dry), jump(1, 0), jump(tears.COUNT - 1, 0)]), 0.4)
                way = [np.nonzero(np.abs(p[..., :3] - tears.EDGE).max(2) * 1.0 + (p[..., 3] < 0.9) < 0.05)[0].max() for p in every[run + 9:run + 25]]; self.assertEqual(way, sorted(way)); self.assertGreater(way[-1] - way[0], 0.25 * size[1])      # the drop: down, never up
            sheet = tears.atlas(art, size); r, c = divmod(40, tears.PER_ROW); np.testing.assert_array_equal(sheet[r * size[1]:(r + 1) * size[1], c * size[0]:(c + 1) * size[0]], every[40])

    def test_where_the_tears_run(self):
        """from under the eye down the cheek, over a moulded edge, while there is a face; narrower where that is short; a pixel face's in its own pixels, with a middle"""
        e = {'x': 0.05, 'z': 0.15, 'w': 0.04, 'h': 0.05, 'x0': 0.03, 'x1': 0.07, 'z0': 0.125, 'z1': 0.175}
        S = lambda low=-9, steep=(9, 9), way=-1.0: dict(bvh=NS(ray_cast=lambda p, _: (None,) * 4 if p[2] < low else (1, NS(y=-0.1 if steep[0] < p[2] < steep[1] else way), 0, 0)))
        with mock.patch.object(face, 'Vector', tuple, create=True):
            card = lambda s, art='smooth', cell=0.01: face.tear_card(s, e, 1.0, -1, art, cell); (x, z), (w, h) = card(S()); top, low = z + h / 2 - 1, z - h / 2 - 1; self.assertAlmostEqual(x, 0.05); self.assertAlmostEqual(w, face.lid_box(e)['w']); self.assertTrue(e['z0'] < top < e['z'] and 0.015 < low < 0.025, (top, low))
            for same in (S(steep=(1.08, 1.086)), S(way=1.0)): self.assertEqual(card(same), ((x, z), (w, h)))
            for less in (S(low=1.09), S(steep=(-9, 1.09))): (_, z), (w, h) = card(less); self.assertTrue(1.089 < z - h / 2 < 1.094); self.assertTrue(e['z0'] < z + h / 2 - 1 <= top); self.assertTrue(0.7 < w / h < 0.85)
            self.assertIsNone(card(S(low=1.12))); self.assertIsNone(card(S(low=1.105), 'pixel'))
            self.assertAlmostEqual(face.tear_card(S(), dict(e, w=0.004, h=0.004), 1.0, -1, 'smooth', 0.01, 0.03)[1][0], 0.03)
            _, (w, h) = card(S(), 'pixel', 0.0095); self.assertEqual(round(w / 0.0095, 6) % 2, 1.0); self.assertAlmostEqual(h / 0.0095, round(h / 0.0095))
            for eyes, why in (([], 'eyes are not found'), ([e, dict(e, x=9)], 'too little cheek')):
                with mock.patch.object(face, 'tear_card', lambda S, e, *a: None if e['x'] == 9 else 1): got, info = face.put_tears(NS(cid='C01'), None, eyes, CUTE, 'smooth', dict(base=1.0, y0=-1, w=0.2), {}, 0.001, [0, 0, 0], 0.01)
                self.assertEqual(got, {}); self.assertIn(why, info['why']); self.assertEqual((len(face.no_tears({'cry': {}}, info)), face.no_tears({'sad': {}}, info)), (1, []))

    def on_a_wall(self):
        """a cheek of two triangles, 1 m wide and high, at y 0; its nearest-point tree stood in for"""
        rest = np.array([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], float); T = np.array([(0, 1, 2), (0, 2, 3)])
        near = lambda p: (np.array([p[0], 0.0, p[2]]), None, 0 if p[0] >= p[2] else 1, abs(p[1]))
        with mock.patch.object(face, 'BVHTree', NS(FromPolygons=lambda *a: NS(find_nearest=near)), create=True): return face.Skin(T, rest), rest

    def test_what_lies_on_the_skin_goes_with_it(self):
        """by its place in the triangle under it"""
        with mock.patch.object(face, 'Vector', tuple, create=True):
            skin, rest = self.on_a_wall(); pose = rest + [(0, 0, 0), (0, -0.1, 0), (0, -0.1, 0.2), (0, 0, 0.2)]          # out to the right, up at the top
            for at, goes in (((0.0, -0.01, 0.0), (0, 0, 0)), ((1.0, 0, 0.5), (0, -0.1, 0.1)), ((0.25, 0.3, 0.75), (0, -0.025, 0.15))): np.testing.assert_allclose(skin.goes(skin.under([at]), pose)[0], goes, atol=1e-9, err_msg=str(at))
            keys = {}
            block = lambda name: keys.setdefault(name, NS(data=NS(foreach_set=lambda _, co: setattr(keys[name], 'co', np.array(co).reshape(-1, 3))))); block('closed')
            class Mesh(dict):
                data = NS(shape_keys=NS(key_blocks=keys))
                def shape_key_add(self, name, from_mix): return block(name)
            face.follow(Mesh(), skin, [(1.0, -0.002, 0.5), (0.0, -0.002, 0.0)], rest - (0, 0, 0.1), {'smile': pose, 'still': rest - (0, 0, 0.1), 'cry': rest}, {'cry': 1.0}); self.assertEqual((list(keys), keys['smile'].relative_key is keys['closed']), (['closed', 'smile', 'cry'], True))      # drawn for a pose 10 cm over the rest
            np.testing.assert_allclose(keys['closed'].co, [(1.0, -0.002, 0.4), (0.0, -0.002, -0.1)], atol=1e-9); np.testing.assert_allclose(keys['smile'].co, [(1.0, -0.102, 0.6), (0.0, -0.002, 0.0)], atol=1e-9)
            # an eye that goes 20 cm down over a skin that stays: the water at the top goes with it and lies as close, the foot of its way stays
            eye = np.vstack([rest, (0.5, -0.03, 0.9)]); keys.clear(); block('closed'); skin.points = eye
            with mock.patch.object(face, 'BVHTree', NS(FromPolygons=lambda *a: skin.tree), create=True): face.follow(Mesh(), skin, [(0.5, -0.002, 0.1), (0.5, -0.002, 0.8)], eye, {'happy': eye - np.vstack([np.zeros((4, 3)), (0, 0, 0.2)])}, {}, [4])
            np.testing.assert_allclose(keys['happy'].co, [(0.5, -0.002, 0.1), (0.5, -0.002, 0.6)], atol=1e-9); np.testing.assert_allclose(keys['closed'].co, [(0.5, -0.002, 0.1), (0.5, -0.002, 0.8)], atol=1e-9)

    def test_a_drop_hangs_where_the_cheek_turns_under(self):
        """on the skin while that falls back slowly, or comes forward again; no further back than its share of the way down else; each column for itself"""
        card = lambda *ys: [(x, y, z) for z, row in zip((0.0, 0.1, 0.2, 0.3), reversed(ys)) for x, y in zip((0.0, 1.0), row)]
        np.testing.assert_allclose(face.hangs(card((0, 0), (0.05, 0.2), (0.1, 0.4), (0.0, 0.41)), 2, 0.75), card((0, 0), (0.05, 0.075), (0.1, 0.15), (0.0, 0.225)))

    def test_the_skin_past_an_eye_and_over_its_hole(self):
        """a dot that floats before the cheek is not the cheek, and where the skin has a hole the skin round it goes on"""
        P = lambda x, y, z: type('P', (tuple,), dict(y=property(lambda p: p[1])))((x, y, z)); skin = face.Skin.__new__(face.Skin); skin.hole, skin.front = 0.01, NS(ray_cast=lambda *a: (P(0, -0.03, 1), 0, 0, 0))
        with mock.patch.object(face, 'Vector', lambda v: P(*v), create=True):
            for there, y in ((P(0, 0.001, 1), 0.001), (P(0, 0.2, 1), 0.0), (None, 0.0)): skin.tree = NS(ray_cast=lambda *a: (there, 'n', 4, 1), find_nearest=lambda p: (P(0.01, 0.0, 1), 'm', 5, 0)); self.assertEqual(skin.ray_cast((0, -1, 1), 0)[0][1], y)

    def test_a_tear_ends_above_the_mouth(self):
        """as high as it opens in any pose, on the way as it goes with the skin; what is over the first quarter is the eye"""
        tree = lambda *bands: NS(ray_cast=lambda p, _: (1, 1, next((m for lo, hi, m in bands if lo < p[2] < hi), 0), 1)); S = dict(src=[5, 7, 8], cheek=5, bvh=NS(ray_cast=lambda p, _: (p, 1, 0, 1)))
        for down in (0.0, 0.2):
            S['skin'] = NS(under=lambda ps: ps, goes=lambda ps, pose: np.array([(0, 0, -pose)] * len(ps)))
            for trees, far in (([tree()], 1.0), ([tree(), tree((-1, 1.2 - down, 1))], 0.8), ([tree((1.9 - down, 2.0, 2)), tree((-1, 1.2 - down, 1)), tree((-1, 1.5 - down, 1))], 0.5)):
                with mock.patch.object(face, 'Vector', tuple, create=True): self.assertAlmostEqual(face.mouth_under(dict(S, mouths=[(t, down) for t in trees]), 0.1, 0.01, 2.0, 1.0, -1), far, delta=0.03)

    def test_how_the_tears_are_drawn(self):
        """thin and blue as they are; under a dot no wider than it needs; in a style drawn by hand with its line"""
        look = lambda dot, **o: face.tear_look({'materials': {'outline': dict({'on': True, 'uneven': 0, 'of_height': 0, 'color': [0, 0, 0]}, **o)}}, 1.0, {'w': 0.03}, 0.06, dot)
        self.assertEqual((look(False), look(False, on=False, uneven=0.8), look(True)), ({}, {}, {'pool_w': 0.55, 'top': 0.12, 'end': 0.2, 'under': True})); self.assertEqual(look(False, uneven=0.8, of_height=0.018), {'ink': [0, 0, 0], 'line': 0.2 * 0.018 / 0.06 * 80 / 2.8}); self.assertEqual(look(False, uneven=0.8)['line'], 1.5)
        eye = lambda **d: tears.draw(44, 'smooth', (80, 80), **d)[:5, 34:46, 3].max(); self.assertGreater(eye(top=0.12), 0.9); self.assertLess(eye(top=0.12, under=True), 0.6)      # a dot stays clear of the drop that comes
        far = lambda **d: np.nonzero(tears.draw(40, 'smooth', (80, 200), **d)[:, :, 3].max(1) > 0.2)[0].max(); self.assertGreater(far(), 150); self.assertTrue(110 < far(trail=0.6) <= 122)      # the wet line ends over a mouth
        k = 54; plain, pen, small = (tears.draw(k, 'smooth', (80, 200), **d) for d in ({}, {'ink': [0, 0, 0], 'line': 2.0}, {'pool_w': 0.4})); dark = lambda p: ((p[..., :3].max(2) < 0.1) & (p[..., 3] > 0.9)).sum()
        self.assertEqual(dark(plain), 0); self.assertGreater(dark(pen), 200); np.testing.assert_allclose(plain[..., 3], pen[..., 3]); wide = lambda p: int((p[:12, :, 3] > 0.5).any(0).sum()); self.assertGreater(wide(plain), 1.7 * wide(small))

    def test_the_tears_of_a_shape_key_face(self):
        """under the lid that comes down, or a dot that shuts to a line; before the face as far out as it comes, in whichever pose"""
        e = {'x': 0.05, 'z': 0.2, 'w': 0.03, 'h': 0.01}
        for far, low, h in ((0.03, 0.185, 0.03), (0.004, 0.195, 0.01)): got, = face.lids_of([e], np.array([0.001, far])); self.assertAlmostEqual(got['z0'], low); self.assertAlmostEqual(got['h'], h); self.assertEqual(got['x'], 0.05)
        self.assertEqual(face.lids_of(None, np.array([])), [])
        # a dot 28 mm high shuts to a line at its middle: the water stands under its edge, where that is as it cries; a lid that comes down onto a rim that stays says nothing more
        lid = dict(e, z0=0.193); rest = np.array([(0.05, 0, 1.214), (0.05, 0, 1.186), (0.05, 0, 1.1), (-0.05, 0, 1.186)]); shut = rest + [(0, 0, -0.014), (0, 0, 0.014), (0, 0, 0.001), (0, 0, 0.014)]
        self.assertAlmostEqual(face.rims([lid], rest, shut, rest, 1.0)[0]['z0'], 0.186); self.assertAlmostEqual(face.rims([lid], rest, shut, rest - (0, 0, 0.01), 1.0)[0]['z0'], 0.176)
        self.assertEqual(face.rims([lid], rest, np.minimum(rest, shut), rest, 1.0), [lid]); self.assertEqual(list(face.rims([lid], rest, shut, rest, 1.0)[0]['edge']), [1])
        hit = lambda d: NS(ray_cast=lambda at, way: (d, 'n', 7, d) if d else (None,) * 4)
        self.assertEqual([face.Front([hit(d) for d in ds]).ray_cast(0, 0)[0] for ds in ((0.3, 0.2, None), (None, 0.4), (None, None))], [0.2, 0.4, None])

    def test_how_far_a_lid_is_from_its_eye(self):
        """out of the face an eye that stands proud is allowed for, no other way"""
        self.assertAlmostEqual(face.lid_off((0, -0.006, 0), 0.004), 0.002); self.assertAlmostEqual(face.lid_off((0, -0.003, 0), 0.004), 0.0)
        for d in ((0.006, 0, 0), (0, 0, -0.006), (0, 0.006, 0)): self.assertAlmostEqual(face.lid_off(d, 0.004), 0.006)

    def test_a_slit_s_lid(self):
        """a tall narrow eye shuts to a line about as wide as it was tall, short of the other's; any other eye's lid is its own box"""
        eye = lambda x, w, h: dict(x=x, z=0.1, w=w, h=h, x0=x - w / 2, x1=x + w / 2, z0=0.1 - h / 2, z1=0.1 + h / 2)
        self.assertEqual(face.lid_box(eye(0.05, 0.034, 0.037)), dict(eye(0.05, 0.034, 0.037), eye=1.0)); self.assertAlmostEqual(face.lid_box(eye(0.05, 0.01, 0.04))['eye'], 0.01 / 0.036)
        self.assertAlmostEqual(face.lid_box(eye(-0.05, 0.01, 0.04))['w'], 0.036); self.assertAlmostEqual(face.lid_box(eye(-0.05, 0.01, 0.04))['x0'], -0.068)
        self.assertLess(face.lid_box(eye(0.02, 0.01, 0.06))['w'] * face.LID_GROW / 2, 0.02)

    def test_the_moods_look_over_the_eyes_in_use(self):
        """the brows are looked for over the eyes given by hand, not those found"""
        given = [dict(x=x) for x in (0.05, -0.05)]; fm = dict.fromkeys(('rgb', 'hit', 'xs', 'zs')); head = dict(base=0, y0=0, w=1, h=1)
        with unittest.mock.patch.object(face.face_find, 'brows', return_value=(None, 'none here')) as looked:
            info, made = face.put_moods(None, None, fm, dict(eyes=['found'], mask=None), None, given, None, CUTE, 'smooth', SKIN, head, {}, 0, (0, 0, 0), None, 1)
        self.assertIs(looked.call_args.args[4]['eyes'], given); self.assertEqual((info['brows']['why'], made), ('none here', {}))

    def test_a_brow_s_points(self):
        """The same points in every pose; the first pose lies on the old brow; angry the inner end comes down, sad it goes up; a pixel brow moves by
        whole cells"""
        rgb, hit = face_map(EYES + [(-0.065, -0.025, 0.15, 0.157, DARK), (0.025, 0.065, 0.15, 0.157, DARK)])
        found = face_find.brows(rgb, hit, XS, ZS, face_find.find(rgb, hit, XS, ZS, 0.2, 0.2), 0.2, 0.2)[0]
        for art, st in (('smooth', CUTE), ('pixel', BLOCKY)):
            for b, way in zip(found, (1, -1)):
                n, own = brows.strip(art, b, 0.005)['n'], brows.own(b, XS, ZS, art, 0.005)
                self.assertEqual(own.shape, (n, 2)); self.assertAlmostEqual(own[:, 0].min(), b['x0'], delta=1e-4); self.assertAlmostEqual(own[:, 1].mean(), b['z'], delta=0.001)
                ends = {}
                for mood, m in st['face']['moods'].items():
                    p = brows.posed(b, m, art, 0.005); self.assertEqual(p.shape, own.shape)
                    inner = p[:, 0] * way < b['x'] * way; ends[mood] = p[inner][:, 1].mean() - p[~inner][:, 1].mean()
                    if art == 'pixel': np.testing.assert_allclose((p[:, 1] - b['z1']) / 0.005, np.round((p[:, 1] - b['z1']) / 0.005), atol=1e-6)
                self.assertLess(ends['angry'], -0.003); self.assertGreater(ends['sad'], 0.003); self.assertGreater(ends['cry'], 0.003)

    def test_the_eyes_into_the_proportions(self):
        self.assertEqual(face.eyes_point(0.004, -0.07, 0.8, 1.70), [0.004, -0.065, 0.8])
        self.assertEqual(face.eyes_point(0.0, -0.07, 0.8, 0.85), [0.0, -0.0675, 0.8])     # 5 mm at 1.70 m, scaled
        rec = record()
        p = face.with_eyes(rec['proportions'], [0.0, -0.08, 0.93])
        self.assertEqual((p['eyes'], p['bones'], p['head_top']), ([0.0, -0.08, 0.93], rec['proportions']['bones'], rec['proportions']['head_top']))
        self.assertTrue(p['fit'].endswith(face.FIT_EYES))
        self.assertEqual(face.with_eyes(p, [0.0, -0.08, 0.94])['fit'], p['fit'])            # --again: marked once
        self.assertEqual(model.problems(record(proportions=p)), [])
        self.assertTrue(any('eyes' in x for x in model.problems(record(proportions=face.with_eyes(rec['proportions'], [0, 0, 0.1])))))

    def test_the_eyes_before_face_moved_them(self):
        rec = record()
        self.assertEqual(face.first_eyes(rec, {}), rec['proportions']['eyes'])
        moved = record(proportions=face.with_eyes(rec['proportions'], [0.0, -0.08, 0.93]))
        old = {'eyes': {'before': rec['proportions']['eyes'], 'after': [0.0, -0.08, 0.93]}}
        self.assertEqual(face.first_eyes(moved, old), rec['proportions']['eyes'])        # --again keeps the real before
        self.assertEqual(face.first_eyes(moved, {}), [0.0, -0.08, 0.93])
        self.assertEqual(face.first_eyes(rec, old), rec['proportions']['eyes'])

    def test_lid_reasons(self):
        lids = {'mode': 'texture', 'lids': {'misses': 0}, 'uncovered': 0, 'open_m': 0.0,
                'gap_m': {'rest': 0.004, 'look': 0.004, 'nod': 0.005, 'limit': 0.006}}
        self.assertEqual(face.lid_reasons(lids, {'blink': 0.5}), [])
        self.assertEqual(face.lid_reasons({'mode': 'none'}, {'blink': None}), [])
        bad = dict(lids, lids={'misses': 3}, uncovered=7, open_m=0.12, gap_m=dict(lids['gap_m'], nod=0.009))
        got = face.lid_reasons(bad, {'blink': 0.001})
        self.assertEqual(len(got), 5)
        self.assertTrue(got[0].startswith('the closed lids are 9.0 mm from the face (limit 6.0 mm'), got[0])
        self.assertIn('3 of the lids', got[1])
        self.assertIn('7 cells of the painted eyes', got[2])
        self.assertIn('not hidden (a vertex 120.0 mm', got[3])
        self.assertIn('blink looks like the open eyes', got[4])

    def test_the_lids_gap_limit(self):
        self.assertEqual(face.gap_limit(-0.01024, 0.01182, face.LID_GAP_MOST), (0.01324, 0.01024))   # cute-v2's eyes
        self.assertEqual(face.gap_limit(-0.01024, 0.01182, face.LID_GAP_MOST * 1.0 / 1.70), (0.00882, 0.00582))  # at 1.0 m
        self.assertEqual(face.gap_limit(-0.02, 0.02, face.LID_GAP_MOST), (face.LID_GAP_MOST, 0.012))
        self.assertEqual(face.gap_limit(-0.0034, 0.005, face.LID_GAP_MOST * 0.9 / 1.70), (0.0064, 0.0034))

    def test_given_eyes(self):
        self.assertEqual(face.parse_eyes('0.05,0.12,-0.05,0.13'), ((0.05, 0.12), (-0.05, 0.13)))
        for bad in ('0.05,0.12', '-0.05,0.12,0.05,0.12', 'a,b,c,d'):
            with self.assertRaises(ValueError):
                face.parse_eyes(bad)
        found = face_find.find(*face_map(EYES + [MOUTH]), XS, ZS, 0.2, 0.2)['eyes']
        got = face.given_eyes(((0.05, 0.125), (-0.05, 0.125)), found, 0.2)          # the found eyes, nudged: their size
        self.assertEqual([(e['x'], e['w'], e['h']) for e in got], [(0.05, found[0]['w'], found[0]['h']), (-0.05, found[1]['w'], found[1]['h'])])
        self.assertEqual([e['measured'] for e in got], [True, True])
        far = face.given_eyes(((0.06, 0.07), (-0.045, 0.13)), found, 0.2)          # the left eye elsewhere: EYE_GIVEN
        self.assertEqual((round(far[0]['w'], 5), far[1]['w']), (round(face.EYE_GIVEN * 0.2, 5), found[1]['w']))
        bare = face.given_eyes(((0.05, 0.12), (-0.05, 0.12)), None, 0.2)
        self.assertAlmostEqual(bare[0]['w'], face.EYE_GIVEN * 0.2)
        self.assertAlmostEqual(bare[0]['x1'] - bare[0]['x0'], bare[0]['w'], places=5)

    def test_figure_check_reads_the_measured_eyes(self):
        os.makedirs(os.path.join(self.folder, 'check'))
        self.assertIsNone(face.eyes_of(self.folder))
        for by, want in (('painted', True), ('given', True), ('none', False)):
            with open(os.path.join(self.folder, 'check', 'face.json'), 'w') as fh:
                json.dump({'eyes': {'found_by': by, 'surface': [0, -0.07, 0.8]}}, fh)
            self.assertEqual(face.eyes_of(self.folder) is not None, want, by)
        self.assertIn('--extents', face.control_line('f', 'cast/C01-anna/model/v3', 0.9, True))
        self.assertIn('--height 0.9 ', face.control_line('f', 'cast/C01-anna/model/v3', 0.9, True))

    def test_figure_check_reads_where_path_c_s_face_was_measured(self):
        os.makedirs(os.path.join(self.folder, 'check'))
        self.assertEqual(face.measured_at(self.folder), dict.fromkeys(('mouth', 'lids', 'smile', 'cover', 'brows', 'tear-l', 'tear-r')))
        at = [[-0.03, -0.1, 0.7], [0.03, -0.1, 0.7], [0.03, -0.1, 0.73], [-0.03, -0.1, 0.73]]
        with open(os.path.join(self.folder, 'check', 'face.json'), 'w') as fh:
            json.dump({'card': {'corners': at}, 'blink': {'lids': {'hidden_at': [0, 0.03, 0.67]}}}, fh)
        self.assertEqual(face.measured_at(self.folder), {'mouth': at, **dict.fromkeys(('lids', 'smile', 'cover', 'brows', 'tear-l', 'tear-r'), [[0, 0.03, 0.67]] * 4)})
        n = (face.ROWS + 1) * (face.COLS + 1)                                  # the card's: the bottom row, then the top
        self.assertEqual(face.corner_ids(n), [0, face.COLS, n - 1, n - 1 - face.COLS])

    def test_parse_mouth(self):
        self.assertEqual(face.parse_mouth('0.01,0.09'), (0.01, 0.09))
        with self.assertRaises(ValueError):
            face.parse_mouth('0.01')


if __name__ == '__main__':
    unittest.main()
