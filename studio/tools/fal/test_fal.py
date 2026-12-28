"""Offline tests of the fal client (tools/fal/fallib.py and fal.py): the settings and the key, the catalogue, the price, the
film's cap, the quote and its card, the gate, a run against the stand-in (tools/fal/standin.py), resuming, failures,
settling, and the key never anywhere it should not be.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/fal/test_fal.py [-v]
Never calls fal: every request goes to the stand-in on 127.0.0.1 (HARNESS_FAL_TEST_URL), with a fake key. Each case
works in a tiny film of its own under the studio's scratch.nosync/, made by new_film.py --video blender; removed after."""
import copy, datetime, json, os, re, shutil, socket, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import fallib
from standin import StandIn, FILE_BYTES

SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
FAL = os.path.join(HERE, 'fal.py')
NEW_FILM = os.path.join(STUDIO, 'tools', 'film', 'new_film.py')
KEY = 'test-key-NOT-REAL-' + os.urandom(8).hex()
TRIPO = 'tripo3d/tripo/v2.5/image-to-3d'
TRELLIS, MESHY, RIG, FLUX = 'fal-ai/trellis-2', 'fal-ai/meshy/v6/image-to-3d', 'fal-ai/meshy/rigging', 'fal-ai/flux-2'
HUNYUAN = 'fal-ai/hunyuan-3d/v3.1/pro/image-to-3d'
ELEVEN, MINIMAX, CLONE, KOKORO = ('elevenlabs/tts/eleven-v4', 'fal-ai/minimax/speech-2.8-hd', 'fal-ai/minimax/voice-clone',
                                  'fal-ai/kokoro/american-english')
RATE = fallib.catalogue()['eur_per_usd']['rate']
SETTINGS = ('FAL_KEY', 'HARNESS_FAL_ENDPOINTS', 'HARNESS_FAL_DEFAULT_3D_TEXT', 'HARNESS_FAL_DEFAULT_3D_IMAGE', 'HARNESS_FAL_DEFAULT_IMAGE',
            'HARNESS_FAL_DEFAULT_VOICE', 'HARNESS_FAL_BUDGET_EUR', 'HARNESS_FAL_EUR_PER_USD', 'HARNESS_FAL_ASK', 'HARNESS_FAL_TEST_URL', 'HARNESS_APP', 'HARNESS_DIR')


def tmpdir(prefix):
    os.makedirs(SCRATCH, exist_ok=True)
    return tempfile.mkdtemp(prefix=prefix, dir=SCRATCH)


def eur(usd):
    return round(usd * RATE, 4)


def say(usd):
    """The € of a request as its row and card write it."""
    return fallib.cents(eur(usd))


class Fal(unittest.TestCase):
    """A film, an app folder with its .env.local, the stand-in, and the key scan after every case."""
    @classmethod
    def setUpClass(cls):
        cls.stand = StandIn(KEY).start()

    @classmethod
    def tearDownClass(cls):
        cls.stand.stop()

    def setUp(self):
        self.d = tmpdir('faltest-')
        self.addCleanup(shutil.rmtree, self.d, True)
        self.app = os.path.join(self.d, 'app')
        os.makedirs(self.app)
        self.stand.scenario = copy.deepcopy(StandIn(KEY).scenario)
        self.stand.log.clear()
        self.stand.submits = 0
        self.stand.payloads.clear()
        self.stand.rids.clear()
        self.stand.jobs.clear()
        self.stand.audio = FILE_BYTES
        self.stand.uploads.clear()
        self.stand.billing_calls.clear()
        self.stand.headers.clear()
        self.stand.deleted.clear()
        self.stand.estimates.clear()
        self.env = {k: v for k, v in os.environ.items() if k not in SETTINGS}
        self.env.update({'HARNESS_APP': self.app, 'FAL_KEY': KEY, 'HARNESS_FAL_TEST_URL': self.stand.url,
                         'PYTHONDONTWRITEBYTECODE': '1'})
        self.outputs = []
        self.film = self.new_film('film')
        os.makedirs(os.path.join(self.film, 'cast', 'C01-anna'))
        with open(os.path.join(self.film, 'cast', 'C01-anna', 'pick.png'), 'wb') as fh:
            fh.write(b'\x89PNG anna')
        self.patch = mock.patch.dict(os.environ, {k: v for k, v in self.env.items() if k in SETTINGS}, clear=False)
        for k in SETTINGS:
            os.environ.pop(k, None)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        for k in SETTINGS:
            os.environ.pop(k, None)
        for d, _, files in os.walk(self.d):
            for n in files:
                if n == '.env.local':           # where a test put the key
                    continue
                with open(os.path.join(d, n), 'rb') as fh:
                    self.assertNotIn(KEY.encode(), fh.read(), os.path.join(d, n))
        for text in self.outputs:
            self.assertNotIn(KEY, text)
        self.assertFalse([e for e in self.stand.log if e[2] == 'other'], 'a wrong Authorization header was sent')

    def new_film(self, name):
        film = os.path.join(self.d, name)
        r = subprocess.run([sys.executable, NEW_FILM, film, '--title', 'Fal Test', '--code', 'FT', '--video', 'blender',
                            '--style', 'blocky'], env=self.env, capture_output=True, text=True, cwd=STUDIO)
        self.assertEqual(r.returncode, 0, r.stderr)
        return film

    def fal(self, *args, env=None):
        r = subprocess.run([sys.executable, FAL, *args], env={**self.env, **(env or {})}, capture_output=True, text=True,
                           cwd=STUDIO)
        self.outputs += [r.stdout, r.stderr]
        return r.returncode, r.stdout, r.stderr

    def put(self, name, data):
        p = os.path.join(self.d, name)
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(data if isinstance(data, str) else json.dumps(data))
        return p

    def setting(self, text):
        with open(os.path.join(self.app, '.env.local'), 'w') as fh:
            fh.write(text)

    def quote(self, *more, input=None, endpoint=TRIPO, film=None, env=None):
        inp = self.put('input.json', input if input is not None else {'image_url': {'file': 'cast/C01-anna/pick.png'}})
        return self.fal('quote', film or self.film, '--endpoint', endpoint, '--input', inp, '--for', 'C01', '--kind', 'model',
                        '--what', 'C01 Anna model', '--stage', '2 Characters', '--label', 'C01 model v1 source', *more, env=env)

    def cards(self, film=None):
        with open(os.path.join(film or self.film, 'review', 'cards.json'), encoding='utf-8') as fh:
            return json.load(fh)

    def card(self, cid, film=None):
        return next(c for s in self.cards(film)['sections'] for c in s['cards'] if c.get('id') == cid)

    def answer(self, cid, value):
        d = self.cards()
        next(c for s in d['sections'] for c in s['cards'] if c.get('id') == cid)['answer'] = value
        with open(os.path.join(self.film, 'review', 'cards.json'), 'w', encoding='utf-8') as fh:
            json.dump(d, fh)

    def bench(self, model='anna'):
        """A library model's folder with a bench in it: a film as model.py bench leaves it, as far as the fal client goes"""
        folder = os.path.join(self.d, 'library', 'models', model)
        os.makedirs(folder)
        with open(os.path.join(folder, 'meta.json'), 'w') as fh:
            fh.write('{}')
        bench = os.path.join(folder, 'bench')
        shutil.copytree(self.film, bench)
        return bench

    def press(self, film, qid='C01-model-1', log=True, **line):
        """The owner's yes on the model's page, as the app leaves it (src/server/workshop/actions.ts answerPaid): a line in the
        log of clicks with the quote's sum, then the answer on the card"""
        c = self.card(f'GO-FAL-{qid}', film)
        if log:
            os.makedirs(os.path.join(self.app, 'harness'), exist_ok=True)
            with open(os.path.join(self.app, 'harness', 'workshop-approvals.jsonl'), 'a', encoding='utf-8') as fh:
                fh.write(json.dumps({'at': '2026-12-24T10:00:00Z', 'model': os.path.basename(os.path.dirname(os.path.realpath(film))), 'v': None, 'what': 'job',
                                     'quote': qid, 'sum': c['sum'], 'yes': True, 'decision': 'clicked', 'origin': {}, **line}) + '\n')
        self.edit(film, qid, lambda q, card: card.update(answer=True))

    def edit(self, film, qid, change):
        """change(quote, card) made by hand in both files"""
        paths = [os.path.join(film, 'fal', 'quotes', f'{qid}.json'), os.path.join(film, 'review', 'cards.json')]
        with open(paths[0], encoding='utf-8') as a, open(paths[1], encoding='utf-8') as b:
            q, d = json.load(a), json.load(b)
        change(q, next(c for s in d['sections'] for c in s['cards'] if c.get('id') == f'GO-FAL-{qid}'))
        for p, data in zip(paths, (q, d)):
            with open(p, 'w', encoding='utf-8') as fh:
                json.dump(data, fh)

    def run_in(self, film, qid='C01-model-1'):
        return self.fal('run', film, '--quote', qid, '--out', 'cast/C01-anna/model/source', '--name', qid)

    def spend(self, film=None):
        with open(os.path.join(film or self.film, 'spend.md'), encoding='utf-8') as fh:
            return fh.read()

    def fal_rows(self):
        return [l for l in self.spend().split('\n') if '| fal.ai' in l]

    def add_spent(self, eur_amount, usd='1.00'):
        fallib.add_row(self.film, {'date': '2026-12-20', 'stage': '2 Characters', 'service': 'fal.ai · TRELLIS 2',
                                   'job id': '11111111-2222-4333-8444-555555555555',
                                   'cost': (usd if usd.startswith('about') else f'${usd}') + (f' (€{eur_amount})' if eur_amount is not None else '')})

    def run_quote(self, *more, qid='C01-model-1'):
        return self.fal('run', self.film, '--quote', qid, '--out', 'cast/C01-anna/model/source', '--name', 'anna', *more)

    def quote_file(self, qid='C01-model-1'):
        with open(os.path.join(self.film, 'fal', 'quotes', f'{qid}.json'), encoding='utf-8') as fh:
            return json.load(fh)


class Settings(Fal):
    def test_key_from_env(self):
        with mock.patch.dict(os.environ, {'FAL_KEY': KEY}):
            self.assertEqual(fallib.key(), KEY)

    def test_key_from_harness_app_env_local(self):
        os.environ.pop('FAL_KEY', None)
        self.setting(f'OTHER=1\nexport FAL_KEY="old"\nFAL_KEY="{KEY}"\n')
        self.assertEqual(fallib.key(), KEY)

    def test_key_from_repo_env_local(self):
        os.environ.pop('FAL_KEY', None)
        os.environ.pop('HARNESS_APP', None)
        with open(os.path.join(self.d, '.env.local'), 'w') as fh:
            fh.write(f"FAL_KEY='{KEY}'\n")
        with mock.patch.object(fallib, 'APP', self.d):
            self.assertEqual(fallib.key(), KEY)
        with mock.patch.object(fallib, 'APP', self.app):
            self.assertIsNone(fallib.key())

    def test_settings_from_env_local_first_and_fresh(self):
        os.environ['HARNESS_FAL_BUDGET_EUR'] = '70'
        self.assertEqual(fallib.settings()['budget_eur'], 70)
        self.setting('HARNESS_FAL_BUDGET_EUR=55\n')
        self.assertEqual(fallib.settings()['budget_eur'], 55)
        self.setting('HARNESS_FAL_BUDGET_EUR=60\nHARNESS_FAL_TEST_URL=https://queue.fal.run\n')
        self.assertEqual(fallib.settings()['budget_eur'], 60)
        self.assertEqual(fallib._bases()[1], self.stand.url)    # the stand-in from the environment, never the file's

    def test_status_never_prints_key(self):
        code, out, err = self.fal('status')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('FAL_KEY: set\n', out)
        code, out, _ = self.fal('status', '--json')
        self.assertTrue(json.loads(out)['key_set'])
        code, out, _ = self.fal('status', env={'FAL_KEY': ''})
        self.assertIn('FAL_KEY: not set (add FAL_KEY=… to .env.local in the harness folder)\n', out)

    def test_catalogue_ships_valid(self):
        self.assertEqual(fallib.catalogue_problems(fallib.catalogue()), [])
        self.assertEqual(self.fal('check-catalogue')[:2], (0, 'ok\n'))

    def test_catalogue_problems_named(self):
        cat = fallib.catalogue()
        cat['colour'] = 1
        e = cat['endpoints']
        e['Bad Id'] = {'label': 'x', 'kind': '3d-text', 'fields': {'prompt': 'prompt'}, 'output': 'o'}
        e['a/b'] = {'kind': 'rig', 'fields': {'model': 'm'}, 'output': 'o', 'price': {'usd': 1}, 'on': False,
                    'default_for': 'rig', 'size': 2}
        del e[TRIPO]['label']
        probs = fallib.catalogue_problems(cat)
        for want in ('colour: not a catalogue key', 'endpoints.Bad Id: not an endpoint id', 'endpoints.a/b.size: not a key',
                     f'endpoints.{TRIPO}.label: missing', 'endpoints.a/b.label: missing', 'endpoints.a/b.price.checked',
                     'endpoints.a/b.default_for: a blocked or off endpoint', 'default_for rig: more than one'):
            self.assertTrue(any(p.startswith(want) for p in probs), (want, probs))

    def test_hunyuan_blocked_everywhere(self):
        self.setting(f'HARNESS_FAL_ENDPOINTS={HUNYUAN},{TRIPO}\nHARNESS_FAL_DEFAULT_3D_IMAGE={HUNYUAN}\n')
        s = fallib.settings()
        self.assertNotIn(HUNYUAN, s['on'])
        self.assertIn(f'HARNESS_FAL_ENDPOINTS: {HUNYUAN} stays off: Hunyuan3D\'s licence does not cover the EU', s['warnings'])
        self.assertTrue(any(w.startswith(f'HARNESS_FAL_DEFAULT_3D_IMAGE: {HUNYUAN} stays off: Hunyuan3D') for w in s['warnings']))
        code, _, err = self.quote(endpoint=HUNYUAN)
        self.assertEqual((code, err), (1, f'{HUNYUAN} cannot be used: Hunyuan3D\'s licence does not cover the EU\n'))

    def test_settings_override_and_bad_values_warn(self):
        self.setting('HARNESS_FAL_ENDPOINTS=fal-ai/trellis-2, tripo3d/h3.1/text-to-3d\n'
                     'HARNESS_FAL_DEFAULT_3D_IMAGE=fal-ai/trellis-2\nHARNESS_FAL_BUDGET_EUR=80\nHARNESS_FAL_ASK=always\n')
        s = fallib.settings()
        self.assertEqual((s['on'], s['defaults']['3d-image'], s['budget_eur'], s['budget_from'], s['ask'], s['warnings']),
                         (['fal-ai/trellis-2', 'tripo3d/h3.1/text-to-3d'], 'fal-ai/trellis-2', 80.0, 'setting', 'always', []))
        code, out, _ = self.fal('status', '--json')
        j = json.loads(out)
        self.assertEqual(([e['id'] for e in j['endpoints']], j['budget_eur'], j['ask']),
                         (['fal-ai/trellis-2', 'tripo3d/h3.1/text-to-3d'], 80.0, 'always'))
        self.setting('HARNESS_FAL_ENDPOINTS=nope/x,fal-ai/trellis-2\nHARNESS_FAL_DEFAULT_3D_IMAGE=fal-ai/meshy/v6/image-to-3d\n'
                     'HARNESS_FAL_DEFAULT_3D_TEXT=fal-ai/trellis-2\nHARNESS_FAL_BUDGET_EUR=lots\n'
                     'HARNESS_FAL_EUR_PER_USD=-1\nHARNESS_FAL_ASK=sometimes\n')
        self.assertEqual(fallib.settings()['warnings'], [
            'HARNESS_FAL_ENDPOINTS: "nope/x" is not in the catalogue (studio/tools/fal/endpoints.json); left out',
            'HARNESS_FAL_DEFAULT_3D_TEXT: fal-ai/trellis-2 is not a 3d-text endpoint; there is no default',
            'HARNESS_FAL_DEFAULT_3D_IMAGE: fal-ai/meshy/v6/image-to-3d is not on (HARNESS_FAL_ENDPOINTS); fal-ai/trellis-2 is the default',
            'HARNESS_FAL_BUDGET_EUR: "lots" is not a number above 0; €10 a film applies',
            f'HARNESS_FAL_EUR_PER_USD: "-1" is not a number above 0; {RATE} ({fallib.catalogue()["eur_per_usd"]["checked"]}) applies',
            'HARNESS_FAL_ASK: "sometimes" is not uncovered or always; uncovered applies'])

    def test_new_endpoint_needs_no_code(self):
        cat = fallib.catalogue()
        cat['endpoints']['fal-ai/new-3d'] = {'label': 'New 3D', 'kind': '3d-image', 'on': False,
                                             'fields': {'image': 'image_url'}, 'output': 'model_glb', 'ext': '.glb',
                                             'price': {'usd': 0.5, 'unit': 'request', 'checked': '2026-12-21'}}
        path = self.put('endpoints.json', cat)
        self.setting('HARNESS_FAL_ENDPOINTS=fal-ai/new-3d\n')
        with mock.patch.object(fallib, 'CATALOGUE', path):
            q = fallib.quote(self.film, 'fal-ai/new-3d', {'image_url': {'file': 'cast/C01-anna/pick.png'}}, 'C01', 'model',
                             'C01 Anna model', '2 Characters')
        self.assertEqual((q['endpoint'], q['service']), ('fal-ai/new-3d', 'fal.ai · New 3D'))


class Price(Fal):
    def test_price_estimate_then_unit_then_table(self):
        self.assertEqual(self.fal('price', TRIPO)[:2], (0, f'$0.30 (€{say(0.3)}) · fal estimate\n'))
        self.stand.scenario['estimate'] = 'not_supported'
        checked = fallib.catalogue()['endpoints'][TRIPO]['price']['checked']
        # fal's unit price per request is not used either (#51): only a unit of characters is a price to trust
        self.assertEqual(self.fal('price', TRIPO)[:2], (0, f'$0.30 (€{say(0.3)}) · price table, checked {checked}\n'))
        self.stand.scenario['unit_price'] = None
        self.assertEqual(self.fal('price', TRIPO)[:2], (0, f'$0.30 (€{say(0.3)}) · price table, checked {checked}\n'))

    def test_price_key_refused_uses_table(self):
        self.stand.scenario['refuse'] = '/api/v1/models/pricing'
        code, out, err = self.fal('price', TRIPO)
        self.assertEqual((code, err), (0, ''))
        self.assertIn('· price table, checked', out)

    def test_price_no_key_uses_table_with_date(self):
        code, out, _ = self.fal('price', TRIPO, env={'FAL_KEY': ''})
        self.assertEqual(code, 0)
        self.assertIn('· price table, checked 2026-12-21', out)
        self.assertEqual(self.stand.log, [])

    def test_old_table_price_says_so(self):
        os.environ.pop('FAL_KEY', None)
        ep = fallib.endpoint(TRIPO)
        ep['price'] = {**ep['price'], 'checked': (datetime.date.today() - datetime.timedelta(days=91)).isoformat()}
        p = fallib.price(ep, [{}])
        self.assertTrue(fallib.price_words(p).endswith(', over 90 days ago'), fallib.price_words(p))


class Estimate(Fal):
    """#51: the estimate sees a film file as a placeholder link, fal's unit price is used only per characters, and the
    row's units are fal's billing unit in words."""
    def setUp(self):
        super().setUp()
        self.stand.scenario['estimate'] = 'fields'
        with open(os.path.join(self.film, 'cast', 'C01-anna', 'anna.glb'), 'wb') as fh:
            fh.write(b'glTF anna')

    def test_placeholder_link_prices_image_to_3d_and_rigging(self):
        p = fallib.price(fallib.endpoint(TRELLIS), [{'image_url': {'file': 'cast/C01/pick.png'}}])
        self.assertEqual((p['usd'], p['source'], p['per_item_units']), (0.3, 'estimate', ['1 generation']))
        p = fallib.price(fallib.endpoint(RIG), [{'model_url': {'file': 'cast/C01-anna/anna.glb'}, 'height_meters': 1.7}])
        self.assertEqual((p['usd'], p['source'], p['per_item_units']), (0.2, 'estimate', ['1 rig']))
        sent = [it['input'] for e in self.stand.estimates for it in e['items']]
        self.assertEqual(sent, [{'image_url': 'https://example.com/placeholder.png'},
                                {'model_url': 'https://example.com/placeholder.glb', 'height_meters': 1.7}])
        self.assertNotIn('cast/', json.dumps(self.stand.estimates))

    def test_placeholder_never_leaves_the_estimate(self):
        self.assertEqual(self.quote(endpoint=TRELLIS)[0], 0)
        q = self.quote_file()
        self.assertEqual(q['items'][0]['input']['image_url'], {'file': 'cast/C01-anna/pick.png'})
        self.answer('GO-FAL-C01-model-1', True)
        self.assertEqual(self.run_quote()[0], 0)
        self.assertNotIn('example.com', json.dumps(self.stand.payloads))
        self.assertIn('placeholder.png', json.dumps(self.stand.estimates))
        for d, _, files in os.walk(self.film):
            for n in files:
                with open(os.path.join(d, n), 'rb') as fh:
                    self.assertNotIn(b'example.com', fh.read(), n)
        rid = self.quote_file()['jobs'][0]['job_id']
        self.assertIn(f'| {rid} | 1 generation | $0.30 a request | about $0.30 (€{say(0.3)}) |', self.fal_rows()[0])

    def test_unit_price_not_per_characters_falls_to_the_catalogue(self):
        self.stand.scenario.update(estimate='not_supported', unit_price=0.01, unit='credits')
        p = fallib.price(fallib.endpoint(TRIPO), [{'image_url': {'file': 'cast/C01-anna/pick.png'}}])
        self.assertEqual((p['usd'], fallib.price_words(p)), (0.3, 'price table, checked 2026-12-21'))
        self.stand.scenario.update(estimate='fields', unit_price=0.80, unit='generations')
        p = fallib.price(fallib.endpoint(RIG), [{'height_meters': 1.7}])
        self.assertEqual((p['usd'], p['source']), (0.2, 'price table'))

    def test_units_words(self):
        u = fallib._units
        self.assertEqual([u({'metric': 'generations', 'quantity': '1', 'billing_unit': {'kind': 'unit', 'name': 'generation'}}),
                          u({'metric': 'rigs', 'quantity': '2', 'billing_unit': {'kind': 'unit', 'name': 'rig'}}),
                          u({'metric': 'characters', 'quantity': '500', 'billing_unit': {'kind': 'unit', 'name': 'character'}}),
                          u({'metric': 'generations', 'quantity': '1'}), u({'metric': 'units', 'quantity': '3'}),
                          u({'metric': 'generations', 'quantity': '1', 'billing_unit': {'kind': 'unit', 'name': 'generations'}})],
                         ['1 generation', '2 rigs', '500 characters', '1 generation', '3 units', '1 generation'])

    def test_table_price_refuses_an_input_it_is_not_for(self):
        self.stand.scenario['estimate'] = 'not_supported'
        code, _, err = self.quote(input={'image_url': {'file': 'cast/C01-anna/pick.png'}, 'texture': 'HD'})
        self.assertEqual((code, err), (1, f'the input: texture is "HD", but the catalogue\'s price of {TRIPO} is for texture '
                                          '"standard", and fal gave no estimate, so the price is not known: give texture '
                                          '"standard", or quote it with a FAL_KEY so that fal prices it\n'))
        self.assertFalse(os.path.isdir(os.path.join(self.film, 'fal', 'quotes')))
        self.assertEqual(self.quote(input={'image_url': {'file': 'cast/C01-anna/pick.png'}, 'texture': 'standard'})[0], 0)
        self.stand.scenario['estimate'] = 'ok'                 # fal's estimate prices what is asked: no refusal
        self.assertEqual(self.quote(input={'image_url': {'file': 'cast/C01-anna/pick.png'}, 'texture': 'HD'})[0], 0)
        cat = fallib.catalogue()
        cat['endpoints'][TRIPO]['price']['priced_as'] = []
        self.assertIn(f'endpoints.{TRIPO}.price.priced_as: an object of the input keys and values the price is for',
                      fallib.catalogue_problems(cat))


class Picture(Fal):
    """#51: a text-to-image endpoint, kind image, for concept pictures; its file is the first of the result's images."""
    def test_dig_reads_a_list_index_put_unchanged(self):
        r = {'images': [{'url': 'a'}, {'url': 'b'}]}
        self.assertEqual((fallib.dig(r, 'images.0'), fallib.dig(r, 'images.1.url'), fallib.dig(r, 'images.2'),
                          fallib.dig(r, 'images.x')), ({'url': 'a'}, 'b', None, None))
        self.assertEqual(fallib.put({}, 'a.0', 1), {'a': {'0': 1}})
        self.assertEqual((fallib.dig(r, 'images.*.url'), fallib.dig(r, 'images.*'), fallib.dig(r, 'url.*'),
                          fallib.dig({'images': []}, 'images.*.url')), (['a', 'b'], r['images'], None, []))
        self.assertEqual(fallib._kept(['a', f'see {self.stand.url}/x', 2, None]), ['a', 'see <link removed>', 2, None])

    def test_a_list_endpoint_follows_its_parent_and_is_no_default(self):
        s = fallib.settings()
        self.assertIn('hyper3d/rigging/animations', s['on'])
        self.assertIsNone(s['defaults']['list'])
        self.setting('HARNESS_FAL_ENDPOINTS=hyper3d/rigging\n')
        self.assertEqual(fallib.settings()['on'], ['hyper3d/rigging', 'hyper3d/rigging/animations'])
        self.setting('HARNESS_FAL_ENDPOINTS=tripo3d/h3.1/text-to-3d\n')
        self.assertEqual(fallib.settings()['on'], ['tripo3d/h3.1/text-to-3d'])
        self.assertEqual((fallib.parent('hyper3d/rigging/animations'), fallib.parent('fal-ai/flux-2')), ('hyper3d/rigging', None))

    def test_a_list_endpoint_is_never_quoted(self):
        code, out, err = self.quote(endpoint='hyper3d/rigging/animations', input={'category': 'canine'})
        self.assertEqual((code, out), (1, ''))
        self.assertTrue(err.startswith('hyper3d/rigging/animations is free and lists (kind list)'), err)
        self.assertEqual(fallib.endpoint('hyper3d/rigging/animations')['price']['usd'], 0)

    def test_image_kind_default_and_setting(self):
        s = fallib.settings()
        self.assertEqual((s['defaults']['image'], fallib.DEFAULT_SETTINGS['image']), (FLUX, 'HARNESS_FAL_DEFAULT_IMAGE'))
        self.setting(f'HARNESS_FAL_DEFAULT_IMAGE={TRELLIS}\n')
        self.assertEqual(fallib.settings()['warnings'],
                         [f'HARNESS_FAL_DEFAULT_IMAGE: {TRELLIS} is not an image endpoint; {FLUX} is the default'])

    def test_image_run_downloads_the_first_picture(self):
        code, _, err = self.quote('--at', 'sheet', input={'prompt': 'a grumpy baker, front view'}, endpoint=FLUX,
                                  env={'FAL_KEY': ''})
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.quote_file()['items'][0]['input'],
                         {'image_size': 'square_hd', 'num_images': 1, 'output_format': 'png', 'prompt': 'a grumpy baker, front view'})
        self.answer('GO-FAL-C01-model-1', True)
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (0, ''))
        src = os.path.join(self.film, 'cast', 'C01-anna', 'model', 'source')
        rid = self.quote_file()['jobs'][0]['job_id']
        self.assertEqual(sorted(os.listdir(src)), ['anna.fal.json', 'anna.png'])
        with open(os.path.join(src, 'anna.png'), 'rb') as fh:
            self.assertEqual(fh.read(), FILE_BYTES + f'{rid}.png'.encode())
        self.assertIn(f'| {rid} | 1 request | $0.012 a request | about $0.012 (€{say(0.012)}) |', self.fal_rows()[0])
        self.assertEqual(say(0.012), '0.0112')

    def test_an_upright_background_shows_its_own_price_before_the_go(self):
        words = {'prompt': 'a small bakery, nobody in it', 'image_size': {'width': 1056, 'height': 1888}}
        code, _, err = self.quote('--at', 'loc', input=[words] * 3, endpoint=FLUX, env={'FAL_KEY': ''})
        self.assertEqual((code, err), (0, ''))
        q = self.quote_file()
        self.assertEqual((q['price']['per_item_usd'], q['price']['source'], q['asks']), ([0.024] * 3, 'price table', True))
        card = self.card('GO-FAL-C01-model-1')
        self.assertEqual((card['ask'], card['at']), ('go', 'loc'))
        self.assertIn("€0.0672 (about $0.072", card['cost'])
        self.assertEqual(self.run_quote()[0], 3)                         # waits for the go
        self.assertEqual(self.stand.submits, 0)
        self.answer('GO-FAL-C01-model-1', True)
        self.assertEqual(self.run_quote()[0], 0)
        self.assertEqual([p['image_size'] for p in self.stand.payloads], [words['image_size']] * 3)
        os.environ.pop('FAL_KEY', None)
        ep = fallib.endpoint(FLUX)                                       # a square one and an upright one, each at its price
        self.assertEqual(fallib.price(ep, [{'prompt': 'a'}, words])['per_item_usd'], [0.012, 0.024])
        for k in ('num_images', 'seed'):                                 # a null is a key left out: never the cheaper price
            q = fallib.quote(self.film, FLUX, [{**words, k: None}], 'L01', 'picture', 'A background', '4 Locations and props', at='loc', dry_run=True)['quote']
            self.assertEqual((k, q['price']['usd'], q['price']['eur']), (k, 0.024, eur(0.024)))
        code, _, err = self.quote('--at', 'loc', input={**words, 'image_size': 'portrait_16_9'}, endpoint=FLUX, env={'FAL_KEY': ''})
        self.assertEqual(code, 1)
        self.assertIn('is for image_size "square_hd" or {"width": 1056, "height": 1888}, and fal gave no estimate', err)
        code, _, err = self.quote('--at', 'loc', input={**words, 'num_images': 4}, endpoint=FLUX, env={'FAL_KEY': ''})
        self.assertEqual(code, 1)
        self.assertIn('num_images is 4, but', err)                       # the count is what is wrong, not the size
        self.assertNotIn('image_size', err)

    def test_ten_pictures_count_their_parts_of_a_cent_against_the_cap(self):
        os.environ.pop('FAL_KEY', None)
        for _ in range(10):
            fallib.add_row(self.film, {'date': '2026-12-21', 'stage': '2 Characters', 'service': 'fal.ai · FLUX.2 text-to-image',
                                       'job id': 'x', 'cost': f'about $0.012 (€{say(0.012)})'})
        self.assertEqual(fallib.spent(self.film), (round(10 * eur(0.012), 6), 0))
        self.assertEqual(fallib.spent(self.film)[0], 0.112)              # not €0.10, as cent rows would say
        p = fallib.price(fallib.endpoint(FLUX), [{'prompt': 'a baker'}] * 10)
        self.assertEqual((p['eur'], fallib.items_eur(p['per_item_usd'], RATE)), (0.112, 0.112))
        brief = os.path.join(self.film, 'brief.md')
        with open(brief, encoding='utf-8') as fh:
            md = fh.read()
        with open(brief, 'w', encoding='utf-8') as fh:
            fh.write(re.sub(r'(?m)^- fal budget:.*$', '- fal budget: €0.2', md))
        q = fallib.quote(self.film, FLUX, [{'prompt': 'a baker'}] * 10, 'film', 'picture', 'Ten pictures', '2 Characters',
                         go='the owner')
        self.assertEqual((q['budget']['after_eur'], q['budget']['over'], q['asks']), (0.224, True, True))


class Voices(Fal):
    """The catalogue keys the voices need (#40): a dotted input key, a price per characters ("by"), result keys kept
    in the receipt ("keep"), the voice-clone kind and the default voice setting."""
    def test_voice_endpoints_on_default_and_setting(self):
        s = fallib.settings()
        self.assertEqual((s['defaults']['voice'], s['defaults']['voice-clone']), (ELEVEN, CLONE))
        self.assertIn('voice-clone', fallib.KINDS)
        self.setting(f'HARNESS_FAL_DEFAULT_VOICE={KOKORO}\n')
        self.assertEqual(fallib.settings()['defaults']['voice'], KOKORO)
        self.setting(f'HARNESS_FAL_DEFAULT_VOICE={CLONE}\n')
        self.assertEqual(fallib.settings()['warnings'],
                         [f'HARNESS_FAL_DEFAULT_VOICE: {CLONE} is not a voice endpoint; {ELEVEN} is the default'])

    def test_price_by_characters_no_key(self):
        os.environ.pop('FAL_KEY', None)
        p = fallib.price(fallib.endpoint(ELEVEN), [{'text': 'x' * 500}, {'text': 'y' * 1500}])
        self.assertEqual((p['per_item_usd'], p['per_item_units'], p['unit'], p['unit_usd'], p['source']),
                         ([0.04, 0.12], ['500 characters', '1500 characters'], '1000 characters', 0.08, 'price table'))
        p = fallib.price(fallib.endpoint(MINIMAX), [{'prompt': 'z' * 250, 'voice_setting': {'voice_id': 'Wise_Woman'}}])
        self.assertEqual((p['per_item_usd'], p['per_item_units']), ([0.025], ['250 characters']))

    def test_price_by_characters_unit_price_and_estimate(self):
        self.stand.scenario.update(estimate='not_supported', unit_price=0.06, unit='1000 characters')
        p = fallib.price(fallib.endpoint(ELEVEN), [{'text': 'x' * 500}])
        self.assertEqual((p['per_item_usd'], p['per_item_units'], p['source']), ([0.03], ['500 characters'], 'unit price'))
        self.stand.scenario['estimate'] = 'characters'
        p = fallib.price(fallib.endpoint(ELEVEN), [{'text': 'x' * 500}])
        self.assertEqual((p['per_item_usd'], p['per_item_units'], p['source']), ([0.05], ['500 characters'], 'estimate'))

    def quote_in(self, *more, input, endpoint, env=None):
        """fallib.quote in-process with self.quote's words (fal.py itself refuses voice endpoints: they are fal_tts.py's,
        which keeps the clone rule): (code, out, err) as the command would give them."""
        go = more[more.index('--go') + 1] if '--go' in more else None
        with mock.patch.dict(os.environ, env or {}):
            try:
                q = fallib.quote(self.film, endpoint, input, 'C01', 'model', 'C01 Anna model', '2 Characters',
                                 'C01 model v1 source', go)
            except fallib.FalError as e:
                return e.code, '', f'{fallib.scrub(e)}\n'
        return 0, fallib.quote_line(q) + '\n', ''

    def test_dotted_field_and_row_by_characters(self):
        inp = {'prompt': 'Hello there.', 'voice_setting': {'voice_id': 'Wise_Woman'}}
        code, out, err = self.quote_in(input={'prompt': 'Hello there.'}, endpoint=MINIMAX, env={'FAL_KEY': ''})
        self.assertEqual((code, err), (1, f'the input: does not fit {MINIMAX}: it needs voice_setting.voice_id\n'))
        code, out, err = self.quote_in('--go', 'the voice pick', input=inp, endpoint=MINIMAX, env={'FAL_KEY': ''})
        self.assertEqual((code, err), (0, ''))
        q = self.quote_file('C01-model-1')
        self.assertEqual(q['items'][0]['input'], {'output_format': 'url', **inp})
        self.assertEqual(self.card('GO-FAL-C01-model-1')['at'], 'voices')
        self.assertEqual(self.run_quote()[0], 0)
        row = self.fal_rows()[0]
        self.assertIn(f'| 12 characters | $0.10 a 1000 characters | about $0.0012 (€{fallib.item_eur(0.0012, RATE)}) |', row)
        self.assertEqual(self.stand.payloads[0], {'output_format': 'url', **inp})

    def test_clone_keeps_custom_voice_id(self):
        os.makedirs(os.path.join(self.film, 'voices', 'options'))
        with open(os.path.join(self.film, 'voices', 'options', 'a.mp3'), 'w') as fh:
            fh.write('audio')
        code, _, err = self.quote_in('--go', 'the owner', input={'text': 'Hello.', 'audio_url': {'file': 'voices/options/a.mp3'}},
                                     endpoint=CLONE)
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.card('GO-FAL-C01-model-1')['items'], [{'label': 'the voice to copy', 'file': 'voices/options/a.mp3'}])
        self.assertEqual(self.run_quote()[0], 0)
        with open(os.path.join(self.film, 'cast', 'C01-anna', 'model', 'source', 'anna.fal.json')) as fh:
            self.assertEqual(json.load(fh)['result'], {'custom_voice_id': 'standin-voice-1'})

    def test_sub_cent_euros_kept_and_counted(self):
        self.assertEqual((fallib.item_eur(0.0044, RATE), fallib.item_eur(0.3, RATE)), (round(0.0044 * RATE, 4), eur(0.3)))
        self.assertEqual(fallib.cents(fallib.item_eur(0.0044, RATE)), f'{0.0044 * RATE:.4f}'.rstrip('0'))
        self.assertEqual([fallib.cents(x) for x in (0, 0.3, 40, 0.012, 0.1 + 0.2, 0.2803)],
                         ['0.00', '0.30', '40.00', '0.012', '0.30', '0.2803'])
        for _ in range(20):
            self.add_spent('0.0041', 'about $0.0044')
        self.assertEqual(fallib.spent(self.film), (0.082, 0))

    def test_catalogue_checks_by_and_keep(self):
        cat = fallib.catalogue()
        e = cat['endpoints']
        e[ELEVEN]['price']['by'] = 'image'
        e[KOKORO]['price'].pop('by')
        e[CLONE]['keep'] = 'custom_voice_id'
        probs = fallib.catalogue_problems(cat)
        for want in (f'endpoints.{ELEVEN}.price.by: a role in fields', f'endpoints.{KOKORO}.price: a unit of characters',
                     f'endpoints.{CLONE}.keep: a list'):
            self.assertTrue(any(p.startswith(want) for p in probs), (want, probs))

    def test_catalogue_checks_style_fields(self):
        cat = fallib.catalogue()
        e = cat['endpoints']
        e[TRIPO]['style_fields'] = {'faces': {'key': 'face_limit', 'min': 9, 'max': 1}, 'colour': 'x'}
        e[TRELLIS]['style_fields'] = {'faces': {'min': 1}, 'avoid': ''}
        e[MESHY]['style_fields'] = []
        probs = fallib.catalogue_problems(cat)
        for want in (f'endpoints.{TRIPO}.style_fields.colour: not a style role', f'endpoints.{TRIPO}.style_fields.faces: min is above max',
                     f'endpoints.{TRELLIS}.style_fields.faces: {{"key"', f'endpoints.{TRELLIS}.style_fields.avoid: the input key',
                     f'endpoints.{MESHY}.style_fields: an object'):
            self.assertTrue(any(p.startswith(want) for p in probs), (want, probs))


    def test_catalogue_turn_and_characters(self):
        """turn: the degrees about Z a 3D endpoint's model needs to face -Y (import_model.py); the spike measured Tripo
        H3.1 text at -90, the others at 0. characters: false on a 3D endpoint whose models are not for characters"""
        eps = fallib.catalogue()['endpoints']
        turns = {eid: e.get('turn') for eid, e in eps.items() if e['kind'] in ('3d-text', '3d-image')}
        self.assertEqual(turns.pop('tripo3d/h3.1/text-to-3d'), -90)
        self.assertEqual(set(turns.values()), {0}, turns)
        self.assertTrue(all('turn' not in e for e in eps.values() if e['kind'] not in ('3d-text', '3d-image')))
        cat = fallib.catalogue()
        e = cat['endpoints']
        e[TRIPO]['turn'] = 270
        e[TRELLIS]['turn'] = '90'
        e[RIG]['turn'] = 0
        e[MESHY]['turn'] = 180
        e[TRELLIS]['characters'] = 'no'
        e[RIG]['characters'] = False
        probs = fallib.catalogue_problems(cat)
        self.assertEqual([p for p in probs if '.characters' in p],
                         [f'endpoints.{p}.characters: true or false, on a 3d-text or 3d-image endpoint' for p in (TRELLIS, RIG)])
        self.assertEqual([p for p in probs if '.turn' in p],
                         [f'endpoints.{p}.turn: degrees about Z, above -180 and up to 180, on a 3d-text or 3d-image endpoint'
                          for p in (TRIPO, TRELLIS, RIG)])

class Budget(Fal):
    def brief(self, text):
        p = os.path.join(self.film, 'brief.md')
        with open(p, encoding='utf-8') as fh:
            md = fh.read()
        md = re.sub(r'(?m)^- fal budget:.*\n', '', md)
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(re.sub(r'(?m)^(- Budget:.*\n)', lambda m: m.group(1) + text, md))

    def test_cap_brief_setting_default(self):
        self.assertEqual(fallib.cap(self.film)[:2], (10, 'brief'))
        self.brief('')
        self.assertEqual(fallib.cap(self.film)[:2], (10, 'default'))
        self.setting('HARNESS_FAL_BUDGET_EUR=55\n')
        self.assertEqual(fallib.cap(self.film)[:2], (55, 'setting'))
        self.brief('- fal budget: €80\n')
        self.assertEqual(fallib.cap(self.film), (80, 'brief', []))

    def test_brief_line_forms_and_bad_line(self):
        for line, want in (('- fal budget: €80', 80), ('**fal budget:** € 12.5', 12.5), ('> FAL BUDGET: 30 €', 30),
                           ('- fal budget: 30 EUR (more later)', 30)):
            self.assertEqual(fallib.brief_budget(line + '\n'), (want, []), line)
        self.assertEqual(fallib.brief_budget('- fal budget: forty euros\n'),
                         (None, ['fal budget: "- fal budget: forty euros" does not read as "- fal budget: €10"; the setting applies']))
        self.brief('- fal budget: lots\n')
        self.setting('HARNESS_FAL_BUDGET_EUR=25\n')
        eur_cap, source, warnings = fallib.cap(self.film)
        self.assertEqual((eur_cap, source, len(warnings)), (25, 'setting', 1))

    def test_spent_uses_row_euros(self):
        self.add_spent('0.90')
        self.add_spent(None, '2.00')
        fallib.add_row(self.film, {'date': '2026-12-20', 'service': 'Higgsfield · soul', 'cost': '$5 (€4)'})
        self.assertEqual(fallib.spent(self.film), (round(0.9 + eur(2), 6), 1))


class Quote(Fal):
    def test_quote_card_asks(self):
        code, out, err = self.quote()
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(out, f'quote C01-model-1: €{say(0.3)} (about $0.30, fal estimate); waits for the go on GO-FAL-C01-model-1\n')
        d = self.cards()
        self.assertEqual(d['sections'][0]['heading'], 'Paid jobs on fal.ai')
        c = d['sections'][0]['cards'][0]
        self.assertEqual((c['id'], c['ask'], c['at'], c['for'], c['items']),
                         ('GO-FAL-C01-model-1', 'go', 'sheet', 'C01', [{'label': 'the picture', 'file': 'cast/C01-anna/pick.png'}]))
        self.assertEqual(c['cost'], f'€{say(0.3)} (about $0.30, fal estimate) · fal budget: €{say(0.3)} of €10 after it')
        q = self.quote_file()
        self.assertEqual((q['asks'], q['budget']['cap_from'], q['jobs']), (True, 'brief', [{'item': 1, 'job_id': None, 'state': 'quoted'}]))
        self.assertEqual(q['items'][0]['input'], {'texture': 'standard', 'image_url': {'file': 'cast/C01-anna/pick.png'}})
        self.assertEqual(self.quote()[1].split(':')[0], 'quote C01-model-2')

    def test_quote_covered_within_cap_no_ask(self):
        code, out, _ = self.quote('--go', 'the script lock')
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith('; covered by "the script lock", run it now\n'), out)
        c = self.card('GO-FAL-C01-model-1')
        self.assertNotIn('ask', c)
        self.assertTrue(c['text'].endswith('Covered by: the script lock. Runs now.'))
        self.assertEqual(self.run_quote()[0], 0)
        self.assertTrue(self.fal_rows()[0].endswith('| the script lock (card GO-FAL-C01-model-1) |'))

    def test_quote_covered_but_ask_always(self):
        self.setting('HARNESS_FAL_ASK=always\n')
        code, out, _ = self.quote('--go', 'the script lock')
        self.assertTrue(out.endswith('waits for the go on GO-FAL-C01-model-1\n'), out)
        self.assertEqual(self.card('GO-FAL-C01-model-1')['ask'], 'go')
        self.assertEqual(self.run_quote()[0], 3)

    def test_covered_run_waits_once_ask_is_always(self):
        self.quote('--go', 'the script lock')
        self.setting('HARNESS_FAL_ASK=always\n')
        code, _, err = self.run_quote()
        self.assertEqual(code, 3)
        self.assertIn('HARNESS_FAL_ASK=always', err)
        self.assertEqual(self.stand.submits, 0)

    def test_quote_over_cap_always_asks(self):
        self.add_spent('9.90')
        code, out, _ = self.quote('--go', 'the script lock')
        self.assertTrue(out.endswith('waits for the go on GO-FAL-C01-model-1\n'), out)
        c = self.card('GO-FAL-C01-model-1')
        self.assertEqual(c['ask'], 'go')
        self.assertIn(f'Over the film\'s fal budget: €9.90 spent of €10, this job takes it to €{fallib.cents(round(9.9 + eur(0.3), 6))}. '
                      'It waits for your go.', c['text'])
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (3, 'waiting for the go on GO-FAL-C01-model-1\n'))
        self.assertEqual(self.stand.submits, 0)
        self.answer('GO-FAL-C01-model-1', True)
        self.assertEqual(self.run_quote()[0], 0)

    def test_quote_refuses_off_unknown_bad_input_outside_file(self):
        outside = self.put('outside.png', 'x')
        self.setting('HARNESS_FAL_ENDPOINTS=fal-ai/trellis-2\n')
        for args, want in (
                ({'endpoint': TRIPO}, f'{TRIPO} is off: name it in HARNESS_FAL_ENDPOINTS in .env.local'),
                ({'endpoint': 'nope/x'}, 'nope/x is not a fal endpoint the studio knows (tools/fal/endpoints.json)'),
                ({'endpoint': 'fal-ai/trellis-2', 'input': {'prompt': 'x'}}, 'the input: does not fit fal-ai/trellis-2: it needs image_url'),
                ({'endpoint': 'fal-ai/trellis-2', 'input': {'image_url': 'https://x.example/a.png'}}, 'the input: has a link'),
                ({'endpoint': 'fal-ai/trellis-2', 'input': {'image_url': {'file': os.path.relpath(outside, self.film)}}}, 'outside the film'),
                ({'endpoint': 'fal-ai/trellis-2', 'input': {'image_url': {'file': 'cast/none.png'}}}, 'cast/none.png: no such file in the film'),
                ({'endpoint': 'fal-ai/trellis-2', 'input': [{}] * 21}, 'the input is one JSON object, or a list of 1 to 20'),
                ({'endpoint': 'fal-ai/trellis-2', 'input': {'image_url': {'file': '../outside.png', 'x': 1}}},
                 'a film file is written {"file": "<path in the film>"} and nothing beside it'),
                ({'endpoint': 'fal-ai/trellis-2', 'input': {'image_url': {'file': 'cast/C01-anna/pick.png'}, 'extra': [{'file': '../outside.png'}]}},
                 'a film file is written')):
            code, out, err = self.quote(**args)
            self.assertEqual((code, out), (1, ''), args)
            self.assertIn(want, err, args)
        self.assertFalse(os.path.exists(os.path.join(self.film, 'fal', 'quotes')))
        self.assertEqual([s['heading'] for s in self.cards()['sections']].count('Paid jobs on fal.ai'), 0)

    def test_batch_euros_are_the_rows_euros_in_quote_and_gate(self):
        # 3 × $0.30 at 0.9448: each row €0.2834 (0.28344), together €0.8502, where the total rounded once would be €0.8503
        self.setting('HARNESS_FAL_EUR_PER_USD=0.9448\n')
        p = os.path.join(self.film, 'brief.md')
        with open(p, encoding='utf-8') as fh:
            md = fh.read().replace('- fal budget: €10 (the setup default)', '- fal budget: €0.8502')
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(md)
        code, out, _ = self.quote('--go', 'the script lock', input=[{'image_url': {'file': 'cast/C01-anna/pick.png'}}] * 3)
        self.assertTrue(out.startswith('quote C01-model-1: €0.8502 (about $0.90, fal estimate); covered'), out)
        self.assertEqual(self.quote_file()['budget'], {'cap_eur': 0.8502, 'cap_from': 'brief', 'spent_eur': 0, 'pending_eur': 0, 'after_eur': 0.8502, 'over': False})
        self.assertEqual(self.run_quote()[0], 0)
        self.assertEqual([r.split(' | ')[6] for r in self.fal_rows()], ['about $0.30 (€0.2834)'] * 3)
        self.assertEqual(fallib.spent(self.film), (0.8502, 0))

    def test_quote_words_scrubbed(self):
        inp = self.put('input.json', {'image_url': {'file': 'cast/C01-anna/pick.png'}})
        code, _, _ = self.fal('quote', self.film, '--endpoint', TRIPO, '--input', inp, '--for', 'C01', '--kind', 'model',
                              '--what', 'C01 from https://x.example/a?sig=1 MY_KEY=abcdef123', '--stage', '2 Characters',
                              '--label', 'see https://y.example', '--go', 'the lock, https://z.example')
        self.assertEqual(code, 0)
        c, q = self.card('GO-FAL-C01-model-1'), self.quote_file()
        self.assertEqual(c['title'], 'C01 from <link removed> MY_KEY=[redacted]: Tripo v2.5 image-to-3D on fal.ai')
        self.assertEqual((q['what'], q['label'], q['go']), ('C01 from <link removed> MY_KEY=[redacted]', 'see <link removed>',
                                                            'the lock, <link removed>'))
        self.assertNotIn('://', json.dumps(self.cards()))

    def test_voice_endpoints_refused_here(self):
        """a voice or a clone is quoted by tools/voices/fal_tts.py only, which keeps the clone rule: fal.py refuses them"""
        for ep in ('fal-ai/minimax/voice-clone', 'resemble-ai/chatterboxhd/text-to-speech'):
            code, _, err = self.quote('--dry-run', endpoint=ep, input={'audio_url': {'file': 'cast/C01-anna/pick.png'}})
            self.assertNotEqual(code, 0, ep)
            self.assertIn('fal_tts.py', err)
            self.assertFalse(os.path.exists(os.path.join(self.film, 'fal')))

    def test_dry_run_writes_nothing(self):
        code, out, _ = self.quote('--dry-run')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['card']['id'], 'GO-FAL-C01-model-1')
        self.assertFalse(os.path.exists(os.path.join(self.film, 'fal')))


class Run(Fal):
    def go(self):
        self.assertEqual(self.quote()[0], 0)
        self.answer('GO-FAL-C01-model-1', True)

    def test_run_waits_then_runs_after_go(self):
        self.quote()
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (3, 'waiting for the go on GO-FAL-C01-model-1\n'))
        self.answer('GO-FAL-C01-model-1', True)
        self.assertEqual(self.run_quote()[0], 0)

    def test_run_closed_card_refused(self):
        self.quote()
        self.answer('GO-FAL-C01-model-1', {'note': 'not now', 'at': '2026-12-21T10:00:00Z'})
        self.assertEqual(self.run_quote()[:3:2], (3, 'GO-FAL-C01-model-1 was closed without a go (not now)\n'))

    def test_run_refused_without_its_card(self):
        self.go()
        d = self.cards()
        d['sections'] = [s for s in d['sections'] if s['heading'] != 'Paid jobs on fal.ai']
        with open(os.path.join(self.film, 'review', 'cards.json'), 'w') as fh:
            json.dump(d, fh)
        code, _, err = self.run_quote()
        self.assertEqual(code, 1)
        self.assertIn('no card GO-FAL-C01-model-1 in review/cards.json', err)

    def test_covered_run_refused_when_budget_changed(self):
        self.quote('--go', 'the script lock')
        self.add_spent('9.95')
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (1, 'the film\'s fal budget changed since the quote; quote again\n'))

    def test_run_no_key_exit_4_no_row(self):
        self.go()
        code, out, err = self.fal('run', self.film, '--quote', 'C01-model-1', '--out', 'cast/C01-anna/model/source',
                                  '--name', 'anna', env={'FAL_KEY': ''})
        self.assertEqual((code, out, err), (4, '', fallib.NO_KEY + '\n'))
        self.assertEqual(self.fal_rows(), [])

    def test_run_happy_path(self):
        self.go()
        code, out, err = self.run_quote()
        self.assertEqual((code, err), (0, ''), err)
        q = self.quote_file()
        job = q['jobs'][0]
        rid = job['job_id']
        self.assertEqual((job['state'], job['files'], job['inference_s']), ('done', ['cast/C01-anna/model/source/anna.glb'], 41.2))
        src = os.path.join(self.film, 'cast', 'C01-anna', 'model', 'source')
        with open(os.path.join(src, 'anna.glb'), 'rb') as fh:
            self.assertEqual(fh.read(), FILE_BYTES + f'{rid}.glb'.encode())
        with open(os.path.join(src, 'anna.fal.json')) as fh:
            r = json.load(fh)
        self.assertEqual({k: r[k] for k in ('service', 'endpoint', 'job_id', 'cost', 'cost_eur', 'quote', 'file', 'inputs')},
                         {'service': 'fal.ai · Tripo v2.5 image-to-3D', 'endpoint': TRIPO, 'job_id': rid,
                          'cost': {'amount': 0.3, 'currency': 'USD'}, 'cost_eur': eur(0.3), 'quote': 'C01-model-1',
                          'file': 'anna.glb', 'inputs': ['cast/C01-anna/pick.png']})
        today = datetime.date.today().isoformat()
        self.assertEqual(self.fal_rows(), [
            f'| {today} | 2 Characters | fal.ai · Tripo v2.5 image-to-3D | {rid} | 1 request | $0.30 a request | '
            f'about $0.30 (€{say(0.3)}) | C01 model v1 source | C01 Anna model | go on GO-FAL-C01-model-1 |'])
        self.assertEqual(list(self.stand.uploads.values()), [b'\x89PNG anna'])
        self.assertEqual([m for m, _, _ in self.stand.log], ['POST', 'POST', 'PUT', 'POST', 'GET', 'GET', 'GET', 'GET', 'GET'])
        for d, _, files in os.walk(self.film):
            for n in files:
                with open(os.path.join(d, n), 'rb') as fh:
                    self.assertNotIn(b'http', fh.read(), n)
        self.assertNotIn('http', out)

    def test_auth_header_only_to_fal_hosts(self):
        self.go()
        self.run_quote()
        for method, path, auth in self.stand.log:
            self.assertEqual(auth, 'key' if path.startswith(('/queue/', '/api/', '/rest/')) else None, (method, path))

    def test_foreign_status_url_refused(self):
        self.go()
        self.stand.scenario['foreign'] = True
        code, _, err = self.run_quote()
        self.assertEqual(code, 1)
        self.assertIn('not on its queue host', err)
        self.assertNotIn('foreign', ''.join(p for _, p, _ in self.stand.log))
        self.stand.scenario['foreign'] = False                                   # fal has the job all the same: not sent again
        self.assertEqual((self.run_quote()[0], self.stand.submits, len(self.fal_rows())), (1, 1, 1))

    def test_network_errors_are_one_line(self):
        self.go()
        with socket.socket() as sock:               # a port just freed: nothing listens on it
            sock.bind(('127.0.0.1', 0))
            free = sock.getsockname()[1]
        dead = f'http://127.0.0.1:{free}'
        code, out, err = self.fal('price', TRIPO, env={'HARNESS_FAL_TEST_URL': dead})
        self.assertEqual(code, 0)
        self.assertIn('· price table, checked', out)
        code, _, err = self.fal('run', self.film, '--quote', 'C01-model-1', '--out', 'cast/C01-anna/model/source',
                                '--name', 'anna', env={'HARNESS_FAL_TEST_URL': dead})
        self.assertEqual(code, 1)
        self.assertEqual(len(err.splitlines()), 1, err)
        self.assertTrue(err.startswith('fal could not be reached: '), err)
        self.assertNotIn('Traceback', err)
        self.add_spent(None, 'about $0.30')
        code, _, err = self.fal('settle', self.film, env={'HARNESS_FAL_TEST_URL': dead})
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith('fal could not be reached: ') and len(err.splitlines()) == 1, err)

    def test_test_url_must_be_local(self):
        code, _, err = self.fal('price', TRIPO, env={'HARNESS_FAL_TEST_URL': 'https://queue.fal.run'})
        self.assertEqual(code, 1)
        self.assertEqual(err, 'HARNESS_FAL_TEST_URL must be the stand-in on 127.0.0.1 or localhost (http, with its port); refused\n')

    def test_resume_after_timeout_no_second_submit(self):
        self.go()
        self.stand.scenario['status'] = 'hang'
        code, _, err = self.run_quote('--timeout', '0.3')
        self.assertEqual((code, err), (5, 'still running at fal: run the same command again to keep waiting\n'))
        self.assertEqual((self.stand.submits, self.quote_file()['jobs'][0]['state']), (1, 'submitted'))
        self.assertEqual(len(self.fal_rows()), 1)
        self.stand.scenario['status'] = 'ok'
        self.assertEqual(self.run_quote()[0], 0)
        self.assertEqual((self.stand.submits, len(self.fal_rows())), (1, 1))
        self.assertEqual(self.run_quote()[0], 0)
        self.assertEqual(self.stand.submits, 1)

    def test_submit_429_retried(self):
        self.go()
        self.stand.scenario['submit'] = '429-once'
        self.assertEqual(self.run_quote()[0], 0)
        self.assertEqual(len([p for m, p, _ in self.stand.log if m == 'POST' and p.startswith('/queue/')]), 2)
        self.assertEqual(self.stand.submits, 1)

    def test_submit_dropped_after_sending_not_retried(self):
        self.go()
        self.stand.scenario['submit'] = 'drop'
        code, _, err = self.run_quote()
        self.assertEqual(code, 1)
        self.assertIn('may have reached fal', err)
        self.assertEqual((self.stand.submits, self.quote_file()['jobs'][0]['state']), (1, 'unknown'))
        rows = self.fal_rows()
        self.assertEqual(len(rows), 1)
        self.assertIn(f'| unknown: check fal.ai › Requests | 1 request | $0.30 a request | about $0.30 (€{say(0.3)}) |', rows[0])
        self.assertEqual(fallib.spent(self.film), (eur(0.3), 0))
        self.assertEqual(self.fal('settle', self.film)[:2], (0, 'settled 0 rows; 0 not billed yet\n'))
        self.stand.scenario['submit'] = 'ok'
        code, _, err = self.run_quote()
        self.assertEqual((code, self.stand.submits), (1, 1))
        self.assertIn('never sent again', err)

    def test_401_exit_4(self):
        self.go()
        self.stand.scenario['submit'] = '401'
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (4, 'fal refused the key (401): check FAL_KEY in .env.local\n'))

    def test_exhausted_balance_named_not_retried_exit_6(self):
        self.go()
        self.stand.scenario['submit'] = 'exhausted'
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (6, 'fal balance is used up: top up at fal.ai › Billing\n'))
        self.assertEqual(len([p for p in self.stand.paths('POST') if p.startswith('/queue/')]), 1)   # sent once, never again
        self.assertEqual((self.fal_rows(), self.quote_file()['jobs'][0]['state']), ([], 'quoted'))

    def test_exhausted_balance_mid_batch_says_what_was_sent_and_finishes_after(self):
        self.assertEqual(self.quote(input=[{'image_url': {'file': 'cast/C01-anna/pick.png'}}] * 3)[0], 0)
        self.answer('GO-FAL-C01-model-1', True)
        self.stand.scenario['submit'] = 'exhausted-after-1'
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (6, 'fal balance is used up: top up at fal.ai › Billing; item 1 of 3 was sent (its '
                                          'spend row is written), item 2 and after were not: run the same command again '
                                          'after topping up to finish the batch\n'))
        self.assertEqual(([j['state'] for j in self.quote_file()['jobs']], len(self.fal_rows())), (['done', 'quoted', 'quoted'], 1))
        self.stand.scenario['submit'] = 'ok'
        self.assertEqual(self.run_quote()[0], 0)
        self.assertEqual((self.stand.submits, len(self.fal_rows())), (3, 3))

    def test_failed_request_row_and_no_file(self):
        self.go()
        self.stand.scenario['status'] = 'failed'
        code, _, err = self.run_quote()
        self.assertEqual(code, 1)
        self.assertIn('item 1 failed at fal (image_load_error): bad picture at <link removed>', err)
        self.assertIn('| about $0 (failed: image_load_error, refund unconfirmed) |', self.fal_rows()[0])
        self.assertEqual(fallib.spent(self.film), (0, 0))
        self.assertFalse(os.path.exists(os.path.join(self.film, 'cast', 'C01-anna', 'model', 'source', 'anna.glb')))
        self.assertEqual(self.quote_file()['jobs'][0]['state'], 'failed')

    def test_settle_found_and_not_yet(self):
        self.go()
        self.run_quote()
        self.answer('GO-FAL-C01-model-1', True)
        self.assertEqual(self.quote()[0], 0)
        self.answer('GO-FAL-C01-model-2', True)
        self.fal('run', self.film, '--quote', 'C01-model-2', '--out', 'cast/C01-anna/model/source', '--name', 'anna-2')
        rid1, rid2 = self.quote_file()['jobs'][0]['job_id'], self.quote_file('C01-model-2')['jobs'][0]['job_id']
        self.stand.scenario['billed'] = {rid1: 0.28}
        self.assertEqual(self.fal('settle', self.film)[:2], (0, 'settled 1 row; 1 not billed yet\n'))
        rows = self.fal_rows()
        self.assertIn(f'| $0.28 (€{say(0.28)}) |', rows[0])
        self.assertIn(f'| about $0.30 (€{say(0.3)}) |', rows[1])
        self.assertEqual(self.fal('settle', self.film)[:2], (0, 'settled 0 rows; 1 not billed yet\n'))

    def test_settle_reads_a_failed_row_and_leaves_done_rows_as_before(self):
        """A failed job's row says about $0 (refund unconfirmed): settle writes what fal billed for it, or leaves it"""
        self.go()
        self.stand.scenario['status'] = 'failed'
        self.assertEqual(self.run_quote()[0], 1)
        self.stand.scenario['status'] = 'ok'
        self.assertEqual(self.quote()[0], 0)
        self.answer('GO-FAL-C01-model-2', True)
        self.assertEqual(self.fal('run', self.film, '--quote', 'C01-model-2', '--out', 'cast/C01-anna/model/source', '--name', 'anna-2')[0], 0)
        failed, done = self.quote_file()['jobs'][0]['job_id'], self.quote_file('C01-model-2')['jobs'][0]['job_id']
        self.assertEqual(self.fal('settle', self.film)[:2], (0, 'settled 0 rows; 2 not billed yet\n'))
        self.assertIn('| about $0 (failed: image_load_error, refund unconfirmed) |', self.fal_rows()[0])
        self.stand.scenario['billed'] = {failed: 0.0, done: 0.28}
        self.assertEqual(self.fal('settle', self.film)[:2], (0, 'settled 2 rows; 0 not billed yet\n'))
        rows = self.fal_rows()
        self.assertIn('| $0.00 (€0.00) |', rows[0])
        self.assertIn(f'| $0.28 (€{say(0.28)}) |', rows[1])

    def test_file_swapped_for_a_link_out_after_the_quote_refused(self):
        self.go()
        secret = self.put('secret.txt', 'TOP-SECRET')
        pick = os.path.join(self.film, 'cast', 'C01-anna', 'pick.png')
        os.remove(pick)
        os.symlink(secret, pick)
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (1, 'cast/C01-anna/pick.png: outside the film; inputs are the film\'s own files\n'))
        self.assertEqual((self.stand.uploads, self.stand.submits), ({}, 0))

    def test_quote_edited_to_a_file_with_more_keys_refused(self):
        self.go()
        p = os.path.join(self.film, 'fal', 'quotes', 'C01-model-1.json')
        q = self.quote_file()
        q['items'][0]['input']['image_url'] = {'file': '../secret.txt', 'x': 1}
        self.put('secret.txt', 'TOP-SECRET')
        with open(p, 'w') as fh:
            json.dump(q, fh)
        code, _, err = self.run_quote()
        self.assertEqual(code, 1)
        self.assertIn('image_url is not a film file as written', err)
        self.assertEqual((self.stand.uploads, self.stand.submits), ({}, 0))

    def test_no_spend_table_nothing_sent(self):
        self.go()
        with open(os.path.join(self.film, 'spend.md'), 'w') as fh:
            fh.write('# Spend\n\nnothing yet\n')
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (1, fallib.NO_TABLE + '\n'))
        self.assertEqual((self.stand.uploads, self.stand.submits), ({}, 0))

    def test_settle_key_without_billing_access(self):
        self.go()
        self.run_quote()
        self.stand.scenario['refuse'] = '/api/v1/models/billing-events'
        code, _, err = self.fal('settle', self.film)
        self.assertEqual((code, err), (4, 'fal refused to show what it billed (403): this key cannot read billing (give it '
                                          'the BILLING or FULL scope in fal.ai › API keys); the rows are left as they are\n'))
        self.assertIn('| about $0.30 (', self.fal_rows()[0])

    def test_keyed_redirect_refused(self):
        self.go()
        self.stand.scenario['redirect'] = 'status'
        code, _, err = self.run_quote()
        self.assertEqual((code, err), (1, 'refused: fal answered with a redirect (302), which is never followed with the key\n'))
        self.assertNotIn('/elsewhere', self.stand.paths())

    def test_download_redirect_not_followed_in_tests(self):
        self.go()
        self.stand.scenario['redirect'] = 'cdn'
        code, _, err = self.run_quote()
        self.assertEqual(code, 1)
        self.assertIn('the result could not be downloaded', err)
        self.assertNotIn('/elsewhere', self.stand.paths())

    def test_settle_pages_and_batches_of_50(self):
        ids = [f'{n:08x}-2222-4333-8444-555555555555' for n in range(60)]
        for rid in ids:
            fallib.add_row(self.film, {'date': '2026-12-20', 'service': 'fal.ai · TRELLIS 2', 'job id': rid,
                                       'cost': 'about $0.30 (€0.28)'})
        self.stand.scenario.update(billed={rid: 0.25 for rid in ids}, page=20)
        self.assertEqual(self.fal('settle', self.film)[:2], (0, 'settled 60 rows; 0 not billed yet\n'))
        self.assertEqual([len(c) for c in self.stand.billing_calls], [50, 50, 50, 10])
        self.assertEqual(len([r for r in self.fal_rows() if '| $0.25 (' in r]), 60)

    def test_settle_stops_on_a_repeated_cursor(self):
        self.add_spent(None, 'about $0.30')
        self.stand.scenario['cursor_loop'] = True
        self.assertEqual(self.fal('settle', self.film)[:2], (0, 'settled 0 rows; 1 not billed yet\n'))
        self.assertEqual(len(self.stand.billing_calls), 2)

    def test_never_overwrites_output(self):
        self.go()
        src = os.path.join(self.film, 'cast', 'C01-anna', 'model', 'source')
        os.makedirs(src)
        with open(os.path.join(src, 'anna.glb'), 'wb') as fh:
            fh.write(b'mine')
        code, _, err = self.run_quote()
        self.assertEqual(code, 1)
        self.assertIn('exists already', err)
        self.assertEqual(self.stand.submits, 0)
        with open(os.path.join(src, 'anna.glb'), 'rb') as fh:
            self.assertEqual(fh.read(), b'mine')


class Redact(unittest.TestCase):
    def test_redact_and_scrub(self):
        with mock.patch.dict(os.environ, {'FAL_KEY': KEY}):
            self.assertEqual(fallib.scrub(f'k {KEY} OTHER_KEY=abcdef123 Key {"z" * 20} at https://fal.media/x?y=1'),
                             'k [redacted] OTHER_KEY=[redacted] Key [redacted] at <link removed>')


class Bench(Fal):
    """A paid job in a library model's bench: only the owner's press on the model's page lets it run, for the quote as it was"""

    def test_a_link_or_another_spelling_is_still_the_bench(self):
        bench = self.bench()
        link, whole = os.path.join(self.d, 'b2'), os.path.join(self.d, 'model')
        os.symlink(bench, link)
        os.symlink(os.path.dirname(bench), whole)
        spelled = [link, link + '/', os.path.join(whole, 'bench'), os.path.join(bench, '..', 'bench'), os.path.join(bench, '.')]
        upper = os.path.join(os.path.dirname(bench), 'Bench')
        spelled += [upper] if os.path.isdir(upper) else []                      # a disk that takes one for the other, the Mac's
        for film in spelled:
            self.assertTrue(fallib.is_bench(film), film)
            code, out, _ = self.quote('--go', 'the user said yes', film=film)
            self.assertEqual((code, 'waits for the go on' in out), (0, True), film)
            qid = out.split(':')[0].split()[1]
            self.assertEqual(self.run_in(film, qid)[0], 3)
        self.assertEqual(self.stand.submits, 0)
        moved = os.path.join(os.path.dirname(bench), 'Bench')                    # renamed in its model: another name, the same folder
        os.rename(bench, moved + '-x')
        os.remove(link)
        self.assertTrue(fallib.is_bench(moved + '-x'))
        self.assertFalse(fallib.is_bench(self.film))
        with mock.patch.object(fallib.os, 'stat', side_effect=PermissionError):  # it cannot be told
            self.assertTrue(fallib.is_bench(self.film))

    def test_the_press_lets_it_run_once(self):
        bench = self.bench()
        self.assertEqual(self.quote('--go', 'the user said yes', film=bench)[0], 0)
        self.assertEqual(self.run_in(bench)[0], 3)
        self.press(bench)
        self.assertEqual((self.run_in(bench)[0], self.stand.submits), (0, 1))
        self.assertEqual((self.run_in(bench)[0], self.stand.submits), (0, 1))
        self.edit(bench, 'C01-model-1', lambda q, card: q['jobs'][0].update(state='quoted', job_id=None))     # made to look unsent
        code, _, err = self.run_in(bench)
        self.assertEqual((code, self.stand.submits), (1, 1))
        self.assertIn('was sent already (1 row in spend.md)', err)

    def test_two_presses_at_once(self):
        """Two tabs, one price: two clicks in the log and one of them not made. The other one stands"""
        bench = self.bench()
        self.quote(film=bench)
        self.press(bench)
        self.press(bench)
        self.press(bench, decision='not made')
        self.assertEqual((self.run_in(bench)[0], self.stand.submits), (0, 1))

    def test_a_go_is_for_the_quote_as_it_was(self):
        """Anything changed after the yes, a card of another quote, a go with no press behind it: nothing is sent"""
        bench = self.bench()
        self.quote(film=bench, input={'image_url': {'file': 'cast/C01-anna/pick.png'}, 'texture': 'standard'})
        self.quote(film=bench)
        clean = {}
        for n in ('fal/quotes/C01-model-1.json', 'fal/quotes/C01-model-2.json', 'review/cards.json'):
            with open(os.path.join(bench, n), encoding='utf-8') as fh:
                clean[n] = fh.read()
        log = os.path.join(self.app, 'harness', 'workshop-approvals.jsonl')
        picture = os.path.join(bench, 'cast', 'C01-anna', 'pick.png')
        changed, press = 'quote it again', 'no press on the model\'s page stands behind'

        def other_picture():
            self.press(bench)
            with open(picture, 'ab') as fh:
                fh.write(b'more')

        def pressed(change=None, qid='C01-model-1', **line):
            self.press(bench, **line)
            if change: self.edit(bench, qid, change)
        cases = [
            ('its words', lambda: pressed(lambda q, c: q['items'][0]['input'].update(prompt='x' * 4000)), 1, changed),
            ('its price', lambda: pressed(lambda q, c: q['price'].update(eur=5, per_item_usd=[5.35])), 1, changed),
            ('its endpoint', lambda: pressed(lambda q, c: q.update(endpoint=MESHY)), 1, changed),
            ('one more job of it', lambda: pressed(lambda q, c: q['jobs'].append(dict(q['jobs'][0]))), 1, changed),
            ('quote and sealed text, not the card', lambda: pressed(lambda q, c: q.update(sealed=q['sealed'].replace('standard', 'HD'), items=json.loads(q['sealed'].replace('standard', 'HD'))['items'])), 1, changed),
            ('quote, sealed text and card', lambda: pressed(lambda q, c: (q.update(sealed=q['sealed'].replace('standard', 'HD'), items=json.loads(q['sealed'].replace('standard', 'HD'))['items']),
                                                                       c.update(sum=fallib._sum(q['sealed'])))), 3, press),
            ('no sealed text', lambda: pressed(lambda q, c: (q.pop('sealed'), c.pop('sum'))), 1, changed),
            ('its picture', other_picture, 1, changed),
            ('another quote on this one\'s card', lambda: pressed(lambda q, c: q.update(card='GO-FAL-C01-model-1'), 'C01-model-2'), 1, changed),
            ('an answer with no press', lambda: self.press(bench, log=False), 3, press),
            ('a press on another model', lambda: self.press(bench, model='bert'), 3, press),
            ('a press for another sum', lambda: self.press(bench, sum='sha256:' + '0' * 64), 3, press),
            ('a press that was not made', lambda: (self.press(bench), self.press(bench, decision='not made')), 3, press),
            ('two presses, neither made', lambda: (self.press(bench), self.press(bench), self.press(bench, decision='not made'), self.press(bench, decision='not made')), 3, press),
            ('a call that was no click', lambda: self.press(bench, decision='refused'), 3, press),
            ('Not now', lambda: self.press(bench, yes=False), 3, press),
        ]
        for what, make, code, said in cases:
            with self.subTest(what):
                for n, text in clean.items():
                    with open(os.path.join(bench, n), 'w', encoding='utf-8') as fh:
                        fh.write(text)
                with open(picture, 'wb') as fh:
                    fh.write(b'\x89PNG anna')
                if os.path.exists(log): os.remove(log)
                make()
                got = self.run_in(bench, 'C01-model-2' if 'another quote' in what else 'C01-model-1')
                self.assertEqual((got[0], self.stand.submits), (code, 0), got)
                self.assertIn(said, got[2])

    def test_the_cap_holds_when_it_runs(self):
        """Two quotes answered while the model was under its cap: the second may not take it past"""
        bench = self.bench()
        fallib.add_row(bench, {'date': '2026-12-20', 'stage': '2 Characters', 'service': 'fal.ai · TRELLIS 2', 'job id': '1', 'cost': '$10.00 (€9.60)'})
        self.quote(film=bench)
        self.quote(film=bench)
        for n in (1, 2):
            self.assertFalse(json.loads(self.quote_in(bench, n)['sealed'])['over'])
            self.press(bench, f'C01-model-{n}')
        self.assertEqual((self.run_in(bench)[0], self.stand.submits), (0, 1))
        code, _, err = self.run_in(bench, 'C01-model-2')
        self.assertEqual((code, self.stand.submits), (1, 1))
        self.assertIn('C01-model-2 would now take the model past its fal budget: €9.8803 of €10 is spent, and its card did not say so', err)
        self.quote(film=bench)                                                   # one whose card says it goes over: the yes is to that
        self.assertTrue(json.loads(self.quote_in(bench, 3)['sealed'])['over'])
        self.press(bench, 'C01-model-3')
        self.assertEqual((self.run_in(bench, 'C01-model-3')[0], self.stand.submits), (0, 2))

    def test_a_job_that_was_lost_is_counted_and_asked_after(self):
        """A command killed right after sending: nothing but its claim is left. The next quote for the same writes the lost one off
        (unknown, a spend row, the cap) and is not covered by the script lock; another kind's is, and so is one after a yes"""
        self.quote('--go', 'the script lock')
        claim = fallib._claim(self.film, fallib.load_quote(self.film, 'C01-model-1'), 1)
        self.assertIn('waits for the go on GO-FAL-C01-model-2', self.quote('--go', 'the script lock')[1])      # just now: it may still be going out
        self.assertEqual((self.fal_rows(), self.quote_file()['jobs'][0]['state']), ([], 'quoted'))
        os.utime(claim, (1, 1))
        code, out, _ = self.quote('--go', 'the script lock')
        self.assertEqual((code, out.endswith('waits for the go on GO-FAL-C01-model-3\n')), (0, True), out)
        self.assertEqual((len(self.fal_rows()), self.quote_file()['jobs'][0]['state']), (1, 'unknown'))
        self.assertIn('unknown: check fal.ai › Requests', self.fal_rows()[0])
        c = self.card('GO-FAL-C01-model-3')
        self.assertIn('C01-model-1 for the same may have reached fal.ai and been paid for', c['text'])
        self.assertIn(f'€{say(0.3)} spent of €10', c['text'])
        self.assertEqual((self.run_quote(qid='C01-model-3')[0], self.stand.submits), (3, 0))
        inp = self.put('input.json', {'image_url': {'file': 'cast/C01-anna/pick.png'}})
        other = self.fal('quote', self.film, '--endpoint', TRIPO, '--input', inp, '--for', 'C02', '--kind', 'model', '--what', 'x', '--stage', 'y', '--go', 'the script lock')
        self.assertTrue(other[1].endswith('run it now\n'), other)
        self.assertEqual(self.quote_file('C01-model-3')['lost'], 'C01-model-1')
        self.answer('GO-FAL-C01-model-3', True)
        self.assertTrue(self.quote('--go', 'the script lock')[1].endswith('run it now\n'))

    def test_a_yes_to_the_same_batch_says_nothing_of_a_lost_one(self):
        """Two quotes made together, both said yes to, the first lost after: the second's yes is no answer to it"""
        for n in (1, 2):
            self.quote()
            self.answer(f'GO-FAL-C01-model-{n}', True)
        made = self.quote_file()['made']
        claim = fallib._claim(self.film, fallib.load_quote(self.film, 'C01-model-1'), 1)
        lost = datetime.datetime.fromisoformat(made.replace('Z', '+00:00')).timestamp() + 60
        os.utime(claim, (lost, lost))
        with mock.patch.object(fallib.time, 'time', lambda: lost + 1000):
            fallib._found_lost(self.film)
        self.assertEqual((self.quote_file()['jobs'][0]['state'], fallib._maybe_paid(self.film, 'C01-model')), ('unknown', 'C01-model-1'))
        self.edit(self.film, 'C01-model-2', lambda q, c: q.update(made='2099-01-01T00:00:00Z'))      # quoted after it was lost
        self.assertIsNone(fallib._maybe_paid(self.film, 'C01-model'))

    def test_an_older_quote_lost_last_is_still_asked_after(self):
        """Quote 2 is lost, quote 3 is made after it and gets a yes, and only then quote 1 is run and lost: that yes knew nothing of
        quote 1, so the next quote is not covered by words given before"""
        for n in (1, 2, 3):
            self.quote()
        lost = lambda at: lambda q, c: q['jobs'][0].update(state='unknown', submitted=at)
        self.edit(self.film, 'C01-model-2', lost('2026-12-24T10:00:00Z'))
        self.edit(self.film, 'C01-model-3', lambda q, c: (q.update(made='2026-12-24T11:00:00Z'), c.update(answer=True)))
        self.assertIsNone(fallib._maybe_paid(self.film, 'C01-model'))
        self.edit(self.film, 'C01-model-1', lost('2026-12-24T12:00:00Z'))
        self.assertIsNotNone(fallib._maybe_paid(self.film, 'C01-model'))
        self.quote('--go', 'the script lock')
        self.assertEqual(self.card('GO-FAL-C01-model-4')['ask'], 'go')

    def test_a_number_that_was_sent_is_never_used_again(self):
        """The quote and its card deleted, its claim left: the next quote has the next number, and nothing false is written"""
        self.quote('--go', 'the script lock')
        self.assertEqual(self.run_quote()[0], 0)
        rows = self.fal_rows()
        os.remove(os.path.join(self.film, 'fal', 'quotes', 'C01-model-1.json'))
        d = self.cards()
        with open(os.path.join(self.film, 'review', 'cards.json'), 'w', encoding='utf-8') as fh:
            json.dump({**d, 'sections': []}, fh)
        self.assertTrue(self.quote('--go', 'the script lock')[1].startswith('quote C01-model-2: '))
        self.assertEqual((self.fal_rows(), self.quote_file('C01-model-2')['jobs'][0]['state']), (rows, 'quoted'))

    def quote_in(self, film, n):
        with open(os.path.join(film, 'fal', 'quotes', f'C01-model-{n}.json'), encoding='utf-8') as fh:
            return json.load(fh)

    def test_two_runs_at_once_pay_once(self):
        """The same quote run by five commands at once, on a film and in a bench: each request goes out once, the others wait
        their turn or say that it is being run (exit 5), and running it again gives what the first one made"""
        bench = self.bench()
        for film in (self.film, bench):
            with self.subTest(film):
                self.stand.submits = 0
                pictures = [{'image_url': {'file': 'cast/C01-anna/pick.png'}}] * 2
                self.quote('--go', 'the script lock', film=film, input=pictures)
                if film == bench: self.press(bench)
                args = [sys.executable, FAL, 'run', film, '--quote', 'C01-model-1', '--out', 'cast/C01-anna/model/source', '--name', 'anna']
                runs = [subprocess.Popen(args, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=STUDIO) for _ in range(5)]
                said = [(r.communicate(timeout=60), r.returncode) for r in runs]
                self.assertEqual(self.stand.submits, 2, said)
                self.assertEqual({code for _, code in said} - {0, 5}, set(), said)
                self.assertIn(0, [code for _, code in said])
                self.assertEqual(self.fal(*args[2:])[0], 0)
                self.assertEqual((self.stand.submits, self.spend(film).count('| fal.ai')), (2, 2))

    def test_a_request_goes_out_once_without_any_lock(self):
        """Where there are no locks, and after a command that was killed: a request another command took is not sent"""
        self.quote('--go', 'the script lock')
        taken = os.path.join(self.film, 'fal', 'sent', 'C01-model-1.1')
        q = fallib.load_quote(self.film, 'C01-model-1')
        with mock.patch.object(fallib.fcntl, 'flock', side_effect=OSError(45, 'Operation not supported')):
            with fallib._alone(self.film, 'C01-model-1'):
                self.assertEqual(fallib._claim(self.film, q, 1), taken)
        code, _, err = self.run_quote()
        self.assertEqual((code, self.stand.submits), (5, 0))
        self.assertIn('is being sent by another command', err)
        os.utime(taken, (1, 1))
        code, _, err = self.run_quote()
        self.assertEqual((code, self.stand.submits), (1, 0))
        self.assertIn('may have sent it, and it is never sent again', err)
        self.assertEqual((self.quote_file()['jobs'][0]['state'], len(self.fal_rows()), fallib.spent(self.film)), ('unknown', 1, (eur(0.3), 0)))
        self.assertEqual((self.run_quote()[0], len(self.fal_rows())), (1, 1))
        self.quote('--go', 'the script lock')
        self.answer('GO-FAL-C01-model-2', True)
        taken = taken.replace('model-1', 'model-2')
        self.run_quote = lambda: Fal.run_quote(self, qid='C01-model-2')
        self.stand.scenario['submit'] = 'exhausted'                              # fal said no: it has nothing, so it may go again
        self.assertEqual((self.run_quote()[0], os.path.exists(taken)), (6, False))
        self.stand.scenario['submit'] = 'ok'
        self.assertEqual((self.run_quote()[0], self.stand.submits), (0, 1))


if __name__ == '__main__':
    unittest.main()
