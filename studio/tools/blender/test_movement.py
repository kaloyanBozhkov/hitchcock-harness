"""Offline tests of the movement library's files, tools/blender/movement.py: the shipped ones hold; the file has room for what the later
movements need (a hand on one's own face, feet off the floor, a prop at the mouth, two people); what is wrong with one is said in one
line; and a film's own copy: where it came from, that it is kept, and that a change to it shows.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_movement.py [-v]
Each case has a folder of its own under the studio's scratch.nosync/, HARNESS_LIBRARY pointed at a library in it; it is removed after."""
import json, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import movement as M, style
SCRATCH = os.path.join(style.STUDIO, 'scratch.nosync')
MADE = {'kind': 'built', 'by': 'alma'}
UP = {'at': [0.3, 0.2, 0.4]}
CLIP = {'kind': 'asset', 'source': 'other', 'id': 'ual1/dance', 'url': 'https://quaternius.itch.io/universal-animation-library', 'title': 'Universal Animation Library', 'author': 'Quaternius', 'licence': 'CC0-1.0'}


def one(**more): return {'format': 1, 'name': 'nod', 'version': 1, 'length': 1.0, 'body': 'upper', 'moments': [{'t': 0.3, 'hand': UP}, {'t': 0.6, 'hand': UP}], 'provenance': MADE, **more}


# the hard ones of the plan (#175), as their stories may write them: play() learns them later, the file has to hold them now
LATER = {
    'facepalm': one(name='facepalm', length=2.4, moments=[{'t': 0.5, 'hand': {'on': 'brow', 'elbow': [0.3, 0.6, -0.8]}, 'head': {'nod': 18, 'own': True}, 'spine': {'lean': 6}}, {'t': 1.7, 'hand': {'on': 'brow'}, 'head': {'nod': 24}}],
                    short=[{'t': 0.5, 'hand': {'on': 'mouth', 'with': 'fingers'}, 'head': {'nod': 40, 'own': True}}, {'t': 1.7, 'hand': {'on': 'mouth', 'off': [0, 0.02, 0.1]}}]),
    'jump': one(name='jump', length=1.4, body='either', air=[[0.5, 0.9]], needs=['floor'], moments=[
        {'t': 0.3, 'hips': {'at': [0, -0.05, -0.25], 'lean': 15}, 'hand': {'at': [0.2, -0.5, -0.7]}, 'other': {'at': [0.2, -0.5, -0.7]}},
        {'t': 0.5, 'hips': {'at': [0, 0, 0.05]}, 'foot': {'pitch': 50}, 'other foot': {'pitch': 50}},
        {'t': 0.7, 'hips': {'at': [0, 0, 0.3]}, 'foot': {'at': [0, 0, 0.28], 'pitch': 30, 'turn': 15, 'knee': [0.2, 1, -0.4]}, 'other foot': {'at': [0, -0.05, 0.28], 'pitch': 30}, 'hand': {'at': [0.3, 0.2, 0.8]}, 'other': {'at': [0.3, 0.2, 0.8]}},
        {'t': 0.9, 'hips': {'at': [0, 0, 0]}, 'foot': {'at': [0, 0, 0]}, 'other foot': {'at': [0, 0, 0]}}]),
    'drink': one(name='drink', length=4.0, needs=['prop'], holds=[{'hand': 'hand', 'from': 0.5, 'to': 3.4}], moments=[
        {'t': 0.5, 'hand': {'on': 'prop'}}, {'t': 1.4, 'hand': {'on': 'mouth', 'with': 'prop', 'tip': 0}}, {'t': 1.8, 'hand': {'on': 'mouth', 'with': 'prop', 'tip': 40}, 'head': {'nod': -12}},
        {'t': 3.4, 'hand': {'on': 'prop', 'tip': 0}, 'head': None}]),
    'high-five': one(name='high-five', length=1.6, needs=['partner'], moments=[{'t': 0.4, 'hand': {'at': [0.3, 0.1, 0.6]}}, {'t': 0.7, 'hand': {'on': "partner's hand"}}],
                     partner={'moments': [{'t': 0.45, 'hand': {'at': [0.3, 0.1, 0.6]}}, {'t': 0.7, 'hand': {'on': "partner's hand"}}]}),
    'dance': one(name='dance', body='either', provenance=CLIP, loop=[0.0, 1.0], moments=[{'t': 0.0, 'hips': {'at': [0.1, 0, 0]}}, {'t': 0.5, 'hips': {'at': [-0.1, 0, 0]}}, {'t': 1.0, 'hips': {'at': [0.1, 0, 0]}}])}


class Files(unittest.TestCase):
    def test_the_shipped_ones_hold_and_are_ours_to_give(self):
        names = sorted(os.listdir(M.SHIPPED)); self.assertIn('wave', names)
        for n in names:
            path = os.path.join(M.SHIPPED, n, n + '.json'); data, wrong = M.read(path); self.assertEqual(wrong, [], path)
            p = data['provenance']; self.assertTrue(p['kind'] == 'built' or p['licence'] == 'CC0-1.0', 'the repo is public: %s' % n)

    def test_the_file_has_room_for_what_comes_later(self):
        for n, d in LATER.items(): self.assertEqual(M.problems(d, f'/x/{n}.json'), [])

    def test_what_is_wrong_is_said_in_one_line(self):
        m = lambda *ms: one(moments=list(ms))
        for d, words in ((one(length=None), 'length: a number'), ({k: v for k, v in one().items() if k != 'moments'}, 'moments: missing'), (one(colour=1), 'colour: not a movement key'), (one(format=2), 'a newer one needs a newer app'),
                         (m({'t': 0.3, 'hand': {'on': 'nose'}}), "moments 1.hand.on: one of mouth"), (m({'t': 0.6, 'hand': UP}, {'t': 0.3, 'hand': UP}), 'moments 2.t: 0.3 s is not after'),
                         (m({'t': 3, 'hand': UP}), "past the movement's end"), (m({'hand': UP}), 'moments 1.t: missing'), (m({'t': 0, 'hand': {'at': [0.9, 0.9, 0]}}), 'farther than an arm reaches'),
                         (m({'t': 0, 'hand': {'at': [0, 0, 0]}}), 'at the shoulder itself'), (m({'t': float('nan'), 'hand': UP}), 'moments 1.t: seconds'), (one(**{'in': 0.8, 'out': 0.8}), 'longer than the movement'),
                         (one(holds=[{'from': 0.5, 'to': 0.2}]), 'holds 1.to: 0.2 s is not after'), (m({'t': 0, 'hand': {'wrist': 1}}), 'where?'), (m({'t': 0, 'knee': {}}), 'moments 1.knee: not a part of the body'), (m({'t': 0, 'hips': {'at': [0, 0, 0.1]}}), 'leaves the legs alone'),
                         (m({'t': 0, 'hand': None}), 'none did'), (one(loop=[0.3, 0.5]), "loop: from one moment's time"), (one(loop=[0.3, 0.6], moments=[{'t': 0.3, 'hand': UP}, {'t': 0.6, 'hand': {'at': [0, 0.3, 0]}}]), 'does not close'),
                         (one(feel={'mood': 'smug'}), 'feel.mood: one of happy'), (one(feel={'mood': 'cry', 'much': 2}), 'feel.much: a number'), (one(provenance={'kind': 'asset'}), 'provenance.licence: missing'), (one(partner={'moments': [{'t': 9, 'hand': UP}]}), 'partner.moments 1.t: 9 s is past')):
            wrong = M.problems(d); self.assertTrue(any(words in w for w in wrong), (words, wrong)); self.assertFalse(any('\n' in w for w in wrong))
        self.assertTrue(any('the file is wave.json' in w for w in M.problems(one(), '/x/wave.json')))

    def test_a_loop_closes_by_where_the_body_is(self):
        """what a moment leaves out is as it was, so the second end needn't say the elbow again"""
        a = dict(UP, elbow=[0.4, 0, -1]); self.assertEqual(M.problems(one(loop=[0.3, 0.6], moments=[{'t': 0.3, 'hand': a}, {'t': 0.45, 'hand': {'at': [0, 0.3, 0.3]}}, {'t': 0.6, 'hand': UP}])), [])
        self.assertEqual(M.problems(one(loop=[0.3, 0.6], moments=[{'t': 0.3, 'hand': UP}, {'t': 0.45, 'hand': {'on': 'cheek', 'with': 'fingers', 'off': [0, 0, 0.1]}}, {'t': 0.6, 'hand': UP}])), [], 'back from a touch')


class Copies(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True); self.d = tempfile.mkdtemp(prefix='movement-', dir=SCRATCH); self.addCleanup(shutil.rmtree, self.d, True)
        self.film = os.path.join(self.d, 'film'); os.makedirs(self.film); was = os.environ.get('HARNESS_LIBRARY'); os.environ['HARNESS_LIBRARY'] = os.path.join(self.d, 'library')
        self.addCleanup(lambda: os.environ.pop('HARNESS_LIBRARY') if was is None else os.environ.update(HARNESS_LIBRARY=was))

    def saved(self, n, **more):
        p = os.path.join(M.library_dir(), 'wave', f'v{n}', 'wave.json'); os.makedirs(os.path.dirname(p))
        with open(p, 'w') as fh: json.dump(one(name='wave', version=n, **more), fh)

    def copy(self): return M.read(M.film_file(self.film, 'wave'))[0]

    def test_a_film_keeps_its_copy(self):
        self.assertEqual(M.use(self.film, 'wave')[0], 'written'); first = self.copy(); self.assertEqual((M.problems(first), M.origin(first)), ([], 'app:wave@v1'))
        self.assertEqual(M.use(self.film, 'wave')[0], 'same')
        self.saved(2); self.saved(10); status, words = M.use(self.film, 'Wave'); self.assertEqual(status, 'refused'); self.assertIn('library:wave@v10', words); self.assertEqual(self.copy(), first)
        self.assertEqual(M.use(self.film, 'wave', True)[0], 'replaced'); self.assertEqual(M.origin(self.copy()), 'library:wave@v10')

    def test_one_changed_in_the_film_is_the_films(self):
        M.use(self.film, 'wave'); d = self.copy(); d['length'] = 3.0
        with open(M.film_file(self.film, 'wave'), 'w') as fh: json.dump(d, fh)
        self.assertEqual(M.origin(d), 'film'); status, words = M.use(self.film, 'wave'); self.assertEqual(status, 'refused'); self.assertIn("the film's own", words)

    def test_the_tools_words_and_codes(self):
        tool = lambda *a: (lambda r: (r.returncode, r.stdout + r.stderr))(subprocess.run([sys.executable, os.path.join(HERE, 'movement.py'), *a], capture_output=True, text=True))
        self.assertEqual(tool('check', 'wave')[0], 0); code, out = tool('use', 'wve', '--film', self.film); self.assertEqual(code, 2); self.assertIn('wave', out)
        bad = os.path.join(self.d, 'nod.json')
        with open(bad, 'w') as fh: json.dump(one(length=-1), fh)
        self.assertEqual(tool('check', bad)[0], 1); self.saved(1, length=-1); self.assertEqual(tool('use', 'wave', '--film', self.film)[0], 1); self.assertFalse(os.path.exists(M.film_file(self.film, 'wave')))


if __name__ == '__main__':
    unittest.main()
