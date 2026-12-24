"""Offline tests of rig_hyper3d.py, an own rig's paid rig on fal (#76, story 76e): Hyper3D's stock clips listed (free, no
card, no row), a version's Hyper3D rig quoted with the catalogue's pinned defaults on a card that asks (or is covered),
the cap with the film's open quotes counted, the refusals, the run into model/source/ with its receipt (each clip's
action), its spend row and the import's command, rig.paid and the provenance from the receipt, a failed job leaving no
file and no version, no key.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_rig_hyper3d.py [-v]
Never calls fal: every case runs on the stand-in (tools/fal/standin.py) in test_fal.py's films (scratch.nosync/,
removed after), whose tearDown finds the key in no file and no output."""
import json, os, subprocess, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'fal'))
import fallib as fal, model, rig_hyper3d
from standin import STOCK
from test_fal import Fal, say

RIG_HYPER3D = os.path.join(HERE, 'rig_hyper3d.py')
H3D = rig_hyper3d.ENDPOINT
GO = 'owner: M2 Hyper3D rig test (#96)'
IDLE, WALK = 'standin-canine-idle', 'standin-canine-walk'
CLIPS = ('--clip', f'idle={IDLE}', '--clip', f'walk={WALK}')
RIG_IN = 'cast/C02-rex/model/v1/hyper3d/C02-v1-rig-in.glb'


class Hyper3D(Fal):
    def setUp(self):
        super().setUp()
        self.stand.scenario['estimate'] = 'fields'             # fal's estimate as the catalogue's price: one rig $0.20
        self.cast = os.path.join(self.film, 'cast', 'C02-rex')
        self.version(1)

    def version(self, n, rig_in=True, **over):
        """v<n> of C02 as a plain import of a generated dog leaves it (rig null, no T-pose, 0.6 m), and its rig-in file;
        an own rig's with its import facts"""
        v = os.path.join(self.cast, 'model', f'v{n}')
        src = os.path.join(self.cast, 'model', 'source')
        os.makedirs(os.path.join(v, 'hyper3d'), exist_ok=True)
        os.makedirs(os.path.join(v, 'check'), exist_ok=True)
        if over.get('rig'):
            with open(os.path.join(v, 'check', 'import.json'), 'w', encoding='utf-8') as fh:
                json.dump({'rig': {'armature': 'C02-rig', 'bones': {'Root': None}, 'actions': {'Idle': {}}}}, fh)
        os.makedirs(src, exist_ok=True)
        for p in [os.path.join(v, f'C02-model-v{n}.blend'), os.path.join(src, 'C02-h3-1-text-to-3d-1.glb')] + \
                 ([os.path.join(v, 'hyper3d', f'C02-v{n}-rig-in.glb')] if rig_in else []):
            with open(p, 'wb') as fh:
                fh.write(b'glTF')
        prov = {'kind': 'generated', 'service': 'fal.ai · Tripo H3.1 text-to-3D', 'endpoint': 'tripo3d/h3.1/text-to-3d',
                'job_id': 'tripo-1', 'cost': {'amount': 0.2, 'currency': 'USD'}, 'prompt': 'a brown dog'}
        rec = {'id': 'C02', 'name': 'Rex', 'kind': 'character', 'version': n, 'made': '2026-12-24', 'height': 0.6,
               'style': {'id': 'blocky', 'version': 2}, 'provenance': prov, 'rig': None, 'face': None, 'proportions': None,
               'checks': {'proportions': 'fail', 'weights': 'not_run', 'mouth': 'not_run'}, **over}
        with open(os.path.join(v, 'model.json'), 'w', encoding='utf-8') as fh:
            json.dump(rec, fh)
        self.assertEqual(model.problems(rec, os.path.join(v, 'model.json')), [])
        return v

    def h3d(self, *args, env=None):
        r = subprocess.run([sys.executable, RIG_HYPER3D, *args], env=env or self.env, capture_output=True, text=True,
                           cwd=STUDIO)
        self.outputs += [r.stdout, r.stderr]
        for text in (r.stdout, r.stderr):
            self.assertNotIn('://', text)
            self.assertNotIn('Traceback', text)
        return r.returncode, r.stdout, r.stderr

    def quoted(self, *more):
        return self.h3d('quote', self.film, '--cid', 'C02', '--template', 'quadruped', *CLIPS, *more)

    def test_clips_listed_free(self):
        code, out, err = self.h3d('clips', '--category', 'canine')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(out, f'{IDLE}  Canine idle · canine · loop in place · 2 s · a stand-in idle\n'
                              f'{WALK}  Canine walk · canine · loop that travels · 2 s · a stand-in walk\n')
        self.assertEqual((self.stand.payloads, list(self.stand.jobs.values())[0][0]), ([{'category': 'canine'}], rig_hyper3d.CLIPS))
        code, out, _ = self.h3d('clips', '--json')
        self.assertEqual((code, json.loads(out)), (0, STOCK))
        self.assertEqual(self.fal_rows(), [])
        self.assertFalse(os.path.isdir(os.path.join(self.film, 'fal', 'quotes')) and os.listdir(os.path.join(self.film, 'fal', 'quotes')))
        env = {k: v for k, v in self.env.items() if k != 'FAL_KEY'}
        self.assertEqual(self.h3d('clips', env=env), (4, '', fal.NO_KEY + '\n'))
        self.setting('HARNESS_FAL_ENDPOINTS=hyper3d/rigging\n')           # the list comes on with its parent
        self.assertEqual(self.h3d('clips', '--category', 'canine')[0], 0)

    def test_quote_card_asks_with_the_pinned_defaults(self):
        code, out, err = self.quoted()
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(out, f'quote C02-rig-1: €{say(0.2)} (about $0.20, fal estimate); waits for the go on GO-FAL-C02-rig-1\n')
        q = self.quote_file('C02-rig-1')
        self.assertEqual(q['endpoint'], H3D)
        self.assertEqual(q['items'][0]['input'], {'geometry_file_format': 'glb', 'skinning_method': 'shell', 'in_place': True,
                                                  'model_url': {'file': RIG_IN}, 'bone_template': 'quadruped',
                                                  'animation_presets': [IDLE, WALK]})
        self.assertEqual((q['what'], q['label'], q['stage'], q['go'], q['asks'], q['clips']),
                         ('C02 Rex rig v1 · Hyper3D quadruped, clips idle, walk', 'C02 rig v1 hyper3d', '2 Characters', None,
                          True, {'idle': IDLE, 'walk': WALK}))
        c = self.card('GO-FAL-C02-rig-1')
        self.assertEqual((c['ask'], c['at'], c['items']), ('go', 'sheet', [{'file': RIG_IN, 'label': 'the model'}]))
        self.assertIn('€10', c['text'])                        # the film's cap
        self.assertIn('check cast/C02-rex/model/v1/turntable.png: Hyper3D does not turn the model', c['text'])
        self.assertEqual(self.stand.submits, 0)

    def test_covered_by_go_then_over_the_cap_asks(self):
        code, out, _ = self.quoted('--go', GO)
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith(f'covered by "{GO}", run it now\n'), out)
        self.assertNotIn('ask', self.card('GO-FAL-C02-rig-1'))
        self.version(2)
        self.setting('HARNESS_FAL_BUDGET_EUR=0.25\n')
        with open(os.path.join(self.film, 'brief.md'), encoding='utf-8') as fh:
            brief = fh.read()
        with open(os.path.join(self.film, 'brief.md'), 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(l for l in brief.split('\n') if 'fal budget' not in l))
        code, out, _ = self.quoted('--go', GO)
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith('waits for the go on GO-FAL-C02-rig-2\n'), out)
        q = self.quote_file('C02-rig-2')
        self.assertEqual((q['budget']['pending_eur'], q['budget']['over']), (fal.item_eur(0.2, q['price']['eur_per_usd']), True))

    def test_an_unsure_import_is_named(self):
        """rig_in.py's WARN: what a --kind creature import was not sure of; nothing for a sure one, a turn given by hand,
        a person's import, or none"""
        folder = os.path.join(self.film, 'facts')
        os.makedirs(os.path.join(folder, 'check'))
        rule = lambda why, **more: {'rule': 'creature', 'deg': 0, 'evidence': {'by': why}, **more}
        self.assertEqual(rig_hyper3d.unsure(folder), [])
        for up, turn, want in (
                (rule('4 feet', sure=True), rule('its toes', sure=True), []),
                (rule('no feet', sure=False), rule('its head', sure=False), ['up: no feet', 'turn: its head']),
                ({'rule': 'given', 'deg': 0, 'evidence': '--up z'}, rule('its head', sure=False), ['turn: its head']),
                (rule('standing'), rule('the toes'), [])):
            with open(os.path.join(folder, 'check', 'import.json'), 'w', encoding='utf-8') as fh:
                json.dump({'up': up, 'turn': turn}, fh)
            self.assertEqual(rig_hyper3d.unsure(folder), want)

    def test_open_quotes_count_against_the_cap(self):
        self.assertEqual(self.quote()[0], 0)                   # a model quote, not run
        self.assertEqual(self.quoted()[0], 0)
        q = self.quote_file('C02-rig-1')
        self.assertEqual(q['budget']['pending_eur'], fal.item_eur(0.3, q['price']['eur_per_usd']))
        self.assertIn(f', €{say(0.3)} in open quotes not run yet;', self.card('GO-FAL-C02-rig-1')['text'])

    def test_refusals_one_line_each(self):
        self.version(2, rig={'kind': 'own', 'armature': 'C02-rig', 'root': 'Root', 'hold': None,
                             'clips': {'idle': {'action': 'Idle', 'loop': True}}, 'paid': None},
                     checks={'proportions': 'n/a', 'weights': 'not_run', 'mouth': 'not_run'}, size={'length': 0.8, 'width': 0.3})
        self.version(3, rig_in=False)
        self.version(4)
        with open(os.path.join(self.cast, 'model', 'source', 'C02-hyper3d-rig-v4.glb'), 'wb') as fh:
            fh.write(b'glTF')
        self.assertEqual(self.quoted('--version', '1')[0], 0)
        film = os.path.relpath(self.film, STUDIO)
        run = f'.venv/bin/python tools/previz/blender_run.py tools/blender/'
        for n, more, said in (
                (2, CLIPS, 'v2 is rigged already (own): Hyper3D rigs an import\'s unrigged mesh'),
                (3, CLIPS, f'no cast/C02-rex/model/v3/hyper3d/C02-v3-rig-in.glb: export it first (on the Mac): {run}rig_in.py -- '
                           f'--film {film} --cid C02 --version 3'),
                (4, CLIPS, f'v4 has its Hyper3D rig already (cast/C02-rex/model/source/C02-hyper3d-rig-v4.glb): nothing to pay '
                           f'for; import it: {run}import_model.py -- --film {film} --cid C02 --source C02-hyper3d-rig-v4.glb --own'),
                (1, CLIPS, f'v1\'s Hyper3D rig is quoted already (C02-rig-1): run it after its go: tools/blender/rig_hyper3d.py '
                           f'run {film} --quote C02-rig-1'),
                (5, (), 'no idle clip: give --clip idle=<clip id>'),
                (5, ('--clip', f'walk={WALK}'), 'no idle clip'),
                (5, ('--clip', 'idle'), '--clip idle: <verb>=<clip id> is wanted'),
                (5, ('--clip', 'Idle=x'), '--clip Idle=x: <verb>=<clip id> is wanted'),
                (5, CLIPS + ('--clip', 'walk=other'), '--clip walk: given twice'),
                (5, CLIPS + ('--clip', f'trot={WALK}'), f'--clip: {WALK} for more than one verb'),
                (5, ('--clip', 'idle=i', *[a for k in range(10) for a in ('--clip', f'v{k}=c{k}')]), '11 clips: Hyper3D takes 10 at most'),
                (9, CLIPS, 'C02 has no v9 (it has v1, v2, v3, v4, v5)')):
            if n == 5:
                self.version(5)
            code, out, err = self.h3d('quote', self.film, '--cid', 'C02', '--version', str(n), '--template', 'quadruped', *more)
            self.assertEqual((code, out), (1, ''), (n, more))
            self.assertTrue(err.startswith(said) and err.count('\n') == 1, (n, err))
        self.assertEqual(self.h3d('quote', self.film, '--cid', 'C02', '--template', 'human', *CLIPS)[0], 2)   # argparse
        self.assertEqual(sorted(os.listdir(os.path.join(self.film, 'fal', 'quotes'))), ['C02-rig-1.json'])
        code, _, err = self.h3d('run', self.film, '--quote', 'C02-rig-1', '--timeout', '1')
        self.assertEqual((code, err), (3, 'waiting for the go on GO-FAL-C02-rig-1\n'))
        self.assertEqual(self.quote()[0], 0)
        code, _, err = self.h3d('run', self.film, '--quote', 'C01-model-1')
        self.assertEqual((code, err.split(' (')[0]), (1, 'C01-model-1 is not a Hyper3D rig\'s quote'))
        self.assertEqual(self.stand.submits, 0)

    def test_run_after_the_go_into_source_with_its_receipt(self):
        code, _, err = self.h3d('quote', self.film, '--cid', 'C02', '--template', 'quadruped', '--clip', f'walk={WALK}',
                                '--clip', f'idle={IDLE}')                # Hyper3D gives the actions back in its own order
        self.assertEqual((code, err), (0, ''))
        self.answer('GO-FAL-C02-rig-1', True)
        code, out, err = self.h3d('run', self.film, '--quote', 'C02-rig-1')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.stand.payloads, [{'geometry_file_format': 'glb', 'skinning_method': 'shell', 'in_place': True,
                                                'model_url': self.stand.payloads[0]['model_url'], 'bone_template': 'quadruped',
                                                'animation_presets': [WALK, IDLE]}])
        self.assertTrue(self.stand.payloads[0]['model_url'].startswith(self.stand.url + '/cdn/'))   # the uploaded rig-in file
        src = os.path.join(self.cast, 'model', 'source')
        self.assertEqual(sorted(os.listdir(src)), ['C02-h3-1-text-to-3d-1.glb', 'C02-hyper3d-rig-v1.fal.json',
                                                   'C02-hyper3d-rig-v1.glb'])
        rid = self.quote_file('C02-rig-1')['jobs'][0]['job_id']
        film = os.path.relpath(self.film, STUDIO)
        self.assertEqual(out, f'C02-hyper3d-rig-v1.glb: fal.ai · Hyper3D rigging, job {rid}, clips {IDLE}, {WALK}\n'
                              f'next (on the Mac): .venv/bin/python tools/previz/blender_run.py tools/blender/import_model.py -- '
                              f'--film {film} --cid C02 --source C02-hyper3d-rig-v1.glb --height 0.6 --own '
                              f'--clip walk={WALK} --clip idle={IDLE}\n')
        receipt = os.path.join(src, 'C02-hyper3d-rig-v1.fal.json')
        with open(receipt, encoding='utf-8') as fh:
            r = json.load(fh)
        self.assertEqual((r['inputs'], r['result']), ([RIG_IN], {rig_hyper3d.ACTIONS: [IDLE, WALK]}))
        paid = model.paid_from_receipt(receipt)
        self.assertEqual(paid, {'service': 'fal.ai · Hyper3D rigging', 'endpoint': H3D, 'job_id': rid,
                                'cost': {'amount': 0.2, 'currency': 'USD'}})
        v1 = model.load(os.path.join(self.cast, 'model', 'v1', 'model.json'))
        self.assertEqual(model.rigged_from_receipt(receipt, 'C02'), (1, v1['provenance']))   # the mesh's provenance kept
        rec = dict(v1, version=2, proportions=None, size={'length': 0.8, 'width': 0.3},
                   checks={'proportions': 'n/a', 'weights': 'not_run', 'mouth': 'not_run'},
                   rig={'kind': 'own', 'armature': 'C02-rig', 'root': 'Root', 'hold': None, 'paid': paid,
                        'clips': {'idle': {'action': IDLE, 'loop': True}}})
        self.assertEqual(model.problems(rec), [])
        rows = self.fal_rows()
        self.assertEqual(len(rows), 1)
        self.assertIn(f'| {rid} |', rows[0])
        self.assertIn('| C02 rig v1 hyper3d | C02 Rex rig v1 · Hyper3D quadruped, clips walk, idle | go on GO-FAL-C02-rig-1 |', rows[0])
        self.assertEqual(len(self.stand.uploads), 1)
        self.assertEqual(self.h3d('run', self.film, '--quote', 'C02-rig-1')[0], 0)   # again: nothing sent again
        self.assertEqual(self.stand.submits, 1)
        code, _, err = self.quoted()
        self.assertTrue(code == 1 and err.startswith('v1 has its Hyper3D rig already'), err)

    def test_clips_paired_by_id_only(self):
        cmd = '.venv/bin/python tools/previz/blender_run.py tools/blender/import_model.py -- --film f --cid C02 --source x.glb --height 0.6 --own'
        sent = {'idle': 'canine_000001', 'walk': 'canine_000007', 'run': 'canine_000002'}
        got = ['canine_000001', 'canine_000002', 'canine_000007']             # as fal gave #96's run's: sorted
        self.assertEqual(rig_hyper3d.import_cmd('f', 'C02', 'x.glb', 0.6, sent, got),
                         cmd + ' --clip idle=canine_000001 --clip walk=canine_000007 --clip run=canine_000002')
        for other in (['Idle', 'Run', 'Walk'], ['canine_000001'], []):          # other names, or fewer: no table at all
            self.assertEqual(rig_hyper3d.import_cmd('f', 'C02', 'x.glb', 0.6, sent, other), cmd, other)

    def test_a_failed_job_leaves_no_file_and_no_version(self):
        self.stand.scenario['status'] = 'failed'
        self.assertEqual(self.quoted('--go', GO)[0], 0)
        code, out, err = self.h3d('run', self.film, '--quote', 'C02-rig-1')
        self.assertEqual((code, out), (1, ''))
        self.assertTrue(err.startswith('item 1 failed at fal (image_load_error)') and err.rstrip().endswith('no file was written'), err)
        self.assertEqual(sorted(os.listdir(os.path.join(self.cast, 'model', 'source'))), ['C02-h3-1-text-to-3d-1.glb'])
        self.assertIsNone(model.load(os.path.join(self.cast, 'model', 'v1', 'model.json'))['rig'])    # v1 still unrigged
        code, out, _ = self.quoted('--go', GO)                         # nothing to import: v1 can be quoted again
        self.assertTrue(code == 0 and out.startswith('quote C02-rig-2: '), out)
        rows = self.fal_rows()
        self.assertEqual(len(rows), 1)
        self.assertIn('| about $0 (failed: image_load_error, refund unconfirmed) |', rows[0])

    def test_no_key_exit_4_one_line(self):
        self.assertEqual(self.quoted('--go', GO)[0], 0)
        env = {k: v for k, v in self.env.items() if k != 'FAL_KEY'}
        self.assertEqual(self.h3d('run', self.film, '--quote', 'C02-rig-1', env=env), (4, '', fal.NO_KEY + '\n'))
        self.assertEqual(self.fal_rows(), [])

    def test_paid_from_receipt_only_a_rigging_jobs(self):
        src = os.path.join(self.cast, 'model', 'source')
        for name, endpoint in (('rig', H3D), ('mesh', 'tripo3d/h3.1/text-to-3d')):
            with open(os.path.join(src, f'{name}.fal.json'), 'w', encoding='utf-8') as fh:
                json.dump({'service': 's', 'endpoint': endpoint, 'job_id': 'j', 'cost': {'amount': 0.2, 'currency': 'USD'}}, fh)
        self.assertEqual(model.paid_from_receipt(os.path.join(src, 'rig.fal.json'))['endpoint'], H3D)
        self.assertIsNone(model.paid_from_receipt(os.path.join(src, 'mesh.fal.json')))
        with open(os.path.join(src, 'bad.fal.json'), 'w', encoding='utf-8') as fh:
            json.dump({'endpoint': H3D}, fh)
        with self.assertRaises(model.ModelError) as e:
            model.paid_from_receipt(os.path.join(src, 'bad.fal.json'))
        self.assertTrue(str(e.exception).startswith('bad.fal.json: not a fal receipt'), e.exception)


if __name__ == '__main__':
    unittest.main()
