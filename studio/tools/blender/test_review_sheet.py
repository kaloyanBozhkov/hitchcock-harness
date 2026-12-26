"""Offline tests of the review sheet (#37): review_sheet.py's index and stats of a fixture version (a rigged one with its
face, one not rigged yet, an own rig, a prop), the gates' numbers and their states, and the rules of review/ (a re-run replaces it and
nothing else, a handed-in or changed version gets none, one writer at a time, a failed or killed run leaves the old sheet). No Blender: the turntable is a
stand-in, its files are headers. film(), the mp4 itself, is made for real with ffmpeg.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_review_sheet.py [-v]"""
import json, math, os, shutil, struct, subprocess, sys, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model, review_sheet as sheet
from kit import body as bodies
from test_model import STUDIO, Case, Library

PNG = b'\x89PNG\r\n\x1a\n' + struct.pack('>I4s', 13, b'IHDR') + struct.pack('>II', 640, 360)
PLAYS = {'w': 480, 'h': 480, 'fps': 24.0, 'frames': sheet.FRAMES, 'seconds': 6.0}
DRAWN = {'polys': {'triangles': 900, 'vertices': 460, 'face_triangles': 144}, 'materials': [{'name': 'Skin', 'textures': []}]}
FACE = {'mouth': 'texture', 'images': ['closed', 'open'], 'shapes': {c: 'closed' if c in 'AX' else 'open' for c in 'ABCDEFGHX'}, 'blink': 'texture'}
CHECKS = {'proportions': 'pass', 'weights': 'pass', 'mouth': 'pass'}
KEYS = ['turntable', 'stills', 'rig', 'mouth', 'moods', 'face', 'talk']
PROPORTIONS = bodies.load(os.path.join(STUDIO, 'tools', 'previz', 'fixtures', 'proportions', 'cute.json'), 1.0)
CLIP = {'action': 'Idle', 'loop': True}
TALKS_LATER = 'the talking test comes with lip-sync'
NO_MOODS = 'its face shows no feelings (face.py gives it them, or says why not)'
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
        """v<k> rigged on path A, with its face and every check file, its checks passed"""
        self.v = os.path.join(self.folder, f'v{k}')
        self.version(k, rig={'kind': 'rigid_parts'}, height=1.0, face=FACE, proportions=PROPORTIONS, checks=CHECKS)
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
            self.assertTrue(i['files'] or i['missing'], i)              # an empty one always says why
        return {i['key']: [f['file'] for f in i['files']] or i['missing'] for i in got}

    def outside(self):
        """Every file of the model but the open version's review/, with its sum"""
        return {k: s for k, s in model._files(self.folder)[0].items() if '/review/' not in k}


class TestSheet(Sheet):
    def test_whole_sheet(self):
        self.rigged()
        k, folder, *_ = sheet.make(self.ID)
        self.assertEqual((k, folder), (1, os.path.join(self.v, 'review')))
        idx = self.read('index.json')
        self.assertEqual({x: idx[x] for x in ('schema', 'id', 'name', 'version', 'kind', 'style', 'stats')},
                         {'schema': 1, 'id': self.ID, 'name': 'Anna', 'version': 1, 'kind': 'character', 'style': {'id': 'cute', 'version': 1}, 'stats': 'stats.json'})
        self.assertEqual(idx['gates'], {'import': 'pass', 'rig': 'pass', 'face': 'pass', 'scene': 'pass'})
        self.assertEqual(idx['made_from'], {n: model.file_sum(os.path.join(self.v, n)) for n in (f'{self.ID}-model-v1.blend', 'model.json')})
        self.assertEqual(self.items(), {'turntable': ['turntable.mp4'], 'stills': ['front.png', 'three-quarter.png', 'side.png', 'back.png'],
                                        'rig': ['rig-sheet.png'], 'mouth': ['mouth-sheet.png'], 'moods': NO_MOODS, 'face': ['face-front.png'], 'talk': TALKS_LATER})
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
                         {'rig': 'not rigged yet', 'mouth': 'no face yet', 'moods': 'no face yet', 'face': 'no face yet', 'talk': TALKS_LATER})
        s = self.read('stats.json')
        self.assertEqual((s['rig'], s['face'], {g['result'] for g in s['gates']}), (None, None, {'not_run'}))

    def test_what_it_feels(self):
        """a picture of each mood its face has, rest first, silent over talking, made in a film of the version alone, which is gone after; a look
        that makes none says why and leaves the rest of the sheet"""
        self.rigged(); rec = dict(model.load(os.path.join(self.v, 'model.json'))); mood = {'mouth': 'closed', 'open': 'open', 'eyes': 'open'}; rec['face'] = dict(FACE, moods={'sad': mood, 'happy': mood}); part = os.path.join(self.d, 'part'); os.makedirs(part); seen = {}; real = subprocess.run
        def run(cmd, **how):
            if 'look_check.py' not in ' '.join(cmd): return real(cmd, **how)
            film, arg = cmd[cmd.index('--film') + 1], lambda k: cmd[cmd.index(k) + 1]; seen.update(faces=arg('--faces'), cast=model.cast_list(film), rec=model.load(os.path.join(film, 'cast', 'C01-model', 'model', 'v1', 'model.json')), files=sorted(f for _, _, fs in os.walk(film) for f in fs))
            os.makedirs(os.path.join(film, 'previz', 'LOOK', 'beauty', 'check'))
            for f in seen['faces'].split(',')[:self.made]: real(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:s=96x54', '-frames:v', '1', os.path.join(film, 'previz', 'LOOK', 'beauty', 'check', f'mood-mood-{f}.png')], check=True)
            return subprocess.CompletedProcess(cmd, 1, 'previz kit: NOTE nothing\n', 'look_check: it has no head\nBlender quit\n')
        with mock.patch.object(sheet, 'bpy', mock.Mock(app=mock.Mock(binary_path='blender'))), mock.patch.object(subprocess, 'run', run), mock.patch.object(sys, 'stderr'):
            self.made = 6; self.assertIsNone(sheet.feelings(rec, self.v, part)); self.assertEqual(os.listdir(part) and sorted(os.listdir(part)), ['mood-happy.png', 'mood-rest.png', 'mood-sad.png'])
            self.assertEqual((seen['faces'], seen['cast'], seen['rec']['id'], seen['rec']['version']), ('rest,open,happy,happy-open,sad,sad-open', {'MODEL': {'cid': 'C01', 'version': 1}}, 'C01', 1)); self.assertTrue({'C01-model-v1.blend', 'rig.json', 'style.json', 'film.json', 'brief.md'} <= set(seen['files']))
            self.assertEqual([(f['label'], f['w'], f['h']) for f in sheet.mood_files(part)], [('at rest', 54, 108), ('happy', 54, 108), ('sad', 54, 108)])
            shutil.rmtree(part); os.makedirs(part); self.made = 3; self.assertEqual(sheet.feelings(rec, self.v, part), 'no picture of it happy, sad: look_check: it has no head'); self.assertEqual(os.listdir(part), ['mood-rest.png'])
        self.write(os.path.join(self.folder, 'bench', 'blender', 'style.json'), dict(model.styles.load('cute'), name='As it was')); self.assertEqual(sheet.style_of(rec, self.v)['name'], 'As it was'); self.assertEqual(sheet.style_of(dict(rec, style={'id': 'blocky'}), self.v)['id'], 'blocky')
        for r, why in (({'kind': 'prop'}, 'a prop has no face'), ({}, 'no face yet'), ({'face': {'mouth': 'none'}}, 'does not speak'), ({'face': FACE}, 'no feelings')): self.assertIn(why, sheet.feelings(r, self.v, part))

    def test_an_own_rig_and_a_prop(self):
        rig = {'kind': 'own', 'armature': 'C01-rig', 'root': 'hips', 'clips': {'idle': CLIP, 'sit': CLIP}}
        self.assertEqual(sheet.rig_files({'rig': rig}, self.v), ([], 'rigged, not checked yet (clip_check.py makes the sheet)'))
        for name in ('clip-sheet.png', 'clip-idle.mp4', 'clip-gone.mp4'):
            self.png(os.path.join(self.v, 'check', name))
        have = [('check/clip-sheet.png', 'clips, top to bottom: idle, sit'), ('check/clip-idle.mp4', 'idle')]
        self.assertEqual(sheet.rig_files({'rig': rig}, self.v), (have, 'not there: clip-sit.mp4 (clip_check.py makes them)'))
        self.png(os.path.join(self.v, 'check', 'clip-sit.mp4'))
        self.assertEqual(sheet.rig_files({'rig': rig}, self.v), (have + [('check/clip-sit.mp4', 'sit')], None))
        # the clip check's verdict is the record's weights, whatever an older file says
        self.check('clip-check.json', {'failed': [], 'measures': {'walk.slide': ok(0.01, '<= 0.03')}})
        for weights in ('pass', 'fail', 'not_run'):
            got = {g['key']: (g['title'], g['result']) for g in sheet.gates({'rig': rig, 'checks': dict(CHECKS, weights=weights, proportions='n/a')}, self.v)}
            self.assertEqual((got['rig'], got['scene']), (('Rig', 'n/a'), ('Clip check', weights)))
        prop = {'kind': 'prop', 'rig': None, 'face': None}
        self.assertEqual([p[3] for p in sheet.parts(prop, self.v)], ['a prop has no rig', 'a prop has no face', 'a prop has no face', 'a prop does not speak'])
        self.assertEqual([p[3] for p in sheet.parts({'rig': {'kind': 'auto_weights'}, 'face': {'mouth': 'none'}}, os.path.join(self.v, 'x'))],
                         ['rigged, not checked yet (figure_check.py --model makes the sheet)'] + ['no mouth: it does not speak'] * 3)
        self.assertIn('shape keys', sheet.face_files({'face': {'mouth': 'shape_keys'}}, self.v, 'face-front.png', '')[1])

    def test_a_failed_rig(self):
        """Path B and D keep no rig that fails: the sheet says so, not "not rigged yet" """
        self.check('rig.json', {'failed': ['knee.L joint_collapse 0.2 (limit >= 0.35)'], 'static': {}, 'joint_test': {}})
        rec = {'rig': None, 'checks': dict(CHECKS, weights='fail')}
        self.assertEqual(sheet.rig_files(rec, self.v), ([], 'the rig failed its checks: knee.L joint_collapse 0.2 (limit >= 0.35)'))
        self.assertEqual({g['key']: g['result'] for g in sheet.gates(rec, self.v)}['rig'], 'fail')

    def test_no_clean_pass_over_a_failure(self):
        """face.py drops lids that fail and leaves checks.mouth at pass: the gate is a warning, in the index too, and printed"""
        self.rigged()
        why = 'the closed lids are 9.0 mm from the face'
        self.check('face.json', {'failed': [why], 'uncovered': 0, 'checks': {'gap_m': ok(0.004, 0.006)}, 'blink': {'mode': 'none'}})
        with mock.patch.object(sheet, 'lane', lambda: None), mock.patch('builtins.print') as said:
            self.assertEqual(sheet.main([self.ID]), 0)
        self.assertEqual(self.read('index.json')['gates'], {'import': 'pass', 'rig': 'pass', 'face': 'warn', 'scene': 'pass'})
        self.assertEqual({g['key']: g['failed'] for g in self.read('stats.json')['gates']}['face'], [why])
        self.assertIn(f'REVIEW gate face: warn, {why}', [c.args[0] for c in said.call_args_list])

    def test_a_rigs_path(self):
        for rig, path in (({'kind': 'rigid_parts'}, 'A'), ({'kind': 'auto_weights', 'map': None}, 'B'), ({'kind': 'external', 'map': 'meshy'}, 'C'),
                          ({'kind': 'auto_weights', 'map': 'meshy'}, 'D'), ({'kind': 'own'}, None)):
            self.assertEqual(sheet.rig_path(rig), path, rig)

    def test_states(self):
        """Past a limit it is held to is a fail; on path C the author's weights are a warning; a floor's worst is the least"""
        past = {'static': {}, 'joint_test': {'knee.L': {'joint_collapse': ok(0.28, 0.35, False)}, 'elbow.L': {'joint_collapse': ok(0.9, 0.35)}}}
        self.assertEqual([(m['value'], m['limit'], m['state']) for m in sheet.rig_measures(past)], [(0.28, '>= 0.35', 'fail')])
        none = {'static': {'weak_bones': ok(None, 0, False)}, 'joint_test': {'knee.L': {'joint_collapse': ok(0.28, 0.35, False)},
                                                                              'elbow.L': {'joint_collapse': ok(None, 0.35, False)}}}
        self.assertEqual([(m['value'], m['state'], m['note']) for m in sheet.rig_measures(none)],      # not measured is the worst there is
                         [(None, 'fail', 'worst at rest'), (None, 'fail', 'worst elbow.L')])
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
        with mock.patch.object(sheet, 'turntable', lambda *a: (turn(*a), model.hand_in(self.folder, 'no time'))):
            with self.assertRaisesRegex(model.ModelError, 'v1 was handed in while its review sheet was being made; nothing written'):
                sheet.make(self.ID)
        self.assertFalse(os.path.exists(os.path.join(self.v, 'review')))
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)
        self.assertEqual([n for n in os.listdir(self.folder) if n.startswith('.')], [])

    def test_a_sheet_that_lands_during_hand_in(self):
        """hand-in holds the lock from the sums to the write: a sheet that would move in between is refused, and the locked
        version's sums are right"""
        self.rigged()
        sheet.make(self.ID)
        part, files, said = model.review_part(self.folder), model._files, []
        shutil.copytree(os.path.join(self.v, 'review'), part, dirs_exist_ok=True)
        self.write(os.path.join(part, 'late.png'), 'x')
        def then_a_sheet(top):
            got = files(top)
            with self.assertRaisesRegex(model.ModelError, 'meta.json is being written by another writer'):
                model.put_review(self.folder, 1, part)
            said.append(top)
            return got
        with mock.patch.object(model, '_files', then_a_sheet):
            self.assertEqual(model.hand_in(self.folder), 1)
        self.assertEqual(len(said), 1)
        with self.assertRaisesRegex(model.ModelError, 'v1 was handed in while its review sheet was being made'):
            model.put_review(self.folder, 1, part)
        self.assertEqual(self.run_tool('check', self.ID)[0], 0)

    def test_the_version_changed_while_it_rendered(self):
        self.rigged()
        for name in (f'{self.ID}-model-v1.blend', 'model.json'):
            def changes(*a):
                self.turn(*a)
                with open(os.path.join(self.v, name), 'a', encoding='utf-8') as fh:
                    fh.write('\n')
            with mock.patch.object(sheet, 'turntable', changes), self.assertRaisesRegex(model.ModelError, 'v1 changed while its review sheet was being made'):
                sheet.make(self.ID)
            self.assertFalse(os.path.exists(os.path.join(self.v, 'review')))
        sheet.make(self.ID)
        self.assertEqual(self.run_tool('hand-in', self.ID)[0], 0)

    def test_a_killed_run_gives_the_old_sheet_back(self):
        """killed between the two moves of put_review: the sheet it had set aside is back before the next run renders"""
        self.rigged()
        sheet.make(self.ID)
        gone = subprocess.Popen([sys.executable, '-c', ''])
        gone.wait()
        review = os.path.join(self.v, 'review')
        was = model._files(review)
        os.rename(review, os.path.join(self.folder, f'.review-v1.part-{gone.pid}'))
        with mock.patch.object(sheet, 'load', side_effect=OSError('no such .blend')), self.assertRaises(OSError):
            sheet.make(self.ID)
        self.assertEqual(model._files(review), was)
        self.assertEqual([n for n in os.listdir(self.folder) if n.startswith('.')], [])

    def test_a_failed_run_leaves_the_old_sheet(self):
        self.rigged()
        sheet.make(self.ID)
        was = model._files(self.folder)
        with mock.patch.object(sheet, 'mp4_size', lambda path: dict(PLAYS, frames=3)), self.assertRaisesRegex(model.ModelError, 'plays 3 frames, not 144'):
            sheet.make(self.ID)
        rename = os.rename
        def fails(a, b):
            if b.endswith('/review') and '.review.part' in a: raise OSError('disk full')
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
        os.remove(os.path.join(self.v, 'review'))
        away = os.path.join(self.d, 'elsewhere')
        os.rename(self.v, away)
        os.symlink(away, self.v)
        with self.assertRaisesRegex(model.ModelError, 'v1 is a symbolic link'):
            sheet.make(self.ID)
        with self.assertRaises(model.NoModel):
            sheet.make('nobody')

    def test_a_broken_check_file_is_refused(self):
        self.rigged()
        for data, why in (('{"failed": [], "measures": {"a": {"value": NaN, "limit": "x", "ok": true}}}', 'stats.json would hold a number that is not one'),
                          ({'failed': []}, "check/figure-check.json is not as its tool writes it .KeyError: 'measures'"), ('[1]', 'cannot be read')):
            self.check('figure-check.json', data)
            with mock.patch.object(sheet, 'lane', lambda: None), mock.patch('sys.stderr') as err:
                self.assertEqual(sheet.main([self.ID]), 1)
            self.assertRegex(''.join(c.args[0] for c in err.write.call_args_list), f'^REVIEW refused: .*{why}')
        self.assertFalse(os.path.exists(os.path.join(self.v, 'review')))

    def test_only_through_the_wrappers_beauty_lane(self):
        r = subprocess.run([sys.executable, os.path.join(HERE, 'review_sheet.py'), self.ID, '--beauty', 'draft'], capture_output=True, text=True, cwd=STUDIO)
        self.assertEqual((r.returncode, r.stdout), (1, ''))
        self.assertIn('REVIEW refused: a review sheet is rendered only through the slot wrapper\'s beauty lane', r.stderr)
        with mock.patch.object(sheet, 'bpy', object()), mock.patch.object(sheet.shutil, 'which', lambda t: t):
            for slot, good in (('0', False), ('fast-0', False), ('beauty-1', True)):
                with mock.patch.dict(os.environ, PREVIZ_SLOT=slot):
                    self.assertEqual(sheet.lane() is None, good, slot)


class TestLoad(unittest.TestCase):
    def test_the_model_stands_still_and_alone(self):
        """load(), on a stand-in for Blender: the shape keys' own clips are off, the armature is at rest, and a bone's
        drawn shape is no mesh of the model's"""
        def thing(kind, **more):
            o = mock.Mock(type=kind, **more)
            o.parent = None                                      # (Mock's own argument, when it is given above)
            return o
        widget, body = thing('MESH'), thing('MESH')
        arm = thing('ARMATURE', pose=mock.Mock(bones=[mock.Mock(custom_shape=widget), mock.Mock(custom_shape=None)]))
        bpy, kcast, file = mock.MagicMock(), mock.Mock(), mock.Mock(objects=[arm, body, widget])
        bpy.data.libraries.load.return_value.__enter__.return_value = (file, file)
        with mock.patch.object(sheet, 'bpy', bpy), mock.patch.object(sheet, 'kcast', kcast, create=True):
            spin, meshes = sheet.load('x.blend')
        self.assertEqual((meshes, arm.data.pose_position, body.parent, widget.parent), ([body], 'REST', spin, None))
        kcast.quiet_keys.assert_called_once_with([body])


class TestFilm(Case):
    """The turntable's files from its frames, with ffmpeg."""

    def test_the_stills_are_their_sides(self):
        for i in range(sheet.FRAMES):
            with open(os.path.join(self.d, sheet.frame(i)), 'w') as fh:
                fh.write(str(360 * i / sheet.FRAMES))                    # a frame that says how far it is turned
        sheet.stills(self.d, self.d)
        got = {}
        for name in ('front', 'three-quarter', 'side', 'back'):
            with open(os.path.join(self.d, f'{name}.png')) as fh:
                got[name] = float(fh.read())
        self.assertEqual(got, {'front': 0, 'three-quarter': 45, 'side': 90, 'back': 180})

    def test_the_mp4_plays_everywhere_and_scrubs(self):
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', f'testsrc=s=64x64:r={sheet.FPS}:d={sheet.TURN_S}', '-start_number', '0',
                        '-pix_fmt', 'rgba', os.path.join(self.d, 'f%04d.png')], check=True)
        sheet.film(self.d, self.d)
        path = os.path.join(self.d, 'turntable.mp4')
        self.assertEqual(sheet.mp4_size(path), {'w': 64, 'h': 64, 'fps': 24.0, 'frames': 144, 'seconds': 6.0})
        r = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name,pix_fmt,color_space,color_range:packet=flags',
                                       '-of', 'json', path], capture_output=True, text=True, check=True).stdout)
        self.assertEqual({k: r['streams'][0][k] for k in ('codec_name', 'pix_fmt', 'color_space', 'color_range')},
                         {'codec_name': 'h264', 'pix_fmt': 'yuv420p', 'color_space': 'bt709', 'color_range': 'tv'})
        self.assertGreaterEqual(sum('K' in p['flags'] for p in r['packets']), 12)      # a keyframe every half second
        shutil.rmtree(self.d)
        os.mkdir(self.d)
        with self.assertRaisesRegex(model.ModelError, 'refused: ffmpeg could not make turntable.mp4'):
            sheet.film(self.d, self.d)


if __name__ == '__main__':
    unittest.main()
