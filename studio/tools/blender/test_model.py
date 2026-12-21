"""Offline tests of the Blender model records: model.py's check of a model.json (every field, the provenance kinds and
their licence and spend rules, rig, face, the folder check), the cast list, check --film and credits --film.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_model.py [-v]
Each case works in a tiny film or library of its own under the studio's scratch.nosync/ (no network, no spend); the
folder is removed after."""
import copy, json, os, shutil, subprocess, sys, tempfile, unittest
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
        self.assertIn('extra: not a model key (a model has id, name, kind, version, made, height, style, provenance, rig, face, checks, notes)', probs)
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
        self.assertEqual(keys(model.problems(record(rig={'kind': 'external', 'map': 'vrm\n'}))), ['rig.map'])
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
        for rig in ({'kind': 'rigid_parts', 'map': 'Mixamo'}, {'kind': 'external', 'map': 3}):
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
        ok = [{'kind': 'rigid_parts'}, {'kind': 'auto_weights', 'map': None}, {'kind': 'external', 'map': 'mixamo'},
              {'kind': 'external', 'map': 'meshy', 'paid': {k: GENERATED[k] for k in ('service', 'endpoint', 'job_id', 'cost')}}]
        for rig in ok:
            self.assertEqual(model.problems(record(rig=rig)), [], rig)
        refused = [({'kind': 'external'}, 'rig.map: missing'), ({'kind': 'rigid_parts', 'map': 'mixamo'}, 'rig.map: not with kind rigid_parts'),
                   ({'kind': 'external', 'map': 'Mixamo'}, 'rig.map: null, or a bone-map id'),
                   ({'kind': 'auto_weights', 'paid': {'service': 'fal.ai'}}, 'rig.paid.endpoint: missing'),
                   ({'kind': 'auto_weights', 'paid': {**{k: GENERATED[k] for k in ('service', 'endpoint', 'job_id', 'cost')}}}, 'rig.paid: not with kind auto_weights'),
                   ({'map': 'vrm'}, 'rig.kind: missing'), ({'kind': 'external', 'map': 'vrm', 'bones': 1}, 'rig.bones: not a rig key')]
        for rig, said in refused:
            probs = model.problems(record(rig=rig))
            self.assertTrue(any(p.startswith(said) for p in probs), (rig, probs))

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

    def test_prop_has_no_face(self):
        prop = record(kind='prop', height=None)
        self.assertEqual(model.problems(prop), [])
        self.assertEqual(model.problems(dict(prop, face={'mouth': 'none'}, rig={'kind': 'rigid_parts'})),
                         ['rig: a prop has none (null)', 'face: a prop has none (null)'])
        self.assertEqual(model.problems(record(height=None)), ['height: missing (a character needs its standing height in metres)'])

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


if __name__ == '__main__':
    unittest.main()
