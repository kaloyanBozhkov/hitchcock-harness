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
import model, prompt as prompts, style as styles
from test_fal import Fal, TRIPO, eur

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
        self.assertEqual(q['items'][0]['input'], {'prompt': prompts.assemble(styles.load(None, self.film), 'a grumpy baker in an apron')})
        self.assertEqual((q['what'], q['label'], q['stage']), ('C01 Anna model', 'C01 model v1 source', '2 Characters'))

    def test_style_generator_used_when_on_else_default_with_warning(self):
        self.generator('fal-ai/trellis-2')
        code, _, err = self.gen('quote', self.film, '--cid', 'C01', '--image', 'cast/C01-anna/pick.png')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.quote_file()['endpoint'], 'fal-ai/trellis-2')
        self.setting(f'HARNESS_FAL_ENDPOINTS={TRIPO},{TEXT}\n')
        code, _, err = self.gen('quote', self.film, '--cid', 'C01', '--image', 'cast/C01-anna/pick.png')
        self.assertEqual((code, err), (0, 'warning: the style\'s generator fal-ai/trellis-2 is not on; the default is used\n'))
        self.assertEqual(self.quote_file('C01-model-2')['endpoint'], TRIPO)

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
        self.assertTrue(c['cost'].startswith(f'€{eur(0.3):.2f} '), c['cost'])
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


if __name__ == '__main__':
    unittest.main()
