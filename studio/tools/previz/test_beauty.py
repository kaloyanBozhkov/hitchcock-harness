"""Offline tests of the beauty run, kit/beauty.py (#17), with stand-ins for Blender: what --beauty takes and which modes it
refuses, where a run writes, prepare() (the size, the samples and what B holds, before the call points; what it refuses), the
three call points in their order, the render's number, frames folder, room on the disk and .blend, which objects are grey
stand-ins (hidden, instanced, slots no face uses) and how they are named, the record's shape (record_sent.py takes its
style, cast and lipsync), the mp4 (its colours, and no take from a missing or damaged frame), and run() itself with Blender
a stand-in: the files a previz and a beauty run make.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_beauty.py [-v]
Needs ffmpeg and ffprobe on PATH. Its folder, under the studio's scratch.nosync/, is removed after (no Blender, no network)."""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from types import SimpleNamespace as NS
from unittest import mock
import numpy  # noqa: F401  (loaded once, before run_kit()'s stand-ins)
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(STUDIO, 'tools', 'takes')]
from kit import beauty
from kit.film import Film
import record_sent

SCRATCH = os.path.join(STUDIO, 'scratch.nosync')


class Mat(dict):
    """a stand-in for a material: its custom properties, and a Principled BSDF of its colour (linked: from a texture)"""
    def __init__(self, rgb=(0.2, 0.2, 0.2), kit=False, linked=False):
        super().__init__({'kit_grey': True} if kit else {})
        colour = NS(is_linked=linked, default_value=(*rgb, 1.0))
        self.node_tree = NS(nodes=[NS(type='OUTPUT_MATERIAL'), NS(type='BSDF_PRINCIPLED', inputs={'Base Color': colour})])


GREY, OWN = Mat(kit=True), Mat((0.8, 0.3, 0.1))


def thing(name, *mats, faces=(0,), parent=None, type='MESH', hidden=False):
    """a stand-in for an object: its name, type, parent, slots and the slot each of its faces uses"""
    o = NS(name=name, type=type, parent=parent, hide_render=hidden, animation_data=None, show_instancer_for_render=True, instance_type='NONE',
           modifiers=[], particle_systems=[],
           material_slots=[NS(material=m, link='DATA') for m in mats],
           data=NS(materials=list(mats), polygons=[NS(material_index=i) for i in faces], points=[0] * len(faces)))
    o.original = o; o.evaluated_get = lambda dg: o; o.to_mesh = lambda: o.data; o.to_mesh_clear = lambda: None
    return o


def layer(*objects, children=(), exclude=False, hide_render=False):
    return NS(collection=NS(objects=list(objects), hide_render=hide_render), children=list(children), exclude=exclude)


def scene_of(top, instances=()):
    """(a stand-in for a scene of one view layer, the bpy module that gives its depsgraph)"""
    dg = NS(object_instances=list(instances))
    return NS(view_layers=[NS(use=True, layer_collection=top)], frame_set=lambda f: None), NS(context=NS(evaluated_depsgraph_get=lambda: dg))


@contextlib.contextmanager
def kit_in_blender(argv, film, **core):
    """the kit's modules that need Blender, as stand-ins: core (its S, arg, F, fcurve), figures, cameras, bpy. Yields S"""
    S = NS(film=film, film_dir=film and film.folder, outdir=film and os.path.join(film.folder, 'previz', 'S1'), gen='S1', fps=24, nf=48, location=None,
           res=540, samples=16, sc=NS(objects=[], render=NS(), eevee=NS()))
    arg = lambda k, d=None: argv[argv.index(k) + 1] if k in argv and argv.index(k) + 1 < len(argv) else d
    mods = {'kit.core': NS(S=S, ARGV=argv, arg=arg, F=lambda t: int(round(t * 24)) + 1, fcurve=lambda o, path: getattr(o, 'curve', None)),
            'kit.figures': NS(FIGS={}), 'kit.cameras': NS(PLAN=[('1', 0, 0.0, 1.0), ('2', 1, 1.0, 2.0)])}
    with mock.patch.dict(sys.modules, mods): yield S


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
        self.assertEqual((style['id'], style['render']['samples_draft'], style['render']['samples_final']), ('cute', 16, 16))

    def test_the_call_points(self):
        """each called once with B, in order, seeing what the ones before returned; a helper named as its module (backdrop(),
        which kit/__init__.py puts on the package over the module) does not get in the way"""
        import kit, kit.backdrop, kit.faces, kit.places, kit.style
        mods = {n: sys.modules['kit.' + n] for n in ('backdrop', 'places', 'style', 'faces')}; seen = []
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
        nothing = lambda B: None                                    # (never the real ones: they need Blender)
        with mock.patch.object(mods['backdrop'], 'apply', nothing), mock.patch.object(mods['places'], 'around', nothing), mock.patch.object(mods['faces'], 'apply', nothing), \
                mock.patch.object(mods['style'], 'apply', lambda B: {'light': object()}), self.assertRaises(beauty.Refused) as e:
            beauty.put_on(B)                                        # said before a long render, not after it
        self.assertIn('the look cannot be written in the record', str(e.exception))

    def film(self, **data):
        """a Blender film of the cute style with BAKER (C01 v4) pinned"""
        for rel, d in (('previz/film.json', dict({'ratio': '9:16', 'cast': {'BAKER': {'height': 0.9}}}, **data)),
                       ('blender/cast.json', {'cast': {'BAKER': {'cid': 'C01', 'version': 4}}}),
                       ('cast/C01-baker/model/v4/model.json', {'id': 'C01', 'name': 'Baker', 'version': 4, 'made': '2026-12-22', 'height': 0.9,
                        'style': {'id': 'cute', 'version': 2}, 'provenance': {'kind': 'built', 'base': None}, 'rig': {'kind': 'rigid_parts'}})):
            p = os.path.join(self.d, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'w') as fh: json.dump(d, fh)
        open(os.path.join(self.d, 'cast/C01-baker/model/v4/C01-model-v4.blend'), 'w').close()
        shutil.copy(os.path.join(STUDIO, 'styles', 'cute', 'style.json'), os.path.join(self.d, 'blender', 'style.json'))
        return Film(self.d)

    def prepared(self, *argv, objects=(), location=None):
        """prepare() on a stand-in scene of these objects: (B, S), with what the call points saw in self.saw"""
        self.saw, self.looked = [], []
        scene, bpy = scene_of(layer(*objects))
        with kit_in_blender(list(argv), self.film()) as S, mock.patch.dict(sys.modules, {'bpy': bpy}), \
                mock.patch.object(beauty, 'put_on', lambda B: self.saw.append((S.sc.render.resolution_x, S.sc.eevee.taa_render_samples))), \
                contextlib.redirect_stdout(io.StringIO()):
            S.sc.view_layers, S.sc.frame_set, S.sc.objects = scene.view_layers, self.looked.append, list(objects)
            S.location = location
            sys.modules['kit.figures'].FIGS['BAKER'] = {}
            return beauty.prepare([{'who': 'BAKER', 'text': 'Hm.', 't': [0.5, 1.0]}]), S

    def test_prepare(self):
        body = thing('BAKER.model.body', OWN); body.get = {'character': 'BAKER'}.get
        other = thing('ANNA.model.body', OWN); other.get = {'character': 'ANNA'}.get
        for argv, size, samples in ((('--beauty', 'draft'), (480, 854), 16), (('--beauty', 'final'), (1080, 1920), 16),
                                    (('--beauty', 'final', '--res', '270', '--samples', '4'), (270, 480), 4)):
            with self.subTest(argv=argv):
                B, S = self.prepared(*argv, objects=[body, other])
                self.assertEqual((B.level, B.size, B.samples, B.gen, B.fps, B.frames), (argv[1], size, samples, 'S1', 24, 48))
                self.assertEqual((S.sc.render.resolution_x, S.sc.render.resolution_y, S.sc.eevee.taa_render_samples), (*size, samples))
                self.assertEqual(self.saw, [(size[0], samples)])                             # set before the call points, called once
                self.assertEqual(self.looked, [1, 24, 25, 48])                               # for grey: each shot's first and last frame
                self.assertEqual((B.folder, B.lines[0]['text']), (os.path.join(self.d, 'blocks', 'S1'), 'Hm.'))
                m = B.models['BAKER']
                self.assertEqual((m['cid'], m['version'], m['rig'], m['meshes'], os.path.basename(m['dir'])), ('C01', 4, 'rigid_parts', [body], 'v4'))

    def test_prepare_refuses(self):
        floor = thing('L01-floor', GREY); floor.get = {}.get
        for argv, kw, says in (((), dict(objects=[floor]), 'so nothing is rendered:\n  L01-floor\n'),
                               (('--res', '271'), {}, 'an even number (got 271)'), (('--samples', '0'), {}, 'above 0 (got 0)'),
                               ((), dict(location={'lid': 'L01'}), "cannot be a beauty run yet: location('L01')")):
            with self.subTest(says=says), self.assertRaises(beauty.Refused) as e:
                self.prepared('--beauty', 'draft', *argv, **kw)
            self.assertIn(says, str(e.exception))

    def test_where_a_run_writes(self):
        film = self.film()
        for argv, rel in (([], 'previz/S1'), (['--beauty', 'draft'], 'previz/S1/beauty'), (['--beauty=final'], 'previz/S1/beauty')):
            with kit_in_blender(argv, film): got = beauty.out_dir()
            self.assertEqual((os.path.relpath(got, self.d), os.path.isdir(got)), (rel, True))

    def claim(self, gen='S1', level='final', size=(48, 86), frames=6):
        out = io.StringIO()
        with contextlib.redirect_stdout(out): r = beauty.claim(self.d, NS(gen=gen, level=level, size=size, frames=frames))
        return r, out.getvalue()

    def test_each_render_has_its_own_number(self):
        at = lambda n: os.path.join(self.d, n)
        self.assertEqual(self.claim(), ((1, at('frames-1'), at('S1-beauty-1.mp4')), ''))    # never <G>-previz-take-<n>
        with open(at('frames-1/f0001.png'), 'wb') as fh: fh.write(b'x' * 3000000)
        r, said = self.claim()                                                              # a second run while the first works, or it was killed
        self.assertEqual(r[0], 2); self.assertIn('%s holds 3 MB of frames' % at('frames-1'), said)
        for n in ('S1-beauty-7.mp4', 'S1-beauty-7.json', 'S1-beauty-8.mp4.part', 'S1-beauty-draft.blend', 'S1-facts.json', 'S11-beauty-40.mp4'):
            open(at(n), 'w').close()
        self.assertEqual(self.claim()[0][0], 9)                                             # past a render, and one that stopped

    def test_a_full_disk_is_said_before_the_render(self):
        with mock.patch.object(beauty.shutil, 'disk_usage', lambda p: NS(free=1.2e9)), self.assertRaises(beauty.Refused) as e:
            self.claim(size=(1080, 1920), frames=720)
        self.assertEqual(str(e.exception), 'the disk has 1.2 GB free and 720 frames can take 4.5 GB: make room, then render')
        self.assertEqual(os.listdir(self.d), [])

    def test_a_final_keeps_its_scene(self):
        name = lambda level: beauty.blend_path('/f/beauty/S1-beauty-3.mp4', NS(level=level, gen='S1'))
        self.assertEqual((name('final'), name('draft')), ('/f/beauty/S1-beauty-3.blend', '/f/beauty/S1-beauty-draft.blend'))

    def test_what_is_grey(self):
        anna = thing('ANNA', type='ARMATURE'); case = thing('CASE', type='EMPTY')
        painted = Mat((0.6, 0.1, 0.1), kit=True); textured = Mat(kit=True, linked=True)
        top = layer(anna, *(thing('ANNA-%s' % p, GREY, parent=anna) for p in ('skull', 'face', 'jaw', 'chin', 'nose', 'brow')),
                    case, thing('CASE-box', OWN, GREY, faces=(0, 1), parent=case), thing('L01-floor', GREY), thing('bare'), thing('empty slot', OWN, None, faces=(0, 1)),
                    thing('cable', GREY, type='CURVE'), thing('fur', type='CURVES'), thing('dots', GREY, type='POINTCLOUD'),
                    # and what is not: hidden, its own, a slot no face uses, no faces, no surface, a grey painted or textured
                    thing('hidden', GREY, hidden=True), thing('BAKER.model.body', OWN), thing('unused grey', OWN, GREY), thing('unused empty', OWN, None),
                    thing('no faces', faces=()), thing('painted', painted), thing('textured', textured), thing('key', type='LIGHT'), thing('cam-1', type='CAMERA'),
                    children=[layer(thing('renders off', GREY), hide_render=True), layer(thing('excluded', GREY), exclude=True),
                              layer(children=[layer(thing('deep', GREY))])])
        slot = thing('its own slot', GREY); slot.material_slots[0] = NS(material=OWN, link='OBJECT'); top.collection.objects.append(slot)
        scene, bpy = scene_of(top)
        with kit_in_blender([], None), mock.patch.dict(sys.modules, {'bpy': bpy}): left = beauty.grey_left(scene, 24, [1])
        self.assertEqual(beauty.grey_lines(left), '  ANNA: ANNA-skull, ANNA-face, ANNA-jaw, ANNA-chin and 2 more\n  CASE: CASE-box\n'
                                                  '  L01-floor\n  bare\n  empty slot\n  cable\n  fur\n  dots\n  deep')

    def test_what_is_instanced(self):
        """grey repeated by a collection, particles or nodes shows whatever its own object is, but a collection leaves out
        what is hidden in it"""
        def by(kind, src_hidden=False, owner_hidden=False):
            owner = thing('host', OWN, hidden=owner_hidden); owner.instance_type = kind; src = thing('grain', GREY, hidden=src_hidden)
            scene, bpy = scene_of(layer(owner), [NS(is_instance=True, parent=owner, object=src), NS(is_instance=False, parent=None, object=owner)])
            with kit_in_blender([], None), mock.patch.dict(sys.modules, {'bpy': bpy}): return beauty.grey_lines(beauty.grey_left(scene, 24, [1]))
        self.assertEqual([by('COLLECTION'), by('NONE'), by('NONE', src_hidden=True)], ['  host: grain'] * 3)
        def host(nodes=None, **kw):
            o = thing('host', GREY); o.modifiers = [nodes] if nodes else []; o.show_instancer_for_render = False
            for k, v in kw.items(): setattr(o, k, v)
            scene, bpy = scene_of(layer(o)); self.saw = []
            scene.frame_set = lambda f: self.saw.append(nodes and nodes.show_viewport)
            with kit_in_blender([], None), mock.patch.dict(sys.modules, {'bpy': bpy}): return beauty.grey_lines(beauty.grey_left(scene, 24, [1]))
        # "show instancer" off hides only what instances; nodes are looked at as they render, and left as they were
        self.assertEqual([host(), host(instance_type='VERTS'), host(particle_systems=[1])], ['  host', '', ''])
        nodes = NS(type='NODES', show_viewport=False, show_render=True); host(nodes)
        self.assertEqual((self.saw, nodes.show_viewport), ([True], False))
        self.assertEqual([by('COLLECTION', src_hidden=True), by('NONE', owner_hidden=True)], ['', ''])

    def test_what_shows_between_two_cuts(self):
        """a grey tube hidden on every shot's first frame: a curve has no surface while it is hidden"""
        tube = thing('tube', GREY, type='CURVE', hidden=True); own = thing('own', OWN); now = []
        tube.curve = NS(mute=False, evaluate=lambda f: 0.0 if 4 <= f <= 8 else 1.0)
        tube.to_mesh = lambda: tube.data if 4 <= now[-1] <= 8 else None
        scene, bpy = scene_of(layer(tube, own)); scene.frame_set = now.append
        with kit_in_blender([], None), mock.patch.dict(sys.modules, {'bpy': bpy}): left = beauty.grey_left(scene, 48, [1, 24, 25, 48])
        self.assertEqual((beauty.grey_lines(left), now), ('  tube', [1, 4, 24, 25, 48]))

    def test_what_renders(self):
        """hide_render over the take, the first frame it shows: as it is, keyed, or set by an NLA strip or a driver"""
        curve = lambda shown, mute=False: NS(mute=mute, evaluate=lambda f: 0.0 if f in shown else 1.0)
        o = thing('x'); scene = NS()
        def at(f): o.hide_render = f not in self.shown
        scene.frame_set = at
        with kit_in_blender([], None):
            for hidden, fc, ad, shown, want in ((False, None, None, (), 1), (True, None, None, (), None),
                                                (True, curve((20, 24)), None, (), 20), (False, curve((25,)), None, (), None),
                                                (False, curve((), mute=True), None, (), 1),
                                                (False, None, NS(nla_tracks=[1], drivers=[]), (), None), (True, None, NS(nla_tracks=[1], drivers=[]), (24,), 24),
                                                (False, None, NS(nla_tracks=[], drivers=[NS(data_path='hide_render')]), (), None),
                                                (False, None, NS(nla_tracks=[], drivers=[NS(data_path='location')]), (), 1)):
                o.hide_render, o.curve, o.animation_data, self.shown = hidden, fc, ad, shown
                with self.subTest(hidden=hidden, keyed=fc is not None, ad=ad, shown=shown): self.assertEqual(beauty.renders(o, scene, 24), want)

    def test_the_record_is_what_a_take_is_recorded_from(self):
        B = NS(level='draft', style={'id': 'cute', 'version': 2, 'render': {}}, samples=16, size=(480, 854), background=None, look=None, lipsync=None,
               models={'BAKER': dict(cid='C01', version=4, rig='auto_weights', dir='/x', data={}, meshes=[object()])})
        r = beauty.record(B, 12.345, 'previz/S1/beauty/S1-beauty-draft.blend')
        self.assertEqual(r, dict(level='draft', style={'id': 'cute', 'version': 2}, cast={'BAKER': {'cid': 'C01', 'version': 4, 'rig': 'auto_weights'}},
                                 background=None, look=None, lipsync={'mode': 'none', 'cues': []}, samples=16, size=[480, 854], render_s=12.3,
                                 blend='previz/S1/beauty/S1-beauty-draft.blend'))
        json.dumps(r)
        out = []
        for k in ('style', 'lipsync'): record_sent.walk(r[k], record_sent.BLENDER_KEYS[k], k + '.', k, out, 'setting', record_sent.NEEDED)
        record_sent.walk(r['cast']['BAKER'], record_sent.CAST_ENTRY, 'cast.', 'BAKER', out, 'cast setting', '')
        self.assertEqual(out, [])

    def frames(self, n=6):
        """n frames of one colour as Blender leaves them, and where their mp4 goes"""
        fd = os.path.join(self.d, 'frames-1'); os.makedirs(fd)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=0x20C040:s=48x86:r=24:d=%g,format=rgb24' % (n / 24), '-start_number', '1',
                        os.path.join(fd, 'f%04d.png')], check=True)
        return fd, os.path.join(self.d, 'S1-beauty-1.mp4'), NS(fps=24, frames=6)

    def test_the_mp4(self):
        fd, mp4, B = self.frames()
        beauty.finish(fd, mp4, {'take': 1}, B)
        self.assertEqual(sorted(os.listdir(self.d)), ['S1-beauty-1.json', 'S1-beauty-1.mp4'])    # the frames gone, nothing half made
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', mp4], capture_output=True, text=True, check=True)
        s = json.loads(r.stdout)['streams'][0]
        self.assertEqual([s.get(k) for k in ('codec_name', 'pix_fmt', 'width', 'height', 'nb_frames', 'r_frame_rate')],
                         ['h264', 'yuv420p', 48, 86, '6', '24/1'])
        self.assertEqual([s.get(k) for k in ('color_space', 'color_primaries', 'color_transfer', 'color_range')], ['bt709'] * 3 + ['tv'])
        yuv = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'], capture_output=True, check=True).stdout
        r_, g, b = 0x20 / 255, 0xC0 / 255, 0x40 / 255; y = 0.2126 * r_ + 0.7152 * g + 0.0722 * b      # the BT.709 matrix, limited range
        want = (16 + 219 * y, 128 + 224 * (b - y) / 1.8556, 128 + 224 * (r_ - y) / 1.5748)
        got = (yuv[43 * 48 + 24], yuv[48 * 86 + 21 * 24 + 12], yuv[48 * 86 + 24 * 43 + 21 * 24 + 12])
        for a, w in zip(got, want): self.assertAlmostEqual(a, w, delta=2)

    def test_a_missing_or_damaged_frame_is_no_take(self):
        def missing(p): os.remove(p % 4)
        def last(p): os.remove(p % 6)
        def cut(p):
            with open(p % 4, 'r+b') as fh: fh.truncate(os.path.getsize(p % 4) // 2)
        def empty(p): open(p % 6, 'w').close()
        def broken(p):                                              # as long as it was, and ended, but not a picture: ffmpeg's to find
            with open(p % 2, 'r+b') as fh: fh.seek(45); fh.write(b'\xff' * 20)
        for spoil, says in ((missing, 'frame 4 of 6 is missing'), (last, 'frame 6 of 6 is missing'), (cut, 'frame 4 of 6 is cut short'),
                            (empty, 'frame 6 of 6 is cut short'), (broken, 'ffmpeg could not make the mp4')):
            with self.subTest(spoil.__name__):
                fd, mp4, B = self.frames(); spoil(os.path.join(fd, 'f%04d.png')); left = sorted(os.listdir(fd))
                with self.assertRaises(beauty.Refused) as e: beauty.finish(fd, mp4, {'take': 1}, B)
                self.assertRegex(str(e.exception), r'^no take was made: %s.+ free; the frames are kept in .+frames-1$' % says)
                self.assertNotIn('\n', str(e.exception))
                self.assertEqual((os.listdir(self.d), sorted(os.listdir(fd))), (['frames-1'], left))
                shutil.rmtree(fd)

    def test_an_mp4_with_too_few_frames_is_no_take(self):
        fd, mp4, B = self.frames(5)
        with mock.patch.object(beauty, 'bad_frame', lambda *a: None), self.assertRaises(beauty.Refused) as e: beauty.finish(fd, mp4, {'take': 1}, B)
        self.assertIn('the mp4 has 5 of 6 frames', str(e.exception)); self.assertEqual(os.listdir(self.d), ['frames-1'])

    def test_a_whole_take_whose_frames_stay_is_a_take(self):
        fd, mp4, B = self.frames(); out = io.StringIO()
        with mock.patch.object(beauty.shutil, 'rmtree', side_effect=OSError(66, 'Directory not empty')), contextlib.redirect_stdout(out):
            beauty.finish(fd, mp4, {'take': 1}, B)
        self.assertIn('WARN the take is whole', out.getvalue()); self.assertTrue(os.path.isfile(mp4))

    def test_a_record_that_cannot_be_written_keeps_the_frames(self):
        fd, mp4, B = self.frames()
        with mock.patch.object(beauty.json, 'dump', side_effect=OSError(28, 'No space left on device')), self.assertRaises(beauty.Refused):
            beauty.finish(fd, mp4, {'take': 1}, B)
        self.assertEqual((os.listdir(self.d), len(os.listdir(fd))), (['frames-1'], 6))


class Run(unittest.TestCase):
    """run() itself (kit/output.py), Blender a stand-in whose render writes 6 frames: which files a run makes, and what it calls"""
    setUp, tearDown = Beauty.setUp, Beauty.tearDown

    def run_kit(self, *argv, frames=6, refuse=None):
        """run() with this command line; returns (what it printed, its exit, the names of what it called, the .blend saved)"""
        stubs = {n: mock.MagicMock() for n in ('bpy', 'bmesh', 'mathutils', 'bpy_extras', 'bpy_extras.object_utils')}
        called, saved, out, code = [], [], io.StringIO(), 0
        with mock.patch.dict(sys.modules, stubs):
            for n in [n for n in sys.modules if n == 'kit' or n.startswith('kit.')]: del sys.modules[n]
            from kit import cameras, cast, clips, core, facts, output
            S, B = core.S, sys.modules['kit.beauty']
            for kind in ('floor', 'figure', 'eye'):                 # what grey_left() knows a stand-in by
                core.MATS.clear(); core.grey(kind).__setitem__.assert_called_with('kit_grey', True)
            S.film_dir = self.d; S.film = NS(folder=self.d, generation_dir=lambda g: os.path.join(self.d, 'generations', g)); S.gen = 'S1'
            S.outdir = os.path.join(self.d, 'previz', 'S1'); S.nf, S.fps, S.dur, S.sc, S.location, S.reuse = 6, 24, 0.25, mock.MagicMock(), None, None
            S.sc.render.resolution_x, S.sc.render.resolution_y = 48, 86; S.sc.get = {}.get
            core.ARGV[:] = argv; cameras.PLAN[:] = [('1', 0, 0.0, 0.25)]
            cameras.SHOTS[:] = [dict(id='1', name='1', in_frame=['BAKER'], obj=NS(name='cam-1'))]

            def render(**kw):
                if kw.get('animation'):
                    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=48x86:r=24:d=%g' % (frames / 24), '-start_number', '1',
                                    S.sc.render.filepath + '%04d.png'], check=True)
            stubs['bpy'].ops.render.render.side_effect = render
            stubs['bpy'].ops.wm.save_as_mainfile.side_effect = lambda filepath, **kw: saved.append(os.path.relpath(filepath, S.outdir))

            def ready(lines):
                called.append('prepare')
                if refuse: raise B.Refused(refuse)
                return NS(level=cast.beauty(), style={'id': 'cute', 'version': 2}, models={}, background=None, look=None, lipsync=None, samples=4, size=(48, 86),
                          gen='S1', fps=24, frames=6)
            note = lambda name, r=None: lambda *a, **k: called.append(name) or r
            with mock.patch.multiple(output, clear_probes=note('probes'), fix_scaled_builds=note('fix'), make_cameras=note('cameras'),
                                     write_shots_file=note('shots file'), shot_record=lambda *a: {}, _in_frame_check=note('in frame'), still=note('still')), \
                    mock.patch.object(facts, 'write_facts', note('facts', {'built_from': {}, 'shots': []})), \
                    mock.patch.object(cast, 'bake_all', note('bake')), mock.patch.object(clips, 'moves', lambda: []), \
                    mock.patch.object(clips, 'record', lambda: None), mock.patch.object(B, 'prepare', ready), contextlib.redirect_stdout(out):
                try: output.run()
                except SystemExit as e: code = e.code
        return out.getvalue(), code, called, saved

    def made(self):
        return sorted(os.path.relpath(os.path.join(d, n), os.path.join(self.d, 'previz', 'S1')) for d, _, names in os.walk(self.d) for n in names)

    def test_a_previz_run_is_as_it_was(self):
        out, code, called, saved = self.run_kit()
        self.assertEqual((code, saved), (0, ['S1-previz.blend']))
        self.assertEqual([n for n in self.made() if not n.endswith('.png')], ['S1-previz-take-1.json', 'S1-previz-take-1.mp4'])
        self.assertEqual(len([n for n in self.made() if n.startswith('frames-take-1/')]), 6)      # a previz keeps its frames
        self.assertIn('shots file', called); self.assertNotIn('prepare', called); self.assertNotIn('bake', called)
        with open(os.path.join(self.d, 'previz/S1/S1-previz-take-1.json')) as fh: self.assertNotIn('beauty', json.load(fh))

    def test_a_beauty_run(self):
        for level, blend in (('final', 'beauty/S1-beauty-1.blend'), ('draft', 'beauty/S1-beauty-draft.blend')):
            with self.subTest(level=level):
                out, code, called, saved = self.run_kit('--beauty', level)
                n = 1 if level == 'final' else 2
                self.assertEqual((code, saved), (0, [blend]))
                self.assertIn('WROTE %s' % os.path.join(self.d, 'previz/S1/beauty/S1-beauty-%d.mp4' % n), out)
                self.assertLess(called.index('bake'), called.index('prepare')); self.assertLess(called.index('prepare'), called.index('facts'))
                self.assertNotIn('shots file', called)
                with open(os.path.join(self.d, 'previz/S1/beauty/S1-beauty-%d.json' % n)) as fh: r = json.load(fh)
                self.assertEqual((r['take'], r['frames'], r['beauty']['level'], r['beauty']['blend']), (n, 6, level, 'previz/S1/' + blend))
        self.assertEqual(self.made(), ['beauty/S1-beauty-%d.%s' % (n, x) for n in (1, 2) for x in ('json', 'mp4')])

    def test_a_beauty_run_that_must_stop(self):
        out, code, called, saved = self.run_kit('--beauty', 'final', refuse='the floor is grey')
        self.assertEqual((code, saved, self.made()), ('previz kit: S1: the floor is grey', [], []))
        out, code, called, saved = self.run_kit('--beauty', 'final', frames=5)                     # the disk was full for the last frame
        self.assertRegex(code, r'^previz kit: S1: no take was made: frame 6 of 6 is missing\.')
        self.assertNotIn('WROTE', out)
        self.assertEqual(self.made(), ['beauty/frames-1/f%04d.png' % f for f in range(1, 6)])

    def test_what_renders_nothing_is_not_prepared(self):
        for flags in (['--facts'], ['--check']):
            out, code, called, saved = self.run_kit('--beauty', 'draft', *flags)
            self.assertEqual((code, saved, 'prepare' in called, self.made()), (0, [], flags == ['--check'], []))


if __name__ == '__main__':
    unittest.main()
