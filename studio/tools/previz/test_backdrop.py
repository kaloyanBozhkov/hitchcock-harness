"""Offline tests of the background's plain Python, kit/backdrop.py and kit/picture.py (#16): the plane fills the frame of every
shot, a shot that would show past it and a picture that is too small are refused by name, the key light follows the picture's
bright side (or the side its file or the script says), the plain colours, a phone photo that lies on its side, and backdrop() and
apply() on a scene, Blender a stand-in.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_backdrop.py [-v]
No Blender, no network, no money."""
import contextlib, io, json, math, os, sys, tempfile, unittest
from types import SimpleNamespace as NS
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
from kit import backdrop as bd, picture

HALF = (13.0, 22.3)          # a 9:16 frame's half angles at a 47 degree lens
AIM = (0.0, 0.0, 0.8)


def view(shot, t, around=270, d=1.2, half=HALF, up=0.0, w=0.5):
    """a camera at compass angle `around` from the character, d m away, aimed at it"""
    a = math.radians(around); pos = (d * math.cos(a), d * math.sin(a), AIM[2] + up)
    return dict(shot=shot, t=t, w=w, pos=pos, yaw=around + 180, pitch=-math.degrees(math.atan2(up, d)), half=half, aim=AIM)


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
        main = view('1', 0, 270, w=8.0)                                  # still, 8 s: one frame that stands for all of them
        swing = [view('2', 8 + i / 12, 270 + 2.4 * i, w=2 / 25) for i in range(25)]
        for views, says in (([main, view('side', 8.0, 330, w=2.0)], r"^shot side at 8\.00 s would show past the backdrop's edge \(\d\.\d\d m .*or use a wider picture"),
                            ([view('side', 0, 330, w=2.0), main], r'^shot side at 0\.00 s would show past'),
                            ([main] + swing, r'^shot 2 at (8\.[3-9]\d|9\.\d\d) s would show past'),
                            ([main, view('back', 8.0, 90, w=2.0)], r'^shot back at 8\.00 s looks past the backdrop'),
                            ([main, view('far round', 8.0, 342, w=0.1)], r'^shot far round at 8\.00 s looks past the backdrop')):
            with self.subTest(says=says), self.assertRaisesRegex(bd.Edge, says): bd.stand(views, 9 / 16)

    def test_the_time_a_shot_is_seen_counts_not_its_frames(self):
        main = view('1', 0, 270, w=8.0); push = [view('2', 8 + i / 12, 298, 1.3 - 0.01 * i, w=2 / 25) for i in range(25)]
        place = bd.stand([main] + push, 9 / 16)
        self.assertAlmostEqual(place['looks'], 90); self.assertLess(abs(place['compass'] - 90), 8)
        for side in (-0.5, 0.5):                                         # never more than SIDE off the camera the scene is mostly seen through
            self.assertAlmostEqual(abs(bd.key_compass(place['looks'], side) - 270), bd.SIDE[1])

    def test_a_wide_picture_holds_what_an_upright_one_does_not(self):
        two = [view('ANNA', 0, 243, w=2), view('BEN', 2, 297, w=2)]
        with self.assertRaises(bd.Edge): bd.stand(two, 9 / 16)
        bd.stand(two, 1.6 * 9 / 16); bd.stand(two)                       # a place.py picture, and a colour

    def test_a_picture_too_small_is_refused_with_the_size_it_needs(self):
        frame = (1080, 1920); place = lambda size: bd.stand(self.SCENE, size[0] / size[1])
        self.assertIsNone(bd.fault((1056, 1888), place((1056, 1888)), self.SCENE, frame, 0.012))      # FLUX.2's upright size
        for size, blur in (((300, 533), 0.012), ((640, 480), 0.012), ((700, 1244), 0.0)):
            with self.subTest(size=size):
                said = bd.fault(size, place(size), self.SCENE, frame, blur)
                self.assertRegex(said, r'^the picture is too small: %dx%d px, and shot 3 shows \d+%% of its width\. It needs at least \d+x\d+ px, \d\.\d times as large: render a place so' % size)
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

    def test_a_strong_colour_does_not_turn_the_shadows(self):
        l = picture.look(np.full((9, 16, 3), (1.0, 0.39, 0.11))); self.assertEqual((l['fill'][0], l['fill'][2]), (1, picture.FILL)); self.assertTrue(picture.FILL < l['fill'][1] < 1)
        self.assertGreaterEqual(min(l['rgb']), 0.75)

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

    def test_a_white_hat_and_a_lit_face_stand_out(self):
        light = lambda img, u, v: picture._lab(img[int((v - 0.02) * 160):int((v + 0.02) * 160), int((0.5 + u) * 90):int((0.5 + u) * 90) + 3].reshape(-1, 3))[:, 0].mean()
        for name in picture.COLOURS:                                     # (OKLab lightness: the hat is about 0.94, the lit face 0.74)
            with self.subTest(name=name):
                soft, crisp = (picture.sweep(90, 160, picture.colours(name), (0.5, 0.62), s) for s in (True, False))
                self.assertLess(light(soft, 0.0, 0.88), 0.88); self.assertGreater(light(soft, -0.24, 0.6), 0.90)      # deep above the hat, bright beside the shaded cheek
                self.assertGreater(light(crisp, 0.35, 0.45), 0.845)                                                    # pale beside the lit face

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


class Vec(tuple):
    """as much of mathutils' Vector as the cameras' sums use"""
    def __new__(cls, v): return tuple.__new__(cls, v)
    x, y, z = (property(lambda s, i=i: s[i]) for i in range(3))
    __add__ = lambda s, o: Vec(a + b for a, b in zip(s, o))
    __sub__ = lambda s, o: Vec(a - b for a, b in zip(s, o))
    __mul__ = lambda s, k: Vec(a * k for a in s)
    length = property(lambda s: math.sqrt(sum(a * a for a in s)))


class Thing(dict):
    """an object, a mesh or an image: its custom properties, and whatever is set on it"""


class Pixels:
    def __init__(self, a): self.a = a
    def foreach_get(self, out): out[:] = self.a
    def foreach_set(self, a): self.a = np.array(a)


class Scene(unittest.TestCase):
    """backdrop() in a scene script and apply() in its beauty run, Blender a stand-in that keeps what is made"""
    LINE = [dict(id='1', t0=0, t1=4, diag=47, pos=(0, -1.2, 0.8), pt=AIM), dict(id='2', t0=4, t1=6, diag=47, pos=(0.3, -1.1, 0.8), pt=AIM)]

    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.film = t.name

    def png(self, name='p.png', size=(1080, 1920), side=None, bright=0.5):
        """a dark picture with a red left edge, and a bright band around `bright` of its width"""
        a = np.full((size[1], size[0], 3), 60, np.uint8)
        x = int(bright * size[0]); a[:, max(0, x - size[0] // 10):x + size[0] // 10] = 250
        a[:, :size[0] // 12] = (200, 0, 0)
        p = os.path.join(self.film, name); Image.fromarray(a).save(p)
        if side: picture.mark(p, side)
        return name

    @contextlib.contextmanager
    def blender(self):
        made = []; keep = lambda o: made.append(o) or o
        def load(p):
            im = Image.open(p).convert('RGBA'); return NS(size=im.size, channels=4, is_float=False, pixels=Pixels((np.asarray(im)[::-1] / 255).ravel()))
        def new_image(name, w, h, float_buffer): o = keep(Thing(kind='image', shape=(h, w))); o.pixels = Pixels(None); o.update = o.pack = lambda: None; o.colorspace_settings = NS(name=''); return o
        def new_mesh(name): o = Thing(); o.materials = []; o.from_pydata = lambda *a: None; o.uv_layers = NS(new=lambda: NS(data=[NS() for _ in range(4)])); return o
        def new_object(name, me): o = keep(Thing()); o.data = me; o.name = name; return o
        bpy = mock.MagicMock(); bpy.data.images = NS(load=load, new=new_image, remove=lambda im: None); bpy.data.meshes = NS(new=new_mesh); bpy.data.objects = NS(new=new_object); bpy.data.materials = NS(new=lambda name: mock.MagicMock())
        stubs = {'bpy': bpy, 'bmesh': mock.MagicMock(), 'mathutils': mock.MagicMock(Vector=Vec), 'bpy_extras': mock.MagicMock()}
        was = {n: m for n, m in sys.modules.items() if n == 'kit' or n.startswith('kit.')}
        with mock.patch.dict(sys.modules, stubs):
            for n in was: del sys.modules[n]
            try:
                from kit import cameras, core
                from kit.film import Film
                S = core.S; S.sc = NS(objects=[]); S.sc.collection = NS(objects=NS(link=S.sc.objects.append)); S.film = Film(self.film); S.film_dir = S.film.folder; S.fps = 24
                yield NS(made=made, S=S, cameras=cameras, mod=sys.modules['kit.backdrop'])
            finally:
                for n in [n for n in sys.modules if n == 'kit' or n.startswith('kit.')]: del sys.modules[n]
                sys.modules.update(was)

    def run_scene(self, shots=None, between=None, crisp=False, **words):
        """(the plane, what apply() returned, the painted picture, what was printed)"""
        out = io.StringIO()
        with self.blender() as b, contextlib.redirect_stdout(out):
            for s in shots or self.LINE: b.cameras.shot(s['id'], s['t0'], s['t1'], s['diag'], s['pos'], s['pt'], **{k: v for k, v in s.items() if k in ('move', 'handheld', 'jolts', 'fx')})
            o = b.mod.backdrop(**words); grey = list(o.data.materials)
            if between: between(b)
            style = {'materials': {'texture_filter': 'Closest' if crisp else 'Linear'}, 'render': {'view_transform': 'Standard'}}
            r = b.mod.apply(NS(style=style, size=(54, 96)))
            im = next(o for o in reversed(b.made) if o.get('kind') == 'image'); px = im.pixels.a.reshape(*im['shape'], 4)[..., :3]
        json.dumps(r); self.assertEqual(len(o.data.materials), 1); self.assertIsNot(o.data.materials[0], grey[0])      # painted over the grey one
        return o, r, px, out.getvalue()

    def test_the_key_comes_from_the_side_the_picture_says(self):
        # (cameras look north: the south-west, 180 to 270, is the picture's left)
        left = lambda r: r['light']['compass'] < 270
        for words, want in ((dict(side='right', bright=0.1), 'right'), (dict(side='left', bright=0.9), 'left'), (dict(bright=0.1), 'left'), (dict(bright=0.9), 'right')):
            for flip in (False, True):
                with self.subTest(words=words, flip=flip):
                    o, r, px, said = self.run_scene(picture=self.png(**words), flip=flip)
                    self.assertEqual(left(r), (want == 'left') != flip); self.assertNotIn('guess', said)
                    red = [px[:, i].mean(axis=0) @ (1, -1, 0) for i in (2, -3)]; self.assertEqual(red[1] > red[0], flip)     # the picture itself is turned too
        self.assertFalse(left(self.run_scene(picture=self.png(side='left', bright=0.1), light='right')[1]))                 # the script's word is the last

    def test_the_crop_does_not_turn_the_light(self):
        self.png(size=(2400, 1920), bright=0.62)
        self.assertEqual({self.run_scene(picture='p.png', across=a)[1]['light']['compass'] < 270 for a in (0, 0.45, 0.5, 0.55, 1)}, {False})

    def test_the_key_is_set_for_the_shot_that_is_seen_most(self):
        a = math.radians(28); push = dict(self.LINE[0], id='2', t0=8, t1=10, pos=(1.2 * math.sin(a), -1.2 * math.cos(a), 0.8), move=dict(pos=(1.1 * math.sin(a), -1.1 * math.cos(a), 0.8)))
        r = self.run_scene([dict(self.LINE[0], t1=8), push], picture=self.png(size=(1728, 1920), side='right'))[1]
        self.assertEqual(r['light']['compass'], 315.0)                                                                      # 45 degrees off shot 1's camera, at 270

    def test_a_picture_with_no_clear_side_says_so(self):
        self.assertIn("p.png has no clear bright side; the key light from the ", self.run_scene(picture=self.png(size=(1000, 1800)))[3])
        self.assertNotIn('guess', self.run_scene(picture='p.png', light='left')[3])

    def test_a_colours_key_is_away_from_its_glow(self):
        for flip in (False, True):
            o, r, px, said = self.run_scene(colours='mint', flip=flip); w = px.shape[1]; y = px @ picture.LUMA; glow_left = y[:, :w // 2].mean() > y[:, w // 2:].mean()
            self.assertEqual(glow_left, not flip); self.assertEqual(r['light']['compass'] < 270, not glow_left)

    def test_a_colours_key_stays_wherever_the_head_is_in_the_frame(self):
        for crisp in (False, True):                                      # (far right in a narrow frame, the glow itself is right of the frame's middle)
            for fx in (-0.33, 0.0, 0.33, 0.5):
                for flip in (False, True):
                    with self.subTest(crisp=crisp, fx=fx, flip=flip):
                        turned = fx * 12.04                      # (the camera turns this far to put the head there: half a 47 degree lens)
                        r = self.run_scene([dict(self.LINE[0], fx=fx)], colours='butter', crisp=crisp, flip=flip)[1]
                        self.assertAlmostEqual((r['light']['compass'] - 270) - turned, -45 if flip else 45, delta=0.1)

    def test_the_plane_only_shows_its_colours(self):
        o = self.run_scene(colours='mint')[0]; self.assertEqual((o.visible_shadow, o.visible_diffuse, o.visible_glossy), (False, False, False))

    def test_a_soft_style_gets_deeper_mid_tones_a_crisp_one_does_not(self):
        self.png(); mid = lambda crisp: self.run_scene(picture='p.png', crisp=crisp)[2][:, 20].mean()
        self.assertAlmostEqual(mid(False) / mid(True), bd.DEEP[True], delta=0.03)

    def test_a_move_is_looked_at_all_the_way(self):
        side = (1.2 * math.sin(1.1), -1.2 * math.cos(1.1), 0.8); still = dict(self.LINE[0], t1=8)
        with self.assertRaisesRegex(SystemExit, r'shot 2 at (9|8\.[5-9]).*would show past'):
            self.run_scene([still, dict(self.LINE[0], id='2', t0=8, t1=10, move=dict(pos=side))], picture=self.png())

    def test_the_closest_shot_has_pixels_enough(self):
        near = dict(self.LINE[1], pos=(0, -0.7, 0.8), diag=30); px = self.run_scene([self.LINE[0], near], picture=self.png(size=(2160, 3840)))[2]
        place = bd.stand([view('1', 0, half=(12.04, 20.76)), view('2', 4, d=0.7, half=(7.48, 13.14))], 9 / 16)     # the 47 and 30 degree lenses
        self.assertGreaterEqual(px.shape[0] * min(b[3] - b[2] for b in place['boxes']), 0.98 * 96)              # the frame's 96 rows, in the closest shot too

    def test_a_camera_in_the_hand_gets_room_to_shake(self):
        wide = lambda **k: self.run_scene([dict(self.LINE[0], **k)], colours='mint')[1]['size']
        still, hand, jolt = wide(), wide(handheld=4), wide(handheld=4, jolts=[1.0])
        for i, most in ((0, 0.0062 * 4), (1, 0.0055 * 4)):                                              # what cameras.make_cameras() shakes it by, at 3 m
            self.assertGreaterEqual(hand[i] - still[i], 2 * 3.0 * most)
        self.assertGreater(jolt[1], hand[1])

    def test_what_is_refused(self):
        self.png('small.png', (270, 480)); self.png('ok.png'); e = Image.Exif(); e[0x0112] = 6; Image.new('RGB', (1920, 1080)).save(os.path.join(self.film, 'side.jpg'), exif=e)
        for words, says in ((dict(picture='small.png'), 'too small: 270x480 px'), (dict(picture='side.jpg'), 'lies on its side'), (dict(picture='none.png'), 'no picture none.png'),
                            (dict(picture='../ok.png'), 'outside the film'), (dict(), 'a picture or colours'), (dict(picture='ok.png', colours='mint'), 'a picture or colours'),
                            (dict(picture='ok.png', distance=0), 'distance is metres'), (dict(picture='ok.png', light='top'), "'left' or 'right'"), (dict(colours='mint', light='left'), 'goes with a picture'),
                            (dict(picture='ok.png', across=2), 'across goes from'), (dict(colours='mint', blur=3), 'blur is a share')):
            with self.subTest(words=words), self.assertRaisesRegex(SystemExit, says): self.run_scene(**words)

    def test_a_picture_that_shrank_since_the_previz_stops_the_beauty_run(self):
        self.png()
        with self.assertRaisesRegex(Exception, 'backdrop: the picture is too small: 270x480 px') as e: self.run_scene(picture='p.png', between=lambda b: self.png(size=(270, 480)))
        self.assertEqual(type(e.exception).__name__, 'Refused')

    def test_a_background_that_is_not_backdrops_is_left_alone(self):
        with self.blender() as b, contextlib.redirect_stdout(io.StringIO()):
            b.S.sc.objects.append(Thing(hh_backdrop=True)); s = self.LINE[0]; b.cameras.shot(s['id'], 0, 4, 47, s['pos'], s['pt'])      # as style_check.py does
            self.assertIsNone(b.mod.apply(NS(style={}, size=(54, 96))))

    def test_a_shot_after_the_backdrop_is_refused(self):
        late = lambda b: b.cameras.shot('9', 6, 8, 47, (1.2, 0, 0.8), AIM)
        with self.assertRaisesRegex(SystemExit, r'shot 9 comes after backdrop\(\)'): self.run_scene(colours='mint', between=late)


if __name__ == '__main__':
    unittest.main()
