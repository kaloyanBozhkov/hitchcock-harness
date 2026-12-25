"""Offline tests of the self-made places, tools/blender/place.py (#16), with Blender a stand-in that keeps the shapes: both examples
run in both styles and in both ratios, the wall and the ground fill the picture, its side of light is kept in the file, and what
stops a script leaves nothing behind.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_place.py [-v]
No Blender, no network, no money: how a place looks is seen in Blender only."""
import contextlib, io, json, os, runpy, shutil, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(STUDIO, 'tools', 'previz')]
import numpy  # noqa: F401  (loaded once, before the stand-ins)
from PIL import Image
from kit import picture

EXAMPLES = {n[:-3]: os.path.join(HERE, 'places', n) for n in os.listdir(os.path.join(HERE, 'places')) if n.endswith('.py')}


class Place(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.film = t.name

    def make(self, script, style='cute', ratio='9:16', flags=(), breaks=None):
        """the script run on a film of the style; {mesh name: its corners}, [the lights' places], what it printed"""
        os.makedirs(os.path.join(self.film, 'blender'), exist_ok=True); os.makedirs(os.path.join(self.film, 'previz'), exist_ok=True)
        if style: shutil.copy(os.path.join(STUDIO, 'styles', style, 'style.json'), os.path.join(self.film, 'blender'))
        with open(os.path.join(self.film, 'previz', 'film.json'), 'w') as fh: json.dump({'ratio': ratio}, fh)
        bpy = mock.MagicMock(); shapes, lights = {}, []
        def mesh(name):
            me = mock.MagicMock(); me.from_pydata = lambda v, e, f: (shapes.setdefault(name, []).extend(v), [v[i] for q in f for i in q]); return me
        def thing(name, data):
            o = mock.MagicMock(); lights.append(o) if name == 'light' else None; return o
        def render(write_still):
            r = bpy.context.scene.render; Image.new('RGB', (r.resolution_x // 40, r.resolution_y // 40)).save(r.filepath); self.size = (r.resolution_x, r.resolution_y)
            if breaks: raise breaks
        bpy.data.meshes.new, bpy.data.objects.new, bpy.ops.render.render.side_effect, bpy.data.materials.get.return_value = mesh, thing, render, None
        out = io.StringIO(); gone = [n for n in sys.modules if n == 'place']
        for n in gone: del sys.modules[n]
        with mock.patch.dict(sys.modules, bpy=bpy, mathutils=mock.MagicMock()), mock.patch.object(sys, 'argv', ['blender', '--', '--film', self.film, '--location', 'L01', *flags]), contextlib.redirect_stdout(out):
            try: runpy.run_path(script)
            finally: sys.modules.pop('place', None)
        return shapes, [o.location for o in lights], out.getvalue()

    def script(self, text):
        p = os.path.join(self.film, 'x.py')
        with open(p, 'w') as fh: fh.write('from place import *\n' + text)
        return p

    def rounds(self):
        d = os.path.join(self.film, 'locations')
        return sorted(os.path.relpath(os.path.join(r, n), d) for r, ds, fs in os.walk(d) for n in fs + ds if not n.startswith('L01-x') or '.' in n)

    def test_the_examples_run_in_every_style_and_ratio(self):
        n = 0
        for name, side in (('bakery', 'left'), ('village', 'right')):
            for style in ('cute', 'blocky'):
                for ratio, size in (('9:16', (1728, 1920)), ('16:9', (3072, 1080))):
                    with self.subTest(name=name, style=style, ratio=ratio):
                        shapes, lights, said = self.make(EXAMPLES[name], style, ratio); n += 1
                        p = os.path.join(self.film, f'locations/L01-bakery/r{n}/L01-r{n}-1.png')            # (L01 is there from the first run on)
                        self.assertEqual((self.size, picture.marked(p)), (size, side)); self.assertIn(f"backdrop(picture='locations/L01-bakery/r{n}/L01-r{n}-1.png')", said)
                        self.assertEqual(lights[0][0] < 0, side == 'left')                                  # the light stands where the file says it does
                        half = lambda y: (y + 2) * 12 / 26 * size[0] / size[1]                              # what the camera sees to each side at y
                        for thing, y in (('wall', 3.0), ('floor', 3.0), ('sky', 60.0)):
                            if thing in shapes:
                                xs = [v[0] for v in shapes[thing]]; self.assertLess(min(xs), -half(y)); self.assertGreater(max(xs), half(y))
        self.assertEqual(set(EXAMPLES), {'bakery', 'village'})

    def test_wider_and_larger(self):
        s = self.script("place('x'); light('left'); picture()")
        self.make(s, flags=('--wide', '2.5', '--size', '2')); self.assertEqual(self.size, (5400, 3840))
        self.make(s, ratio='16:9', flags=('--wide', '2.5', '--size', '2')); self.assertEqual(self.size, (9600, 2160))       # the most backdrop() asks for
        with self.assertRaisesRegex(SystemExit, 'go from 1 to 3'): self.make(s, flags=('--size', '9'))
        for ratio, px in (('9:16', '9720x5760'), ('16:9', '17280x3240')):
            with self.subTest(ratio=ratio), self.assertRaisesRegex(SystemExit, f'makes {px} px, more than Blender'): self.make(s, ratio=ratio, flags=('--wide', '3', '--size', '3'))

    def test_what_stops_a_script_leaves_nothing(self):
        ok = "place('x'); light('left'); picture()"
        with self.assertRaisesRegex(SystemExit, 'no frozen style; run tools/blender/style.py copy') as e: self.make(self.script(ok), style=None)
        self.assertNotIn('beauty', str(e.exception))
        with self.assertRaisesRegex(SystemExit, 'has no light'): self.make(self.script("place('x'); picture()"))
        with self.assertRaisesRegex(SystemExit, "'left' or the 'right'"): self.make(self.script("place('x'); light('top')"))
        with self.assertRaisesRegex(RuntimeError, 'lost'): self.make(self.script(ok), breaks=RuntimeError('the render was lost'))
        self.assertEqual(self.rounds(), [])


if __name__ == '__main__':
    unittest.main()
