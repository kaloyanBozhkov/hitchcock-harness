"""Tests of the judge's report on a finished Blender take (judge_report.py), on a tiny film with a fault list of its own: what a
list may not lack, the user's entry in place of the app's, what is refused (an entry with no answer, evidence that isn't there,
a part that isn't the list's, really bad on one frame), the three grades, which look it is, a fault that is gone in the next
take, and the two reports the app's test reads (fixtures/judge-report/).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_judge_report.py [-v]
Standard library only. The films lie under the studio's scratch.nosync/ and are removed after."""
import contextlib, copy, hashlib, io, json, os, shutil, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import judge_report as jr
import filehash                          # (tools/lib, on the path by now)
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
FIXTURES = os.path.join(HERE, 'fixtures', 'judge-report')


def entry(k, name, redo='movement', bad='it is seen', small='it is a little', settled='picture'):
    said = {'Really bad when': bad, 'Small when': small, 'Settled by': settled, 'Redo': redo}
    return f'## {k} · {name}\n' + ''.join(f'- {l}: {said.get(l, "words")}\n' for l in jr.LINES) + '\n'


EMPTY_SHA1 = '75c07edf76b573f46e14fa17c84b97b9794d4710'
APP = '# Take faults\n\n' + entry('frozen', 'Nobody moves') + entry('cut-off', 'Something is cut off', 'framing; a word more') + entry('stand-in-left', 'A stand-in is left', 'set', 'always; one frame is enough', 'never') \
    + entry('words-wrong', 'A line is missing', 'talking', settled='number (the transcript)') + entry('broken-body', 'A broken body', 'the owner')


class Report(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.dir = tempfile.mkdtemp(prefix='judge-report-', dir=SCRATCH); self.addCleanup(shutil.rmtree, self.dir, True)
        self.film = os.path.join(self.dir, 'the-film'); self.lists(APP)
        for n in (1, 2, 3): self.take(n)

    def put(self, rel, body, root=None):
        p = os.path.join(root or self.film, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh: fh.write(body if isinstance(body, str) else json.dumps(body))

    def lists(self, app, own='', pack=True):
        self.put('take-faults.md', app, self.dir); self.put('take-faults-mine.md', f'# The user\'s own\n\nWhat it is.\n\n{jr.START}\n\n{own}', self.dir)
        for n in (1, 2, 3) if pack and os.path.isdir(self.film) else (): self.take(n)      # (their packs know the list)

    def redo(self, n, of): self.put(f'generations/S1/takes/take{n}/S1-take{n}-redo.json', dict(replaces=of))

    def take(self, n, **more):
        try: faults = jr.fault_list(self.dir)[1]
        except jr.Refused: faults = None
        self.put(f'generations/S1/takes/take{n}/S1-take{n}-480p.mp4', f'clip {n}'); here = f'scratch.nosync/judge/S1-take{n}'
        for x in ('move-1.jpg', 'full-0023.jpg'): self.put(f'{here}/{x}', 'a picture')
        strip = lambda *fs: [[f, 0, '1'] for f in fs]
        self.put(f'{here}/pack.json', dict(frames=96, clip_sha1=filehash.sha1(os.path.join(self.film, f'generations/S1/takes/take{n}/S1-take{n}-480p.mp4')),
                 pictures=[dict(file='overview-1.jpg', kind='overview', tiles=strip(1, 13, 25)), dict(file='move-1.jpg', kind='movement', tiles=strip(1, 7, 14, 20)), dict(file='full-0023.jpg', kind='full frame', tiles=strip(23))],
                 **dict(dict(fps=24, still=[], lines=[dict(id='V01')], off_screen=[], lacks=[], left_out=[], faults=faults, extra=[dict(file='extra-0040.jpg', frame=40)]), **more)))

    def answers(self, **faults):
        """the judge's file: every fault fine but these, each (grade, frames)"""
        A = [dict(fault=k, grade='fine', frames=[]) for k in ('frozen', 'cut-off', 'stand-in-left', 'words-wrong', 'broken-body')]; M = []
        for a in A:
            g = faults.get(a['fault'].replace('-', '_'))
            if g:
                a.update(grade=g[0], frames=g[1])
                M.append(dict(fault=a['fault'], where='shot 1, 0 to 1 s', title=f'What {a["fault"]} looks like.', risk='The viewer sees it.', finding='Frames 1 to 20 show it.', fix='Another gesture in shot 1.', evidence=[dict(path='full-0023.jpg' if 23 in g[1] else 'move-1.jpg', note='the frame')]))
        return dict(answers=A, misses=M, next='the take is looked at.')

    def judge(self, A, n=1):
        self.put(f'scratch.nosync/judge/S1-take{n}/answers.json', A); R, _, self.notes = jr.report(self.film, 'S1', n, self.dir); return R

    def refused(self, A, *reasons, n=1):
        before = os.listdir(os.path.join(self.film, 'qc')) if os.path.isdir(os.path.join(self.film, 'qc')) else None
        with self.assertRaises(jr.Refused) as e: self.judge(A, n)
        for r in reasons: self.assertIn(r, str(e.exception))
        self.assertEqual(before, os.listdir(os.path.join(self.film, 'qc')) if before is not None else None)

    def test_the_real_list_is_whole(self):
        faults, _, words = jr.fault_list(); self.assertIn('frozen', faults); self.assertTrue(words.startswith(f'{len(faults)} faults'))

    def test_what_a_list_may_not_lack(self):
        one = entry('new-fault', 'A new one')
        for own, reason in ((one.replace('- Small when: it is a little\n', ''), 'new-fault has no line "Small when"'), (one.replace('- From: words', '- From:'), 'new-fault has no line "From"'),
                            (one.replace('Redo: movement', 'Redo: hands'), 'new-fault: "hands" is no part a redo changes (set, placing, framing, movement, talking, look, the owner)'), (one + one, 'new-fault is there twice'),
                            (one.replace('new-fault · ', ''), '"A new one" is not "an-id · its name"'), (one.replace('## ', '##'), 'is not "an-id · its name"'),
                            (one.replace('## ', '# '), '"# new-fault · A new one" belongs to no entry'), (one + one.replace('## new-fault', '### other'), '"### other · A new one" belongs to no entry'),
                            (one.replace('## new-fault · A new one', '**new-fault · A new one**'), '"**new-fault · A new one**" belongs to no entry'), (one.replace('## ', ' ## '), '"## new-fault · A new one" belongs to no entry')):
            self.lists(APP, own)
            with self.assertRaises(jr.Refused) as e: jr.fault_list(self.dir)
            self.assertIn(reason, str(e.exception)); self.assertIn('take-faults-mine.md: ', str(e.exception))
        self.put('take-faults-mine.md', one, self.dir)                        # (its first lines are gone)
        with self.assertRaises(jr.Refused): jr.fault_list(self.dir)
        self.lists(APP, one + entry('frozen', 'My own frozen', 'look')); faults, _, words = jr.fault_list(self.dir)
        self.assertEqual((faults['frozen']['title'], faults['frozen']['part'], len(faults)), ('My own frozen', 'look', 6)); self.assertEqual(words, "6 faults, 2 of them the user's own (in place of the app's: frozen)")

    def test_a_new_entry_is_asked_for_and_a_switched_off_one_never_counts(self):
        sums = self.judge(self.answers())['faults']; self.lists(APP, entry('new-fault', 'A new one')); self.refused(self.answers(), 'new-fault: no answer')
        A = self.answers(); A['answers'].append(dict(fault='new-fault', grade='fine', frames=[])); R = self.judge(A)
        self.assertEqual(R['answers'][-1], dict(fault='new-fault', name='A new one', grade='fine', frames=[])); self.assertNotEqual(R['faults'], sums)
        self.lists(APP, entry('frozen', 'Nobody moves', bad='never', small='never')); self.refused(self.answers(frozen=('really bad', [1, 7])), 'frozen: the list says it is never really bad'); self.refused(self.answers(frozen=('small', [1])), 'never a small thing')

    def test_what_is_refused(self):
        good = self.answers(frozen=('really bad', [1, 7]))
        def but(change): A = copy.deepcopy(good); change(A); return A
        self.refused(but(lambda A: A['answers'].pop(1)), 'cut-off: no answer')
        self.refused(but(lambda A: A['answers'].append(dict(fault='ghost', grade='fine'))), '"ghost" is no fault of the list')
        self.refused(but(lambda A: A['answers'][1].update(grade='bad')), 'the grade "bad" is none of')
        self.refused(but(lambda A: A['answers'][1].update(grade='not checked')), 'cut-off: not checked needs a "reason"')
        self.refused(but(lambda A: A['answers'][0].update(frames=[1, 97])), 'the take has frames 1 to 96')
        self.refused(but(lambda A: A['answers'][0].update(frames=[1, 13])), 'really bad needs two neighbouring frames')       # (neighbours on the overview alone)
        self.refused(but(lambda A: A['misses'][0]['evidence'][0].update(path='move-9.jpg')), 'move-9.jpg: no picture of this pack')
        self.refused(but(lambda A: A['misses'][0].update(part='look')), 'the part "look" is not the list\'s (movement)')
        self.refused(but(lambda A: A.update(next='Next: ' + 'x' * 161)), 'one sentence of 160 at most'); self.judge(but(lambda A: A.update(next='Next: ' + 'x' * 160)))
        self.refused(but(lambda A: A['misses'][0].update(fix=' ')), 'nothing under fix'); self.refused(but(lambda A: A['misses'].clear()), 'frozen: really bad, and no miss tells it')
        self.refused(but(lambda A: A['misses'][0].update(fault='cut-off')), 'its answer is "fine"', 'frozen: really bad, and no miss tells it')     # every reason at once
        self.put('generations/S1/takes/take1/S1-take1-480p.mp4', 'another clip'); self.refused(good, 'run judge_pack.py again')
        for n, code in ((9, 2), (2, 1)):
            with self.assertRaises(jr.Refused) as e: jr.report(self.film, 'S1', n, self.dir)
            self.assertEqual(e.exception.code, code)

    def test_rows_that_are_no_answers(self):
        A = self.answers(); del A['misses']; self.assertEqual(self.judge(A)['grade'], 'fine')       # a judge that found nothing may leave them out
        self.assertEqual(self.judge(dict(self.answers(), misses=None))['grade'], 'fine')
        A = self.answers(); A['answers'] += ['frozen', dict(fault=['frozen'], grade='fine')]; self.refused(A, 'answers, row 6: not an object', 'answers, row 7: not an object')
        self.refused(dict(self.answers(), misses=['x']), 'misses, row 1: not an object'); self.refused(dict(self.answers(), answers='all fine'), '"answers" is no list', 'frozen: no answer'); self.refused([], 'answers.json is not')
        A = self.answers(); A['answers'][0]['grade'] = ['fine']; self.refused(A, "the grade \"['fine']\" is none of")
        A = self.answers(); A['answers'].append(dict(fault='frozen', grade='small', frames=[1])); self.refused(A, 'frozen: answered twice')
        self.refused(self.answers(frozen=('small', [])), 'frozen: small, and no frame that shows it')

    def skip(self, *faults, reason='not in the picture', n=1, note='no foot in frame', **pack):
        A = self.answers()
        for a in A['answers']:
            if a['fault'] in faults: a.update(grade='not checked', reason=reason, note=note)
        self.take(n, **pack); return A

    def test_not_checked_only_where_there_is_nothing_to_check(self):
        self.lists(APP + ''.join(entry(k, k) for k in ('feet-slide-or-float', 'wrong-size')) + entry('mouth-off-the-words', 'The mouth', 'talking'), entry('no-thumb', 'No thumb')); skip, extra = self.skip, [dict(fault=k, grade='fine') for k in ('feet-slide-or-float', 'wrong-size', 'mouth-off-the-words', 'no-thumb')]
        def ask(*faults, **more):
            base = self.answers; self.answers = lambda **f: dict(base(**f), answers=base(**f)['answers'] + [dict(x) for x in extra])
            try: return self.skip(*faults, **more)
            finally: del self.answers
        for k in ('feet-slide-or-float', 'wrong-size', 'no-thumb'): self.assertEqual(self.judge(ask(k))['grade'], 'fine')                 # (the last is the user's own)
        for k in ('frozen', 'broken-body', 'cut-off', 'mouth-off-the-words', 'words-wrong'): self.refused(ask(k, note='could not tell'), f'{k}: this can always be looked for')
        self.assertEqual(self.judge(ask('mouth-off-the-words', 'words-wrong', lines=[]))['grade'], 'fine')                                 # nobody speaks
        self.refused(ask('mouth-off-the-words', lines=[], lacks=['who speaks when']), 'always be looked for')                              # …which isn't known here
        self.assertEqual(self.judge(ask('mouth-off-the-words', off_screen=['ANNA speaks out of the picture'], ))['grade'], 'fine'); self.refused(ask('words-wrong', off_screen=['ANNA speaks out of the picture']), 'always be looked for')
        self.refused(ask('broken-body', reason='no time'), 'not checked needs a "reason" (missing or not in the picture)')
        self.refused(ask('broken-body', reason='missing', lacks=['transcript']), 'broken-body: the pack lacks nothing this one needs')      # (a body needs no words)
        for lack, k, good in (('mouth cues', 'mouth-off-the-words', False), ('transcript', 'mouth-off-the-words', False), ('mouth strips', 'mouth-off-the-words', True), ('who speaks when', 'mouth-off-the-words', True), ('transcript', 'words-wrong', True), ('mouth cues', 'words-wrong', False)):
            A = ask(k, reason='missing', lacks=[lack])
            if good: self.assertEqual(self.judge(A)['grade'], 'fine')
            else: self.refused(A, f'{k}: the pack lacks nothing')
        self.assertEqual(self.judge(ask('broken-body', reason='missing', left_out=['shot 9: a movement strip']))['grade'], 'fine')
        self.refused(ask('frozen', 'cut-off', 'broken-body', 'no-thumb', reason='missing', left_out=['shot 9: a movement strip']), '4 of 9 skipped')
        self.lists(APP, ''.join(entry(k, k) for k in ('no-thumb', 'no-toe', 'no-nose'))); A = self.skip('no-thumb'); A['answers'] += [dict(fault=k, grade='not checked', reason='not in the picture', note='no hand') for k in ('no-thumb', 'no-toe', 'no-nose')]; self.refused(A, '3 of 8 skipped')      # (the user's own count)

    def test_a_silent_close_shot_of_one_character(self):
        with open(os.path.join(STUDIO, 'take-faults.md'), encoding='utf-8') as fh: self.lists(fh.read())
        self.take(1, lines=[]); absent = jr.ABSENT + jr.SPOKEN; faults = jr.fault_list(self.dir)[0]; self.assertTrue(set(absent) <= set(faults)); self.assertGreater(len(absent), len(faults) / 3)
        A = dict(answers=[dict(fault=k, grade='not checked', reason='not in the picture', note='one silent face') if k in absent else dict(fault=k, grade='fine') for k in faults], next='nothing to change.')
        self.assertEqual(self.judge(A)['grade'], 'fine')

    def test_fine_against_the_measured_stillness(self):
        def still(a, b): self.take(1, still=[dict(first=a, last=b, still=[a, b], moved={})])
        still(12, 46); self.refused(self.answers(), 'frozen: nobody moves in frames 12 to 46, 35 of them'); self.assertEqual(self.judge(self.answers(frozen=('small', [14])))['grade'], 'small things')
        A = self.answers(); A['answers'][0]['note'] = 'He is a photo: the scene asks for it.'; self.assertEqual(self.judge(A)['grade'], 'fine')
        for a, b in ((12, 34), (73, 96)): still(a, b); self.assertEqual(self.judge(self.answers())['grade'], 'fine')                     # too short; the last second alone
        still(72, 96); self.refused(self.answers(), 'frozen: nobody moves')
        self.lists(APP, entry('frozen', 'My own frozen')); still(12, 46); self.assertEqual(self.judge(self.answers())['grade'], 'fine')       # the user's own words win
        self.take(1, still=[dict(first=12, last=46)]); self.assertEqual(self.judge(self.answers())['grade'], 'fine')                          # not measured

    def test_a_redo_whose_own_fault_nobody_checked(self):
        self.lists(APP + entry('feet-slide-or-float', 'Feet')); feet = lambda g, fs: dict(fault='feet-slide-or-float', grade=g, frames=fs)
        A = self.answers(frozen=('small', [1])); A['answers'].append(feet('really bad', [1, 7])); A['misses'].append(dict(A['misses'][0], fault='feet-slide-or-float', title='His feet slide.')); self.judge(A)
        self.redo(2, 1); B = self.answers(); B['answers'].append(dict(feet('not checked', []), reason='not in the picture', note='no foot in frame')); R = self.judge(B, 2)
        self.assertEqual((R['grade'], R['score']), ('small things', 8.5)); out = jr.said(R, 'x'); self.assertEqual(out[1:3], ['findings.md: Verdict: usable: not checked this time: His feet slide', 'S1-findings.json: "verdict": "watch"'])
        self.redo(3, 2); self.assertEqual(self.judge(B, 3)['grade'], 'small things')                                                      # and not after another look either
        B['answers'][-1] = feet('fine', []); self.assertEqual(self.judge(B, 3)['grade'], 'fine')

    def test_the_evidence_is_this_packs(self):
        def shows(*files, **faults):
            A = self.answers(**faults); A['misses'][0]['evidence'] = [dict(path=p, note='') for p in files]; return A
        bad = dict(frozen=('really bad', [1, 7]))
        for p in ('pack.json', '../../../generations/S1/takes/take1/S1-take1-480p.mp4', '../S1-take2/move-1.jpg', 'full-0099.jpg'): self.refused(shows(p, **bad), f'{p}: no picture of this pack')
        self.refused(shows('full-0023.jpg', **bad), 'none of its pictures shows a frame its answer names (1, 7)'); self.refused(shows(**bad), 'no evidence')
        self.assertEqual(self.judge(shows('extra-0040.jpg', cut_off=('small', [40])))['misses'][0]['evidence'], [dict(path='scratch.nosync/judge/S1-take1/extra-0040.jpg', note='')])
        self.assertEqual(self.judge(shows(words_wrong=('really bad', [])))['grade'], 'really bad')                 # a word nobody says has no picture

    def test_the_answers_are_handed_in_once_and_for_this_list(self):
        self.judge(self.answers()); here = os.path.join(self.film, 'scratch.nosync/judge/S1-take1')
        self.assertTrue(os.path.isfile(os.path.join(here, 'answers-r1.json')))
        with self.assertRaises(jr.Refused) as e: jr.report(self.film, 'S1', 1, self.dir)
        self.assertIn('answers.json is missing', str(e.exception)); self.assertEqual(os.listdir(os.path.join(self.film, 'qc')), ['take-S1-r1.json'])
        self.lists(APP.replace('it is seen', 'it is seen well'), pack=False); self.refused(self.answers(), 'the fault list was changed since the pack was made')

    def test_neighbours(self):
        pack = dict(pictures=[dict(kind='speaks', tiles=[[29], [30], [80], [81]]), dict(kind='movement', tiles=[[100], [120]]), dict(kind='overview', tiles=[[1], [13]])])
        for frames, want in (([30, 31], True), ([29, 30], True), ([30, 80], False), ([100, 120], True), ([1, 13], False), ([30, 100], False), ([30], False)): self.assertEqual(jr.neighbours(frames, pack), want, frames)

    def test_the_three_grades(self):
        for faults, want in (({}, ('fine', 9.5)), (dict(cut_off=('small', [23])), ('small things', 9.4)), (dict(cut_off=('small', [23]), broken_body=('small', [20])), ('small things', 9.3)),
                             (dict(cut_off=('small', [23]), frozen=('really bad', [7, 14])), ('really bad', 4.0)), (dict(stand_in_left=('really bad', [23])), ('really bad', 4.0)), (dict(words_wrong=('really bad', [])), ('really bad', 4.0))):
            R = self.judge(self.answers(**faults)); self.assertEqual((R['grade'], R['score']), want); self.assertTrue(R['next'].startswith('Next: '))
        self.assertEqual([x for x in sorted(os.listdir(os.path.join(self.film, 'qc')))], [f'take-S1-r{i}.json' for i in range(1, 7)])
        os.remove(os.path.join(self.film, 'qc/take-S1-r3.json'))                                              # a new number, also with a gap
        R = self.judge(self.answers(cut_off=('small', [23]), frozen=('really bad', [7, 14]))); self.assertEqual([m['id'] for m in R['misses'] if m['open']], ['frozen', 'cut-off']); self.assertEqual(R['round'], 7)     # the worst first
        self.assertEqual(jr.graded([dict(grade='small')] * 14), ('small', 8.5))

    def test_the_looks_and_a_fault_that_is_gone(self):
        def same(R, name):
            R = json.loads(json.dumps(R)); R['at'] = 'now'
            if os.environ.get('WRITE_FIXTURES'): self.put(name, json.dumps(R, indent=1, ensure_ascii=False) + '\n', FIXTURES)
            with open(os.path.join(FIXTURES, name), encoding='utf-8') as fh: self.assertEqual(R, json.load(fh), f'{name}: run with WRITE_FIXTURES=1 when the report\'s shape changed on purpose')
        first = self.judge(self.answers(frozen=('really bad', [1, 7]), cut_off=('small', [23]))); same(first, 'take-S1-r1.json')
        self.redo(2, 1); second = self.judge(self.answers(cut_off=('small', [23])), 2); same(second, 'take-S1-r2.json')
        self.assertEqual((first['redo'], second['redo'], second['label']), (0, 1, 'S1 take 2'))
        gone = next(m for m in second['misses'] if m['id'] == 'frozen'); self.assertEqual((gone['open'], gone['fixedIn']), (False, 'S1 take 2'))
        self.redo(3, 2); A = self.skip('cut-off', reason='missing', note='shot 2', n=3, left_out=['shot 2: a movement strip']); third = self.judge(A, 3)
        left = next(m for m in third['misses'] if m['id'] == 'cut-off'); self.assertEqual((third['redo'], third['grade'], left['open'], left['unchecked'], 'severity' in left), (2, 'fine', True, True, False))      # nobody looked: shown, not graded
        self.take(4); fourth = self.judge(self.answers(frozen=('really bad', [1, 7])), 4); self.assertEqual((fourth['redo'], fourth['round'], [m['id'] for m in fourth['misses']]), (0, 4, ['frozen']))      # the user asked for it: look 1, and nobody's faults but its own

    def test_a_take_is_never_bad_for_another_takes_fault(self):
        self.judge(self.answers(frozen=('really bad', [1, 7]))); A = self.skip('frozen', reason='missing', note='shot 1', n=2, left_out=['shot 1: a movement strip']); R = self.judge(A, 2)
        self.assertEqual((R['grade'], R['score'], R['misses']), ('fine', 9.5, []))
        self.judge(self.answers(frozen=('really bad', [1, 7])), 3); R = self.judge(self.answers(), 1)            # an older one again: its own fault is gone, take 3's isn't its business
        self.assertEqual([m['fixedIn'] for m in R['misses']], ['S1 take 1, looked at again']); self.assertIn('take 3 was looked at too', self.notes[-1])

    def test_a_number_given_again_is_another_take(self):
        """take 1's folder was deleted, and another take got its number: the old one's faults aren't its own"""
        self.judge(self.answers(frozen=('really bad', [1, 7]))); clip = 'generations/S1/takes/take1/S1-take1-480p.mp4'; self.put(clip, 'another clip')
        pack = os.path.join(self.film, 'scratch.nosync/judge/S1-take1/pack.json'); self.put(pack, dict(jr.load(pack), clip_sha1=filehash.sha1(os.path.join(self.film, clip)))); self.assertEqual(self.judge(self.answers())['misses'], [])

    def test_what_was_measured(self):
        """a hand that is in no body by the numbers is never really bad, and one who talks like a statue is never fine"""
        self.lists(APP + entry('hand-through-body', 'A hand goes in', 'movement', settled='number (hand_depth)')); got = self.answers(); hand = lambda g: dict(got, answers=got['answers'] + [dict(fault='hand-through-body', grade=g, frames=[1, 7])], misses=[dict(self.answers(frozen=('small', [1, 7]))['misses'][0], fault='hand-through-body')])
        self.take(1, holds=['hand-through-body']); self.refused(hand('really bad'), "hand-through-body: the take was measured (numbers.txt), and nothing goes in or slides"); self.assertEqual(self.judge(hand('small'))['grade'], 'small things')
        self.take(1, past=['hand-through-body']); fine = lambda **note: dict(got, answers=got['answers'] + [dict(fault='hand-through-body', grade='fine', **note)]); self.refused(fine(), 'hand-through-body: a number of it is past its limit'); self.assertEqual(self.judge(fine(note='hand_rests at frame 9: nothing is seen'))['grade'], 'fine')
        self.take(2); self.assertEqual(self.judge(hand('really bad'), 2)['grade'], 'really bad')                       # not measured: the picture decides
        self.take(3, talks_still=[[13, 60, 'ANNA']]); self.refused(dict(got, answers=got['answers'] + [dict(fault='hand-through-body', grade='fine')]), "frozen: ANNA speaks and doesn't move in frames 13 to 60, 48 of them", n=3)

    def test_the_chain_of_redos(self):
        self.redo(2, 1); self.redo(3, 1); os.remove(os.path.join(self.film, 'generations/S1/takes/take2/S1-take2-480p.mp4')); self.assertEqual(self.judge(self.answers(), 3)['redo'], 1)      # take 2 failed
        self.redo(3, 2); self.assertEqual(self.judge(self.answers(), 3)['redo'], 1)                               # made again from the failed one: still one look before it
        self.take(2); self.assertEqual(self.judge(self.answers(), 3)['redo'], 2); self.take(4); self.redo(4, 3); self.assertEqual(self.judge(self.answers(), 4)['redo'], 2); self.assertIn('redo number 3 in a row', self.notes[0])
        self.redo(2, 3); self.redo(3, 2); self.assertEqual(self.judge(self.answers(), 3)['redo'], 1); self.redo(3, 3); self.assertEqual(self.judge(self.answers(), 3)['redo'], 0)      # in a circle, or at itself

    def test_two_places_of_one_fault(self):
        def at(*shots):
            A = self.answers(frozen=('small', [1])); A['misses'] = [dict(A['misses'][0], where=f'shot {s}, 1 s') for s in shots]; return A
        ids = lambda R: {m['id']: (m['open'], m['where'][:6]) for m in R['misses']}
        self.assertEqual(ids(self.judge(at(1, 2))), {'frozen': (True, 'shot 1'), 'frozen-2': (True, 'shot 2')})
        self.assertEqual(ids(self.judge(at(2))), {'frozen': (False, 'shot 1'), 'frozen-2': (True, 'shot 2')})      # the first is mended, not the second
        self.assertEqual(ids(self.judge(at(1, 2, 3))), {'frozen': (True, 'shot 1'), 'frozen-2': (True, 'shot 2'), 'frozen-3': (True, 'shot 3')})

    def test_other_scenes_reports_are_theirs(self):
        for s in ('S10', 'S1b', 'S1.1'): self.put(f'qc/take-{s}-r7.json', dict(stage='take', target=s, round=7, take=1, grade='really bad', answers=[], misses=[dict(id='frozen', fault='frozen', open=True, severity='really bad')]))
        R = self.judge(self.answers()); self.assertEqual((R['round'], R['misses']), (1, []))

    def test_a_report_written_by_hand(self):
        by_hand = dict(stage='take', target='S1', round=1, score=4.0, take=1, answers=[dict(fault='frozen', grade='really bad')], misses=[dict(id='m1', fault='frozen', open=True)]); self.put('qc/take-S1-r1.json', by_hand)
        self.assertEqual(self.judge(self.answers())['misses'], []); self.assertIn("take-S1-r1.json wasn't written by this tool", self.notes[0])
        for n, odd in enumerate(([], ['x'], 'x', dict(answers=[], grade=['fine']), dict(answers=[], grade='fine', take='1', misses=['x']), dict(answers=[], grade='fine', take=1, misses=['x', dict(fault='frozen', id='frozen', open=True)])), 3):
            self.put(f'qc/take-S1-r{n}.json', json.dumps(odd)); self.assertEqual(self.judge(self.answers())['grade'], 'fine'); os.remove(os.path.join(self.film, f'qc/take-S1-r{n + 1}.json'))

    def test_an_older_check_is_left_alone(self):
        old = dict(stage='take', target='S1', round=1, score=7.2, misses=[dict(id='m1', category='lines', finding='x', fix='y', open=True)]); self.put('qc/take-S1-r1.json', old)
        R = self.judge(self.answers()); self.assertEqual((R['round'], R['misses'], R['grade']), (2, [], 'fine'))
        with open(os.path.join(self.film, 'qc/take-S1-r1.json')) as fh: self.assertEqual(json.load(fh), old)

    def test_what_it_prints(self):
        R = self.judge(self.answers(frozen=('really bad', [1, 7]), cut_off=('small', [23]))); out = jr.said(R, 'qc/take-S1-r1.json')
        self.assertEqual(out[:3], ['qc/take-S1-r1.json: S1 take 1, look 1 of 3: really bad, 4.0', 'findings.md: Verdict: redo: What frozen looks like', 'S1-findings.json: "verdict": "fix"'])
        with contextlib.redirect_stdout(io.StringIO()) as o: self.assertEqual(jr.main(['--faults']), 0)
        self.assertIn('all whole', o.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as e: self.assertEqual(jr.main(['--film', self.film, '--id', 'S1', '--take', '9']), 2)
        self.assertTrue(e.getvalue().startswith('judge_report.py: '))

    def test_a_second_look_beside_the_first(self):
        """another judge on pictures of his own: really bad is what both call so, by the same entry, and what one alone says is small and says so"""
        def two(first, second, *shots):
            shutil.rmtree(os.path.join(self.film, 'qc'), True); self.judge(self.answers(**first)); a, b = (os.path.join(self.film, 'scratch.nosync', x, 'S1-take1') for x in ('judge', 'look')); shutil.copytree(a, b, dirs_exist_ok=True)
            P = jr.load(b + '/pack.json'); self.put('scratch.nosync/look/S1-take1/pack.json', dict(P, shots=[dict(first=x, last=y) for x, y in shots]))
            self.put('scratch.nosync/look/S1-take1/answers.json', self.answers(**second)); R = jr.report(self.film, 'S1', 1, self.dir, b=True)[0]; return R, {m['fault']: m['severity'] for m in R['misses'] if m['open']}, {x['fault']: x for x in R['answers']}
        bad = ('really bad', [1, 7]); R, open_, _ = two(dict(frozen=bad), dict(frozen=bad, cut_off=('small', [23]))); self.assertEqual((R['grade'], R['look'], R['first'], R['round'], open_), ('really bad', 2, 'qc/take-S1-r1.json', 2, {'frozen': 'really bad', 'cut-off': 'small'}))
        R, open_, got = two(dict(frozen=bad), {}); self.assertEqual((R['grade'], R['score'], open_), ('small things', 9.4, {'frozen': 'small'})); self.assertEqual((got['frozen']['grade'], got['frozen']['frames']), ('small', [1, 7])); self.assertIn('Only one of two looks calls this really bad (the first)', got['frozen']['note']); self.assertIn("Two looks don't agree", R['next'])
        R, open_, got = two(dict(frozen=bad), dict(stand_in_left=bad)); self.assertEqual((R['grade'], open_), ('small things', {'frozen': 'small', 'stand-in-left': 'small'})); self.assertIn('(the second)', got['stand-in-left']['note'])             # each saw something else: nothing is sure
        R, open_, _ = two(dict(frozen=bad, stand_in_left=bad), dict(frozen=('small', [1]), stand_in_left=bad)); self.assertEqual((R['grade'], open_), ('really bad', {'frozen': 'small', 'stand-in-left': 'really bad'}))
        two_ = lambda *cuts: two(dict(frozen=bad), dict(frozen=('really bad', [14, 20])), *cuts); self.assertEqual(two_()[0]['grade'], 'really bad'); R, open_, got = two_((1, 10), (11, 96)); self.assertEqual((R['grade'], open_), ('small things', {'frozen': 'small'}))        # 7 and 14 lie close by, but not across a cut
        self.assertEqual(got['frozen']['note'], 'Two looks call this really bad, and mean different moments or characters: the first, frames 1, 7.')
        for first in ({}, dict(frozen=bad)):                                                                                                          # nothing to be put together with: a good first look, and two that are in already
            if first: two(first, first); self.put('scratch.nosync/look/S1-take1/answers.json', self.answers())
            else: shutil.rmtree(os.path.join(self.film, 'qc'), True); self.judge(self.answers()); self.put('scratch.nosync/look/S1-take1/answers.json', self.answers())
            with self.assertRaises(jr.Refused) as e: jr.report(self.film, 'S1', 1, self.dir, b=True)
            self.assertIn('has no first look that calls it really bad', str(e.exception))

    def test_the_same_moment_of_the_same_one(self):
        same = lambda a, b, shots=((1, 40), (41, 96)), **who: jr.same_moment(dict(frames=a, who=who.get('one')), dict(frames=b, who=who.get('two')), shots)
        self.assertTrue(same([2, 4], [3, 5])); self.assertTrue(same([1, 40], [20, 21])); self.assertTrue(same([2, 4], [16, 18])); self.assertFalse(same([2, 4], [17, 18])); self.assertFalse(same([38, 39], [42, 43])); self.assertTrue(same([38, 60], [62, 63]))      # near by, but across a cut
        self.assertFalse(same([2, 4], [2, 4], one=['ANNA'], two=['BEN'])); self.assertTrue(same([2, 4], [2, 4], one=['ANNA', 'BEN'], two=['BEN'])); self.assertTrue(same([], []))

    def test_whose_it_is_when_there_are_two(self):
        self.take(1, people=['ANNA', 'BEN']); A = self.answers(frozen=('really bad', [1, 7])); self.refused(A, 'frozen: "who" says whose it is, a list of ANNA, BEN'); A['answers'][0]['who'] = ['CARL']; self.refused(A, 'whose it is')
        for who in (['BEN'], []): A['answers'][0]['who'] = who; self.assertEqual(self.judge(A)['answers'][0].get('who'), who or None)
        self.take(1, people=['ANNA']); self.judge(self.answers(frozen=('really bad', [1, 7])))

    def test_the_users_own_list_is_made_once_and_never_published(self):
        """from the empty one, with what somebody had written into it; one that is there stays as it is; and git ignores it"""
        mine, empty = (os.path.join(self.dir, x) for x in ('take-faults-mine.md', 'take-faults-owner.md')); text = f'# Own\n\n{jr.START}\n\n'; os.remove(mine)
        def read(p):
            with open(p, encoding='utf-8') as fh: return fh.read()
        self.put('take-faults-owner.md', text, self.dir); self.assertEqual(len(jr.fault_list(self.dir)[0]), 5); self.assertEqual(read(mine), text); self.assertEqual(jr.left_behind(self.dir), [])
        os.remove(mine); self.put('take-faults-owner.md', text + entry('no-thumb', 'A thumb is missing', 'the owner'), self.dir); self.assertIn('no-thumb', jr.fault_list(self.dir)[0]); self.assertIn('no-thumb', jr.left_behind(self.dir)[0])
        self.put('take-faults-owner.md', text, self.dir); self.assertIn('no-thumb', jr.fault_list(self.dir)[0]); self.assertIn('no-thumb', read(mine))                      # an update, or git checkout, of the empty one takes nothing away
        with open(os.path.join(jr.STUDIO, '.gitignore'), encoding='utf-8') as fh: self.assertIn('/take-faults-mine.md', fh.read().splitlines())
        with open(os.path.join(jr.STUDIO, jr.EMPTY), 'rb') as fh: self.assertEqual(hashlib.sha1(fh.read()).hexdigest(), EMPTY_SHA1, 'an update that changes this file is refused by git on every machine where somebody wrote into it')


if __name__ == '__main__': unittest.main()
