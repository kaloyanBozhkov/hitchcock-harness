"""Tests of what comes next for a judged Blender take (judge_redo.py), on a tiny film of records alone: the one next step for each state,
each stop rule, the count of redos from the takes' own folders, what counts as a change, the kept script and the record, and that
neither this tool nor take.py can start a paid job. The redo itself, with a stand-in Blender, is in test_take.py.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_judge_redo.py [-v]
Nothing is rendered; one test makes three small clips with ffmpeg. The films lie under the studio's scratch.nosync/ and are removed after."""
import ast, contextlib, fcntl, hashlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import judge_redo as jr
from test_judge_word import EARNED, agreed_on
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
FAULTS = jr.fault_list()[0]
FPS, FRAMES = 24, 48


class Redo(unittest.TestCase):
    ON = '- Judge redos: on · the-film · "yes, let it" · 2026-12-26'
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.dir = tempfile.mkdtemp(prefix='judge-redo-', dir=SCRATCH); self.addCleanup(shutil.rmtree, self.dir, True); self.film = os.path.join(self.dir, 'the-film')
        p = mock.patch.dict(os.environ, HARNESS_DIR=os.path.join(self.dir, 'harness')); p.start(); self.addCleanup(p.stop)
        self.put('brief.md', '# The film\n\n- Aspect ratio: 9:16\n- Video: Blender, style cute\n' + self.ON + '\n'); agreed_on(self.dir, *EARNED); shutil.copytree(os.path.join(STUDIO, 'styles', 'cute'), self.at('blender'))
        self.put('blender/cast.json', {'cast': {'ANNA': {'cid': 'C01', 'version': 1}}}); self.put('previz/film.json', {'cast': {}}); self.put('previz/scenes/S1.py', '# the scene\n'); self.put('locations/L01/a.png', 'a picture'); self.say('the line')
        for x in ('mouth-C01.json', 'dialogue.wav'): self.put(f'generations/S1/blender/S1-{x}', x)

    def at(self, rel): return os.path.join(self.film, rel)
    def put(self, rel, body):
        os.makedirs(os.path.dirname(self.at(rel)), exist_ok=True)
        with open(self.at(rel), 'w', encoding='utf-8') as fh: fh.write(body if isinstance(body, str) else json.dumps(body))
    def sha(self, rel, how='sha1', k=None):
        with open(self.at(rel), 'rb') as fh: return getattr(hashlib, how)(fh.read()).hexdigest()[:k]

    CLIP = 'generations/S1/takes/take%d/S1-take%d-480p.mp4'
    def say(self, sound):
        """the scene's one line, recorded so"""
        self.put('audio/lines.json', [dict(id='V01', character='C01', file='audio/lines/V01.wav')]); self.put('audio/lines/V01.wav', sound)
    PLAN = dict(fps=FPS, frames=FRAMES, shot_plan=[dict(label='1', t0=0.0, t1=2.0)], lines=[dict(who='ANNA', text='Not again.', t=[0.5, 1.0])])
    def take(self, n, replaces=None, clip=True, **redo):
        """take n, rendered from the film as it is now, on another machine"""
        d = f'generations/S1/takes/take{n}/S1-take{n}'; mac = '/Users/someone/the-film/'; style = jr.styles.load(None, film=self.film)
        self.put(f'previz/S1/beauty/S1-beauty-{n}.json', dict(self.PLAN, built_from={mac + p: self.sha(p, 'sha256', 16) for p in ('previz/scenes/S1.py', 'previz/film.json')} | {'/Users/someone/tools/previz/kit/core.py': self.sha(os.path.join(STUDIO, 'tools', 'previz', 'kit', 'core.py'), 'sha256', 16)},
                 beauty=dict(cast={t: dict(c, rig='x') for t, c in jr.load(self.at('blender/cast.json'))['cast'].items()}, style=dict(id=style['id'], version=style['version']), background=dict(shots=[dict(picture='locations/L01/a.png', sha1=self.sha('locations/L01/a.png'))]))))
        self.put(d + '-run.json', dict(beauty=f'previz/S1/beauty/S1-beauty-{n}.mp4', previz='previz/S1/S1-previz-take-1.json', script=mac + 'previz/scenes/S1.py', landed='2026-12-25T10:00:00Z' if clip else None, recordings={'V01': self.sha('audio/lines/V01.wav')},
                 wav_sha1=self.sha('generations/S1/blender/S1-dialogue.wav'), cues_sha1={'generations/S1/blender/S1-mouth-C01.json': self.sha('generations/S1/blender/S1-mouth-C01.json')}))
        if clip: self.put(d + '-480p.mp4', clip if isinstance(clip, str) else f'clip {n}')
        if replaces: self.put(d + '-redo.json', dict(replaces=replaces, **redo))

    def report(self, n, r=None, grade=None, look=2, who=(), **bad):
        """the judge's report on take n: {fault: its grade}, of both looks unless it says otherwise"""
        misses = [dict(id=k.replace('_', '-'), fault=k.replace('_', '-'), where='shot 1, 1 s', title=f'What {k} is.', fix=f'mend {k}', open=True, severity=g) for k, g in bad.items()]
        self.put(f'qc/take-S1-r{r or n}.json', dict(take=n, look=look, inputs=[dict(path=self.CLIP % (n, n), sha1=self.sha(self.CLIP % (n, n)))], grade=grade or ('really bad' if 'really bad' in bad.values() else 'small things' if bad else 'fine'), misses=misses,
                 answers=[dict(fault=k, grade=bad.get(k.replace('-', '_'), 'fine'), frames=[5, 6] if k.replace('-', '_') in bad else [], who=list(who)) for k in FAULTS]))

    def next(self):
        x = jr.take.film_and_scene(self.film, 'S1'); S = jr.step(*x); self.assertEqual(S, jr.step(*x)); return S       # (the same however often it is asked)
    def says(self, step, *words):
        S = self.next(); self.assertEqual(S['step'], step, S)
        for w in words: self.assertIn(w, S['why'])
        return S
    def ready(self, n): return jr.ready(*jr.take.film_and_scene(self.film, 'S1'), n)
    def refused(self, words, what, *a):
        with self.assertRaises(jr.Refused) as e: what(*a)
        self.assertIn(words, str(e.exception))
    def own_change(self, text): self.put('previz/scenes/S1.py', text); jr.own_change(*jr.take.film_and_scene(self.film, 'S1'))
    def start(self, change='another gesture'): return jr.start(*jr.take.film_and_scene(self.film, 'S1'), change)
    def bad(self): self.take(1); self.report(1, frozen='really bad')

    def test_the_step_for_each_state(self):
        os.makedirs(self.at('generations/S1'), exist_ok=True); self.says('nothing', 'no finished take')
        self.take(1); self.assertEqual(self.says('judge', 'nobody has looked')['take'], 1)
        for tries, step in ((1, 'judge'), (2, 'ask')): pack = 'scratch.nosync/judge/S1-take1/pack.json'; self.put(pack, dict(tries=tries, clip_sha1=self.sha(self.CLIP % (1, 1)))); self.says('nothing', 'being looked at'); t = os.stat(self.at(pack)).st_mtime - 16 * 60; os.utime(self.at(pack), (t, t)); self.says(step)      # (a judge may still be at it)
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

    def test_off_unless_the_user_said_so_and_the_judge_has_earned_it(self):
        self.bad(); self.says('redo'); brief = '# The film\n\n- Aspect ratio: 9:16\n- Video: Blender, style cute\n'; self.start()
        def off(*words):
            S = self.says('propose', 'What frozen is'); self.assertEqual((S['part'], S['fix']), ('movement', ['mend frozen'])); [self.assertIn(w, S['switch']) for w in words]
            self.refused('no redo now (propose)', self.start, 'x'); self.refused('makes no redo of S1 take 1 by itself', self.ready, 1)
        for more in ('', f'<!--\n{self.ON}\n', f'```\n{self.ON}\n```\n'): self.put('brief.md', brief + more); off("doesn't have the user's standing word")
        for more in ('- Judge redos: on', f'<!-- {self.ON} -->', '- Judge redos: off', '- Judge redos: on hold until I say', '- Judge redos: on? ask again', self.ON.replace('the-film', 'the-film copy'), self.ON.replace('26', '36'), self.ON.replace('yes, let it', ' '), self.ON + ' (for now)', '  ' + self.ON, self.ON + '\n- judge redos: OFF', self.ON + '\n\nNo judge-redos, please.'):
            self.put('brief.md', brief + more + '\n'); off('anything but the exact line means off')
        self.put('brief.md', brief + self.ON.replace('"yes, let it"', '“yes, let it”') + '\n'); self.assertEqual(self.ready(1)['replaces'], 1); agreed_on(self.dir, *EARNED[1:]); off('9 of 10 takes'); agreed_on(self.dir, *EARNED, 'false', 'false'); off('0 of 10')
        agreed_on(self.dir, *EARNED, 'missed', 'missed'); self.assertIn('ask the user once whether to go on', self.says('redo')['asks'] if not os.path.exists(self.at('blender/S1/S1-redo.json')) else jr.switch(self.film)[1])
        agreed_on(self.dir, *EARNED, 'false', 'false')
        with contextlib.redirect_stdout(io.StringIO()) as o: self.assertEqual(jr.main(['switch', '--film', self.film]), 0)
        self.assertIn('redos are off: the judge has not earned it yet', o.getvalue()); self.report(1); self.says('nothing', 'fine')

    def test_a_lost_word_switches_it_off(self):
        """a word file that is broken, one the list doesn't have, a line of the list that is cut short"""
        self.bad(); self.says('redo'); word = dict(user='disagreed', clip_sha1='x', faults=[], words=[dict(words='no')]); at = 'qc/word-S9-take1-x.json'
        for body, says in (('{"user": "dis', "can't be read"), (word, 'not in the list')): self.put(at, body); self.assertIn(says, self.says('propose')['switch']); self.refused("isn't whole", self.ready, 1)
        os.remove(self.at(at)); self.says('redo')
        with open(os.path.join(self.dir, 'harness', 'judge-words.jsonl'), 'a', encoding='utf-8') as fh: fh.write('{"film": "one"')
        self.assertIn('line 11 of the list', self.says('propose')['switch'])

    def test_the_users_word_stops_it(self):
        """they call the fault fine, on this take or on the one it was made from: not made again, also when a redo is started already"""
        self.bad(); self.start(); self.ready(1)
        def say(n, **faults): return jr.judge_word.put(self.film, 'S1', n, not faults, {k.replace('_', '-'): g for k, g in faults.items()}, 'leave it, I like it', FAULTS)
        say(1); self.says('redo'); say(1, frozen='fine'); self.says('nothing', 'the user calls frozen fine in take 1 ("leave it, I like it")'); self.refused('the user calls frozen fine', self.ready, 1)
        self.take(2, 1); self.report(2, frozen='really bad'); self.says('nothing', 'in take 1'); say(1, frozen='really bad'); self.says('redo'); say(2, frozen='small'); self.says('nothing', 'frozen small in take 2')
        self.take(3); self.report(3, frozen='really bad'); self.says('redo')                                                                    # (a take the user asked for starts again)

    def test_two_have_to_agree(self):
        """one look alone asks for a second; a number for the same fault on the judge's frames does as well, and nothing else"""
        self.take(1); self.report(1, look=1, jerky='really bad'); S = self.says('second look', 'no number confirms it: What jerky is'); self.refused('no redo now (second look)', self.start)
        N = lambda **more: self.put('generations/S1/takes/take1/S1-take1-numbers.json', dict(clip_sha1=self.sha(self.CLIP % (1, 1)), numbers=[dict(dict(name='hand_depth', who='ANNA', fault='hand-through-body', limit=0.02, ok=False, value=0.05, frames=[[8, 9]], values=[[0.05, 0.04]]), **more)]))
        self.report(1, look=1, hand_through_body='really bad', cut_off='really bad'); self.says('second look'); N(); S = self.says('redo'); self.assertEqual((S['faults'], S['confirmed']), (['hand-through-body'], {'hand-through-body': 'the number hand_depth of ANNA, 0.05 at frame 8 (limit 0.02)'}))      # (cut-off would come first, and nobody confirms it)
        self.start(); self.assertIn('hand_depth', self.ready(1)['confirmed']['hand-through-body']); os.remove(self.at('blender/S1/S1-redo.json'))
        for more in (dict(ok=True), dict(frames=[[30, 31]]), dict(fault=None, name='mouth_cues'), dict(fault='arm-twisted')): N(**more); self.says('second look')                # it holds; elsewhere; a fault of the tools; another fault
        for number, judge, step in (('BEN', ['ANNA'], 'second look'), ('BEN and ANNA', ['ANNA'], 'second look'), ('ANNA and BEN', ['ANNA'], 'redo'), ('OLD_MAN', ['OLD MAN'], 'redo'), ('BEN', ['ANNA', 'BEN'], 'redo')): N(who=number); self.report(1, look=1, who=judge, hand_through_body='really bad'); self.says(step)      # whose hand it is
        N(); J = jr.load(self.at('generations/S1/takes/take1/S1-take1-numbers.json')); self.report(1, look=1, hand_through_body='really bad'); self.says('redo'); self.put('generations/S1/takes/take1/S1-take1-numbers.json', dict(J, numbers=J['numbers'] + [dict(name='jump', who='BEN', fault='jerky', ok=True, value=0, limit=1, frames=[])])); self.says('second look')      # nobody named: only where one is alone
        N(); self.put('generations/S1/takes/take1/S1-take1-numbers.json', dict(jr.load(self.at('generations/S1/takes/take1/S1-take1-numbers.json')), clip_sha1='another')); self.says('second look')
        for tries, step in ((1, 'second look'), (2, 'ask')): pack = 'scratch.nosync/look/S1-take1/pack.json'; self.put(pack, dict(tries=tries, clip_sha1=self.sha(self.CLIP % (1, 1)))); self.says('nothing', 'a second time'); t = os.stat(self.at(pack)).st_mtime - 16 * 60; os.utime(self.at(pack), (t, t)); self.says(step)
        self.report(1, 2, look=2, jerky='really bad'); self.assertEqual(self.says('redo')['confirmed'], {'jerky': 'a second look'}); self.report(1, 2, look=2, jerky='small'); self.says('nothing', 'small things')

    def test_the_better_take_put_in_the_place_of_the_first(self):
        """take 2 in the cut where take 1 was is a swap; no take of the scene there is the user's hand"""
        self.bad(); self.take(2, 1, number=1); self.report(2, frozen='really bad'); words = 'S1 take 1 took the place of its planned shots (2.0 s)'; self.put('harness/cut-history.json', dict(at=1, steps=[dict(by='alma', at='2026-12-25T10:00:00Z', words=words)]))
        cut = lambda *n: self.put('cut/working.json', dict(tracks=[dict(kind='video', clips=[{'src': 'assets/films/the-film/' + self.CLIP % (x, x), 'in': 0, 'out': 2.0, 'at': 0.0} for x in n])])); cut(2); self.says('redo'); cut(); self.says('nothing', 'S1 take 1 was in the cut and was taken out of it')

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
        self.assertIn('2 redos were made', str(e.exception))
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
        for p, s in (([dict(clip, out=1.5)], [clip]), ([dict(clip, **{'in': 0.5})], [clip]), ([dict(clip, out=1.0), dict(clip, **{'in': 1.0}, at=7.0)], [clip]), ([dict(clip, speed=1.2)], [clip]), ([dict(clip, flip='h')], [clip]), ([dict(clip, at=5.0)], [clip])): cut(p, s); self.stop('trimmed, split, mirrored or moved')
        cut([clip], [clip]); H = lambda **s: self.put('harness/cut-history.json', dict(steps=[dict(dict(by='user', at='2026-12-25T11:00:00Z', words='moved S1 to 00:00:12:04'), **s)]))
        H(); self.stop('moved S1'); H(by='restore', words='restored S1'); self.stop('restored S1')
        for s in (dict(by='alma'), dict(at='2026-12-25T09:00:00Z'), dict(words='moved S10 to 00:00:12:04'), dict(words='trimmed the end')): H(**s); self.says('redo')

    def test_the_count_is_never_lost(self):
        """a clip deleted for room, a folder gone, a record gone: two stay two, and what was thrown away isn't made again by itself"""
        def three(): self.bad(); self.start(); self.take(2, 1, number=1); self.report(2, frozen='really bad'); self.start('b'); self.take(3, 2, number=2); self.report(3, frozen='really bad'); jr.came(self.film, 'S1', 3, dict(replaces=2)); self.says('ask', '2 redos were made')
        folder = lambda n: self.at(f'generations/S1/takes/take{n}'); clip = lambda n: os.path.join(folder(n), f'S1-take{n}-480p.mp4')
        for lose in (lambda: os.remove(clip(1)), lambda: os.remove(clip(3)), lambda: shutil.rmtree(folder(2)), lambda: (shutil.rmtree(folder(1)), shutil.rmtree(folder(2)))):
            three(); lose(); self.says('ask', '2 redos were made'); self.refused('2 redos were made', self.ready, 3); shutil.rmtree(self.at('generations/S1/takes')); os.remove(self.at('blender/S1/S1-redo.json')); shutil.rmtree(self.at('qc'))
        three(); shutil.rmtree(folder(3)); self.says('ask', 'take 3 was made from it, and is gone'); self.refused('take 3 was made from it', self.ready, 2)
        self.take(3, 2, number=2); run = os.path.join(folder(3), 'S1-take3-run.json'); jr.write(run, dict(jr.load(run), redo=dict(replaces=2, number=2))); os.remove(os.path.join(folder(3), 'S1-take3-redo.json')); self.says('ask', '2 redos were made')

    def test_a_number_given_again_is_another_take(self):
        """take 2 judged really bad, its folder deleted, a new take 2 the user asked for: neither the old report nor the old pictures are its own"""
        self.bad(); self.take(2); self.report(2, frozen='really bad'); self.put('scratch.nosync/judge/S1-take2/pack.json', dict(tries=2, clip_sha1=self.sha(self.CLIP % (2, 2)))); self.says('redo')
        shutil.rmtree(self.at('generations/S1/takes/take2')); self.take(2, clip='another clip'); self.assertEqual(self.says('judge', 'nobody has looked')['take'], 2); self.assertIsNone(jr.follows(*jr.take.film_and_scene(self.film, 'S1')))
        self.report(2, 3); self.says('nothing', 'fine')

    def test_a_deleted_clip_is_not_made_again(self):
        self.bad(); os.remove(self.at('generations/S1/takes/take1/S1-take1-480p.mp4')); self.stop('its clip was deleted'); shutil.rmtree(self.at('qc')); self.says('nothing', 'deleted before the judge')

    def test_a_take_nobody_called_a_redo(self):
        follows = lambda: (lambda R: R and (R['replaces'], R['number'], R['change']))(jr.follows(*jr.take.film_and_scene(self.film, 'S1')))
        self.assertIsNone(follows()); self.take(1); self.assertIsNone(follows()); self.report(1); self.assertIsNone(follows()); self.report(1, frozen='really bad'); self.assertEqual(follows(), (1, 1, ''))
        self.start('a wave'); self.assertEqual(follows(), (1, 1, 'a wave')); self.take(2, 1, number=1); self.assertEqual(follows(), (2, 2, '')); self.report(2); self.assertIsNone(follows())      # a redo that nobody has looked at, and one that is fine

    def test_two_changes_that_miss_the_fault(self):
        self.bad(); self.start('a wave'); self.own_change('# she waves\n')
        def look():
            self.put('look.mp4', 'a look')
            with mock.patch.object(jr, 'difference', lambda *a: 3.0): self.refused('the change missed the fault', jr.look_shows_it, self.film, 'S1', 1, self.ready(1), self.at('look.mp4'))
        look(); self.assertIn('a 480p look: a wave', self.says('redo', 'this misses the fault')['tried']); self.refused('start says what is tried instead', self.ready, 1); self.refused('that is what was changed for a 480p look', self.start, 'A wave!')
        P, _, kept = self.start('she turns'); self.assertEqual((P['change'], P['missed'], P['replaces']), ('she turns', ['a wave'], 1))                # the words go on with what is tried
        with open(kept) as fh: self.assertEqual(fh.read(), '# the scene\n')                                                                          # …and the kept script is still the take's
        look(); self.says('ask', '2 changes were tried', 'a wave; she turns'); self.refused('2 changes were tried', self.ready, 1); self.refused('no redo now', self.start, 'a third')

    def test_a_line_recorded_again(self):
        self.bad(); self.say('spoken again'); self.stop('a line was recorded again since it was rendered (V01)'); self.say('the line'); self.says('redo')
        run = 'generations/S1/takes/take1/S1-take1-run.json'; J = jr.load(self.at(run)); J.pop('recordings'); self.put(run, J); self.put('generations/S1/blender/S1-dialogue.json', dict(lines=[dict(id='V01', sha1=self.sha('audio/lines/V01.wav'))]))      # a take from before they were written down
        self.start(); self.put('generations/S1/blender/S1-dialogue.wav', 'mixed on another machine'); self.ready(1); self.say('spoken again'); self.refused('recorded again', self.ready, 1)

    def test_taken_out_of_the_cut(self):
        self.bad(); cut = lambda *clips: self.put('cut/working.json', dict(tracks=[dict(kind='video', clips=list(clips))])); words = 'S1 take 1 took the place of its planned shots (2.0 s)'
        cut(dict(plan='shot', scene='S1')); self.says('redo'); steps = [dict(by='alma', at='2026-12-25T10:00:00Z', words=words)]
        self.put('harness/cut-history.json', dict(at=0, steps=[dict(by='start', words='start')] + steps)); self.stop('S1 take 1 was in the cut and was taken out of it')               # undone: the pointer alone moved
        self.put('harness/cut-history.json', dict(at=1, steps=[dict(by='alma', words=words.replace('take 1', 'take 12')), dict(by='alma', words='S10 take 1')])); self.says('redo')
        self.put('cut/alma/a.json', dict(note=words)); self.put('cut/alma/a.answer.json', dict(taken=False)); self.says('redo'); self.put('cut/alma/a.answer.json', dict(taken=True)); self.stop('taken out of it')

    def test_the_user_goes_back_to_the_take_before(self):
        self.bad(); self.take(2, 1, number=1); self.report(2, frozen='really bad'); self.says('redo')
        self.put('../harness/takes-decided.json', {'the-film': {'assets/films/the-film/generations/S1/takes/take1/S1-take1-480p.mp4': {'d': 'used'}}}); self.says('nothing', 'the user decided on take 1')

    def test_how_much_two_clips_differ(self):
        """on the frames asked for, all of them, and nowhere else: a square that comes at frame 20"""
        clip = lambda name, *more: subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', ','.join(['color=c=navy:s=320x480:r=24', *more]), '-frames:v', '48', '-pix_fmt', 'yuv420p', self.at(name)], check=True)
        clip('a.mp4'); clip('b.mp4', "drawbox=x=100:y=100:w=60:h=60:color=white:t=fill:enable='gte(n,19)'"); d = lambda *a: jr.difference(self.at('a.mp4'), self.at('b.mp4'), *a)
        self.assertGreater(d(), 100); self.assertGreater(d([5, 30]), 100); self.assertGreater(d([20]), 100); self.assertLess(d(range(1, 20)), 3)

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
        self.ready(1); self.put('previz/scenes/S1.py', '# the scene, she waves\n'); self.refused("nobody said that this is the redo's own change", self.ready, 1)
        self.own_change('# the scene, she waves\n'); S = self.says('redo', 'started: another gesture', '--redo-of 1'); self.assertTrue(S['started']); self.ready(1)      # her own change stops nothing
        self.put('previz/scenes/S1.py', '# the user was here\n'); self.says('nothing', "the scene script (S1.py) was changed again after the redo's own change"); self.refused('was changed again', self.ready, 1); self.own_change('# the scene, she waves\n')
        with self.assertRaises(jr.Refused) as e: self.start('something else')
        self.assertIn('started already', str(e.exception))
        self.put('blender/cast.json', {'cast': {'ANNA': {'cid': 'C01', 'version': 2}}}); self.says('nothing', 'the cast (ANNA)')                 # the user's does
        with self.assertRaises(jr.Refused): self.ready(1)

    def test_the_same_change_twice_and_redos_that_fail(self):
        self.bad(); self.take(2, 1, change='Another gesture!'); self.report(2, frozen='really bad')
        with self.assertRaises(jr.Refused) as e: self.start('another gesture')
        self.assertIn('that is what was changed for take 2', str(e.exception)); self.start('a slower turn')
        for n in (3, 4): self.says('redo'); self.take(n, 2, clip=False); self.put(f'generations/S1/takes/take{n}/failed.txt', 'no room on the disk\n')
        self.says('ask', 'failed 2 times (no room on the disk)'); self.refused('failed 2 times', self.ready, 2)

    def test_what_went_in(self):
        self.bad(); self.put('new.json', self.PLAN); went = lambda: jr.went_in(self.film, 'S1', 1, self.at('new.json'))
        with self.assertRaises(jr.Refused) as e: went()
        self.assertIn('nothing was changed since take 1', str(e.exception))
        for rel, body, word in (('previz/scenes/S1.py', '# other\n', 'script (S1.py)'), ('generations/S1/blender/S1-mouth-C01.json', 'other', 'cues (S1-mouth-C01.json)'), ('locations/L01/a.png', 'other', 'background (a.png)')):
            with open(self.at(rel), encoding='utf-8') as fh: was = fh.read()
            self.put(rel, body); self.assertEqual(went(), word); self.put(rel, was)
        self.put('generations/S1/blender/S1-dialogue.wav', 'other'); self.refused('nothing was changed', went); self.put('generations/S1/blender/S1-dialogue.wav', 'dialogue.wav')      # a line the user recorded again is no change of a redo's
        T = jr.load(self.at('previz/S1/beauty/S1-beauty-1.json')); T['built_from']['/Users/someone/tools/previz/kit/core.py'] = 'older'; self.put('previz/S1/beauty/S1-beauty-1.json', T); self.assertEqual(went(), 'kit (core.py)')
        self.put('previz/scenes/S1.py', '# other\n')
        for more in (dict(frames=50), dict(shot_plan=[dict(label='1', t0=0.0, t1=1.0), dict(label='2', t0=1.0, t1=2.0)]), dict(lines=[]), dict(lines=[dict(who='ANNA', text='Never again.', t=[0.5, 1.0])])):
            self.put('new.json', dict(self.PLAN, **more))
            with self.assertRaises(jr.Refused) as e: went()
            self.assertIn('other shots, times or words', str(e.exception))

    def test_where_the_look_is_compared(self):
        self.PLAN = dict(self.PLAN, shot_plan=[dict(label='1', t0=0.0, t1=1.0), dict(label='2', t0=1.0, t1=2.0)]); self.take(1); self.report(1, frozen='really bad'); R = jr.load(self.at('qc/take-S1-r1.json')); asked = []; self.put('blender/S1/S1-redo.json', dict(replaces=1))
        def look(frames, d):
            next(a for a in R['answers'] if a['fault'] == 'frozen')['frames'] = frames; self.put('qc/take-S1-r1.json', R); asked.clear(); self.put('look.mp4', 'a look')
            with mock.patch.object(jr, 'difference', lambda old, new, frames=None: asked.append((os.path.basename(old), frames)) or d): return jr.look_shows_it(self.film, 'S1', 1, dict(faults=['frozen'], report='qc/take-S1-r1.json'), self.at('look.mp4'))
        self.assertIn('differs from take 1 by 40 of 255', look([10, 14], 40)); self.assertEqual(asked, [('S1-take1-480p.mp4', list(range(4, 21)))])
        look([2, 23, 30], 40); self.assertEqual(asked[0][1], list(range(1, 37))); look([], 40); self.assertIsNone(asked[0][1]); look([10], 10.1)            # shot 2 starts at frame 25; a fault with no frame: the whole take
        with self.assertRaises(jr.Refused) as e: look([10, 14], 9.9)
        self.assertIn('17 from 4 to 20', str(e.exception)); self.assertIn('the change missed the fault', str(e.exception))

    def test_what_a_redo_has_to_mend(self):
        """the number on the judge's frames; elsewhere it may stay as it was, and not get worse"""
        N = lambda *spans: dict(numbers=[dict(name='hand_depth', who='ANNA', fault='hand-through-body', limit=0.02, ok=False, value=1, frames=[[a, a + len(v) - 1] for a, v in spans], values=[v for _, v in spans])]); judge = range(2, 16)
        ask = lambda old, new, frames=judge: jr.not_mended(old, new, ['hand-through-body'], frames); old = N((8, [0.08, 0.08]), (30, [0.021] * 19))
        self.assertEqual(ask(old, N((30, [0.021] * 19))), []); self.assertEqual(ask(old, N((30, [0.022] * 19))), []); self.assertEqual(ask(old, None), [])
        self.assertEqual(ask(old, N((12, [0.03] * 20))), ['hand_depth of ANNA is 0.03 at frame 12 (limit 0.02)', 'hand_depth of ANNA is 0.03 at frame 16 (limit 0.02), and was better there'])
        self.assertEqual(ask(old, N((40, [0.07, 0.06]))), ['hand_depth of ANNA is 0.07 at frame 40 (limit 0.02), and was better there'])      # moved to another place
        self.assertEqual(len(ask(old, N((30, [0.021] * 19)), None)), 1); self.assertEqual(jr.not_mended(old, N((8, [0.08])), ['frozen'], judge), [])
        S = dict(numbers=[dict(name='nobody_moves', who='everybody', fault='frozen', limit=23, ok=False, value=40, frames=[[1, 40]], values=[40])]); self.assertEqual(jr.not_mended(S, S, ['frozen'], [20]), ['nobody_moves of everybody is 40 at frame 20 (limit 23)'])

    def test_the_command(self):
        def run(*a):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): code = jr.main([*a, '--film', self.film])
            return code, out.getvalue(), err.getvalue()
        self.bad(); self.put('generations/S2/x', ''); code, out, _ = run('next'); self.assertEqual((code, [l[:12] for l in out.splitlines() if l[0] == 'S']), (0, ['S1: redo · t', 'S2: nothing ']))
        self.assertEqual([json.loads(l)['step'] for l in run('next', '--json')[1].splitlines()], ['redo', 'nothing']); self.assertEqual(run('next', '--id', 'x')[0], 2)
        out = run('start', '--id', 'S1', '--change', 'a wave')[1]; self.assertIn('--redo-of 1', out); self.assertNotIn('goes on', out); self.assertEqual(run('start', '--id', 'S1', '--change', 'a wave')[0], 1); self.assertEqual(run('changed', '--id', 'S1')[0], 1)
        self.put('previz/scenes/S1.py', '# a wave\n'); self.assertIn('S1.py', run('changed', '--id', 'S1')[1]); self.assertEqual(run('hold', '--id', 'S1', '--words', 'leave it')[0], 0)

    def test_one_broken_scene_hides_no_other(self):
        self.bad()
        def lines():
            with contextlib.redirect_stdout(io.StringIO()) as o: self.assertEqual(jr.main(['next', '--film', self.film]), 0)
            return [l for l in o.getvalue().splitlines() if l[0] == 'S']
        for n in ('S2', 'S3'): shutil.copytree(self.at('generations/S1'), self.at(f'generations/{n}'))
        for n in ('S2', 'S3'):
            for root, _, files in os.walk(self.at(f'generations/{n}')):
                for f in files: os.rename(os.path.join(root, f), os.path.join(root, f.replace('S1-', n + '-')))
            R = jr.load(self.at('qc/take-S1-r1.json')); self.put(f'qc/take-{n}-r1.json', R)       # (its clip is a copy of S1's)
        run = 'generations/S2/takes/take1/S2-take1-run.json'; J = jr.load(self.at(run)); self.put(run, dict(J, beauty='previz/S2/beauty/S2-beauty-9.mp4')); got = lines()
        self.assertEqual([l[:9] for l in got], ['S1: redo ', 'S2: ask ·', 'S3: redo ']); self.assertIn('no record of its render', got[1])
        self.put('qc/take-S2-r1.json', {k: v for k, v in R.items() if k != 'answers'}); self.assertIn("S2: ask · the report qc/take-S2-r1.json can't be read", lines()[1]); self.put('qc/take-S2-r1.json', '{"gra'); self.assertIn("can't be read", lines()[1])
        self.put('qc/take-S2-r1.json', dict(R, misses=['x'])); self.assertIn("S2: ask · its records can't be read", lines()[1])

    def test_no_way_to_a_paid_job(self):
        """what the two tools import and start, by name: records and free programs. A paid job would need another one here"""
        paid = {'generate', 'rig_meshy', 'rig_hyper3d', 'fal_tts', 'fal', 'requests', 'urllib', 'http', 'higgsfield'}; free = {'add_row', '_spend_table', 'NO_TABLE', 'FalError'}
        for name in ('judge_redo.py', 'take.py', 'judge_report.py', 'judge_word.py', 'judge_pack.py', 'take_check.py', 'measures.py'):
            with open(os.path.join(HERE, name), encoding='utf-8') as fh: tree = ast.parse(fh.read())
            brought = {a.name.split('.')[0] for x in ast.walk(tree) if isinstance(x, ast.Import) for a in x.names} | {(x.module or '').split('.')[0] for x in ast.walk(tree) if isinstance(x, ast.ImportFrom)}
            self.assertFalse(brought & paid, name); self.assertLessEqual({x.attr for x in ast.walk(tree) if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == 'fallib'}, free, name)
            started = {x.value.split('/')[-1] for x in ast.walk(tree) if isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.endswith('.py') and ' ' not in x.value and '-' not in x.value}
            self.assertLessEqual(started, {'dialogue.py', 'lipsync.py', 'blender_run.py', 'record_sent.py', 'verify_clip.py', 'land.py', '.py', 'judge_redo.py', 'judge_report.py', 'judge_word.py', 'judge_pack.py', 'take.py', 'take_check.py'}, name)
        with open(os.path.join(HERE, 'judge_redo.py'), encoding='utf-8') as fh: self.assertNotIn('subprocess', fh.read())


if __name__ == '__main__': unittest.main()
