"""Offline tests of a person's own recordings as a character's lines (own_voice.py, record.py, pick.py --own) and of where a
recording's words start and end (tools/lib/speech.py, #147).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/voices/test_own_voice.py [-v]
Whisper never runs: each made-up recording is tones, one a word, and its words are given in Whisper's shape (--whisper, or
the .stt.json beside a take). So the tests hold the rules after Whisper, not what it hears. Needs numpy and ffmpeg. Each case
makes a tiny Blender film under the studio's scratch.nosync/, removed after."""
import json, os, re, shutil, subprocess, sys, tempfile, time, unittest, wave
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
STUDIO = os.path.dirname(TOOLS)
sys.path[:0] = [HERE, os.path.join(TOOLS, 'lib'), os.path.join(TOOLS, 'blender')]
import numpy as np
import dialogue, film, lipsync, measure, speech
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
FFMPEG = os.environ.get('HARNESS_FFMPEG') or 'ffmpeg'
RATE = 48000
SPEC = '''TITLE = 'Two People'
LINES = [
 ('V01', 'C01', 'flat', ["Who's there?"]),
 ('V02', 'C02', 'dry', ["Only me and the bread."]),
 ('V03', 'C01', 'quiet', ["Forty years.", "Not once."]),
 ('V04', 'C01', 'quiet', ["The lamp has not gone out."]),
]
GAP, BEAT, TEMPO = 0.5, 0.8, {'C01': 1.3, 'default': 1.2}
'''
SHORT = '''LINES = [('V01', 'C01', '', ["Who's there?"]), ('V02', 'C01', '', ['Not once.']), ('V03', 'C01', '', ['How strange that is.']),
 ('V04', 'C01', '', ['The lamp has not gone out.'])]
'''
WORD, STEP = 0.3, 0.38                   # s: a word's tone, and from one word to the next


def tones(parts, room=0.0, loud=0.3):
    """A recording of parts, each the words of one go or the seconds of silence before the next: (its samples, its words as
    Whisper gives them). room: how loud its noise is."""
    out, words, at = [], [], 0.0
    for p in parts:
        if not isinstance(p, str):
            out.append(np.zeros(round(p * RATE))); at += p; continue
        for w in p.split():
            t = np.arange(round(WORD * RATE)) / RATE
            out += [loud * np.sin(2 * np.pi * 220 * t) * np.minimum(1, np.minimum(t, WORD - t) / 0.005), np.zeros(round((STEP - WORD) * RATE))]
            words.append(dict(text=w, start=round(at, 3), end=round(at + WORD, 3), type='word')); at += STEP
    x = np.concatenate(out)
    return x + np.random.default_rng(1).normal(0, room, len(x)), words


def write(path, x, *codec):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', *codec, path],
                   input=x.astype('<f4').tobytes(), check=True)


def read(path):
    with open(path, 'rb') as fh: return fh.read()


class Own(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='ownvoice-', dir=SCRATCH); self.addCleanup(shutil.rmtree, self.d, True)
        self.film = os.path.join(self.d, 'the-film')
        for d in ('voices', 'audio/raw', 'cast/C01-agnes', 'cast/C02-bram', 'previz/S1', 'generations', 'blender'): os.makedirs(os.path.join(self.film, d))
        self.put('brief.md', '# Two People\n\n- Video: Blender, style blocky\n'); self.put('voices/spec.py', SPEC)
        self.put('voices/cast.json', json.dumps({'C02': dict(name='Bram', voice_id='fal:elevenlabs/tts/eleven-v4#Roger', voice_type='fal', source='x')}))
        self.ok('pick.py', 'C01', '--own', '--note', 'The user, 2026-12-25: "my own voice"')

    def put(self, rel, text):
        with open(os.path.join(self.film, rel), 'w', encoding='utf-8') as fh: fh.write(text)

    def tool(self, name, *args):
        r = subprocess.run([sys.executable, os.path.join(HERE, name), *args], capture_output=True, text=True, cwd=STUDIO,
                           env=dict(os.environ, FILM=self.film, PYTHONDONTWRITEBYTECODE='1', HARNESS_UV=os.path.join(self.d, 'no-whisper')))
        return r.returncode, r.stdout, r.stderr

    def ok(self, name, *args):
        code, out, err = self.tool(name, *args)
        self.assertEqual((code, err), (0, ''), out)
        return out

    def recording(self, name, parts, *codec, **kw):
        """A recording outside the film, and its words beside it, the first from 0 s, as Whisper stretches it over the silence
        before: the arguments own_voice.py takes for it."""
        x, words = tones(parts, **kw); p = os.path.join(self.d, 'phone', name); words[0]['start'] = 0.0
        write(p, x, *codec)
        with open(p + '.json', 'w') as fh: json.dump(words, fh)
        return [p, '--whisper', p + '.json']

    def ai_take(self, lid, part, words, name='bram'):
        """A take in an AI voice, as fal_tts.py leaves it, with its words."""
        x, W = tones([0.2, words, 0.3], loud=0.1); p = os.path.join(self.film, 'audio', 'raw', f'{lid}-{name}-{part}.wav')
        write(p, x)
        with open(p[:-4] + '.stt.json', 'w') as fh: json.dump(W, fh)

    def lines(self):
        with open(os.path.join(self.film, 'audio', 'lines.json'), encoding='utf-8') as fh: return {l['id']: l for l in json.load(fh)}

    def cast(self):
        with open(os.path.join(self.film, 'voices', 'cast.json'), encoding='utf-8') as fh: return json.load(fh)

    def test_one_recording_with_several_lines(self):
        self.ai_take('V02', 1, 'Only me and the bread.')
        phone = self.recording('Agnes, kitchen.m4a', [1.0, "Who's there?", 0.8, 'okay next one', 0.9, '40 years. Not once.', 1.1, 'The lamp has gone', 0.9,
                                                      'The lamp has not gone out.', 1.0], '-c:a', 'aac', room=0.002, loud=0.05)
        before = read(phone[0])
        out = self.ok('own_voice.py', *phone)
        self.assertIn('also heard, and left out: ', out); self.assertIn('"okay next one"', out); self.assertIn('"The lamp has gone"', out)
        self.assertEqual((read(phone[0]), read(os.path.join(self.film, 'audio/own/Agnes-kitchen.m4a'))), (before, before))
        L = self.lines()
        self.assertEqual(list(L), ['V01', 'V02', 'V03', 'V04'])
        for lid, words in (('V01', 2), ('V03', 4), ('V04', 6)):
            l = L[lid]                                                  # its own speed and pauses: no TEMPO, no BEAT
            self.assertTrue(l['own'] and l['verified'])
            self.assertEqual((l['tempo'], l['voice_id'], l['takes'][0]['recording']), (1.0, None, 'audio/own/Agnes-kitchen.m4a'))
            self.assertAlmostEqual(l['speech_end'] - l['speech_start'], (words - 1) * STEP + WORD, delta=0.04)
        self.assertEqual(L['V02']['tempo'], 1.2)
        level = [measure.speech_level(os.path.join(self.film, L[v]['file'])) for v in ('V02', 'V01', 'V03', 'V04')]
        self.assertLess(max(level) - min(level), 1.5)                   # as loud as the AI line, though recorded at half its level
        # another recording of the same name is kept beside the first, never over it
        again = self.recording('Agnes, kitchen.m4a', [0.5, "Who's there?", 0.5], '-c:a', 'aac')
        self.ok('own_voice.py', *again)                                 # the other lines have a recording: only this one is new
        self.assertEqual(read(os.path.join(self.film, 'audio/own/Agnes-kitchen.m4a')), before)
        self.assertEqual(self.lines()['V01']['takes'][0]['recording'], 'audio/own/Agnes-kitchen-2.m4a')

    def test_voice_note_and_options(self):
        note = self.recording('note.ogg', [0.6, "Who's there?", 0.6], '-c:a', 'libopus', room=0.004)
        cast = self.cast(); self.put('voices/cast.json', json.dumps({'C01': cast['C01']}))          # Bram has no voice yet
        self.ok('own_voice.py', *note, '--lines', 'V01')
        self.put('voices/cast.json', json.dumps(cast))
        how = lambda: self.lines()['V01']['takes'][0]['polish']['how']
        self.assertEqual(how(), 'clean')
        self.ok('own_voice.py', *note, '--no-clean', '--lines', 'V01'); self.assertEqual(how(), 'raw')
        self.ok('own_voice.py', *note, '--lines', 'V01'); self.assertEqual(how(), 'raw')              # the choice is kept
        self.ok('own_voice.py', *note, '--lines', 'V01', '--how', 'studio'); self.assertEqual(how(), 'studio')
        self.assertEqual(sorted(os.listdir(os.path.join(self.film, 'audio', 'own'))), ['note.ogg', 'note.stt.json'])      # one recording, kept once
        self.ok('own_voice.py', *self.recording('note.mp3', [0.6, 'The lamp has not gone out.', 0.6]), '--lines', 'V04')
        self.assertTrue(os.path.isfile(os.path.join(self.film, 'audio', 'own', 'note-2.mp3')))         # its words are not note.ogg's
        code, _, err = self.tool('own_voice.py', *note, '--lines', 'V02')
        self.assertEqual(code, 1); self.assertIn('C02 Bram: not marked as speaking with own recordings', err)

    def test_other_words_are_never_used(self):
        self.ok('own_voice.py', *self.recording('a.wav', [0.5, 'The lamp has not gone out.', 0.5]), '--lines', 'V04')
        wav, js, spec = (os.path.join(self.film, p) for p in ('audio/lines/V04-agnes.wav', 'audio/lines.json', 'voices/spec.py'))
        before = read(wav), read(js), read(spec)
        for said in ('The lamp has now gone out.', 'The lamp has not gone out yet.', 'Well the lamp has not gone out.'):      # one word, or one more
            with self.subTest(said):
                code, out, _ = self.tool('own_voice.py', *self.recording('b.wav', [1.2, said, 0.5]), '--lines', 'V04')
                self.assertEqual(code, 1)
                self.assertIn('script:    "The lamp has not gone out."', out); self.assertIn(f'recording: "{said}"', out)
                self.assertEqual((read(wav), read(js), read(spec)), before)
        # the person keeps the recording: the script is changed by hand, and the same command files it
        self.put('voices/spec.py', SPEC.replace('has not gone out.', 'has now gone out.'))
        self.ok('own_voice.py', *self.recording('b.wav', [0.5, 'The lamp has now gone out.', 0.5]), '--lines', 'V04')
        self.assertEqual(self.lines()['V04']['text'], 'The lamp has now gone out.')
        # the script changed again after: record.py does not build the line from the recording of the old words
        now = read(wav)
        self.put('voices/spec.py', SPEC)
        code, out, _ = self.tool('record.py', '--changed')
        self.assertEqual(code, 1); self.assertIn('V04 Agnes: NOT BUILT', out); self.assertEqual(read(wav), now)
        # heard wrong, the person says: what was shown to them, and for the script's text of now only
        lamb = self.recording('c.wav', [0.5, 'The lamb has not gone out.', 0.5])
        code, out, _ = self.tool('own_voice.py', *lamb, '--said', 'V04')
        self.assertEqual(code, 1); self.assertIn('nothing was shown for it yet', out)
        self.assertEqual(self.tool('own_voice.py', *lamb, '--lines', 'V04')[0], 1)
        self.put('voices/spec.py', SPEC.replace('has not gone out.', 'is out.'))          # the script changed after it was shown
        self.assertEqual(self.tool('own_voice.py', *lamb, '--said', 'V04')[0], 1)
        self.put('voices/spec.py', SPEC)
        with open(lamb[2]) as fh: words = json.load(fh)
        with open(lamb[2], 'w') as fh: json.dump([dict(w, text='lamp' if w['text'] == 'lamb' else 'now' if w['text'] == 'not' else w['text']) for w in words], fh)
        self.assertEqual(self.tool('own_voice.py', *lamb, '--said', 'V04')[0], 1)                   # heard otherwise than was shown
        with open(lamb[2], 'w') as fh: json.dump(words, fh)
        self.ok('own_voice.py', *lamb, '--said', 'V04')
        self.assertTrue(self.lines()['V04']['verified'])
        self.put('voices/spec.py', SPEC.replace('has not gone out.', 'has not come out.'))
        code, out, _ = self.tool('record.py', '--changed')
        self.assertEqual(code, 1); self.assertIn('V04 Agnes: NOT BUILT', out)

    def spec(self, *lines, more=''):
        self.put('voices/spec.py', f"LINES = {[(f'V0{k}', 'C01', '', [t]) for k, t in enumerate(lines, 1)]!r}\n{more}")

    def shown(self, out): return re.findall(r'^(V\d+) Agnes: OTHER WORDS.*\n.*\n    recording: "(.*)"', out, re.M)

    def filed(self, lid):
        l = self.lines()[lid]; return l['transcript'], l['verified']

    def test_said_files_what_was_shown(self):
        """Neighbours heard wrong, with no word in common to tell them apart: shown in the script's order, and each then filed as
        it was shown, one at a time and in any order."""
        for script, heard, args in ((('Niamh?', 'Saoirse!'), ('Neve?', 'Sarah?'), ()), (('Yes.', 'Sorry.'), ('Sure.', 'Yep.'), ()),
                                    (('Yes sir.', 'No sir.'), ('Yep sir.', 'Nope sir.'), ()),
                                    (('Кой е там?', 'Чакам те от 40 години.', 'Няма да дойда с теб.'), ('Кое там?', 'Чакам те 40 дни.', 'Няма додой до степ.'), ('--character', 'C01'))):
            for order in (1, -1):
                with self.subTest(heard=heard, order=order):
                    shutil.rmtree(os.path.join(self.film, 'audio')); os.makedirs(os.path.join(self.film, 'audio', 'raw'))
                    self.spec(*script)
                    rec = self.recording('a.wav', [0.6] + [p for w in heard for p in (w, 1.2)])
                    code, out, _ = self.tool('own_voice.py', *rec, *args)
                    want = [(f'V0{k}', w) for k, w in enumerate(heard, 1)]
                    self.assertEqual((code, sorted(self.shown(out))), (1, want))
                    for lid, w in want[::order]:
                        self.assertNotIn(w, self.ok('own_voice.py', *rec, '--said', lid).partition('left out:')[2].split('\n')[0])
                        self.assertEqual(self.filed(lid), (w, True))
                    self.assertEqual(self.shown(self.ok('own_voice.py', *rec, *args)), [])       # vouched for once, it stays so

    def test_a_sentence_that_goes_on(self):
        self.spec('I left the key under the mat.', 'Not once.')
        rest = 'I left the key under the mat, the red one.'
        said = ['I left the key under the mat,', 0.32, 'the red one.']                                   # 0.4 s with the tone's own end
        for parts, args, want in ((said + [0.5], ('--lines', 'V01'), rest), (said + [1.5, 'Not once.', 0.5], (), rest),
                                  (['okay so', 0.5, 'I left the key under the mat.', 1.5], ('--lines', 'V01'), 'okay so I left the key under the mat.')):
            code, out, _ = self.tool('own_voice.py', *self.recording('a.wav', [0.5, *parts]), *args)
            self.assertEqual((code, self.shown(out)), (1, [('V01', want)]), out)
        # talk between two lines, and a false start before the line, are not the line going on; the last go is the one used
        rec = self.recording('b.wav', [0.5, 'I left the', 0.6, 'I left the key under the mat.', 0.7, 'okay next one', 0.8, 'Not once.', 0.6, 'Not once.', 0.6])
        self.ok('own_voice.py', *rec); self.assertGreater(self.lines()['V02']['takes'][0]['cut_from'], 8)
        self.ok('own_voice.py', *self.recording('c.wav', [0.5, 'I left the', 0.6, 'I left the key under the mat.', 1.5]), '--lines', 'V01')

    def test_words_that_only_look_the_same(self):
        self.spec('It costs $40.', 'Чакам те от 40 години.', more="LANGUAGE = 'bg'")
        for heard in ('It costs £40.', 'It costs 40%.', 'It costs 40.'):
            self.assertEqual(self.tool('own_voice.py', *self.recording('a.wav', [0.5, heard, 0.5]), '--lines', 'V01')[0], 1, heard)
        self.ok('own_voice.py', *self.recording('b.wav', [0.5, 'It costs forty dollars.', 0.5]), '--lines', 'V01')
        self.ok('own_voice.py', *self.recording('c.wav', [0.5, 'чакам те от 40 години', 0.5]), '--lines', 'V02')
        self.spec('It costs $40.', 'Дължиш ми 40 лева.')
        code, out, _ = self.tool('record.py', '--changed')
        self.assertEqual(code, 1); self.assertIn('V02 Agnes: NOT BUILT', out)
        for a, b, same in (("the café's 5%", "The cafe's five per cent", True), ('мой', 'мои', False), ('Bread & butter', 'bread and butter', True), ('€1', 'one euro', True)):
            self.assertEqual(film.canon(a) == film.canon(b), same, a)
        self.assertEqual(film.canon('forty', {'forty': '40'}), film.canon('40', {'forty': '40'}))
        self.assertEqual(film.canon('♪ $5 ♪', {'5': 'five dollars'}), film.canon('five dollars'))
        # what Whisper is asked: the film's language or the character's, in a model that knows it
        spec = film.load_spec(self.film); spec.LANGUAGE = {'C01': 'bg'}
        self.assertEqual([film.language_of(spec, c) for c in ('C01', 'C02')], ['bg', 'en'])
        with mock.patch.object(film._stt, 'uv_bin', lambda: 'uv'), mock.patch.object(film._stt, 'MODEL', 'small.en'):
            self.assertEqual([film._stt.whisper_cmd('a', 'b', language=l)[-4:] for l in ('bg', 'en')],
                             [['--model', 'large-v3-turbo', '--language', 'bg'], ['a', 'b', '--model', 'small.en']])

    def test_the_same_words_spelt_otherwise(self):
        """Each way Whisper spells the same words is the line, and beside it one that is not and is still asked about."""
        for script, same, other in (("I'm here, and I don't care.", 'I am here and I do not care', "I'm here and I didn't care"), ('We are going to eat.', "We're going to eat", 'We are gonna eat'),
                                    ("It is late.", "It's late", 'It was late'), ('I can not. You will not.', "I can't. You won't", "I can. You won't"),
                                    ('Имам пет лева.', 'Имам 5 лева', 'Имам 6 лева'), ('Имам 5 лева.', 'Имам пет лева', 'Имам шест лева'), ('На двадесет и пет съм.', 'На 25 съм', 'На 24 съм'),
                                    ('На 25 съм.', 'На двайсет и пет съм', 'На двайсет и шест съм'), ('Чакам един ден.', 'Чакам 1 ден', 'Чакам една ден'),
                                    ('Ела в 5.', 'Ела в пет', 'Ела в шест'), ('Пет.', '5', '6'), ('5 часа.', 'пет часа', 'шест часа'), ('Ела в 25.', 'Ела в двайсет и пет', 'Ела в двайсет и'),
                                    ('Agnes is here.', 'Agnes is here', 'Agness is here'), ("Let's go!", 'Let’s go', 'Let us go'), ("I can.", 'I can', "I can't"),
                                    ("Who ate it?", 'Um who ate it?', 'Well um who ate it?'), ('Who ate it?', 'Ъ who ate it?', 'Who um ate it?'), ('Um, who ate it?', 'Um who ate it?', 'Who ate it?')):
            for heard, right in ((same, True), (other, False)):
                with self.subTest(script=script, heard=heard):
                    shutil.rmtree(os.path.join(self.film, 'audio')); os.makedirs(os.path.join(self.film, 'audio', 'raw')); self.spec(script)
                    code, out, _ = self.tool('own_voice.py', *self.recording('a.wav', [0.6, heard, 0.6]), '--lines', 'V01')
                    self.assertEqual((code, 'OTHER WORDS' in out), (0, False) if right else (1, True), out)
                    if right: self.assertTrue(self.lines()['V01']['verified'])
        # the "um" is not in the line's sound
        self.spec('Къде е той?'); self.ok('own_voice.py', *self.recording('b.wav', [0.6, 'Ъ къде е той?', 0.6]), '--lines', 'V01')
        l = self.lines()['V01']; self.assertEqual(l['transcript'], 'къде е той?'); self.assertAlmostEqual(l['speech_end'] - l['speech_start'], 2 * STEP + WORD, delta=0.08)
        # a contraction in the film's own EQUIV
        self.assertEqual(film.canon('I dunno', {'dunno': "don't know"}), film.canon("I don't know"))

    def test_ranges_and_years(self):
        """Whisper writes them in digits, a range in one piece or in three; the script has them one way or the other"""
        def same(script, heard):
            W = [dict(text=t, start=k, end=k + 0.9) for k, t in enumerate(heard.split())]; got = film.as_written(W, [script, 'Nobody else.']); self.assertEqual(got[-1]['end'], W[-1]['end'], heard)
            return [t for w in got for t in film.canon(w['text'])] == film.canon(script)
        line = "Because one to four percent of people can't."
        for heard in ('1 -4 %', '1-4%', '1–4 %', '1 – 4%', '1% -4%', '1 to 4%', 'one to four per cent'): self.assertTrue(same(line, f"Because {heard} of people can't."), heard)
        for heard in ('one four percent', '1 4 percent', '4-1%', '2-4%', '1-5%', '1-4', 'one or four percent'): self.assertFalse(same(line, f"Because {heard} of people can't."), heard)
        for script, right, wrong in (('In twenty fifteen, Agnes came.', ('In 2015, Agnes came.', 'In 20 15 Agnes came'), ('In 2016, Agnes came.', 'In 2050 Agnes came', 'In 20 Agnes came')),
                                     ('In 2015, Agnes came.', ('In twenty fifteen Agnes came', 'In two thousand and fifteen Agnes came', 'In two thousand fifteen Agnes came'), ('In twenty sixteen Agnes came', 'In twenty Agnes came', 'In fifteen Agnes came')),
                                     ('In two thousand and five.', ('In 2005.',), ('In 2050.', 'In 1905.')), ('In nineteen oh five.', ('In 1905.',), ('In 1995.', 'In 2005.')), ('In 2000.', ('In two thousand.',), ('In 1000.',)),
                                     ('From nineteen ninety to twenty fifteen.', ('From 1990 -2015.', 'From 1990 to 2015.', 'From 1990–2015.'), ('From 1990 2015.',)),
                                     ('It is 1-4%.', ('It is one to four percent.', 'It is 1 -4 %.'), ('It is one to five percent.',)), ('Nine eleven.', ('9-11.',), ('9 to 11.',)), ('One four.', ('1-4', '1 4'), ('1 to 4',)), ('One, two, three!', ('1 -2 -3',), ('1 to 3',)),
                                     ('От един до четири процента не могат.', ('От 1 -4 % не могат.', 'От 1-4% не могат.'), ('От един четири процента не могат.', 'От 1 -5 % не могат.')), ('Четири процента.', ('4%.', '4 %.'), ('5%.', '4.')), ('Пет на сто.', ('5%',), ('5',))):
            for heard, want in [*((h, True) for h in right), *((h, False) for h in wrong)]: self.assertEqual(same(script, heard), want, (script, heard))
        self.assertNotEqual(film.canon('one four'), film.canon('one to four')); self.assertTrue(film.says("Because 1 -4 % of people can't.", line)); self.assertFalse(film.says("Because 1 4 % of people can't.", line))
        # handed in, and built: the line's own words, and nobody is asked
        self.spec(line); self.ok('own_voice.py', *self.recording('a.wav', [0.6, "Because 1 -4 % of people can't.", 0.6]), '--lines', 'V01'); self.assertTrue(self.lines()['V01']['verified'])

    def test_long_ones_take_no_time(self):
        """The owner waits for the check on the page. Half an hour of talk with numbers in it, a long line, and a film with many lines: some
        hundredths of a second each"""
        said = "Because 1 -4 % of people can't, in 2015 he said it is 25 or 9-11 and nobody knew why.".split(); W = [dict(text=said[k % len(said)], start=k, end=k + 0.5) for k in range(5000)]
        many = [f'Line {k} says from {k} to {k + 9} percent about the year {1900 + k}.' for k in range(100)] + ["Because one to four percent of people can't."]; began = time.time()
        for heard, texts in ((W, many), (W, [' '.join(w['text'] for w in W)]), ([dict(text='1-' * 5000, start=0, end=1), dict(text='x' * 5000, start=1, end=2)], many)): film.as_written(heard, texts)
        self.assertLess(time.time() - began, 10)

    def test_an_ai_voice_that_says_the_opposite(self):
        """A line is looked for inside a take, which may speak the line before it too: only on whole words."""
        for script, heard, right in (('I can.', "I can't.", False), ('Yes, I do.', "Yes, I don't.", False), ('Now we will.', "Now we won't.", False), ('She is.', "She isn't.", False), ('Will you?', "I'll you?", False),
                                     ('I can.', 'I can.', True), ("I can't.", 'I cannot.', True), ('I can.', 'Who is it? I can.', True), ('We will.', "She can't. We'll", True)):
            with self.subTest(script=script, heard=heard):
                shutil.rmtree(os.path.join(self.film, 'audio')); os.makedirs(os.path.join(self.film, 'audio', 'raw'))
                self.put('voices/spec.py', f"LINES = [('V01', 'C02', '', [{script!r}])]\n"); self.ai_take('V01', 1, heard); self.tool('record.py')
                self.assertEqual(self.lines()['V01']['verified'], right)

    def test_a_thank_you_that_nobody_said(self):
        def said(script, parts, *over):
            """over: words Whisper wrote over the silence at the end, one second after the sound"""
            shutil.rmtree(os.path.join(self.film, 'audio')); os.makedirs(os.path.join(self.film, 'audio', 'raw')); self.spec(script)
            rec = self.recording('a.wav', [0.6, *parts, 2.5])
            with open(rec[2]) as fh: W = json.load(fh)
            for w in over: at = W[-1]['end'] + (0.3 if W[-1]['text'] not in over else 0); W.append(dict(text=w, start=at, end=at + 0.4, type='word'))
            with open(rec[2], 'w') as fh: json.dump(W, fh)
            code, out, _ = self.tool('own_voice.py', *rec, '--lines', 'V01'); return code, 'OTHER WORDS' in out
        self.assertEqual(said('Not once.', ['Not once.'], 'Thank', 'you.'), (0, False))
        self.assertEqual(said('Not once.', ['Not once.'], 'Never', 'again.'), (1, True))                  # not one of its inventions
        self.assertEqual(said('Not once.', ['Not once.', 0.5, 'Thank you.']), (1, True))                  # somebody said it
        self.assertEqual(said('Not once, thank you.', ['Not once, thank you.']), (0, False))
        self.assertEqual(said('Not once, thank you.', ['Not once,'], 'Thank', 'you.'), (0, False))        # the line has it: Whisper is believed

    def test_a_recording_by_its_path_in_the_film(self):
        self.ok('own_voice.py', *self.recording('note.wav', [0.5, "Who's there?", 0.5]), '--lines', 'V01'); n = len(self.lines()['V01'].get('previous', []))
        r = subprocess.run([sys.executable, os.path.join(HERE, 'own_voice.py'), 'audio/own/note.wav', '--lines', 'V01'], cwd=STUDIO, env=dict(os.environ, FILM=self.film), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertEqual(len(self.lines()['V01'].get('previous', [])), n + 1)

    def test_the_files_are_kept(self):
        first = self.recording('Note.wav', [0.5, "Who's there?", 0.5]); second = self.recording('two/note.wav', [0.7, "Who's there?", 0.7])
        self.ok('own_voice.py', *first, '--lines', 'V01'); self.ok('own_voice.py', *second, '--lines', 'V01')
        self.assertEqual([read(os.path.join(self.film, 'audio', 'own', f)) for f in ('Note.wav', 'note-2.wav')], [read(first[0]), read(second[0])])
        self.assertEqual([self.lines()['V01']['takes'][0]['recording'], len(os.listdir(os.path.join(self.film, 'audio', 'own')))], ['audio/own/note-2.wav', 4])
        # a take newer than its note, as a copy without file times leaves it: the note stays, and Whisper is not asked
        take = os.path.join(self.film, self.lines()['V01']['takes'][0]['raw']); os.utime(take, (4e9, 4e9)); before = read(take[:-4] + '.stt.json')
        self.ok('record.py', '--redo', 'V01'); self.ok('record.py', '--redo', 'V01')
        self.assertEqual((read(take[:-4] + '.stt.json'), self.lines()['V01']['takes'][0]['recording']), (before, 'audio/own/note-2.wav'))

    def test_whisper_is_asked_in_the_characters_language(self):
        """A stand-in for uv, which writes down what it was asked and hears the same words in everything."""
        self.put('voices/spec.py', """LINES = [('V01', 'C01', '', ['Кой е там?']), ('V02', 'C02', '', ['Кой е там?'])]\nLANGUAGE = {'C01': 'bg', 'C02': 'bg'}""")
        x, words = tones([0.5, 'Кой е там?', 0.5]); log, uv = os.path.join(self.d, 'asked'), os.path.join(self.d, 'no-whisper')
        with open(uv, 'w') as fh:
            fh.write(f"#!{sys.executable}\nimport json, sys\na = sys.argv; k = next(i for i, x in enumerate(a) if x.endswith('whisper_words.py'))\n"
                     f"open({log!r}, 'a').write(' '.join(a[k + 3:]) + '\\n'); json.dump({words!r}, open(a[k + 2], 'w'))\n")
        os.chmod(uv, 0o755)
        clip = os.path.join(self.d, 'a.wav'); write(clip, x); write(os.path.join(self.film, 'audio/raw/V02-bram-1.wav'), x)
        self.ok('own_voice.py', clip); self.ok('takes.py', 'V02', '--add', 'A', clip); self.ok('speed_up.py', 'V02', '--factor', '1.1')
        self.assertEqual({k: (l['verified'], l['transcript']) for k, l in self.lines().items()}, {k: (True, 'Кой е там?') for k in ('V01', 'V02')})
        # a take newer than its note: its own words are used, and the note is as it was
        take = os.path.join(self.film, self.lines()['V01']['takes'][0]['raw']); os.utime(take, (4e9, 4e9)); note = read(take[:-4] + '.stt.json')
        with mock.patch.object(film, 'stt_words', lambda *a: []): self.assertEqual(' '.join(w['text'] for w in film.words_of(take)), 'Кой е там?')
        self.ok('record.py', '--redo', 'V01'); self.assertEqual(read(take[:-4] + '.stt.json'), note)
        with open(log) as fh: self.assertEqual(fh.read().splitlines(), ['--model large-v3-turbo --language bg'] * 4)

    def test_no_other_tool_works_on_an_own_voice(self):
        self.ok('own_voice.py', *self.recording('a.wav', [0.5, "Who's there?", 0.5]), '--lines', 'V01')
        clip = os.path.join(self.d, 'phone', 'a.wav'); before = [read(os.path.join(self.film, p)) for p in ('voices/cast.json', 'audio/lines.json')]
        for args in (('element_line.py', 'C01', '--preview', clip), ('takes.py', 'V01', '--add', 'A', clip),
                     ('hf_candidates.py', 'add', 'C01', '--round', 'r1', '--kind', 'face', '--file', clip)):
            code, _, err = self.tool(*args)
            self.assertEqual(code, 1, args); self.assertRegex(err, "own recording")
        self.assertEqual([read(os.path.join(self.film, p)) for p in ('voices/cast.json', 'audio/lines.json')], before)
        self.assertFalse(os.path.exists(os.path.join(self.film, 'voices', 'options.json')))
        self.ok('pick.py', 'C01', '--voice-id', 'fal:elevenlabs/tts/eleven-v4#Aria', '--voice-type', 'fal')
        self.assertEqual(self.cast()['C01']['source'], 'voice id given by hand')

    def test_a_short_line_said_otherwise_or_not_at_all(self):
        """Few words leave little to be alike by: such a line is told by its place too, and one that was not filed is never passed over."""
        self.put('voices/spec.py', SHORT)
        script = ["Who's there?", 'Not once.', 'How strange that is.', 'The lamp has not gone out.']
        def said(lines, *args):
            code, out, _ = self.tool('own_voice.py', *self.recording('a.wav', [0.6] + [p for l in lines for p in (l, 0.9)]), *args)
            return code, re.findall(r'^(V\d+) Agnes: OTHER WORDS.*\n.*\n    recording: "(.*)"', out, re.M), re.findall(r'^  (V\d+) Agnes: "', out, re.M)
        for k, other in ((1, 'Not ever.'), (1, 'Never again.'), (2, 'How odd this is.'), (0, 'Hello you.'), (3, 'Good night.')):
            with self.subTest(other):
                lid, among = f'V0{k + 1}', script[:k] + [other] + script[k + 1:]
                self.assertEqual(said([other], '--lines', lid), (1, [(lid, other)], []))
                self.assertEqual(said(among), (1, [(lid, other)], []))
                shutil.rmtree(os.path.join(self.film, 'audio')); os.makedirs(os.path.join(self.film, 'audio', 'raw'))
        shutil.rmtree(os.path.join(self.film, 'audio')); os.makedirs(os.path.join(self.film, 'audio', 'raw'))
        self.assertEqual(said([script[0], *script[2:]]), (1, [], ['V02']))          # left out altogether
        self.assertEqual(said([script[0], 'okay next one', *script[1:]]), (0, [], []))
        self.assertEqual(said([script[0], 'Never again.', *script[2:]]), (1, [('V02', 'Never again.')], []))      # said again, with a recording there

    def test_from_an_ai_voice_and_back(self):
        self.ok('pick.py', 'C01', '--voice-id', 'fal:elevenlabs/tts/eleven-v4#Aria', '--voice-type', 'fal', '--source', 'fal.ai')
        self.assertEqual([h['voice_type'] for h in self.cast()['C01']['history']], ['own'])
        for lid, part, words in (('V01', 1, "Who's there?"), ('V03', 1, 'Forty years.'), ('V03', 2, 'Not once.'), ('V04', 1, 'The lamp has not gone out.')):
            self.ai_take(lid, part, words, 'agnes')
        self.ai_take('V02', 1, 'Only me and the bread.')
        self.ok('record.py')
        ai = {k: read(os.path.join(self.film, l['file'])) for k, l in self.lines().items()}
        self.ok('pick.py', 'C01', '--own')
        row = self.cast()['C01']
        self.assertEqual({k: row.get(k) for k in ('voice_id', 'voice_type', 'source', 'preview', 'model', 'fal')},
                         dict(voice_id=None, voice_type='own', source='own recording', preview=None, model=None, fal=None))
        # her AI takes in audio/raw/ are never built as own recordings, and the lines still to record are named
        out = self.ok('record.py', '--changed')
        self.assertIn('0 built, 0 lines to check, 0 takes still to speak, 3 lines still to record', out)
        self.assertEqual({k: read(os.path.join(self.film, l['file'])) for k, l in self.lines().items()}, ai)
        self.ok('own_voice.py', *self.recording('a.wav', [0.5, "Who's there?", 0.5]), '--lines', 'V01')
        # never sped up: not with every line, not by name
        long = self.lines()['V01']['seconds']
        self.assertIn('never sped up: V01', self.ok('speed_up.py', '--all', '--factor', '1.2', '--no-verify'))
        self.assertEqual((self.lines()['V01']['seconds'], self.tool('speed_up.py', 'V01', '--factor', '1.2')[0]), (long, 1))
        # and back: the AI voice's takes are the line again, not the person's
        self.ok('pick.py', 'C01', '--voice-id', 'fal:elevenlabs/tts/eleven-v4#Aria', '--voice-type', 'fal', '--source', 'fal.ai')
        self.ok('record.py', '--changed')
        self.assertEqual((self.lines()['V01'].get('own'), self.lines()['V01']['takes'][0]['raw']), (None, 'audio/raw/V01-agnes-1.wav'))

    def test_only_on_a_blender_film(self):
        self.put('brief.md', '# Two People\n')
        code, _, err = self.tool('pick.py', 'C02', '--own')
        self.assertEqual(code, 1); self.assertIn('own recordings are for a Blender film', err)
        self.assertEqual(self.cast()['C02']['voice_type'], 'fal')

    def test_the_scene_follows_the_recording(self):
        """One person's recording and one AI voice in a scene, timed from lines.json as a scene script does it (the previz kit's
        examples/beauty/g_face.py), through dialogue.py and lipsync.py as they are."""
        self.ai_take('V02', 1, 'Only me and the bread.')
        self.ok('own_voice.py', *self.recording('a.wav', [0.4, "Who's there?", 0.9, 'Forty years.', 0.62, 'Not once.', 0.8, 'The lamp has not gone out.', 0.5]))
        plan, t = [], 0.8
        for l in self.lines().values():
            n = l['speech_end'] - l['speech_start']; plan.append(dict(id=l['id'], who=l['name'].upper(), text=l['text'].replace(' (beat)', ''), t=[t, t + n])); t += n + 0.5
        self.put('previz/S1/S1-previz-take-1.json', json.dumps(dict(fps=24, frames=int(t * 24) + 12, lines=plan)))
        self.put('blender/style.json', json.dumps(dict(id='t', version=1, name='T', face=dict(lipsync='open_close', mouth='texture'))))
        with mock.patch.dict(os.environ, HARNESS_APP=self.d), mock.patch('builtins.print'):
            self.assertEqual([tool.main(['--film', self.film, '--id', 'S1']) for tool in (dialogue, lipsync)], [0, 0])
        d = os.path.join(self.film, 'generations', 'S1', 'blender')
        with open(os.path.join(d, 'S1-dialogue.json')) as fh: track = json.load(fh)
        self.assertEqual((track['warnings'], [l['character'] for l in track['lines']]), ([], ['C01', 'C02', 'C01', 'C01']))
        for l, p in zip(track['lines'], plan):
            for a, b in zip(l['speech'], p['t']): self.assertAlmostEqual(a, b, delta=0.002)       # no line runs past its place
        with open(os.path.join(d, 'S1-mouth-C01.json')) as fh: mouth = json.load(fh)
        at = lambda s: next(c['value'] for c in mouth['cues'] if c['start'] <= s < c['end'])
        first, other, third = (l['speech'] for l in track['lines'][:3])
        self.assertNotEqual(at(first[0] + 0.1), 'X'); self.assertNotEqual(at(third[0] + 0.1), 'X')
        self.assertEqual({at(s) for s in np.arange(other[0], other[1], 0.05)}, {'X'})             # Bram speaks, her mouth is shut
        self.assertEqual(at(third[0] + 2 * STEP + 0.3), 'X')                                      # and in the person's own pause


class Edges(unittest.TestCase):
    """Where the words of a recording start and end (#147)."""
    def sound(self, *parts, room=1e-5):
        """(seconds, dB under full scale, or None for silence): samples, the noise-like ones above 0 Hz of tone."""
        rng = np.random.default_rng(2); out = []
        for s, db, kind in parts:
            n = round(s * RATE); t = np.arange(n) / RATE
            out.append(np.zeros(n) if db is None else 10 ** (db / 20) * (np.sqrt(2) * np.sin(2 * np.pi * 220 * t) if kind == 'voice' else rng.normal(0, 1, n)))
        x = np.concatenate(out); return x + rng.normal(0, room, len(x))

    def edges(self, x):
        with tempfile.TemporaryDirectory(dir=SCRATCH) as d:
            p = os.path.join(d, 'a.wav'); write(p, x)
            return measure.speech_edges(p), measure.speech_edges(p, cut=True)[0], measure.fixed_edges(p)

    def setUp(self): os.makedirs(SCRATCH, exist_ok=True)

    def test_soft_first_sound_at_any_level(self):
        for down in (0, -20):                                            # as recorded, and as a phone far away has it
            x = self.sound((0.5, None, ''), (0.08, -42 + down, 'h'), (0.6, -16 + down, 'voice'), (0.5, None, ''), room=1e-5)
            (a, b), _, old = self.edges(x)
            self.assertAlmostEqual(a, 0.5, delta=0.02); self.assertAlmostEqual(b, 1.18, delta=0.03)
            self.assertGreater(old[0], 0.56)                             # the rule before: after the h

    def test_a_loud_breath_is_no_word_and_an_s_is_not_cut_off(self):
        x = self.sound((0.5, None, ''), (0.35, -31, 'breath'), (0.3, None, ''), (0.6, -16, 'voice'), (0.5, None, ''))
        (a, _), cut, old = self.edges(x)
        self.assertAlmostEqual(a, 1.15, delta=0.02); self.assertAlmostEqual(cut, 1.15, delta=0.02); self.assertLess(old[0], 0.6)
        x = self.sound((0.5, None, ''), (0.15, -36, 's'), (0.08, None, ''), (0.6, -16, 'voice'), (0.5, None, ''))        # "school"
        self.assertAlmostEqual(self.edges(x)[1], 0.5, delta=0.02)

    def test_an_old_line_keeps_its_timing(self):
        x = self.sound((0.1, None, ''), (0.08, -42, 'h'), (0.6, -16, 'voice'), (0.35, None, ''))
        with tempfile.TemporaryDirectory(dir=SCRATCH) as d:
            write(os.path.join(d, 'audio', 'lines', 'V01-a.wav'), x)
            with open(os.path.join(d, 'audio', 'lines.json'), 'w') as fh:
                json.dump([dict(id='V01', name='A', file='audio/lines/V01-a.wav', seconds=1.13), dict(id='V02', name='A', file='audio/lines/V01-a.wav', seconds=1.13, edges='heard')], fh)
            subprocess.run([sys.executable, os.path.join(HERE, 'measure_speech.py'), '--film', d], check=True, capture_output=True)
            with open(os.path.join(d, 'audio', 'lines.json')) as fh: old, new = json.load(fh)
        self.assertGreater(old['speech_start'], 0.16); self.assertLess(new['speech_start'], 0.13)


if __name__ == '__main__':
    unittest.main()
