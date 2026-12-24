"""Offline tests of generate.py: a character's model quoted and run on the fal stand-in (tools/fal/standin.py), in the
film's style, into cast/<CID>-<name>/model/source/, with a `generated` block model.py accepts.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_generate.py [-v]
Never calls fal; the films are test_fal.py's (scratch.nosync/, removed after)."""
import json, os, subprocess, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'fal'))
import fallib as fal, model, prompt as prompts, style as styles
from test_fal import Fal, TRIPO, TRELLIS, MESHY, RIG, NEW_FILM, say

GENERATE = os.path.join(HERE, 'generate.py')
TEXT = 'tripo3d/h3.1/text-to-3d'


class Generate(Fal):
    def gen(self, *args):
        r = subprocess.run([sys.executable, GENERATE, *args], env=self.env, capture_output=True, text=True, cwd=STUDIO)
        self.outputs += [r.stdout, r.stderr]
        return r.returncode, r.stdout, r.stderr

    def generator(self, eid):
        p = styles.frozen(self.film)
        with open(p, encoding='utf-8') as fh:
            st = json.load(fh)
        st['modelling']['generator'] = eid
        with open(p, 'w', encoding='utf-8') as fh:
            json.dump(st, fh)

    def test_text_prompt_from_style(self):
        code, out, err = self.gen('quote', self.film, '--cid', 'C01', '--prompt', 'a grumpy baker in an apron.')
        self.assertEqual((code, err), (0, ''))
        self.assertTrue(out.startswith('quote C01-model-1: '), out)
        q = self.quote_file()
        self.assertEqual(q['endpoint'], TEXT)
        st = styles.load(None, self.film)
        self.assertEqual(q['items'][0]['input'], {'face_limit': 15000, 'negative_prompt': st['modelling']['avoid'],
                                                  'prompt': prompts.assemble(st, 'a grumpy baker in an apron')})
        self.assertEqual((q['what'], q['label'], q['stage']), ('C01 Anna model · 15,000 faces', 'C01 model v1 source', '2 Characters'))

    def test_creature_prompt(self):
        code, _, err = self.gen('quote', self.film, '--cid', 'C01', '--prompt', 'a brown dog', '--kind', 'creature')
        self.assertEqual((code, err), (0, ''))
        st = styles.load(None, self.film)
        self.assertEqual(self.quote_file()['items'][0]['input']['prompt'], prompts.assemble(st, 'a brown dog', 'creature'))
        self.assertTrue(prompts.assemble(st, 'a brown dog', 'creature').endswith(', a brown dog, ' + prompts.CREATURE))
        code, out, err = self.gen('quote', self.film, '--cid', 'C01', '--image', 'cast/C01-anna/pick.png', '--kind', 'creature')
        self.assertEqual((code, out), (1, ''))
        self.assertTrue(err.startswith('--kind creature sets the prompt\'s words, and an image has none'), err)

    def test_style_limits_per_endpoint(self):
        for eid, want in ((MESHY, {'target_polycount': 15000}), (TRIPO, {'face_limit': 15000})):
            code, _, err = self.gen('quote', self.film, '--cid', 'C01', '--image', 'cast/C01-anna/pick.png', '--endpoint', eid)
            self.assertEqual((code, err), (0, ''), eid)
            qid = sorted(os.listdir(os.path.join(self.film, 'fal', 'quotes')))[-1][:-5]
            self.assertEqual(self.quote_file(qid)['items'][0]['input'],
                             {**fal.endpoint(eid)['defaults'], **want, 'image_url': {'file': 'cast/C01-anna/pick.png'}}, eid)
        import generate
        self.assertEqual(generate.style_inputs(fal.endpoint(RIG), styles.load(None, self.film)), ({}, None, []))
        self.assertEqual(generate.style_inputs(fal.endpoint(TRELLIS), styles.load(None, self.film))[0], {'decimation_target': 15000})

    def test_poly_budget_clamped_with_a_warning(self):
        p = styles.frozen(self.film)
        with open(p, encoding='utf-8') as fh:
            st = json.load(fh)
        st['modelling']['poly_budget'] = 500
        with open(p, 'w', encoding='utf-8') as fh:
            json.dump(st, fh)
        code, _, err = self.gen('quote', self.film, '--cid', 'C01', '--prompt', 'a baker')
        self.assertEqual((code, err), (0, f'warning: the style\'s poly budget 500 is below {TEXT}\'s face_limit minimum 1000; '
                                          '1000 is sent\n'))
        q = self.quote_file()
        self.assertEqual((q['items'][0]['input']['face_limit'], q['what']), (1000, 'C01 Anna model · 1,000 faces'))

    def test_frozen_style_wins(self):
        code, out, err = self.gen('quote', self.film, '--cid', 'C01', '--prompt', 'a baker', '--style', 'cute')
        self.assertEqual((code, out, err), (1, '', 'the film\'s style is blocky v2, not cute; a film keeps its frozen style '
                                                   '(leave out --style, or use an experiment film without one)\n'))
        self.assertEqual(self.gen('quote', self.film, '--cid', 'C01', '--prompt', 'a baker', '--style', 'blocky')[0], 0)
        self.assertEqual(self.quote_file()['what'], 'C01 Anna model · 15,000 faces')

    def test_experiment_film_takes_any_style(self):
        film = os.path.join(self.d, 'experiment')
        r = subprocess.run([sys.executable, NEW_FILM, film, '--title', 'Experiment', '--code', 'EX'], env=self.env,
                           capture_output=True, text=True, cwd=STUDIO)
        self.assertEqual(r.returncode, 0, r.stderr)
        os.makedirs(os.path.join(film, 'cast', 'C01-baker'))
        code, _, err = self.gen('quote', film, '--cid', 'C01', '--prompt', 'a baker')
        self.assertEqual(code, 2)
        self.assertTrue(err.endswith('no frozen style; run tools/blender/style.py copy --film ' + film + ', or give --style <id>\n'), err)
        for style, faces in (('blocky', 15000), ('cute', 30000)):
            code, _, err = self.gen('quote', film, '--cid', 'C01', '--prompt', 'a baker', '--style', style)
            self.assertEqual((code, err), (0, ''), style)
        qs = [self.quote_file_in(film, f'C01-model-{n}') for n in (1, 2)]
        self.assertEqual([q['items'][0]['input']['face_limit'] for q in qs], [15000, 30000])
        self.assertEqual([q['what'] for q in qs], ['C01 Baker model · style blocky v2 · 15,000 faces',
                                                   'C01 Baker model · style cute v2 · 30,000 faces'])
        self.assertEqual(qs[1]['items'][0]['input']['prompt'], prompts.assemble(styles.load('cute'), 'a baker'))

    def test_blender_film_without_its_copy_takes_only_its_brief_style(self):
        os.remove(styles.frozen(self.film))
        for more in ((), ('--style', 'cute')):
            code, out, err = self.gen('quote', self.film, '--cid', 'C01', '--prompt', 'a baker', *more)
            self.assertEqual((code, out), (2, ''), more)
            self.assertIn('run tools/blender/style.py copy --film', err)
            self.assertIn('(the brief says style blocky' + (', not cute' if more else '') + '; a Blender film quotes in its own style)', err)
        code, _, err = self.gen('quote', self.film, '--cid', 'C01', '--prompt', 'a baker', '--style', 'blocky')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.quote_file()['what'], 'C01 Anna model · style blocky v2 · 15,000 faces')

    def quote_file_in(self, film, qid):
        with open(os.path.join(film, 'fal', 'quotes', f'{qid}.json'), encoding='utf-8') as fh:
            return json.load(fh)

    def test_style_generator_used_when_on_else_default_with_warning(self):
        self.generator(MESHY)
        code, _, err = self.gen('quote', self.film, '--cid', 'C01', '--image', 'cast/C01-anna/pick.png')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.quote_file()['endpoint'], MESHY)
        self.setting(f'HARNESS_FAL_ENDPOINTS={TRIPO},{TEXT}\n')
        code, _, err = self.gen('quote', self.film, '--cid', 'C01', '--image', 'cast/C01-anna/pick.png')
        self.assertEqual((code, err), (0, f'warning: the style\'s generator {MESHY} is not on; the default is used\n'))
        self.assertEqual(self.quote_file('C01-model-2')['endpoint'], TRIPO)

    def test_trellis_not_for_characters(self):
        """TRELLIS 2's catalogue entry says characters: false (open meshes in pieces): refused when named, passed over
        as the style's generator; props may still use it through fal.py"""
        self.assertIs(fal.catalogue()['endpoints'][TRELLIS]['characters'], False)
        code, out, err = self.gen('quote', self.film, '--cid', 'C01', '--image', 'cast/C01-anna/pick.png', '--endpoint', TRELLIS)
        self.assertEqual((code, out), (1, ''))
        self.assertIn(f'{TRELLIS}: its models are not for characters', err)
        self.assertFalse(os.path.isdir(os.path.join(self.film, 'fal', 'quotes')) and os.listdir(os.path.join(self.film, 'fal', 'quotes')))
        self.generator(TRELLIS)
        code, _, err = self.gen('quote', self.film, '--cid', 'C01', '--image', 'cast/C01-anna/pick.png')
        self.assertEqual((code, err), (0, f'warning: the style\'s generator {TRELLIS} is not for characters; the default is used\n'))
        self.assertEqual(self.quote_file()['endpoint'], TRIPO)
        self.assertEqual(self.fal('quote', self.film, '--endpoint', TRELLIS, '--input', self.put('prop.json', [{'image_url': {'file': 'cast/C01-anna/pick.png'}}]),
                                  '--for', 'P01', '--kind', 'model', '--what', 'P01 Cup model', '--stage', '3 Locations')[0], 0)

    def test_image_must_be_in_film(self):
        outside = self.put('face.png', 'x')
        for image in (os.path.relpath(outside, self.film), 'cast/C01-anna/none.png'):
            code, out, err = self.gen('quote', self.film, '--cid', 'C01', '--image', image)
            self.assertEqual((code, out), (1, ''), image)
        self.assertEqual(self.gen('quote', self.film, '--cid', 'C09', '--image', 'cast/C01-anna/pick.png')[0], 1)

    def test_run_writes_source_and_generated_block_passes_model_check(self):
        self.assertEqual(self.gen('quote', self.film, '--cid', 'C01', '--image', 'cast/C01-anna/pick.png')[0], 0)
        c = self.card('GO-FAL-C01-model-1')
        self.assertEqual((c['ask'], c['at']), ('go', 'sheet'))
        self.assertTrue(c['cost'].startswith(f'€{say(0.3)} '), c['cost'])
        self.assertEqual(self.gen('run', self.film, '--quote', 'C01-model-1')[0], 3)
        self.answer('GO-FAL-C01-model-1', True)
        code, out, err = self.gen('run', self.film, '--quote', 'C01-model-1')
        self.assertEqual((code, err), (0, ''))
        src = os.path.join(self.film, 'cast', 'C01-anna', 'model', 'source')
        self.assertEqual(sorted(os.listdir(src)), ['C01-tripo-v2-5-image-to-3d-1.fal.json', 'C01-tripo-v2-5-image-to-3d-1.glb'])
        block = json.loads(out.split('\n', 1)[1])['generated']
        rid = self.quote_file()['jobs'][0]['job_id']
        self.assertEqual(block, {'kind': 'generated', 'service': 'fal.ai · Tripo v2.5 image-to-3D', 'endpoint': TRIPO,
                                 'job_id': rid, 'cost': {'amount': 0.3, 'currency': 'USD'}, 'images': ['../pick.png']})
        record = {'id': 'C01', 'name': 'Anna', 'version': 1, 'made': '2026-12-21', 'height': 1.7,
                  'style': {'id': 'blocky', 'version': 1}, 'provenance': block}
        self.assertEqual(model.problems(record), [])
        self.assertEqual(len(self.fal_rows()), 1)
        self.assertIn(f'| {rid} |', self.fal_rows()[0])

    def library_model(self):
        """A library model that starts generated, and its bench"""
        library = os.path.join(self.d, 'library')
        was = os.environ.get('HARNESS_LIBRARY')
        self.addCleanup(lambda: os.environ.pop('HARNESS_LIBRARY', None) if was is None else os.environ.update(HARNESS_LIBRARY=was))
        os.environ['HARNESS_LIBRARY'] = library
        folder = model.new_model('grumpy-baker', 'Grumpy baker', 'character', 'cute', 'a grumpy baker', 'generate')
        return folder, model.make_bench(folder, 1.0)[0]

    def test_a_library_models_start(self):
        """#115: in a bench nothing covers a paid job, so a quote always waits on its card, --go or not; nothing is sent before
        the go; after it the file, its receipt and its generated provenance reach the library's v1 and source/"""
        folder, bench = self.library_model()
        code, out, err = self.gen('quote', bench, '--cid', 'C01', '--prompt', 'a grumpy baker with a flat cap', '--go', 'they said yes in the chat')
        self.assertEqual((code, err), (0, ''))
        self.assertTrue(out.startswith(f'quote C01-model-1: €{say(0.3)} (about $0.30, ') and out.endswith('; waits for the go on GO-FAL-C01-model-1\n'), out)
        c = self.card('GO-FAL-C01-model-1', bench)
        self.assertEqual((c['ask'], c['title']), ('go', 'C01 Grumpy Baker model · 30,000 faces: Tripo H3.1 text-to-3D on fal.ai'))
        self.assertTrue(c['cost'].endswith(f'· fal budget: €{say(0.3)} of €10 after it'), c['cost'])
        self.assertIn('Covered by: they said yes in the chat, but a library model\'s paid jobs each wait for your go on their card.', c['text'])
        self.assertEqual(self.gen('run', bench, '--quote', 'C01-model-1')[0], 3)
        with open(os.path.join(bench, 'review', 'cards.json'), encoding='utf-8') as fh:
            cards = json.load(fh)
        card = cards['sections'][0]['cards'][0]
        for change in ({'ask': None}, {'answer': {'option': 'no', 'at': '2026-12-24T10:00:00Z'}}):      # a card without its question, one said no to
            with open(os.path.join(bench, 'review', 'cards.json'), 'w', encoding='utf-8') as fh:
                json.dump({**cards, 'sections': [{**cards['sections'][0], 'cards': [{**card, **change}]}]}, fh)
            self.assertEqual(self.gen('run', bench, '--quote', 'C01-model-1')[0], 3, change)
        self.assertEqual((self.stand.submits, '| fal.ai' in self.spend(bench)), (0, False))
        with open(os.path.join(bench, 'review', 'cards.json'), 'w', encoding='utf-8') as fh:
            json.dump({**cards, 'sections': [{**cards['sections'][0], 'cards': [{**card, 'answer': True}]}]}, fh)
        code, out, err = self.gen('run', bench, '--quote', 'C01-model-1')
        self.assertEqual((code, err, self.stand.submits), (0, '', 1))
        block = json.loads(out.split('\n', 1)[1])['generated']
        self.assertEqual((block['kind'], block['cost'], 'a grumpy baker with a flat cap' in block['prompt']), ('generated', {'amount': 0.3, 'currency': 'USD'}, True))
        self.assertEqual(self.spend(bench).count('| fal.ai'), 1)
        # what the import, the rig and the face make of it (Blender's part), then publish
        d, name = os.path.join(bench, 'cast', 'C01-grumpy-baker', 'model'), 'C01-h3-1-text-to-3d-1'
        with open(os.path.join(STUDIO, 'tools', 'previz', 'fixtures', 'proportions', 'blocky.json')) as fh:
            fit = model.bodies.from_landmarks(json.load(fh)['landmarks'], 1.0, fit='test')
        os.makedirs(os.path.join(d, 'v1', 'check'))
        for path, data in (('model.json', {'id': 'C01', 'name': 'Grumpy Baker', 'version': 1, 'made': '2026-12-24', 'height': 1.0, 'style': {'id': 'cute', 'version': 2},
                                           'provenance': model.provenance_from_receipt(os.path.join(d, 'source', name + '.fal.json')), 'rig': {'kind': 'auto_weights'},
                                           'face': {'mouth': 'texture'}, 'proportions': fit, 'checks': {'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'}}),
                           (model.IMPORT, {'source': {'name': name + '.glb', 'sha256_before': model.file_sum(os.path.join(d, 'source', name + '.glb'))}}), ('C01-model-v1.blend', '')):
            with open(os.path.join(d, 'v1', path), 'w', encoding='utf-8') as fh:
                json.dump(data, fh)
        self.assertEqual(model.publish_bench(folder, 1), (1, 1))
        self.assertEqual(sorted(os.listdir(os.path.join(folder, 'source'))), [name + '.fal.json', name + '.glb'])
        self.assertEqual(model.load(os.path.join(folder, 'v1', 'model.json'))['provenance'], block)
        self.assertEqual(model.library_problems(folder)[2:], ([], []))

    def test_a_bench_is_known_by_its_model(self):
        _, bench = self.library_model()
        self.assertEqual((fal.is_bench(bench), fal.is_bench(bench + '/'), fal.is_bench(self.film)), (True, True, False))
        self.assertFalse(fal.is_bench(self.new_film('bench')))                   # a film of that name


if __name__ == '__main__':
    unittest.main()
