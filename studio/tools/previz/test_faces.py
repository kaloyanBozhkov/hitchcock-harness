"""Offline tests of the plain Python of the mouth and the blinks in a beauty run, kit/faces.py (#22): which cue a frame shows,
the shortest hold and the closed mouth outside the lines' sound, on a texture face and a shape-key face, where the blinks go,
and what is refused before anything renders.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_faces.py [-v]
Its folder, under the studio's scratch.nosync/, is removed after (no Blender, no network)."""
import hashlib, itertools, json, os, random, shutil, sys, tempfile, unittest
from types import SimpleNamespace as NS
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from kit import beauty, faces

SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
CUTE = {'mouth': 'texture', 'blink': 'texture', 'shapes': {c: c.lower() for c in 'ABCDEFGHX'}}
BLOCKY = {'mouth': 'texture', 'blink': 'texture', 'shapes': dict(dict.fromkeys('BEFGH', 'half'), A='closed', X='closed', C='open', D='open')}
KEYS = {'mouth': 'shape_keys', 'blink': 'shape_keys', 'blink_key': ['shutL', 'shutR'],
        'shapes': {'A': {}, 'B': 'ee', 'C': {'aa': 0.6}, 'D': 'aa', 'E': 'oh', 'F': 'ou', 'G': {'ee': 0.2, 'ou': 0.1}, 'H': 'ee', 'X': {}}}


def cue_file(letters, sound, fps=24, method='rhubarb', **more):
    """A cue file's data that shows letters, one a frame, its line's sound from and to those frames (0 the first)"""
    runs, f = [], 0
    for v, g in itertools.groupby(letters):
        n = len(list(g)); runs.append({'start': f / fps, 'end': (f + n) / fps, 'value': v}); f += n
    return dict({'fps': fps, 'frames': len(letters), 'mode': 'visemes', 'method': method, 'cues': runs,
                 'lines': [{'id': 'V01', 'sound': [a / fps, b / fps]} for a, b in sound]}, **more)


def runs(values): return [(v, len(list(g))) for v, g in itertools.groupby(values)]


class Mouth(unittest.TestCase):
    def test_a_frame_shows_the_cue_at_its_middle(self):
        cues = [{'start': 0, 'end': 0.05, 'value': 'X'}, {'start': 0.05, 'end': 0.07, 'value': 'B'}, {'start': 0.07, 'end': 0.075, 'value': 'C'},
                {'start': 0.075, 'end': 0.25, 'value': 'D'}]                                # C lies between two frames' middles
        self.assertEqual(faces.letters(cues, 24), list('XBDDDD'))
        middles = [next(c['value'] for c in cues if c['start'] <= (f + 0.5) / 24 < c['end']) for f in range(6)]
        self.assertEqual(faces.letters(cues, 24), middles)

    def test_no_shape_is_shorter_than_the_hold(self):
        for want, hold, shown in (('XXDDDDXX', 2, 'XXDDDDXX'), ('XXDDBDDXX', 2, 'XXDDDDDXX'), ('XXXDDDDBDDDDXXX', 3, 'XXXDDDDDDDDDXXX'),
                                  ('DDDD', 9, 'DDDD')):                                     # a scene shorter than the hold
            with self.subTest(want=want, hold=hold):
                self.assertEqual(''.join(faces.held(list(want), 'X', [True] * len(want), hold)), shown)
        R = random.Random(4)
        for _ in range(40):
            want = [R.choice('XABCD') for _ in range(30)]; may = [6 <= f < 24 and f not in (14, 15, 16) for f in range(30)]
            for hold in (1, 2, 3):
                got = faces.held(want, 'X', may, hold)
                self.assertTrue(all(n >= hold for _, n in runs(got)))
                self.assertTrue(all(g == 'X' for g, m in zip(got, may) if not m))           # shut whenever no line sounds
        self.assertEqual(faces.held(want, 'X', [True] * 30, 1), want)

    def test_pressed_lips_are_kept(self):
        """a heard m, b or p of one frame takes one from its neighbour; a loudness A, any quiet moment, goes: no flapping"""
        said = 'XXDDDDADDDDXX'
        for method, there in (('rhubarb', True), ('loudness', False)):
            _, shown = faces.play(CUTE, cue_file(said, [(2, 11)], method=method), 24, len(said), 2)
            self.assertEqual('a' in shown, there, method)
            self.assertEqual([n for v, n in runs(shown) if v == 'a'], [2] if there else [])

    def test_each_face_shows_its_own_shapes(self):
        said = 'XXXXFFDDDDDEEEXXXXXX'; C = cue_file(said, [(4, 14)])
        for face in (CUTE, BLOCKY, KEYS):
            letters, shown = faces.play(face, C, 24, len(said), 2)
            self.assertEqual(letters, list(said))
            self.assertEqual(shown, [face['shapes'][c] for c in said])
            self.assertEqual(faces.play(face, None, 24, 9, 2), (['X'] * 9, [face['shapes']['X']] * 9))       # no line: at rest
        self.assertEqual([faces.mix(KEYS['shapes'][c]) for c in 'DCX'], [{'aa': 1.0}, {'aa': 0.6}, {}])

    def test_a_cue_outside_the_sound_shows_nothing(self):
        _, shown = faces.play(CUTE, cue_file('DDDDDDDDDDDD', [(3, 9)]), 24, 12, 2)
        self.assertEqual(shown, ['x'] * 3 + ['d'] * 6 + ['x'] * 3)

    def test_changes(self):
        self.assertEqual(faces.changes([0, 0, 1, 1, 1, 0]), [(1, 0), (3, 1), (6, 0)])


class Blinks(unittest.TestCase):
    LONG = 24 * 60

    def test_spacing_and_seed(self):
        for seed in range(20):
            at = faces.blinks('S1 %d' % seed, 24, [0.0] * self.LONG)
            self.assertEqual(at, faces.blinks('S1 %d' % seed, 24, [0.0] * self.LONG))
            gaps = [b - a for a, b in zip(at, at[1:])]
            self.assertTrue(all(72 <= g <= 144 for g in gaps), gaps)
            self.assertGreater(len(set(gaps)), 3)                                              # not a metronome
            self.assertTrue(at[0] > 12 and at[-1] <= self.LONG - 6 - 3 + 1)
        self.assertNotEqual(faces.blinks('S1 A', 24, [0.0] * self.LONG), faces.blinks('S2 A', 24, [0.0] * self.LONG))

    def test_off_the_stressed_words(self):
        R = random.Random(1); said = []
        while len(said) < self.LONG: said += R.choice('CD') * R.randint(4, 14) + R.choice('ABEFG') * R.randint(3, 8) + 'X' * R.choice((0, 0, 5))
        said = said[:self.LONG]; at = faces.blinks('S1 A', 24, faces.strains(said))
        self.assertGreater(len(at), 9)
        self.assertFalse([f for b in at for f in range(b, b + 3) if said[f - 1] in 'CD'])

    def test_not_over_a_cut(self):
        cuts = list(range(25, self.LONG, 24)); at = faces.blinks('S1 A', 24, faces.strains(['X'] * self.LONG, cuts))
        self.assertFalse([b for b in at for c in cuts if b < c < b + 3])

    def test_not_with_another_character(self):
        strain = [0.0] * self.LONG; a = faces.blinks('S1 A', 24, strain); taken = {f for b in a for f in range(b - 6, b + 9)}
        for seed in range(20):
            self.assertFalse([f for b in faces.blinks(seed, 24, strain, taken) for f in range(b, b + 3) if f in taken])
        self.assertEqual(faces.blinks('S1 A', 24, strain, set(range(self.LONG + 1))), [])     # nowhere is free: none, and it ends

    def test_a_short_scene(self):
        self.assertEqual(faces.blinks('S1 A', 24, [0.0] * 10), [])


class Files(unittest.TestCase):
    """spoken(): the scene's cue files, or why it must not render"""
    LINES = [{'who': 'BAKER', 'text': 'Not again.', 't': [0.5, 1.25]}]

    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='faces-', dir=SCRATCH); os.makedirs(os.path.join(self.d, 'blender'))
        self.B = NS(gen='S1', folder=self.d, fps=24, frames=48, lines=self.LINES,
                    models={'BAKER': dict(cid='C01', version=4, data={'face': CUTE}, meshes=[])})
        with open(os.path.join(self.d, 'blender', 'S1-dialogue.wav'), 'wb') as fh: fh.write(b'sound')
        self.track = {'fps': 24, 'frames': 48, 'wav': 'S1-dialogue.wav', 'lines': [dict(self.LINES[0], character='C01', id='V01')]}
        self.cues = cue_file('X' * 12 + 'D' * 18 + 'X' * 18, [(12, 30)], character='C01', wav_sha1=hashlib.sha1(b'sound').hexdigest())
        self.write('S1-dialogue.json', self.track); self.write('S1-mouth-C01.json', self.cues)

    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)

    def write(self, name, data):
        with open(os.path.join(self.d, 'blender', name), 'w') as fh: json.dump(data, fh)

    def refused(self, *words):
        with self.assertRaises(beauty.Refused) as e: faces.spoken(self.B)
        for w in words: self.assertIn(w, str(e.exception))

    def test_read(self):
        self.assertEqual(faces.spoken(self.B), ({'BAKER': self.cues}, set()))
        self.B.lines = []
        self.assertEqual(faces.spoken(self.B), ({}, set()))                                 # no line: no file is asked for

    def test_speech_without_its_files(self):
        os.remove(os.path.join(self.d, 'blender', 'S1-mouth-C01.json'))
        self.refused('BAKER speaks and has no mouth cues (S1-mouth-C01.json)', 'lipsync.py --id S1')
        os.remove(os.path.join(self.d, 'blender', 'S1-dialogue.json'))
        self.refused('the scene has 1 line and no dialogue track', 'dialogue.py --id S1')

    def test_files_of_another_scene_as_it_was(self):
        self.write('S1-mouth-C01.json', dict(self.cues, wav_sha1='0' * 40)); self.refused('not this dialogue track\'s')
        self.write('S1-mouth-C01.json', dict(self.cues, frames=60)); self.refused('not this dialogue track\'s')
        for change in ({'t': [0.6, 1.25]}, {'text': 'Again.'}, {'who': 'ANNA'}):
            self.write('S1-dialogue.json', dict(self.track, lines=[dict(self.track['lines'][0], **change)])); self.refused('made for other lines')
        self.write('S1-dialogue.json', dict(self.track, frames=60)); self.refused('made for other lines')

    def test_a_speaker_without_a_mouth(self):
        for face in (None, {'mouth': 'none', 'blink': 'none'}):
            self.B.models['BAKER']['data'] = {'face': face}; self.refused('BAKER speaks, and its model C01 v4 has no mouth')

    def test_two_figures_with_one_model(self):
        """each says its own lines and rests in the other's, from one cue file or from two; a line that names neither is the first's"""
        baker = self.B.models['BAKER']; self.B.models = {'BAKER': baker, 'TWIN': baker}
        self.assertEqual(list(faces.spoken(self.B)[0]), ['BAKER'])                          # the twin has no line
        self.B.lines = [self.LINES[0], {'who': 'TWIN', 'text': 'Again.', 't': [1.25, 1.5]}]
        cues = cue_file('X' * 12 + 'D' * 24 + 'X' * 12, [(12, 30), (30, 36)], character='C01', wav_sha1=self.cues['wav_sha1']); cues['lines'][1]['id'] = 'V02'
        for cid in ('C01', 'C02'):                                                          # C02: a voice of its own, on C01's model
            self.write('S1-dialogue.json', dict(self.track, lines=self.track['lines'] + [dict(self.B.lines[1], character=cid, id='V02')]))
            self.write('S1-mouth-C01.json', cues); self.write('S1-mouth-C02.json', dict(cues, character='C02'))
            got, off = faces.spoken(self.B); self.assertEqual((sorted(got), off), (['BAKER', 'TWIN'], set()))
            self.assertEqual(got['TWIN']['character'], cid)
            play = lambda tag: ''.join(faces.play(CUTE, got[tag], 24, 48, 2)[1])
            self.assertEqual((play('BAKER'), play('TWIN')), ('x' * 12 + 'd' * 18 + 'x' * 18, 'x' * 30 + 'd' * 6 + 'x' * 12))
        self.B.models = {'OTHER': baker, 'TWO': baker}
        self.assertEqual(list(faces.spoken(self.B)[0]), ['OTHER'])

    def test_a_voice_off_screen(self):
        self.B.models = {}
        self.assertEqual(faces.spoken(self.B), ({}, {'BAKER'}))


if __name__ == '__main__':
    unittest.main()
