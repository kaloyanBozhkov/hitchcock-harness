"""Tests of what comes next for a judged Blender take (judge_redo.py), on a tiny film of records alone: the one next step for each state,
each stop rule, the count of redos from the takes' own folders, what counts as a change, the kept script and the record, and that
neither this tool nor take.py can start a paid job. The redo itself, with a stand-in Blender, is in test_take.py.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_judge_redo.py [-v]
Nothing is rendered. The films lie under the studio's scratch.nosync/ and are removed after."""
import ast, contextlib, fcntl, hashlib, io, json, os, shutil, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import judge_redo as jr
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
FAULTS = jr.fault_list()[0]
FPS, FRAMES = 24, 48


class Redo(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.dir = tempfile.mkdtemp(prefix='judge-redo-', dir=SCRATCH); self.addCleanup(shutil.rmtree, self.dir, True); self.film = os.path.join(self.dir, 'the-film')
        p = mock.patch.dict(os.environ, HARNESS_DIR=os.path.join(self.dir, 'harness')); p.start(); self.addCleanup(p.stop)
        self.put('brief.md', '# The film\n\n- Aspect ratio: 9:16\n- Video: Blender, style cute\n'); shutil.copytree(os.path.join(STUDIO, 'styles', 'cute'), self.at('blender'))
        self.put('blender/cast.json', {'cast': {'ANNA': {'cid': 'C01', 'version': 1}}}); self.put('previz/film.json', {'cast': {}}); self.put('previz/scenes/S1.py', '# the scene\n'); self.put('locations/L01/a.png', 'a picture')
        for x in ('mouth-C01.json', 'dialogue.wav'): self.put(f'generations/S1/blender/S1-{x}', x)

    def at(self, rel): return os.path.join(self.film, rel)
    def put(self, rel, body):
        os.makedirs(os.path.dirname(self.at(rel)), exist_ok=True)
        with open(self.at(rel), 'w', encoding='utf-8') as fh: fh.write(body if isinstance(body, str) else json.dumps(body))
    def sha(self, rel, how='sha1', k=None):
        with open(self.at(rel), 'rb') as fh: return getattr(hashlib, how)(fh.read()).hexdigest()[:k]

    PLAN = dict(fps=FPS, frames=FRAMES, shot_plan=[dict(label='1', t0=0.0, t1=2.0)], lines=[dict(who='ANNA', text='Not again.', t=[0.5, 1.0])])
    def take(self, n, replaces=None, clip=True, **redo):
        """take n, rendered from the film as it is now, on another machine"""
        d = f'generations/S1/takes/take{n}/S1-take{n}'; mac = '/Users/someone/the-film/'; style = jr.styles.load(None, film=self.film)
        self.put(f'previz/S1/beauty/S1-beauty-{n}.json', dict(self.PLAN, built_from={mac + p: self.sha(p, 'sha256', 16) for p in ('previz/scenes/S1.py', 'previz/film.json')} | {'/Users/someone/tools/previz/kit/core.py': self.sha(os.path.join(STUDIO, 'tools', 'previz', 'kit', 'core.py'), 'sha256', 16)},
                 beauty=dict(cast={t: dict(c, rig='x') for t, c in jr.load(self.at('blender/cast.json'))['cast'].items()}, style=dict(id=style['id'], version=style['version']), background=dict(shots=[dict(picture='locations/L01/a.png', sha1=self.sha('locations/L01/a.png'))]))))
        self.put(d + '-run.json', dict(beauty=f'previz/S1/beauty/S1-beauty-{n}.mp4', previz='previz/S1/S1-previz-take-1.json', script=mac + 'previz/scenes/S1.py', landed='2026-12-25T10:00:00Z' if clip else None,
                 wav_sha1=self.sha('generations/S1/blender/S1-dialogue.wav'), cues_sha1={'generations/S1/blender/S1-mouth-C01.json': self.sha('generations/S1/blender/S1-mouth-C01.json')}))
        if clip: self.put(d + '-480p.mp4', f'clip {n}')
        if replaces: self.put(d + '-redo.json', dict(replaces=replaces, **redo))

    def report(self, n, r=None, grade=None, **bad):
        """the judge's report on take n: {fault: its grade}"""
        misses = [dict(id=k.replace('_', '-'), fault=k.replace('_', '-'), where='shot 1, 1 s', title=f'What {k} is.', fix=f'mend {k}', open=True, severity=g) for k, g in bad.items()]
        self.put(f'qc/take-S1-r{r or n}.json', dict(take=n, grade=grade or ('really bad' if 'really bad' in bad.values() else 'small things' if bad else 'fine'), misses=misses,
                 answers=[dict(fault=k, grade=bad.get(k.replace('-', '_'), 'fine'), frames=[5, 6] if k.replace('-', '_') in bad else []) for k in FAULTS]))

    def next(self):
        x = jr.take.film_and_scene(self.film, 'S1'); S = jr.step(*x); self.assertEqual(S, jr.step(*x)); return S       # (the same however often it is asked)
    def says(self, step, *words):
        S = self.next(); self.assertEqual(S['step'], step, S)
        for w in words: self.assertIn(w, S['why'])
        return S
    def ready(self, n): return jr.ready(*jr.take.film_and_scene(self.film, 'S1'), n)
    def start(self, change='another gesture'): return jr.start(*jr.take.film_and_scene(self.film, 'S1'), change)
    def bad(self): self.take(1); self.report(1, frozen='really bad')

    def test_the_step_for_each_state(self):
        os.makedirs(self.at('generations/S1'), exist_ok=True); self.says('nothing', 'no finished take')
        self.take(1); self.assertEqual(self.says('judge', 'nobody has looked')['take'], 1)
        for tries, step in ((1, 'judge'), (2, 'ask')): self.put('scratch.nosync/judge/S1-take1/pack.json', dict(tries=tries)); self.says(step)
        self.report(1); self.says('nothing', 'fine'); self.report(1, frozen='small'); self.says('nothing', 'small things')
        self.report(1, frozen='really bad', cut_off='small'); S = self.says('redo', 'What frozen is (shot 1, 1 s)'); self.assertEqual((S['part'], S['faults'], S['fix']), ('movement', ['frozen'], ['mend frozen']))
        self.take(2); self.says('judge'); self.report(1, 2, frozen='really bad'); self.assertEqual(self.says('judge')['take'], 2)              # a later look at an older take says nothing about this one
        self.take(3, clip=False); self.assertEqual(self.next()['take'], 2)

    def test_a_take_from_elsewhere_and_a_fault_that_was_dropped(self):
        self.bad(); run = 'generations/S1/takes/take1/S1-take1-run.json'; J = jr.load(self.at(run)); os.remove(self.at(run)); self.says('nothing', 'not rendered by take.py'); self.put(run, J)
        with mock.patch.object(jr, 'fault_list', lambda: ({k: v for k, v in FAULTS.items() if k != 'frozen'}, '', '')): self.says('nothing', 'no fault of the list any more')

    def test_one_part_at_a_time_the_one_others_depend_on_first(self):
        self.take(1); self.report(1, face_dark='really bad', jerky='really bad', frozen='really bad', cut_off='really bad'); S = self.says('redo'); self.assertEqual((S['part'], S['faults']), ('framing', ['cut-off']))
        self.report(1, face_dark='really bad', jerky='really bad', frozen='really bad'); S = self.next(); self.assertEqual((S['part'], sorted(S['faults'])), ('movement', ['frozen', 'jerky']))

    def test_what_goes_to_the_user(self):
        self.take(1)
        for k in ('broken_body', 'words_wrong', 'wrong_size'):                                                                                # the model's; may cost; holds for the whole film
            self.report(1, **{k: 'really bad', 'frozen': 'really bad'}); S = self.says('ask', 'no free new take', f'What {k} is'); self.assertNotIn('frozen', S['why'])
            with self.assertRaises(jr.Refused): self.start()
        R = jr.load(self.at('qc/take-S1-r1.json')); R.update(grade='small things', misses=[dict(R['misses'][0], was='really bad', unchecked=True)]); self.put('qc/take-S1-r1.json', R); self.says('ask', 'could not check')

    def test_two_redos_and_no_third(self):
        self.bad(); self.take(2, 1, change='a wave'); self.report(2, frozen='really bad'); S = self.says('redo'); self.assertEqual(S['tried'], ['take 2: a wave'])
        self.take(3, 2); self.report(3, frozen='really bad'); S = self.says('ask', '2 redos were made', 'take 1 and take 3'); self.assertEqual(S['tried'], ['take 2: a wave', 'take 3: what was changed is not on record'])      # (a record without its reason counts)
        with self.assertRaises(jr.Refused) as e: self.start()
        self.put('blender/S1/S1-redo.json', dict(replaces=3))
        with self.assertRaises(jr.Refused) as e: self.ready(3)
        self.assertIn('redo number 2 in a row already', str(e.exception))
        self.take(4); self.report(4, frozen='really bad'); self.says('redo')                                                                    # the user asked for take 4: the count starts again

    def stop(self, *words):
        """really bad, and not made again: neither asked for, started, nor let through by take.py"""
        self.says('nothing', 'really bad, but', *words)
        with self.assertRaises(jr.Refused): self.start()
        self.put('blender/S1/S1-redo.json', dict(replaces=1, change='x'))
        with self.assertRaises(jr.Refused) as e: self.ready(1)
        self.assertIn(words[0], str(e.exception)); os.remove(self.at('blender/S1/S1-redo.json'))

    def test_somebody_is_working_on_the_scene(self):
        self.bad()
        for rel, body, word in (('blender/cast.json', {'cast': {'ANNA': {'cid': 'C01', 'version': 2}}}, 'the cast (ANNA)'), ('locations/L01/a.png', 'another picture', 'the background picture (a.png)'), ('previz/film.json', {'cast': {'ANNA': {'height': 2}}}, "the film's numbers (film.json)")):
            with open(self.at(rel), encoding='utf-8') as fh: was = fh.read()
            self.put(rel, body); self.stop(word); self.put(rel, was); self.says('redo')
        S = jr.load(self.at('blender/style.json')); self.put('blender/style.json', dict(S, version=S['version'] + 1)); self.stop('the style (cute)'); self.put('blender/style.json', S)
        self.put('previz/scenes/S1.py', '# the user\'s change\n'); self.says('nothing', 'the scene script (S1.py)')
        with self.assertRaises(jr.Refused): self.start()

    def test_the_user_decided_on_the_take(self):
        self.bad(); src = 'assets/films/the-film/generations/S1/takes/take1/S1-take1-480p.mp4'
        for d, word in (('used', 'used'), ('later', 'kept for later'), ('rejected', 'turned down')): self.put('../harness/takes-decided.json', {'the-film': {src: {'d': d, 'at': 1}}}); self.stop(word)
        self.put('../harness/takes-decided.json', {'the-film': {src.replace('take1', 'take9'): {'d': 'used'}}, 'another': {src: {'d': 'used'}}}); self.says('redo')

    def test_the_users_hand_in_the_cut(self):
        self.bad(); clip = {'src': 'assets/films/the-film/generations/S1/takes/take1/S1-take1-480p.mp4', 'in': 0, 'out': 2.0, 'at': 4.0}
        def cut(pictures, sounds): self.put('cut/working.json', dict(tracks=[dict(kind='video', clips=pictures), dict(kind='audio', clips=sounds)]))
        cut([clip], [clip]); self.says('redo'); cut([dict(clip, at=9.0)], [dict(clip, at=9.0)]); self.says('redo')                           # (it moves with what stands before it)
        for p, s in (([dict(clip, out=1.5)], [clip]), ([dict(clip, **{'in': 0.5})], [clip]), ([dict(clip, out=1.0), dict(clip, **{'in': 1.0}, at=7.0)], [clip]), ([dict(clip, speed=1.2)], [clip]), ([dict(clip, at=5.0)], [clip])): cut(p, s); self.stop('trimmed, split or moved')
        cut([clip], [clip]); H = lambda **s: self.put('harness/cut-history.json', dict(steps=[dict(dict(by='user', at='2026-12-25T11:00:00Z', words='moved S1 to 00:00:12:04'), **s)]))
        H(); self.stop('moved S1'); H(by='restore', words='restored S1'); self.stop('restored S1')
        for s in (dict(by='alma'), dict(at='2026-12-25T09:00:00Z'), dict(words='moved S10 to 00:00:12:04'), dict(words='trimmed the end')): H(**s); self.says('redo')

    def test_leave_it(self):
        self.bad(); x = jr.take.film_and_scene(self.film, 'S1')
        with self.assertRaises(jr.Refused): jr.hold(*x, ' ')
        jr.hold(*x, 'I like it stiff'); self.stop('I like it stiff'); self.take(2, 1); self.report(2, frozen='really bad'); self.says('nothing', 'I like it stiff')      # (a redo that was under way)
        self.take(3); self.report(3, frozen='really bad'); self.says('redo')                                                                    # the user asked for a new one

    def test_a_render_is_running_and_a_newer_take(self):
        self.bad(); self.put('blender/S1/.take.lock', '')
        with open(self.at('blender/S1/.take.lock')) as fh: fcntl.flock(fh, fcntl.LOCK_EX); self.says('nothing', 'being rendered')
        self.says('redo'); self.start(); self.assertEqual(self.ready(1)['change'], 'another gesture'); self.take(2)
        with self.assertRaises(jr.Refused) as e: self.ready(1)
        self.assertIn('not the newest any more (take 2 is)', str(e.exception))
        with self.assertRaises(jr.Refused) as e: self.ready(7)
        self.assertIn('no take 7', str(e.exception))

    def test_start_keeps_the_script_and_goes_on_from_the_files(self):
        self.bad(); before = sorted(os.listdir(self.at('generations/S1/takes/take1')))
        with self.assertRaises(jr.Refused): self.ready(1)                                                                                       # not started
        with self.assertRaises(jr.Refused): self.start('  ')
        P, script, kept = self.start(); self.assertEqual((script, kept), (self.at('previz/scenes/S1.py'), self.at('generations/S1/takes/take1/S1-take1-scene.py')))
        with open(kept) as fh: self.assertEqual(fh.read(), '# the scene\n')
        self.assertEqual(sorted(os.listdir(self.at('generations/S1/takes/take1'))), sorted(before + ['S1-take1-scene.py']))
        self.assertEqual({k: P[k] for k in ('replaces', 'faults', 'part', 'change', 'asked_by', 'report')}, dict(replaces=1, faults=['frozen'], part='movement', change='another gesture', asked_by='judge', report='qc/take-S1-r1.json'))
        self.put('previz/scenes/S1.py', '# the scene, she waves\n'); S = self.says('redo', 'started: another gesture', '--redo-of 1'); self.assertTrue(S['started']); self.ready(1)      # her own change stops nothing
        with self.assertRaises(jr.Refused) as e: self.start('something else')
        self.assertIn('started already', str(e.exception))
        self.put('blender/cast.json', {'cast': {'ANNA': {'cid': 'C01', 'version': 2}}}); self.says('nothing', 'the cast (ANNA)')                 # the user's does
        with self.assertRaises(jr.Refused): self.ready(1)

    def test_the_same_change_twice_and_redos_that_fail(self):
        self.bad(); self.take(2, 1, change='Another gesture!'); self.report(2, frozen='really bad')
        with self.assertRaises(jr.Refused) as e: self.start('another gesture')
        self.assertIn('that is what was changed for take 2', str(e.exception)); self.start('a slower turn')
        for n in (3, 4): self.says('redo'); self.take(n, 2, clip=False); self.put(f'generations/S1/takes/take{n}/failed.txt', 'no room on the disk\n')
        self.says('ask', 'failed 2 times (no room on the disk)')

    def test_what_went_in(self):
        self.bad(); self.put('new.json', self.PLAN); went = lambda: jr.went_in(self.film, 'S1', 1, self.at('new.json'))
        with self.assertRaises(jr.Refused) as e: went()
        self.assertIn('nothing was changed since take 1', str(e.exception))
        for rel, body, word in (('previz/scenes/S1.py', '# other\n', 'script (S1.py)'), ('generations/S1/blender/S1-mouth-C01.json', 'other', 'cues (S1-mouth-C01.json)'), ('generations/S1/blender/S1-dialogue.wav', 'other', 'sound (S1-dialogue.wav)'), ('locations/L01/a.png', 'other', 'background (a.png)')):
            with open(self.at(rel), encoding='utf-8') as fh: was = fh.read()
            self.put(rel, body); self.assertEqual(went(), word); self.put(rel, was)
        T = jr.load(self.at('previz/S1/beauty/S1-beauty-1.json')); T['built_from']['/Users/someone/tools/previz/kit/core.py'] = 'older'; self.put('previz/S1/beauty/S1-beauty-1.json', T); self.assertEqual(went(), 'kit (core.py)')
        self.put('previz/scenes/S1.py', '# other\n')
        for more in (dict(frames=50), dict(shot_plan=[dict(label='1', t0=0.0, t1=1.0), dict(label='2', t0=1.0, t1=2.0)]), dict(lines=[]), dict(lines=[dict(who='ANNA', text='Never again.', t=[0.5, 1.0])])):
            self.put('new.json', dict(self.PLAN, **more))
            with self.assertRaises(jr.Refused) as e: went()
            self.assertIn('other shots, times or words', str(e.exception))

    def test_where_the_look_is_compared(self):
        self.PLAN = dict(self.PLAN, shot_plan=[dict(label='1', t0=0.0, t1=1.0), dict(label='2', t0=1.0, t1=2.0)]); self.take(1); self.report(1, frozen='really bad'); R = jr.load(self.at('qc/take-S1-r1.json')); asked = []
        def look(frames, d):
            next(a for a in R['answers'] if a['fault'] == 'frozen')['frames'] = frames; self.put('qc/take-S1-r1.json', R); asked.clear()
            with mock.patch.object(jr, 'difference', lambda old, new, frames=None: asked.append((os.path.basename(old), frames)) or d): return jr.look_shows_it(self.film, 'S1', 1, dict(faults=['frozen'], report='qc/take-S1-r1.json'), self.at('look.mp4'))
        self.assertIn('differs from take 1 by 40 of 255', look([10, 14], 40)); self.assertEqual(asked, [('S1-take1-480p.mp4', list(range(4, 21)))])
        look([2, 23, 30], 40); self.assertEqual(asked[0][1], list(range(1, 37))); look([], 40); self.assertIsNone(asked[0][1])            # shot 2 starts at frame 25; a fault with no frame: the whole take
        with self.assertRaises(jr.Refused) as e: look([10, 14], jr.SAME - 0.1)
        self.assertIn('17 from 4 to 20', str(e.exception)); self.assertIn('the change missed the fault', str(e.exception))

    def test_the_command(self):
        def run(*a):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): code = jr.main([*a, '--film', self.film])
            return code, out.getvalue(), err.getvalue()
        self.bad(); self.put('generations/S2/x', ''); code, out, _ = run('next'); self.assertEqual((code, [l[:12] for l in out.splitlines() if l[0] == 'S']), (0, ['S1: redo · t', 'S2: nothing ']))
        self.assertEqual([json.loads(l)['step'] for l in run('next', '--json')[1].splitlines()], ['redo', 'nothing']); self.assertEqual(run('next', '--id', 'x')[0], 2)
        self.assertIn('--redo-of 1', run('start', '--id', 'S1', '--change', 'a wave')[1]); self.assertEqual(run('start', '--id', 'S1', '--change', 'a wave')[0], 1); self.assertEqual(run('hold', '--id', 'S1', '--words', 'leave it')[0], 0)

    def test_no_way_to_a_paid_job(self):
        """what the two tools import and start, by name: records and free programs. A paid job would need another one here"""
        paid = {'generate', 'rig_meshy', 'rig_hyper3d', 'fal_tts', 'fal', 'requests', 'urllib', 'http', 'higgsfield'}; free = {'add_row', '_spend_table', 'NO_TABLE', 'FalError'}
        for name in ('judge_redo.py', 'take.py', 'judge_report.py', 'judge_pack.py'):
            with open(os.path.join(HERE, name), encoding='utf-8') as fh: tree = ast.parse(fh.read())
            brought = {a.name.split('.')[0] for x in ast.walk(tree) if isinstance(x, ast.Import) for a in x.names} | {(x.module or '').split('.')[0] for x in ast.walk(tree) if isinstance(x, ast.ImportFrom)}
            self.assertFalse(brought & paid, name); self.assertLessEqual({x.attr for x in ast.walk(tree) if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == 'fallib'}, free, name)
            started = {x.value.split('/')[-1] for x in ast.walk(tree) if isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.endswith('.py') and ' ' not in x.value and '-' not in x.value}
            self.assertLessEqual(started, {'dialogue.py', 'lipsync.py', 'blender_run.py', 'record_sent.py', 'verify_clip.py', 'land.py', '.py', 'judge_redo.py', 'judge_report.py', 'judge_pack.py', 'take.py'}, name)
        with open(os.path.join(HERE, 'judge_redo.py'), encoding='utf-8') as fh: self.assertNotIn('subprocess', fh.read())


if __name__ == '__main__': unittest.main()
