"""Tests of the judge's report on a finished Blender take (judge_report.py), on a tiny film with a fault list of its own: what a
list may not lack, the user's entry in place of the app's, what is refused (an entry with no answer, evidence that isn't there,
a part that isn't the list's, really bad on one frame), the three grades, which look it is, a fault that is gone in the next
take, and the two reports the app's test reads (fixtures/judge-report/).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_judge_report.py [-v]
Standard library only. The films lie under the studio's scratch.nosync/ and are removed after."""
import contextlib, copy, io, json, os, shutil, sys, tempfile, unittest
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

    def lists(self, app, own=''): self.put('take-faults.md', app, self.dir); self.put('take-faults-owner.md', own, self.dir)

    def take(self, n):
        self.put(f'generations/S1/takes/take{n}/S1-take{n}-480p.mp4', f'clip {n}'); here = f'scratch.nosync/judge/S1-take{n}'
        for x in ('move-1.jpg', 'full-0023.jpg'): self.put(f'{here}/{x}', 'a picture')
        strip = lambda *fs: [[f, 0, '1'] for f in fs]
        self.put(f'{here}/pack.json', dict(frames=96, clip_sha1=filehash.sha1(os.path.join(self.film, f'generations/S1/takes/take{n}/S1-take{n}-480p.mp4')),
                 pictures=[dict(file='overview-1.jpg', kind='overview', tiles=strip(1, 13, 25)), dict(file='move-1.jpg', kind='movement', tiles=strip(1, 7, 14, 20)), dict(file='full-0023.jpg', kind='full frame', tiles=strip(23))]))

    def answers(self, **faults):
        """the judge's file: every fault fine but these, each (grade, frames)"""
        A = [dict(fault=k, grade='fine', frames=[]) for k in ('frozen', 'cut-off', 'stand-in-left', 'words-wrong', 'broken-body')]; M = []
        for a in A:
            g = faults.get(a['fault'].replace('-', '_'))
            if g:
                a.update(grade=g[0], frames=g[1])
                M.append(dict(fault=a['fault'], where='shot 1, 0 to 1 s', title=f'What {a["fault"]} looks like.', risk='The viewer sees it.', finding='Frames 1 to 20 show it.', fix='Another gesture in shot 1.', evidence=[dict(path='move-1.jpg', note='frames 1 to 20')]))
        return dict(answers=A, misses=M, next='the take is looked at.')

    def judge(self, A, n=1):
        self.put(f'scratch.nosync/judge/S1-take{n}/answers.json', A); return jr.report(self.film, 'S1', n, self.dir)[0]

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
                            (one.replace('new-fault · ', ''), '"A new one" is not "an-id · its name"'), (one.replace('## ', '##'), 'is not "an-id · its name"')):
            self.lists(APP, own)
            with self.assertRaises(jr.Refused) as e: jr.fault_list(self.dir)
            self.assertIn('take-faults-owner.md: ' + reason if '"A new' not in reason and 'is not' not in reason else reason, str(e.exception))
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
        self.refused(but(lambda A: A['answers'][1].update(grade='not checked')), 'cut-off: not checked, and no note says why')
        self.refused(but(lambda A: A['answers'][0].update(frames=[1, 97])), 'the take has frames 1 to 96')
        self.refused(but(lambda A: A['answers'][0].update(frames=[1, 13])), 'really bad needs two neighbouring frames')       # (neighbours on the overview alone)
        self.refused(but(lambda A: A['misses'][0]['evidence'][0].update(path='move-9.jpg')), 'there is no picture move-9.jpg')
        self.put('secret.jpg', 'x', self.dir); self.refused(but(lambda A: A['misses'][0]['evidence'][0].update(path='../../../../secret.jpg')), 'there is no picture')       # (it is there, outside the film)
        self.refused(but(lambda A: A['misses'][0].update(part='look')), 'the part "look" is not the list\'s (movement)')
        self.refused(but(lambda A: A['misses'][0].update(fix=' ')), 'nothing under fix'); self.refused(but(lambda A: A['misses'].clear()), 'frozen: really bad, and no miss tells it')
        self.refused(but(lambda A: A['misses'][0].update(fault='cut-off')), 'its answer is "fine"', 'frozen: really bad, and no miss tells it')     # every reason at once
        self.put('generations/S1/takes/take1/S1-take1-480p.mp4', 'another clip'); self.refused(good, 'run judge_pack.py again')
        for n, code in ((9, 2), (2, 1)):
            with self.assertRaises(jr.Refused) as e: jr.report(self.film, 'S1', n, self.dir)
            self.assertEqual(e.exception.code, code)

    def test_the_three_grades(self):
        for faults, want in (({}, ('fine', 9.5)), (dict(cut_off=('small', [23])), ('small things', 9.4)), (dict(cut_off=('small', [23]), broken_body=('small', [20])), ('small things', 9.3)),
                             (dict(cut_off=('small', [23]), frozen=('really bad', [7, 14])), ('really bad', 4.0)), (dict(stand_in_left=('really bad', [23])), ('really bad', 4.0)), (dict(words_wrong=('really bad', [])), ('really bad', 4.0))):
            R = self.judge(self.answers(**faults)); self.assertEqual((R['grade'], R['score']), want); self.assertTrue(R['next'].startswith('Next: '))
        self.assertEqual([x for x in sorted(os.listdir(os.path.join(self.film, 'qc')))], [f'take-S1-r{i}.json' for i in range(1, 7)])
        R = self.judge(self.answers(cut_off=('small', [23]), frozen=('really bad', [7, 14]))); self.assertEqual([m['id'] for m in R['misses'] if m['open']], ['frozen', 'cut-off'])     # the worst first
        many = self.answers(cut_off=('small', [23])); many['misses'] *= 12; self.assertEqual(self.judge(many)['score'], 8.5)

    def test_the_looks_and_a_fault_that_is_gone(self):
        def same(R, name):
            R = json.loads(json.dumps(R)); R['at'] = 'now'
            if os.environ.get('WRITE_FIXTURES'): self.put(name, json.dumps(R, indent=1, ensure_ascii=False) + '\n', FIXTURES)
            with open(os.path.join(FIXTURES, name), encoding='utf-8') as fh: self.assertEqual(R, json.load(fh), f'{name}: run with WRITE_FIXTURES=1 when the report\'s shape changed on purpose')
        first = self.judge(self.answers(frozen=('really bad', [1, 7]), cut_off=('small', [23]))); same(first, 'take-S1-r1.json')
        self.put('generations/S1/takes/take2/S1-take2-redo.json', dict(replaces=1)); second = self.judge(self.answers(cut_off=('small', [23])), 2); same(second, 'take-S1-r2.json')
        self.assertEqual((first['redo'], second['redo'], second['label']), (0, 1, 'S1 take 2'))
        gone = next(m for m in second['misses'] if m['id'] == 'frozen'); self.assertEqual((gone['open'], gone['fixedIn']), (False, 'S1 take 2'))
        self.put('generations/S1/takes/take3/S1-take3-redo.json', dict(replaces=2)); A = self.answers(frozen=('really bad', [1, 7])); A['answers'][1].update(grade='not checked', note='too dark to tell'); third = self.judge(A, 3)
        self.assertEqual((third['redo'], {m['id']: m['open'] for m in third['misses']}), (2, {'frozen': True, 'cut-off': True}))      # back again, and one nobody could check stays open
        self.take(4); fourth = self.judge(self.answers(), 4); self.assertEqual((fourth['redo'], fourth['round'], fourth['grade']), (0, 4, 'fine'))      # the user asked for it: look 1, in the fourth file

    def test_an_older_check_is_left_alone(self):
        old = dict(stage='take', target='S1', round=1, score=7.2, misses=[dict(id='m1', category='lines', finding='x', fix='y', open=True)]); self.put('qc/take-S1-r1.json', old)
        R = self.judge(self.answers()); self.assertEqual((R['round'], R['misses'], R['grade']), (2, [], 'fine'))
        with open(os.path.join(self.film, 'qc/take-S1-r1.json')) as fh: self.assertEqual(json.load(fh), old)

    def test_what_it_prints(self):
        R = self.judge(self.answers(frozen=('really bad', [1, 7]), cut_off=('small', [23]))); out = jr.said(R, 'qc/take-S1-r1.json')
        self.assertEqual(out[:3], ['qc/take-S1-r1.json: S1 take 1, look 1 of 3: really bad, 4.0', 'findings.md: Verdict: redo — What frozen looks like', 'S1-findings.json: "verdict": "fix"'])
        with contextlib.redirect_stdout(io.StringIO()) as o: self.assertEqual(jr.main(['--faults']), 0)
        self.assertIn('all whole', o.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as e: self.assertEqual(jr.main(['--film', self.film, '--id', 'S1', '--take', '9']), 2)
        self.assertTrue(e.getvalue().startswith('judge_report.py: '))


if __name__ == '__main__': unittest.main()
