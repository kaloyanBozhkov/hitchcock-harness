"""Tests of the user's word on a judged take (judge_word.py), on records alone: agreed, a false alarm, a fault the judge missed, a remark that counts neither way; a second
remark; that silence is never a yes; the list that only grows, and what no copy, no deletion and no broken file can change in it; and the count over several films,
without the judge's test films.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_judge_word.py [-v]"""
import contextlib, hashlib, io, json, os, shutil, sys, tempfile, threading, time, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_score, judge_word as jw

KNOWN = ('frozen', 'jerky', 'arm-twisted')


def agreed_on(root, *said):
    """root/harness's list of what the user said, one take after the other: 'yes' and 'bad' (agreed; the judge called it good, really bad), 'false', 'missed',
    'small'. For the tests of what is only done once the judge has earned it"""
    p = os.path.join(root, 'harness', 'judge-words.jsonl'); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as fh:
        for i, x in enumerate(said, 1):
            judge, user = {'yes': ('fine', 'fine'), 'bad': (jw.BAD,) * 2, 'false': (jw.BAD, 'fine'), 'missed': ('fine', jw.BAD), 'small': ('small', 'fine')}[x]
            fh.write(json.dumps(dict(film='spoken-of', scene=f'S{i}', take=1, clip_sha1=f'clip {i}', judge=jw.TAKE[judge][0], user='neither' if x == 'small' else 'agreed' if judge == user else 'disagreed', faults=[dict(fault='frozen', judge=judge, user=user)], words=[dict(at='', words=x)])) + '\n')
EARNED = ('yes',) * 5 + ('bad',) * 5


class Word(unittest.TestCase):
    def setUp(self): self.root = tempfile.mkdtemp(prefix='judge-word-'); self.addCleanup(shutil.rmtree, self.root, True); p = mock.patch.dict(os.environ, HARNESS_DIR=os.path.join(self.root, 'harness')); p.start(); self.addCleanup(p.stop); self.film = self.new('one')
    def new(self, name, more=''): F = os.path.join(self.root, name); self.write(os.path.join(F, 'brief.md'), '# A film\n- Video: Blender, style cute\n' + more); return F
    def write(self, p, body):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh: fh.write(body if isinstance(body, str) else json.dumps(body))
    def look(self, n=1, G='S1', film=None, clip=None, r=None, **grades):
        """the judge's report on a take: {fault: its grade}"""
        F = film or self.film; clip = clip or f'{os.path.basename(F)} {G} {n}'; self.write(os.path.join(F, 'generations', G, 'takes', f'take{n}', f'{G}-take{n}-480p.mp4'), clip); worst = max(grades.values(), key=jw.GRADES.index, default='fine')
        self.write(os.path.join(F, 'qc', f'take-{G}-r{r or n}.json'), dict(take=n, grade=jw.TAKE[worst][0], at=f'2026-12-26T0{n}:00:00Z', inputs=[dict(sha1=hashlib.sha1(clip.encode()).hexdigest())], misses=[], answers=[dict(fault=k, grade=grades.get(k.replace('-', '_'), 'fine')) for k in KNOWN]))
    def put(self, n=1, agreed=False, words='their words', G='S1', film=None, **faults): return jw.put(film or self.film, G, n, agreed, {k.replace('_', '-'): g for k, g in faults.items()}, words, KNOWN)
    def refused(self, says, *a, **k):
        with self.assertRaises(jw.Refused) as e: self.put(*a, **k)
        self.assertIn(says, str(e.exception)); self.assertEqual((jw.listed(), jw.glob.glob(os.path.join(self.film, 'qc', 'word-*'))), (({}, []), []))

    def test_agreed_and_the_two_ways_to_disagree(self):
        self.look(frozen='really bad', jerky='small'); W = self.put(agreed=True); self.assertEqual((W['user'], W['judge'], W['report'], W['faults']), ('agreed', 'really bad', 'qc/take-S1-r1.json', [dict(fault='frozen', judge='really bad', user='really bad')]))
        self.look(2, frozen='really bad'); W = self.put(2, frozen='fine'); self.assertEqual((W['user'], jw.apart(W['faults'][0])), ('disagreed', 'false alarm'))
        self.look(3); W = self.put(3, arm_twisted='really bad'); self.assertEqual((W['user'], jw.apart(W['faults'][0])), ('disagreed', 'missed'))
        self.look(4, jerky='small'); self.assertEqual([self.put(4, jerky='fine')['user'], self.put(4, frozen='small')['user'], self.put(4, agreed=True)['user'], self.put(4, frozen='fine')['user']], ['neither', 'neither', 'agreed', 'agreed'])      # a small thing is never pushed: no yes, nothing to disagree about; a yes once said stays
        self.look(5, frozen='really bad', jerky='really bad'); W = self.put(5, agreed=True, jerky='fine'); self.assertEqual({f['fault']: f['user'] for f in W['faults']}, dict(frozen='really bad', jerky='fine')); self.assertEqual(W['user'], 'disagreed')

    def test_a_second_remark_is_added(self):
        self.look(frozen='really bad'); self.put(agreed=True, words='yes'); self.look(r=2, frozen='really bad', arm_twisted='really bad'); W = self.put(arm_twisted='really bad', words='and his arm is off')
        self.assertEqual((W['user'], [x['words'] for x in W['words']], W['report']), ('agreed', ['yes', 'and his arm is off'], 'qc/take-S1-r1.json')); W = self.put(frozen='fine', words='no, it is fine'); self.assertEqual((W['user'], len(W['faults'])), ('disagreed', 2))
        self.look(clip='another clip', r=3, jerky='really bad'); self.assertEqual([f['fault'] for f in self.put(agreed=True)['faults']], ['jerky'])                 # the number was given again: another take

    def test_what_is_refused(self):
        self.refused('has not looked at S1 take 1', agreed=True); self.look(frozen='really bad'); self.refused("the user's own", agreed=True, words=' '); self.refused('what do they think')
        self.refused('has no one-more', agreed=True, **{'one-more': 'fine'}); self.refused('a grade is one of', frozen='bad'); self.refused('calls it really bad for frozen', jerky='small')      # they spoke of something else: no word on the grade

    def test_the_count_over_all_films(self):
        two, tests = self.new('two'), self.new('tests', '- ' + jw.TESTS); self.look(frozen='really bad'); self.put(agreed=True); self.look(2, frozen='really bad'); self.put(2, frozen='fine', words='he is meant to be still'); self.look(3)
        self.look(film=two, G='S4', jerky='really bad'); self.look(film=tests); self.put(film=tests, agreed=True); T = jw.real(self.root); self.assertEqual([(x['film'], x['scene'], x['take'], (x['word'] or {}).get('user')) for x in T if x['word'] is None], [('one', 'S1', 3, None), ('two', 'S4', 1, None)])
        self.assertEqual(jw.counted(T, jw.trouble(self.root)), ['4 real takes looked at: 1 agreed, 1 disagreed, 0 counted neither way, 2 without a word from the user', '  really bad by the judge, 3 of them: 1 agreed, 1 disagreed, 0 counted neither way, 1 without a word from the user',
                                                                '  one S1 take 1 · the judge: really bad · agreed · "their words"', '  one S1 take 2 · the judge: really bad · disagreed · false alarm: frozen (the judge: really bad, the user: fine) · "he is meant to be still"',
                                                                '  its own redos: the judge has not earned it yet: 2 of 10 takes with the user\'s word, 1 agreed (9 needed); 2 of 5 that it called really bad; 1 false alarm (none allowed)'])
        with contextlib.redirect_stdout(io.StringIO()) as o: self.assertEqual(judge_score.main(['--real', '--films', self.root]), 0)
        self.assertIn('4 real takes looked at', o.getvalue())

    def said(self): return [(x['film'], x['scene'], x['take'], x['word']['user']) for x in jw.real(self.root) if x['word']]
    def test_a_copy_counts_nothing_twice(self):
        self.look(frozen='really bad'); self.look(2); self.put(agreed=True); self.put(2, agreed=True); was = jw.real(self.root); shutil.copytree(self.film, os.path.join(self.root, 'one copy')); os.symlink(self.film, os.path.join(self.root, 'a link'))
        self.assertEqual(jw.real(self.root), was); self.put(film=os.path.join(self.root, 'one copy'), frozen='fine'); self.assertEqual([x[3] for x in self.said()], ['disagreed', 'agreed'])                 # …and a remark in the copy is about the same clip

    def test_nothing_that_was_said_is_lost(self):
        """the take made again under the same number, its word file deleted, the film deleted: the list still has it, in its place"""
        self.look(frozen='really bad'); W = self.put(frozen='fine'); self.look(2); self.put(2, agreed=True); self.look(clip='made again', r=3); self.put(agreed=True); all_ = [('one', 'S1', 1, 'disagreed'), ('one', 'S1', 2, 'agreed'), ('one', 'S1', 1, 'agreed')]
        self.assertEqual(self.said(), all_); self.put(2, words='yes, really', agreed=True); self.assertEqual(self.said(), all_)                                                                                   # (a later remark keeps its take's place)
        os.remove(jw.word_of(self.film, 'S1', 1, W['clip_sha1'])); self.assertEqual((self.said(), jw.trouble(self.root)), (all_, [])); shutil.rmtree(self.film); self.assertEqual(self.said(), all_)

    def test_what_cannot_be_read_is_named(self):
        self.look(frozen='really bad'); W = self.put(agreed=True); p = jw.word_of(self.film, 'S1', 1, W['clip_sha1']); self.assertEqual(jw.trouble(self.root), []); self.write(p, '{"user": "agr'); self.assertEqual(jw.trouble(self.root), [f'one/qc/{os.path.basename(p)} can\'t be read'])
        self.assertIn('  not whole: one/qc/word-S1-take1-', '\n'.join(jw.counted(jw.real(self.root), jw.trouble(self.root)))); self.write(p, W); L = jw.list_of()
        with open(L, 'a', encoding='utf-8') as fh: fh.write('{"half a li\n')
        self.assertIn('line 2 of the list', jw.trouble(self.root)[0])
        with self.assertRaises(jw.Refused) as e: self.put(agreed=True)
        self.assertIn('line 2 of the list', str(e.exception)); os.remove(L); self.assertIn('has words that are not in the list', jw.trouble(self.root)[0])
        with self.assertRaises(jw.Refused) as e: self.put(agreed=True)
        self.assertIn('is gone or empty', str(e.exception)); self.assertFalse(os.path.exists(L))                    # no fresh list beside words that were said

    def test_two_at_once_and_a_line_without_its_end(self):
        self.look(frozen='really bad', jerky='really bad'); reads = jw.listed
        def slow(): got = reads(); time.sleep(0.05); return got
        with mock.patch.object(jw, 'listed', slow):
            ts = [threading.Thread(target=self.put, kwargs=dict(words=f'remark {i}', **f)) for i, f in enumerate((dict(frozen='fine'), dict(jerky='fine'), dict(agreed=True)))]; [t.start() for t in ts]; [t.join() for t in ts]
        W, = jw.listed()[0].values(); self.assertEqual((sorted(x['words'] for x in W['words']), len(W['faults'])), ([f'remark {i}' for i in range(3)], 2))
        with open(jw.list_of(), 'rb+') as fh: fh.seek(-1, os.SEEK_END); fh.truncate()
        self.put(agreed=True, words='one more'); self.assertEqual((len(jw.listed()[0]), jw.listed()[1], jw.trouble(self.root)), (1, [], [])); self.assertEqual(len(next(iter(jw.listed()[0].values()))['words']), 4)

    def test_the_list_is_never_in_the_repo(self):
        with mock.patch.dict(os.environ): [os.environ.pop(k, None) for k in ('HARNESS_DIR', 'HARNESS_APP')]; self.assertEqual(os.path.relpath(jw.list_of(), jw.REPO), 'harness/judge-words.jsonl')
        with open(os.path.join(jw.REPO, '.gitignore'), encoding='utf-8') as fh: self.assertIn('/harness/', fh.read().splitlines())

    def test_what_earns_the_judge_its_own_redos_and_what_takes_them_away(self):
        def on(*said): agreed_on(self.root, *said); return jw.trust(jw.real(self.root))[0]
        self.assertFalse(on()); self.assertTrue(on(*EARNED)); self.assertFalse(on(*EARNED[1:])); self.assertFalse(on(*('yes',) * 8, *('bad',) * 4)); self.assertTrue(on(*('bad',) * 5, *('yes',) * 10))      # ten of them, and five really bad, however far back
        self.assertTrue(on(*EARNED[1:], 'missed')); self.assertFalse(on(*EARNED[2:], 'missed', 'missed')); self.assertFalse(on('false', *EARNED[1:])); self.assertTrue(on('false', *EARNED)); self.assertFalse(on('false', 'bad', 'bad', *('yes',) * 10))      # a false alarm: only once it lies ten back, and five really bad ones
        self.assertTrue(on(*EARNED, 'false')); self.assertFalse(on(*EARNED, 'false', 'yes', 'false')); self.assertTrue(on(*EARNED, 'false', *('yes',) * 9, 'false'))                              # two in ten
        self.assertFalse(on(*EARNED, 'false', 'false', *EARNED[1:])); self.assertTrue(on(*EARNED, 'false', 'false', *EARNED))                                                           # …and counted anew
        self.assertFalse(on(*EARNED[1:], *('small',) * 5)); self.assertTrue(on(*EARNED, 'false', *('small',) * 9)); self.assertFalse(on(*EARNED, 'false', *('small',) * 9, 'false'))         # small things count neither way, and make no room
        self.assertTrue(on(*EARNED, 'missed', 'missed')); self.assertEqual(jw.missed(jw.real(self.root)), 2)

    def test_the_command(self):
        self.look(frozen='really bad')
        def run(*a):
            with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e: code = jw.main(['--film', self.film, '--id', 'S1', '--take', '1', *a])
            return code, o.getvalue() + e.getvalue()
        code, out = run('--fault', 'frozen=fine', '--words', 'leave it'); self.assertEqual(code, 0, out); self.assertIn('S1 take 1: disagreed · false alarm: frozen', out); self.assertIn('its entry gets this too', out); self.assertEqual(run('--words', 'x')[0], 1)


if __name__ == '__main__': unittest.main()
