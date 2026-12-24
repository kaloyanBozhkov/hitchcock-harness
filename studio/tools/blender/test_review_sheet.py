"""Offline tests of the review sheet (#37): review_sheet.py's index and stats of a fixture version (a rigged one with its
face, one not rigged yet, an own rig, a prop), the gates' numbers and their states, and the rules of review/ (a re-run replaces it and
nothing else, a handed-in version is never written to, a failed run leaves the old sheet). No Blender: the turntable is a
stand-in, its files are headers.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_review_sheet.py [-v]"""
import json, os, struct, subprocess, sys, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model, review_sheet as sheet
from test_model import STUDIO, Library, record

PNG = b'\x89PNG\r\n\x1a\n' + struct.pack('>I4s', 13, b'IHDR') + struct.pack('>II', 640, 360)
PLAYS = {'w': 480, 'h': 480, 'fps': 24.0, 'frames': sheet.FRAMES, 'seconds': 6.0}
DRAWN = {'polys': {'triangles': 900, 'vertices': 460, 'face_triangles': 144}, 'materials': [{'name': 'Skin', 'textures': []}]}
FACE = {'mouth': 'texture', 'images': ['closed', 'open'], 'shapes': {c: 'closed' if c in 'AX' else 'open' for c in 'ABCDEFGHX'}, 'blink': 'texture'}
CHECKS = {'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'}
KEYS = ['turntable', 'stills', 'rig', 'mouth', 'face', 'talk']
CLIP = {'action': 'Idle', 'loop': True}
TALKS_LATER = 'talking test after lip-sync (#21, #22)'
ok = lambda value, limit, good=True: {'value': value, 'limit': limit, 'ok': good}


class Sheet(Library):
    """A library model with an open v1, and the runs of a sheet with the turntable stood in for."""

    def setUp(self):
        super().setUp()
        self.new()
        self.v = os.path.join(self.folder, 'v1')
        for p in (mock.patch.object(sheet, 'load', lambda blend: (None, [])), mock.patch.object(sheet, 'count', lambda meshes: DRAWN),
                  mock.patch.object(sheet, 'mp4_size', lambda path: dict(PLAYS)), mock.patch.object(sheet, 'turntable', self.turn)):
            p.start()
            self.addCleanup(p.stop)

    def turn(self, spin, meshes, height, part):
        self.write(os.path.join(part, 'turntable.mp4'), 'mp4')
        for name, _ in sheet.STILLS:
            self.png(os.path.join(part, f'{name}.png'))

    def png(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as fh:
            fh.write(PNG)

    def check(self, name, data):
        return self.write(os.path.join(self.v, 'check', name), data)

    def rigged(self, k=1):
        """v<k> rigged on path A, with its face and every check file"""
        self.v = os.path.join(self.folder, f'v{k}')
        self.version(k, rig={'kind': 'rigid_parts'}, face=FACE)
        self.check('import.json', {'head_to_height': {'value': 0.245, 'band': [0.188, 0.312]}, 'arm_angle_deg': 3.2, 'budget': 15000,
                                   'triangles_out': 850, 'proportions': {'check': 'pass', 'why': None}})
        self.check('rig.json', {'failed': [], 'static': {'zero_weight': ok(0, 0)},
                                'joint_test': {'elbow.L': {'crack_max': ok(0.0001, 0.001), 'joint_overlap': ok(0.01, None)},
                                               'knee.R': {'crack_max': ok(0.0004, 0.001), 'joints': {'note': 'x'}}}})
        self.check('face.json', {'failed': [], 'uncovered': 0, 'checks': {'gap_m': ok(0.004, 0.006)},
                                 'blink': {'gap_m': {'rest': 0.004, 'look': 0.005, 'nod': 0.004, 'limit': 0.006}, 'uncovered': 0}})
        self.check('figure-check.json', {'failed': [], 'measures': {'sit.hip_z@4': ok(0.0, '+-0.01'), 'walk.foot_turn_after': ok(2.1, 'reported')}})
        for name in ('rig-sheet.png', 'mouth-sheet.png', 'face-front.png'):
            self.png(os.path.join(self.v, 'check', name))

    def read(self, name, k=1):
        with open(os.path.join(self.folder, f'v{k}', 'review', name), encoding='utf-8') as fh:
            return json.load(fh)

    def items(self, k=1):
        """{key: its files' names, or why there are none}"""
        got = self.read('index.json', k)['items']
        self.assertEqual([i['key'] for i in got], KEYS)                 # every item, in the same place, whatever is missing
        for i in got:
            self.assertEqual('missing' in i, not i['files'], i)
        return {i['key']: [f['file'] for f in i['files']] or i['missing'] for i in got}

    def outside(self):
        """Every file of the model but the open version's review/, with its sum"""
        return {k: s for k, s in model._files(self.folder)[0].items() if '/review/' not in k}


class TestSheet(Sheet):
    def test_whole_sheet(self):
        self.rigged()
        k, folder, _ = sheet.make(self.ID)
        self.assertEqual((k, folder), (1, os.path.join(self.v, 'review')))
        idx = self.read('index.json')
        self.assertEqual({x: idx[x] for x in ('schema', 'id', 'name', 'version', 'kind', 'style', 'stats')},
                         {'schema': 1, 'id': self.ID, 'name': 'Anna', 'version': 1, 'kind': 'character', 'style': {'id': 'cute', 'version': 1}, 'stats': 'stats.json'})
        self.assertEqual(self.items(), {'turntable': ['turntable.mp4'], 'stills': ['front.png', 'three-quarter.png', 'side.png', 'back.png'],
                                        'rig': ['rig-sheet.png'], 'mouth': ['mouth-sheet.png'], 'face': ['face-front.png'], 'talk': TALKS_LATER})
        self.assertEqual(idx['items'][0]['files'], [{'file': 'turntable.mp4', 'kind': 'video', 'label': 'turntable', **PLAYS, 'poster': 'front.png'}])
        self.assertEqual(idx['items'][2]['files'], [{'file': 'rig-sheet.png', 'kind': 'image', 'label': 'poses', 'w': 640, 'h': 360}])
        self.assertEqual(sorted(os.listdir(folder)), sorted(['index.json', 'stats.json'] + [f['file'] for i in idx['items'] for f in i['files']]))
        self.assertEqual(self.run_tool('hand-in', self.ID)[:2], (0, f'handed in: {self.ID} v1\n'))
        self.assertIn('review/turntable.mp4', self.meta()['rounds'][0]['sums'])

    def test_stats(self):
        self.rigged()
        sheet.make(self.ID)
        s = self.read('stats.json')
        self.assertEqual(s['polys'], {'triangles': 900, 'vertices': 460, 'face_triangles': 144, 'imported': 850, 'budget': 15000})
        self.assertEqual((s['rig']['path'], s['face'], s['materials'], s['provenance'], s['cost']),
                         ('A', {'mouth': 'texture', 'images': 2, 'blink': 'texture'}, DRAWN['materials'], self.BUILT, None))
        gates = {g['key']: g for g in s['gates']}
        self.assertEqual(list(gates), ['import', 'rig', 'face', 'scene'])
        self.assertEqual({k: g['result'] for k, g in gates.items()}, {'import': 'not_run', 'rig': 'not_run', 'face': 'not_run', 'scene': 'pass'})
        self.assertEqual(gates['rig']['measures'], [
            {'name': 'zero_weight', 'value': 0, 'limit': '<= 0', 'state': 'ok', 'note': 'worst at rest'},
            {'name': 'crack_max', 'value': 0.0004, 'limit': '<= 0.001', 'state': 'ok', 'note': 'worst knee.R'},
            {'name': 'joint_overlap', 'value': 0.01, 'limit': None, 'state': 'reported', 'note': 'worst elbow.L'}])
        self.assertEqual([(m['name'], m['value'], m['state']) for m in gates['face']['measures']], [
            ('mouth.gap_m', 0.004, 'ok'), ('mouth.uncovered_cells', 0, 'ok'), ('lids.gap_m', 0.005, 'ok'), ('lids.uncovered_cells', 0, 'ok')])
        self.assertEqual([m['state'] for m in gates['scene']['measures']], ['ok', 'reported'])

    def test_the_cost_is_the_benchs(self):
        self.rigged()
        code, out, err = self.run_tool('bench', self.ID, '--height', '1')
        self.assertEqual(code, 0, err)
        path = os.path.join(self.folder, 'bench', 'spend.md')
        with open(path, 'a', encoding='utf-8') as fh:
            fh.write('| 2026-12-24 | cast | fal.ai · Tripo | job-1 | 1 | $0.20 | $0.20 (€0.18) | C01 | model | yes |\n')
        sheet.make(self.ID)
        self.assertEqual(self.read('stats.json')['cost'], {'eur': 0.18, 'cap_eur': 10.0, 'from': 'bench/spend.md'})

    def test_not_rigged_yet(self):
        self.version(1)
        sheet.make(self.ID)
        self.assertEqual({k: v for k, v in self.items().items() if k not in ('turntable', 'stills')},
                         {'rig': 'not rigged yet', 'mouth': 'no face yet', 'face': 'no face yet', 'talk': TALKS_LATER})
        s = self.read('stats.json')
        self.assertEqual((s['rig'], s['face'], {g['result'] for g in s['gates']}), (None, None, {'not_run'}))

    def test_an_own_rig_and_a_prop(self):
        rig = {'kind': 'own', 'armature': 'C01-rig', 'root': 'hips', 'clips': {'idle': CLIP, 'sit': CLIP}}
        for name in ('clip-sheet.png', 'clip-idle.mp4', 'clip-sit.mp4', 'clip-gone.mp4'):
            self.png(os.path.join(self.v, 'check', name))
        self.assertEqual(sheet.rig_files({'rig': rig}, self.v)[0],
                         [('check/clip-sheet.png', 'clips'), ('check/clip-idle.mp4', 'idle'), ('check/clip-sit.mp4', 'sit')])
        self.check('clip-check.json', {'failed': ['walk.slide'], 'measures': {'walk.slide': ok(0.1, '<= 0.03', False)}})
        got = {g['key']: (g['title'], g['result']) for g in sheet.gates({'rig': rig, 'checks': dict(CHECKS, weights='fail', proportions='n/a')}, self.v)}
        self.assertEqual((got['rig'], got['scene']), (('Rig', 'n/a'), ('Clip check', 'fail')))
        prop = {'kind': 'prop', 'rig': None, 'face': None}
        self.assertEqual([p[3] for p in sheet.parts(prop, self.v)], ['a prop has no rig', 'a prop has no face', 'a prop has no face', 'a prop does not speak'])
        self.assertEqual([p[3] for p in sheet.parts({'rig': {'kind': 'auto_weights'}, 'face': {'mouth': 'none'}}, os.path.join(self.v, 'x'))],
                         ['rigged, not checked yet (figure_check.py --model makes the sheet)'] + ['no mouth: it does not speak'] * 3)
        self.assertIn('shape keys', sheet.face_files({'face': {'mouth': 'shape_keys'}}, self.v, 'face-front.png', '')[1])

    def test_states(self):
        """Past a limit it is held to is a fail; on path C the author's weights are a warning; a floor's worst is the least"""
        past = {'static': {}, 'joint_test': {'knee.L': {'joint_collapse': ok(0.28, 0.35, False)}, 'elbow.L': {'joint_collapse': ok(0.9, 0.35)}}}
        self.assertEqual([(m['value'], m['limit'], m['state']) for m in sheet.rig_measures(past)], [(0.28, '>= 0.35', 'fail')])
        self.assertEqual([m['state'] for m in sheet.rig_measures(dict(past, gated='no: the weights are the author\'s'))], ['warn'])
        self.assertEqual([m['state'] for m in sheet.scene_measures({'measures': {
            'a': ok(1, '<= 0', False), 'b': dict(ok(1, '<= 0', False), out_of_reach=0.1), 'c': dict(ok(1, 'reported (<= 0)'), past_limit=True),
            'd': ok(None, 'skipped')}})], ['fail', 'warn', 'warn', 'reported'])
        self.assertEqual([m['state'] for m in sheet.import_measures({'head_to_height': {'value': 0.4, 'band': [0.2, 0.3]}, 'arm_angle_deg': 30})], ['fail', 'fail'])


class TestReviewFolder(Sheet):
    def test_a_rerun_replaces_its_review_only(self):
        self.rigged()
        sheet.make(self.ID)
        self.write(os.path.join(self.v, 'review', 'old.png'), 'x')
        self.write(os.path.join(self.v, 'notes-v1.md'), 'asked')
        os.remove(os.path.join(self.v, 'check', 'face-front.png'))
        was = self.outside()
        sheet.make(self.ID)
        self.assertEqual(self.outside(), was)
        self.assertEqual(self.items()['face'], 'no picture of it yet (face.py makes it)')
        self.assertFalse({'old.png', 'face-front.png'} & set(os.listdir(os.path.join(self.v, 'review'))))

    def test_a_handed_in_version_is_never_written_to(self):
        self.rigged()
        sheet.make(self.ID)
        self.assertEqual(self.run_tool('hand-in', self.ID)[0], 0)
        was = model._files(self.folder)
        with self.assertRaisesRegex(model.ModelError, 'v1 is handed in already and waits for the owner\'s review'):
            sheet.make(self.ID)
        self.approve(1)
        with self.assertRaisesRegex(model.ModelError, 'v1 is handed in already and approved'):
            sheet.make(self.ID)
        self.assertEqual({k: v for k, v in model._files(self.folder)[0].items() if k != 'meta.json'}, {k: v for k, v in was[0].items() if k != 'meta.json'})
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)
        self.assertEqual(self.run_tool('next', self.ID, '--asked', 'a smaller hat')[0], 0)     # the next round's own sheet
        self.rigged(2)
        self.assertEqual(sheet.make(self.ID)[0], 2)
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)

    def test_handed_in_while_it_renders(self):
        self.rigged()
        turn = self.turn
        with mock.patch.object(sheet, 'turntable', lambda *a: (turn(*a), model.hand_in(self.folder))):
            with self.assertRaisesRegex(model.ModelError, 'v1 was handed in while its review sheet was being made; nothing written'):
                sheet.make(self.ID)
        self.assertFalse(os.path.exists(os.path.join(self.v, 'review')))
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)
        self.assertEqual([n for n in os.listdir(self.folder) if n.startswith('.')], [])

    def test_a_failed_run_leaves_the_old_sheet(self):
        self.rigged()
        sheet.make(self.ID)
        was = model._files(self.folder)
        with mock.patch.object(sheet, 'mp4_size', lambda path: dict(PLAYS, frames=3)), self.assertRaisesRegex(model.ModelError, 'plays 3 frames, not 144'):
            sheet.make(self.ID)
        rename = os.rename
        def fails(a, b):
            if b.endswith('/review') and '-old' not in a: raise OSError('disk full')
            rename(a, b)
        with mock.patch.object(model.os, 'rename', fails), self.assertRaisesRegex(model.ModelError, 'could not be written'):
            sheet.make(self.ID)
        self.assertEqual(model._files(self.folder), was)

    def test_refused(self):
        with self.assertRaisesRegex(model.ModelError, 'there is no v1/ yet'):
            sheet.make(self.ID)
        self.version(1, height=99)
        with self.assertRaisesRegex(model.ModelError, 'v1/model.json: height'):
            sheet.make(self.ID)
        self.rigged()
        os.symlink('/tmp', os.path.join(self.v, 'review'))
        with self.assertRaisesRegex(model.ModelError, 'v1/review: a symbolic link'):
            sheet.make(self.ID)
        with self.assertRaises(model.NoModel):
            sheet.make('nobody')

    def test_only_through_the_wrappers_beauty_lane(self):
        r = subprocess.run([sys.executable, os.path.join(HERE, 'review_sheet.py'), self.ID, '--beauty', 'draft'], capture_output=True, text=True, cwd=STUDIO)
        self.assertEqual((r.returncode, r.stdout), (1, ''))
        self.assertIn('REVIEW refused: a review sheet is rendered only through the slot wrapper\'s beauty lane', r.stderr)
        with mock.patch.object(sheet, 'bpy', object()), mock.patch.object(sheet.shutil, 'which', lambda t: t):
            for slot, good in (('0', False), ('fast-0', False), ('beauty-1', True)):
                with mock.patch.dict(os.environ, PREVIZ_SLOT=slot):
                    self.assertEqual(sheet.lane() is None, good, slot)


if __name__ == '__main__':
    unittest.main()
