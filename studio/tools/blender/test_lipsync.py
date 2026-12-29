"""Offline tests of a Blender scene's mouth cues (lipsync.py): the loudness route on a made-up line whose loud, soft, shut
and silent parts are known to the millisecond, the Rhubarb route with a stand-in program (what it is asked, its cues
placed, the mouth at rest in the pause, loudness where it rests in sound), where a line's sound starts and ends (a soft
first and last sound, a breath, a click, a noisy room, the next line, the scene's ends), the rules every cue file keeps at
any frame rate, recordings with nothing in them and very quiet ones, words that are not English, the fall back when Rhubarb is missing, fails or the job runner is off, which route a face gets, two characters and overlapping lines,
the refusals (nothing written), a second run byte for byte, and the example the README shows.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_lipsync.py [-v]
Needs numpy and ffmpeg (HARNESS_FFMPEG or on PATH). No Rhubarb and no Mac job: every case names a stand-in or none. Each
case makes a tiny film under the studio's scratch.nosync/, its track made by dialogue.py; the folder is removed after."""
import contextlib, io, json, os, shutil, sys, tempfile, unittest, wave
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import numpy as np
import dialogue, lipsync
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
EXAMPLE = os.path.join(HERE, 'fixtures', 'mouth-cues', 'S1-mouth-C01.json')
CAST = {'C01': {'name': 'Anna'}, 'C02': {'name': 'Ben'}}
RATE = 44100
# the line: (seconds, Hz, how loud), 0.1 s of lead room, 0.35 s of tail; the speech is 0.1 to 1.6
LINE = [(0.1, 0, 0), (0.3, 1000, 0.5), (0.2, 1000, 0.12), (0.1, 150, 0.4), (0.2, 1000, 0.5),    # loud, soft, a hum, loud
        (0.3, 0, 0), (0.2, 1000, 0.5), (0.09, 0, 0), (0.11, 1000, 0.5), (0.35, 0, 0)]           # a pause, loud, a stop, loud
PAUSE = (0.9, 1.2)                                       # in the line file
SPEECH = (0.1, 1.6)
# a stand-in Rhubarb: writes down what it was asked, then prints cues, or fails
RHUBARB = '''#!{python}
import json, os, sys, time, wave
a = sys.argv[1:]
time.sleep({slow})
words = None
if '-d' in a:
    with open(a[a.index('-d') + 1], encoding='utf-8') as fh: words = fh.read()
with wave.open(a[-1]) as w: sound = [w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()]
with open({log!r}, 'a') as fh: fh.write(json.dumps(dict(args=[x for x in a if not os.path.isabs(x)], files=[x for x in a if os.path.isabs(x)], words=words, sound=sound)) + '\\n')
sys.stderr.buffer.write({said!r}); sys.stdout.write({cues!r}); sys.exit({code})
'''


class Mouth(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.dir = tempfile.mkdtemp(prefix='lipsync-', dir=SCRATCH)
        self.film = os.path.join(self.dir, 'the-film')
        for d in ('audio/lines', 'voices', 'previz/S3', 'generations', 'blender'): os.makedirs(os.path.join(self.film, d))
        self.json('voices/cast.json', CAST)
        self.records, self.log = [], os.path.join(self.dir, 'asked.jsonl')
        self.out = os.path.join(self.film, 'generations', 'S3', 'blender')
        nothing = os.path.join(self.dir, 'nothing')      # no Rhubarb of this machine's, and never a job for the Mac
        for p in (mock.patch.object(lipsync, 'SETUP', nothing), mock.patch.object(lipsync, 'SUBMIT', nothing),
                  mock.patch.object(lipsync.shutil, 'which', lambda _: None), mock.patch.dict(os.environ)):
            p.start(); self.addCleanup(p.stop)
        os.environ.pop('RHUBARB_BIN', None); os.environ['HARNESS_APP'] = self.dir    # its .env.local, not this machine's
        self.style('visemes')

    def tearDown(self):
        shutil.rmtree(self.dir, True)

    def json(self, rel, data):
        p = os.path.join(self.film, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh: json.dump(data, fh)

    def style(self, mode):
        self.json('blender/style.json', dict(id='test', version=1, name='Test', face=dict(lipsync=mode, mouth='texture')))

    def line(self, vid='V01', cid='C01', text='One, two.', parts=LINE, speech=SPEECH, room=0):
        """A recorded line, as record.py leaves it, its speech where the record says; room: how loud the room's noise is."""
        rel = f'audio/lines/{vid}.wav'
        x = np.concatenate([v * np.sin(2 * np.pi * hz * np.arange(round(s * RATE)) / RATE) for s, hz, v in parts])
        x = x + np.random.default_rng(1).normal(0, room, len(x))
        with wave.open(os.path.join(self.film, rel), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((x * 32767).astype('<i2').tobytes())
        self.records.append(dict(id=vid, character=cid, name=CAST[cid]['name'], file=rel, text=text,
                                 seconds=round(len(x) / RATE, 2), speech_start=speech[0], speech_end=speech[1]))
        self.json('audio/lines.json', self.records)

    def track(self, *at, frames=120, fps=24):
        """dialogue.py's track of every line so far, its speech from each of at."""
        self.json('previz/S3/S3-previz-take-1.json', dict(generation='S3', fps=fps, frames=frames, duration=frames / fps, lines=[
            dict(id=r['id'], who=r['name'].upper(), text=r['text'], t=[t, t + 1.55]) for r, t in zip(self.records, at)]))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(dialogue.main(['--film', self.film, '--id', 'S3']), 0)

    def rhubarb(self, cues='', code=0, said='', name='rhubarb', slow=0):
        p = os.path.join(self.dir, name)
        with open(p, 'w') as fh: fh.write(RHUBARB.format(python=sys.executable, log=self.log, cues=cues, code=code, slow=slow,
                                                           said=said if isinstance(said, bytes) else said.encode()))
        os.chmod(p, 0o755)
        return p

    def asked(self):
        if not os.path.exists(self.log): return []
        with open(self.log) as fh: return [json.loads(l) for l in fh]

    def run_tool(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = lipsync.main(['--film', self.film, '--id', 'S3', *args])
        return code, out.getvalue(), err.getvalue()

    def made(self, *args, cid='C01'):
        """A run that writes, and the character's file, held to the rules every cue file keeps."""
        code, _, err = self.run_tool(*args)
        self.assertEqual(code, 0, err)
        with open(os.path.join(self.out, f'S3-mouth-{cid}.json'), encoding='utf-8') as fh: data = json.load(fh)
        self.rules(data)
        self.assertEqual([n for n in os.listdir(self.out) if n.startswith('.') or n.endswith('.part')], [])
        return data, err

    def rules(self, data):
        cues = data['cues']
        self.assertEqual((cues[0]['start'], cues[-1]['end']), (0, data['duration']))
        self.assertEqual(data['duration'], round(data['frames'] / data['fps'], 3))
        for a, b in zip(cues, cues[1:]):
            self.assertEqual(a['end'], b['start'])
            self.assertNotEqual(a['value'], b['value'])
        for c in cues:
            self.assertIn(c['value'], 'ABCDEFGHX')
            if c['value'] == 'X': continue
            self.assertGreaterEqual(round(c['end'] - c['start'], 3), 0.04)
            for t in np.linspace(c['start'], c['end'], 20):
                self.assertTrue(any(a - 1e-6 <= t <= b + 1e-6 for a, b in (l['sound'] for l in data['lines'])), c)
        for l in data['lines']:
            self.assertTrue(l['speech'][0] - 0.1 <= l['sound'][0] < l['sound'][1] <= l['speech'][1] + 0.1, l)

    def at(self, data, t):
        return next(c['value'] for c in data['cues'] if c['start'] <= t < c['end'])

    def rests(self, data):
        return [(c['start'], c['end']) for c in data['cues'] if c['value'] == 'X']

    def test_loudness(self):
        self.line(); self.track(1.0)                     # the line file starts at 0.9
        for mode in ('shapes', 'open_close'):
            with self.subTest(mode=mode):
                self.style(mode)
                data, err = self.made()
                self.assertEqual((data['mode'], data['method'], data['warnings'], err), (mode, 'loudness', [], ''))
                for t, v in ((1.15, 'D'), (1.4, 'B'), (1.55, 'A'), (1.7, 'D'), (2.2, 'D'), (2.345, 'A'), (2.45, 'D')):
                    self.assertEqual(self.at(data, t), v, f'at {t} s: {data["cues"]}')
                before, pause, after = self.rests(data)
                for got, want in zip((*before, *pause, *after), (0, 1.0, 0.9 + PAUSE[0], 0.9 + PAUSE[1], 2.5, 5.0)):
                    self.assertAlmostEqual(got, want, delta=0.021)
        self.assertEqual(self.asked(), [])

    def test_rhubarb(self):
        self.line(text='[softly] One. (beat) Two.'); self.track(1.0)
        # it rests at 0.2 to 0.4, in sound, and talks through the pause (0.9 to 1.2)
        os.environ['RHUBARB_BIN'] = self.rhubarb('0.00\tX\n0.10\tC\n0.20\tX\n0.40\tE\n0.60\tA\n0.70\tC\n1.22\tG\n1.40\tF\n1.60\tX\n1.95\tX\n')
        data, err = self.made()
        self.assertEqual((data['method'], data['lines'][0]['method'], err), ('rhubarb', 'rhubarb', ''))
        asked, = self.asked()
        self.assertTrue(all(f.startswith(self.film) for f in asked.pop('files')), 'the job runner reads the repo folder only')
        self.assertEqual(asked, dict(args=['-q', '-f', 'tsv', '--extendedShapes', 'GHX', '-d'], words='One. Two.\n',
                                     sound=[48000, 1, 2, round(1.95 * 48000)]))
        for t, v in ((1.05, 'C'), (1.25, 'D'), (1.4, 'E'), (1.55, 'A'), (1.7, 'C'), (2.2, 'G'), (2.4, 'F')):
            self.assertEqual(self.at(data, t), v, f'at {t} s: {data["cues"]}')
        self.assertEqual([self.at(data, t) for t in (0.95, 1.95, 2.55)], ['X'] * 3)
        self.assertEqual(len(self.rests(data)), 3)
        data, _ = self.made('--method', 'loudness')
        self.assertEqual((data['method'], len(self.asked())), ('loudness', 1))

    def test_no_rhubarb(self):
        self.line(); self.line('V02', text='Three.'); self.track(0.5, 3.0)
        want = [c for c in self.made('--method', 'loudness')[0]['cues']]
        runner = self.rhubarb(code=200, said='submit: [200] the Mac runner is not running\n', name='submit.py')
        for case, submit, says, asks in (('nothing installed', None, 'not installed', 0), ('the runner is off', runner, 'is not running', 1)):
            with self.subTest(case), mock.patch.object(lipsync, 'SUBMIT', submit or lipsync.SUBMIT):
                data, err = self.made()
                self.assertEqual((data['method'], data['cues'], len(self.asked())), ('loudness', want, asks))
                self.assertEqual((len(data['warnings']), err.count('WARN')), (1, 1))
                self.assertIn(says, err)
        os.environ['RHUBARB_BIN'] = self.rhubarb(code=1, said='Bad CPU type in executable\n')
        data, err = self.made()                          # it ran and failed: asked again for the next line
        self.assertEqual((data['method'], data['cues'], len(self.asked())), ('loudness', want, 3))
        self.assertIn('Bad CPU type in executable', err)

    def test_rhubarb_too_slow(self):
        self.line(); self.line('V02', text='Three.'); self.track(0.5, 3.0)
        os.environ['RHUBARB_BIN'] = self.rhubarb('0.00\tC\n1.60\tX\n', slow=20)
        with mock.patch.object(lipsync, 'PATIENCE', (0.5, 0.1)): data, err = self.made()
        self.assertEqual((data['method'], len(data['warnings'])), ('loudness', 1))
        self.assertIn('no answer in 1 s', err); self.assertIn('on every line from here', err)
        os.environ.pop('RHUBARB_BIN')
        for code in (143, 137):                          # the job runner stopped it: the next line does not wait as long again
            if os.path.exists(self.log): os.remove(self.log)
            with mock.patch.object(lipsync, 'SUBMIT', self.rhubarb(code=code, said='submit: exit (timed out)\n', name='submit.py')):
                data, err = self.made()
            self.assertEqual((data['method'], len(self.asked()), len(data['warnings'])), ('loudness', 1, 1))
            self.assertEqual(self.asked()[0]['args'][:3], ['rhubarb', '--timeout', '90'])

    def test_rhubarb_answers_badly(self):
        self.line(); self.track(1.0)
        long = ''.join(f'{k * 0.14:.2f}\t{"BC"[k % 2]}\n' for k in range(1500))
        for case, how, says in (('cut at the start', dict(cues='0.40\tC\n1.60\tX\n'), 'the start of its answer is missing'),
                                ('not text', dict(code=1, said=b'\xff\xfe bad\n'), 'bad')):
            with self.subTest(case):
                os.environ['RHUBARB_BIN'] = self.rhubarb(**how)
                data, err = self.made()
                self.assertEqual(data['method'], 'loudness'); self.assertIn(says, err)
        os.environ.pop('RHUBARB_BIN')                    # the runner's last 8 KB, cut inside "120.00": it looks like a start
        with mock.patch.object(lipsync, 'SUBMIT', self.rhubarb('0.00\tB\n' + long[-8185:], name='submit.py')):
            self.assertIn('the start of its answer is missing', self.made()[1])

    def test_which_rhubarb(self):
        self.line(); self.track(1.0)
        def env(s):
            with open(os.path.join(self.dir, '.env.local'), 'w') as fh: fh.write(s)
        def letter():                                    # which stand-in answered: the shape it gives
            data, err = self.made()
            return self.at(data, 1.1), data['method'], err
        B, C, E, F = (self.rhubarb(f'0.00\t{v}\n1.60\tX\n', name=v) for v in 'BCEF')
        os.environ['HOME'] = self.dir
        for line in (f'RHUBARB_BIN={C}', f'RHUBARB_BIN=/old\n  export RHUBARB_BIN={C}  \n#RHUBARB_BIN=/x', f'RHUBARB_BIN={C}   # the Mac\'s',
                     f'RHUBARB_BIN="{C}"', f'RHUBARB_BIN=\'{C}\' # mine', 'RHUBARB_BIN=~/C', 'RHUBARB_BIN="~/C" # mine'):
            with self.subTest(line): env(line + '\n'); self.assertEqual(letter(), ('C', 'rhubarb', ''))
        os.environ['RHUBARB_BIN'] = B; self.assertEqual(letter(), ('B', 'rhubarb', ''))      # the environment first
        os.environ['RHUBARB_BIN'] = ''; self.assertEqual(letter(), ('C', 'rhubarb', ''))
        # a path that is no program here (the Mac's, in the sandbox; a folder): said once, then setup's, the PATH, the runner
        not_run = os.path.join(self.dir, 'not-a-program'); open(not_run, 'w').close()
        self.line('V02', text='Three.'); self.track(1.0, 3.2)
        for bad in ('/no/such', self.dir, not_run):
            env(f'RHUBARB_BIN={bad}\n')
            for where, p in (('setup', mock.patch.object(lipsync, 'SETUP', E)), ('PATH', mock.patch.object(lipsync.shutil, 'which', lambda _: F)),
                             ('runner', mock.patch.object(lipsync, 'SUBMIT', B))):
                with self.subTest(bad=bad, where=where), p:
                    v, method, err = letter()
                    self.assertEqual((v, method, err.count('WARN')), (dict(setup='E', PATH='F', runner='B')[where], 'rhubarb', 1))
                    self.assertIn(f'RHUBARB_BIN is {bad}, which is no program here', err)
            v, method, err = letter()
            self.assertEqual((method, err.count('WARN')), ('loudness', 2)); self.assertIn('not installed', err)

    def test_other_languages(self):
        os.environ['RHUBARB_BIN'] = self.rhubarb('0.00\tC\n1.60\tX\n')
        for text, flag, by_sound, says in (('Кой е там?', (), True, True), ('Who is Иван?', (), True, True), ('谁？', (), True, True),
                                           ('Привет, 5 µm', (), True, True), ('¿Quién está ahí? Perché, Größe, Łódź.', (), False, False),
                                           ('I don\u02bct know, 1ª, 5 µm, 5 \u03bcm.', (), False, False), ('“Who” 😀 — 12!', (), False, False),
                                           ('¿Quién está ahí?', ('--phonetic',), True, False)):
            with self.subTest(text):
                if os.path.exists(self.log): os.remove(self.log)
                self.records = []; self.line(text=text); self.track(1.0)
                data, err = self.made(*flag)
                asked, = self.asked()
                self.assertEqual((data['method'], asked['words']), ('rhubarb', None if by_sound else text + '\n'))
                self.assertEqual('phonetic' in asked['args'], by_sound)
                self.assertEqual(('followed the sounds' in err, len(data['warnings'])), (says, int(says)))

    def test_nothing_recorded(self):
        for mode in ('shapes', 'visemes'):
            self.style(mode); os.environ['RHUBARB_BIN'] = self.rhubarb('0.00\tC\n1.60\tX\n')
            for case, parts, room in (('silent', [(2, 0, 0)], 0), ('faint noise', [(2, 0, 0)], 0.001),
                                      ('a hum nobody hears', [(0.5, 0, 0), (1, 1000, 0.0005), (0.5, 0, 0)], 0)):
                with self.subTest(case, mode=mode):
                    self.records = []; self.line(parts=parts, room=room); self.track(1.0)
                    data, err = self.made()
                    self.assertEqual((data['cues'], len(data['warnings']), err.count('WARN')), ([dict(start=0, end=5.0, value='X')], 1, 1))
                    self.assertIn('no voice in audio/lines/V01.wav', err)
        self.assertEqual(self.asked(), [])

    def test_turned_far_down(self):
        self.style('shapes')
        letters = []
        for down in (1, 0.01, 0.004):                    # by 40 and 48 dB
            self.records = []; self.line(parts=[(s, hz, v * down) for s, hz, v in LINE]); self.track(1.0)
            data, _ = self.made()
            letters.append([c['value'] for c in data['cues']])
        self.assertEqual(letters, [letters[0]] * 3)

    def test_the_face_picks_the_route(self):
        self.line(); self.track(1.0)
        os.environ['RHUBARB_BIN'] = self.rhubarb('0.00\tC\n1.60\tX\n')
        keys = {c: 'mouth_' + c for c in 'ABCDEFGHX'}
        for style, face, mode, method in (
                ('visemes', dict(mouth='texture', shapes={c: 'closed' if c in 'AX' else 'open' for c in keys}), 'open_close', 'loudness'),
                ('open_close', dict(mouth='shape_keys', shapes=keys), 'visemes', 'rhubarb'),
                ('visemes', dict(mouth='shape_keys', shapes={c: {} if c in 'AX' else {'jaw': 0.5 if c in 'BEF' else 1} for c in keys}), 'shapes', 'loudness'),
                ('visemes', dict(mouth='bone', jaw='jaw'), 'open_close', 'loudness'),
                ('visemes', dict(mouth='texture', shapes=dict(zip('ABCDEFGHX', 'abcdeebca'))), 'shapes', 'rhubarb'),      # five mouths: loudness shows three
                ('shapes', None, 'shapes', 'loudness'), ('visemes', None, 'visemes', 'rhubarb')):
            with self.subTest(style=style, face=face and face['mouth'], mode=mode):
                self.style(style)
                self.json('blender/cast.json', dict(cast=dict(ANNA=dict(cid='C01', version=1))))
                self.json('cast/C01-anna/model/v1/model.json', dict(
                    id='C01', name='Anna', version=1, made='2026-12-24', height=1.0, style=dict(id='test', version=1),
                    provenance=dict(kind='built', base=None), rig=dict(kind='rigid_parts'), face=face))
                open(os.path.join(self.film, 'cast/C01-anna/model/v1/C01-model-v1.blend'), 'w').close()
                data, _ = self.made()
                self.assertEqual((data['mode'], data['method']), (mode, method))

    def test_characters_and_overlap(self):
        self.style('shapes')
        self.line(); self.line('V02', 'C02', 'Four.'); self.line('V03', text='Five.'); self.track(0.5, 1.0, 1.7)
        data, _ = self.made()
        self.assertEqual([l['id'] for l in data['lines']], ['V01', 'V03'])
        self.assertEqual(self.at(data, 1.45), 'X')       # Anna's own pause, while Ben speaks
        self.assertEqual(data['wav_sha1'], lipsync.filehash.sha1(os.path.join(self.out, 'S3-dialogue.wav')))
        ben, _ = self.made(cid='C02')
        self.assertAlmostEqual(self.rests(ben)[0][1], 1.0, delta=0.021)
        self.records = self.records[:1]; self.json('audio/lines.json', self.records); self.track(0.5)
        self.made()                                      # Ben no longer speaks
        self.assertEqual([n for n in os.listdir(self.out) if 'mouth' in n], ['S3-mouth-C01.json'])
        self.track()
        code, out, _ = self.run_tool()
        self.assertEqual((code, out, [n for n in os.listdir(self.out) if 'mouth' in n]), (0, 'no lines in S3: no mouth cues\n', []))

    def test_where_the_sound_starts_and_ends(self):
        self.style('shapes')
        word, tail = (0.5, 1000, 0.5), (0.35, 0, 0)
        for case, parts, speech, want, room in (
                ('a soft first and last sound', [(0.1, 0, 0), (0.06, 2000, 0.03), word, (0.08, 2000, 0.03), tail], (0.16, 0.66), (0.1, 0.74), 0),
                ('soft sound that goes on: a breath into the word', [(0.1, 0, 0), (0.3, 2000, 0.03), word, tail], (0.4, 0.9), (0.4, 0.9), 0),
                ('a breath cut by the file\'s start', [(0.1, 2000, 0.03), word, tail], (0.1, 0.6), (0.1, 0.6), 0),
                ('a breath, then the word', [(0.1, 0, 0), (0.3, 2000, 0.05), (0.06, 0, 0), word, tail], (0.46, 0.96), (0.46, 0.96), 0),
                ('a breath the record took for a word', [(0.1, 0, 0), (0.3, 2000, 0.05), (0.06, 0, 0), word, tail], (0.1, 0.96), (0.46, 0.96), 0),
                ('a click', [(0.1, 0, 0), (0.005, 1000, 0.5), (0.055, 0, 0), word, tail], (0.16, 0.66), (0.16, 0.66), 0),
                ('a noisy room', [(0.1, 0, 0), word, tail], (0.1, 0.6), (0.1, 0.6), 0.011),
                ('a noisier room', [(0.1, 0, 0), word, tail], (0.1, 0.6), (0.1, 0.6), 0.016),
                ('a room as loud as a soft sound', [(0.1, 0, 0), word, tail], (0.1, 0.6), (0.1, 0.6), 0.03)):
            with self.subTest(case):
                self.records = []; self.line(parts=parts, speech=speech, room=room); self.track(1.0)
                data, _ = self.made()
                got, at = data['lines'][0]['sound'], 1.0 - speech[0]
                for g, w in zip(got, want): self.assertAlmostEqual(g, at + w, delta=0.021)
                self.assertEqual([self.rests(data)[0][1], self.rests(data)[-1][0]], got)
                self.assertEqual(len(self.rests(data)), 2, data['cues'])

    def test_a_stop_is_no_pause(self):
        os.environ['RHUBARB_BIN'] = self.rhubarb('0.00\tC\n1.60\tX\n')
        self.line(parts=[(0.1, 0, 0), (0.4, 1000, 0.5), (0.12, 0, 0), (0.4, 1000, 0.5), (0.2, 0, 0), (0.4, 1000, 0.5), (0.35, 0, 0)], speech=(0.1, 1.62))
        self.track(1.0)
        data, _ = self.made()
        self.assertEqual(len(self.rests(data)), 3, data['cues'])
        self.assertAlmostEqual(self.rests(data)[1][0], 1.92, delta=0.021)

    def test_pauses_in_a_noisy_room(self):
        self.style('shapes')
        parts, speech = [(0.1, 0, 0), (0.5, 1000, 0.5), (0.3, 0, 0), (0.5, 1000, 0.5), (0.3, 2000, 0.05), (0.2, 1000, 0.5), (0.35, 0, 0)], (0.1, 1.9)
        for room, rests in ((0.011, 3), (0.025, 2)):     # 30 dB under the voice the pause still rests; 23 dB under it does not,
            with self.subTest(room=room):                # and a soft sound that is hardly louder than the room is still speech
                self.records = []; self.line(parts=parts, speech=speech, room=room); self.track(1.0)
                data, _ = self.made()
                self.assertEqual(len(self.rests(data)), rests, data['cues'])
                self.assertNotEqual(self.at(data, 2.4), 'X')

    def test_not_into_the_next_line(self):
        self.style('shapes')
        parts, speech = [(0.1, 0, 0), (0.08, 2000, 0.03), (0.5, 1000, 0.5), (0.08, 2000, 0.03), (0.35, 0, 0)], (0.18, 0.68)
        for vid in ('V01', 'V02'): self.line(vid, parts=parts, speech=speech)
        self.track(1.0, 1.55)                            # 50 ms between the two; each sounds 80 ms past both its ends
        a, b = self.made()[0]['lines']
        self.assertEqual((a['speech'], a['sound'][1], b['sound'][0]), ([1.0, 1.5], 1.55, 1.55))

    def test_the_later_line_wins(self):
        self.style('shapes')
        self.line(parts=[(0.1, 0, 0), (2.0, 1000, 0.5), (0.35, 0, 0)], speech=(0.1, 2.1))
        self.line('V02', parts=[(0.1, 0, 0), (0.3, 1000, 0.5), (0.4, 1000, 0.12), (0.3, 1000, 0.5), (0.35, 0, 0)], speech=(0.1, 1.1))
        self.track(1.0, 1.5)
        data, _ = self.made()
        self.assertEqual([self.at(data, t) for t in (1.2, 2.0, 2.8)], ['D', 'B', 'D'])

    def test_frame_rates(self):
        self.style('shapes'); self.line()
        for fps, frames in ((24, 120), (25, 125), (30, 143), (23.976, 120), (60, 301)):
            with self.subTest(fps=fps):
                self.track(1.0, frames=frames, fps=fps)
                data, _ = self.made()                    # made() checks that duration is frames / fps
                self.assertEqual((data['fps'], data['frames'], data['cues'][-1]['end']), (fps, frames, round(frames / fps, 3)))
                self.assertAlmostEqual(self.rests(data)[0][1], 1.0, delta=0.021)

    def test_cut_by_the_scene(self):
        self.style('shapes')
        self.line(parts=[(0.1, 0, 0), (0.08, 2000, 0.03), (0.5, 1000, 0.5), (0.08, 2000, 0.03), (0.35, 0, 0)], speech=(0.18, 0.68))
        for at, frames, sound in ((0.02, 120, [0, 0.6]), (1.0, 37, [0.92, 1.542])):          # its soft ends run out of the scene
            self.track(at, frames=frames)
            got = self.made()[0]['lines'][0]['sound']
            for g, w in zip(got, sound): self.assertAlmostEqual(g, w, delta=0.021)
            self.assertTrue(0 <= got[0] < got[1] <= round(frames / 24, 3), got)
        self.records = []
        self.line(); self.line('V02', text='Six.'); self.track(-0.3, 4.3)
        data, _ = self.made()
        self.assertEqual((data['cues'][0]['value'], data['cues'][-1]['value']), ('B', 'D'))

    def test_same_again(self):
        self.style('shapes'); self.line(); self.track(1.0)
        def file():
            self.made()
            with open(os.path.join(self.out, 'S3-mouth-C01.json'), 'rb') as fh: return fh.read()
        first = file()
        self.assertEqual(file(), first)
        self.track(1.0)
        self.assertEqual(file(), first)

    def test_a_line_in_another_voice(self):
        """The mouth goes by the person's own voice, said at the same moments; the track is made of the other one."""
        self.line(); self.track(1.0); mine, _ = self.made(); plain = os.path.join(self.film, 'audio/plain/V01.wav'); line = os.path.join(self.film, 'audio/lines/V01.wav')
        os.makedirs(os.path.dirname(plain)); shutil.copy(line, plain); self.records.clear(); self.line(parts=[(0.1, 0, 0), (1.5, 1000, 0.5), (0.35, 0, 0)]); self.track(1.0); other, _ = self.made()
        self.assertNotEqual(other['cues'], mine['cues']); self.records[0]['plain'] = 'audio/plain/V01.wav'; self.json('audio/lines.json', self.records); self.track(1.0); again, _ = self.made()
        self.assertEqual(again['cues'], mine['cues']); self.assertEqual(again['lines'][0]['sha1'], other['lines'][0]['sha1']); self.assertNotEqual(again['wav_sha1'], mine['wav_sha1'])
        with open(plain, 'ab') as fh: fh.write(b' ')
        code, _, err = self.run_tool(); self.assertEqual(code, 1); self.assertIn("V01's line file audio/plain/V01.wav has changed", err)
        os.remove(plain); err = io.StringIO()
        with contextlib.redirect_stderr(err): self.assertEqual(dialogue.main(['--film', self.film, '--id', 'S3']), 1)
        self.assertIn('record.py --redo V01', err.getvalue())

    def test_refused(self):
        self.style('shapes')
        self.assertEqual(self.run_tool()[0], 2)
        self.line(); self.track(1.0)
        wav, take = os.path.join(self.film, 'audio/lines/V01.wav'), os.path.join(self.film, 'previz/S3/S3-previz-take-1.json')
        def refused(says):
            code, _, err = self.run_tool()
            self.assertEqual((code, len(err.strip().splitlines())), (1, 1), err)
            self.assertIn(says, err)
            self.assertIn('dialogue.py --id S3 again', err)
            self.assertEqual(sorted(os.listdir(self.out)), ['S3-dialogue.json', 'S3-dialogue.wav'])
        for path, says in ((wav, "V01's line file audio/lines/V01.wav has changed"), (take, 'S3-previz-take-1.json has changed')):
            with open(path, 'rb') as fh: was = fh.read()
            with open(path, 'ab') as fh: fh.write(b' ')
            refused(says)
            with open(path, 'wb') as fh: fh.write(was)
        track = os.path.join(self.out, 'S3-dialogue.wav')
        os.rename(track, self.dir + '/track.wav')
        code, _, err = self.run_tool()
        self.assertEqual((code, os.listdir(self.out)), (1, ['S3-dialogue.json']))
        self.assertIn('the track S3-dialogue.wav is missing', err)
        os.rename(self.dir + '/track.wav', track)
        os.rename(wav, wav + '.gone'); refused('is missing'); os.rename(wav + '.gone', wav)
        self.records[0]['character'] = None; self.records[0]['name'] = 'Anna'
        self.json('audio/lines.json', self.records); self.track(1.0); refused('V01 has no character')
        self.records[0]['character'] = 'C01'; self.json('audio/lines.json', self.records); self.track(1.0)
        os.remove(os.path.join(self.film, 'blender/style.json'))
        code, _, err = self.run_tool()
        self.assertEqual(code, 1); self.assertIn('style.py copy', err)

    def test_tidy(self):
        for pieces, want in (([(0, 100, 'C'), (100, 110, 'D'), (110, 300, 'E')], [(0, 100, 'C'), (100, 300, 'E')]),
                             ([(0, 100, 'C'), (100, 130, 'D'), (130, 200, 'C')], [(0, 200, 'C')]),
                             ([(0, 10, 'C'), (500, 600, 'D')], [(500, 600, 'D')]), ([], [])):
            self.assertEqual(lipsync.tidy(pieces), want)

    def test_example(self):
        with open(EXAMPLE, encoding='utf-8') as fh: s = fh.read()
        data = json.loads(s)
        self.rules(data)
        self.assertEqual(lipsync.text(data), s)


if __name__ == '__main__':
    unittest.main()
