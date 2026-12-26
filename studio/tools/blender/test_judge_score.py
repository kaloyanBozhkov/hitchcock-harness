"""Tests of the judge's score (judge_score.py) on made-up reports: when each of the four holds, a miss and a false alarm by name, the kept half apart, the
user's word before ours, and that too few looks are never a yes. And that every test clip has its answer.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_judge_score.py [-v]"""
import hashlib, json, os, shutil, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_score as js
FAULTS, SUMS = js.fault_list()[:2]
with open(os.path.join(js.JUDGE, 'answers.json'), encoding='utf-8') as fh: TRUTH = json.load(fh)['clips']


class Score(unittest.TestCase):
    def setUp(self): self.dir = tempfile.mkdtemp(prefix='judge-score-'); self.addCleanup(shutil.rmtree, self.dir, True); self.n = 0
    def put(self, p, body):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh: fh.write(body if isinstance(body, str) else json.dumps(body))
    def look(self, G, *bad, small=(), clip=None, film=None, **more):
        """one more report on a clip: the faults that are really bad in it"""
        film = film or os.path.join(self.dir, js.table.CLIPS[G]['world']); at = os.path.join(film, 'generations', G, 'takes', 'take1', f'{G}-take1-480p.mp4'); self.n += 1
        if not os.path.exists(at): self.put(at, G)
        misses = [dict(fault=k, part=FAULTS[k]['part'], severity=g, open=True, title=f'What {k} is.') for g, ks in (('really bad', bad), ('small', small)) for k in ks]
        self.put(os.path.join(film, 'qc', f'take-{G}-r{self.n}.json'), dict(dict(take=1, at=f'look {self.n}', faults=SUMS, grade='really bad' if bad else 'small things' if small else 'fine', misses=misses, inputs=[dict(sha1=hashlib.sha1((clip or G).encode()).hexdigest())]), **more))
    def all_right(self, runs=3, skip=()):
        for G, A in TRUTH.items():
            for _ in range(runs) if G not in skip else (): self.look(G, *([A['fault']] if A['grade'] == 'really bad' else ()), small=[A['fault']] if A['grade'] == 'small' else ())
    def score(self, answers=None, **k): return js.score(self.dir, answers or TRUTH, **k)

    def test_every_clip_has_its_answer(self):
        self.assertEqual(set(TRUTH), set(js.table.CLIPS)); self.assertEqual({A['fault'] for A in TRUTH.values() if 'fault' in A} - set(FAULTS), set())
        count = lambda g: sum(A['group'] == g for A in TRUTH.values()); self.assertEqual([count(g) for g in js.HOLDS], [8, 8, 8, 4])
        for G, A in TRUTH.items(): self.assertEqual(bool(js.table.CLIPS[G]['plant']), A['group'] != 'good', G); self.assertIn(A['half'], ('tuning', 'kept'))
        self.assertEqual([sum(A['half'] == 'kept' for A in TRUTH.values() if A['group'] == g) for g in js.HOLDS], [4, 4, 3, 2])      # (S11 and S25 left the kept half when the list learned from them)

    def test_all_four_hold(self):
        self.all_right(); S = self.score(); self.assertTrue(S['ready']); self.assertEqual(S['wrong'], []); self.assertEqual(js.main(['--films', self.dir]), 0); self.assertEqual(js.main(['--films', self.dir, '--half', 'kept']), 1)      # half of them is never a yes

    def test_too_few_looks_are_no_yes(self):
        self.all_right(runs=1); S = self.score(); self.assertFalse(S['ready']); self.assertEqual({g: (at['holds'], at['short'], at['lost']) for g, at in S['groups'].items()}, dict(must=(True, 0, False), good=(False, 8, False), others=(True, 0, False), small=(True, 0, False)))
        self.assertIn('good: 8 of 8 right so far (all needed, 2 looks each): not enough looks', js.said(S)); S = js.score(self.dir + '-none', TRUTH); self.assertFalse(S['ready']); self.assertEqual(set(S['unseen']), set(TRUTH)); self.assertIn('must: 0 of 8 right so far (all needed, 1 look each), 8 not looked at: not enough looks', js.said(S))

    def test_the_others_need_no_look(self):
        """they may be left out, by name, but a wrong look at a small one, or at two of the others, counts"""
        rest = [G for G, A in TRUTH.items() if A['group'] in ('others', 'small')]; self.all_right(runs=2, skip=rest); S = self.score(); self.assertTrue(S['ready']); self.assertIn('not looked at: ' + ', '.join(rest), js.said(S))
        self.look('S4'); self.assertTrue(self.score()['ready']); self.look('S8'); self.assertFalse(self.score()['ready'])

    def test_a_wrong_small_one(self): self.all_right(); self.look('S17', 'frozen'); self.assertFalse(self.score()['ready'])

    def test_one_look_that_is_wrong(self):
        """a miss, the right grade for the wrong part, and a false alarm: each takes its clip, however many looks were right"""
        self.all_right(); self.look('S12'); self.look('S7', 'frozen'); S = self.score(); self.assertEqual({w['clip']: (w['half'], w['group'], w['wrong'], w['looks']) for w in S['wrong']}, {'S12': ('tuning', 'must', 1, 4), 'S7': ('kept', 'good', 1, 4)})
        words = '\n'.join(js.said(S)); self.assertIn('S12 · missed in 1 of 4 looks', words); self.assertIn('S7 · false alarm in 1 of 4 looks', words); self.assertLess(words.index('S12'), words.index('kept aside')); self.assertTrue(words.endswith('not good enough yet')); self.assertTrue(S['groups']['must']['lost'])
        self.look('S1', 'frozen'); self.assertIn('S1', [w['clip'] for w in self.score()['wrong']])                       # really bad, but for another fault than the light

    def test_the_fault_itself(self):
        """another fault of the same part is a miss: a still body isn't a hand in a belly, a lost outline isn't a dark face. One the clip names as well is right"""
        self.all_right(); self.look('S12', 'frozen'); self.look('S1', 'melts-into-background'); self.look('S16', misses=None, grade='really bad'); self.assertEqual({w['clip'] for w in self.score()['wrong']}, {'S12', 'S1', 'S16'})
        self.assertEqual({w['clip'] for w in self.score(dict(TRUTH, S1=dict(TRUTH['S1'], also=['melts-into-background'])))['wrong']}, {'S12', 'S16'})

    def test_an_older_list_and_a_copy(self):
        """looks made with another fault list are named and not counted, and a report copied under other numbers is one look"""
        self.all_right(skip=('S6', 'S12', 'S7'))
        for _ in range(3): self.look('S12', 'hand-through-body', faults='older'); self.look('S6', 'hand-through-body', at='one look'); self.look('S7', at='one look')
        S = self.score(); m = S['groups']['must']; self.assertFalse(S['ready']); self.assertEqual((m['right'], m['short'], m['unseen'], m['before']), (7, 1, 1, [3, 3])); self.assertEqual(S['groups']['good']['short'], 1); self.assertIn('  not counted, made with an older fault list: 3 of 3 looks right', js.said(S))

    def test_answers_that_are_not_whole(self):
        self.assertEqual(js.unwhole(TRUTH, FAULTS), []); self.assertEqual(js.unwhole({G: A for G, A in TRUTH.items() if G != 'S5'}, FAULTS), ['S5: no answer'])
        self.assertEqual(js.unwhole(dict(TRUTH, S1=dict(TRUTH['S1'], fault='dark-face'), S2=dict(TRUTH['S2'], owner='really bad')), FAULTS), ['S1: the fault list has no "dark-face"', 'S2: really bad, and no fault is named'])

    def test_five_of_six(self):
        self.all_right(skip=('S9', 'S13')); self.look('S9'); self.look('S13', 'flicker'); self.assertTrue(self.score()['groups']['others']['holds']); self.look('S13'); self.assertFalse(self.score()['groups']['others']['holds'])

    def test_a_look_at_another_clip(self): self.all_right(); self.look('S2', 'frozen', clip='as it was before'); self.assertTrue(self.score()['ready'])

    def test_the_users_word(self):
        """a clip of ours that the user calls really bad is a miss when the judge passes it, and one they call fine must not be really bad"""
        self.all_right(); T = dict(TRUTH, S2=dict(TRUTH['S2'], owner='really bad', fault='jerky'), S9=dict(TRUTH['S9'], owner='fine')); S = self.score(T); self.assertEqual({w['clip']: w['group'] for w in S['wrong']}, {'S2': 'others', 'S9': 'good'}); self.assertEqual({G for G, A in TRUTH.items() if js.group_of(A) != A['group']}, set())       # so far they agree with ours

    def test_a_clip_from_real_use(self):
        film = os.path.join(self.dir, 'their-film'); self.look('S3', 'frozen', film=film); T = {'crumbs S3': dict(group='good', grade='fine', what='Liked.', half='tuning', **{'from': dict(film=film, scene='S3', take=1)})}; self.assertEqual([w['clip'] for w in self.score(T)['wrong']], ['crumbs S3'])

    def test_no_take_of_a_real_film_is_written_over(self):
        """make.py works in folders called cute and blocky, which a real film may be called too"""
        import make
        self.look('S2'); self.look('S6'); clip = os.path.join(self.dir, 'cute', 'generations', 'S2', 'takes', 'take1', 'S2-take1-480p.mp4')
        for w in js.table.NAMES: self.put(os.path.join(self.dir, w, 'brief.md'), '# Our film\n')
        with mock.patch.object(make, 'make') as made: self.assertEqual(make.main(['--films', self.dir, '--only', 'S2']), 2); made.assert_not_called()
        self.assertTrue(os.path.isfile(clip))


if __name__ == '__main__': unittest.main()
