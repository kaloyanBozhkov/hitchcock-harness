"""Offline tests of the places a scene plays in, kit/places.py's plain half and tools/blender/realset.py's switches: a place is found by name, a
scene gets a built file and never runs a film's own set.py, its seats, marks and views come by name, and what stands in a shot's way is found.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_places.py [-v]
How a place looks is seen in Blender only (examples/place/g_place.py)."""
import importlib, json, math, os, subprocess, sys, tempfile, types, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); BLOCKS = os.path.join(os.path.dirname(HERE), 'blender')
sys.path[:0] = [HERE, BLOCKS]
from kit import places

SET = dict(size=(5, 4, 2.6), seats={'sofa-1': [0, 0.7, 0.27, 270]}, tops={'low': 0.24}, marks={'middle': [0, -0.9, 270], 'sofa-behind': [0, 1.4, 270]}, hides={'sofa-behind': 'sofa'},
           views={'wide': [[0, -2, 1], [0, 1, 0.8], 80]}, prints={}, switches={}, pieces={'sofa': ['sofa']}, air=None)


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
        path = places.built(self.d, 'den', {}, True); os.makedirs(os.path.dirname(path)); open(path, 'w').close()
        with open(path[:-6] + '.json', 'w') as fh: json.dump(dict(SET, sources=places.sources(self.d)), fh)
        self.write('room(6, 4, 2.6)')
        with self.assertRaises(SystemExit) as e: places.build('den', {})
        self.assertIn('den changed since it was built', str(e.exception))

    def test_a_scene_never_runs_a_films_own_file(self):
        """the Mac's runner checks the script it is given, not what that script would run: so nothing here may"""
        self.write('raise RuntimeError("run")'); path = places.built(self.d, 'den', {}, True); os.makedirs(os.path.dirname(path)); open(path, 'w').close()
        with open(path[:-6] + '.json', 'w') as fh: json.dump(dict(SET, sources=places.sources(self.d)), fh)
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
    def test_what_a_scene_may_change(self):
        with mock.patch.dict(sys.modules, {'bpy': mock.MagicMock(), 'mathutils': mock.MagicMock()}):
            for n in ('place', 'realset'): sys.modules.pop(n, None)
            R = importlib.import_module('realset'); known = dict(time=('night', 'day'), sofa='#dd5877', party=True)
            def ask(**k): R.begin('den', True, **k); return vars(R.switches(**known))
            self.assertEqual(ask(), dict(time='night', sofa='#dd5877', party=True)); self.assertEqual(ask(time='day', party=False), dict(time='day', sofa='#dd5877', party=False))
            for k, says in ((dict(tme='day'), 'no switch'), (dict(time='noon'), "one of 'night', 'day'"), (dict(party='yes'), 'True or False'), (dict(sofa='blue'), '')):
                with self.assertRaisesRegex(ValueError, says): ask(**k)
        for n in ('place', 'realset'): sys.modules.pop(n, None)


if __name__ == '__main__': unittest.main()
