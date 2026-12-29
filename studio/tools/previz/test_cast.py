"""Offline tests of which body a figure has, kit/cast.py: the order (the script's proportions, then blender/cast.json's pinned
model, then the mannequin), a pin that cannot be followed (no model folder, no such version), a pinned model without
proportions (the mannequin, with one note), a pinned model's extents (check/extents.json read into its proportions; without
it the grey radii and one note; a broken one refused), the heights (the model's over film.json's, a WARN past 1 cm), a film without
blender/ untouched, the files a location's stamp takes (an own rig's .blend and import facts too), an external rig bound by its armature (refused without one), an own rig
given to figure() (#76, #93: its clip facts read from check/import.json, refused without them; never bound onto a mannequin), its rest
correction read from check/rig.json, the kit bone each of its bones counts for (cast.kit_of()), path C's follow measure (cast.follow()), path D's rig bound as path B's, and a
rig preview (rig.py --preview) never cast or bound.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_cast.py [-v]
Each case makes a tiny film of its own under the studio's scratch.nosync/ (no Blender, no network, no spend); the folder is
removed after."""
import contextlib, io, json, math, os, shutil, sys, tempfile, unittest
import numpy as np
from test_body import extents_file
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from kit import body, cast
from kit.film import Film

SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
NO_EXTENTS = ("previz kit: BAKER: model C01 v1 has no check/extents.json: the grey parts' radii (tools/blender/rig.py --extents "
              "measures a rigged version)\n")
MODEL = {'id': 'C01', 'name': 'Baker', 'version': 1, 'made': '2026-12-22', 'height': 0.9,
         'style': {'id': 'blocky', 'version': 1}, 'provenance': {'kind': 'built', 'base': None}, 'rig': {'kind': 'rigid_parts'}}


class Case(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='cast-', dir=SCRATCH)
        self.write('previz/film.json', {'title': 'Cast Test', 'cast': {'BAKER': {'height': 0.9}, 'ANNA': {'height': 1.68}}})

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def write(self, rel, data):
        p = os.path.join(self.d, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as fh: fh.write(data if isinstance(data, str) else json.dumps(data))
        return p

    def model(self, version=1, **over):
        d = dict(MODEL, version=version, **over)
        for k in [k for k, v in over.items() if v is None]: d.pop(k)
        self.write('cast/C01-baker/model/v%d/model.json' % version, d)
        self.write('cast/C01-baker/model/v%d/C01-model-v%d.blend' % (version, version), '')
        return d

    def pin(self, version=1, tag='BAKER'):
        self.write('blender/cast.json', {'cast': {tag: {'cid': 'C01', 'version': version}}})

    def resolve(self, key='BAKER', height=None, proportions=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            r = cast.resolve(Film(self.d), key, height, proportions)
        return r, out.getvalue()


class Order(Case):
    def test_no_blender_folder_is_the_mannequin_and_says_nothing(self):
        r, said = self.resolve()
        self.assertEqual((r['P'], r['height'], r['model'], said), (body.MANNEQUIN, None, None, ''))
        self.assertEqual(cast.inputs(Film(self.d)), [])

    def test_pinned_model_with_proportions(self):
        self.model(proportions=body.mannequin_record(0.9)); self.pin()
        r, said = self.resolve()
        self.assertFalse(r['P']['mannequin'])
        self.assertAlmostEqual(r['P']['hip_h'], 0.92, delta=1e-4)            # body units: the mannequin's shape at 0.9 m (records keep 5 places)
        self.assertEqual((r['height'], r['model']['cid'], r['model']['version'], said), (0.9, 'C01', 1, NO_EXTENTS))
        self.assertEqual(r['P']['thigh_top'], r['P']['thigh_r'])              # no extents: the grey radius
        crossed = tuple(body.map(r['P'], p) for p in body.HANDS['crossed'](1))
        self.assertEqual(body.crossed(r['P'], 1), crossed)                     # the crossed arms as the grey parts' (mapped)
        self.assertEqual([body.extent_corners(r['P'], n) for n in body.BONES], [[]] * 16)   # the lie by the grey parts alone
        r2, _ = self.resolve('ANNA')                                           # a tag the cast list does not pin
        self.assertIs(r2['P'], body.MANNEQUIN)

    def test_the_scripts_proportions_come_first(self):
        self.model(proportions=body.mannequin_record(0.9)); self.pin()
        rec = body.load(os.path.join(HERE, 'fixtures', 'proportions', 'blocky.json'), 1.0)
        r, said = self.resolve(proportions=rec)
        self.assertEqual((r['height'], r['model']), (rec['head_top'], None))
        self.assertAlmostEqual(r['P']['leg'], 0.4256, delta=1e-3)
        P = body.from_record(rec)
        self.assertIs(self.resolve(proportions=P)[0]['P'], P)                  # body units given: taken as they are
        self.assertIsNone(self.resolve(proportions=P)[0]['height'])

    def test_the_scripts_proportions_are_checked(self):
        rec = body.mannequin_record(1.0); rec['bones'].pop('foot.R')
        with self.assertRaises(cast.CastError) as e: self.resolve(proportions=rec)
        self.assertEqual(str(e.exception), 'BAKER: proportions= has problems:\nproportions.bones: missing foot.R (all 16 kit bones are needed)')

    def test_model_without_proportions_is_the_mannequin_with_a_note(self):
        self.model(); self.pin()
        r, said = self.resolve()
        self.assertIs(r['P'], body.MANNEQUIN)
        self.assertEqual(r['height'], 0.9)
        self.assertEqual(said, "previz kit: BAKER: model C01 v1 has no proportions: the mannequin's\n")

    def test_own_rig_goes_to_figure_with_its_clip_facts(self):
        """an own rig (#76, #93): resolve() says own, with no note; its clip facts come from check/import.json, and a version
        without them is refused; the location's stamp takes its .blend and import facts"""
        self.model(rig={'kind': 'own', 'armature': 'C01-rig', 'root': 'Body', 'clips': {'idle': {'action': 'Idle', 'loop': True}}},
                   proportions=None); self.pin()
        facts = {'Idle': {'frames': [1, 49], 'fps': 24.0, 'slot': 'OBroot', 'cycle_frames': 48, 'cycle_seconds': 2.0}}
        imp = self.write('cast/C01-baker/model/v1/check/import.json', {'rig': {'armature': 'C01-rig', 'bones': {'Body': {}}, 'actions': facts}})
        r, said = self.resolve()
        self.assertTrue(r['own']); self.assertEqual(r['height'], 0.9); self.assertEqual(said, '')
        self.assertEqual(cast.rig_kind('BAKER', r['model']), 'own')
        self.assertEqual(cast.own_facts('BAKER', r['model']), facts)
        self.assertIn(os.path.join(self.d, 'cast/C01-baker/model/v1/C01-model-v1.blend'), cast.inputs(Film(self.d)))
        self.assertIn(imp, cast.inputs(Film(self.d)))
        self.write('cast/C01-baker/model/v1/check/import.json', {'rig': {'actions': {}}})
        with self.assertRaises(cast.CastError) as e: cast.own_facts('BAKER', r['model'])
        self.assertEqual(str(e.exception), 'BAKER: model C01 v1: check/import.json has no facts for Idle: import it again with '
                                           'tools/blender/import_model.py --own')


class Extents(Case):
    def test_the_versions_extents_go_into_its_proportions(self):
        self.model(proportions=body.mannequin_record(0.9)); self.pin()
        self.write('cast/C01-baker/model/v1/check/extents.json', extents_file(0.9, front=0.03))
        r, said = self.resolve()
        self.assertEqual(said, '')
        self.assertAlmostEqual(r['P']['thigh_top'], 0.03 * body.H / 0.9, delta=1e-12)
        self.assertEqual([len(body.extent_corners(r['P'], n)) for n in body.BONES], [16] * 16)   # the lie by every bone's box too
        self.assertTrue(r['P']['rigid'])                                                            # the test model's rigid parts: a box head
        r2, _ = self.resolve(proportions=body.mannequin_record(0.9))               # the script's own record: no version, no extents
        self.assertIsNone(r2['P']['extents'])

    def test_writing_the_extents_changes_the_build_stamp(self):
        """reuse.py's stamp hashes cast.inputs(), each file's sha256 or 'missing' (saved.file_hashes): a saved grey build
        made before rig.py --extents is out of date once the file is written"""
        import hashlib
        self.model(proportions=body.mannequin_record(0.9)); self.pin()
        def hashes():
            out = {}
            for p in cast.inputs(Film(self.d)):
                if os.path.isfile(p):
                    with open(p, 'rb') as fh: out[p] = hashlib.sha256(fh.read()).hexdigest()
                else: out[p] = 'missing'
            return out
        ef = os.path.join(self.d, 'cast', 'C01-baker', 'model', 'v1', 'check', 'extents.json')
        self.assertEqual(hashes()[ef], 'missing')
        self.write('cast/C01-baker/model/v1/check/extents.json', extents_file(0.9))
        self.assertNotEqual(hashes()[ef], 'missing')
        with open(os.path.join(HERE, 'kit', 'reuse.py')) as fh:                      # and reuse's stamp takes them
            self.assertIn('set(cast.inputs(S.film))', fh.read())

    def test_a_broken_extents_file_is_refused(self):
        self.model(proportions=body.mannequin_record(0.9)); self.pin()
        f = self.write('cast/C01-baker/model/v1/check/extents.json', extents_file(1.2))
        with self.assertRaises(cast.CastError) as e: self.resolve()
        self.assertEqual(str(e.exception), "BAKER: %s has problems:\nextents.height: 1.200 m, not the model's 0.900 m (measured from another version?)" % f)
        self.write('cast/C01-baker/model/v1/check/extents.json', '{')
        with self.assertRaises(cast.CastError) as e: self.resolve()
        self.assertTrue(str(e.exception).startswith('BAKER: %s cannot be read:' % f), str(e.exception))


class Pins(Case):
    def test_missing_folder_or_version(self):
        self.pin()
        with self.assertRaises(cast.CastError) as e: self.resolve()
        self.assertEqual(str(e.exception), 'BAKER: blender/cast.json pins C01 v1, but the film has no one cast/C01-<name>/model/ folder')
        self.model(); self.pin(version=2)
        with self.assertRaises(cast.CastError) as e: self.resolve()
        self.assertEqual(str(e.exception), 'BAKER: blender/cast.json pins C01 v2, but cast/C01-baker/model/v2/model.json is not there')

    def test_broken_model_and_cast_list(self):
        self.model(proportions={'source': 'guess'}); self.pin()
        with self.assertRaises(cast.CastError) as e: self.resolve()
        self.assertIn('the pinned model C01 v1 has problems', str(e.exception))
        self.write('blender/cast.json', {'cast': {'baker': {'cid': 'C01', 'version': 1}}})
        with self.assertRaises(cast.CastError) as e: self.resolve()
        self.assertTrue(str(e.exception).startswith('blender/cast.json cannot be used:'), str(e.exception))

    def test_height_mismatch_warns_and_takes_the_models(self):
        self.model(height=1.0, proportions=body.mannequin_record(1.0)); self.pin()
        r, said = self.resolve()
        self.assertEqual(r['height'], 1.0)
        self.assertEqual(said, "previz kit: WARN BAKER: model C01 v1 is 1.00 m, film.json's cast says 0.90 m: the model's\n" + NO_EXTENTS)
        self.assertEqual(self.resolve(height=1.2)[1], NO_EXTENTS)            # an explicit height: nothing to warn about

    def test_inputs_for_the_location_stamp(self):
        self.model(); self.pin()
        self.assertEqual(cast.inputs(Film(self.d)), [os.path.join(self.d, 'blender', 'cast.json'),
                                                     os.path.join(self.d, 'cast', 'C01-baker', 'model', 'v1', 'model.json'),
                                                     os.path.join(self.d, 'cast', 'C01-baker', 'model', 'v1', 'check', 'extents.json')])

    def test_inputs_of_a_broken_cast_list(self):
        self.write('blender/cast.json', {'cast': {'baker': {'cid': 'C01', 'version': 1}}})
        self.assertEqual(cast.inputs(Film(self.d)), [os.path.join(self.d, 'blender', 'cast.json')])

    def test_external_rig_binds_by_its_armature(self):
        """path C's record (#13): external with its armature's name is bound; one without the name is refused"""
        m = self.model(rig={'kind': 'external', 'map': 'meshy', 'armature': 'C01-rig'}); self.pin()
        r, _ = self.resolve()
        self.assertEqual(cast.rig_kind('BAKER', r['model']), 'external')
        with self.assertRaises(cast.CastError) as e: cast.rig_kind('BAKER', dict(r['model'], data=dict(m, rig={'kind': 'external', 'map': 'meshy'})))
        self.assertEqual(str(e.exception), 'BAKER: model C01 v1 is an external rig with no rig.armature: ' + cast.RIG_AGAIN)
        self.assertIn('import_model.py --keep-rig', cast.RIG_AGAIN)          # rig.py refuses a version rigged already
        self.assertEqual(cast.rig_kind('BAKER', dict(r['model'], data=dict(m, rig={'kind': 'auto_weights'}))), 'auto_weights')
        self.assertEqual(cast.rig_kind('BAKER', dict(r['model'], data=dict(m, rig={'kind': 'own'}))), 'own')

    def test_rest_correction_read_and_refused(self):
        """bind's rest correction comes from check/rig.json, every kit bone's; one missing a bone is refused"""
        self.model(rig={'kind': 'external', 'map': 'meshy', 'armature': 'C01-rig'}); self.pin()
        r, _ = self.resolve()
        rc = {b: {'bone': 'X' + b, 'quaternion': [1, 0, 0, 0], 'deg': 0} for b in body.BONES}
        self.write('cast/C01-baker/model/v1/check/rig.json', {'rest_correction': rc})
        self.assertEqual(cast.rest_correction('BAKER', r['model']), rc)
        self.write('cast/C01-baker/model/v1/check/rig.json', {'rest_correction': {b: v for b, v in rc.items() if b != 'hand.L'}})
        with self.assertRaises(cast.CastError) as e: cast.rest_correction('BAKER', r['model'])
        self.assertIn("check/rig.json's rest_correction has no hand.L", str(e.exception))
        self.write('cast/C01-baker/model/v1/check/rig.json', {'rest_correction': dict(rc, neck=rc['head'])})
        with self.assertRaises(cast.CastError) as e: cast.rest_correction('BAKER', r['model'])
        self.assertIn("check/rig.json's rest_correction drives Xhead from two kit bones", str(e.exception))

    def test_drives_reads_loose_bones_and_old_records(self):
        """drives(): a record made before #13 story 13c (no loose) places only the hips' driven bone; one with loose bones
        (a Rigify DEF bone hung from a control, a VRoid aim bone) carries them to their kit bones"""
        old = {b: {'bone': 'X' + b, 'quaternion': [1, 0, 0, 0], 'deg': 0} for b in body.BONES}
        drive, loose, carry = cast.drives(old)
        self.assertEqual(drive, {b: 'X' + b for b in body.BONES})
        self.assertEqual({k: v for k, v in loose.items() if v}, {'hips': {'Xhips': [1, 0, 0, 0]}})
        self.assertEqual(carry, {'X' + b: b for b in body.BONES})
        q = [0.9, 0.1, 0.0, 0.0]
        new = dict(old, **{'uarm.L': dict(old['uarm.L'], loose={'Xuarm.L': q, 'Aim.L': q}), 'hips': dict(old['hips'], loose={'Xhips': [1, 0, 0, 0]}),
                           'spine': dict(old['spine'], loose={'Shoulder.L': [1, 0, 0, 0]})})
        drive, loose, carry = cast.drives(new)
        self.assertEqual(loose['uarm.L'], {'Xuarm.L': q, 'Aim.L': q})
        self.assertEqual((carry['Aim.L'], carry['Shoulder.L'], carry['Xuarm.L']), ('uarm.L', 'spine', 'uarm.L'))
        self.assertEqual(loose['neck'], {})

    def test_kit_of_a_bone_with_no_kit_counterpart(self):
        """kit_of(): a rig bone the kit does not drive counts for its nearest driven or loose parent's kit bone (a finger, a
        twist bone, hair, a skirt), and one that rides none for the hips (it stays with the figure's root, as they do)"""
        parents = {'Root': None, 'Hips': 'Root', 'Spine': 'Hips', 'Spine1': 'Spine', 'Head': 'Spine1', 'Hair1': 'Head', 'Hair2': 'Hair1',
                   'Arm': 'Spine1', 'ArmTwist': 'Arm', 'Hand': 'Arm', 'Thumb1': 'Hand', 'Thumb2': 'Thumb1', 'Skirt': 'Hips', 'Cape': None}
        carry = {'Hips': 'hips', 'Spine': 'spine', 'Head': 'head', 'Arm': 'uarm.L', 'Hand': 'hand.L'}
        self.assertEqual(cast.kit_of(carry, parents), {
            'Root': 'hips', 'Hips': 'hips', 'Spine': 'spine', 'Spine1': 'spine', 'Head': 'head', 'Hair1': 'head', 'Hair2': 'head',
            'Arm': 'uarm.L', 'ArmTwist': 'uarm.L', 'Hand': 'hand.L', 'Thumb1': 'hand.L', 'Thumb2': 'hand.L', 'Skirt': 'hips', 'Cape': 'hips'})

    def test_path_d_rig_binds_as_path_b(self):
        """rig.py's path D record (#34): automatic weights through the meshy map, paid; pinned and bound as path B's"""
        paid = {'service': 'fal.ai · Meshy rigging', 'endpoint': 'fal-ai/meshy/rigging', 'job_id': 'job-1', 'cost': {'amount': 0.2, 'currency': 'USD'}}
        self.model(rig={'kind': 'auto_weights', 'skinning': 'lbs', 'map': 'meshy', 'paid': paid}, proportions=body.mannequin_record(0.9),
                   checks={'proportions': 'pass', 'weights': 'pass'})
        self.pin()
        r, _ = self.resolve()
        self.assertEqual((r['model']['version'], r['height'], cast.rig_kind('BAKER', r['model'])), (1, 0.9, 'auto_weights'))


def turn(axis, deg):
    """a rotation matrix about x, y or z"""
    a = math.radians(deg); c, s_ = math.cos(a), math.sin(a)
    i, j = [(1, 2), (2, 0), (0, 1)]['xyz'.index(axis)]
    M = np.eye(3); M[i, i] = M[j, j] = c; M[i, j], M[j, i] = -s_, s_
    return M


class Worn(unittest.TestCase):
    def test_a_part_by_its_material(self):
        body, hat, two = mesh('fur', 'skin'), mesh('hat', 'band'), mesh('hat.001', None)
        self.assertEqual(cast.worn([body, hat, two], 'hat', 'BAKER'), ([hat, two], ['band']))
        self.assertEqual(cast.worn([body, two], 'hat', 'BAKER'), ([two], []))
        with self.assertRaisesRegex(cast.CastError, 'BAKER wears nothing called scarf: its model has band, fur, hat, skin'): cast.worn([body, hat], 'scarf', 'BAKER')

    def test_not_a_part_of_its_face(self):
        face = cast.face_keys({'face': {'shapes': {'A': 'viseme_PP', 'X': {}, 'D': {'jawOpen': 0.7}}, 'blink_key': ['blinkL', 'blinkR'], 'moods': {'sad': {'brows': {'browDown': 1.0}, 'eyes': 'open'}}}})
        self.assertEqual(face, {'viseme_PP', 'jawOpen', 'blinkL', 'blinkR', 'browDown'}); self.assertEqual(cast.face_keys({}), set())
        head, hat, lids = mesh('fur', 'mouth', keys=dict(Basis=0, viseme_PP=0.01)), mesh('hat', keys=dict(Basis=0, dented=0.02, jawOpen=0)), mesh('lids', of='lids')
        with self.assertRaisesRegex(cast.CastError, 'mouth of BAKER is a part of its face, with fur'): cast.worn([head, hat], 'mouth', 'BAKER', face)
        with self.assertRaisesRegex(cast.CastError, 'lids of BAKER is a part of its face'): cast.worn([head, lids], 'lids', 'BAKER', face)              # a painted face's
        self.assertEqual(cast.worn([head, hat], 'hat', 'BAKER', face), ([hat], []))          # (it has a key of the face, which does nothing to it)

    def test_it_is_there_before_it_comes_off(self):
        class Thing(str): get = lambda s, k: None
        hat, drop = Thing('hat'), Thing('drop'); keys = {'hat': [], 'drop': [(0.0, False)]}; cast.there_first([hat, drop], lambda o: bool(keys[o]), lambda o, t, on: keys[o].append((t, on)))
        self.assertEqual(keys, {'hat': [(0.0, True)], 'drop': [(0.0, False)]})
        got = []; cast.there_first([dict(hh_off=True), {}], lambda o: False, lambda o, t, on: got.append(on)); self.assertEqual(got, [False, True], 'what the model has off stays off')


class Off(unittest.TestCase):
    """what a character's model has off, once a scene shows it, goes and comes back with the character"""
    def test_seen(self):
        self.assertEqual(cast.seen({1: False, 25: True}, {}), [(1, False), (25, True)])
        self.assertEqual(cast.seen({1: False, 25: True}, {49: False, 73: True}), [(1, False), (25, False), (49, False), (73, True)], 'a lone first key holds backwards, as on the body')
        self.assertEqual(cast.seen({1: False, 25: True}, {1: True, 49: False, 73: True}), [(1, False), (25, True), (49, False), (73, True)])
        self.assertEqual(cast.seen({1: False}, {1: True, 49: False, 73: True}), [(1, False), (49, False), (73, False)], 'only what was on comes back')
        self.assertEqual(cast.seen({1: False, 25: True, 60: False}, {1: True, 49: False, 73: True})[-1], (73, False), 'taken off while nobody saw it')

    def test_show(self):
        """core.show() itself, on stand-ins for Blender's objects, in any order of the calls"""
        class Thing(dict):
            def __init__(self, *children, **props): super().__init__(props); self.children_recursive = children; self.keys = {}
            def keyframe_insert(self, path, frame): self.keys.setdefault(path, {})[frame] = getattr(self, path)
        import importlib.util; from unittest import mock
        spec = importlib.util.spec_from_file_location('kit.core_alone', os.path.join(os.path.dirname(cast.__file__), 'core.py')); core = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {m: mock.MagicMock() for m in ('bpy', 'bmesh', 'mathutils')}): spec.loader.exec_module(core)
        core._interp_at = lambda *a: None; hides = lambda x: [[f for f, h in sorted(x.keys[p].items()) if h] for p in ('hide_render', 'hide_viewport')]
        calls = [lambda who, on: core.show(on, 0.0, False), lambda who, on: core.show([on], 1.0, True), lambda who, on: core.show(who, 0.0, True), lambda who, on: core.show(who, 2.0, False), lambda who, on: core.show(who, 3.0, True)]
        for order in ((0, 1, 2, 3, 4), (2, 3, 4, 0, 1), (4, 1, 3, 0, 2)):
            coat, on, never, bone = Thing(), Thing(hh_off=True), Thing(hh_off=True), Thing(beauty_hidden=True); who = Thing(coat, on, never, bone)
            for i in order: calls[i](who, on)
            self.assertEqual(hides(coat), [[49]] * 2); self.assertEqual(bone.keys, {}); self.assertEqual(hides(on), [[1, 49]] * 2, order); self.assertEqual(sorted(on.keys['hide_render']), [1, 25, 49, 73]); self.assertEqual(hides(never), [[1, 49, 73]] * 2, 'never asked for: never there')


class Hands(unittest.TestCase):
    def value(self, keys, shape, t):
        """between two keys a straight line, outside them the nearest"""
        k = keys.get(shape, [(0, 0.0)]); return float(np.interp(t, [a for a, _ in k], [v for _, v in k]))

    def test_one(self): self.assertEqual(cast.hand_keys([('point', 1, 2, 0.2)]), {'point': [(0.8, 0.0), (1, 1.0), (2, 1.0), (2.2, 0.0)]})

    def test_the_same_again_stays(self):
        for again in ((1.5, 2.5), (1.6, 2.5), (1.2, 2.5)):
            keys = cast.hand_keys([('point', 0.5, 1.5, 0.15), ('point', *again, 0.15)]); self.assertEqual({self.value(keys, 'point', 0.5 + i / 24) for i in range(49)}, {1.0}, again); self.assertEqual(self.value(keys, 'point', 2.7), 0.0)
        keys = cast.hand_keys([('point', 0.5, 1.5, 0.15), ('point', 3, 4, 0.15)]); self.assertEqual([self.value(keys, 'point', t) for t in (1, 2.2, 3.5)], [1.0, 0.0, 1.0])

    def test_another_comes_as_it_goes(self):
        for calls in ([('point', 1, 2, 0.2), ('two', 2, 3, 0.2), ('three', 3.1, 4, 0.2)], [('three', 3.1, 4, 0.2), ('two', 2, 3, 0.2), ('point', 1, 2, 0.2)]):
            keys = cast.hand_keys(calls); at = lambda t: [round(self.value(keys, s, t), 6) for s in ('point', 'two', 'three')]
            self.assertEqual([at(t) for t in (1.5, 2.5, 3.5)], [[1, 0, 0], [0, 1, 0], [0, 0, 1]]); [self.assertAlmostEqual(sum(at(1 + i / 24)), 1.0) for i in range(72)]

    def test_the_later_call_wins(self):
        keys = cast.hand_keys([('fist', 1, 5, 0.1), ('point', 2, 3, 0.1)]); self.assertEqual([(self.value(keys, 'fist', t), self.value(keys, 'point', t)) for t in (1.5, 2.5, 4)], [(1, 0), (0, 1), (1, 0)])


def mesh(*names, keys=None, of=None):
    """a stand-in for a mesh object: its materials, how far each shape key moves its points, which mesh of face.py's it is"""
    from types import SimpleNamespace as N
    class Points:
        def __init__(self, by): self.by = by
        def __len__(self): return 2
        def foreach_get(self, _, out): out[:] = self.by
    key = lambda k, by: N(name=k, data=Points(by))
    ks = [key(k, by) for k, by in (keys or {}).items()]
    return N(data=N(materials=[n and N(name=n) for n in names], shape_keys=N(key_blocks=ks, reference_key=ks[0]) if ks else None), get=lambda k: of if k == 'hh_face' else None)


class Follow(unittest.TestCase):
    """cast.follow(): a driven bone's turn from its corrected rest against its kit bone's turn from rest (path C, #13)"""
    K0 = np.stack([turn('x', 30), turn('z', -80)])                 # two kit bones at rest
    F0 = np.stack([turn('y', 90) @ turn('x', 10), turn('z', 15)])  # their driven bones: other rolls and rest poses

    def test_the_same_turn_is_zero_whatever_the_rests(self):
        R = [turn('z', 40) @ turn('x', -25), turn('y', 70)]
        K = [[R[0] @ self.K0[0], R[1] @ self.K0[1]]]
        F = [[R[0] @ self.F0[0], R[1] @ self.F0[1]]]
        np.testing.assert_allclose(cast.follow(K, self.K0, F, self.F0), [[0, 0]], atol=1e-5)

    def test_an_extra_turn_is_its_angle(self):
        R = turn('x', 50)
        K = [[R @ self.K0[0], self.K0[1]], [self.K0[0], self.K0[1]]]
        F = [[turn('y', 4) @ R @ self.F0[0], self.F0[1]], [self.F0[0], turn('z', -2.5) @ self.F0[1]]]
        np.testing.assert_allclose(cast.follow(K, self.K0, F, self.F0), [[4, 0], [0, 2.5]], atol=1e-6)

    def test_at_rest_with_nothing_turned(self):
        np.testing.assert_allclose(cast.follow([self.K0], self.K0, [self.F0], self.F0), [[0, 0]], atol=1e-5)


class Preview(Case):
    """rig.py --preview's scratch copy (v<N>/preview/) can never be cast or bound into a film"""
    def preview(self, version=1):
        rec = dict(MODEL, version=version, rig={'kind': 'auto_weights', 'skinning': 'lbs'}, proportions=body.mannequin_record(0.9),
                   checks={'proportions': 'pass', 'weights': 'fail'}, preview='failed gates', failed=['sit.hip.L joint_stretch_p99 1.7 (limit <= 1.5)'],
                   blend='C01-preview-v%d.blend' % version)
        self.write('cast/C01-baker/model/v%d/preview/preview.json' % version, rec)
        self.write('cast/C01-baker/model/v%d/preview/C01-preview-v%d.blend' % (version, version), '')
        return rec

    def test_no_pin_reaches_a_preview(self):
        self.preview(); self.pin()
        with self.assertRaises(cast.CastError) as e: self.resolve()
        self.assertIn('BAKER: blender/cast.json pins C01 v1, but cast/C01-baker/model/v1/model.json is not there', str(e.exception))

    def test_a_preview_record_as_model_json_is_refused(self):
        self.write('cast/C01-baker/model/v1/model.json', self.preview()); self.pin()
        with self.assertRaises(cast.CastError) as e: self.resolve()
        self.assertIn('model.json: preview: not a model key', str(e.exception))

    def test_bind_refuses_a_record_marked_preview(self):
        rec = self.preview()
        model = dict(cid='C01', version=1, dir=os.path.join(self.d, 'cast/C01-baker/model/v1/preview'), data=rec)
        with self.assertRaises(cast.CastError) as e: cast.bind(None, 'BAKER', model)
        self.assertEqual(str(e.exception), 'BAKER: model C01 v1 is a rig preview (rig.py --preview, failed gates): never cast or bound into a film')


if __name__ == '__main__':
    unittest.main()
