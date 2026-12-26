"""Offline tests of the plain Python of the mouth and the blinks in a beauty run, kit/faces.py (#22): which cue a frame shows,
the shortest hold and the closed mouth outside the lines' sound, on a texture face and a shape-key face, where the blinks go,
what is refused before anything renders, and the keys apply() sets, read back from stand-ins for Blender's objects.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_faces.py [-v]
Its folder, under the studio's scratch.nosync/, is removed after (no Blender, no network)."""
import contextlib, hashlib, io, itertools, json, os, random, shutil, sys, tempfile, unittest
from types import SimpleNamespace as NS
from unittest import mock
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
        self.B = NS(gen='S1', folder=self.d, fps=24, frames=48, lines=self.LINES, style={'face': {'min_hold_frames': 2, 'blink': True}},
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
        super().__init__(props); self.keys_on = {} if owner is None else owner.keys_on; self.path = path; self.value = 0.0; self.data = NS(shape_keys=None)

    def __bool__(self): return True                 # as Blender's things are, empty or not

    def keyframe_insert(self, path, frame):
        self.keys_on.setdefault(self.path + path, []).append([frame, self.value if path == 'value' else self[path[2:-2]], 'BEZIER'])

    def at(self, path, frame):
        """what the keys give at a frame; every key at or before it, and the one after, must hold"""
        keys = sorted(self.keys_on.get(self.path + path, []), key=lambda k: k[0]); before = [k for k in keys if k[0] <= frame]
        assert before and all(k[2] == 'CONSTANT' for k in before), (path, frame, keys)
        return before[-1][1]


class Wear(unittest.TestCase):
    def test_a_still_in_a_mood(self):
        """the patches with every mood and never at rest; the lids or the laughing eyes, never both; one pose of the brows"""
        face = {'moods': {m: {'mouth': m, 'open': m + '-open', 'eyes': 'up' if m == 'laugh' else 'open'} for m in ('sad', 'laugh')}}
        class Mesh(dict):
            def __init__(self, kind, keys=(), **props):
                super().__init__(props, hh_face=kind); self.data = NS(shape_keys=NS(key_blocks=[NS(name=k, value=0.0) for k in keys], update_tag=lambda: None) if keys else None)
            def update_tag(self): pass
        M = {k: Mesh(k) for k in ('lids', 'smile', 'cover')}; M['mouth'] = Mesh('mouth', hh_images=['x', 'sad', 'sad-open', 'laugh', 'laugh-open']); M['brows'] = Mesh('brows', ('Basis', 'own', 'sad', 'laugh'))
        def look(*a, **k): faces.wear(face, M.values(), *a, **k); return [M['mouth']['hh_mouth']] + [M[p]['hh_blink'] for p in ('lids', 'smile', 'cover')] + [[kb.name for kb in M['brows'].data.shape_keys.key_blocks if kb.value]]
        for args, shut, seen in (((None,), False, [0, 0, 0, 0, []]), (('sad',), False, [1, 0, 0, 1, ['sad']]), (('sad', True), True, [2, 1, 0, 1, ['sad']]),
                                 (('laugh',), True, [3, 0, 1, 1, ['laugh']]), ((None,), True, [0, 1, 0, 0, []])):
            self.assertEqual(look(*args, shut=shut), seen, (args, shut))


class Scene(Case):
    """apply(): what the whole scene shows on each frame, read back from the keys"""
    def figure(self, face):
        """a model's meshes: a body with shape keys (one that no record names), a second mesh with some of them, a card and lids"""
        meshes = [Keyed(), Keyed(), Keyed(hh_face='mouth', hh_images=['x', 'a', 'd'], hh_mouth=0), Keyed(hh_face='lids', hh_blink=0)]
        for o, names in zip(meshes, (('aa', 'ee', 'oh', 'ou', 'shutL', 'shutR', 'other'), ('aa', 'shutR'))):
            ks = Keyed(); ks.key_blocks = {n: Keyed(owner=ks, path=n + '.') for n in names}; o.data = NS(shape_keys=ks)
        return dict(cid='C01', version=4, data={'face': face}, meshes=meshes)

    def play(self, *cuts):
        def set_interp(idb, kind):
            for keys in idb.keys_on.values():
                for k in keys: k[2] = kind
        starts = [0.0, *cuts]
        core = NS(F=lambda t: int(round(t * 24)) + 1, S=NS(film_dir=self.d), set_interp=set_interp)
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


if __name__ == '__main__':
    unittest.main()
