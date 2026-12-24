"""Offline tests of the beauty run's plain Python, kit/beauty.py (#17): what --beauty takes and which modes it refuses, the
film's style asked for, the three call points in their order, the render's number and frames folder (never a render's or
another run's), which objects are grey stand-ins and how they are named, the record's shape (record_sent.py takes its
style, cast and lipsync), and the mp4.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_beauty.py [-v]
Needs ffmpeg and ffprobe on PATH. Its folder, under the studio's scratch.nosync/, is removed after (no Blender, no network)."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from types import SimpleNamespace as NS
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(STUDIO, 'tools', 'takes')]
from kit import beauty
import record_sent

SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
GREY, OWN = {'kit_grey': True}, {}


def thing(name, *mats, parent=None, type='MESH'):
    """a stand-in for a Blender object: its name, type, parent and materials (a dict each, None an empty slot)"""
    return NS(name=name, type=type, parent=parent, material_slots=[NS(material=m) for m in mats])


class Beauty(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='beauty-', dir=SCRATCH)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_the_command_line(self):
        for argv, level, says in (
                (['--film', 'F'], None, None),
                (['--film', 'F', '--grey', '--panels'], None, None),                       # a previz run: never asked
                (['--beauty', 'draft', '--check'], 'draft', None),
                (['--beauty=final', '--facts'], 'final', None),
                (['--beauty'], None, '--beauty takes draft or final (got nothing)'),        # it would have been a previz take
                (['--beauty', '--check'], '--check', '--beauty takes draft or final (got --check)'),
                (['--beauty', 'draft', '--panels', '--grey'], 'draft', "a beauty run takes no --panels or --grey: what that makes is the previz's"),
                (['--beauty', 'final', '--shots-file'], 'final', "a beauty run takes no --shots-file: what that makes is the previz's")):
            with self.subTest(argv=argv):
                self.assertEqual(beauty.check(argv, level), says)

    def test_a_film_without_a_style_is_refused(self):
        with self.assertRaises(beauty.Refused) as e: beauty.film_style(self.d)
        self.assertIn('no frozen style; run tools/blender/style.py copy --film', str(e.exception))
        os.makedirs(os.path.join(self.d, 'blender'))
        shutil.copy(os.path.join(STUDIO, 'styles', 'cute', 'style.json'), os.path.join(self.d, 'blender', 'style.json'))
        style = beauty.film_style(self.d)
        self.assertEqual((style['id'], style['render']['samples_draft'], style['render']['samples_final']), ('cute', 16, 64))

    def test_the_call_points(self):
        """each called once with B, in order, seeing what the ones before returned; a helper named as its module (backdrop(),
        which kit/__init__.py puts on the package over the module) does not get in the way"""
        import kit, kit.backdrop, kit.faces, kit.style
        mods = {n: sys.modules['kit.' + n] for n in ('backdrop', 'style', 'faces')}; seen = []
        def point(name, answer):
            return lambda B: seen.append((name, B.background, B.look, B.lipsync)) or answer
        B = NS(background=None, look=None, lipsync=None); helper = lambda **kw: None
        with mock.patch.object(mods['backdrop'], 'apply', point('backdrop', {'kind': 'colours'})), \
                mock.patch.object(mods['style'], 'apply', point('style', {'shader': 'toon'})), \
                mock.patch.object(mods['faces'], 'apply', point('faces', None)), \
                mock.patch.object(kit, 'backdrop', helper), mock.patch.object(kit, 'style', helper), mock.patch.object(kit, 'faces', helper):
            beauty.put_on(B)
        self.assertEqual(seen, [('backdrop', None, None, None), ('style', {'kind': 'colours'}, None, None),
                                ('faces', {'kind': 'colours'}, {'shader': 'toon'}, None)])
        self.assertEqual((B.background, B.look, B.lipsync), ({'kind': 'colours'}, {'shader': 'toon'}, None))
        with mock.patch.object(mods['style'], 'apply', lambda B: {'light': object()}), self.assertRaises(beauty.Refused) as e:
            beauty.put_on(B)                                        # said before a long render, not after it
        self.assertIn('the look cannot be written in the record', str(e.exception))

    def test_each_render_has_its_own_number(self):
        self.assertEqual(beauty.claim(self.d, 'S1'), (1, os.path.join(self.d, 'frames-1')))
        self.assertEqual(beauty.claim(self.d, 'S1')[0], 2)                                  # a second run while the first works
        for n in ('S1-beauty-7.mp4', 'S1-beauty-7.json', 'S1-beauty-8.part.mp4', 'S1-beauty.blend', 'S1-facts.json', 'S11-beauty-40.mp4'):
            open(os.path.join(self.d, n), 'w').close()
        self.assertEqual(beauty.claim(self.d, 'S1')[0], 9)                                  # past a render, and one that stopped

    def test_what_is_grey(self):
        anna = thing('ANNA', type='ARMATURE'); case = thing('CASE', type='EMPTY')
        objs = [anna] + [thing('ANNA-%s' % p, GREY, parent=anna) for p in ('skull', 'face', 'jaw', 'chin', 'nose', 'brow')] + [
            case, thing('CASE-box', OWN, GREY, parent=case), thing('L01-floor', GREY), thing('bare'), thing('empty slot', None),
            thing('BAKER.model.body', OWN), thing('hair', OWN, None), thing('cable', GREY, type='CURVE'),
            thing('hidden', GREY), thing('key', type='LIGHT'), thing('cam-1', type='CAMERA')]
        with mock.patch.object(beauty, 'renders', lambda o, frames: o.name != 'hidden'):
            left = beauty.grey_left(objs, 24)
        self.assertEqual(beauty.grey_lines(left), '  ANNA: ANNA-skull, ANNA-face, ANNA-jaw, ANNA-chin and 2 more\n  CASE: CASE-box\n'
                                                  '  L01-floor\n  bare\n  empty slot\n  cable')

    def test_the_record_is_what_a_take_is_recorded_from(self):
        B = NS(level='draft', style={'id': 'cute', 'version': 2, 'render': {}}, samples=16, size=(480, 854), background=None, look=None, lipsync=None,
               models={'BAKER': dict(cid='C01', version=4, rig='auto_weights', dir='/x', data={}, meshes=[object()])})
        r = beauty.record(B, 12.345)
        self.assertEqual(r, dict(level='draft', style={'id': 'cute', 'version': 2}, cast={'BAKER': {'cid': 'C01', 'version': 4, 'rig': 'auto_weights'}},
                                 background=None, look=None, lipsync={'mode': 'none', 'cues': []}, samples=16, size=[480, 854], render_s=12.3))
        json.dumps(r)
        out = []
        for k in ('style', 'lipsync'): record_sent.walk(r[k], record_sent.BLENDER_KEYS[k], k + '.', k, out, 'setting', record_sent.NEEDED)
        record_sent.walk(r['cast']['BAKER'], record_sent.CAST_ENTRY, 'cast.', 'BAKER', out, 'cast setting', '')
        self.assertEqual(out, [])

    def test_the_mp4(self):
        fd = os.path.join(self.d, 'frames-1'); os.makedirs(fd); mp4 = os.path.join(self.d, 'S1-beauty-1.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=red:s=48x86:r=24:d=0.25', '-start_number', '1',
                        os.path.join(fd, 'f%04d.png')], check=True)
        beauty.encode(fd, 24, mp4)
        self.assertEqual(os.listdir(self.d), ['S1-beauty-1.mp4'])                           # the frames gone, nothing half made
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', mp4], capture_output=True, text=True, check=True)
        s = json.loads(r.stdout)['streams'][0]
        self.assertEqual([s.get(k) for k in ('codec_name', 'pix_fmt', 'width', 'height', 'nb_frames', 'color_space', 'color_range')],
                         ['h264', 'yuv420p', 48, 86, '6', 'bt709', 'tv'])


if __name__ == '__main__':
    unittest.main()
