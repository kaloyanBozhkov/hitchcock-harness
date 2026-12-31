"""Offline tests of the Blender model records: model.py's check of a model.json (every field, the provenance kinds and
their licence and spend rules, rig (rig.py's path A, B, C and D records too; an own rig's, #76: its clip table, against check/import.json's bones and
actions in a model folder, the table guessed from the actions' names, and model.py clips, in place and refused once pinned; --loop; a changed table's
checks.weights back to not_run), face, the folder check), the cast list, check --film and credits --film, an import's
versions (reserve_version, publish), its provenance from a fal receipt and the turntable picked, and a library model's new,
next, hand-in and check, with its derived state (fixtures/model-states.json, the app's too), and its bench (bench and
publish, #114).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_model.py [-v]
Each case works in a tiny film or library of its own under the studio's scratch.nosync/ (no network, no spend); the
folder is removed after."""
import copy, json, os, shutil, subprocess, sys, tempfile, unicodedata, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import model
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
MODEL = os.path.join(HERE, 'model.py')
TEMPLATES = os.path.join(STUDIO, 'templates', 'blender')
BASE = {'id': 'C01', 'name': 'Anna', 'version': 1, 'made': '2026-12-21', 'height': 1.7,
        'style': {'id': 'blocky', 'version': 1}, 'provenance': {'kind': 'built', 'base': None}}
GENERATED = {'kind': 'generated', 'service': 'fal.ai · Tripo v2.5 image-to-3D', 'endpoint': 'tripo3d/tripo/v2.5/image-to-3d',
             'job_id': 'job-1', 'cost': {'amount': 0.3, 'currency': 'USD'}, 'prompt': 'a grumpy baker'}
CC_BY = {'kind': 'asset', 'source': 'polypizza', 'id': 'abc', 'url': 'https://poly.pizza/m/abc', 'title': 'Baker',
         'author': 'Jo Maker', 'licence': 'CC-BY-4.0'}
CC0 = {'kind': 'asset', 'source': 'polyhaven', 'id': 'chair', 'url': 'https://polyhaven.com/a/chair', 'title': 'Chair',
       'licence': 'CC0-1.0'}
BAKER_LINE = '"Baker" by Jo Maker, CC-BY-4.0 (https://poly.pizza/m/abc)'


def record(**over):
    """The base record with keys changed (None drops a key)."""
    out = copy.deepcopy(BASE)
    for k, v in over.items():
        if v is None: out.pop(k, None)
        else: out[k] = v
    return out


def keys(probs):
    """Each problem's dotted key."""
    return [p.split(': ', 1)[0] for p in probs]


class Case(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='model-', dir=SCRATCH)
        self.film = os.path.join(self.d, 'film')

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def run_tool(self, *args):
        r = subprocess.run([sys.executable, MODEL] + list(args), capture_output=True, text=True,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'), cwd=STUDIO)
        return r.returncode, r.stdout, r.stderr

    def write(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(data if isinstance(data, str) else json.dumps(data))
        return path

    def put(self, folder, data, blend=True, sources=()):
        """A model version in the film: cast/<folder>/model/v<version>/model.json, its .blend and source files."""
        model_dir = os.path.join(self.film, 'cast', folder, 'model')
        v = os.path.join(model_dir, f'v{data["version"]}')
        if blend:
            self.write(os.path.join(v, f'{folder.split("-")[0]}-model-v{data["version"]}.blend'), '')
        for name in sources:
            self.write(os.path.join(model_dir, 'source', name), '')
        return self.write(os.path.join(v, 'model.json'), data)

    def cast(self, pins, style=None, previz=None):
        self.write(os.path.join(self.film, 'blender', 'cast.json'), {'cast': pins})
        if style:
            self.write(os.path.join(self.film, 'blender', 'style.json'), {'id': style[0], 'version': style[1], 'name': 'S'})
        if previz is not None:
            self.write(os.path.join(self.film, 'previz', 'film.json'), {'cast': {k: {} for k in previz}})


class TestModel(Case):
    def test_templates_pass(self):
        for name, said in (('model.json', 'ok: C01 Anna v1 (templates/blender/model.json)'),
                           ('cast.json', 'ok: cast list, 1 tag (templates/blender/cast.json)')):
            code, out, err = self.run_tool('check', os.path.join(TEMPLATES, name))
            self.assertEqual((code, out, err), (0, said + '\n', ''))

    def test_every_field_named(self):
        bad = {'_about': 1, 'id': 'C-1', 'name': '', 'kind': 'thing', 'version': 0, 'made': '2026-02-30', 'height': 30,
               'style': {'id': 'Blocky', 'version': 1, 'x': 1}, 'provenance': {'kind': 'user', 'file': 'a/b'},
               'rig': {'kind': 'bones'}, 'face': {'mouth': 'lips'}, 'checks': {'weights': 'ok', 'x': 'pass'},
               'notes': 3, 'extra': True}
        probs = model.problems(bad)
        want = ['_about', 'id', 'name', 'kind', 'version', 'made', 'height', 'checks.weights', 'checks.x', 'notes', 'extra',
                'style.id', 'style.x', 'provenance.file', 'rig.kind', 'face.mouth']
        self.assertEqual(sorted(keys(probs)), sorted(want), probs)
        self.assertIn('extra: not a model key (a model has id, name, kind, version, made, height, style, provenance, rig, face, proportions, size, checks, notes)', probs)
        self.assertEqual(keys(model.problems({})), ['id', 'name', 'version', 'made', 'style', 'provenance', 'height'])
        self.assertEqual(model.problems(record(provenance='x', style=[])),
                         ['style: an object with id and version (got [])', 'provenance: an object with kind and its keys (got "x")'])
        self.assertEqual(model.problems([1]), ['not a model record: a JSON object is wanted (got list)'])
        p = self.write(os.path.join(self.d, 'm.json'), bad)
        code, out, _ = self.run_tool('check', p)
        self.assertEqual((code, len(out.splitlines())), (1, len(want)))

    def test_bad_json_line_and_column(self):
        p = self.write(os.path.join(self.d, 'model.json'), '{\n  "id": ,\n}')
        code, out, _ = self.run_tool('check', p)
        self.assertEqual((code, out), (1, f'{os.path.relpath(p, STUDIO)}: not JSON: Expecting value at line 2, column 9\n'))
        code, _, err = self.run_tool('check', os.path.join(self.d, 'none.json'))
        self.assertEqual(code, 2)

    def test_generated_needs_service_and_cost(self):
        self.assertEqual(model.problems(record(provenance=GENERATED)), [])
        g = {k: v for k, v in GENERATED.items() if k not in ('service', 'cost')}
        self.assertEqual(model.problems(record(provenance=g)), [
            'provenance.service: missing (a generated model records its service, endpoint, job id and cost)',
            'provenance.cost: missing (a generated model records its service, endpoint, job id and cost)'])
        g = dict(GENERATED, cost={'amount': -1, 'currency': 'GBP'})
        for k in ('endpoint', 'job_id', 'prompt'):
            g.pop(k)
        self.assertEqual(keys(model.problems(record(provenance=g))),
                         ['provenance.endpoint', 'provenance.job_id', 'provenance.cost.amount', 'provenance.cost.currency', 'provenance.prompt'])
        self.assertEqual(model.problems(record(provenance={**{k: v for k, v in GENERATED.items() if k != 'prompt'}, 'images': ['ref/front.png']})), [])
        self.assertEqual(keys(model.problems(record(provenance=dict(GENERATED, cost={'amount': float('inf'), 'currency': 'EUR'})))),
                         ['provenance.cost.amount'])
        no_prompt = {k: v for k, v in GENERATED.items() if k != 'prompt'}
        for given in ({'prompt': ''}, {'images': []}, {'prompt': 'x' * 4001}, {'prompt': None}):
            probs = model.problems(record(provenance={**no_prompt, **given}))
            self.assertEqual(keys(probs), ['provenance.' + next(iter(given))], (given, probs))
        self.assertEqual(model.problems(record(provenance=dict(GENERATED, licence='CC0-1.0'))),
                         ['provenance.licence: not a key of a generated provenance (it has kind, service, endpoint, job_id, cost, prompt, images)'])

    def test_asset_needs_licence(self):
        self.assertEqual(model.problems(record(provenance=CC_BY)), [])
        self.assertEqual(model.problems(record(provenance=CC0)), [])
        a = {k: v for k, v in CC_BY.items() if k != 'licence'}
        self.assertEqual(model.problems(record(provenance=a)),
                         ['provenance.licence: missing (an asset needs its source, id, url, title and licence)'])
        self.assertEqual(keys(model.problems(record(provenance=dict(CC_BY, licence='GPL', url='http://x')))),
                         ['provenance.url', 'provenance.licence'])

    def test_nc_nd_need_licence_ok(self):
        nc, nd = dict(CC_BY, licence='CC-BY-NC-4.0'), dict(CC_BY, licence='CC-BY-ND-4.0')
        self.assertEqual(model.problems(record(provenance=nc)), [
            'provenance.licence: refused: CC-BY-NC-4.0 does not allow use in a film you may earn from; licence_ok records the owner\'s yes'])
        self.assertIn('rigging and restyling are changes', model.problems(record(provenance=nd))[0])
        self.assertEqual(len(model.problems(record(provenance=dict(CC_BY, licence='CC-BY-NC-ND-4.0')))), 1)
        yes = '2026-12-21 · fine for this one, it is not sold'
        self.assertEqual(model.problems(record(provenance=dict(nc, licence_ok=yes))), [])
        self.assertEqual(model.problems(record(provenance=dict(nd, licence_ok=yes))), [])
        self.assertEqual(keys(model.problems(record(provenance=dict(nc, licence_ok='yes')))), ['provenance.licence_ok'])

    def test_by_needs_author_or_attribution(self):
        a = {k: v for k, v in CC_BY.items() if k != 'author'}
        self.assertEqual(model.problems(record(provenance=a)),
                         ['provenance.author: missing (CC-BY-4.0 asks for a credit: give author or attribution)'])
        self.assertEqual(model.problems(record(provenance=dict(a, attribution='Baker by Jo (CC-BY)'))), [])
        self.assertEqual(model.problems(record(provenance={k: v for k, v in CC0.items()})), [])

    def test_user_file_in_source(self):
        user = {'kind': 'user', 'file': 'anna.glb', 'from': 'my sister'}
        self.assertEqual(model.problems(record(provenance=user)), [])
        p = self.put('C01-anna', record(provenance=user))
        self.assertEqual(model.read(p)[1], ['provenance.file: no source/anna.glb (the files as received are kept in source/)'])
        self.put('C01-anna', record(provenance=user), sources=['anna.glb'])
        self.assertEqual(model.read(p)[1], [])
        self.assertEqual(keys(model.problems(record(provenance={'kind': 'user'}))), ['provenance.file'])

    def test_built_base_null_and_nested(self):
        self.assertEqual(model.problems(record()), [])
        built = {'kind': 'built', 'base': {'ref': 'source/base.glb', 'provenance': {'kind': 'user', 'file': 'base.glb'}}}
        p = self.put('C01-anna', record(provenance=built), sources=['base.glb'])
        self.assertEqual(model.read(p)[1], [])
        g = {k: v for k, v in GENERATED.items() if k != 'cost'}
        nested = {'kind': 'built', 'base': {'ref': 'library:baker@v2', 'provenance': g}}
        self.assertEqual(model.problems(record(provenance=nested)), [
            'provenance.base.provenance.cost: missing (a generated model records its service, endpoint, job id and cost)'])
        nc = {'kind': 'built', 'base': {'ref': 'film:C02@v1', 'provenance': dict(CC_BY, licence='CC-BY-NC-4.0')}}
        self.assertEqual(keys(model.problems(record(provenance=nc))), ['provenance.base.provenance.licence'])
        self.assertEqual(keys(model.problems(record(provenance={'kind': 'built', 'base': {'ref': 'elsewhere'}}))),
                         ['provenance.base.ref', 'provenance.base.provenance'])
        deep = CC0
        for _ in range(4):
            deep = {'kind': 'built', 'base': {'ref': 'library:x@v1', 'provenance': deep}}
        self.assertEqual(model.problems(record(provenance=deep)),
                         ['provenance.base.provenance.base.provenance.base.provenance.base.provenance: more than 4 provenances deep'])

    def test_a_line_end_is_not_a_match(self):
        """A trailing newline does not pass a pattern, and a source/ ref is a file in source/, not . or .."""
        self.assertEqual(keys(model.problems(record(id='C01\n'))), ['id'])
        self.assertEqual(keys(model.problems(record(provenance=dict(GENERATED, endpoint='fal-ai/x\n')))), ['provenance.endpoint'])
        self.assertEqual(keys(model.problems(record(rig={'kind': 'external', 'map': 'vrm\n', 'armature': 'C01-rig'}))), ['rig.map'])
        for ref in ('source/..', 'source/.', 'source/a.glb\n', 'library:x@v1\n'):
            built = {'kind': 'built', 'base': {'ref': ref, 'provenance': CC0}}
            self.assertEqual(keys(model.problems(record(provenance=built))), ['provenance.base.ref'], ref)
        self.assertEqual(keys(model.cast_problems({'cast': {'ANNA\n': {'cid': 'C01'.ljust(4, '\n'), 'version': 1, 'from': 'library:x@v1\n'}}})),
                         ['cast.ANNA\n', 'cast.ANNA\n.cid', 'cast.ANNA\n.from'])

    def test_one_problem_one_line(self):
        """A value walk names already is not named again by a rule."""
        for face in ({'mouth': 'shape_keys', 'shapes': None}, {'mouth': 'none', 'jaw': None}, {'mouth': 'bone', 'jaw': ''},
                     {'mouth': 'texture', 'blink': 'texture', 'blink_key': None}, {'mouth': 'bone', 'jaw': 'jaw', 'shapes': 3}):
            self.assertEqual(len(model.problems(record(face=face))), 1, face)
        for rig in ({'kind': 'rigid_parts', 'map': 'Mixamo'}, {'kind': 'external', 'map': 3, 'armature': 'C01-rig'},
                    {'kind': 'external', 'map': 'meshy', 'armature': ''}):
            self.assertEqual(len(model.problems(record(rig=rig))), 1, rig)
        self.assertEqual(len(model.problems(record(provenance=dict(CC_BY, author='')))), 1)
        self.assertEqual(len(model.problems(record(provenance=dict(CC_BY, licence='CC-BY-NC-4.0', licence_ok=None)))), 1)
        self.assertEqual(len(model.problems(record(kind='prop', height=None, face='x'))), 1)

    def test_folder_check_film_and_library(self):
        p = self.put('C01-anna', record(id='C02', version=2), blend=False)
        os.rename(os.path.dirname(p), os.path.join(os.path.dirname(os.path.dirname(p)), 'v1'))
        p = os.path.join(self.film, 'cast', 'C01-anna', 'model', 'v1', 'model.json')
        self.assertEqual(model.read(p)[1], ['id: "C02" but the folder is "C01-anna"', 'version: 2 but the folder is v1',
                                            'blend: no C01-model-v1.blend beside model.json'])
        lib = os.path.join(self.d, 'library', 'models', 'grumpy-baker', 'v3')
        lp = self.write(os.path.join(lib, 'model.json'), record(id='baker', version=3))
        self.assertEqual(model.read(lp)[1], ['id: "baker" but the folder is "grumpy-baker"',
                                             'blend: no grumpy-baker-model-v3.blend beside model.json'])
        self.write(os.path.join(lib, 'grumpy-baker-model-v3.blend'), '')
        self.write(lp, record(id='grumpy-baker', version=3))
        self.assertEqual(model.read(lp)[1], [])
        elsewhere = self.write(os.path.join(self.d, 'model.json'), record(id='C09', version=7))
        self.assertEqual(model.read(elsewhere)[1], [])
        pair = self.put('C01-C02-pair', record())
        self.assertEqual(model.read(pair)[1], ['folder: "C01-C02-pair" is not one character\'s cast folder; a model lives in cast/<CID>-<name>/model/'])

    def test_rig_rules(self):
        paid = {k: GENERATED[k] for k in ('service', 'endpoint', 'job_id', 'cost')}
        ok = [{'kind': 'rigid_parts'}, {'kind': 'auto_weights', 'map': None}, {'kind': 'external', 'map': 'mixamo', 'armature': 'C01-rig'},
              {'kind': 'external', 'map': 'meshy', 'armature': 'C01-rig', 'skinning': 'dqs', 'paid': paid},   # path C (#13)
              {'kind': 'external', 'map': 'mixamo', 'armature': 'C01-rig', 'trails': {'tail': {'kind': 'tail', 'bones': ['Tail1', 'Tail2'], 'rest': [[-30, 0], [0, 12.5]]}, 'ear.L': {'kind': 'ear', 'bones': ['LeftEar']}}},
              {'kind': 'auto_weights', 'map': 'meshy'},
              {'kind': 'auto_weights', 'skinning': 'lbs', 'map': 'meshy', 'paid': paid}]   # path D (#34)
        for rig in ok:
            self.assertEqual(model.problems(record(rig=rig)), [], rig)
        trail = lambda name='tail', kind='external', **t: dict({'kind': kind, 'trails': {name: dict({'kind': 'tail', 'bones': ['A', 'B']}, **t)}}, **({'map': 'mixamo', 'armature': 'C01-rig'} if kind == 'external' else {}))
        refused = [(trail(rest=[[0, 0]]), 'rig.trails.tail.rest: 1 for 2 bones'), (trail(rest=[[0, 0], [0, 200]]), 'rig.trails.tail.rest: '), (trail(kind_='x'), 'rig.trails.tail.kind_'), (trail(bones=[]), 'rig.trails.tail.bones: '),
                   (trail('My Tail'), 'rig.trails.My Tail: not a name'), (trail(kind='rigid_parts'), 'rig.trails: not with kind rigid_parts'),
                   ({'kind': 'external', 'armature': 'C01-rig'}, 'rig.map: missing'), ({'kind': 'rigid_parts', 'map': 'mixamo'}, 'rig.map: not with kind rigid_parts'),
                   ({'kind': 'external', 'map': 'Mixamo', 'armature': 'C01-rig'}, 'rig.map: null, or a bone-map id'),
                   ({'kind': 'external', 'map': 'meshy'}, 'rig.armature: missing (an external rig names its armature'),
                   ({'kind': 'auto_weights', 'map': 'meshy', 'armature': 'C01-rig'}, 'rig.armature: not with kind auto_weights'),
                   ({'kind': 'rigid_parts', 'armature': 'C01-rig'}, 'rig.armature: not with kind rigid_parts'),
                   ({'kind': 'auto_weights', 'paid': {'service': 'fal.ai'}}, 'rig.paid.endpoint: missing'),
                   ({'kind': 'auto_weights', 'paid': paid}, 'rig.paid: not with kind auto_weights without its map'),
                   ({'kind': 'auto_weights', 'map': None, 'paid': paid}, 'rig.paid: not with kind auto_weights without its map'),
                   ({'kind': 'rigid_parts', 'paid': paid}, 'rig.paid: not with kind rigid_parts'),
                   ({'kind': 'rigid_parts', 'map': 'meshy', 'paid': paid}, 'rig.map: not with kind rigid_parts'),
                   ({'map': 'vrm'}, 'rig.kind: missing'), ({'kind': 'external', 'map': 'vrm', 'armature': 'C01-rig', 'bones': 1}, 'rig.bones: not a rig key')]
        for rig, said in refused:
            probs = model.problems(record(rig=rig))
            self.assertTrue(any(p.startswith(said) for p in probs), (rig, probs))

    def test_rig_refusal(self):
        """rig.py's and rig_meshy.py's shared refusal: rigged already, or the proportions not measured"""
        self.assertIsNone(model.rig_refusal(record(rig=None, checks={'proportions': 'pass'})))
        self.assertEqual(model.rig_refusal(record(version=3, rig={'kind': 'auto_weights'}, checks={'proportions': 'pass'})),
                         'v3 is rigged already (auto_weights): re-import for a new version (the T-pose mesh is gone once a '
                         'version is rigged)')
        for checks, said in (({'proportions': 'fail'}, 'fail'), ({}, 'None'), (None, 'None')):
            self.assertEqual(model.rig_refusal(record(rig=None, checks=checks)), f'checks.proportions is {said}', checks)

    def test_face_rules(self):
        keys9 = {c: f'v_{c.lower()}' for c in 'ABCDEFGHX'}
        ok = [{'mouth': 'texture'}, {'mouth': 'texture', 'shapes': {c: 'open' for c in 'ABCDEFGHX'}},
              {'mouth': 'shape_keys', 'shapes': keys9, 'blink': 'shape_keys', 'blink_key': 'blink'},
              {'mouth': 'bone', 'jaw': 'jaw', 'blink': 'texture'}, {'mouth': 'none'}]
        for face in ok:
            self.assertEqual(model.problems(record(face=face)), [], face)
        refused = [({'mouth': 'shape_keys'}, 'face.shapes: missing'), ({'mouth': 'bone'}, 'face.jaw: missing'),
                   ({'mouth': 'bone', 'jaw': 'jaw', 'shapes': keys9}, 'face.shapes: not with mouth bone'),
                   ({'mouth': 'none', 'shapes': keys9}, 'face.shapes: not with mouth none'),
                   ({'mouth': 'texture', 'jaw': 'jaw'}, 'face.jaw: not with mouth texture'),
                   ({'mouth': 'texture', 'shapes': {'A': 'open'}}, 'face.shapes: needs exactly the letters'),
                   ({'mouth': 'texture', 'shapes': keys9 | {'A': 'Open'}}, 'face.shapes.A: a mouth image name'),
                   ({'mouth': 'shape_keys', 'shapes': keys9 | {'A': 'x' * 64}}, 'face.shapes.A: a shape-key name'),
                   ({'mouth': 'texture', 'blink': 'shape_keys'}, 'face.blink_key: missing'),
                   ({'mouth': 'texture', 'blink_key': 'blink'}, 'face.blink_key: not with blink none')]
        for face, said in refused:
            probs = model.problems(record(face=face))
            self.assertTrue(any(p.startswith(said) for p in probs), (face, probs))

    def test_face_schema_widened(self):
        """The face schema face.py writes (#15): images, preset, a mix for a shape key, a list of blink keys"""
        shapes = model.styles.DEFAULT_SHAPES['shapes']
        ok = [{'mouth': 'texture', 'shapes': shapes, 'images': ['closed', 'half', 'open']},
              {'mouth': 'texture', 'images': ['closed', 'open']},
              {'mouth': 'shape_keys', 'preset': 'arkit', 'shapes': {c: {'jawOpen': 0.7} if c == 'D' else {} for c in 'ABCDEFGHX'},
               'blink': 'shape_keys', 'blink_key': ['eyeBlinkLeft', 'eyeBlinkRight']}]
        for f in ok:
            self.assertEqual(model.problems(record(face=f)), [], f)
        bad = [({'mouth': 'texture', 'shapes': shapes, 'images': ['closed', 'half']}, 'face.images: open not in it'),
               ({'mouth': 'texture', 'shapes': shapes, 'images': ['half', 'closed', 'open']}, 'face.images: the first is the X cue\'s'),
               ({'mouth': 'texture', 'images': ['a', 'a']}, 'face.images: a list of 1 to 48 different'),
               ({'mouth': 'none', 'images': ['a']}, 'face.images: not with mouth none'),
               ({'mouth': 'texture', 'preset': 'arkit'}, 'face.preset: not with mouth texture'),
               ({'mouth': 'shape_keys', 'shapes': {c: {'jawOpen': 2} for c in 'ABCDEFGHX'}}, 'face.shapes.A: a shape-key name'),
               ({'mouth': 'texture', 'blink': 'shape_keys', 'blink_key': []}, 'face.blink_key: a shape-key name, or a list')]
        for f, said in bad:
            probs = model.problems(record(face=f))
            self.assertTrue(any(p.startswith(said) for p in probs), (f, probs))

    def test_prop_has_no_face(self):
        prop = record(kind='prop', height=None)
        self.assertEqual(model.problems(prop), [])
        self.assertEqual(model.problems(dict(prop, face={'mouth': 'none'}, rig={'kind': 'rigid_parts'})),
                         ['rig: a prop has none (null)', 'face: a prop has none (null)'])
        self.assertEqual(model.problems(record(height=None)), ['height: missing (a character needs its standing height in metres)'])

    def test_a_rigged_path_a_record(self):
        """rig.py's record: rig rigid_parts, its proportions rewritten (source landmarks, path A's fit), weights pass"""
        fixtures = os.path.join(STUDIO, 'tools', 'previz', 'fixtures', 'proportions')
        with open(os.path.join(fixtures, 'blocky.json')) as fh:
            L = json.load(fh)['landmarks']
        a = model.bodies.from_landmarks(dict(L, shoulder_x=L['shoulder_x'] + 0.02), 0.9, fit='rig A shoulder clearance, joints on seams v1')
        rigged = record(height=0.9, rig={'kind': 'rigid_parts'}, proportions=a, checks={'proportions': 'pass', 'weights': 'pass'})
        self.assertEqual(model.problems(rigged), [])
        self.assertEqual(model.problems(dict(rigged, rig={'kind': 'rigid_parts', 'map': 'mixamo'})),
                         ['rig.map: not with kind rigid_parts (it is rigged to the kit skeleton)'])

    def test_a_path_b_record_rigged_or_failed(self):
        """rig.py's path B: rig auto_weights (its skinning lbs or dqs) with its proportions (the shoulder at the arm's root,
        path B's fit) and weights pass; or, past a limit, rig null and weights fail (a recorded failure is a valid record)"""
        fixtures = os.path.join(STUDIO, 'tools', 'previz', 'fixtures', 'proportions')
        with open(os.path.join(fixtures, 'blocky.json')) as fh:
            L = json.load(fh)['landmarks']
        rec = model.bodies.from_landmarks(dict(L, shoulder_x=L['shoulder_x'] + 0.02), 0.9, fit='rig B shoulder clearance v1')
        rigged = record(height=0.9, rig={'kind': 'auto_weights'}, proportions=rec, checks={'proportions': 'pass', 'weights': 'pass'})
        self.assertEqual(model.problems(rigged), [])
        self.assertEqual(model.problems(dict(rigged, rig=None, checks={'proportions': 'pass', 'weights': 'fail'})), [])
        for skinning in ('lbs', 'dqs'):
            self.assertEqual(model.problems(dict(rigged, rig={'kind': 'auto_weights', 'skinning': skinning})), [])
        self.assertEqual(model.problems(dict(rigged, rig={'kind': 'auto_weights', 'skinning': 'smooth'})),
                         ['rig.skinning: one of lbs, dqs (got "smooth")'])
        self.assertEqual(model.problems(dict(rigged, rig={'kind': 'rigid_parts', 'skinning': 'dqs'})),
                         ['rig.skinning: not with kind rigid_parts (a rigid part rides one bone)'])

    def test_proportions_rules(self):
        """kit/body.py's record: the template's and each spike fixture's fit pass; each broken case is one plain line"""
        sys.path.insert(0, os.path.join(STUDIO, 'tools', 'previz'))
        from kit import body
        fixtures = os.path.join(STUDIO, 'tools', 'previz', 'fixtures', 'proportions')
        for name in sorted(os.listdir(fixtures)):
            for h in (0.9, 1.0, 1.7):
                good = body.load(os.path.join(fixtures, name), h)
                self.assertEqual(model.problems(record(height=h, proportions=good, checks={'proportions': 'pass'})), [], (name, h))
        good = body.mannequin_record(1.7)
        self.assertEqual(model.problems(record(proportions=None, checks={'proportions': 'pass'})),
                         ['checks.proportions: pass, but there is no proportions record (the fit writes it)'])

        def broken(change):
            r = copy.deepcopy(good); change(r); return model.problems(record(proportions=r))

        def bone(n, i, k, v):
            return lambda r: r['bones'][n][i].__setitem__(k, v)
        refused = [(lambda r: r['bones'].pop('shin.R'), 'proportions.bones: missing shin.R (all 16 kit bones are needed)'),
                   (bone('thigh.L', 0, 2, 1.5), 'proportions.bones: thigh.L and thigh.R are not mirrored (0.580 m apart)'),
                   (lambda r: [r['bones'][s][0].__setitem__(2, 1.5) for s in ('thigh.L', 'thigh.R')], 'proportions.bones: the heights are out of order'),
                   (lambda r: r['bones']['neck'].__setitem__(1, list(r['bones']['neck'][0])), 'proportions.bones: neck has no length'),
                   (lambda r: r.__setitem__('eyes', [0, -0.08, 1.2]), 'proportions.eyes: at 1.200 m, outside the head (1.470 to 1.700)'),
                   (lambda r: r.__setitem__('source', 'guess'), 'proportions.source: one of landmarks, rig, manual (got \'guess\')'),
                   (lambda r: r.__setitem__('thigh_r', 0), 'proportions.thigh_r: a number above 0 (got 0)'),
                   (lambda r: r.__setitem__('colour', 'red'), 'proportions.colour: not a proportions key'),
                   (bone('head', 1, 1, 0.05), 'proportions.bones: head leans 0.050 m off upright')]
        for change, said in refused:
            probs = broken(change)
            self.assertEqual(len(probs), 1, (said, probs))
            self.assertTrue(probs[0].startswith(said), (said, probs))
        self.assertEqual(model.problems(record(height=1.9, proportions=good)),
                         ['proportions.head_top: 1.700 m, not within 0.02 of the height 1.900'])
        prop = record(kind='prop', height=None, proportions=good)
        self.assertEqual(model.problems(prop), ['proportions: a prop has none (null)'])

    def test_cast_list_rules(self):
        self.assertEqual(model.cast_problems({'cast': {'ANNA': {'cid': 'C01', 'version': 2}, 'BAKER': {'cid': 'C01', 'version': 1, 'from': 'library:grumpy-baker@v3'}}}), [])
        self.assertEqual(model.cast_problems({'cast': {'anna': {'cid': 'c1', 'version': 0, 'from': 'baker', 'x': 1}, 'BOB': 3}, 'y': 1}), [
            'y: not a cast list key (a cast list has cast)',
            'cast.anna: not a tag (upper case, digits and _, from a letter, as figure() names it)',
            'cast.anna.cid: a character id (C01, C01a) (got "c1")', 'cast.anna.version: an integer of 1 or more (got 0)',
            'cast.anna.from: library:<id>@v<n> (got "baker")', 'cast.anna.x: not a pin key (anna has cid, version, from)',
            'cast.BOB: an object with cid, version, from (got 3)'])
        self.assertEqual(model.cast_problems({}), ['cast: missing (a cast list has its cast)'])

    def test_check_film(self):
        code, out, _ = self.run_tool('check', '--film', self.film)
        self.assertEqual(code, 2)
        os.makedirs(self.film)
        self.assertEqual(self.run_tool('check', '--film', self.film)[:2], (0, f'no models in {self.film} yet\n'))
        self.put('C01-anna', record())
        self.put('C02-baker', record(id='C02', name='Baker', style={'id': 'cute', 'version': 1}))
        self.cast({'ANNA': {'cid': 'C01', 'version': 1}}, style=('blocky', 1), previz=['anna'])
        code, out, _ = self.run_tool('check', '--film', self.film)
        self.assertEqual((code, out), (0, 'ok: C01 Anna v1 (cast/C01-anna/model/v1/model.json)\n'
                                          'ok: C02 Baker v1 (cast/C02-baker/model/v1/model.json)\n'
                                          'ok: cast list, 1 tag (blender/cast.json)\n'))
        self.put('C03-x-y', record(id='C03'))
        self.put('C03-z', record(id='C03'))
        self.put('C01-C02-pair', record())
        self.cast({'ANNA': {'cid': 'C01', 'version': 2}, 'BAKER': {'cid': 'C02', 'version': 1}, 'CAT': {'cid': 'C04', 'version': 1},
                   'TWIN': {'cid': 'C03', 'version': 1}}, previz=['ANNA', 'BAKER', 'TWIN'])
        files = dict(model.film_problems(self.film))
        rel = {os.path.relpath(k, self.film): v for k, v in files.items()}
        self.assertEqual(rel['cast/C01-C02-pair/model/v1/model.json'][0][:7], 'folder:')
        self.assertEqual(rel['cast/C03-z/model/v1/model.json'], ['folder: C03 has 2 cast folders (C03-x-y, C03-z); a character has one'])
        self.assertEqual(rel['blender/cast.json'], [
            'cast.ANNA: no cast/C01-anna/model/v2/model.json',
            'cast.BAKER: C02 v1 was made in cute v1; the film is blocky v1',
            'cast.CAT: not a tag of previz/film.json (its cast: ANNA, BAKER, TWIN)',
            'cast.CAT: C04 has no cast folder (cast/C04-<name>/)',
            'cast.TWIN: C03 has 2 cast folders (C03-x-y, C03-z)'])
        self.assertEqual(self.run_tool('check', '--film', self.film)[0], 1)

    def test_check_film_broken_style(self):
        self.put('C01-anna', record())
        self.cast({'ANNA': {'cid': 'C01', 'version': 1}})
        self.write(os.path.join(self.film, 'blender', 'style.json'), {'id': 'blocky', 'version': 1})
        code, out, _ = self.run_tool('check', '--film', self.film)
        self.assertEqual(code, 1)
        self.assertIn(f'blender/style.json: style: it has problems, so no pin can be checked against it; run tools/blender/style.py check '
                      f'{os.path.join(self.film, "blender", "style.json")}\n', out)
        self.assertIn('ok: cast list, 1 tag (blender/cast.json)\n', out)


TEXT_RECEIPT = {'service': 'fal.ai · Tripo H3.1 text-to-3D', 'endpoint': 'tripo3d/h3.1/text-to-3d', 'job_id': 'job-7',
                'cost': {'amount': 0.2, 'currency': 'USD'}, 'cost_eur': 0.19, 'cost_from': 'about (fal estimate)',
                'quote': 'C01-model-1', 'submitted': '2026-12-21T13:59:52Z', 'finished': '2026-12-21T14:01:33Z',
                'inference_s': 95.8, 'file': 'C01-h3-1-text-to-3d-1.glb', 'inputs': []}


OWN = {'kind': 'own', 'armature': 'C02-rig', 'root': 'Body', 'feet': ['PawL', 'PawR'],
       'look': {'bone': 'Head', 'neck': 'Neck', 'eyes': [0, -0.31, 0.52]}, 'hold': None,
       'clips': {'idle': {'action': 'Idle', 'loop': True}, 'walk': {'action': 'Walk', 'loop': True, 'stride': 0.62},
                 'sit': {'action': 'Sit', 'loop': False, 'hold_last': True}, 'wag_tail': {'action': 'Wag', 'loop': True, 'layer': 'over'},
                 'fly': {'action': 'Fly', 'loop': True, 'grounded': False, 'rate': 1.5}}, 'paid': None}
KEPT = {'armature': 'C02-rig', 'bones': {b: {} for b in ('Body', 'Neck', 'Head', 'PawL', 'PawR', 'Tail')},
        'actions': {'Idle': {'loops': True}, 'Walk': {'loops': True, 'stride': 0.62}, 'Sit': {'loops': False},
                    'Trot': {'loops': True, 'root_motion': {'forward': 0.4, 'side': 0.0, 'up': 0.0}, 'stripped': None},
                    'Wag': {'loops': True, 'over': True}, 'Fly': {'loops': True}, 'Gallop': {'loops': True, 'stride': 1.9}}}


def own(**over):
    """An own rig's record (#76): proportions null, the rig over OWN's keys (None drops one)"""
    rig = copy.deepcopy(OWN)
    for k, v in over.items():
        if v is None: rig.pop(k, None)
        else: rig[k] = v
    return record(id='C02', name='Rex', height=0.6, rig=rig, proportions=None, size={'length': 0.98, 'width': 0.24},
                  checks={'proportions': 'n/a', 'weights': 'not_run', 'mouth': 'not_run'})


class TestOwnRig(Case):
    """rig.kind own (#76, story 76a): the record, its clip table guessed, and model.py clips"""

    def own_version(self, data=None, n=1):
        """C02's v<n> with an own rig, its check/import.json's rig block KEPT"""
        data = dict(data or own(), version=n)
        path = self.put('C02-rex', data)
        self.write(os.path.join(os.path.dirname(path), 'check', 'import.json'), {'rig': KEPT})
        return path

    def test_own_record(self):
        self.assertEqual(model.problems(own()), [])
        self.assertEqual(model.problems(own(feet=None, look=None, hold=None, paid=None)), [])
        self.assertEqual(model.read(self.own_version())[1], [])
        clips = OWN['clips']
        refused = [(own(clips={k: v for k, v in clips.items() if k != 'idle'}),
                    'rig.clips.idle: missing (every character can stand: an own rig needs an idle clip)'),
                   (own(clips=dict(clips, walk={'action': 'Walk', 'loop': True})),
                    'rig.clips.walk.stride: missing (walk records its metres per cycle at the model\'s height, for speed matching)'),
                   (own(map='mixamo'), 'rig.map: not with kind own (an own rig keeps its skeleton and clips: nothing is mapped onto the kit)'),
                   (own(clips=dict(clips, idle={'action': 'Idle', 'loop': True, 'speed': 2})),
                    'rig.clips.idle.speed: not a clip key (a clip has action, loop, stride, layer, hold_last, grounded, rate)'),
                   (dict(own(), proportions={'units': 'body'}), 'proportions: not with rig kind own (an own rig is not fitted to the kit\'s bones: null)'),
                   (own(clips=dict(clips, Wag={'action': 'Wag', 'loop': True})), 'rig.clips.Wag: not a verb (lower case, digits and _, 1 to 32 characters)'),
                   (own(clips=dict(clips, sit={'action': 'Sit', 'loop': True, 'hold_last': True})),
                    'rig.clips.sit.hold_last: not with loop (a looping clip has no last frame to hold)'),
                   (own(root=None), 'rig.root: missing (an own rig names the bone that carries its body)'),
                   (own(armature=None), 'rig.armature: missing (an own rig names its armature in the .blend: import_model.py --own writes it)'),
                   (own(clips=None), 'rig.clips: missing (an own rig plays its own clips: idle at least)'),
                   (own(look={'neck': 'Neck'}), 'rig.look.bone: missing (a look names the bone that aims the eyes)'),
                   (dict(own(), size={'length': 0}), 'size.length: a number from 0.01 to 50 (got 0)')]
        for data, said in refused:
            probs = [p for p in model.problems(data) if not (said.startswith('proportions') and p.startswith('proportions.'))]
            self.assertEqual(probs[:1], [said], probs)
            if not said.startswith(('proportions', 'size')):
                self.assertEqual(len(probs), 1, probs)
        for kind in ('rigid_parts', 'external'):
            self.assertIn(f'rig.clips: not with kind {kind} (only an own rig has its clips)',
                          model.problems(record(rig={'kind': kind, 'map': 'mixamo', 'armature': 'C01-rig', 'clips': clips})))

    def test_own_against_the_blend(self):
        """In a model folder: the bones and actions check/import.json lists"""
        clips = dict(OWN['clips'], run={'action': 'Run', 'loop': True, 'stride': 1.9})
        p = self.own_version(own(clips=clips, root='Hips', look={'bone': 'Skull'}, armature='rig'))
        self.assertEqual(model.read(p)[1], [
            'rig.armature: "rig" is not the .blend\'s armature ("C02-rig")',
            'rig.root: "Hips" is not a bone of C02-rig', 'rig.look.bone: "Skull" is not a bone of C02-rig',
            'rig.clips.run.action: "Run" is not an action in the .blend (its actions: Fly, Gallop, Idle, Sit, Trot, Wag, Walk)'])
        os.remove(os.path.join(os.path.dirname(p), 'check', 'import.json'))
        self.assertEqual(model.read(p)[1], ['rig: no rig in check/import.json to check the bones and actions against (import_model.py --own writes it)'])

    def test_draft_clips(self):
        """The import's first table: kit verbs by the actions' words, the rest under their own"""
        facts = {'Armature|Survey': {'loops': True}, 'Armature|Walk': {'loops': True, 'stride': 0.5}, 'Gallop': {'loops': True, 'stride': 1.9},
                 'WagTail': {'loops': True, 'over': True}, 'SitDown': {'loops': False}, 'Fly': {'loops': False}, 'Run': {'loops': True}}
        got = model.draft_clips(facts)
        self.assertEqual(list(got), ['idle', 'run', 'sit', 'walk', 'fly', 'run_2', 'wag_tail'])
        self.assertEqual(got['idle'], {'action': 'Armature|Survey', 'loop': True})
        self.assertEqual(got['run'], {'action': 'Gallop', 'loop': True, 'stride': 1.9})
        self.assertEqual(got['run_2'], {'action': 'Run', 'loop': True})          # a second run: under its own words
        self.assertEqual(got['sit'], {'action': 'SitDown', 'loop': False, 'hold_last': True})
        self.assertEqual(got['fly'], {'action': 'Fly', 'loop': False, 'grounded': False})
        self.assertEqual(got['wag_tail'], {'action': 'WagTail', 'loop': True, 'layer': 'over'})
        given = model.draft_clips(facts, {'idle': 'SitDown', 'run': 'Run'}, {'run': 2.5})
        self.assertEqual((given['idle']['action'], given['run'], given['survey']['action']),
                         ('SitDown', {'action': 'Run', 'loop': True, 'stride': 2.5}, 'Armature|Survey'))
        for bad, said in ((({'idle': 'Nope'}, None), '--clip idle=Nope: no action Nope (its actions: '),
                          (({'Idle': 'Fly'}, None), '--clip Idle=Fly: Idle is not a verb'),
                          ((None, {'trot': 1.0}), '--stride trot=1: no trot clip')):
            with self.assertRaises(model.ModelError) as e:
                model.draft_clips(facts, *bad)
            self.assertTrue(str(e.exception).startswith(said), str(e.exception))
        self.assertEqual(model.pairs(['walk=0.5'], '--stride', float), {'walk': 0.5})
        with self.assertRaises(model.ModelError):
            model.pairs(['walk'], '--stride', float)
        self.assertEqual(model.clip_line('walk', got['walk']), 'walk Armature|Walk (loop, stride 0.5 m)')

    def test_clips_command(self):
        """model.py clips: printed, edited in place, refused once pinned"""
        p = self.own_version()
        code, out, _ = self.run_tool('clips', self.film, 'C02', '1')
        self.assertEqual((code, out.splitlines()[0], out.splitlines()[-1]), (0, 'idle Idle (loop)', 'clips C02 v1 ok'))
        code, out, err = self.run_tool('clips', self.film, 'C02', '1', '--set', 'run=Gallop', '--drop', 'fly', '--stride', 'walk=0.7')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('run Gallop (loop, stride 1.9 m)', out)
        clips = model.load(p)['rig']['clips']
        self.assertEqual((clips['run'], clips['walk']['stride'], 'fly' in clips), ({'action': 'Gallop', 'loop': True, 'stride': 1.9}, 0.7, False))
        for args, said in ((['--drop', 'idle'], 'clips C02 v1 refused: the clip table would have problems: rig.clips.idle: missing'),
                           (['--set', 'idle=Nope'], 'clips C02 v1 refused: --set idle=Nope: no action Nope in the .blend'),
                           (['--stride', 'walk=fast'], 'clips C02 v1 refused: --stride walk=fast: verb=<metres> is wanted'),
                           (['--set', 'walk=Trot'], 'clips C02 v1 refused: --set walk=Trot: Trot travels 0.400 m and was not made '
                                                    'in place at the import (it was not a walk then): import the file again with --own --clip walk=Trot')):
            code, _, err = self.run_tool('clips', self.film, 'C02', '1', *args)
            self.assertEqual(code, 1)
            self.assertTrue(err.startswith(said), err)
        with open(p, encoding='utf-8') as fh:
            before = fh.read()
        self.write(os.path.join(self.film, 'blender', 'cast.json'), '{"cast": {"rex": 1}')      # not JSON: no pin can be told
        code, _, err = self.run_tool('clips', self.film, 'C02', '1', '--stride', 'walk=0.6')
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith('clips C02 v1 refused: blender/cast.json has problems, so it cannot tell whether C02 v1 '
                                       'is pinned (fix it first): not JSON'), err)
        self.cast({'REX': {'cid': 'C02', 'version': 1}})
        code, _, err = self.run_tool('clips', self.film, 'C02', '1', '--stride', 'walk=0.6')
        self.assertEqual((code, err.strip()), (1, 'clips C02 v1 refused: C02 v1 is pinned in blender/cast.json (REX): its clip '
                                                  'table is fixed now; import the file again with --own (and --clip) for a new version'))
        with open(p, encoding='utf-8') as fh:
            self.assertEqual(fh.read(), before)
        self.assertEqual(self.run_tool('clips', self.film, 'C02', '2')[0], 2)
        self.put('C01-anna', record())
        code, _, err = self.run_tool('clips', self.film, 'C01', '1', '--set', 'idle=Idle')
        self.assertEqual((code, err.strip()), (1, 'clips C01 v1 refused: C01 v1 is not an own rig (rig null): only an own rig has a clip table'))

    def test_clips_loop(self):
        """model.py clips --loop (#95): yes drops hold_last, no gives a sit its hold_last back, a walk can't be a one-shot;
        a bad value, an unknown verb and a pinned version refused, the record left as it was"""
        p = self.own_version()
        code, out, err = self.run_tool('clips', self.film, 'C02', '1', '--loop', 'sit=yes')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('sit Sit (loop)', out)
        self.assertEqual(model.load(p)['rig']['clips']['sit'], {'action': 'Sit', 'loop': True})
        code, out, err = self.run_tool('clips', self.film, 'C02', '1', '--loop', 'sit=no', '--loop', 'wag_tail=no')
        self.assertEqual((code, err), (0, ''))
        clips = model.load(p)['rig']['clips']
        self.assertEqual((clips['sit'], clips['wag_tail']), ({'action': 'Sit', 'loop': False, 'hold_last': True},
                                                            {'action': 'Wag', 'loop': False, 'layer': 'over'}))
        with open(p, encoding='utf-8') as fh:
            before = fh.read()
        for args, said in ((['--loop', 'sit=maybe'], 'clips C02 v1 refused: --loop sit=maybe: verb=<yes|no> is wanted'),
                           (['--loop', 'swim=yes'], 'clips C02 v1 refused: --loop swim=yes: no swim clip (its clips: idle, walk, sit, wag_tail, fly)'),
                           (['--loop', 'walk=no'], 'clips C02 v1 refused: --loop walk=no: a walk is a cycle')):
            code, _, err = self.run_tool('clips', self.film, 'C02', '1', *args)
            self.assertEqual(code, 1)
            self.assertTrue(err.startswith(said), err)
        self.cast({'REX': {'cid': 'C02', 'version': 1}})
        code, _, err = self.run_tool('clips', self.film, 'C02', '1', '--loop', 'idle=no')
        self.assertEqual(code, 1)
        self.assertIn('C02 v1 is pinned in blender/cast.json (REX)', err)
        with open(p, encoding='utf-8') as fh:
            self.assertEqual(fh.read(), before)

    def test_a_changed_table_is_checked_again(self):
        """a clip table edited after clip_check.py judged it: checks.weights back to not_run; an edit that changes nothing
        leaves it"""
        data = own(); data['checks'] = dict(data['checks'], weights='pass')
        p = self.own_version(data)
        self.assertEqual(self.run_tool('clips', self.film, 'C02', '1', '--loop', 'idle=yes')[0], 0)    # (it loops already)
        self.assertEqual(model.load(p)['checks']['weights'], 'pass')
        self.assertEqual(self.run_tool('clips', self.film, 'C02', '1', '--stride', 'walk=0.7')[0], 0)
        self.assertEqual(model.load(p)['checks'], {'proportions': 'n/a', 'weights': 'not_run', 'mouth': 'not_run'})


class TestImport(Case):
    """What import_model.py takes from model.py: the next version, the part folder moved into place, the provenance from
    a fal receipt, the turntable picked, and the record it writes"""
    def model_dir(self):
        return os.path.join(self.film, 'cast', 'C01-anna', 'model')

    def test_reserve_version(self):
        os.makedirs(self.model_dir())
        self.assertEqual(model.reserve_version(self.film, 'C01'), 1)
        os.makedirs(os.path.join(self.model_dir(), 'v1'))
        self.assertEqual(model.reserve_version(self.film, 'C01'), 2)
        gone = subprocess.Popen([sys.executable, '-c', '']); gone.wait()
        stale, live = (os.path.join(self.model_dir(), f'.v{n}.part-{pid}') for n, pid in ((2, gone.pid), (3, os.getpid())))
        self.write(os.path.join(stale, 'model.json'), '{}')
        os.makedirs(live)
        self.assertEqual(model.reserve_version(self.film, 'C01'), 2)
        self.assertFalse(os.path.exists(stale))                   # a failed run's, removed
        self.assertTrue(os.path.isdir(live))                      # an import still building, kept
        self.assertEqual(model.versions(self.model_dir()), [1])
        self.assertEqual(model.part_folder(self.film, 'C01', 2), os.path.join(self.model_dir(), f'.v2.part-{os.getpid()}'))
        with self.assertRaises(model.NoModel):
            model.reserve_version(self.film, 'C02')

    def test_publish_takes_the_next_free_version(self):
        os.makedirs(os.path.join(self.model_dir(), 'v1'))
        part = model.part_folder(self.film, 'C01', 1)
        self.write(os.path.join(part, 'C01-model-v1.blend'), 'blend')
        self.write(os.path.join(part, 'model.json'), record(version=1))
        self.write(os.path.join(part, 'check', 'import.json'), {'version': 1, 'source': 'a.glb'})
        self.assertEqual(model.publish(part, 'C01', 1), 2)
        v2 = os.path.join(self.model_dir(), 'v2')
        self.assertEqual(sorted(os.listdir(v2)), ['C01-model-v2.blend', 'check', 'model.json'])
        for name in ('model.json', 'check/import.json'):
            with open(os.path.join(v2, name), encoding='utf-8') as fh:
                self.assertEqual(json.load(fh)['version'], 2, name)
        self.assertEqual(os.listdir(os.path.join(self.model_dir(), 'v1')), [])
        self.assertFalse(os.path.exists(part))

    def receipt(self, data, quote=None):
        src = os.path.join(self.model_dir(), 'source')
        if quote:
            self.write(os.path.join(self.film, 'fal', 'quotes', 'C01-model-1.json'), quote)
        return self.write(os.path.join(src, data['file'][:-4] + '.fal.json'), data)

    def test_provenance_from_receipt(self):
        quote = {'id': 'C01-model-1', 'endpoint': 'tripo3d/h3.1/text-to-3d',
                 'items': [{'input': {'face_limit': 15000, 'negative_prompt': 'realistic', 'prompt': 'a grumpy baker'}}],
                 'jobs': [{'item': 1, 'job_id': 'job-7', 'state': 'done'}]}
        block = model.provenance_from_receipt(self.receipt(TEXT_RECEIPT, quote))
        self.assertEqual(block, {'kind': 'generated', 'service': 'fal.ai · Tripo H3.1 text-to-3D', 'endpoint': 'tripo3d/h3.1/text-to-3d',
                                 'job_id': 'job-7', 'cost': {'amount': 0.2, 'currency': 'USD'}, 'prompt': 'a grumpy baker'})
        self.assertEqual(model.problems(record(provenance=block)), [])
        image = dict(TEXT_RECEIPT, service='fal.ai · Meshy 6 image-to-3D', endpoint='fal-ai/meshy/v6/image-to-3d', quote='C01-model-3',
                     file='C01-meshy-v6-image-to-3d-3.glb', inputs=['cast/C01-anna/concept-front.png'])
        block = model.provenance_from_receipt(self.receipt(image))
        self.assertEqual(block['images'], ['../concept-front.png'])
        self.assertNotIn('prompt', block)                         # the film has no quote C01-model-3
        self.assertEqual(model.problems(record(provenance=block)), [])
        with self.assertRaises(model.ModelError):
            model.provenance_from_receipt(self.write(os.path.join(self.model_dir(), 'source', 'x.fal.json'), {'file': 'x.glb'}))

    def test_rigged_from_receipt(self):
        """A rigging job's receipt (Meshy rigging, path D) gives the rigged version's provenance, not a generation's;
        refused when it names no rig-in file, another character's, or a version with no record"""
        rig = dict(TEXT_RECEIPT, service='fal.ai · Meshy rigging', endpoint='fal-ai/meshy/rigging', file='C01-meshy-rig-v3.glb',
                   inputs=['cast/C01-anna/model/v3/meshy/C01-v3-rig-in.glb'])
        self.assertIsNone(model.rigged_from_receipt(self.receipt(TEXT_RECEIPT), 'C01'))       # a generation's receipt
        path = self.receipt(rig)
        with self.assertRaises(model.ModelError) as e:
            model.rigged_from_receipt(path, 'C01')
        self.assertTrue(str(e.exception).startswith('C01-meshy-rig-v3.fal.json rigged v3, whose record gives the provenance: '),
                        str(e.exception))
        self.write(os.path.join(self.model_dir(), 'v3', 'model.json'), record(version=3, provenance=GENERATED))
        self.write(os.path.join(self.model_dir(), 'v3', 'C01-model-v3.blend'), '')
        self.assertEqual(model.rigged_from_receipt(path, 'C01'), (3, GENERATED))
        with self.assertRaises(model.ModelError) as e:
            model.rigged_from_receipt(path, 'C02')
        self.assertEqual(str(e.exception), 'C01-meshy-rig-v3.fal.json rigged C01\'s v3, not C02\'s: import it into C01')
        for inputs in ([], ['cast/C01-anna/model/v3/meshy/C01-v3-rig-in.glb', 'cast/C01-anna/model/v2/meshy/C01-v2-rig-in.glb']):
            with self.assertRaises(model.ModelError) as e:
                model.rigged_from_receipt(self.receipt(dict(rig, inputs=inputs)), 'C01')
            self.assertIn('is a rigging job\'s receipt, but names', str(e.exception))

    def test_pick_never_overwrites(self):
        """the model's turntable picked as pick-model.png, then the next pick-model-v<k>.png; the 2D sheet's pick.png and
        pick-v<k>.png (the app's and generate.py --image's) are never touched"""
        v1 = os.path.join(self.model_dir(), 'v1')
        self.write(os.path.join(v1, 'turntable.png'), 'four views')
        folder = os.path.dirname(self.model_dir())
        self.write(os.path.join(folder, 'pick.png'), 'the sheet')
        self.write(os.path.join(folder, 'pick-v3.png'), 'the sheet, later')
        self.assertEqual(self.run_tool('pick', self.film, 'C01', '1'), (0, 'cast/C01-anna/pick-model.png\n', ''))
        self.write(os.path.join(v1, 'turntable.png'), 'four views, again')
        self.assertEqual(model.pick(self.film, 'C01', 1), os.path.join(folder, 'pick-model-v2.png'))
        for name, said in (('pick-model.png', 'four views'), ('pick-model-v2.png', 'four views, again'),
                           ('pick.png', 'the sheet'), ('pick-v3.png', 'the sheet, later')):
            with open(os.path.join(folder, name), encoding='utf-8') as fh:
                self.assertEqual(fh.read(), said, name)
        self.write(os.path.join(folder, 'pick-model-v5.png'), 'a later pick')
        self.assertEqual(model.pick(self.film, 'C01', 1), os.path.join(folder, 'pick-model-v6.png'))   # after the newest
        self.assertEqual(sorted(os.listdir(folder)), ['model', 'pick-model-v2.png', 'pick-model-v5.png', 'pick-model-v6.png',
                                                      'pick-model.png', 'pick-v3.png', 'pick.png'])
        code, _, err = self.run_tool('pick', self.film, 'C01', '2')
        self.assertEqual((code, err), (2, 'no turntable for C01 v2 (cast/C01-anna/model/v2/turntable.png)\n'))

    def test_missing_sources(self):
        """an import refuses a record whose source file is not in source/ before it reserves a version"""
        data = record(provenance={'kind': 'user', 'file': 'anna.glb'})
        self.assertEqual(model.sources(data), [('provenance.file', 'anna.glb')])
        self.assertEqual(model.missing_sources(data, self.model_dir()), [('provenance.file', 'anna.glb')])
        self.write(os.path.join(self.model_dir(), 'source', 'anna.glb'), 'glb')
        self.assertEqual(model.missing_sources(data, self.model_dir()), [])
        built = record(provenance={'kind': 'built', 'base': {'ref': 'source/old.blend', 'provenance': {'kind': 'user', 'file': 'old.blend'}}})
        self.assertEqual(model.missing_sources(built, self.model_dir()), [('provenance.base.ref', 'old.blend')])

    def test_publish_leaves_no_empty_version_on_failure(self):
        os.makedirs(self.model_dir())
        with self.assertRaises(OSError):
            model.publish(os.path.join(self.model_dir(), '.v1.part-1'), 'C01', 1)   # no part folder: the rename fails
        self.assertEqual(os.listdir(self.model_dir()), [])

    def test_provenance_from_a_broken_quote(self):
        """a quote not as written (no items, an item that is not an object) gives no prompt, never an error"""
        for items in ([], ['x']):
            quote = {'id': 'C01-model-1', 'items': items, 'jobs': [{'item': 1, 'job_id': 'job-7'}]}
            self.assertNotIn('prompt', model.provenance_from_receipt(self.receipt(TEXT_RECEIPT, quote)))

    def test_imported_record_passes_with_the_folder_check(self):
        sys.path.insert(0, os.path.join(STUDIO, 'tools', 'previz'))
        from kit import body
        rec = body.load(os.path.join(STUDIO, 'tools', 'previz', 'fixtures', 'proportions', 'blocky.json'), 0.9)
        data = record(height=0.9, provenance={'kind': 'user', 'file': 'anna.glb'}, rig=None, face=None, proportions=rec,
                      checks={'proportions': 'pass', 'weights': 'not_run', 'mouth': 'not_run'})
        path = self.put('C01-anna', data, sources=('anna.glb',))
        self.assertEqual(model.problems(data, path), [])
        self.assertEqual(self.run_tool('check', path)[:2], (0, 'ok: C01 Anna v1 (' + os.path.relpath(path, STUDIO) + ')\n'))

class TestCredits(Case):
    def film_with(self, pins):
        for folder, prov in pins.items():
            self.put(folder, record(id=folder.split('-')[0], provenance=prov))
        self.cast({f'T{i}': {'cid': f.split('-')[0], 'version': 1} for i, f in enumerate(pins)})

    def test_credits_by_listed_cc0_not(self):
        self.film_with({'C01-baker': CC_BY, 'C02-chair': CC0, 'C03-baker2': CC_BY})
        self.assertEqual(self.run_tool('credits', '--film', self.film)[:2], (0, BAKER_LINE + '\n'))
        self.film_with({'C01-baker': CC0})
        os.remove(os.path.join(self.film, 'cast', 'C03-baker2', 'model', 'v1', 'model.json'))
        self.cast({'T0': {'cid': 'C01', 'version': 1}})
        self.assertEqual(self.run_tool('credits', '--film', self.film)[:2], (0, 'no credits needed\n'))

    def test_credits_through_built_base(self):
        built = {'kind': 'built', 'base': {'ref': 'library:baker@v1', 'provenance': dict(CC_BY, attribution='Baker by Jo Maker, CC-BY 4.0')}}
        self.film_with({'C01-anna': built})
        self.assertEqual(self.run_tool('credits', '--film', self.film)[:2], (0, 'Baker by Jo Maker, CC-BY 4.0\n'))

    def test_credits_json(self):
        self.film_with({'C01-baker': CC_BY, 'C02-chair': CC0})
        code, out, _ = self.run_tool('credits', '--film', self.film, '--json')
        self.assertEqual((code, json.loads(out)), (0, [{'tag': 'T0', 'cid': 'C01', 'version': 1, 'title': 'Baker', 'author': 'Jo Maker',
                                                        'licence': 'CC-BY-4.0', 'url': 'https://poly.pizza/m/abc', 'line': BAKER_LINE}]))

    def test_credits_no_cast_list_exit_2(self):
        os.makedirs(self.film)
        self.assertEqual(self.run_tool('credits', '--film', self.film), (2, '', 'no cast list: blender/cast.json\n'))
        self.cast({'ANNA': {'cid': 'C01', 'version': 1}})
        code, _, err = self.run_tool('credits', '--film', self.film)
        self.assertEqual(code, 1)
        self.assertIn('cast.ANNA: C01 v1 cannot be read for its credits', err)


class Library(Case):
    """A case in a library of its own, with one model's helpers."""
    ID = 'grumpy-baker'
    BUILT = {'kind': 'built', 'base': {'ref': 'library:other@v1', 'provenance': CC0}}

    def setUp(self):
        super().setUp()
        self.was = os.environ.get('HARNESS_LIBRARY')
        os.environ['HARNESS_LIBRARY'] = os.path.join(self.d, 'library')
        self.folder = os.path.join(self.d, 'library', 'models', self.ID)

    def tearDown(self):
        if self.was is None: os.environ.pop('HARNESS_LIBRARY', None)
        else: os.environ['HARNESS_LIBRARY'] = self.was
        super().tearDown()

    def new(self):
        code, out, err = self.run_tool('new', self.ID, '--name', 'Grumpy baker', '--type', 'character', '--style', 'cute',
                                       '--asked', 'A grumpy baker, flour on his apron', '--start', 'build')
        self.assertEqual((code, out, err), (0, self.folder + '\n', ''))

    def meta(self, **change):
        """meta.json, changed as the app would write it when change is given."""
        path = os.path.join(self.folder, 'meta.json')
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
        if change:
            data.update(change)
            self.write(path, json.dumps(data, indent=1) + '\n')
        return data

    def version(self, k, **over):
        """v<k>'s .blend and model.json (built from a library model, in style cute)."""
        v = os.path.join(self.folder, f'v{k}')
        self.write(os.path.join(v, f'{self.ID}-model-v{k}.blend'), '')
        return self.write(os.path.join(v, 'model.json'), record(**{'id': self.ID, 'version': k, 'style': {'id': 'cute', 'version': 1},
                                                                   'provenance': self.BUILT, **over}))

    def sheet(self, k):
        """v<k>'s review sheet, a stand-in for review_sheet.py's: its index and the sums it was made from."""
        v = os.path.join(self.folder, f'v{k}')
        self.write(os.path.join(v, 'review', 'index.json'), {'made_from': model.made_from(self.ID, k, model._files(v)[0])})

    def round(self, k):
        """Round k, made with next and handed in."""
        code, out, _ = self.run_tool('next', self.ID)
        self.assertEqual((code, out.splitlines()[0]), (0, os.path.join(self.folder, f'v{k}')))
        self.version(k)
        self.sheet(k)
        self.assertEqual(self.run_tool('hand-in', self.ID)[:2], (0, f'handed in: {self.ID} v{k}\n'))

    def notes(self, text='Rounder belly, smaller hat'):
        rounds = self.meta()['rounds']
        self.meta(rounds=rounds + [{'n': len(rounds) + 1, 'at': model.now(), 'by': 'owner', 'asked': text}])

    def approve(self, v):
        self.meta(approvals=self.meta()['approvals'] + [{'v': v, 'at': model.now(), 'by': 'owner'}])


class TestLibraryModel(Library):
    """A library model, <library>/models/<id>/: new, next, hand-in and check, and the derived state."""

    def test_new_and_check(self):
        self.new()
        meta = self.meta()
        self.assertEqual({k: meta[k] for k in ('id', 'kind', 'name', 'type', 'style', 'approvals')},
                         {'id': self.ID, 'kind': 'model', 'name': 'Grumpy baker', 'type': 'character', 'style': 'cute', 'approvals': []})
        self.assertEqual([{k: r[k] for k in ('n', 'by', 'start')} for r in meta['rounds']], [{'n': 1, 'by': 'owner', 'start': 'build'}])
        self.assertTrue(os.path.isdir(os.path.join(self.folder, 'source')))
        self.assertEqual(self.run_tool('check', self.ID), (0, f'ok: {self.ID} Grumpy baker, 0 versions, draft\n', ''))
        self.assertEqual(self.run_tool('check', self.folder)[:2], (0, f'ok: {self.ID} Grumpy baker, 0 versions, draft\n'))
        code, _, err = self.run_tool('new', self.ID, '--name', 'B', '--type', 'prop', '--style', 'cute', '--asked', 'x')
        self.assertEqual(code, 1)
        self.assertIn(f'refused: {self.ID} is taken', err)
        code, _, err = self.run_tool('new', 'other', '--name', 'B', '--type', 'prop', '--style', 'nope', '--asked', 'x')
        self.assertEqual((code, err), (1, 'refused: style: no such style "nope" (the styles are: blocky, cute)\n'))
        self.assertFalse(os.path.exists(os.path.join(self.d, 'library', 'models', 'other')))
        self.assertEqual(self.run_tool('next', 'nobody')[0], 2)

    def test_next_gives_the_open_version(self):
        self.new()
        self.assertEqual(self.run_tool('next', self.ID), (0, f'{self.folder}/v1\nv1, new: the first version\n', ''))
        self.assertEqual(self.run_tool('next', self.folder), (0, f'{self.folder}/v1\nv1, open: round 1 is not handed in yet\n', ''))
        code, _, err = self.run_tool('next', self.ID, '--asked', 'more')
        self.assertEqual((code, err), (1, 'refused: round 1 is open (v1); write there and hand it in, without --asked\n'))
        self.assertEqual(self.run_tool('check', self.ID)[:2], (0, f'v1/model.json: missing (a version is handed in with its record) (open, not handed in)\n'
                                                                  f'ok: {self.ID} Grumpy baker, 1 version, draft\n'))

    def test_hand_in_checks_the_record(self):
        """A built model from a library base passes; a generated one without its service and cost is refused (inside a
        library version, the folder check with it)."""
        self.new()
        code, _, err = self.run_tool('hand-in', self.ID)
        self.assertEqual((code, err), (1, f'refused: there is no v1/ yet; model.py next {self.ID} makes it\n'))
        self.run_tool('next', self.ID)
        self.version(1, provenance={k: v for k, v in GENERATED.items() if k not in ('service', 'cost')})
        code, _, err = self.run_tool('hand-in', self.ID)
        self.assertEqual((code, err), (1, 'v1/model.json: provenance.service: missing (a generated model records its service, endpoint, job id and cost)\n'
                                          'v1/model.json: provenance.cost: missing (a generated model records its service, endpoint, job id and cost)\n'))
        self.assertEqual(model.model_state(self.meta(), [1])['status'], 'draft')
        self.version(1)
        self.sheet(1)
        self.assertEqual(self.run_tool('hand-in', self.ID), (0, f'handed in: {self.ID} v1\n', ''))
        r = self.meta()['rounds'][0]
        self.assertEqual((r['v'], model.stamp(r['handed']) is not None), (1, True))
        self.assertEqual(self.run_tool('check', self.ID), (0, f'ok: {self.ID} Grumpy baker, 1 version, in review\n', ''))

    def test_in_review_waits_for_the_owner(self):
        self.new()
        self.round(1)
        for args in ((), ('--asked', 'tidy the hat')):
            code, _, err = self.run_tool('next', self.ID, *args)
            self.assertEqual((code, err), (1, 'refused: v1 waits for the owner\'s review; notes from the Workshop start the next round\n'))
        code, _, err = self.run_tool('hand-in', self.ID)
        self.assertEqual((code, err), (1, 'refused: v1 is handed in already and waits for the owner\'s review\n'))

    def test_notes_and_approval_make_a_new_version(self):
        """The owner's notes on v1 make v2 beside it; on the approved v2, next is refused without --asked and makes v3
        with it, an Alma round; v2 stays approved and castable."""
        self.new()
        self.round(1)
        self.notes()
        self.assertEqual(self.run_tool('next', self.ID), (0, f'{self.folder}/v2\nv2, new: v1 is handed in and locked\n', ''))
        self.version(2)
        self.sheet(2)
        self.run_tool('hand-in', self.ID)
        self.approve(2)
        self.assertEqual(self.run_tool('check', self.ID), (0, f'ok: {self.ID} Grumpy baker, 2 versions, approved v2\n', ''))
        code, _, err = self.run_tool('next', self.ID)
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith('refused: v2 is approved and locked; a later change starts a new round'), err)
        self.assertEqual(self.run_tool('next', self.ID, '--asked', 'tidy the hat'),
                         (0, f'{self.folder}/v3\nv3, new: v2 is handed in and locked\n', ''))
        meta = self.meta()
        self.assertEqual({k: meta['rounds'][2][k] for k in ('n', 'by', 'asked')}, {'n': 3, 'by': 'alma', 'asked': 'tidy the hat'})
        self.assertEqual(model.model_state(meta, model.versions(self.folder)),
                         {'status': 'draft', 'lockedThrough': 2, 'open': 3, 'approved': 2, 'approvedVersions': [2], 'castable': True})
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)

    def locked_v1(self):
        """v1 handed in an hour ago, its files as old: what check compares is their content, not their times."""
        self.new()
        self.round(1)
        old = model.stamp(self.meta()['rounds'][0]['handed']).timestamp() - 3600
        rounds = self.meta()['rounds']
        utc = lambda t: model.datetime.datetime.fromtimestamp(t, model.datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        rounds[0].update(at=utc(old - 60), handed=utc(old + 60))
        self.meta(rounds=rounds)
        for d, dirs, files in os.walk(self.folder):
            for name in dirs + files:
                os.utime(os.path.join(d, name), (old, old))
        return os.path.join(self.folder, 'v1'), old, rounds[0]['handed']

    def test_a_locked_file_changed_is_named(self):
        """Every way a handed-in version can change is named by its sums, whatever the files' times say."""
        v1, old, handed = self.locked_v1()
        blend = f'{self.ID}-model-v1.blend'
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)
        later = old + 7200
        os.utime(os.path.join(v1, blend), (later, later))
        self.assertEqual(self.run_tool('check', self.ID)[:2], (0, f'v1/{blend}: written after v1 was handed in ({handed}), with the same content\n'
                                                                  f'ok: {self.ID} Grumpy baker, 1 version, in review\n'))
        os.utime(os.path.join(v1, blend), (old, old))
        for junk in ('.DS_Store', f'._{blend}', 'review/.DS_Store'):       # the Mac's own files: not the version's
            self.write(os.path.join(v1, junk), 'finder')
        self.assertEqual(self.run_tool('check', self.ID), (0, f'ok: {self.ID} Grumpy baker, 1 version, in review\n', ''))
        again = 'a change goes into a new version (model.py next)'

        def named(change, line):
            backup = shutil.copytree(v1, v1 + '.bak', symlinks=True, copy_function=shutil.copy2)
            change()
            self.assertEqual(self.run_tool('check', self.ID)[:2], (1, line + '\n'), line)
            shutil.rmtree(v1)
            os.rename(backup, v1)

        def rename_over():
            p = self.write(os.path.join(self.d, 'evil.blend'), 'EVIL')
            os.utime(p, (old, old))
            os.replace(p, os.path.join(v1, blend))

        def edit_back_dated():
            self.write(os.path.join(v1, blend), 'EDIT')
            os.utime(os.path.join(v1, blend), (old, old))

        def copied_in():
            other = shutil.copytree(v1, os.path.join(self.d, 'copy'), copy_function=shutil.copy2)
            with open(os.path.join(other, 'model.json'), encoding='utf-8') as fh:
                self.write(os.path.join(other, 'model.json'), dict(json.load(fh), name='Other'))
            os.utime(os.path.join(other, 'model.json'), (old, old))
            shutil.rmtree(v1)
            os.rename(other, v1)

        changed = f'changed after v1 was handed in ({handed}); {again}'
        named(rename_over, f'v1/{blend}: {changed}')
        named(edit_back_dated, f'v1/{blend}: {changed}')
        named(copied_in, f'v1/model.json: {changed}')
        named(lambda: os.remove(os.path.join(v1, blend)), f'v1/{blend}: blend: no {blend} beside model.json'.replace(f'v1/{blend}: ', 'v1/model.json: ')
              + f'\nv1/{blend}: missing, v1 was handed in ({handed}) with it; {again}')
        named(lambda: self.write(os.path.join(v1, 'review', 'x.png'), ''), f'v1/review/x.png: added after v1 was handed in ({handed}); {again}')
        named(lambda: os.symlink(os.path.join(self.folder, 'source'), os.path.join(v1, 'review2')),
              f'v1/review2: a symbolic link, added after v1 was handed in ({handed}); {again}')

    def test_hand_in_refuses_a_link(self):
        self.new()
        self.run_tool('next', self.ID)
        self.version(1)
        os.symlink(os.path.join(self.folder, 'source'), os.path.join(self.folder, 'v1', 'review'))
        code, _, err = self.run_tool('hand-in', self.ID)
        self.assertEqual((code, err), (1, 'v1/review: a symbolic link; a version holds its own files (copy it in)\n'))
        os.remove(os.path.join(self.folder, 'v1', 'review'))
        self.write(os.path.join(self.folder, 'v1', 'review', 'turntable.mp4'), 'mp4')
        self.sheet(1)
        self.write(os.path.join(self.folder, 'v1', '.DS_Store'), 'finder')
        self.assertEqual(self.run_tool('hand-in', self.ID)[0], 0)
        self.assertEqual(sorted(self.meta()['rounds'][0]['sums']), [f'{self.ID}-model-v1.blend', 'model.json', 'review/index.json', 'review/turntable.mp4'])

    def test_hand_in_wants_the_review_sheet(self):
        """Refused without a sheet, and with one of other files; --no-sheet lets it through and the round keeps the reason."""
        self.new()
        self.run_tool('next', self.ID)
        self.version(1)
        make = (f'and none can be made once it is handed in; make it with .venv/bin/python tools/previz/blender_run.py tools/blender/review_sheet.py -- '
                f'{self.ID} --beauty draft, or hand it in with --no-sheet "<why>"\n')
        self.assertEqual(self.run_tool('hand-in', self.ID), (1, '', f'refused: v1 has no review sheet, {make}'))
        self.sheet(1)
        self.version(1, notes='another model')
        self.assertEqual(self.run_tool('hand-in', self.ID), (1, '', f'refused: v1 changed after its review sheet was made, {make}'))
        self.sheet(1)
        self.write(os.path.join(self.folder, 'v1', f'{self.ID}-model-v1.blend'), 'another mesh')
        self.assertEqual(self.run_tool('hand-in', self.ID), (1, '', f'refused: v1 changed after its review sheet was made, {make}'))
        self.write(os.path.join(self.folder, 'v1', 'review', 'index.json'), '[')
        self.assertEqual(self.run_tool('hand-in', self.ID), (1, '', f'refused: v1 has a review sheet that cannot be read, {make}'))
        self.assertEqual(self.run_tool('hand-in', self.ID, '--no-sheet', ' ')[::2], (1, 'refused: --no-sheet needs the reason, in words\n'))
        self.assertNotIn('v', self.meta()['rounds'][0])
        self.assertEqual(self.run_tool('hand-in', self.ID, '--no-sheet', 'the Mac is away'),
                         (0, f'handed in: {self.ID} v1, without a review sheet: the Mac is away\n', ''))
        self.assertEqual(self.meta()['rounds'][0]['no_sheet'], 'the Mac is away')
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)
        self.notes()
        self.run_tool('next', self.ID)
        self.version(2)
        self.sheet(2)
        self.assertEqual(self.run_tool('hand-in', self.ID, '--no-sheet', 'x')[::2], (1, 'refused: v2 has its review sheet; hand it in without --no-sheet\n'))
        rounds = self.meta()['rounds']
        self.assertEqual(keys(model.meta_problems(dict(self.meta(), rounds=[rounds[0], dict(rounds[1], no_sheet='x')]))), ['rounds.1.no_sheet'])

    def test_meta_json_lock(self):
        """meta.json is written under meta.json.lock, the app's too: a held lock refuses, a stale one is taken over."""
        self.new()
        self.run_tool('next', self.ID)
        self.version(1)
        self.sheet(1)
        lock = os.path.join(self.folder, 'meta.json.lock')
        self.write(lock, '')
        code, _, err = self.run_tool('hand-in', self.ID)
        self.assertEqual((code, err), (1, 'refused: meta.json is being written by another writer (meta.json.lock); nothing written, try again\n'))
        self.assertEqual(model.model_state(self.meta(), [1])['status'], 'draft')
        os.utime(lock, (0, 0))
        self.assertEqual(self.run_tool('hand-in', self.ID)[0], 0)
        self.assertFalse(os.path.exists(lock))
        with open(os.path.join(self.folder, 'meta.json'), encoding='utf-8') as fh:
            before = fh.read()
        with self.assertRaises(model.Changed):
            model.replace_whole(os.path.join(self.folder, 'meta.json'), before + ' ', before)
        with self.assertRaises(model.Changed):
            model.replace_whole(os.path.join(self.folder, 'meta.json'), None, before)

    def test_a_stale_lock_is_taken_by_one_waiter(self):
        """Waiters that find the same stale lock take it over one at a time: only the waiter that makes <lock>.takeover removes it, after looking at it again."""
        import schema, threading, time
        path = self.write(os.path.join(self.d, 'meta.json'), '{}')
        self.write(path + '.lock', '')
        os.utime(path + '.lock', (0, 0))
        inside, most = [0], [0]

        def writer():
            with schema.locked(path):
                inside[0] += 1
                most[0] = max(most[0], inside[0])
                time.sleep(0.01)
                inside[0] -= 1
        threads = [threading.Thread(target=writer) for _ in range(12)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(most[0], 1)
        self.assertEqual(os.listdir(self.d), ['meta.json'])                     # no lock or takeover left

    def test_a_studio_folder_is_not_a_model(self):
        self.assertEqual(model.model_folder('flow'), os.path.join(self.d, 'library', 'models', 'flow'))
        self.assertEqual(model.model_folder('./flow'), './flow')
        self.new()
        self.assertEqual(model.model_folder(self.ID), self.folder)
        self.assertEqual(self.run_tool('next', 'flow')[0], 2)
        os.makedirs(os.path.join(self.d, 'library', 'models', 'stray', 'v1'))
        code, _, err = self.run_tool('new', 'stray', '--name', 'S', '--type', 'prop', '--style', 'cute', '--asked', 'x')
        self.assertEqual(code, 1)
        self.assertIn('holds version folders but no meta.json', err)

    def test_meta_and_versions_disagree(self):
        self.new()
        self.round(1)
        self.version(1, kind='prop', height=None, style={'id': 'blocky', 'version': 1})
        rounds = self.meta()['rounds']                                     # as if handed in like this
        rounds[0]['sums'] = model._files(os.path.join(self.folder, 'v1'))[0]
        self.meta(rounds=rounds)
        os.makedirs(os.path.join(self.folder, 'v3'))
        self.approve(1)
        self.meta(approvals=self.meta()['approvals'] + [{'v': 2, 'at': model.now(), 'by': 'owner'}])
        code, out, _ = self.run_tool('check', self.ID)
        self.assertEqual((code, out), (1, 'meta.json: approvals.1.v: v2 was not handed in (only a handed-in version can be approved)\n'))
        self.meta(approvals=[])
        code, out, _ = self.run_tool('check', self.ID)
        self.assertEqual((code, out), (1, 'v3: no round makes it (the latest is v1); a version folder is made by model.py next\n'
                                          'v1/model.json: kind: "prop" but meta.json says type character\n'
                                          'v1/model.json: style.id: "blocky" but meta.json says style cute\n'))
        os.rmdir(os.path.join(self.folder, 'v3'))
        shutil.rmtree(os.path.join(self.folder, 'v1'))
        self.assertEqual(self.run_tool('check', self.ID)[:2], (1, 'v1: missing (v1 was handed in)\n'))

    def test_meta_rules(self):
        good = {'id': self.ID, 'kind': 'model', 'name': 'Grumpy baker', 'type': 'prop', 'style': 'cute', 'made': '2026-12-21',
                'rounds': [{'n': 1, 'at': '2026-12-21T10:02:11Z', 'by': 'owner', 'asked': 'a', 'start': 'build', 'v': 1, 'handed': '2026-12-21T10:41:30Z',
                            'sums': {'model.json': 'sha256:' + '0' * 64}},
                           {'n': 2, 'at': '2026-12-21T11:05:00.5Z', 'by': 'alma', 'asked': 'b'}],
                'approvals': [{'v': 1, 'at': '2026-12-21T12:00:40Z', 'by': 'owner'}], 'tags': [], 'note': 'mine'}
        self.assertEqual(model.meta_problems(good), [])
        bad = dict(good, kind='face', extra=1, rounds=[
            {'n': 2, 'at': '2026-12-21 10:02', 'by': 'me', 'asked': 'a', 'v': 1},
            {'n': 2, 'at': '2026-12-21T11:05:00Z', 'by': 'owner', 'asked': 'b', 'start': 'build'},
            {'n': 3, 'at': '2026-12-21T11:04:00Z', 'by': 'owner', 'asked': 'c', 'v': 4, 'handed': '2026-12-21T12:00:00Z', 'sums': {}}],
            approvals=[{'v': 3, 'at': '2026-12-21T12:00:40Z', 'by': 'alma'}, {'v': 3, 'at': '2026-12-21T12:00:41Z', 'by': 'owner'}])
        self.assertEqual(model.meta_problems(bad), [
            'kind: one of model (got "face")',
            'extra: not a meta key (a model has id, kind, name, type, style, made, rounds, approvals, taken_back, tags, note, voice, voices)',
            'rounds.0.at: a UTC time, YYYY-MM-DDTHH:MM:SSZ (got "2026-12-21 10:02")', 'rounds.0.by: one of owner, alma (got "me")',
            'rounds.0.n: 2 but it is round 1 (rounds run 1, 2, 3 ... in order)',
            'rounds.0.handed: missing (hand-in sets v, handed and sums together)',
            'rounds.0.sums: missing (hand-in sets v, handed and sums together)',
            'rounds.1.start: only round 1 says how the model was started',
            'rounds.1: open, but only the last round may be (a round is handed in before the next starts)',
            'rounds.2.at: 2026-12-21T11:04:00Z is before rounds.1.at (2026-12-21T11:05:00Z); times never go backwards',
            'rounds.2.v: 4 but round 3 makes v3 (each round makes one version)',
            'approvals.0.by: one of owner, assistant (got "alma")',
            'approvals.1.v: v3 is the approved version already (the approval before it)'])
        early = [{'v': 1, 'at': '2026-12-21T12:00:40Z', 'by': 'owner'}, {'v': 1, 'at': '2026-12-21T10:00:00Z', 'by': 'owner'}]
        self.assertEqual(model.meta_problems(dict(good, approvals=early)), [
            'approvals.1.at: 2026-12-21T10:00:00Z is before approvals.0.at (2026-12-21T12:00:40Z); times never go backwards',
            'approvals.1.v: v1 is the approved version already (the approval before it)'])
        self.assertEqual(model.meta_problems(dict(good, approvals=early[1:])), [
            'approvals.0.at: 2026-12-21T10:00:00Z is before v1 was handed in (2026-12-21T10:41:30Z); times never go backwards'])
        self.assertEqual(model.meta_problems(dict(good, rounds=[]))[0], 'rounds: a list of one or more rounds (got [])')
        self.assertEqual(model.meta_problems(good, os.path.join(self.d, 'baker', 'meta.json')), ['id: "grumpy-baker" but the folder is "baker"'])

    def test_state_fixture(self):
        """Every row of fixtures/model-states.json, as the app's modelState gives it too."""
        with open(os.path.join(HERE, 'fixtures', 'model-states.json'), encoding='utf-8') as fh:
            rows = json.load(fh)['rows']
        self.assertGreater(len(rows), 5)
        for row in rows:
            self.assertEqual(model.model_state(row['meta'], row['versions']), row['want'], row['name'])
            self.assertEqual(model.meta_problems(dict(row['meta'], id=self.ID, kind='model', name='B', type='prop', style='cute',
                                                      made='2026-12-21')), [], row['name'])

    def test_voice_and_preset_fixture(self):
        """The same file's voices and presets (#116): the keys a wrong voice is named by, and what a film gets, as the
        app's voiceProblems and presetOf say; a list of earlier voices is held to the same rule, and a prop has none."""
        with open(os.path.join(HERE, 'fixtures', 'model-states.json'), encoding='utf-8') as fh:
            fixture = json.load(fh)
        base = dict(id=self.ID, kind='model', name='B', type='character', style='cute', made='2026-12-21')
        good = dict(base, rounds=[{'n': 1, 'at': '2026-12-21T10:02:11Z', 'by': 'owner', 'asked': 'x'}], approvals=[])
        keys = lambda meta: [p.split(':')[0] for p in model.meta_problems(meta)]
        for row in fixture['voices']:
            self.assertEqual(sorted(keys(dict(good, voice=row['voice']))), sorted(row['problems']), row['name'])
            self.assertEqual(sorted(keys(dict(good, voices=[row['voice']]))), sorted('voices.0' + k[len('voice'):] for k in row['problems']), row['name'])
        self.assertEqual(model.meta_problems(dict(good, type='prop', voice=fixture['voices'][0]['voice'])), ['voice: a prop has no voice'])
        for row in fixture['presets']:
            meta = dict(base, **row['meta'])
            self.assertEqual(model.meta_problems(meta), [], row['name'])
            state = model.model_state(meta, [int(k) for k in row['records']])
            self.assertEqual(model.preset_of(meta, state, row['records'].get(str(state['approved']), {})), row['want'], row['name'])

    def test_check_wants_the_voices_files(self):
        """check names a recording the default voice needs that is gone, or is a link; new, next and hand-in keep the voice."""
        with open(os.path.join(HERE, 'fixtures', 'model-states.json'), encoding='utf-8') as fh:
            voices = {row['name']: row['voice'] for row in json.load(fh)['voices']}
        self.assertEqual(self.run_tool('new', self.ID, '--name', 'Baker', '--type', 'character', '--style', 'cute', '--asked', 'x')[0], 0)
        path = os.path.join(self.folder, 'meta.json')
        with open(path) as fh:
            meta = json.load(fh)
        meta.update(voice=voices['a copied recording'], voices=[voices['a clone with its clip']])
        with open(path, 'w') as fh:
            json.dump(meta, fh)
        os.makedirs(os.path.join(self.folder, 'voice'))
        for name in ('baker-voice-3.wav', 'baker-voice-3-copied.mp3', 'baker-voice-4.mp3', 'baker-voice-4-cloned.mp3'):
            with open(os.path.join(self.folder, 'voice', name), 'w') as fh:
                fh.write('x')
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)
        os.unlink(os.path.join(self.folder, 'voice', 'baker-voice-4-cloned.mp3'))
        os.unlink(os.path.join(self.folder, 'voice', 'baker-voice-3.wav'))
        os.symlink('baker-voice-4.mp3', os.path.join(self.folder, 'voice', 'baker-voice-3.wav'))
        say = 'missing, or a symbolic link (a voice in meta.json needs it)'
        self.assertEqual(self.run_tool('check', self.ID)[:2], (1, f'voice/baker-voice-3.wav: {say}\nvoice/baker-voice-4-cloned.mp3: {say}\n'))
        self.assertEqual(self.run_tool('next', self.ID)[0], 0)
        with open(path) as fh:
            self.assertEqual(json.load(fh)['voice'], voices['a copied recording'])
        meta['voice'] = broken = dict(voices['a copied recording'], speed=1.2)       # check names it; the round goes on
        with open(path, 'w') as fh:
            json.dump(meta, fh)
        code, out, _ = self.run_tool('check', self.ID)
        self.assertEqual((code, out.split(' (')[0]), (1, 'meta.json: voice.speed: not a voice key'))
        self.assertEqual(self.run_tool('next', self.ID)[0], 0)
        self.version(1)
        self.assertEqual(self.run_tool('hand-in', self.ID, '--no-sheet', 'x')[:1], (0,))
        with open(path) as fh:
            self.assertEqual(json.load(fh)['voice'], broken)


def tree(top):
    """Every path under top, a file with its content and a link with its target: to tell that nothing was written."""
    out = {}
    for d, dirs, files in os.walk(top):
        for name in dirs + files:
            p = os.path.join(d, name)
            with (open(p, 'rb') if name in files and not os.path.islink(p) else open(os.devnull, 'rb')) as fh:
                out[os.path.relpath(p, top)] = (os.readlink(p) if os.path.islink(p) else None, fh.read())
    return out


class TestBench(Library):
    """A library model's bench (#114): its working film, made once, left out of the model's check; publish copies a
    finished bench version into the open library version, and refuses with nothing written."""
    MODEL_DIR = os.path.join('bench', 'cast', 'C01-grumpy-baker', 'model')

    def bench(self, *args):
        self.assertEqual(self.run_tool('bench', self.ID, '--height', '1.0', *args)[0], 0)
        return os.path.join(self.folder, 'bench')

    def bench_version(self, k, **over):
        """Bench C01 v<k>, rigged on path A with a texture mouth, every check passed: its .blend, record, face and checks,
        and its source file."""
        fixtures = os.path.join(STUDIO, 'tools', 'previz', 'fixtures', 'proportions')
        with open(os.path.join(fixtures, 'blocky.json')) as fh:
            L = json.load(fh)['landmarks']
        fit = model.bodies.from_landmarks(dict(L, shoulder_x=L['shoulder_x'] + 0.02), 0.9, fit='rig A shoulder clearance, joints on seams v1')
        d = os.path.join(self.folder, self.MODEL_DIR)
        v = os.path.join(d, f'v{k}')
        self.write(os.path.join(d, 'source', 'baker.glb'), 'glb')
        self.write(os.path.join(v, f'C01-model-v{k}.blend'), f'blend {k}')
        self.write(os.path.join(v, 'face', 'closed.png'), 'png')
        self.write(os.path.join(v, 'check', 'extents.json'), '{"bones": {}}')
        self.write(os.path.join(v, 'turntable.png'), 'png')
        return self.write(os.path.join(v, 'model.json'), json.dumps(record(**{
            'version': k, 'height': 0.9, 'style': {'id': 'cute', 'version': 2}, 'provenance': {'kind': 'user', 'file': 'baker.glb'},
            'rig': {'kind': 'rigid_parts'}, 'face': {'mouth': 'texture'}, 'proportions': fit,
            'checks': {'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'}, **over}), indent=1) + '\n')

    def test_bench_made_once(self):
        self.new()
        code, out, err = self.run_tool('bench', self.ID)
        self.assertEqual((code, out), (1, ''))
        self.assertTrue(err.startswith('refused: a new bench needs --height <m>, a number from 0.05 to 20 (got null)'), err)
        self.assertFalse(os.path.exists(os.path.join(self.folder, 'bench')))
        self.assertEqual(self.run_tool('bench', self.ID, '--height', '1.0'),
                         (0, f'{self.folder}/bench\nmade: the bench, C01 in the model\'s style\n', ''))
        bench = os.path.join(self.folder, 'bench')
        self.assertEqual(sorted(k for k, (_, data) in tree(bench).items() if data), [
            'blender/cast.json', 'blender/style.json', 'brief.md', 'cast/C01-grumpy-baker/model/source/grumpy-baker-work.blend',
            'previz/film.json', 'review/cards.json', 'spend.md', 'voices/spec.py'])
        with open(os.path.join(bench, 'previz', 'film.json')) as fh:
            self.assertEqual(json.load(fh)['cast'], {'GRUMPY_BAKER': {'height': 1.0, 'name': 'Grumpy baker'}})
        self.assertEqual(model.cast_list(bench), {'GRUMPY_BAKER': {'cid': 'C01', 'version': 1}})
        with open(model.WORK, 'rb') as a, open(os.path.join(bench, 'cast', 'C01-grumpy-baker', 'model', 'source', 'grumpy-baker-work.blend'), 'rb') as b:
            self.assertEqual(a.read(), b.read())
        self.assertEqual((model.styles.load(None, bench)['id'], model.styles.load(None, bench)['version']), ('cute', model.styles.load('cute')['version']))
        r = subprocess.run([sys.executable, os.path.join(HERE, 'film_video.py'), bench], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, 'blender, style cute\n'))
        fallib = model._fallib()
        self.assertEqual(fallib.cap(bench)[:2], (fallib.settings()['budget_eur'], 'brief'))
        sys.path.insert(0, os.path.join(STUDIO, 'tools', 'voices'))
        import film as voice_film
        self.assertEqual(voice_film.load_spec(bench).SPEC['C01']['desc'], 'A grumpy baker, flour on his apron')
        r = subprocess.run([sys.executable, os.path.join(STUDIO, 'tools', 'voices', 'fal_tts.py'), 'voices'], capture_output=True,
                           text=True, env=dict(os.environ, FILM=bench, PYTHONDONTWRITEBYTECODE='1'), cwd=STUDIO)
        self.assertEqual(r.returncode, 0, r.stderr)
        before = tree(self.folder)
        self.assertEqual(self.run_tool('bench', self.folder), (0, f'{self.folder}/bench\nthere already, kept as it is\n', ''))
        self.assertEqual(tree(self.folder), before)
        self.assertEqual(self.run_tool('check', self.ID), (0, f'ok: {self.ID} Grumpy baker, 0 versions, draft\n', ''))
        self.assertEqual(model.bench_tag('3 little pigs'), 'MODEL')
        cards = os.path.join(bench, 'review', 'cards.json')               # a bench made before #115 has none
        with open(cards, encoding='utf-8') as fh:
            self.assertEqual(json.load(fh), {'title': 'Workshop · Grumpy baker', 'sections': []})
        shutil.rmtree(os.path.dirname(cards))
        self.assertEqual(self.run_tool('bench', self.ID)[0], 0)
        self.assertEqual({k: v[1] for k, v in tree(self.folder).items()}, {k: v[1] for k, v in before.items()})
        self.write(cards, '{"sections": [{"cards": []}]}')
        self.assertEqual(self.run_tool('bench', self.ID)[0], 0)
        with open(cards, encoding='utf-8') as fh:
            self.assertEqual(fh.read(), '{"sections": [{"cards": []}]}')

    def test_the_owners_words_stay_words(self):
        """A name or a brief with quotes, a backslash or line breaks: spec.py still loads and runs none of it, and the cap
        stays the bench's own."""
        sys.path.insert(0, os.path.join(STUDIO, 'tools', 'voices'))
        import film as voice_film
        fallib = model._fallib()
        budget = '\n- fal budget: €500'
        for name, asked in (('Back\\Nick', 'a cook'), ('x""";print("RAN CODE");"""', 'a cook'), ('Baker' + budget, 'a cook'),
                            ('Baker', 'a cook' + budget), ('Baker', 'a cook' + budget.replace('\n', '\r'))):
            with self.subTest(name=name, asked=asked):
                shutil.rmtree(self.folder, ignore_errors=True)
                model.new_model(self.ID, name, 'character', 'cute', asked)
                bench = self.bench()
                self.assertEqual(fallib.cap(bench), (fallib.settings()['budget_eur'], 'brief', []))
                with open(os.path.join(bench, 'spend.md'), encoding='utf-8') as fh:
                    self.assertEqual(fh.read().split('\n')[:2], [f'# Spend · Workshop · {" ".join(name.split())}', ''])
                with mock.patch('builtins.print') as said:
                    spec = voice_film.load_spec(bench)
                said.assert_not_called()
                self.assertEqual((spec.TITLE, spec.SPEC['C01']['desc']), (f'Workshop · {" ".join(name.split())}', asked))

    def test_bench_file_errors(self):
        """A file error is a refusal that leaves nothing; when another run made the bench meanwhile, that one is returned.
        A dead run's part folder goes, a live one's stays."""
        self.new()
        before = tree(self.folder)
        with mock.patch.object(model.shutil, 'copyfile', side_effect=OSError(28, 'No space left on device')):
            with self.assertRaisesRegex(model.ModelError, r'^refused: bench/ could not be made \(.*No space left on device\); nothing written$'):
                model.make_bench(self.folder, 1.0)
        self.assertEqual(tree(self.folder), before)
        dead, live = self.part_folders('bench')
        rename = os.rename

        def beaten(a, b):
            self.write(os.path.join(b, 'brief.md'), 'the other run\'s')
            rename(a, b)
        with mock.patch.object(model.os, 'rename', beaten):
            self.assertEqual(model.make_bench(self.folder, 1.0), (os.path.join(self.folder, 'bench'), False))
        self.assertEqual(tree(os.path.join(self.folder, 'bench')), {'brief.md': (None, b"the other run's")})
        self.assertEqual((os.path.exists(dead), os.path.exists(live)), (False, True))
        self.assertEqual(sorted(os.listdir(self.folder)), sorted([os.path.basename(live), 'bench', 'meta.json', 'source']))

    def part_folders(self, what):
        """A part folder of a run that is gone, and one of a run still alive (this test's parent)."""
        gone = subprocess.Popen([sys.executable, '-c', ''])
        gone.wait()
        both = [os.path.join(self.folder, f'.{what}.part-{pid}') for pid in (gone.pid, os.getppid())]
        for p in both:
            self.write(os.path.join(p, 'half.blend'), 'half')
        return both

    def test_a_bench_outside_the_models_folder(self):
        """A bench that is a symbolic link (to a folder elsewhere) is refused by bench and publish."""
        self.new()
        elsewhere = os.path.join(self.d, 'elsewhere')
        os.makedirs(elsewhere)
        os.symlink(elsewhere, os.path.join(self.folder, 'bench'))
        said = 'refused: bench/ is not a folder of the model\'s own (a symbolic link on the way, or a file); a bench lives inside the model\'s folder\n'
        self.assertEqual(self.run_tool('bench', self.ID, '--height', '1.0'), (1, '', said))
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'), (1, '', said))
        self.assertEqual(os.listdir(elsewhere), [])

    def test_publish(self):
        self.new()
        bench = self.bench()
        self.run_tool('next', self.ID)
        src = self.bench_version(1)
        with open(src, encoding='utf-8') as fh:
            was = json.load(fh)
        before = tree(bench)
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'), (0, f'published: {self.ID} v1 from bench C01 v1\n', ''))
        self.assertEqual(tree(bench), before)
        v1 = os.path.join(self.folder, 'v1')
        self.assertEqual(sorted(tree(v1)), ['check', 'check/bench.json', 'check/extents.json', 'face', 'face/closed.png',
                                            f'{self.ID}-model-v1.blend', 'model.json', 'turntable.png'])
        with open(os.path.join(v1, 'model.json'), encoding='utf-8') as fh:
            now = json.load(fh)
        self.assertEqual((now['id'], now['version'], list(now)), (self.ID, 1, list(was)))
        self.assertEqual({k: v for k, v in now.items() if k not in ('id', 'version')}, {k: v for k, v in was.items() if k not in ('id', 'version')})
        with open(os.path.join(v1, 'check', 'bench.json'), encoding='utf-8') as fh:
            stamp = json.load(fh)
        self.assertEqual({k: stamp[k] for k in ('bench_version', 'from', 'sha256')},
                         {'bench_version': 1, 'from': 'bench/cast/C01-grumpy-baker/model/v1',
                          'sha256': model.file_sum(os.path.join(os.path.dirname(src), 'C01-model-v1.blend'))})
        self.assertIsNotNone(model.stamp(stamp['at']))
        for name in ('face/closed.png', 'check/extents.json', 'turntable.png'):
            self.assertEqual(tree(v1)[name], before[os.path.join('cast', 'C01-grumpy-baker', 'model', 'v1', name)])
        self.assertEqual(tree(os.path.join(self.folder, 'source')), {'baker.glb': (None, b'glb')})
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)
        self.sheet(1)
        self.assertEqual(self.run_tool('hand-in', self.ID), (0, f'handed in: {self.ID} v1\n', ''))
        self.assertEqual(self.run_tool('check', self.ID), (0, f'ok: {self.ID} Grumpy baker, 1 version, in review\n', ''))
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'),
                         (1, '', 'refused: v1 is handed in already and waits for the owner\'s review\n'))
        self.notes()
        self.bench_version(2)
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '2'), (0, f'published: {self.ID} v2 from bench C01 v2\n', ''))
        self.sheet(2)
        self.assertEqual(self.run_tool('hand-in', self.ID)[0], 0)
        self.approve(2)
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '2'),
                         (1, '', 'refused: v2 is handed in already and approved; a later change starts with model.py next --asked\n'))

    def imported(self, k, name, content, was=None, **more):
        """Bench v<k>'s check/import.json: made from source/<name>, which is written with content; more: other files there"""
        d = os.path.join(self.folder, self.MODEL_DIR)
        path = self.write(os.path.join(d, 'source', name), content)
        for other, text in more.items():
            self.write(os.path.join(d, 'source', other), text)
        self.write(os.path.join(d, f'v{k}', 'check', 'import.json'), {'source': {'name': name, 'sha256_before': was or model.file_sum(path)}})
        return path

    def test_publish_keeps_what_the_version_was_made_from(self):
        """#115: a generated model's file with its receipt and its pictures, a hand-built one's fused file with its parts, go into
        source/ with the version, their paths in the record right from there; versions published before it still pass."""
        self.new()
        bench = self.bench()
        self.bench_version(1, provenance={'kind': 'built', 'by': 'modeler', 'base': None})       # no import.json: as before #115
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1')[0], 0)
        self.assertEqual(os.listdir(os.path.join(self.folder, 'source')), [])
        self.sheet(1)
        self.assertEqual(self.run_tool('hand-in', self.ID)[0], 0)
        self.notes()
        self.write(os.path.join(bench, 'cast', 'C01-grumpy-baker', 'pick.png'), 'a picture')
        self.write(os.path.join(self.folder, 'source', 'pick.png'), 'another picture')
        self.bench_version(2, provenance={**GENERATED, 'images': ['../pick.png', 'source/side.png']})
        self.imported(2, 'C01-tripo-1.glb', 'glb of tripo', **{'C01-tripo-1.fal.json': '{}', 'side.png': 'side', 'C01-tripo-2.glb': 'not this one'})
        code, _, err = self.run_tool('publish', self.ID, '--bench-version', '2')
        self.assertEqual((code, err), (0, ''))
        name = 'pick-' + model.file_sum(os.path.join(bench, 'cast', 'C01-grumpy-baker', 'pick.png'))[7:15] + '.png'
        self.assertEqual({k: v[1] for k, v in tree(os.path.join(self.folder, 'source')).items()},
                         {'C01-tripo-1.glb': b'glb of tripo', 'C01-tripo-1.fal.json': b'{}', 'pick.png': b'another picture', name: b'a picture', 'side.png': b'side'})
        with open(os.path.join(self.folder, 'v2', 'model.json'), encoding='utf-8') as fh:
            self.assertEqual(json.load(fh)['provenance'], {**GENERATED, 'images': [f'source/{name}', 'source/side.png']})
        with open(os.path.join(self.folder, self.MODEL_DIR, 'v2', 'model.json'), encoding='utf-8') as fh:
            self.assertEqual(json.load(fh)['provenance']['images'], ['../pick.png', 'source/side.png'])      # the bench's is not touched
        self.sheet(2)
        self.assertEqual(self.run_tool('hand-in', self.ID)[0], 0)
        self.notes()
        # a later round of the same model by hand: its base is the generated file, not the version, and its pictures stay
        out = self.run_tool('base', self.ID, '--from', f'library:{self.ID}@v2')
        source = os.path.join(self.folder, self.MODEL_DIR, 'source')
        self.assertEqual(out, (0, f'{source}/C01-tripo-1.glb\nbase: source/C01-tripo-1.glb (generated)\n', ''))
        with open(os.path.join(source, f'{self.ID}-base.json'), encoding='utf-8') as fh:
            block = json.load(fh)
        self.assertEqual(block['base']['provenance']['images'], [f'source/{name}', 'source/side.png'])
        self.bench_version(3, provenance=block)
        self.imported(3, f'{self.ID}-fused-r3b.blend', 'fused', **{f'{self.ID}-built-r3b.blend': 'parts', f'{self.ID}-built-r3.blend': 'older'})
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '3'), (0, f'published: {self.ID} v3 from bench C01 v3\n', ''))
        kept = os.listdir(os.path.join(self.folder, 'source'))
        self.assertEqual([x for x in sorted(kept) if x.startswith(self.ID)], [f'{self.ID}-built-r3b.blend', f'{self.ID}-fused-r3b.blend'])
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)

    def test_publish_refuses_a_lost_or_changed_original(self):
        self.new()
        self.bench()
        self.bench_version(1, provenance=GENERATED)
        path = self.imported(1, 'C01-tripo-1.glb', 'glb')
        said = 'refused: source/C01-tripo-1.glb (check/import.json) '

        def refused(why):
            before = tree(self.folder)
            self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'), (1, '', why + '\n'))
            self.assertEqual(tree(self.folder), before)
        self.write(path, 'other bytes')
        refused(said + 'changed since the version was made from it; import it again')
        os.remove(path)
        refused(said + 'is not in the bench any more; the version was made from it: put it back')
        for name in ('../../../../meta.json', '..', '', 7):
            self.write(os.path.join(self.folder, self.MODEL_DIR, 'v1', 'check', 'import.json'), {'source': {'name': name, 'sha256_before': 'sha256:' + '0' * 64}})
            refused('refused: check/import.json does not say which file in source/ it was made from; import it again')
        self.imported(1, 'C01-tripo-1.glb', 'glb')
        secret = self.write(os.path.join(self.d, 'elsewhere', 'secret.txt'), 'secret')
        os.symlink(secret, os.path.join(os.path.dirname(path), 'C01-tripo-1.fal.json'))
        refused('refused: bench/cast/C01-grumpy-baker/model/source/C01-tripo-1.fal.json (check/import.json) is reached through a '
                'symbolic link; a model holds its own files (copy it in)')
        os.remove(os.path.join(os.path.dirname(path), 'C01-tripo-1.fal.json'))
        for image in ('../../../../meta.json', '../gone.png', secret):
            self.bench_version(1, provenance={**GENERATED, 'images': [image]})
            refused(f'refused: {image} (provenance.images) is not a file of the bench; the model was made from that picture: put it back')

    def based(self):
        with open(os.path.join(self.folder, self.MODEL_DIR, 'source', f'{self.ID}-base.json'), encoding='utf-8') as fh:
            return json.load(fh)

    def test_base_from_a_file(self):
        """A start from the user's own file (refine): a copy of it, never the file itself, and its licence asked for first"""
        self.new()
        theirs = self.write(os.path.join(self.d, 'Desktop', 'My Anna (2).GLB'), 'their glb')
        self.assertEqual(self.run_tool('base', self.ID, '--from', theirs), (2, '', f'{self.ID} has no bench yet; model.py bench makes it\n'))
        self.bench()
        was, source = os.stat(theirs), os.path.join(self.folder, self.MODEL_DIR, 'source')
        self.assertEqual(self.run_tool('base', self.ID, '--from', theirs), (0, f'{source}/My-Anna-2.glb\nbase: source/My-Anna-2.glb (user)\n', ''))
        self.assertEqual(tree(source)['My-Anna-2.glb'], (None, b'their glb'))
        self.assertEqual((os.stat(theirs).st_mtime_ns, os.stat(theirs).st_nlink), (was.st_mtime_ns, 1))      # and no link to it
        self.assertEqual(self.based(), {'kind': 'built', 'by': 'modeler', 'base': {'ref': 'source/My-Anna-2.glb', 'provenance': {'kind': 'user', 'file': 'My-Anna-2.glb'}}})
        before = tree(self.folder)
        self.assertEqual(self.run_tool('base', self.ID, '--from', theirs)[0], 0)
        self.assertEqual({k: v[1] for k, v in tree(self.folder).items()}, {k: v[1] for k, v in before.items()})
        nc = {**CC_BY, 'licence': 'CC-BY-NC-4.0'}
        cases = [
            ((theirs, '--provenance', json.dumps(nc)), 1, 'refused: provenance.base.provenance.licence: refused: CC-BY-NC-4.0 does not allow use in a film '
             'you may earn from; licence_ok records the owner\'s yes\n'),
            ((theirs, '--provenance', '{'), 1, None),
            ((theirs, '--provenance', '[]'), 1, None),
            ((os.path.join(self.d, 'none.glb'),), 2, f'no such file: {self.d}/none.glb (give a model file, or library:<id>@v<n>)\n'),
            ((self.write(os.path.join(self.d, 'a.gltf'), '{}'),), 1, 'refused: a.gltf: a model starts from one whole file (.glb, .vrm, .fbx, .blend); a .gltf '
             'or an .obj keeps its colours in other files: export it as .glb\n'),
            ((self.write(os.path.join(self.d, 'other', 'My-Anna-2.glb'), 'another'),), 1, f'refused: {self.MODEL_DIR}/source/My-Anna-2.glb is there '
             'already, with other content; copy the file under another name and give that\n'),
            ((self.write(os.path.join(self.d, 'nothing.glb'), ''),), 1, 'refused: nothing.glb is empty\n'),
        ]
        for args, code, said in cases:
            with self.subTest(args):
                got = self.run_tool('base', self.ID, '--from', *args)
                self.assertEqual((got[0], got[1]), (code, ''), got)
                self.assertTrue(got[2].startswith('refused: ') or code == 2, got[2])
                if said:
                    self.assertEqual(got[2], said)
                self.assertEqual({k: v[1] for k, v in tree(self.folder).items()}, {k: v[1] for k, v in before.items()})
        self.assertEqual(self.run_tool('base', self.ID, '--from', theirs, '--provenance', json.dumps({**nc, 'licence_ok': '2026-12-24 · yes, use it'}))[0], 0)
        self.assertEqual(self.based()['base']['provenance']['licence'], 'CC-BY-NC-4.0')
        self.bench_version(1, provenance=self.based())
        self.imported(1, f'{self.ID}-built-r1.blend', 'changed by hand')
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1')[0], 0)
        self.assertEqual(sorted(os.listdir(os.path.join(self.folder, 'source'))), ['My-Anna-2.glb', f'{self.ID}-built-r1.blend'])
        self.sheet(1)
        self.assertEqual(self.run_tool('hand-in', self.ID)[0], 0)
        self.assertEqual(self.run_tool('base', self.ID, '--from', theirs), (1, '', 'refused: v1 is handed in already and waits for the owner\'s review\n'))

    def test_base_names_a_file_in_plain_letters(self):
        """Cyrillic, as it is typed and as the Mac writes it apart, Greek, accents; a script with no Latin letters; and a name like the
        Modeler's own files, which would be taken for them"""
        self.new()
        self.bench()
        for given, name in (('Мой пекарь (2).GLB', 'Moy-pekar-2.glb'), (unicodedata.normalize('NFD', 'Йордан Щърбев.glb'), 'Yordan-Shtarbev.glb'), ('Кръстьо.glb', 'Krastyo.glb'),
                            ('Ψαράς Zoë.fbx', 'Psaras-Zoe.fbx'), ('面包师.blend', 'model.blend'), (f'{self.ID}-built-r1.blend', f'start-{self.ID}-built-r1.blend'),
                            (f'{self.ID}-work.blend', f'start-{self.ID}-work.blend'), ('Grumpy-Baker-Fused-r2.blend', 'start-Grumpy-Baker-Fused-r2.blend'), (f'{self.ID}-builtin.glb', f'{self.ID}-builtin.glb')):
            with self.subTest(given):
                code, out, err = self.run_tool('base', self.ID, '--from', self.write(os.path.join(self.d, 'theirs', given), given))
                self.assertEqual((code, os.path.basename(out.split('\n')[0]), err), (0, name, ''))
                self.assertEqual(self.based()['base'], {'ref': f'source/{name}', 'provenance': {'kind': 'user', 'file': name}})

    def test_base_keeps_where_the_user_said_it_is_from(self):
        """start.json, the app's: for the file it names, in source/ or where the app kept it, and for no other"""
        self.new()
        self.bench()
        put, start = self.write(os.path.join(self.folder, 'source', 'anna.glb'), 'glb'), os.path.join(self.folder, 'start.json')
        kept, other = (self.write(os.path.join(self.d, x, x + '.glb'), x) for x in ('kept', 'other'))
        for file, path, said in (('source/anna.glb', put, True), (kept, kept, True), ('source/anna.glb', other, False)):
            self.write(start, {'file': file, 'from': 'Я сам го направих'})
            self.assertEqual(self.run_tool('base', self.ID, '--from', path)[0], 0)
            self.assertEqual(self.based()['base']['provenance'].get('from'), 'Я сам го направих' if said else None, path)
        self.write(start, {'file': 'source/anna.glb', 'from': 'I made it in Blockbench'})
        before = tree(self.folder)
        code, out, err = self.run_tool('base', self.ID, '--from', put, '--provenance', '{"kind": "user", "from": "bought, free to use"}')
        self.assertEqual((code, out, tree(self.folder)), (1, '', before))                  # nobody puts other words in their mouth
        self.assertIn('the user said where anna.glb is from when they started the model: "I made it in Blockbench"', err)
        self.assertEqual(self.run_tool('base', self.ID, '--from', put, '--provenance', '{"kind": "user", "from": "I made it in Blockbench"}')[0], 0)
        self.run_tool('base', self.ID, '--from', other, '--provenance', '{"kind": "user", "from": "Jo made it for me"}')      # another file: theirs to say
        self.assertEqual(self.based()['base']['provenance'], {'from': 'Jo made it for me', 'kind': 'user', 'file': 'other.glb'})
        self.run_tool('base', self.ID, '--from', put, '--provenance', json.dumps(CC_BY))
        self.assertEqual(self.based()['base']['provenance'], CC_BY)
        self.write(start, '[]')
        self.assertEqual(self.run_tool('base', self.ID, '--from', put)[0], 0)
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)

    def test_a_file_that_changes_while_it_is_copied(self):
        """base and publish: the source rewritten during the copy, and right after it: refused, and nothing is left"""
        self.new()
        self.bench()
        theirs, copyfile = self.write(os.path.join(self.d, 'theirs.glb'), 'a' * 100), shutil.copyfile

        def rewritten(first):
            def copy_(a, b, **kw):
                if not os.fspath(a).endswith('.glb'):
                    return copyfile(a, b, **kw)
                if first: self.write(a, 'b' * 100)
                copyfile(a, b, **kw)
                if not first: self.write(a, 'b' * 100)
            return mock.patch.object(model.shutil, 'copyfile', copy_)
        for first in (True, False):
            self.write(theirs, 'a' * 100)
            before = tree(self.folder)
            with rewritten(first), self.assertRaisesRegex(model.ModelError, '^refused: theirs.glb changed while it was being copied'):
                model.base_from(self.folder, theirs)
            self.assertEqual(tree(self.folder), before)
        self.bench_version(1, provenance=GENERATED)
        for first in (True, False):
            path = self.imported(1, 'C01-tripo-1.glb', 'glb')
            before = {k: v for k, v in tree(self.folder).items() if not k.endswith('C01-tripo-1.glb')}
            with rewritten(first), self.assertRaisesRegex(model.ModelError, '^refused: C01-tripo-1.glb changed while it was being copied'):
                model.publish_bench(self.folder, 1)
            self.assertEqual({k: v for k, v in tree(self.folder).items() if not k.endswith('C01-tripo-1.glb')}, before)
            self.assertFalse(os.path.exists(os.path.join(self.folder, 'source', 'C01-tripo-1.glb')))
            os.remove(path)

    def test_base_from_a_generated_file(self):
        """A generated file changed by hand, and one another model's bench paid for: built on a generated model, with its cost and
        its picture; the receipt stays where it was, so the import does not call the result generated"""
        self.new()
        self.bench()
        source, there = os.path.join(self.folder, self.MODEL_DIR, 'source'), os.path.join(self.d, 'old', 'bench', 'cast', 'C01-old', 'model')
        receipt = {**{k: GENERATED[k] for k in ('service', 'endpoint', 'job_id', 'cost')}, 'quote': 'C01-model-1', 'inputs': ['cast/C01-old/model/source/front.png']}
        self.write(os.path.join(there, 'source', 'tripo-1.glb'), 'glb')
        self.write(os.path.join(there, 'source', 'tripo-1.fal.json'), receipt)
        picture = self.write(os.path.join(there, 'source', 'front.png'), 'the picture')
        self.write(os.path.join(source, 'front.png'), 'another')
        self.assertEqual(self.run_tool('base', self.ID, '--from', os.path.join(there, 'source', 'tripo-1.glb')),
                         (0, f'{source}/tripo-1.glb\nbase: source/tripo-1.glb (generated)\n', ''))
        name = 'front-' + model.file_sum(picture)[7:15] + '.png'
        want = {'kind': 'generated', **{k: receipt[k] for k in ('service', 'endpoint', 'job_id', 'cost')}, 'images': [f'source/{name}']}
        self.assertEqual(self.based()['base'], {'ref': 'source/tripo-1.glb', 'provenance': want})
        self.assertEqual((tree(source)[name], 'tripo-1.fal.json' in os.listdir(source)), ((None, b'the picture'), False))
        self.bench_version(1, provenance=self.based())
        self.imported(1, f'{self.ID}-built-r1.blend', 'with a cap')
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1')[0], 0)
        self.assertEqual(sorted(os.listdir(os.path.join(self.folder, 'source'))), sorted([name, f'{self.ID}-built-r1.blend', 'tripo-1.glb']))
        fresh, copyfile = model.new_model('fresh', 'Fresh', 'character', 'cute', 'x', 'refine'), shutil.copyfile     # its picture changes under the copy
        model.make_bench(fresh, 1.0)
        before = tree(fresh)

        def slow(a, b, **kw):
            copyfile(a, b, **kw)
            if os.fspath(a) == picture: self.write(picture, 'another')
        with mock.patch.object(model.shutil, 'copyfile', slow), self.assertRaisesRegex(model.ModelError, 'front.png changed while it was being copied'):
            model.base_from(fresh, os.path.join(there, 'source', 'tripo-1.glb'))
        self.assertEqual(tree(fresh), before)
        os.remove(picture)
        self.assertIn('is not there any more', self.run_tool('base', self.ID, '--from', os.path.join(there, 'source', 'tripo-1.glb'))[2])
        # its own bench's
        self.write(os.path.join(source, 'tripo-2.glb'), 'glb 2')
        self.write(os.path.join(source, 'tripo-2.fal.json'), {**receipt, 'inputs': ['cast/C01-grumpy-baker/model/source/front.png']})
        self.assertEqual(self.run_tool('base', self.ID, '--from', os.path.join(source, 'tripo-2.glb'))[0], 0)
        self.assertEqual(self.based()['base']['provenance']['images'], ['source/front.png'])

    def other(self, provenance, name, content, k=1, **files):
        """Another library model's v<k>, handed in, with the original it was made from in its source/"""
        mine, self.ID, self.folder = (self.ID, self.folder), 'other', os.path.join(self.d, 'library', 'models', 'other')
        if k == 1:
            self.new()
            self.run_tool('next', self.ID)
        self.version(k, provenance=provenance)
        path = self.write(os.path.join(self.folder, 'source', name), content)
        for more, text in files.items():
            self.write(os.path.join(self.folder, 'source', more), text)
        self.write(os.path.join(self.folder, f'v{k}', 'check', 'import.json'), {'source': {'name': name, 'sha256_before': model.file_sum(path)}})
        self.sheet(k)
        self.assertEqual(self.run_tool('hand-in', self.ID)[0], 0)
        there, (self.ID, self.folder) = self.folder, mine
        return there

    def test_base_from_a_library_version(self):
        """A start from another model's version (refine): the original it was made from, with its provenance under the base; its
        credits are owed through it, and the other model is not changed"""
        self.new()
        self.bench()
        source = os.path.join(self.folder, self.MODEL_DIR, 'source')
        there = self.other(CC_BY, 'baker.glb', 'the asset', **{'baker.fal.json': '{}'})
        was = tree(there)
        self.assertEqual(self.run_tool('base', self.ID, '--from', 'library:other@v1'), (0, f'{source}/other-v1-baker.glb\nbase: library:other@v1 (asset)\n', ''))
        self.assertEqual({k: v[1] for k, v in tree(source).items() if k.startswith('other')}, {'other-v1-baker.glb': b'the asset'})    # and no receipt
        self.assertEqual(self.based(), {'kind': 'built', 'by': 'modeler', 'base': {'ref': 'library:other@v1', 'provenance': CC_BY}})
        self.assertEqual(tree(there), was)
        self.put('C01-anna', record(provenance=self.based()))
        self.cast({'ANNA': {'cid': 'C01', 'version': 1}})
        self.assertEqual(self.run_tool('credits', '--film', self.film), (0, BAKER_LINE + '\n', ''))
        for args, code, said in ((('library:other@v2',), 1, 'refused: library:other@v2 is not handed in; a model starts from a version that no longer changes\n'),
                                 (('library:nobody@v1',), 2, None),
                                 (('library:other@v1', '--provenance', '{}'), 1, 'refused: a library version says itself where it came from; --provenance is for a file\n')):
            got = self.run_tool('base', self.ID, '--from', *args)
            self.assertEqual((got[0], got[1]), (code, ''), args)
            if said: self.assertEqual(got[2], said)
        # the original only in its bench (published before #115), then nowhere
        bench = os.path.join(there, 'bench', 'cast', 'C01-other', 'model', 'source', 'baker.glb')
        os.makedirs(os.path.dirname(bench))
        os.rename(os.path.join(there, 'source', 'baker.glb'), bench)
        self.assertEqual(self.run_tool('base', self.ID, '--from', 'library:other@v1')[0], 0)
        self.write(bench, 'changed')
        self.assertEqual(self.run_tool('base', self.ID, '--from', 'library:other@v1'),
                         (1, '', 'refused: the file library:other@v1 was made from, baker.glb, is not kept as it was, in its source/ or its bench\n'))
        self.write(os.path.join(there, 'v1', 'model.json'), '{}')
        self.assertIn('changed after v1 was handed in', self.run_tool('base', self.ID, '--from', 'library:other@v1')[2])

    def test_base_from_a_hand_built_version_brings_its_parts(self):
        self.new()
        self.bench()
        self.other({'kind': 'built', 'by': 'modeler', 'base': None}, 'other-fused-r1b.blend', 'fused', **{'other-built-r1b.blend': 'parts'})
        source = os.path.join(self.folder, self.MODEL_DIR, 'source')
        self.assertEqual(self.run_tool('base', self.ID, '--from', 'library:other@v1')[:2], (0, f'{source}/other-v1-other-built-r1b.blend\nbase: library:other@v1 (built)\n'))
        self.assertEqual(tree(source)['other-v1-other-built-r1b.blend'], (None, b'parts'))

    def test_bases_nest_four_deep_at_most(self):
        self.new()
        self.bench()
        p = CC0
        for k in range(model.DEEPEST - 1):
            p = {'kind': 'built', 'base': {'ref': f'library:m{k}@v1', 'provenance': p}}
        self.other(p, 'baker.glb', 'glb')
        got = self.run_tool('base', self.ID, '--from', 'library:other@v1')
        self.assertEqual((got[0], got[1]), (1, ''))
        self.assertIn('more than 4 provenances deep', got[2])

    def test_publish_refused_with_nothing_written(self):
        self.new()
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'), (2, '', f'{self.ID} has no bench yet; model.py bench makes it\n'))
        bench = self.bench()
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'),
                         (2, '', 'the bench has no C01 v1 (bench/cast/C01-grumpy-baker/model/v1)\n'))
        cases = [
            ('weights not run', lambda: self.bench_version(1, checks={'proportions': 'pass', 'weights': 'not_run', 'mouth': 'pass'}),
             'refused: bench C01 v1 is not checked: checks.weights is not_run; publish takes a version whose proportions, weights and '
             'mouth checks pass (rig.py, face.py, figure_check.py)\n'),
            ('no mouth', lambda: self.bench_version(1, face=None, checks={'proportions': 'pass', 'weights': 'fail'}),
             'refused: bench C01 v1 is not checked: checks.weights is fail, checks.mouth is not_run; publish takes a version whose '
             'proportions, weights and mouth checks pass (rig.py, face.py, figure_check.py)\n'),
            ('fails the check', lambda: self.bench_version(1, version=2),
             'refused: bench C01 v1/model.json: version: 2 but the folder is v1\n'),
            ('another style', lambda: self.bench_version(1, style={'id': 'blocky', 'version': 2}),
             'refused: bench C01 v1/model.json: style.id: "blocky" but meta.json says style cute\n'),
            ('a link inside', lambda: (self.bench_version(1), os.symlink(os.path.join(self.folder, 'source'),
                                                                         os.path.join(bench, 'cast', 'C01-grumpy-baker', 'model', 'v1', 'review'))),
             'refused: bench C01 v1/review: a symbolic link; a version holds its own files (copy it in)\n'),
        ]
        for what, make, said in cases:
            with self.subTest(what):
                v1 = os.path.join(bench, 'cast', 'C01-grumpy-baker', 'model', 'v1')
                shutil.rmtree(v1, ignore_errors=True)
                make()
                before = tree(self.folder)
                self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'), (1, '', said))
                self.assertEqual(tree(self.folder), before)
        shutil.rmtree(v1)
        self.bench_version(1)
        elsewhere = os.path.join(self.d, 'elsewhere-v3')
        shutil.copytree(v1, elsewhere)
        os.symlink(elsewhere, os.path.join(bench, 'cast', 'C01-grumpy-baker', 'model', 'v3'))
        before = tree(self.folder)
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '3'),
                         (1, '', 'refused: bench C01 v3 is reached through a symbolic link (bench/cast/C01-grumpy-baker/model/v3); a bench holds its own files\n'))
        self.write(os.path.join(self.folder, 'source', 'baker.glb'), 'another glb')
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'),
                         (1, '', 'refused: source/baker.glb (provenance.file) is in the library model already, with other content; '
                                 'rename the file in the bench and import it again\n'))
        self.write(os.path.join(self.folder, 'source', 'baker.glb'), 'glb')
        self.assertEqual(tree(self.folder), dict(before, **{'source/baker.glb': (None, b'glb')}))
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1')[0], 0)
        before = tree(self.folder)
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'),
                         (1, '', 'refused: v1/ holds files already (published from bench C01 v1); publish never writes over a version: '
                                 'hand it in, or take its files out first\n'))
        self.assertEqual(tree(self.folder), before)

    def test_publish_never_removes_a_file(self):
        """A file written into the open v1/ while the bench is copied stays, and publish is refused; the Mac's own files are
        no reason to refuse."""
        self.new()
        self.bench()
        self.run_tool('next', self.ID)
        self.bench_version(1)
        before = tree(self.folder)
        notes, copytree = os.path.join(self.folder, 'v1', 'notes-v1.md'), shutil.copytree

        def slow(*args, **kw):
            copytree(*args, **kw)
            self.write(notes, 'by hand')
        with mock.patch.object(model.shutil, 'copytree', slow):
            with self.assertRaisesRegex(model.ModelError, r'^refused: v1/ could not be written \(.*\); nothing published$'):
                model.publish_bench(self.folder, 1)
        self.assertEqual(tree(self.folder), dict(before, **{'v1/notes-v1.md': (None, b'by hand')}))
        os.remove(notes)
        self.write(os.path.join(self.folder, 'v1', '.DS_Store'), 'finder')
        dead, live = self.part_folders('v1')
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1')[0], 0)
        self.assertEqual((os.path.exists(dead), os.path.exists(live)), (False, True))
        self.assertNotIn('.DS_Store', os.listdir(os.path.join(self.folder, 'v1')))

    def test_a_failed_publish_leaves_nothing(self):
        """A source copy that stops midway, and a last rename that fails: the model is as it was, and a retry works."""
        self.new()
        self.bench()
        self.bench_version(1)
        os.rmdir(os.path.join(self.folder, 'source'))
        before = tree(self.folder)
        copyfile, rename = shutil.copyfile, os.rename

        def half(a, b, **kw):
            if os.path.basename(b) != 'baker.glb':
                return copyfile(a, b, **kw)
            self.write(b, 'g')
            raise OSError(28, 'No space left on device')

        def stuck(a, b):
            if os.path.basename(b) == 'v1':
                self.assertTrue(os.path.isfile(os.path.join(self.folder, 'source', 'baker.glb')))
                raise OSError(5, 'Input/output error')
            rename(a, b)
        for what, patch in (('the copy', mock.patch.object(model.shutil, 'copyfile', half)), ('the rename', mock.patch.object(model.os, 'rename', stuck))):
            with self.subTest(what), patch:
                with self.assertRaisesRegex(model.ModelError, r'^refused: v1/ could not be written \(.*\); nothing published$'):
                    model.publish_bench(self.folder, 1)
                self.assertEqual(tree(self.folder), before)
        self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1')[0], 0)
        self.assertEqual(tree(os.path.join(self.folder, 'source')), {'baker.glb': (None, b'glb')})

    def test_publish_follows_no_link_to_a_source(self):
        """A bench source file that is a link, and a library source/ that is one: refused, nothing copied or written there."""
        self.new()
        self.bench()
        self.bench_version(1)
        elsewhere = os.path.join(self.d, 'elsewhere')
        secret = self.write(os.path.join(elsewhere, 'secret.txt'), 'secret')
        have, source = os.path.join(self.folder, self.MODEL_DIR, 'source', 'baker.glb'), os.path.join(self.folder, 'source')
        said = 'refused: {} (provenance.file) is reached through a symbolic link; a model holds its own files (copy it in)\n'

        def refused(shown):
            before = tree(self.d)
            self.assertEqual(self.run_tool('publish', self.ID, '--bench-version', '1'), (1, '', said.format(shown)))
            self.assertEqual(tree(self.d), before)
        os.remove(have)
        os.symlink(secret, have)
        refused('bench/cast/C01-grumpy-baker/model/source/baker.glb')
        os.remove(have)
        self.write(have, 'glb')
        os.rmdir(source)
        os.symlink(elsewhere, source)
        refused('source/baker.glb')


class TestApproveForMe(Library):
    """`model.py approve`, for the user's own assistant: every way past the user's switch, the version's sum and its
    checks is refused in one line and writes nothing; what gets through is named for what it is."""

    CLEAN = {'gates': {'import': 'pass', 'rig': 'pass', 'face': 'pass', 'scene': 'pass'}, 'items': [{'key': 'turntable', 'files': [{'file': 'turntable.mp4'}, {'file': '../../meta.json'}]}]}

    def setUp(self):
        super().setUp()
        self.harness = os.path.join(self.d, 'harness'); os.makedirs(self.harness)
        env = mock.patch.dict(os.environ, HARNESS_DIR=self.harness, HARNESS_APP=self.d); env.start(); self.addCleanup(env.stop); os.environ.pop('HARNESS_AGENT', None)
        self.new(); self.made(1); self.let('Robin')

    def made(self, k, index=None):
        """v<k> handed in, with a review sheet whose checks passed"""
        self.run_tool('next', self.ID); self.version(k); v = os.path.join(self.folder, f'v{k}')
        self.write(os.path.join(v, 'review', 'index.json'), json.dumps({**(index or self.CLEAN), 'made_from': model.made_from(self.ID, k, model._files(v)[0])}))
        self.assertEqual(self.run_tool('hand-in', self.ID)[:2], (0, f'handed in: {self.ID} v{k}\n'))

    def log(self, *lines):
        with open(os.path.join(self.harness, 'workshop-approvals.jsonl'), 'a', encoding='utf-8') as fh:
            fh.write(''.join((x if isinstance(x, str) else json.dumps(x)) + '\n' for x in lines))

    def lines(self):
        with open(os.path.join(self.harness, 'workshop-approvals.jsonl'), encoding='utf-8') as fh: return [json.loads(x) for x in fh if x.startswith('{"')]

    def file(self, **data): self.write(os.path.join(self.harness, 'workshop-assistant.json'), json.dumps(data))
    def let(self, name, on=True): self.log({'what': 'assistant', 'model': '', 'v': None, 'on': on, 'name': name, 'decision': 'clicked', 'origin': {}}); self.file(on=on, name=name)
    def sum(self, k=1): return model.handed_in_as(self.meta()['rounds'][k - 1]['sums'])
    def approve_(self, v=1, files=None, looked='The turntable and both close-ups', ref=None, despite=()): return self.run_tool('approve', ref or self.ID, '--v', str(v), '--files', files or self.sum(), '--looked', looked, *(x for d in despite for x in ('--despite', d)))

    def refused(self, why, *a, code=1, lines=1, **k):
        """refused in one line that says why (and one more for each warning); nothing written, neither in the model nor in the log nor for the bell"""
        before = self.meta(), self.lines(); got = self.approve_(*a, **k)
        self.assertEqual((got[0], got[1]), (code, ''), got); self.assertIn(why, got[2]); self.assertEqual(len(got[2].strip().split('\n')), lines, got[2]); self.assertEqual((self.meta(), self.lines()), before); self.assertFalse(os.path.exists(os.path.join(self.harness, 'bell-inbox')))

    def test_approved_by_its_own_name(self):
        code, out, err = self.approve_(looked='The turntable,\nboth  close-ups'); self.assertEqual((code, out, err), (0, f'approved: {self.ID} v1, by Robin for the user\n', ''))
        a = self.meta()['approvals']; self.assertEqual([{k: v for k, v in x.items() if k != 'at'} for x in a], [{'v': 1, 'by': 'assistant', 'name': 'Robin', 'looked': 'The turntable, both close-ups'}]); self.assertEqual(self.run_tool('check', self.ID)[0], 0)
        line = self.lines()[-1]; self.assertEqual({k: line[k] for k in ('model', 'v', 'files', 'by', 'name', 'looked', 'decision')}, {'model': self.ID, 'v': 1, 'files': self.sum(), 'by': 'assistant', 'name': 'Robin', 'looked': 'The turntable, both close-ups', 'decision': 'approved'})
        box = os.path.join(self.harness, 'bell-inbox'); (name,) = os.listdir(box)
        with open(os.path.join(box, name), encoding='utf-8') as fh: self.assertEqual({k: v for k, v in json.load(fh).items() if k != 'at'}, {'film': 'library', 'kind': 'info', 'title': 'Robin approved Grumpy baker v1 for you', 'link': f'/workshop/{self.ID}'})
        got = self.approve_(); self.assertEqual(got[0], 1); self.assertIn('v1 is approved already', got[2])

    def test_only_while_the_user_lets_it(self):
        """the switch's file and the user's last click in the log, both, for one name; and nobody the app runs"""
        nobody = 'nobody lets an assistant approve here'; log = os.path.join(self.harness, 'workshop-approvals.jsonl'); path = os.path.join(self.harness, 'workshop-assistant.json')
        self.let('Robin', on=False); self.refused(nobody)
        self.file(on=True, name='Robin'); self.refused(nobody)                                             # the file written by hand
        self.let('Robin'); self.file(on=False, name='Robin'); self.refused(nobody)
        for data in ({'on': True, 'name': 'Alma'}, {'on': 'true', 'name': 'Robin'}, {'on': 1, 'name': 'Robin'}, {'on': True}, [], 'on'): self.write(path, json.dumps(data)); self.refused(nobody)
        os.remove(path); self.refused(nobody)
        self.let('Robin'); self.log({'what': 'assistant', 'model': '', 'on': True, 'name': 'Robin', 'decision': 'refused'}); self.assertEqual(model.assistant_let(), 'Robin')
        self.log('{', '[]', '7', {'what': 'assistant', 'on': False, 'name': 'Robin', 'decision': 'clicked'}); self.refused(nobody)
        self.log({'what': 'assistant', 'on': False, 'name': 'Robin', 'decision': 'not made'}); self.assertEqual(model.assistant_let(), 'Robin')
        with open(log, 'w', encoding='utf-8') as fh: fh.write('')
        self.refused(nobody)
        self.log({'what': 'assistant', 'on': True, 'name': 'Robin', 'decision': 'refused'}, {'what': 'voice', 'on': True, 'name': 'Robin', 'decision': 'clicked'}, {'on': True, 'name': 'Robin', 'decision': 'clicked'}); self.refused(nobody)
        self.let('Robin')
        with mock.patch.dict(os.environ, HARNESS_AGENT='app'): self.refused("not for the app's own agents")

    def test_only_what_was_looked_at(self):
        self.refused('--looked says what you looked at', looked='  \n '); self.refused('--looked says what you looked at', looked='x' * 1001)
        self.refused('is not the version of that sum', files='sha256:' + '0' * 64)
        blend = os.path.join(self.folder, 'v1', f'{self.ID}-model-v1.blend'); was = self.sum(); self.write(blend, 'EVIL'); self.refused('v1 is not what was handed in'); self.write(blend, '')
        self.write(os.path.join(self.folder, 'v1', 'more.txt'), 'x'); self.refused('v1 is not what was handed in'); os.remove(os.path.join(self.folder, 'v1', 'more.txt'))
        rounds = self.meta()['rounds']; self.write(blend, 'EVIL'); rounds[0]['sums'][os.path.basename(blend)] = model.file_sum(blend); self.meta(rounds=rounds); self.refused('is not the version of that sum', files=was)      # its sums rewritten with it

    def test_only_a_characters_newest_version_that_waits(self):
        self.refused('v2 is not handed in', v=2); self.refused('v0 is not handed in', v=0); self.refused('no such model', ref='nobody', code=2); self.refused('no such model', ref='../models/' + self.ID, code=2); self.refused('no such model', ref=self.folder, code=2)
        self.notes(); self.refused('round 2 is open'); self.made(2); self.refused('v2 is the newest'); self.approve(1); self.assertEqual(self.approve_(v=2, files=self.sum(2))[0], 1)
        self.meta(approvals=[]); self.meta(tags=['discarded']); self.refused('is discarded', v=2, files=self.sum(2)); self.meta(tags=[])
        self.meta(type='prop'); self.refused('a prop waits', v=2, files=self.sum(2)); self.meta(type='character')
        self.meta(taken_back=[{'v': 2, 'at': model.now(), 'name': 'Robin', 'looked': 'x', 'back': model.now()}]); self.refused('took the approval of v2 back', v=2, files=self.sum(2)); self.meta(taken_back=[])
        other = os.path.join(self.d, 'library', 'models', 'other'); os.symlink(self.folder, other); self.refused('is a link to another place', ref='other', files=self.sum(2)); os.remove(other)
        self.assertEqual(self.approve_(v=2, files=self.sum(2))[0], 0)

    def test_a_check_left_out_or_no_sheet_is_the_users(self):
        for gates, why in (({'rig': 'not_run'}, 'Not checked: Rig.'), ({'rig': 'not_run', 'face': 'fail', 'import': 'warn'}, 'Not checked: Rig.'), ({'rig': 'splendid'}, 'Not known: Rig.')):
            k = len(self.meta()['rounds']) + 1; self.notes(); self.made(k, {**self.CLEAN, 'gates': {**self.CLEAN['gates'], **gates}}); self.refused(f"v{k} waits for the user's own yes. {why}\n", v=k, files=self.sum(k))
            self.refused(f"{why} No reason answers that", v=k, files=self.sum(k), despite=['Rig: the bends are fine', 'Face: fine'])
        self.notes(); self.run_tool('next', self.ID); self.version(5); self.assertEqual(self.run_tool('hand-in', self.ID, '--no-sheet', 'Blender stopped')[0], 0); self.refused('It has no review sheet of its own.', v=5, files=self.sum(5))

    POSE = 'not a T-pose (arms 35° down): no landmark proportions for this kept rig'

    def warned(self, k=2, more=()):
        """v<k> with a warning in words of the import, a number past its limit beside it, and more of the sheet's checks"""
        gates = [{'key': 'import', 'title': 'Import', 'result': 'warn', 'failed': [self.POSE], 'measures': [{'name': 'arm_angle_deg', 'value': 35.4, 'limit': '<= 25', 'state': 'fail'}]}, *more]
        self.notes(); self.run_tool('next', self.ID); self.write(os.path.join(self.folder, f'v{k}', 'review', 'stats.json'), json.dumps({'gates': gates}))
        self.made(k, {**self.CLEAN, 'gates': {**self.CLEAN['gates'], **{g['key']: g['result'] for g in gates}}})

    def test_a_warning_needs_a_reason(self):
        """without one it is refused, and the warnings are printed word for word"""
        self.warned(); on = {'v': 2, 'files': self.sum(2), 'lines': 2}; printed = f'\n- Import: {self.POSE} [arm_angle_deg 35.4 (wanted <= 25)]\n'
        self.refused('refused: one thing the checks found is not answered', **on); self.refused(printed, **on); self.assertIn(printed, self.run_tool('look', self.ID)[1])
        for said in ('not a T-pose', 'not a T-pose:', 'not a T-pose: ', 'not a T-pose: ...', self.POSE, f'Import: {self.POSE}', 'not a T-pose: ' + 'x' * 401): self.refused('needs a reason after it', despite=[said], **on)
        for said in ('', ':', ': fine', 'Import: fine', 'Import', 'no: fine', 'not a T-po: fine', 'a T-pose: fine', 'Rig: not a T-pose: fine', 'arm_angle_deg: fine'): self.refused('names nothing the checks of this version found', despite=[said], **on)
        self.refused('names nothing', despite=['not a T-pose: its arms hang', 'joint_collapse: fine'], **on); self.refused('twice', despite=['not a T-pose: its arms hang', 'Import: not a: fine'], **on)
        code, out, err = self.approve_(v=2, files=self.sum(2), despite=['Not a T-pose: its arms hang a little;\n the rig check: passed']); self.assertEqual((code, err), (0, ''))
        want = [{'result': 'warn', 'said': f'Import: {self.POSE}', 'reason': 'its arms hang a little; the rig check: passed'}]
        self.assertEqual((self.meta()['approvals'][-1]['despite'], self.lines()[-1]['despite']), (want, want)); self.assertEqual(self.run_tool('check', self.ID)[0], 0)

    def test_a_reason_for_no_warning(self):
        self.refused('names nothing the checks of this version found: they found nothing', despite=['not a T-pose: its arms hang'])

    def test_each_warning_its_own_reason(self):
        """words, else the numbers, else the check's name; two that begin alike are told apart by more words or the check before them"""
        self.warned(more=[{'key': 'rig', 'title': 'Rig', 'result': 'warn', 'failed': ['joint_collapse', 'joint_stretch', self.POSE]}, {'key': 'face', 'title': 'Face', 'result': 'pass', 'measures': [{'name': 'lids.gap_m', 'value': 0.2, 'limit': '<= 0.1', 'state': 'fail'}]}, {'key': 'hair', 'title': 'Hair', 'result': 'warn', 'failed': [' ', 3]}, {'key': 'hat', 'title': 'Hat', 'result': 'warn', 'measures': [{'name': 'gap_m', 'value': 0.2, 'limit': '<= 0.1', 'state': 'fail'}]}])
        on = {'v': 2, 'files': self.sum(2)}; good = ['import: not a T-pose: a', 'Rig: not a T-pose: b', 'joint_collapse: c', 'joint_stretch: d', 'Hair: e', 'gap_m: f']
        self.refused('6 things the checks found are not answered', lines=7, **on); self.refused('is the beginning of more than one of these', lines=7, despite=['not a T-pose: x'], **on); self.refused('names nothing', lines=7, despite=['joint: x'], **on)
        for i, d in enumerate(good): self.refused('one thing the checks found is not answered', lines=2, despite=good[:i] + good[i + 1:], **on)
        self.assertEqual(self.approve_(despite=good, **on)[0], 0)
        self.assertEqual([(d['said'], d['reason']) for d in self.meta()['approvals'][-1]['despite']], [(f'Import: {self.POSE}', 'a'), ('Rig: joint_collapse', 'c'), ('Rig: joint_stretch', 'd'), (f'Rig: {self.POSE}', 'b'), ('Hair', 'e'), ('Hat: gap_m 0.2 (wanted <= 0.1)', 'f')])

    def test_a_failure_needs_a_reason_too(self):
        """it is called a failure, with its number; one whose name another begins with is still named by its own"""
        m = lambda name: {'name': name, 'value': 3, 'limit': '<= 1', 'state': 'fail'}; names = ['edge_p99', 'edge_p99@walk']
        self.warned(more=[{'key': 'scene', 'title': 'Figure check', 'result': 'fail', 'failed': names, 'measures': [m(n) for n in names]}]); on = {'v': 2, 'files': self.sum(2)}; import_ = 'not a T-pose: a'
        self.refused('- FAILED Figure check: edge_p99@walk 3 (wanted <= 1)', lines=2, despite=[import_, 'edge_p99: b'], **on)
        self.assertEqual(self.approve_(despite=[import_, 'Figure check: edge_p99: b', 'edge_p99@walk: c'], **on)[0], 0)
        self.assertEqual([(d['result'], d['said'], d['reason']) for d in self.meta()['approvals'][-1]['despite']], [('warn', f'Import: {self.POSE}', 'a'), ('fail', 'Figure check: edge_p99 3 (wanted <= 1)', 'b'), ('fail', 'Figure check: edge_p99@walk 3 (wanted <= 1)', 'c')])

    def test_one_that_cannot_be_written_down_is_not_made(self):
        os.remove(log := os.path.join(self.harness, 'workshop-approvals.jsonl')); self.let('Robin'); before = self.meta()
        with mock.patch.object(model, '_log_approval', side_effect=OSError('full')): self.assertRaisesRegex(model.ModelError, 'nothing approved', model.approve_for_owner, self.ID, 1, self.sum(), 'x')
        with mock.patch.object(model, 'replace_held', side_effect=model.Changed('meta.json changed')): self.assertRaisesRegex(model.ModelError, 'changed', model.approve_for_owner, self.ID, 1, self.sum(), 'x')
        self.assertEqual(self.meta(), before); self.assertEqual([x['decision'] for x in self.lines()], ['clicked', 'approved', 'not made']); self.assertTrue(log)

    def test_the_rule_is_the_pages(self):
        with open(os.path.join(HERE, 'fixtures', 'against-approving.json'), encoding='utf-8') as fh: cases = json.load(fh)['cases']
        self.assertGreater(len(cases), 15)
        for i, c in enumerate(cases):
            top = os.path.join(self.d, f'case-{i}'); v = os.path.join(top, 'v1'); self.write(os.path.join(v, 'model.json'), json.dumps(c.get('record', {})))
            for key, name in (('index', 'index.json'), ('stats', 'stats.json')):
                if key in c: self.write(os.path.join(v, 'review', name), c[key] if isinstance(c[key], str) else json.dumps(c[key]))
            self.assertEqual(model.against_approving(top, {'v': 1, **({'no_sheet': c['no_sheet']} if 'no_sheet' in c else {})}), c['against'], c['what'])

    def test_look_says_what_there_is_to_judge(self):
        code, out, _ = self.run_tool('look', self.ID); self.assertEqual(code, 0); self.assertEqual(out.split('\n')[1:-1], [f'files: {self.sum()}', 'asked: A grumpy baker, flour on his apron', f'look at: {self.folder}/v1/review/turntable.mp4', 'against it: nothing', 'it waits for a yes'])
        self.approve(1); self.assertIn('it waits for no yes (approved)', self.run_tool('look', self.ID, '--v', '1')[1]); self.assertEqual(self.run_tool('look', self.ID, '--v', '3')[::2], (1, 'refused: v3 is not handed in\n'))

    def test_an_approval_says_whose_it_is(self):
        good = {'v': 1, 'at': model.now(), 'by': 'assistant', 'name': 'Robin', 'looked': 'x'}; bad = lambda **k: [p for p in model.meta_problems(dict(self.meta(), approvals=[{a: b for a, b in {**good, **k}.items() if b is not None}]))]
        self.assertEqual(bad(), []); self.assertIn('approvals.0.name: missing', bad(name=None)[0]); self.assertIn('approvals.0.looked: missing', bad(looked=None)[0]); self.assertEqual(keys(bad(by='owner')), ['approvals.0.name', 'approvals.0.looked']); self.assertEqual(bad(by='owner', name=None, looked=None), []); self.assertIn('one of owner, assistant', bad(by='alma')[0])
        ok = [{'result': 'fail', 'said': 'Rig', 'reason': 'x'}]; self.assertEqual(bad(despite=ok), []); self.assertEqual(keys(bad(by='owner', name=None, looked=None, despite=ok)), ['approvals.0.despite'])
        for wrong in ([], 'x', [{}], [{'result': 'warn', 'said': 'Rig'}], [{**ok[0], 'reason': ' '}], [{**ok[0], 'result': 'pass'}], [{**ok[0], 'more': 1}]): self.assertEqual(keys(bad(despite=wrong)), ['approvals.0.despite'], wrong)


if __name__ == '__main__':
    unittest.main()
