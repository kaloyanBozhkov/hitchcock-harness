"""Offline tests of the background's plain Python, kit/backdrop.py and kit/picture.py (#16): the plane fills the frame of every
shot, a shot that would show past it and a picture that is too small are refused by name, the key light follows the picture's
bright side, the plain colours, and a phone photo that lies on its side.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_backdrop.py [-v]
No Blender, no network, no money."""
import math, os, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from kit import backdrop as bd, picture

HALF = (13.0, 22.3)          # a 9:16 frame's half angles at a 47 degree lens
AIM = (0.0, 0.0, 0.8)


def view(shot, t, around=270, d=1.2, half=HALF, up=0.0):
    """a camera at compass angle `around` from the character, d m away, aimed at it"""
    a = math.radians(around); pos = (d * math.cos(a), d * math.sin(a), AIM[2] + up)
    return dict(shot=shot, t=t, pos=pos, yaw=around + 180, pitch=-math.degrees(math.atan2(up, d)), half=half, aim=AIM)


def lands(v, place, x, y):
    """where the frame's point (x, y), -1 to 1, falls on the plane, as shares of its size: turned step by step, unlike stand()"""
    rx = lambda p, a: (p[0], p[1] * math.cos(a) - p[2] * math.sin(a), p[1] * math.sin(a) + p[2] * math.cos(a))
    rz = lambda p, a: (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a), p[2])
    d = rz(rx((x * math.tan(math.radians(v['half'][0])), 1.0, y * math.tan(math.radians(v['half'][1]))), math.radians(v['pitch'])), math.radians(v['yaw'] - 90))
    turn = -math.radians(place['compass'] - 90)                                              # into the plane's own axes: x along it, y into it
    p = rz(tuple(a - b for a, b in zip(v['pos'], place['centre'])), turn); d = rz(d, turn); k = -p[1] / d[1]
    assert k > 0
    return 0.5 + (p[0] + k * d[0]) / place['size'][0], 0.5 + (p[2] + k * d[2]) / place['size'][1]


class Stands(unittest.TestCase):
    PUSH = [view('1', t / 4, 268, 1.4 - 0.1 * t) for t in range(5)]
    SCENE = PUSH + [view('2', 1.5, 290, 1.0, up=0.2), view('3', 3.0, 252, 0.7, (8.4, 14.7), up=-0.1)]

    def test_it_fills_the_frame_of_every_shot(self):
        for aspect in (None, 9 / 16, 3 / 2, 0.4):
            place = bd.stand(self.SCENE, aspect)
            for v in self.SCENE:
                for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1), (0, 1), (-1, 0)):
                    with self.subTest(aspect=aspect, shot=v['shot'], t=v['t'], at=(x, y)):
                        u, w = lands(v, place, x, y)
                        self.assertTrue(-1e-6 <= u <= 1 + 1e-6 and -1e-6 <= w <= 1 + 1e-6, (u, w))
            if aspect: self.assertAlmostEqual(place['size'][0] / place['size'][1], aspect)

    def test_it_stands_behind_the_character_square_to_the_cameras(self):
        place = bd.stand([view('1', 0, 180)], distance=2.0)              # a camera in the west looks east
        self.assertAlmostEqual(place['compass'] % 360, 0)
        self.assertEqual([round(c, 6) for c in place['centre']], [2.0, 0.0, 0.8])

    def test_across_picks_the_part_of_a_wide_picture(self):
        shown = lambda a: bd.stand(self.PUSH, 3 / 2, across=a)['boxes'][0]
        self.assertLess(shown(0)[0], 0.03); self.assertGreater(shown(1)[1], 0.97)
        self.assertAlmostEqual(sum(shown(0.5)[:2]) / 2, 0.5, delta=0.02)

    def test_a_shot_past_the_edge_is_refused_by_name_and_time(self):
        swing = [view('4', t / 10, 270 + max(0, t - 5) * 8) for t in range(12)]
        for views, says in ((self.PUSH + [view('side', 6.0, 330)], r'^shot side at 6\.00 s would show past the backdrop\'s edge \(\d\.\d\d m'),
                            (self.PUSH * 3 + swing, r'^shot 4 at 0\.\d0 s would show past'),
                            (self.PUSH * 3 + [view('back', 7.5, 90)], r'^shot back at 7\.50 s looks past the backdrop')):
            with self.subTest(says=says), self.assertRaisesRegex(bd.Edge, says): bd.stand(views, 9 / 16)

    def test_a_picture_too_small_is_refused_with_the_size_it_needs(self):
        frame = (1080, 1920); place = lambda size: bd.stand(self.SCENE, size[0] / size[1])
        self.assertIsNone(bd.fault((1056, 1888), place((1056, 1888)), self.SCENE, frame, 0.012))      # FLUX.2's upright size
        for size, blur in (((300, 533), 0.012), ((640, 480), 0.012), ((700, 1244), 0.0)):
            with self.subTest(size=size):
                said = bd.fault(size, place(size), self.SCENE, frame, blur)
                self.assertRegex(said, r'^the picture is too small: %dx%d px, and shot 3 shows \d+%% of its width\. It needs at least \d+x\d+ px$' % size)
                needs = tuple(int(n) for n in said.split('at least ')[1].split(' ')[0].split('x'))
                self.assertIsNone(bd.fault(needs, place(needs), self.SCENE, frame, blur))


class Light(unittest.TestCase):
    def room(self):
        img = np.full((90, 160, 3), 0.08); img[30:70, 8:40] = (1.0, 0.7, 0.4); return img             # a warm window on the left

    def test_the_key_follows_the_bright_side(self):
        img = self.room(); a, b = picture.look(img), picture.look(img[:, ::-1])
        self.assertLess(a['side'], -0.3); self.assertAlmostEqual(a['side'], -b['side'])
        self.assertEqual((bd.key_compass(90, a['side']), bd.key_compass(90, b['side'])), (210.0, 330.0))   # cameras look north: from the south-west, the south-east
        self.assertTrue(a['rgb'][0] == 1 and a['rgb'][0] > a['rgb'][1] > a['rgb'][2] > 0.75, a['rgb'])     # warm, never orange
        self.assertEqual(a['rgb'], b['rgb'])

    def test_an_even_picture_still_lights_from_a_side(self):
        for img in (np.full((9, 16, 3), 0.5), np.zeros((9, 16, 3))):
            l = picture.look(img); self.assertEqual(l['fill'], [1, 1, 1])
            self.assertIn(bd.key_compass(90, l['side']), (240.0, 300.0))

    def test_deeper_mid_tones_leave_the_window_bright(self):
        img = self.room(); img[30:70, 8:40] = 1.0; out = picture.deepened(img, 0.5)
        self.assertAlmostEqual(out[0, 0, 0], 0.04); self.assertAlmostEqual(out[50, 20, 0], 1.0); self.assertIs(picture.deepened(img, 1.0), img)

    def test_the_blur(self):
        img = self.room(); out = picture.blurred(img, 6)
        self.assertEqual(out.shape, img.shape); self.assertAlmostEqual(out.mean(), img.mean(), delta=0.01)
        self.assertLess(np.abs(np.diff(out, axis=1)).max(), 0.1 * np.abs(np.diff(img, axis=1)).max())
        self.assertAlmostEqual(out[0, -1, 0], 0.08, places=6)                                             # the far corner does not see the other edge
        self.assertIs(picture.blurred(img, 0), img)


class Colours(unittest.TestCase):
    def test_every_colour_leaves_the_face_the_brightest(self):
        for name in list(picture.COLOURS) + ['#7FB7A6']:
            for soft in (True, False):
                with self.subTest(name=name, soft=soft):
                    img = picture.sweep(90, 160, picture.colours(name), (0.5, 0.6), soft); y = picture.srgb(img) @ picture.LUMA
                    self.assertTrue(0.3 < y.min() < y.max() < 0.92, (y.min(), y.max()))
                    self.assertGreater(y.max() - y.min(), 0.15)                                           # not one flat colour
                    self.assertLess(picture.look(img)['side'], 0)                                         # its glow on the left

    def test_what_colours_takes(self):
        self.assertTrue(np.allclose(picture.colours(['#ffffff', '000000'])[:2], [[1, 1, 1], [0, 0, 0]]))
        for c in ('beige', '#12345', ['#111111'] * 4, []):
            with self.subTest(c=c), self.assertRaises(ValueError): picture.colours(c)


class Phones(unittest.TestCase):
    def test_a_photo_that_lies_on_its_side(self):
        with tempfile.TemporaryDirectory() as d:
            for turn, ext, lies in ((6, 'jpg', True), (3, 'jpg', True), (1, 'jpg', False), (None, 'jpg', False), (None, 'png', False)):
                for order in ('<', '>'):
                    with self.subTest(turn=turn, ext=ext, order=order):
                        ex = Image.Exif(); ex.endian = order; ex[0x010F] = 'A phone'
                        if turn: ex[0x0112] = turn
                        p = os.path.join(d, 'x.' + ext); Image.new('RGB', (40, 30)).save(p, **({'exif': ex.tobytes()} if turn else {}))
                        self.assertEqual(picture.lies(p), lies)


if __name__ == '__main__':
    unittest.main()
