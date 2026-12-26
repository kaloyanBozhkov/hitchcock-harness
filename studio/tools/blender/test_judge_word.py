"""Tests of the user's word on a judged take (judge_word.py), on records alone: agreed, a false alarm, a fault the judge missed; a second remark; that silence is
never a yes; and the count over several films, without the judge's test films.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_judge_word.py [-v]"""
import contextlib, hashlib, io, json, os, shutil, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_score, judge_word as jw

KNOWN = ('frozen', 'jerky', 'arm-twisted')


def agreed_on(root, *said):
    """a film in root whose takes the user spoke of, one after the other: 'yes' and 'bad' (agreed; the judge called it good, really bad), 'false', 'missed'.
    For the tests of what is only done once the judge has earned it"""
    F = os.path.join(root, 'spoken-of')
    def put(p, body):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh: fh.write(body if isinstance(body, str) else json.dumps(body))
    shutil.rmtree(F, True); put(os.path.join(F, 'brief.md'), '# Spoken of\n')
    for i, x in enumerate(said, 1):
        judge, user = {'yes': ('fine', 'fine'), 'bad': (jw.BAD,) * 2, 'false': (jw.BAD, 'fine'), 'missed': ('fine', jw.BAD)}[x]; at = f'2026-12-{i:02d}T00:00:00Z'; grade = jw.TAKE[judge][0]
        put(os.path.join(F, 'qc', f'take-S{i}-r1.json'), dict(take=1, grade=grade, at=at, inputs=[dict(sha1=str(i))], answers=[], misses=[]))
        put(jw.word_of(F, f'S{i}', 1), dict(clip_sha1=str(i), judge=grade, user='agreed' if judge == user else 'disagreed', faults=[dict(fault='frozen', judge=judge, user=user)], words=[dict(at=at, words=x)], at=at))
EARNED = ('yes',) * 5 + ('bad',) * 5


class Word(unittest.TestCase):
    def setUp(self): self.root = tempfile.mkdtemp(prefix='judge-word-'); self.addCleanup(shutil.rmtree, self.root, True); self.film = self.new('one')
    def new(self, name, more=''): F = os.path.join(self.root, name); self.write(os.path.join(F, 'brief.md'), '# A film\n- Video: Blender, style cute\n' + more); return F
    def write(self, p, body):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh: fh.write(body if isinstance(body, str) else json.dumps(body))
    def look(self, n=1, G='S1', film=None, clip='a clip', r=None, **grades):
        """the judge's report on a take: {fault: its grade}"""
        F = film or self.film; self.write(os.path.join(F, 'generations', G, 'takes', f'take{n}', f'{G}-take{n}-480p.mp4'), clip); worst = max(grades.values(), key=jw.GRADES.index, default='fine')
        self.write(os.path.join(F, 'qc', f'take-{G}-r{r or n}.json'), dict(take=n, grade=jw.TAKE[worst][0], at=f'2026-12-26T0{n}:00:00Z', inputs=[dict(sha1=hashlib.sha1(clip.encode()).hexdigest())], misses=[], answers=[dict(fault=k, grade=grades.get(k.replace('-', '_'), 'fine')) for k in KNOWN]))
    def put(self, n=1, agreed=False, words='their words', G='S1', film=None, **faults): return jw.put(film or self.film, G, n, agreed, {k.replace('_', '-'): g for k, g in faults.items()}, words, KNOWN)
    def refused(self, says, *a, **k):
        with self.assertRaises(jw.Refused) as e: self.put(*a, **k)
        self.assertIn(says, str(e.exception)); self.assertFalse(os.path.exists(jw.word_of(self.film, 'S1', 1)))

    def test_agreed_and_the_two_ways_to_disagree(self):
        self.look(frozen='really bad', jerky='small'); W = self.put(agreed=True); self.assertEqual((W['user'], W['judge'], W['report'], W['faults']), ('agreed', 'really bad', 'qc/take-S1-r1.json', [dict(fault='frozen', judge='really bad', user='really bad')]))
        self.look(2, frozen='really bad'); W = self.put(2, frozen='fine'); self.assertEqual((W['user'], jw.apart(W['faults'][0])), ('disagreed', 'false alarm'))
        self.look(3); W = self.put(3, arm_twisted='really bad'); self.assertEqual((W['user'], jw.apart(W['faults'][0])), ('disagreed', 'missed'))
        self.look(4, jerky='small'); self.assertEqual(self.put(4, jerky='fine')['user'], 'agreed')                      # a small thing is never pushed: nothing to disagree about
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
        self.look(film=two, G='S4', jerky='really bad'); self.look(film=tests); self.put(film=tests, agreed=True); T = jw.real(self.root); self.assertEqual([(x['film'], x['scene'], x['take'], (x['word'] or {}).get('user')) for x in T if x['word'] is None], [('two', 'S4', 1, None), ('one', 'S1', 3, None)])
        self.assertEqual(jw.counted(T)[:-1], ['4 real takes looked at: 1 agreed, 1 disagreed, 2 without a word from the user', '  really bad by the judge, 3 of them: 1 agreed, 1 disagreed, 1 without a word from the user',
                                         '  one S1 take 2 · false alarm: frozen (the judge: really bad, the user: fine) · "he is meant to be still"'])
        with contextlib.redirect_stdout(io.StringIO()) as o: self.assertEqual(judge_score.main(['--real', '--films', self.root]), 0)
        self.assertIn('4 real takes looked at', o.getvalue()); self.look(clip='made again, the same number'); self.assertEqual(sum(bool(x['word']) for x in jw.real(self.root)), 1)

    def test_what_earns_the_judge_its_own_redos_and_what_takes_them_away(self):
        def on(*said): agreed_on(self.root, *said); return jw.trust(jw.real(self.root))[0]
        self.assertFalse(on()); self.assertTrue(on(*EARNED)); self.assertFalse(on(*EARNED[1:])); self.assertFalse(on(*('yes',) * 8, *('bad',) * 4)); self.assertTrue(on(*('bad',) * 5, *('yes',) * 10))      # ten of them, and five really bad, however far back
        self.assertTrue(on(*EARNED[1:], 'missed')); self.assertFalse(on(*EARNED[2:], 'missed', 'missed')); self.assertFalse(on('false', *EARNED[1:])); self.assertTrue(on('false', *EARNED)); self.assertFalse(on('false', 'bad', 'bad', *('yes',) * 10))      # a false alarm: only once it lies ten back, and five really bad ones
        self.assertTrue(on(*EARNED, 'false')); self.assertFalse(on(*EARNED, 'false', 'yes', 'false')); self.assertTrue(on(*EARNED, 'false', *('yes',) * 9, 'false'))                              # two in ten
        self.assertFalse(on(*EARNED, 'false', 'false', *EARNED[1:])); self.assertTrue(on(*EARNED, 'false', 'false', *EARNED))                                                           # …and counted anew
        agreed_on(self.root, 'yes', 'bad', 'false'); self.assertIn('its own redos: the judge has not earned it yet: 3 of 10 takes', jw.counted(jw.real(self.root))[-1])

    def test_the_command(self):
        self.look(frozen='really bad')
        def run(*a):
            with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e: code = jw.main(['--film', self.film, '--id', 'S1', '--take', '1', *a])
            return code, o.getvalue() + e.getvalue()
        code, out = run('--fault', 'frozen=fine', '--words', 'leave it'); self.assertEqual(code, 0, out); self.assertIn('S1 take 1: disagreed · false alarm: frozen', out); self.assertIn('its entry gets this too', out); self.assertEqual(run('--words', 'x')[0], 1)


if __name__ == '__main__': unittest.main()
