"""Offline tests of the places a scene plays in, kit/places.py's plain half and tools/blender/realset.py's switches: a place is found by name, a
scene gets a built file and never runs a film's own set.py, its seats, marks and views come by name, and what stands in a shot's way is found.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_places.py [-v]
How a place looks is seen in Blender only (examples/place/g_place.py)."""
import importlib, json, math, os, pathlib, shutil, subprocess, sys, tempfile, types, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); BLOCKS = os.path.join(os.path.dirname(HERE), 'blender')
sys.path[:0] = [HERE, BLOCKS]
from kit import places

BLENDER = next((p for p in (os.environ.get('BLENDER_BIN'), '/Applications/Blender.app/Contents/MacOS/Blender', shutil.which('blender')) if p and os.path.isfile(p)), None)

SET = dict(size=(5, 4, 2.6), seats={'sofa-1': [0, 0.7, 0.27, 270]}, tops={'low': 0.24}, marks={'middle': [0, -0.9, 270], 'sofa-behind': [0, 1.4, 270]}, hides={'sofa-behind': 'sofa'},
           views={'wide': [[0, -2, 1], [0, 1, 0.8], 80]}, prints={}, switches={}, pieces={'sofa': ['sofa']}, lamps={}, air=None)


class InAFilm(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.film = t.name; self.d = os.path.join(t.name, 'places', 'den'); os.makedirs(self.d); self.write('room(5, 4, 2.6)')
        self.S = types.SimpleNamespace(film_dir=t.name, room=None); core = types.SimpleNamespace(S=self.S, grey=None, world=None); none = mock.MagicMock()
        p = mock.patch.dict(sys.modules, {'bpy': none, 'kit.core': core, 'kit.rooms': none, 'kit.style': none}); p.start(); self.addCleanup(p.stop)

    def write(self, text):
        with open(os.path.join(self.d, 'set.py'), 'w') as fh: fh.write(text)

    def test_a_place_is_a_folder_with_a_set(self):
        self.assertEqual(places.folder('den'), self.d); os.makedirs(os.path.join(self.film, 'places', 'empty'))
        for name in ('empty', 'nowhere', 'L01', '../places/den', '', 'Den'): self.assertIsNone(places.folder(name), name)
        self.assertEqual(places.known(), 'it has den')

    def test_each_set_of_changes_has_its_own_file(self):
        at = lambda changes, soft=True: os.path.basename(places.built(self.d, 'den', changes, soft))
        self.assertEqual(at({}), 'den.blend'); self.assertEqual(at(dict(a=1, b=2)), at(dict(b=2, a=1))); self.assertEqual(len({at({}), at(dict(a=1)), at(dict(a=2)), at({}, False)}), 4)

    def test_a_place_that_is_not_built_or_was_changed_is_refused_with_the_command(self):
        with self.assertRaises(SystemExit) as e: places.build('den', {'time': 'day'})
        self.assertIn('is not built with these changes', str(e.exception)); self.assertIn("build_place.py -- --film %s --place den --changes '{\"time\": \"day\"}'" % self.film, str(e.exception))
        path = self.built(); self.write('room(6, 4, 2.6)'); self.assertIn('den changed since it was built (set.py)', self.refused())
        self.built(); open(os.path.join(self.d, 'colours.py'), 'w').close(); self.assertIn('(colours.py)', self.refused(), 'a file set.py reads')
        for d, f in ((self.d, 'set.py~'), (self.d, '#set.py#'), (self.d, 'set.pyc'), (self.d, 'Icon\r'), (self.d, '.DS_Store'), (os.path.join(self.d, '.vscode'), 'settings.json')): os.makedirs(d, exist_ok=True); open(os.path.join(d, f), 'w').close()
        was = places.sources(self.d); os.symlink('nowhere', os.path.join(self.d, 'gone.py')); self.assertEqual(sorted(places.sources(self.d)['place']), ['colours.py', 'set.py']); self.assertEqual(was, places.sources(self.d))
        self.built(changes=dict(time='day')); self.assertIn('other changes under this name', self.refused())
        self.built()
        with open(path, 'a') as fh: fh.write('x')
        self.assertIn('not the one its record was written with', self.refused())
        with open(path[:-6] + '.json', 'w') as fh: fh.write('{"seats')
        self.assertIn('can\'t be read', self.refused())

    def built(self, changes={}):
        path = places.built(self.d, 'den', {}, True); os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as fh: fh.write('a file')
        with open(path[:-6] + '.json', 'w') as fh: json.dump(dict(SET, changes=changes, sources=places.sources(self.d), blend=places.sha(path)), fh)
        return path

    def refused(self):
        with self.assertRaises(SystemExit) as e: places.build('den', {})
        self.assertIn('build_place.py -- --film %s --place den' % self.film, str(e.exception)); return str(e.exception)

    def test_a_scene_never_runs_a_films_own_file(self):
        """the Mac's runner checks the script it is given, not what that script would run: so nothing here may"""
        self.write('raise RuntimeError("run")'); self.built()
        try: places.build('den', {})
        except RuntimeError: self.fail('set.py was run')
        except Exception: pass                               # (the stand-in Blender has no objects to give)
        r = subprocess.run([sys.executable, os.path.join(BLOCKS, 'build_place.py'), '--', '--film', self.film, '--place', 'den'], env=dict(os.environ, PREVIZ_SLOT='0'), capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn('not through blender_run.py', r.stderr)

    def test_names(self):
        R = places.Place('den', SET, []); self.assertEqual(R.seat('sofa-1', 0.1), (0, 0.7, 0.37, 270)); self.assertEqual(R.mark('middle'), ((0, -0.9, 0.0), 270)); self.assertEqual(R.top('low'), 0.24)
        self.assertEqual(R.view('wide'), dict(pos=(0, -2, 1), pt=(0, 1, 0.8), diag=80))
        with self.assertRaisesRegex(KeyError, 'no mark .door. .middle, sofa-behind'): R.mark('door')


class InTheWay(unittest.TestCase):
    def ball(self, c, r):
        def hit(a, w, far):
            d = [y - x for x, y in zip(a, c)]; b = sum(x * y for x, y in zip(d, w)); k = b * b - sum(x * x for x in d) + r * r
            return b - math.sqrt(k) if k >= 0 and 0 < b - math.sqrt(k) < far else None
        return hit

    def out(self, **balls):
        face = [(0, 3, 1), (0, 3, 1.2), (0, 3, 0.8), (0.2, 3, 1), (-0.2, 3, 1)]; ways = [tuple(v / math.hypot(x, 5, z) for v in (x, 5, z)) for x in (-1, 0, 1) for z in (-2, -1, 0, 1, 2)]
        return places.in_the_way({k: self.ball(*v) for k, v in balls.items()}, (0, 0, 1), [face], ways)

    def test_what_hides_a_face_goes_and_the_rest_stays(self):
        self.assertEqual(self.out(lamp=((0, 2, 1), 0.1), behind=((0, 5, 1), 1), beside=((1.2, 2, 1), 0.3), low=((0, 2, 0.2), 0.4)), {'lamp'})
        self.assertEqual(self.out(ear=((0.16, 2.6, 1), 0.05)), set(), 'a corner of the face only')

    def test_who_hides_behind_a_piece(self):
        """anywhere along the sofa's back, but not on it, before it, beside it or by the far wall"""
        see = lambda x, y: places.hides((0, 1.44, 270), (-1.35, 1.35, 0.36, 1.14), (x, y, 0.7))
        for x in (0, -0.62, 1.2): self.assertTrue(see(x, 1.4), x)
        for at in ((0, 0.75), (0, 0.1), (1.8, 1.4), (0, 2.2)): self.assertFalse(see(*at), at)

    def test_what_stands_right_before_the_lens_goes(self):
        self.assertEqual(self.out(near=((-0.12, 0.5, 1.0), 0.08), far=((-0.5, 2.0, 1.0), 0.2)), {'near'})


class Switches(unittest.TestCase):
    @classmethod
    def setUpClass(cls): import numpy  # noqa: F401 (realset's; it can be loaded only once, and each test puts back the modules there were)

    def test_what_a_scene_may_change(self):
        with mock.patch.dict(sys.modules, {'bpy': mock.MagicMock(), 'mathutils': mock.MagicMock()}):
            for n in ('place', 'realset'): sys.modules.pop(n, None)
            R = importlib.import_module('realset'); known = dict(time=('night', 'day'), sofa='#dd5877', party=True)
            def ask(**k): R.begin('den', True, **k); return vars(R.switches(**known))
            self.assertEqual(ask(), dict(time='night', sofa='#dd5877', party=True)); self.assertEqual(ask(time='day', party=False), dict(time='day', sofa='#dd5877', party=False))
            for k, says in ((dict(tme='day'), 'no switch'), (dict(time='noon'), "one of 'night', 'day'"), (dict(party='yes'), 'True or False'), (dict(sofa='blue'), '')):
                with self.assertRaisesRegex(ValueError, says): ask(**k)
        for n in ('place', 'realset'): sys.modules.pop(n, None)

    def test_a_curtain_hangs_clear_of_the_window_and_over_its_ledge(self):
        with mock.patch.dict(sys.modules, {'bpy': mock.MagicMock(), 'mathutils': mock.MagicMock()}):
            for n in ('place', 'realset'): sys.modules.pop(n, None)
            R = importlib.import_module('realset'); boxes, cloth = [], []; box = lambda at, size, *a, **k: boxes.append((at, size)); R.window.__globals__['box'] = R.box = box; R._mesh = lambda n, v, *a: (cloth.extend(v), mock.MagicMock())[1]; R._paint = mock.MagicMock()
            R.window(0, 0.95, 1.15, 1.2, '#ffffff'); (_, _, ledge), (_, _, high) = boxes[-1]; frame = min(at[1] - size[1] / 2 for at, size in boxes[:-1]); R.curtain(-0.6, 0.97, 0.42, 1.33, '#dd5877', -1)
            self.assertLess(max(y for _, y, _ in cloth) + 0.006, frame - 0.015, 'before the frame'); self.assertGreater(min(z for _, _, z in cloth), ledge + high + 0.03, 'over the ledge')
        for n in ('place', 'realset'): sys.modules.pop(n, None)


SCENE = """import os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *
from kit import cameras, places; tags = sys.modules['kit.nametag']
setup('S1', 3.0); R = room('den'); a = figure('ANNA'); b = figure('BEN'); stand(a, 0, (0, -0.6), 270); stand(b, 0, *R.mark('sofa-behind'))
R.picture('poster', 'poster.png'); lamp = R.obj('floor-lamp'); light = next(o for o in lamp.children if o.type == 'LIGHT'); bpy.context.view_layer.update(); x = light.matrix_world.translation.x
lamp.location.x -= 0.5; bpy.context.view_layer.update(); print('LAMP %.2f' % (light.matrix_world.translation.x - x), len({o.type for o in lamp.children}))
mid = lambda: [round((min(q[i] for q in c) + max(q[i] for q in c)) / 2, 1) for c in [[o.matrix_world @ Vector(v) for o in [bpy.data.objects[R.pieces['low'][0]]] for v in o.bound_box]] for i in (0, 1)]; was = mid(); R.obj('low').rotation_euler.z = math.pi; bpy.context.view_layer.update(); print('TURNED', was == mid())
nametag(a, 'A'); nametag(a, 'ANNABELLA', t=1.5)
shot('1', 0, 1, 50, (0, 2.9, 0.75), (0, -0.6, 0.7), in_frame=['ANNA']); shot('2', 1, 3, 50, (0, -1.6, 0.45), (0, 1.3, 0.55), in_frame=['BEN']); shot('3', 1, 3, 60, (0, -2.2, 0.8), (0, -0.6, 0.8), in_frame=['ANNA'])
make_cameras(); shot_plan([('1', '1', 0, 1), ('2', '2', 1, 1.2), ('3', '3', 1.2, 3)]); places.open_up(); print('OUT', json.dumps(R.out)); seen = lambda n, t: (S.sc.frame_set(F(t)), not bpy.data.objects[n].hide_render)[1]; poster = R.prints['poster']['object']
print('POSTER', seen(poster, 0.5), seen(poster, 2), 'WALL', seen(R.pieces['wall-N'][0], 0.5), seen(R.pieces['wall-N'][0], 2), 'SOFA', seen(R.pieces['sofa'][0], 1.1))
tags.build(); o = max((o for o in S.sc.objects if o.get('hh_tag')), key=lambda o: len(o.data.vertices)); size = lambda f: (S.sc.frame_set(f), o.scale.y / -o.location.z)[1]; f0 = F(1.5)
print('POP %.3f' % (max(size(f) for f in range(f0, f0 + 14)) / size(f0 + 30)), 'WIDEST %.3f' % max((S.sc.frame_set(f), abs(o.location.x) + o.dimensions.x / 2)[1] / (-o.location.z * math.tan(math.radians(cameras.hfov(60) / 2))) for f in range(f0, f0 + 14)))
"""


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    """the small room of examples/place, with a poster, built and played in"""
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup); cls.film = t.name; d = os.path.join(t.name, 'places', 'den'); os.makedirs(d); os.makedirs(os.path.join(t.name, 'previz')); os.makedirs(os.path.join(t.name, 'blender'))
        shutil.copy(os.path.join(HERE, 'examples', 'place', 'set.py'), d); shutil.copy(os.path.join(HERE, '..', '..', 'styles', 'cute', 'style.json'), os.path.join(t.name, 'blender'))
        with open(os.path.join(d, 'set.py'), 'a') as fh: fh.write("\nwith on('N'): picture_frame(0, 0.5, 0.9, 0.9, '#f7c451', '#7fc4c0', name='poster')\n")
        with open(os.path.join(t.name, 'previz', 'film.json'), 'w') as fh: json.dump(dict(title='T', prefix='T', ratio='9:16', fps=24, cast=dict(ANNA=dict(height=1.0), BEN=dict(height=0.8))), fh)
        from PIL import Image
        open(os.path.join(d, 'chair.blend'), 'w').close()          # (a file of the maker's beside set.py)
        Image.new('RGB', (40, 40), (200, 60, 60)).save(os.path.join(t.name, 'poster.png')); cls.said = cls.blender(os.path.join(BLOCKS, 'build_place.py'), '--place', 'den', slot=False)

    @classmethod
    def blender(cls, script, *more, slot=True, allow=False):
        env = {k: v for k, v in os.environ.items() if k != 'PREVIZ_SLOT'}; env.update(KIT=HERE, PYTHONDONTWRITEBYTECODE='1', **(dict(PREVIZ_SLOT='1') if slot else {}))
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--enable-autoexec' if allow else '--disable-autoexec', '-P', script, '--', '--film', cls.film, *more], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
        return r.stdout + r.stderr

    def scene(self, text, name='S1.py', **k):
        p = os.path.join(self.film, name)
        with open(p, 'w') as fh: fh.write(text)
        return self.blender(p, **k)

    def test_a_scene_in_a_room(self):
        """the wall before the lens goes with the poster on it; the sofa somebody hides behind stays; a lamp moves with its light; a tag pops and stays in the picture"""
        said = self.scene(SCENE); line = lambda w: next((x for x in said.split('\n') if x.startswith(w)), said[-3000:])
        self.assertEqual(line('POSTER'), 'POSTER False True WALL False True SOFA True'); self.assertEqual(line('LAMP'), 'LAMP -0.50 2'); self.assertEqual(line('TURNED'), 'TURNED True', 'a piece turns round its own middle'); out = json.loads(line('OUT')[4:]); self.assertIn('wall-N', out['1']); self.assertNotIn('sofa', out['2'])
        self.assertTrue(line('POP').startswith('POP'), said[-1500:]); pop, widest = float(line('POP').split()[1]), float(line('POP').split()[3]); self.assertGreater(pop, 1.1); self.assertLessEqual(widest, 1.0)

    def test_what_hangs_in_a_room_is_there_though_the_lens_is_outside_and_a_cut_follows(self):
        """the wall that the first shot looks past hides nothing; what the second one can't show is hidden there only (kit/pour.py)"""
        said = self.scene("""import os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *
setup('S3', 4.0); R = room('den'); a, b = figure('ANNA'), figure('BEN')
for f, s in zip((a, b), sorted(R.seats)): sit(f, 0, R.seat(s)); sit(f, 3.95, R.seat(s))
x, y, *_ = R.seat(sorted(R.seats)[0]); shot('1', 0, 2.6, 66, (0, -2.8, 1.25), (0, y, 0.85), in_frame=['ANNA', 'BEN']); shot('2', 2.6, 4, 50, (1.4, -1.6, 1.3), (x, y, 0.9), in_frame=['ANNA', 'BEN'])
P = pour_in('chat', many=12, t0=0.5, t1=2.0, stay='air'); there = lambda t: (S.sc.frame_set(F(t)), sum(not o.hide_render for o in P.objects))[1]; print('HANGS', len(P.objects), there(2.5), there(2.7))
""", name='S3.py'); line = next((x for x in said.split('\n') if x.startswith('HANGS')), said[-3000:]); n, before, after = map(int, line.split()[1:]); self.assertGreater(n, 7); self.assertEqual(before, n); self.assertTrue(0 < after < n, line)

    def test_a_picture_that_fades_at_once_is_gone_on_the_next_frame(self):
        said = self.scene("""import os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *
from kit.core import fcurves
setup('S5', 2.0); R = room('den'); R.picture('poster', 'poster.png'); R.fade('poster', 1.0, over=0.0); R.fade('poster', 1.5, to='picture', over=0.25); tree = bpy.data.objects[R.prints['poster']['object']].data.materials[0].node_tree
print('FADE', ' '.join('%.2f' % c.evaluate(F(t) + d) for c in fcurves(tree) for t, d in ((1.0, 0), (1.0, 1), (1.5, 0), (1.5, 6))))""", 'S5.py'); line = next((x for x in said.split('\n') if x.startswith('FADE')), said[-2000:]); v = [float(q) for q in line.split()[1:]]
        self.assertEqual(v[:2], [0.0, 1.22]); self.assertEqual(v[6:], [0.0, 1.22]); self.assertEqual(v[3], 1.22, 'and it stays gone')

    def test_the_look_leaves_the_room_its_colours(self):
        said = self.scene("""import os, sys; sys.path.insert(0, os.environ['KIT']); sys.argv += ['--beauty', 'draft']; from kit import *
from kit import beauty, places, style; from types import SimpleNamespace
setup('S2', 1.0); R = room('den'); shot('1', 0, 1, 50, (0, -2, 1), (0, 1, 0.7)); make_cameras(); shot_plan(); B = SimpleNamespace(style=beauty.film_style(S.film_dir), models={}, background=None); B.background = places.around(B); style.apply(B)
m = [s.material for o in S.sc.objects if o.get('hh_place') and o.type == 'MESH' for s in o.material_slots if 'Principled BSDF' in s.material.node_tree.nodes]
print('OWN', len(m) > 10 and all(x.node_tree.nodes['Principled BSDF'].outputs[0].is_linked and not any(n.type == 'SHADERTORGB' for n in x.node_tree.nodes) for x in m), 'LAMPS', all(not o.hide_render for o in S.sc.objects if o.type == 'LIGHT' and o.get('hh_place')))""", 'S2.py')
        self.assertIn('OWN True LAMPS True', said, said[-3000:])

    def test_a_built_file_that_links_to_another_is_refused(self):
        blend = os.path.join(self.film, 'places', 'den', 'built', 'den.blend'); keep = {p: pathlib.Path(p).read_bytes() for p in (blend, blend[:-6] + '.json')}
        try:
            said = self.scene("""import bpy, json, hashlib, sys
d = sys.argv[sys.argv.index('--film') + 1]; p = d + '/places/den/built/den.blend'; other = d + '/other.blend'; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.data.libraries.write(other, {bpy.data.meshes.new('far')})
with bpy.data.libraries.load(p) as (a, b): b.objects = list(a.objects)
with bpy.data.libraries.load(other, link=True) as (a, c): c.meshes = ['far']
bpy.data.libraries.write(p, set(b.objects) | {bpy.data.objects.new('linked', c.meshes[0])}); j = json.load(open(p[:-6] + '.json')); j['blend'] = hashlib.sha1(open(p, 'rb').read()).hexdigest(); json.dump(j, open(p[:-6] + '.json', 'w')); print('LINKED')""", 'link.py', slot=False); self.assertIn('LINKED', said, said[-3000:])
            said = self.scene("import os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *\nsetup('S4', 1.0); room('den'); print('WENT ON')", 'S4.py'); self.assertIn('links to another file', said, said[-2000:]); self.assertIn('build_place.py', said); self.assertNotIn('WENT ON', said)
        finally:
            for p, b in keep.items(): pathlib.Path(p).write_bytes(b)

    def test_code_in_a_built_file_is_neither_run_nor_kept(self):
        """a place is data: a driver and a text put into its file by hand are gone from the scene, and never ran, scripts allowed or not"""
        ran = os.path.join(self.film, 'ran'); blend = os.path.join(self.film, 'places', 'den', 'built', 'den.blend'); keep = {p: pathlib.Path(p).read_bytes() for p in (blend, blend[:-6] + '.json')}
        try:
            said = self.scene("""import bpy, json, hashlib, sys
p = sys.argv[sys.argv.index('--film') + 1] + '/places/den/built/den.blend'; bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(p) as (a, b): b.objects = list(a.objects)
code = '__import__("pathlib").Path(%r).touch() or 1.0' % (sys.argv[sys.argv.index('--film') + 1] + '/ran'); o = next(x for x in b.objects if x.type == 'MESH'); d = o.driver_add('location', 0).driver; d.type = 'SCRIPTED'; d.expression = code
m = o.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Roughness'].driver_add('default_value').driver; m.expression = code; t = bpy.data.texts.new('run.py'); t.write('import pathlib'); t.use_module = True; o['note'] = t
bpy.data.libraries.write(p, set(b.objects) | {t}); j = json.load(open(p[:-6] + '.json')); j['blend'] = hashlib.sha1(open(p, 'rb').read()).hexdigest(); json.dump(j, open(p[:-6] + '.json', 'w')); print('POISONED')""", 'poison.py', slot=False); self.assertIn('POISONED', said, said[-3000:])
            if os.path.exists(ran): os.remove(ran)
            for allow in (False, True):
                said = self.scene("""import os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *
setup('S3', 1.0); R = room('den'); S.sc.frame_set(5); bpy.context.view_layer.update(); has = lambda x: bool(x and getattr(x, 'animation_data', None) and x.animation_data.drivers)
print('LEFT', len(bpy.data.texts), sum(has(o) for o in bpy.data.objects), sum(has(m) or has(m.node_tree) for m in bpy.data.materials))""", 'S3.py', allow=allow)
                self.assertIn('LEFT 0 0 0', said, said[-3000:]); self.assertFalse(os.path.exists(ran), 'code from a built file ran')
        finally:
            for p, b in keep.items(): pathlib.Path(p).write_bytes(b)


if __name__ == '__main__': unittest.main()
