"""Offline tests of rig_meshy.py, path D's fal step and its bone map (#34): a version's Meshy rig quoted on a card that asks
(or is covered), the cap with the film's open quotes counted, the refusals, the run into model/source/ with its receipt
and spend row (Meshy's rig_task_id kept), the 503 retried once, no key; the meshy bone map, its family check, its joints
(the captured Meshy armature, fixtures/meshy-armature.json) and their mirroring.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_rig_meshy.py [-v]
Never calls fal: the fal cases run on the stand-in (tools/fal/standin.py) in test_fal.py's films (scratch.nosync/,
removed after), whose tearDown finds the key in no file and no output."""
import json, os, subprocess, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'fal'))
import fallib as fal, model, rig_meshy
from test_fal import Fal, RIG, TRIPO, say

RIG_MESHY = os.path.join(HERE, 'rig_meshy.py')
ARMATURE = os.path.join(HERE, 'fixtures', 'meshy-armature.json')
GO = 'owner: M2 Meshy rig test (#34)'


class Quote(Fal):
    def setUp(self):
        super().setUp()
        self.stand.scenario['estimate'] = 'fields'             # fal's estimate as the catalogue's price: one rig $0.20
        self.cast = os.path.join(self.film, 'cast', 'C01-anna')
        self.version(1)

    def version(self, n, **over):
        """v<n> of C01 as an import leaves it (rig null, proportions pass, 1.0 m), and its export's file"""
        v = os.path.join(self.cast, 'model', f'v{n}')
        os.makedirs(os.path.join(v, 'meshy'), exist_ok=True)
        os.makedirs(os.path.join(self.cast, 'model', 'source'), exist_ok=True)
        for p in (os.path.join(v, f'C01-model-v{n}.blend'), os.path.join(self.cast, 'model', 'source', 'anna.glb'),
                  os.path.join(v, 'meshy', f'C01-v{n}-rig-in.glb')):
            with open(p, 'wb') as fh:
                fh.write(b'glTF')
        rec = {'id': 'C01', 'name': 'Anna', 'version': n, 'made': '2026-12-22', 'height': 1.0,
               'style': {'id': 'blocky', 'version': 2}, 'provenance': {'kind': 'user', 'file': 'anna.glb'}, 'rig': None,
               'proportions': model.bodies.mannequin_record(1.0), 'checks': {'proportions': 'pass'}, **over}
        with open(os.path.join(v, 'model.json'), 'w', encoding='utf-8') as fh:
            json.dump(rec, fh)
        self.assertEqual(model.problems(rec, os.path.join(v, 'model.json')), [])
        return v

    def rm(self, *args):
        r = subprocess.run([sys.executable, RIG_MESHY, *args], env=self.env, capture_output=True, text=True, cwd=STUDIO)
        self.outputs += [r.stdout, r.stderr]
        for text in (r.stdout, r.stderr):
            self.assertNotIn('://', text)
            self.assertNotIn('Traceback', text)
        return r.returncode, r.stdout, r.stderr

    def test_quote_card_asks_with_the_catalogue_defaults(self):
        code, out, err = self.rm('quote', self.film, '--cid', 'C01')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(out, f'quote C01-rig-1: €{say(0.2)} (about $0.20, fal estimate); waits for the go on '
                              'GO-FAL-C01-rig-1\n')
        q = self.quote_file('C01-rig-1')
        self.assertEqual(q['endpoint'], RIG)
        self.assertEqual(q['items'][0]['input'], {'skeleton_template': 'meshyrig', 'include_fingers': False,
                                                  'enable_animation': False, 'height_meters': 1.0,
                                                  'model_url': {'file': 'cast/C01-anna/model/v1/meshy/C01-v1-rig-in.glb'}})
        self.assertEqual((q['what'], q['label'], q['stage'], q['go'], q['asks']),
                         ('C01 Anna rig v1 · Meshy', 'C01 rig v1 meshy', '2 Characters', None, True))
        c = self.card('GO-FAL-C01-rig-1')
        self.assertEqual((c['ask'], c['at'], c['items']), ('go', 'sheet', [{'file': 'cast/C01-anna/model/v1/meshy/C01-v1-rig-in.glb',
                                                                             'label': 'the model'}]))

    def test_covered_by_go_then_over_the_cap_asks(self):
        code, out, _ = self.rm('quote', self.film, '--cid', 'C01', '--go', GO)
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith(f'covered by "{GO}", run it now\n'), out)
        self.assertNotIn('ask', self.card('GO-FAL-C01-rig-1'))
        self.version(2)
        self.setting('HARNESS_FAL_BUDGET_EUR=0.25\n')
        with open(os.path.join(self.film, 'brief.md'), encoding='utf-8') as fh:
            brief = fh.read()
        with open(os.path.join(self.film, 'brief.md'), 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(l for l in brief.split('\n') if 'fal budget' not in l))
        code, out, _ = self.rm('quote', self.film, '--cid', 'C01', '--go', GO)
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith('waits for the go on GO-FAL-C01-rig-2\n'), out)
        q = self.quote_file('C01-rig-2')
        self.assertEqual((q['budget']['pending_eur'], q['budget']['over']), (fal.item_eur(0.2, q['price']['eur_per_usd']), True))

    def test_open_quotes_count_against_the_cap(self):
        self.assertEqual(self.quote()[0], 0)                   # a model quote, not run
        self.assertEqual(self.rm('quote', self.film, '--cid', 'C01')[0], 0)
        q = self.quote_file('C01-rig-1')
        self.assertEqual(q['budget']['pending_eur'], fal.item_eur(0.3, q['price']['eur_per_usd']))
        self.assertIn(f', €{say(0.3)} in open quotes not run yet;', self.card('GO-FAL-C01-rig-1')['text'])
        self.answer('GO-FAL-C01-model-1', {'option': 'no', 'note': 'not now'})
        self.version(2)
        self.assertEqual(self.rm('quote', self.film, '--cid', 'C01')[0], 0)
        self.assertEqual(self.quote_file('C01-rig-2')['budget']['pending_eur'], fal.item_eur(0.2, q['price']['eur_per_usd']))

    def test_refusals_one_line_each(self):
        self.version(2, rig={'kind': 'auto_weights'}, checks={'proportions': 'pass', 'weights': 'pass'})
        self.version(3, checks={'proportions': 'fail'})
        v4 = self.version(4)
        os.remove(os.path.join(v4, 'meshy', 'C01-v4-rig-in.glb'))
        self.version(5)
        with open(os.path.join(self.cast, 'model', 'source', 'C01-meshy-rig-v5.glb'), 'wb') as fh:
            fh.write(b'glTF')
        self.assertEqual(self.rm('quote', self.film, '--cid', 'C01', '--version', '1')[0], 0)
        film = os.path.relpath(self.film, STUDIO)
        rig_d = f'.venv/bin/python tools/previz/blender_run.py tools/blender/rig.py -- --film {film} --cid C01 --version'
        for n, said in ((2, 'v2 is rigged already (auto_weights): re-import for a new version'),
                        (3, 'checks.proportions is fail (v3): path D rigs a measured T-pose'),
                        (4, f'no cast/C01-anna/model/v4/meshy/C01-v4-rig-in.glb: export it first (on the Mac): {rig_d} 4 --path D --export'),
                        (5, f'v5 has its Meshy rig already (cast/C01-anna/model/source/C01-meshy-rig-v5.glb): nothing to pay for; map it: '
                            f'{rig_d} 5 --path D --rigged C01-meshy-rig-v5.glb'),
                        (1, f'v1\'s Meshy rig is quoted already (C01-rig-1): run it after its go: tools/blender/rig_meshy.py run {film} '
                            '--quote C01-rig-1'),
                        (9, 'C01 has no v9 (it has v1, v2, v3, v4, v5)')):
            code, out, err = self.rm('quote', self.film, '--cid', 'C01', '--version', str(n))
            self.assertEqual((code, out), (1, ''), n)
            self.assertTrue(err.startswith(said) and err.count('\n') == 1, (n, err))
        self.assertEqual(sorted(os.listdir(os.path.join(self.film, 'fal', 'quotes'))), ['C01-rig-1.json'])
        code, _, err = self.rm('quote', self.film, '--cid', 'C09')
        self.assertEqual((code, err), (1, 'no single cast folder for C09 (cast/C09-<name>/) in the film\n'))
        code, _, err = self.rm('run', self.film, '--quote', 'C01-rig-1', '--timeout', '1')
        self.assertEqual((code, err), (3, 'waiting for the go on GO-FAL-C01-rig-1\n'))
        self.assertEqual(self.quote()[0], 0)
        code, _, err = self.rm('run', self.film, '--quote', 'C01-model-1')
        self.assertEqual((code, err.split(' (')[0]), (1, 'C01-model-1 is not a Meshy rig\'s quote'))

    def test_run_after_the_go_into_source_with_its_receipt(self):
        self.assertEqual(self.rm('quote', self.film, '--cid', 'C01')[0], 0)
        self.answer('GO-FAL-C01-rig-1', True)
        code, out, err = self.rm('run', self.film, '--quote', 'C01-rig-1')
        self.assertEqual((code, err), (0, ''))
        src = os.path.join(self.cast, 'model', 'source')
        self.assertEqual(sorted(os.listdir(src)), ['C01-meshy-rig-v1.fal.json', 'C01-meshy-rig-v1.glb', 'anna.glb'])
        rid = self.quote_file('C01-rig-1')['jobs'][0]['job_id']
        film = os.path.relpath(self.film, STUDIO)
        self.assertEqual(out, f'C01-meshy-rig-v1.glb: fal.ai · Meshy rigging, job {rid}, Meshy task standin-rig-1\n'
                              f'next (on the Mac): .venv/bin/python tools/previz/blender_run.py tools/blender/rig.py -- --film {film} '
                              '--cid C01 --version 1 --path D --rigged C01-meshy-rig-v1.glb\n')
        paid, task = rig_meshy.paid_from_receipt(os.path.join(src, 'C01-meshy-rig-v1.fal.json'))
        self.assertEqual((paid, task), ({'service': 'fal.ai · Meshy rigging', 'endpoint': RIG, 'job_id': rid,
                                         'cost': {'amount': 0.2, 'currency': 'USD'}}, 'standin-rig-1'))
        rec = dict(model.load(os.path.join(self.cast, 'model', 'v1', 'model.json')),
                   rig={'kind': 'auto_weights', 'skinning': 'lbs', 'map': 'meshy', 'paid': paid}, checks={'proportions': 'pass', 'weights': 'pass'})
        self.assertEqual(model.problems(rec), [])
        rows = self.fal_rows()
        self.assertEqual(len(rows), 1)
        self.assertIn(f'| {rid} |', rows[0])
        self.assertIn('| C01 rig v1 meshy | C01 Anna rig v1 · Meshy | go on GO-FAL-C01-rig-1 |', rows[0])
        self.assertEqual(self.stand.uploads and len(self.stand.uploads), 1)
        code, _, err = self.rm('quote', self.film, '--cid', 'C01')
        self.assertTrue(code == 1 and err.startswith('v1 has its Meshy rig already'), err)

    def test_no_key_exit_4_one_line(self):
        self.assertEqual(self.rm('quote', self.film, '--cid', 'C01', '--go', GO)[0], 0)
        env = {k: v for k, v in self.env.items() if k != 'FAL_KEY'}
        r = subprocess.run([sys.executable, RIG_MESHY, 'run', self.film, '--quote', 'C01-rig-1'], env=env,
                           capture_output=True, text=True, cwd=STUDIO)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (4, '', fal.NO_KEY + '\n'))
        self.assertEqual(self.fal_rows(), [])

    def test_meshy_503_retried_once_with_the_same_go(self):
        self.stand.scenario['status'] = 'pose-once'
        self.assertEqual(self.rm('quote', self.film, '--cid', 'C01', '--go', GO)[0], 0)
        code, out, err = self.rm('run', self.film, '--quote', 'C01-rig-1')
        self.assertEqual(code, 0, err)
        self.assertTrue(err.startswith('item 1 failed at fal (service_unavailable): 503: could not finish analysing the pose') and
                        err.rstrip().endswith(f'quoted again once: quote C01-rig-2: €{say(0.2)} (about $0.20, fal estimate); covered by "{GO}", run it now'), err)
        self.assertEqual(self.quote_file('C01-rig-2')['label'], 'C01 rig v1 meshy (retry)')
        self.assertTrue(out.startswith('C01-meshy-rig-v1.glb: '), out)
        rows = self.fal_rows()
        self.assertEqual(len(rows), 2)
        self.assertIn('| about $0 (failed: service_unavailable, refund unconfirmed) |', rows[0])
        self.assertEqual(self.quote_file('C01-rig-1')['retried_by'], 'C01-rig-2')
        self.stand.scenario['status'] = 'pose'
        self.version(2)
        self.assertEqual(self.rm('quote', self.film, '--cid', 'C01', '--go', GO)[0], 0)
        code, _, err = self.rm('run', self.film, '--quote', 'C01-rig-3')
        self.assertEqual(code, 1)
        self.assertIn('quoted again once: quote C01-rig-4', err)
        self.assertEqual(self.stand.submits, 4)                 # the retry's retry is not made
        self.assertEqual(sorted(os.listdir(os.path.join(self.film, 'fal', 'quotes'))),
                         ['C01-rig-1.json', 'C01-rig-2.json', 'C01-rig-3.json', 'C01-rig-4.json'])

    def test_the_original_run_again_never_retries_twice(self):
        """The blocker of review round 1: the retry failed too, then the original is run again"""
        self.stand.scenario['status'] = 'pose'
        self.assertEqual(self.rm('quote', self.film, '--cid', 'C01', '--go', GO)[0], 0)
        self.assertEqual(self.rm('run', self.film, '--quote', 'C01-rig-1')[0], 1)
        self.assertEqual(self.stand.submits, 2)
        for qid in ('C01-rig-1', 'C01-rig-2', 'C01-rig-1'):
            code, out, err = self.rm('run', self.film, '--quote', qid)
            self.assertEqual((code, out), (1, ''), qid)
            if qid == 'C01-rig-1':
                self.assertTrue(err.rstrip().endswith('retried once already (C01-rig-2): quote it again yourself'), err)
        self.assertEqual(self.stand.submits, 2)
        self.assertEqual(sorted(os.listdir(os.path.join(self.film, 'fal', 'quotes'))), ['C01-rig-1.json', 'C01-rig-2.json'])
        q = self.quote_file('C01-rig-1')                       # without retried_by (an older quote): found by its label
        del q['retried_by']
        fal.save_quote(self.film, q)
        code, _, err = self.rm('run', self.film, '--quote', 'C01-rig-1')
        self.assertTrue(code == 1 and err.rstrip().endswith('retried once already (C01-rig-2): quote it again yourself'), err)
        self.assertEqual(self.stand.submits, 2)

    def test_only_a_503_is_retried(self):
        for error_type, again in (('service_unavailable', True), ('http 503', True), ('http 500', False),
                                  ('image_load_error', False), ('validation_error', False)):
            job = {'state': 'failed', 'error_type': error_type, 'error': 'could not analyse the pose (503)'}
            self.assertEqual(rig_meshy.retryable(job), again, error_type)
        self.assertFalse(rig_meshy.retryable({'state': 'done', 'error_type': 'service_unavailable'}))

    def test_retry_waits_for_a_go_when_the_first_asked(self):
        self.stand.scenario['status'] = 'pose'
        self.assertEqual(self.rm('quote', self.film, '--cid', 'C01')[0], 0)
        self.answer('GO-FAL-C01-rig-1', True)
        code, _, err = self.rm('run', self.film, '--quote', 'C01-rig-1')
        self.assertEqual(code, 3)
        self.assertTrue(err.rstrip().endswith('waits for the go on GO-FAL-C01-rig-2'), err)
        self.assertEqual(self.stand.submits, 1)


class BoneMap(unittest.TestCase):
    """The meshy map against the captured Meshy armature: names, parents and joint heads (m, the kit's frame)"""
    @classmethod
    def setUpClass(cls):
        with open(ARMATURE, encoding='utf-8') as fh:
            cls.arm = json.load(fh)
        cls.map = rig_meshy.load_map()

    def test_the_map_covers_every_kit_bone(self):
        self.assertEqual(sorted(self.map['bones']), sorted(model.bodies.BONES))
        self.assertEqual(sorted(self.map['joints']), sorted(model.bodies.BONES))

    def test_the_captured_family_maps_every_bone(self):
        got, rest = rig_meshy.groups(self.map, self.arm['bones'])
        self.assertEqual(rest, [])
        self.assertEqual(sorted(b for bs in got.values() for b in bs), sorted(self.arm['bones']))
        self.assertEqual(len(self.arm['bones']), 24)
        self.assertEqual(got['spine'], ['Spine02', 'Spine01', 'Spine', 'LeftShoulder', 'RightShoulder'])

    def test_fingers_ride_the_hand_and_strangers_are_named(self):
        got, rest = rig_meshy.groups(self.map, list(self.arm['bones']) + ['LeftHandIndex1', 'RightHandThumb2', 'Tail'])
        self.assertEqual((got['hand.L'], got['hand.R'], rest), (['LeftHand', 'LeftHandIndex1'], ['RightHand', 'RightHandThumb2'], ['Tail']))

    def test_another_family_refused_with_the_kit_bones_unmapped(self):
        mixamo = [n.replace('Left', 'mixamorig:Left') for n in self.arm['bones']]
        with self.assertRaises(rig_meshy.MapError) as e:
            rig_meshy.groups(self.map, mixamo)
        said = str(e.exception)
        self.assertTrue(said.startswith('the rig is not meshy\'s family (meshyrig'), said)
        self.assertIn('kit bones spine, uarm.L, farm.L, hand.L, thigh.L, shin.L, foot.L unmapped (no LeftArm, ', said)
        with self.assertRaises(rig_meshy.MapError) as e:
            rig_meshy.groups(self.map, [n for n in self.arm['bones'] if n != 'neck'])
        self.assertIn('kit bones neck unmapped (no neck)', str(e.exception))

    def test_a_broken_map_is_named(self):
        bad = dict(self.map, bones={k: v for k, v in self.map['bones'].items() if k != 'neck'},
                   joints=dict(self.map['joints'], head={'head': 'Head', 'tail': 'Nose'}))
        path = os.path.join(rig_meshy.MAPS, 'test-broken.json')
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(bad, fh)
        try:
            with self.assertRaises(rig_meshy.MapError) as e:
                rig_meshy.load_map('test-broken')
        finally:
            os.remove(path)
        self.assertEqual(str(e.exception), 'bonemaps/test-broken.json: neck has no source bones; neck: joint neck is not a mapped bone; '
                                           'head: joint Nose is not a mapped bone')

    def test_joints_from_the_captured_armature(self):
        heads = self.arm['heads']
        bones = rig_meshy.kit_joints(self.map, heads, lambda k: [])
        self.assertEqual(bones['hips'], (heads['Hips'], heads['Spine02']))
        self.assertEqual(bones['head'], (heads['Head'], heads['head_end']))
        self.assertEqual(bones['farm.L'], (heads['LeftForeArm'], heads['LeftHand']))
        self.assertEqual(bones['hand.L'], (heads['LeftHand'], heads['LeftHand']))   # no vertices past the wrist: the head
        for s, x in (('L', 1), ('R', -1)):                    # the kit's sides: .L on +x
            self.assertGreater(x * bones['uarm.' + s][0][0], 0, s)
        order = [bones['shin.L'][1][2], bones['shin.L'][0][2], bones['thigh.L'][0][2], bones['uarm.L'][0][2], bones['head'][0][2]]
        self.assertEqual(order, sorted(order))

    def test_extent_along_the_chain(self):
        self.assertEqual(rig_meshy.extent([1, 0, 1], [0, 0, 1], [1, 0, 1], [[1.2, 0.1, 1], [1.1, 0, 0.9], [0.9, 0, 1]]),
                         [1.2, 0.0, 1.0])
        self.assertEqual(rig_meshy.extent([0, 0, 0], [0, 0, 0], [0, -1, 0], []), [0.0, 0.0, 0.0])

    def test_symmetrised_past_a_centimetre(self):
        bones = {'uarm.L': ([0.2, 0.0, 0.8], [0.4, 0.0, 0.8]), 'uarm.R': ([-0.2, 0.004, 0.8], [-0.4, 0.0, 0.8]),
                 'thigh.L': ([0.1, 0.0, 0.5], [0.1, 0.0, 0.3]), 'thigh.R': ([-0.13, 0.0, 0.5], [-0.1, 0.0, 0.3])}
        out, moved = rig_meshy.symmetrise(bones)
        self.assertEqual(moved, {'thigh.L thigh.R': 0.03})
        self.assertEqual(out['uarm.R'], bones['uarm.R'])
        self.assertEqual([[round(c, 6) for c in p] for p in out['thigh.L']], [[0.115, 0.0, 0.5], [0.1, 0.0, 0.3]])
        self.assertEqual([[round(c, 6) for c in p] for p in out['thigh.R']], [[-0.115, 0.0, 0.5], [-0.1, 0.0, 0.3]])
        self.assertEqual(rig_meshy.joints_off(out, bones), {'uarm.L': 0.0, 'uarm.R': 0.0, 'thigh.L': 0.015, 'thigh.R': 0.015})

    def test_the_head_stands_upright_to_the_top(self):
        heads = self.arm['heads']
        bones = rig_meshy.kit_joints(self.map, heads, lambda k: [])
        up = rig_meshy.upright(bones, 1.0)
        self.assertEqual(up['head'], (heads['Head'], [heads['Head'][0], heads['Head'][1], 1.0]))
        self.assertEqual({k: v for k, v in up.items() if k != 'head'}, {k: v for k, v in bones.items() if k != 'head'})
        self.assertEqual(bones['head'][1], heads['head_end'])             # the input is left as it was

    def test_a_record_from_the_captured_joints_passes_the_check(self):
        """Meshy's joints, the head upright and the arms hung as the kit's (rig.py's rest_bones), make a record
        body.check takes (path D's proportions, #72)"""
        body = model.bodies
        heads = self.arm['heads']
        top = max(h[2] for h in heads.values()) + 0.1
        past = {'hand.L': [[0.44, 0.047, 0.455]], 'hand.R': [[-0.44, 0.047, 0.455]],       # each chain end's vertices past it
                'foot.L': [heads['LeftToeBase']], 'foot.R': [heads['RightToeBase']]}
        joints, _ = rig_meshy.symmetrise(rig_meshy.upright(rig_meshy.kit_joints(self.map, heads, lambda k: past.get(k, [])), top))
        hung = dict(joints)
        for s, _ in body.SIDES:                              # rest_bones in plain Python: the shoulder and each length kept
            p = joints['uarm.' + s][0]
            for n in ('uarm.', 'farm.', 'hand.'):
                h0, t0 = body.BONES[n + s][:2]
                q = body._add(p, body._mul(body._unit(body._sub(t0, h0)), body._len(body._sub(joints[n + s][1], joints[n + s][0]))))
                hung[n + s], p = (p, q), q
        rec = body.from_rest_bones(hung, top, 'rig')
        self.assertEqual(body.check(rec, top), [])
        self.assertEqual(rec['head_top'], round(top, 5))


if __name__ == '__main__':
    unittest.main()
