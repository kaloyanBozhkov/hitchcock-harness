"""Offline tests of the plain Python of the mouth and the blinks in a beauty run, kit/faces.py (#22): which cue a frame shows,
the shortest hold and the closed mouth outside the lines' sound, on a texture face and a shape-key face, where the blinks go,
what is refused before anything renders, and the keys apply() sets, read back from stand-ins for Blender's objects.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_faces.py [-v]
Its folder, under the studio's scratch.nosync/, is removed after (no Blender, no network)."""
import contextlib, hashlib, io, itertools, json, os, random, shutil, subprocess, sys, tempfile, unittest
from types import SimpleNamespace as NS
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from kit import beauty, faces, moods

SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
CUTE = {'mouth': 'texture', 'blink': 'texture', 'shapes': {c: c.lower() for c in 'ABCDEFGHX'}}
BLOCKY = {'mouth': 'texture', 'blink': 'texture', 'shapes': dict(dict.fromkeys('BEFGH', 'half'), A='closed', X='closed', C='open', D='open')}
MOODY = dict(CUTE, moods={m: {'mouth': m, 'open': m + '-open', 'eyes': 'up' if m == 'laugh' else 'open'} for m in moods.MOODS})
TALKS = dict(MOODY, moods=dict(MOODY['moods'], sad=dict(MOODY['moods']['sad'], shapes=dict({c: c.lower() for c in 'BEFGH'}, A='sad', B='sad-b', C='sad-c', D='sad-open'))))
KEYS = {'mouth': 'shape_keys', 'blink': 'shape_keys', 'blink_key': ['shutL', 'shutR'],
        'shapes': {'A': {}, 'B': 'ee', 'C': {'aa': 0.6}, 'D': 'aa', 'E': 'oh', 'F': 'ou', 'G': {'ee': 0.2, 'ou': 0.1}, 'H': 'ee', 'X': {}}}


SOUND = hashlib.sha1(b'sound').hexdigest()


def cue_file(letters, sound, fps=24, method='rhubarb', **more):
    """A cue file's data that shows letters, one a frame, its line's sound from and to those frames (0 the first)"""
    runs, f = [], 0
    for v, g in itertools.groupby(letters):
        n = len(list(g)); runs.append({'start': f / fps, 'end': (f + n) / fps, 'value': v}); f += n
    return dict({'fps': fps, 'frames': len(letters), 'mode': 'visemes', 'method': method, 'character': 'C01', 'cues': runs,
                 'lines': [{'id': 'V%02d' % i, 'sha1': SOUND, 'sound': [a / fps, b / fps], 'method': method} for i, (a, b) in enumerate(sound, 1)]}, **more)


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
        for said, hold in (('BBBEEADDCCC', 2), ('BBBEEADDCCC', 3), ('EEADD', 2), ('BBBAEEAFFF', 2)):      # between short shapes too
            _, shown = faces.play(CUTE, cue_file(said, [(0, len(said))]), 24, len(said), hold)
            self.assertEqual({v for v, c in zip(shown, said) if c == 'A'}, {'a'}, (said, hold, shown))
            self.assertTrue(all(n >= hold for _, n in runs(shown)))

    def test_lines_cued_in_two_ways(self):
        """in a file of mixed methods each line's own says what its A is"""
        C = cue_file('XXDDDDADDDDXXXDDDDADDDDXX', [(2, 11), (14, 23)], method='mixed'); C['lines'][0]['method'], C['lines'][1]['method'] = 'loudness', 'rhubarb'
        _, shown = faces.play(CUTE, C, 24, 25, 2)
        self.assertEqual(('a' in shown[:12], 'a' in shown[12:]), (False, True))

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


class Feels(unittest.TestCase):
    """feel()'s calls, and how strong each mood is at a moment (kit/moods.py)"""
    def at(self, t, *calls): return {m: round(v, 3) for m, v in moods.strengths([moods.call('A', *c) for c in calls], t).items()}

    def test_the_moods_are_the_styles(self):
        sys.path.insert(0, os.path.join(STUDIO, 'tools', 'blender')); import style
        self.assertEqual(moods.MOODS, style.MOODS)

    def test_in_and_out(self):
        for t, v in ((0.9, {}), (1.0, {}), (1.125, {'sad': 0.5}), (1.25, {'sad': 1.0}), (2.75, {'sad': 1.0}), (2.875, {'sad': 0.5}), (3.0, {}), (9, {})):
            self.assertEqual(self.at(t, ('sad', 1, 3)), v, t)
        self.assertEqual([self.at(t, ('sad', 0, 1, 1, (0, 0))) for t in (0, 0.99, 1)], [{'sad': 1.0}, {'sad': 1.0}, {}])       # there on the first frame
        self.assertEqual(self.at(1.05, ('sad', 1, 1.1)), {'sad': 1.0})                      # too short for both: half each

    def test_how_much(self):
        grows = ('sad', 0, 10, [(2, 0.2), (4, 1.0)], 0)
        self.assertEqual([self.at(t, grows)['sad'] for t in (0, 2, 3, 4, 9)], [0.2, 0.2, 0.6, 1.0, 1.0])

    def test_from_one_to_the_next(self):
        """no way back through rest between two that touch, in whichever order they are called"""
        for calls in ((('happy', 0, 3), ('angry', 3, 6)), (('angry', 3, 6), ('happy', 0, 3)), (('happy', 0, 3.1), ('angry', 3, 6))):
            for t in (2.9, 3.0, 3.05, 3.125, 3.2, 3.25, 5): self.assertAlmostEqual(sum(self.at(t, *calls).values()), 1.0, 2, (calls, t))
            self.assertEqual([self.at(t, *calls) for t in (3.0, 3.125, 3.25)], [{'happy': 1.0}, {'happy': 0.5, 'angry': 0.5}, {'angry': 1.0}])
        self.assertEqual(self.at(3.1, ('happy', 0, 3), ('angry', 4, 6)), {})

    def test_the_later_call_wins(self):
        self.assertEqual([self.at(t, ('sad', 0, 9), ('laugh', 3, 5)) for t in (2, 4, 6)], [{'sad': 1.0}, {'laugh': 1.0}, {'sad': 1.0}])
        self.assertEqual(self.at(4, ('laugh', 3, 5), ('sad', 0, 9)), {'sad': 1.0})
        self.assertEqual(self.at(4, ('sad', 0, 9), ('laugh', 3, 5, 0.3)), {'laugh': 0.3})   # a little of it, not a little more

    def test_what_it_cannot_mean(self):
        for bad in (('glad', 0, 1), ('sad', 2, 1), ('sad', 0, 1, 2), ('sad', 0, 1, []), ('sad', 0, 1, [(1, 0), (1, 1)]), ('sad', 0, 1, 1, -1), ('sad', 0, 1, (3, 1)), ('sad', 0, 1, None), ('sad', 0, 1, 1, None), ('sad', 0, 1, 1, (0, 0, 0)),
                    (['sad'], 0, 1), ('sad', float('nan'), 1), ('sad', 'now', 1), ('sad', 0, 1, [(0, 'all')])):
            with self.subTest(bad=bad), self.assertRaises(ValueError): moods.call('A', *bad)

    def test_feel_writes_down_what_the_take_keeps(self):
        """in the scene, and from there in the take's JSON: all of it in a previz, in a beauty run what shows. And what it says to whoever runs it"""
        pin = lambda has: dict(cid='C01', version=4, data={'face': {'moods': dict.fromkeys(has)}} if has else {'face': None}); pins = {'BAKER': pin(('sad', 'angry')), 'ANNA': pin(())}      # (made before there was a cry)
        def run(level):
            scene = {}; out = io.StringIO(); core = NS(S=NS(sc=scene, film=None)); cast = NS(pinned=lambda film, who: pins.get(who), beauty=lambda: level); moods._reset()
            with mock.patch.dict(sys.modules, {'kit.core': core, 'kit.figures': NS(fig_name=lambda who: who), 'kit.cast': cast}), mock.patch('kit.cast', cast, create=True), contextlib.redirect_stdout(out):
                for who, mood in (('BAKER', 'sad'), ('BAKER', 'angry'), ('BAKER', 'laugh'), ('ANNA', 'sad'), ('BEN', 'sad'), ('BEN', 'angry'), ('BAKER', 'cry')): moods.feel(who, mood, 1, 2)
                with self.assertRaises(SystemExit): moods.feel('BAKER', 'glad', 1, 2)
            moods._reset(); return scene, out.getvalue().splitlines()
        (scene, said), (_, draft) = run(None), run('draft'); names = lambda R: [(c['who'], c['mood']) for c in R.get('feels', [])]
        self.assertEqual(names(moods.record(scene)), [('BAKER', 'sad'), ('BAKER', 'angry'), ('BAKER', 'laugh'), ('ANNA', 'sad'), ('BEN', 'sad'), ('BEN', 'angry'), ('BAKER', 'cry')])
        self.assertEqual(names(moods.record(scene, {k: pins[k] for k in pins})), [('BAKER', 'sad'), ('BAKER', 'angry'), ('BAKER', 'sad')]); self.assertEqual(moods.record({}), {})
        self.assertEqual([[w in l for w in ('finished take', 'WARN', 'grey figure has')] for l in said], [[True, False, False], [False, True, False], [False, True, False], [False, False, True], [False] * 3])
        self.assertIn('has no "cry" yet, so it looks sad', said[-1]); self.assertIn('C01 v4 has no "laugh"', said[1]); self.assertEqual(draft, said[1:])

    def test_a_face_from_before_the_tears(self):
        """the scene says how it gets them; not of one that has them, nor of one face.py found no place on"""
        with tempfile.TemporaryDirectory() as d:
            model = lambda cry, **more: dict(cid='C01', version=4, dir=d, data={'face': {'moods': {'cry': cry}}}, **more); said = io.StringIO(); core = NS(S=NS(sc={}, film=None)); cast = NS(pinned=lambda film, who: model({}), beauty=lambda: None)
            self.assertEqual((moods.dry(model({'tears': True})), moods.dry(model({}))), (False, True)); moods._reset()
            with mock.patch.dict(sys.modules, {'kit.core': core, 'kit.figures': NS(fig_name=lambda who: who), 'kit.cast': cast}), mock.patch('kit.cast', cast, create=True), contextlib.redirect_stdout(said): moods.feel('BAKER', 'cry', 1, 2)
            moods._reset(); self.assertIn('C01 v4 has no tears', said.getvalue()); self.assertIn('face.py --again for tears', said.getvalue()); os.makedirs(os.path.join(d, 'check'))
            for told, dry in (({'moods': {'brows': {}}}, True), ({'moods': {'tears': {'mode': 'none'}}}, False)):
                with open(os.path.join(d, 'check', 'face.json'), 'w') as fh: json.dump(told, fh)
                self.assertEqual(moods.dry(model({})), dry)

    def test_the_mouth(self):
        """the mood's own at rest and on the open letters, in every pause too; the hold and the rest of the letters as ever"""
        said = 'XXXXDDDDEEEEXXXXAAHHDDXXXX'; n = len(said); C = cue_file(said, [(4, 22)])
        _, shown = faces.play(MOODY, C, 24, n, 2, ['sad'] * n)
        self.assertEqual(shown, [{'X': 'sad', 'D': 'sad-open', 'H': 'sad-open'}.get(c, c.lower()) for c in said])
        said_ = 'XXXXDDDDBBBBAACCCCEEEEXXXX'; _, shown = faces.play(TALKS, cue_file(said_, [(4, 22)]), 24, n, 2, ['sad'] * n)            # the letters it has a shape of its own for
        self.assertEqual(shown, [{'X': 'sad', 'A': 'sad', 'B': 'sad-b', 'C': 'sad-c', 'D': 'sad-open'}.get(c, c.lower()) for c in said_])
        _, shown = faces.play(MOODY, C, 24, n, 2, ['happy'] * 6 + [None] * (n - 6))
        self.assertEqual(shown, ['happy'] * 4 + ['happy-open'] * 2 + [c.lower() for c in said[6:]])
        self.assertEqual(faces.play(CUTE, C, 24, n, 2, ['sad'] * n), faces.play(CUTE, C, 24, n, 2))        # a face without moods


class Shut(unittest.TestCase):
    def test_eyes_that_stay_shut(self):
        calls = [dict(who='A', t0=0.5, t1=1.0), dict(who='B', t0=0.0, t1=2.0)]; got = moods.shut_frames(calls, 'A', 24, 48)
        self.assertEqual([f for f, s in enumerate(got, 1) if s], list(range(13, 25))); self.assertEqual(sum(moods.shut_frames(calls, 'C', 24, 48)), 0)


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
        for n in (72, 96, 120):                                                                # 3 s or more: one at least, in the pause
            strain = faces.strains('E' * 40 + 'X' * 5 + 'E' * (n - 45))
            with mock.patch.object(faces, 'LEAST', 99): drawn = [faces.blinks(seed, 24, strain) for seed in range(60)]
            self.assertIn([], drawn)                                                           # (the spacing alone gives some none)
            for seed, at in enumerate(drawn):
                got = faces.blinks(seed, 24, strain); self.assertEqual(got, at or got)
                self.assertTrue(got[0] in (41, 42, 43) if not at else 13 <= got[0] <= n - 8, (n, seed, got))
        self.assertEqual(faces.blinks('S1 A', 24, [0.0] * 72, set(range(73))), [])


class Case(unittest.TestCase):
    """a film folder with one line of 1.5 s, its dialogue track and its cues, and the scene (B) that says it"""
    LINES = [{'who': 'BAKER', 'text': 'Not again.', 't': [0.5, 1.25]}]

    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='faces-', dir=SCRATCH); os.makedirs(os.path.join(self.d, 'blender'))
        self.B = NS(gen='S1', folder=self.d, fps=24, frames=48, lines=self.LINES, style={'materials': {'texture_filter': 'Linear'}, 'face': {'min_hold_frames': 2, 'blink': True}},
                    models={'BAKER': dict(cid='C01', version=4, data={'face': CUTE}, meshes=[])})
        for name in ('S1-dialogue.wav', 'V01.wav', 'V02.wav'): self.write(name, b'sound')
        self.track = {'fps': 24, 'frames': 48, 'wav': 'S1-dialogue.wav', 'lines': [self.line(self.LINES[0], 'V01')]}
        self.cues = cue_file('X' * 12 + 'D' * 18 + 'X' * 18, [(12, 30)], wav_sha1=SOUND)
        self.write('S1-dialogue.json', self.track); self.write('S1-mouth-C01.json', self.cues)

    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)

    def line(self, said, id, character='C01'): return dict(said, id=id, character=character, sha1=SOUND, file='blender/%s.wav' % id)

    def write(self, name, data):
        with open(os.path.join(self.d, 'blender', name), 'wb') as fh: fh.write(data if isinstance(data, bytes) else json.dumps(data).encode())

    def spoken(self): return faces.spoken(self.B, self.d)

    def refused(self, *words):
        with self.assertRaises(beauty.Refused) as e: self.spoken()
        for w in words: self.assertIn(w, str(e.exception))


class Files(Case):
    """spoken(): the scene's cue files, or why it must not render"""
    def test_read(self):
        self.assertEqual(self.spoken(), ({'BAKER': self.cues}, set()))
        self.B.lines = [dict(self.LINES[0], id='V01')]; self.assertEqual(list(self.spoken()[0]), ['BAKER'])
        self.B.lines = []
        self.assertEqual(self.spoken(), ({}, set()))                                        # no line: no file is asked for

    def test_speech_without_its_files(self):
        os.remove(os.path.join(self.d, 'blender', 'S1-mouth-C01.json'))
        self.refused('BAKER speaks and has no mouth cues (S1-mouth-C01.json)', 'lipsync.py --id S1')
        os.remove(os.path.join(self.d, 'blender', 'S1-dialogue.json'))
        self.refused('the scene has 1 line and no dialogue track', 'dialogue.py --id S1')

    def test_files_of_another_scene_as_it_was(self):
        self.write('S1-mouth-C01.json', dict(self.cues, wav_sha1='0' * 40)); self.refused('not this dialogue track\'s')
        self.write('S1-mouth-C01.json', dict(cue_file('X' * 60, []), wav_sha1=SOUND)); self.refused('not this dialogue track\'s')
        for change in ({'t': [0.6, 1.25]}, {'text': 'Again.'}, {'who': 'ANNA'}):
            self.write('S1-dialogue.json', dict(self.track, lines=[dict(self.track['lines'][0], **change)])); self.refused('made for other lines')
        self.write('S1-dialogue.json', dict(self.track, frames=60)); self.refused('made for other lines')
        self.write('S1-dialogue.json', self.track); self.B.lines = [dict(self.LINES[0], id='V07')]; self.refused('made for other lines')

    def test_cues_that_miss_a_line(self):
        """a line renumbered, recorded again, or moved to a character who has cues for another one"""
        for change in ({'id': 'V07'}, {'sha1': '0' * 40}):
            self.write('S1-mouth-C01.json', dict(self.cues, lines=[dict(self.cues['lines'][0], **change)]))
            self.refused('BAKER\'s mouth cues (S1-mouth-C01.json) are not this dialogue track\'s', 'lipsync.py --id S1 again')
        more = {'who': 'BAKER', 'text': 'Again.', 't': [1.25, 1.5]}; self.B.lines = self.LINES + [more]
        self.write('S1-dialogue.json', dict(self.track, lines=self.track['lines'] + [self.line(more, 'V02')]))
        self.write('S1-mouth-C01.json', self.cues); self.refused('not this dialogue track\'s')

    def test_a_line_recorded_again(self):
        self.write('V01.wav', b'another take'); self.refused('V01 (blender/V01.wav) is not the recording the dialogue track was made from', 'dialogue.py --id S1')
        os.remove(os.path.join(self.d, 'blender', 'V01.wav')); self.refused('V01 (blender/V01.wav) is not the recording')

    def test_broken_files(self):
        for bad in (b'{"cues": [', dict(self.cues, cues=self.cues['cues'][:-1]), dict(self.cues, cues=[dict(c, value='Q') for c in self.cues['cues']]),
                    {k: v for k, v in self.cues.items() if k != 'lines'}, [1]):
            self.write('S1-mouth-C01.json', bad); self.refused('S1-mouth-C01.json cannot be read as it should: run tools/blender/lipsync.py --id S1 again')
        self.write('S1-dialogue.json', {'fps': 24}); self.refused('S1-dialogue.json cannot be read as it should: run tools/blender/dialogue.py')

    def test_a_speaker_without_a_mouth(self):
        for face in (None, {'mouth': 'none', 'blink': 'none'}):
            self.B.models['BAKER']['data'] = {'face': face}; self.refused('BAKER speaks, and its model C01 v4 has no mouth')
        self.B.models['BAKER']['data'] = {'face': {'mouth': 'bone', 'blink': 'none'}}; self.refused('BAKER speaks', 'is a jaw bone, which is not played yet')

    def two_lines(self, cid):
        """BAKER and TWIN, both with C01's model, a line each: TWIN's voice is cid"""
        baker = self.B.models['BAKER']; self.B.models = {'BAKER': baker, 'TWIN': dict(baker)}
        self.B.lines = [self.LINES[0], {'who': 'TWIN', 'text': 'Again.', 't': [1.25, 1.5]}]
        cues = cue_file('X' * 12 + 'D' * 24 + 'X' * 12, [(12, 30), (30, 36)], wav_sha1=SOUND)
        self.write('S1-dialogue.json', dict(self.track, lines=self.track['lines'] + [self.line(self.B.lines[1], 'V02', cid)]))
        self.write('S1-mouth-C01.json', cues if cid == 'C01' else dict(cues, lines=cues['lines'][:1]))
        self.write('S1-mouth-C02.json', dict(cues, character='C02', lines=cues['lines'][1:]))

    def test_two_figures_with_one_model(self):
        """each says its own lines and rests in the other's, from one cue file or from two; a line that names neither is the first's"""
        baker = self.B.models['BAKER']; self.B.models = {'BAKER': baker, 'TWIN': baker}
        self.assertEqual(list(self.spoken()[0]), ['BAKER'])                                 # the twin has no line
        self.B.models = {'OTHER': baker, 'TWO': baker}; self.assertEqual(list(self.spoken()[0]), ['OTHER'])
        self.B.models = {'BAKER': baker}
        for cid in ('C01', 'C02'):                                                          # C02: a voice of its own, on C01's model
            self.two_lines(cid); got, off = self.spoken(); self.assertEqual((sorted(got), off), (['BAKER', 'TWIN'], set()))
            self.assertEqual(got['TWIN']['character'], cid)
            play = lambda tag: ''.join(faces.play(CUTE, got[tag], 24, 48, 2)[1])
            self.assertEqual((play('BAKER'), play('TWIN')), ('x' * 12 + 'd' * 18 + 'x' * 18, 'x' * 30 + 'd' * 6 + 'x' * 12))

    def test_a_voice_off_screen(self):
        self.B.models = {}
        self.assertEqual(self.spoken(), ({}, {'BAKER'}))


class Keyed(dict):
    """a stand-in for what Blender keys: a mesh object (its custom properties) or a shape key (its value), the keys it was given
    ({path: [[frame, value, interpolation]]}) kept on owner, as Blender keeps a shape key's on the block of them all"""
    def __init__(self, owner=None, path='', **props):
        super().__init__(props); self.name = props.get('name'); self.keys_on = {} if owner is None else owner.keys_on; self.path = path; self.value = 0.0; self.data = NS(shape_keys=None)

    def __bool__(self): return True                 # as Blender's things are, empty or not

    def keyframe_insert(self, path, frame):
        self.keys_on.setdefault(self.path + path, []).append([frame, self.value if path == 'value' else self[path[2:-2]], 'BEZIER'])

    def at(self, path, frame):
        """what the keys give at a frame; every key at or before it, and the one after, must hold"""
        keys = sorted(self.keys_on.get(self.path + path, []), key=lambda k: k[0]); before = [k for k in keys if k[0] <= frame]
        assert before and all(k[2] == 'CONSTANT' for k in before), (path, frame, keys)
        return before[-1][1]


class Blocks(dict):
    """a stand-in for a mesh's shape keys: by name, and in their order"""
    def __getitem__(self, i): return list(self.values())[i] if isinstance(i, slice) else super().__getitem__(i)


class Part(dict):
    """a mesh of a face: its marks, its shape keys"""
    def __init__(self, keys=None, **marks): super().__init__(marks); self.data = NS(shape_keys=keys)
    def update_tag(self): pass


class Wear(unittest.TestCase):
    def test_a_still_that_cries(self):
        """its tears as they run, on either kind of face; gone with the mood"""
        for face in ({'moods': {'cry': {'mouth': 'x', 'open': 'x', 'eyes': 'open', 'tears': True}, 'sad': {'mouth': 'x', 'open': 'x', 'eyes': 'open'}}},
                     {'mouth': 'shape_keys', 'shapes': dict.fromkeys('ABCDEFGHX', {}), 'moods': {m: dict(brows={}, lids={}, mouth={}, talk={}, eyes='open', **t) for m, t in (('cry', {'tears': True}), ('sad', {}))}}):
            parts = [Part(NS(key_blocks=[], update_tag=lambda: None), hh_face=k, hh_tear=0, hh_still=s) for k, s in (('tear-l', 54), ('tear-r', 45))]
            for mood, seen in (('cry', [54, 45]), ('sad', [0, 0]), ('cry', [54, 45]), (None, [0, 0])): faces.wear(face, parts, mood); self.assertEqual([o['hh_tear'] for o in parts], seen, mood)

    def test_a_still_in_a_mood(self):
        """the patches with every mood and never at rest; the lids or the laughing eyes, never both; one pose of the brows"""
        face = {'moods': {m: {'mouth': m, 'open': m + '-open', 'eyes': 'up' if m == 'laugh' else 'open'} for m in ('sad', 'laugh')}}
        class Mesh(dict):
            def __init__(self, kind, keys=(), **props):
                super().__init__(props, hh_face=kind); self.data = NS(shape_keys=NS(key_blocks=Blocks({k: NS(name=k, value=0.0, data=[NS(co=(0, 0, 1.1)), NS(co=(0, 0, 1.3))]) for k in keys}), update_tag=lambda: None) if keys else None)
            def update_tag(self): pass
        M = {k: Mesh(k, ('closed',)) for k in ('lids', 'smile', 'cover')}; M['mouth'] = Mesh('mouth', hh_images=['x', 'sad', 'sad-open', 'laugh', 'laugh-open']); M['brows'] = Mesh('brows', ('Basis', 'own', 'sad', 'laugh'))
        def look(*a, **k): faces.wear(face, M.values(), *a, **k); return [M['mouth']['hh_mouth']] + [M[p]['hh_blink'] for p in ('lids', 'smile', 'cover')] + [[kb.name for kb in M['brows'].data.shape_keys.key_blocks.values() if kb.value]]
        for args, shut, seen in (((None,), False, [0, 0, 0, 0, []]), (('sad',), False, [1, 0, 0, 1, ['sad']]), (('sad', True), True, [2, 1, 0, 1, ['sad']]),
                                 (('laugh',), True, [3, 0, 1, 1, ['laugh']]), ((None,), True, [0, 1, 0, 1, ['own']])):
            self.assertEqual(look(*args, shut=shut), seen, (args, shut))
        M['lids'].data.shape_keys.key_blocks['closed'].data[1].co = (0, 0, 1.0); self.assertEqual(look(None, shut=True), [0, 1, 0, 0, []])        # lids under the brows


class Scene(Case):
    """apply(): what the whole scene shows on each frame, read back from the keys"""
    def figure(self, face):
        """a model's meshes: a body with shape keys (one that no record names), a second mesh with some of them, a card and lids"""
        meshes = [Keyed(), Keyed(), Keyed(hh_face='mouth', hh_images=['x', 'a', 'd'], hh_mouth=0), Keyed(hh_face='lids', hh_blink=0)]
        for o, names in zip(meshes, (('aa', 'ee', 'oh', 'ou', 'shutL', 'shutR', 'other'), ('aa', 'shutR'))):
            ks = Keyed(); ks.key_blocks = {n: Keyed(owner=ks, path=n + '.') for n in names}; o.data = NS(shape_keys=ks)
        return dict(cid='C01', version=4, data={'face': face}, meshes=meshes)

    def play(self, *cuts, feels=(), shut=()):
        def set_interp(idb, kind):
            for keys in idb.keys_on.values():
                for k in keys: k[2] = kind
        starts = [0.0, *cuts]
        core = NS(F=lambda t: int(round(t * 24)) + 1, S=NS(film_dir=self.d, sc={'feels': json.dumps(feels), **({'eyes_shut': json.dumps(shut)} if shut else {})}), set_interp=set_interp)
        cams = NS(PLAN=[(str(i), i, t, t + 1) for i, t in enumerate(starts)]); self.said = io.StringIO()
        with mock.patch.dict(sys.modules, {'kit.core': core, 'kit.cameras': cams}), contextlib.redirect_stdout(self.said): return faces.apply(self.B)

    def shown(self, o, path):
        """the value on each frame, the same all through the shutter (a quarter of a frame each way)"""
        out = [o.at(path, f) for f in range(1, self.B.frames + 1)]
        self.assertEqual([[o.at(path, f + d) for f in range(2, self.B.frames + 1)] for d in (-0.25, 0.25)], [out[1:]] * 2)
        return out

    def test_a_texture_face(self):
        self.B.models = {'BAKER': self.figure(CUTE)}
        self.assertEqual(self.play(), {'mode': 'visemes', 'cues': ['blender/S1-mouth-C01.json']})
        a, b, card, lids = self.B.models['BAKER']['meshes']
        self.assertEqual(self.shown(card, '["hh_mouth"]'), [0] * 12 + [2] * 18 + [0] * 18)
        self.assertEqual((a.data.shape_keys.keys_on, b.data.shape_keys.keys_on), ({}, {}))  # the body's keys are not this face's
        self.assertEqual(lids.keys_on['["hh_blink"]'][0][:2], [1, 0])

    def long(self, seconds=20):
        """a scene of many seconds without a line"""
        self.B.frames = 24 * seconds; self.B.lines = []

    def test_a_shape_key_face(self):
        self.write('S1-mouth-C01.json', dict(cue_file('X' * 12 + 'D' * 8 + 'E' + 'D' * 3 + 'C' * 6 + 'X' * 18, [(12, 30)]), wav_sha1=SOUND))
        self.B.models = {'BAKER': self.figure(KEYS)}; self.play()                           # (the E is shorter than the style's hold)
        a, b, card, lids = self.B.models['BAKER']['meshes']; k = a.data.shape_keys.key_blocks
        self.assertEqual(self.shown(k['aa'], 'value'), [0.0] * 12 + [1.0] * 12 + [0.6] * 6 + [0.0] * 18)
        self.assertEqual(self.shown(b.data.shape_keys.key_blocks['aa'], 'value'), self.shown(k['aa'], 'value'))      # on every mesh that has it
        for name in ('ee', 'oh', 'ou'): self.assertEqual(set(self.shown(k[name], 'value')), {0.0})
        self.assertNotIn('other.value', a.data.shape_keys.keys_on)
        self.assertEqual((card.keys_on, lids.keys_on), ({}, {}))

    def with_brows(self, lid=1.0):
        """a figure with moods; lid: how high its closed lids reach, its brows from 1.1 to 1.3"""
        m = self.figure(MOODY); m['meshes'][2]['hh_images'] = ['x', 'a', 'd', 'laugh', 'sad']; ks, shut = Keyed(), Keyed()
        ks.key_blocks = Blocks({n: Keyed(owner=ks, path=n + '.', name=n) for n in ('Basis', 'own', *moods.MOODS)}); shut.key_blocks = Blocks(closed=Keyed())
        brows = Keyed(hh_face='brows'); brows.data = NS(shape_keys=ks); m['meshes'][3].data = NS(shape_keys=shut)
        shut.key_blocks['closed'].data = [NS(co=(0, 0, lid))]; ks.key_blocks['own'].data = [NS(co=(0, 0, z)) for z in (1.1, 1.3)]
        m['meshes'] += [Keyed(hh_face='smile', hh_blink=0), Keyed(hh_face='cover', hh_blink=0), brows]; return m

    def test_a_mood(self):
        """the brows part of the way, the cover while any of it shows, the laughing eyes and no blink on them; who feels nothing is as ever"""
        self.long(); self.B.models = {'BAKER': self.with_brows(), 'ANNA': self.with_brows()}
        self.play(4, 16, feels=[moods.call('BAKER', 'sad', 1, 3, 0.4, 0), moods.call('BAKER', 'laugh', 5, 15)])
        _, _, card, lids, smile, cover, brows = self.B.models['BAKER']['meshes']; k = brows.data.shape_keys.key_blocks
        on = lambda a, b: [int(24 * a <= f < 24 * b) for f in range(480)]
        self.assertEqual(self.shown(k['sad'], 'value'), [0.4 * v for v in on(1, 3)])
        every = list(zip(*(self.shown(k[n], 'value') for n in ('own', *moods.MOODS))))
        self.assertEqual([round(sum(v), 6) for v in every], on(0, 16))                      # the drawn brows from cut to cut, not in the shot without a mood
        self.assertEqual({v[0] for v in every[:24]}, {1.0}); covered = self.shown(cover, '["hh_blink"]'); self.assertEqual(covered, [int(any(v)) for v in every])
        up = self.shown(smile, '["hh_blink"]'); self.assertEqual(up, [int(v[4] >= 0.5) for v in every]); self.assertGreater(sum(up), 225)
        self.assertEqual(self.shown(card, '["hh_mouth"]'), [3 * u for u in up])                # (at 0.4 the mouth is not sad yet)
        self.assertFalse([f for f, v in enumerate(self.shown(lids, '["hh_blink"]')) if v and any(up[max(0, f - 6):f + 7])])      # nor right beside them
        anna = self.B.models['ANNA']['meshes']; self.assertEqual([bool(o.keys_on) for o in anna[4:6]] + [bool(anna[6].data.shape_keys.keys_on)], [False] * 3)

    def test_no_blink_beside_a_laugh(self):
        """a quarter of a second at the least between the eyes a blink shuts and those a laugh does"""
        for i in range(40):
            self.long(8); self.B.gen = 'S%d' % i; self.B.models = {'BAKER': self.with_brows()}; self.play(feels=[moods.call('BAKER', 'laugh', 3, 5)])
            _, _, _, lids, smile, _, _ = self.B.models['BAKER']['meshes']; up = self.shown(smile, '["hh_blink"]')
            self.assertFalse([f for f, v in enumerate(self.shown(lids, '["hh_blink"]')) if v and any(up[max(0, f - 6):f + 7])], self.B.gen)

    def test_a_pixel_face_moves_its_brows_in_steps(self):
        self.long(4); self.B.style = dict(self.B.style, materials={'texture_filter': 'Closest'}); self.B.models = {'BAKER': self.with_brows()}; self.play(feels=[moods.call('BAKER', 'sad', 1, 3, 1, 0.5)])
        self.assertEqual(set(self.shown(self.B.models['BAKER']['meshes'][6].data.shape_keys.key_blocks['sad'], 'value')), {0.0, 0.5, 1.0})

    def test_a_still_of_a_shape_key_face(self):
        """in a mood, saying the open letter with its talking mouth, eyes shut; and nothing of the mood before is left"""
        face = dict(KEYS, moods={'sad': dict(brows={'brow': 1.0}, lids={}, mouth={'frown': 1.0}, talk={'frown': 0.4}, eyes='open'), 'happy': dict(brows={}, lids={}, mouth={'grin': 1.0}, talk={'grin': 0.5}, eyes='open')})
        ks = NS(key_blocks=[NS(name=n, value=0.0) for n in ('Basis', 'aa', 'ee', 'brow', 'frown', 'grin', 'shutL', 'shutR', 'other')], update_tag=lambda: None); o = Part(ks); ks.key_blocks[-1].value = 0.7
        for args, on in (((None,), {}), (('sad',), dict(brow=1.0, frown=1.0)), (('sad', True), dict(aa=1.0, brow=1.0, frown=0.4)), (('happy',), dict(grin=1.0)), ((None, True, True), dict(aa=1.0, shutL=1.0, shutR=1.0)), ((None,), {})):
            faces.wear(face, [o], *args); self.assertEqual({k.name: k.value for k in ks.key_blocks if k.value}, dict(on, other=0.7), args)

    def test_the_look_s_stills_of_a_shape_key_face(self):
        """look_check.py sets it as a film does: a mood by its name, the open letter, the blink; and one who listens says nothing"""
        r = subprocess.run([sys.executable, '-c', """import sys; from unittest import mock
for m in ('bpy', 'bpy_extras', 'bpy_extras.object_utils', 'bmesh', 'mathutils', 'mathutils.bvhtree', 'mathutils.kdtree'): sys.modules[m] = mock.MagicMock()
sys.path.insert(0, sys.argv[1]); import look_check as L
for f, listens in (('sad', False), ('sad-open', False), ('sad-open', True), ('open', False), ('blink', False), ('rest', False)):
    with mock.patch.object(L, 'wear') as wear: L.face_on(dict(face=dict(mouth='shape_keys', moods=dict(sad={})), mouth=None, lids=None, parts=['it']), f, listens); print('SET', *wear.call_args.args[2:])
""", HERE], capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1')); self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertEqual([l[4:] for l in r.stdout.splitlines() if l.startswith('SET')], ['sad False False', 'sad True False', 'sad False False', 'None True False', 'None False True', 'None False False'])

    def test_who_cries_has_tears(self):
        """on a drawn face and on one with keys of its own: from the mood's first frame till the last drop is down, the second eye behind the first; none
        with another mood, or on a face made before there were any"""
        for face in (dict(MOODY, moods=dict(MOODY['moods'], cry=dict(MOODY['moods']['sad'], tears=True))), dict(KEYS, moods={'cry': dict(brows={}, lids={}, mouth={'ee': 1.0}, talk={}, eyes='open', tears=True)})):
            for tears in (True, False):
                self.long(10); m = self.with_brows(); m['data'] = {'face': dict(face, moods={n: {k: v for k, v in d.items() if tears or k != 'tears'} for n, d in face['moods'].items()})}
                m['meshes'] += [Keyed(hh_face=k, hh_tear=0, hh_steps=[8, 30, 30, 12]) for k in ('tear-l', 'tear-r')]; self.B.models = {'BAKER': m}
                self.play(feels=[moods.call('BAKER', 'sad', 0, 2), moods.call('BAKER', 'cry', 2, 5, 1, 0)]); l, r = m['meshes'][-2:]
                if not tears: self.assertEqual((l.keys_on, r.keys_on), ({}, {})); continue
                l, r = (self.shown(o, '["hh_tear"]') for o in (l, r)); on = [i for i, v in enumerate(l) if v]; self.assertEqual((on, l[48:56], max(l)), (list(range(48, on[-1] + 1)), list(range(1, 9)), 80)); self.assertTrue(120 < on[-1] < 170)
                self.assertTrue(48 + 12 < next(i for i, v in enumerate(r) if v) < 48 + 16)

    def test_when_a_tear_falls(self):
        w = lambda on, fps=24, late=0.0: faces.weeps(on, fps, (8, 30, 30, 12), late); steps = lambda v: {b - a for a, b in zip(v, v[1:])}
        self.assertEqual(w([0] * 50), [0] * 50); one = w([0] * 5 + [1] * 20 + [0] * 100); self.assertEqual(one, [0] * 5 + list(range(1, 39)) + list(range(69, 81)) + [0] * 70)      # one drop, all the way, and it dries
        long = w([0] + [1] * 200 + [0] * 100); self.assertEqual(steps(long), {1, -29, 0, -80}); self.assertEqual(long.count(0), long.index(1) + 301 - 1 - max(i for i, v in enumerate(long) if v))      # drop after drop, none stopped halfway
        for late in (0.0, 0.55): self.assertTrue(all(39 <= v <= 68 for v in w([1] * 90, late=late)))                    # who cries on the first frame has done so for a while
        self.assertEqual(w([0] + [1] * 20 + [0] * 25 + [1] * 60), w([0] + [1] * 105))                                   # crying again before it dried goes on
        for n in (1, 5, 12): short = [w([0] + [1] * n + [0] * 90, late=late) for late in (0.0, 0.55)]; self.assertEqual([max(v) for v in short], [80, 80], n); self.assertLessEqual(short[1].index(1) - short[0].index(1), n / 2 + 1)      # however short, from both eyes
        self.assertEqual(w([0] + [1] * 600, fps=60)[95], w([0] + [1] * 600)[38])      # as fast at any rate

    def test_a_blink_by_keys_beside_another_mouth(self):
        """a face with no mouth, or a drawn one, whose blink is the model's own keys: they are keyed all the same"""
        for face in ({'mouth': 'none', 'blink': 'shape_keys', 'blink_key': ['shutL']}, dict(CUTE, blink='shape_keys', blink_key=['shutL'])):
            self.long(); m = self.figure(face); self.B.models = {'BAKER': m}; self.play(); shut = self.shown(m['meshes'][0].data.shape_keys.key_blocks['shutL'], 'value'); self.assertGreater(sum(shut), 8); self.assertEqual({n for v, n in runs(shut) if v}, {3})

    def test_a_mood_on_a_shape_key_face(self):
        """its mixes over the letters, as strong as the mood: a smaller mouth under the talk, the eyes' off in a blink, none over 1; and no key twice"""
        feels = {'sad': dict(brows={'brow': 1.0}, lids={'squint': 0.8}, mouth={'frown': 1.0, 'aa': 0.2}, talk={'frown': 0.4, 'aa': 0.5}, eyes='open'),
                 'laugh': dict(brows={}, lids={'shutL': 1.0, 'shutR': 1.0}, mouth={'grin': 1.0}, talk={}, eyes='up')}
        def model(face):
            m = self.figure(face); ks = m['meshes'][0].data.shape_keys
            for n in ('brow', 'squint', 'frown', 'grin'): ks.key_blocks[n] = Keyed(owner=ks, path=n + '.')
            return m, ks.key_blocks
        said = 'X' * 48 + 'D' * 24 + 'B' * 24 + 'X' * 144; self.B.frames = 240; self.B.lines = [dict(self.LINES[0], t=[2.0, 4.0])]; self.track.update(frames=240, lines=[self.line(self.B.lines[0], 'V01', 'C01')])
        self.write('S1-dialogue.json', self.track); self.write('S1-mouth-C01.json', dict(cue_file(said, [(48, 96)]), wav_sha1=SOUND))
        m, k = model(dict(KEYS, moods=feels)); self.B.models = {'BAKER': m}; self.play(feels=[moods.call('BAKER', 'sad', 0, 6, ease=0), moods.call('BAKER', 'laugh', 7, 9, ease=(0.5, 0))])
        v = {n: self.shown(k[n], 'value') for n in ('aa', 'ee', 'brow', 'squint', 'frown', 'grin', 'shutL', 'shutR')}
        self.assertEqual((v['brow'][:144], v['brow'][144:]), ([1.0] * 144, [0.0] * 96)); self.assertEqual((v['frown'][20], v['frown'][60], v['frown'][120], v['frown'][150]), (1.0, 0.4, 1.0, 0.0))
        self.assertEqual((v['aa'][20], v['aa'][60], v['aa'][80], v['ee'][80]), (0.2, 1.0, 0.5, 1.0))                # the D's 1 and the mood's: 1; the B is an ee
        turn = v['frown'][44:53]; self.assertEqual(turn, sorted(turn, reverse=True)); self.assertGreater(len(set(turn)), 3)       # gone over, not switched
        laugh = v['shutL'][168:216]; self.assertEqual(laugh, sorted(laugh)); self.assertTrue(0 < laugh[4] < laugh[8] < 1); self.assertEqual(laugh[12:], [1.0] * 36); self.assertEqual(v['shutL'], v['shutR'])
        blink = [f for f in range(168) if v['shutL'][f]]; self.assertTrue(blink); self.assertEqual({v['squint'][f] for f in blink if f < 144}, {0.0}); self.assertEqual({v['squint'][f] for f in range(144) if f not in blink}, {0.8})
        plain, q = model(KEYS); self.B.models = {'BAKER': plain}; self.play(); bare = {n: self.shown(q[n], 'value') for n in ('aa', 'ee')}
        m, k = model(dict(KEYS, moods=feels)); self.B.models = {'BAKER': m}; self.play(); self.assertEqual({n: self.shown(k[n], 'value') for n in bare}, bare); self.assertNotIn('brow.value', m['meshes'][0].data.shape_keys.keys_on)

    def test_a_surprise_on_a_face_from_before_there_was_one(self):
        """one that moves by its own keys gets it from those it has: both high brows, never over 1 and nothing of the cheeks, its round mouth in a pause, its own letters
        as it talks. One with a surprise of its own keeps that; a drawn face, or one without a smile and a laugh, is as it was"""
        part = lambda **k: dict(dict(brows={}, lids={}, mouth={}, talk={}, eyes='open'), **k); old = dict(KEYS, moods={'happy': part(brows={'up': 0.7, 'cheekPuff': 0.5}, lids={'squint': 0.2}, mouth={'grin': 1.0}), 'laugh': part(brows={'up': 0.6, 'high': 1.0}, eyes='up')})
        kept = json.dumps(old); new = moods.whole(old)['moods']; self.assertEqual(new['surprised'], part(brows={'up': 1.0, 'high': 1.0}, lids={'squint': 0.2}, mouth={'ou': 1.0})); self.assertEqual((json.dumps(old), {k: new[k] for k in old['moods']}), (kept, old['moods']))
        self.assertEqual(moods.whole(dict(old, shapes=dict(KEYS['shapes'], F={'ou': 0.4})))['moods']['surprised']['mouth'], {'ou': 0.4}); self.assertEqual(list(moods.moods_of({'data': {'face': old}})), ['happy', 'laugh', 'surprised'])
        for face in (dict(old, moods=dict(old['moods'], surprised=part(mouth={'aa': 1.0}))), dict(KEYS, moods={'happy': part()}), KEYS, dict(MOODY, moods={'happy': {}, 'laugh': {}}), {}): self.assertIs(moods.whole(face), face)
        bare = {m: dict(v, brows={}) for m, v in old['moods'].items()}
        for has, says, not_ in ((old['moods'], 'its brows go up', 'hardly'), (bare, 'hardly shows: it has no brows', 'go up'), (dict(old['moods'], surprised=part()), '', 'of its own')):                # and the scene says how little there is to see
            pin = dict(cid='C01', version=4, data={'face': dict(old, moods=has)}); core = NS(S=NS(sc={}, film=None)); cast = NS(pinned=lambda film, who: pin, beauty=lambda: 'draft'); out = io.StringIO()
            with mock.patch.dict(sys.modules, {'kit.core': core, 'kit.figures': NS(fig_name=lambda who: who), 'kit.cast': cast}), mock.patch('kit.cast', cast, create=True), contextlib.redirect_stdout(out): moods._reset(); moods.feel('BAKER', 'surprised', 1, 2); moods._reset()
            self.assertIn(says, out.getvalue()); self.assertNotIn(not_, out.getvalue())
        said = 'X' * 48 + 'D' * 48 + 'X' * 48; self.B.frames = 144; self.B.lines = [dict(self.LINES[0], t=[2.0, 4.0])]; self.track.update(frames=144, lines=[self.line(self.B.lines[0], 'V01', 'C01')])
        self.write('S1-dialogue.json', self.track); self.write('S1-mouth-C01.json', dict(cue_file(said, [(48, 96)]), wav_sha1=SOUND)); m = self.figure(old); ks = m['meshes'][0].data.shape_keys
        for n in ('up', 'high', 'squint', 'grin', 'cheekPuff'): ks.key_blocks[n] = Keyed(owner=ks, path=n + '.')
        self.B.models = {'BAKER': m}; self.play(feels=[moods.call('BAKER', 'surprised', 1, 5, ease=0)]); v = {n: self.shown(ks.key_blocks[n], 'value') for n in ('up', 'high', 'ou', 'aa')}
        self.assertEqual([[v[n][f] for n in ('up', 'high', 'ou', 'aa')] for f in (10, 36, 72, 130)], [[0.0] * 4, [1.0, 1.0, 1.0, 0.0], [1.0, 1.0, 0.0, 1.0], [0.0] * 4])

    def test_a_mood_the_face_has_not(self):
        """is not there at all: laid over one it has, that one goes on; and a cry is sad on a face made before there was one"""
        m = self.with_brows(); has = m['data']['face']; m['data'] = {'face': dict(has, moods={k: v for k, v in has['moods'].items() if k in ('sad', 'happy')})}; self.long(6); self.B.models = {'BAKER': m}
        self.play(feels=[moods.call('BAKER', 'sad', 0, 4, ease=0), moods.call('BAKER', 'angry', 1, 2, ease=0), moods.call('BAKER', 'cry', 4, 6, ease=0)]); k = m['meshes'][6].data.shape_keys.key_blocks
        self.assertEqual((set(self.shown(k['sad'], 'value')), set(self.shown(k['angry'], 'value')), set(self.shown(m['meshes'][2], '["hh_mouth"]'))), ({1.0}, {0.0}, {4}))

    def test_the_brows_in_a_blink(self):
        """lids that come over the painted brows have the drawn ones on, for as long as they are shut; others change nothing"""
        self.long(); self.B.models = {'HIGH': self.with_brows(1.35), 'LOW': self.with_brows()}; self.play()
        _, _, _, lids, smile, cover, brows = self.B.models['HIGH']['meshes']; shut = self.shown(lids, '["hh_blink"]'); k = brows.data.shape_keys.key_blocks
        self.assertGreater(sum(shut), 0); self.assertEqual((self.shown(k['own'], 'value'), self.shown(cover, '["hh_blink"]')), (shut, shut))
        self.assertEqual({v for n in moods.MOODS for v in self.shown(k[n], 'value')} | set(self.shown(smile, '["hh_blink"]')), {0})
        low = self.B.models['LOW']['meshes']; self.assertFalse(low[4].keys_on or low[5].keys_on or low[6].data.shape_keys.keys_on)

    def test_eyes_that_stay_shut(self):
        """close_eyes() on a drawn face and on one with keys of its own, also in a style without blinks; and no blink right beside it, or the eyes would open for a moment"""
        read = lambda face: (lambda M: self.shown(M[3], '["hh_blink"]') if face is CUTE else self.shown(M[0].data.shape_keys.key_blocks['shutL'], 'value'))(self.B.models['BAKER']['meshes'])
        for face in (CUTE, KEYS):
            for i in range(60):
                self.long(10); self.B.gen = 'S%d' % i; a = 2 + i % 7 * 0.3; self.B.models = {'BAKER': self.figure(face), 'ANNA': self.figure(CUTE)}; self.play(shut=[dict(who='BAKER', t0=a, t1=a + 2)])
                got = read(face); f0, f1 = (next(f for f in range(240) if f / 24 >= t - 1e-6) for t in (a, a + 2)); self.assertEqual(set(got[f0:f1]), {1}, (i, face is CUTE))
                self.assertEqual(set(got[max(0, f0 - 6):f0] + got[f1:f1 + 6]), {0}, (self.B.gen, 'the eyes open for a moment')); self.assertGreater(sum(got), f1 - f0, 'it blinks elsewhere')
            self.long(4); self.B.style = dict(self.B.style, face=dict(self.B.style['face'], blink=False)); self.B.models = {'BAKER': self.figure(face)}; self.play(shut=[dict(who='BAKER', t0=1, t1=2)])
            self.assertEqual(read(face), [int(24 <= f < 48) for f in range(96)]); self.B.style['face']['blink'] = True
        scene = {}; moods._reset()
        with mock.patch.dict(sys.modules, {'kit.core': NS(S=NS(sc=scene)), 'kit.figures': NS(fig_name=lambda who: who)}):
            moods.close_eyes('BAKER', 1, 2); moods.close_eyes('ANNA', 0, 3); self.assertRaises(SystemExit, moods.close_eyes, 'ANNA', 2, 2)
        self.assertEqual(json.loads(scene[moods.SHUT]), [dict(who='BAKER', t0=1, t1=2), dict(who='ANNA', t0=0, t1=3)]); moods._reset()

    def test_the_blinks(self):
        """three frames shut, open between, both blink keys as one; two characters apart; at rest without a line"""
        self.long(); self.B.models = {'BAKER': self.figure(CUTE), 'ANNA': self.figure(KEYS)}
        self.assertEqual(self.play(), {'mode': 'none', 'cues': []})
        a, b = (m['meshes'] for m in self.B.models.values()); k = b[0].data.shape_keys.key_blocks
        lids, left, right = self.shown(a[3], '["hh_blink"]'), self.shown(k['shutL'], 'value'), self.shown(k['shutR'], 'value')
        self.assertEqual(left, right); self.assertEqual(left, self.shown(b[0].data.shape_keys.key_blocks['shutL'], 'value'))
        self.assertEqual(self.shown(b[1].data.shape_keys.key_blocks['shutR'], 'value'), right)
        for shut in (lids, left):
            self.assertGreaterEqual(sum(shut) / 3, 3); self.assertEqual({n for v, n in runs(shut) if v}, {3}); self.assertEqual({0, 1}, set(shut))
        near = {f + d for f, v in enumerate(lids) if v for d in range(-6, 7)}
        self.assertFalse([f for f, v in enumerate(left) if v and f in near])
        self.assertEqual(set(self.shown(a[2], '["hh_mouth"]')), {0})
        seen = set()
        for i in range(1, 20):                                                              # and whoever they are
            self.B.gen = 'S%d' % i; self.B.models = {'BAKER': self.figure(CUTE), 'ANNA': self.figure(CUTE)}; self.play()
            x, y = (self.shown(m['meshes'][3], '["hh_blink"]') for m in self.B.models.values())
            self.assertFalse([f for f, v in enumerate(x) if v and any(y[max(0, f - 6):f + 7])], self.B.gen); seen.add(tuple(x))
        self.assertGreater(len(seen), 15)                                                   # each scene blinks its own way

    def test_the_cuts(self):
        """no blink runs over a cut of the scene's own plan"""
        self.long(); cuts = list(range(1, 20))
        for i in range(1, 12):
            self.B.gen = 'S%d' % i; self.B.models = {'BAKER': self.figure(CUTE)}; self.play(*cuts); shut = self.shown(self.B.models['BAKER']['meshes'][3], '["hh_blink"]')
            self.assertFalse([c for c in cuts if shut[24 * c - 1] and shut[24 * c]], self.B.gen)

    def test_what_has_no_face_to_play(self):
        self.long(4); self.B.models = {'ANNA': self.figure(None), 'BEN': self.figure({'mouth': 'none', 'blink': 'none'}), 'CAL': self.figure({'mouth': 'bone', 'blink': 'none'})}
        self.play(); self.B.style['face']['blink'] = False; self.B.models['BAKER'] = self.figure(CUTE); self.play()
        keyed = {t: [bool(o.keys_on or (o.data.shape_keys and o.data.shape_keys.keys_on)) for o in m['meshes']] for t, m in self.B.models.items()}
        self.assertEqual(keyed, dict(dict.fromkeys(('ANNA', 'BEN', 'CAL'), [False] * 4), BAKER=[False, False, True, False]))       # the style's blink is off

    def test_a_voice_off_screen_is_said(self):
        self.B.models = {'ANNA': dict(self.figure(CUTE), cid='C09')}; self.assertEqual(self.play(), {'mode': 'none', 'cues': []})
        self.assertIn('BAKER speaks off screen', self.said.getvalue())

    def test_a_narrator_and_a_speaker(self):
        """a narrator with no figure tells it, BAKER answers and ANNA only acts: only BAKER's mouth moves, and only in his own line"""
        told = {'who': 'NARRATOR', 'text': 'Nobody saw it.', 't': [1.4, 1.9]}; self.B.lines = [*self.LINES, told]
        self.write('S1-dialogue.json', dict(self.track, lines=[*self.track['lines'], self.line(told, 'V02', 'C03')]))
        self.B.models = {'BAKER': self.figure(CUTE), 'ANNA': dict(self.figure(CUTE), cid='C02')}
        self.assertEqual(self.play(), {'mode': 'visemes', 'cues': ['blender/S1-mouth-C01.json']})       # no cues are asked for the narrator
        self.assertIn('NARRATOR speaks off screen', self.said.getvalue()); self.assertNotIn('BAKER speaks', self.said.getvalue())
        baker, anna = (self.shown(m['meshes'][2], '["hh_mouth"]') for m in self.B.models.values())
        self.assertEqual((baker, anna), ([0] * 12 + [2] * 18 + [0] * 18, [0] * 48))


if __name__ == '__main__':
    unittest.main()
