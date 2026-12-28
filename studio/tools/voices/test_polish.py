"""Offline tests of the standard edit of a person's own recording (polish.py), and of record.py, which builds a line with it.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/voices/test_polish.py [-v]
The voice is made here (a buzz with formants, and hiss for its s sounds), and so are its rooms (fixtures/polish/): no recording of
a person, no Whisper. They hold the rules; how good it sounds is fixtures/polish/measure_polish.py's. Needs numpy and ffmpeg."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, 'fixtures', 'polish')]
import numpy as np
import film, measure, polish, speech
from measure_polish import ROOMS, noise, recorded, write
RATE = polish.RATE
GO = [(0.0, 0.5), (0.62, 1.2), (1.75, 2.3), (2.42, 3.1)]             # s: the words of the made voice, two goes with a pause between


def voice(go=GO, s=0.09):
    """A dry voice that speaks at these times; each word starts with an s of s seconds."""
    rng = np.random.default_rng(4); n = int((go[-1][1] + 0.05) * RATE); t = np.arange(n) / RATE; pitch = 120 + 12 * np.sin(2 * np.pi * 0.7 * t); at = np.cumsum(pitch) / RATE
    f = np.fft.rfftfreq(n, 1 / RATE); shape = sum(g / (1 + ((f - c) / w) ** 2) for c, w, g in ((500, 90, 1), (1400, 130, 0.45), (2600, 180, 0.25), (3600, 300, 0.1)))
    buzz = np.fft.irfft(np.fft.rfft(np.sum([np.sin(2 * np.pi * k * at) / k for k in range(1, 40)], 0)) * shape, n)
    hiss = np.fft.irfft(np.fft.rfft(rng.normal(0, 1, n)) * ((f > 4500) & (f < 11000)), n); x = np.zeros(n)
    for a, b in go:
        i, j, k = int(a * RATE), int((a + s) * RATE), int(b * RATE); fade = np.minimum(1, np.minimum(np.arange(k - j), np.arange(k - j)[::-1]) / (0.015 * RATE))
        x[i:j] += hiss[i:j] / hiss.std() * 0.05 * np.hanning(j - i) ** 0.5; x[j:k] += buzz[j:k] / buzz.std() * 0.2 * fade * (1 + 1.5 * np.exp(-((np.arange(k - j) / (k - j) - 0.5) / 0.1) ** 2))
    return x


class Sound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(prefix='polish-'); cls.addClassCleanup(shutil.rmtree, cls.d, True)
        home = mock.patch.dict(os.environ, HARNESS_DIR=cls.d); home.start(); cls.addClassCleanup(home.stop); cls.dry = voice(); cls.got = {}
        for room in ROOMS:
            src = cls.at(room); write(src, recorded(cls.dry, room))
            with open(src, 'rb') as fh: before = fh.read()
            for how in polish.HOW: cls.got[room, how] = polish.polish(src, cls.at(room, how), how)
            with open(src, 'rb') as fh: assert fh.read() == before, 'the recording was changed'

    @classmethod
    def at(cls, *name): return os.path.join(cls.d, '-'.join(name).replace(' ', '_') + '.wav')

    def did(self, room, how='clean'): return ' '.join(self.got[room, how]['did'])

    def test_no_word_moves(self):
        for room in ROOMS:
            files = {how: polish.samples(self.at(room, how)) for how in polish.HOW}
            self.assertEqual(len({len(x) for x in files.values()}), 1, room)
            self.assertEqual(len({tuple(self.got[room, how]['speech']) for how in polish.HOW}), 1, room)
            a, b = self.got[room, 'clean']['speech']
            self.assertTrue(film.LEAD - 0.01 <= a <= film.LEAD + (0.26 if room == 'street' else 0.06), (room, a))      # some of the street may be kept
            if room != 'echo': self.assertAlmostEqual(b - a, GO[-1][1], delta=0.06, msg=room)       # an echo rings on
            for how in ('clean', 'studio'):
                e, f = (speech.level(files[h]) for h in ('raw', how)); far = range(-6, 7); k = np.arange(20, len(e) - 20)
                off = max(far, key=lambda d: np.corrcoef(e[k], f[k + d])[0, 1]); self.assertLessEqual(abs(off) * speech.HOP, 10, (room, how))

    def test_a_filter_that_is_late_is_put_back(self):
        x = np.pad(self.dry, 5000)
        for late in (0, 25, 40): self.assertLess(np.abs(polish.ff(x, f'adelay={late}') - x)[5000:-5000].max(), 1e-3)

    def test_loudness_and_peaks(self):
        for (room, how), g in self.got.items():
            p = self.at(room, how); self.assertAlmostEqual(measure.speech_level(p), polish.LEVEL, delta=0.5, msg=(room, how))
            self.assertLessEqual(polish.true_peak(polish.samples(p) / polish.FULL), polish.PEAK, (room, how))
        loud = self.at('loud'); g = polish.polish(self.at('clicks'), loud, 'raw', level=-8.0)                   # the limiter has work to do
        self.assertLessEqual(polish.true_peak(polish.samples(loud) / polish.FULL), polish.PEAK)
        self.assertEqual(g['seconds'], self.got['clicks', 'raw']['seconds'])

    def test_what_is_in_it_is_taken_down(self):
        under = lambda room, how: self.got[room, how]['after']
        for room, least in (('fan', 8), ('hum', 12), ('very quiet', 8), ('street', 3)):
            self.assertGreater(under(room, 'clean') - under(room, 'raw'), least, room); self.assertGreater(under(room, 'studio'), under(room, 'raw'), room)
        pause = slice(int((film.LEAD + GO[1][1] + 0.08) * 48000), int((film.LEAD + GO[2][0] - 0.05) * 48000))
        most = lambda how: np.abs(polish.samples(self.at('clicks', how))[pause]).max()
        self.assertGreater(most('raw'), 8 * most('clean'))
        top = lambda how: (lambda x: np.mean(np.abs(x) > 0.97 * np.abs(x).max()))(polish.samples(self.at('too loud', how)))
        self.assertGreater(top('raw'), 20 * top('clean'))                       # the flat tops are rounded again

    def test_it_says_what_it_did_and_does_only_what_is_needed(self):
        for room, words in (('fan', 'steady noise'), ('hum', 'hum of 100 to'), ('clicks', 'clicks'), ('too loud', 'rebuilt')):
            for other in ROOMS: (self.assertIn if other == room or (words == 'steady noise' and other != 'too loud') else self.assertNotIn)(words, self.did(other), (words, other))
        self.assertEqual({self.did(room, 'raw') for room in ROOMS}, {''})
        for room in ROOMS: self.assertTrue(self.did(room, 'studio').startswith(self.did(room)) and '3:1' in self.did(room, 'studio'), room)
        harsh = self.at('harsh'); write(harsh, recorded(polish.ff(self.dry, 'highshelf=f=5000:g=20'), 'quiet room'))
        self.assertIn('s sounds softened', ' '.join(polish.polish(harsh, self.at('harsh', 'studio'), 'studio')['did'])); self.assertNotIn('s sounds', self.did('quiet room', 'studio'))

        noisy = self.at('noisy'); x = recorded(self.dry, 'quiet room'); write(noisy, x + np.random.default_rng(3).normal(0, 10 ** (-29 / 20), len(x)))
        g = polish.polish(noisy, self.at('noisy', 'studio'), 'studio'); self.assertIn('studio steps left out', g['did'][-1]); self.assertEqual(g['rating'], 'again')

    def test_a_tap_on_record_or_stop_is_no_speech(self):
        loud = np.percentile(speech.level(self.dry * polish.FULL) - speech.FULL, 95); db = lambda v: 10 ** ((loud + v) / 20); z = lambda s: np.zeros(int(s * RATE)); t = np.arange(int(0.04 * RATE)) / RATE
        tap = (np.sin(2 * np.pi * 240 * t) + np.random.default_rng(5).normal(0, 0.5, len(t))) * np.exp(-t / 0.012); tap /= np.sqrt(np.mean(tap ** 2))
        word = lambda s, v: (lambda w: w / np.sqrt(np.mean(w[w != 0] ** 2)) * db(v))(voice([(0, s)], s=0.02)); room = lambda n: noise(n, -3, np.random.default_rng(6), 150, 4000) * db(-30)       # music, say
        said = [(0.8, 2.0), (2.5, 3.9)]; end = 0.8 + GO[-1][1]                  # what Whisper hears of the voice, 0.8 s in
        def cut(name, before, after, words):
            x = np.concatenate([before, self.dry, after]); x += room(len(x)); p = self.at(name); write(p, x); js = p[:-4] + '.stt.json'
            if os.path.exists(js): os.remove(js)
            if words is not None:
                with open(js, 'w') as fh: json.dump([dict(text=(*t, 'word')[0], start=a, end=b) for a, b, *t in words], fh)
            g = polish.polish(p, self.at(name, 'out'), 'clean'); return g['speech'][1] - g['speech'][0], polish.samples(self.at(name, 'out')) / polish.FULL, g
        lead = lambda *p: np.concatenate([*p, z(0.8 - sum(map(len, p)) / RATE)]); long = GO[-1][1]
        for v in (-4, -19):
            for words in (None, said, [(0.0, 2.0), (2.5, 4.4)]):                # stretched over the silences, and the taps in them
                with self.subTest(tap=v, words=words):
                    n, y, g = cut('taps', lead(z(0.2), tap * db(v)), np.concatenate([z(0.28), tap * db(v), z(0.4)]), words)
                    self.assertAlmostEqual(n, long, delta=0.08); after = y[int((g['speech'][1] + 0.1) * RATE):]
                    self.assertLess(np.abs(after).max(), 0.3 * np.abs(y).max())  # nor is it heard in the room the line keeps
        for name, w, words in (('no', word(0.2, -5), [*said, (4.4, 4.7)]), ('soft yes', word(0.24, -18), [*said, (4.45, 4.8)]), ('soft yes', word(0.24, -18), None), ('no', word(0.12, -8), [*said, (4.3, 4.6)])):
            with self.subTest(name, words=words):
                n, _, _ = cut(name, z(0.8), np.concatenate([z(0.5), w, z(0.35), tap * db(-6), z(0.3)]), words); self.assertAlmostEqual(n, long + 0.05 + 0.5 + len(w) / RATE, delta=0.12)       # the word stays, the tap does not
        uh = lambda s, v: (lambda w: w / np.sqrt(np.mean(w ** 2)) * db(v))(voice([(0, s)], s=0)[:int(s * RATE)])
        k = np.random.default_rng(3).normal(0, 1, int(0.11 * RATE)); k[RATE // 50:] *= 0.4; k = np.concatenate([k[:int(0.05 * RATE)] * 0.6, uh(0.06, 0) / db(0)]) * db(-4)       # its burst and breath, and the start of a vowel
        thanks = [*said[:1], (2.5, 3.9, 'Thank'), (4.35, 4.5, 'you.')]; nobody = [*said, (4.05, 4.3, 'Thank'), (4.3, 4.5, 'you.')]
        for name, w, words in (('uh', uh(0.12, -6), said), ('uh', uh(0.12, -6), None), ('short uh', uh(0.07, -6), said), ('K', k, said), ('Thank you', uh(0.11, -6), thanks)):
            with self.subTest(name, words=words): n, _, _ = cut(name, z(0.8), np.concatenate([z(0.45), w, z(0.5)]), words); self.assertAlmostEqual(n, long + 0.05 + 0.45 + len(w) / RATE, delta=0.08)      # Whisper leaves such sounds out
        n, _, _ = cut('nobody', z(0.8), np.concatenate([z(0.6), tap * db(-6), z(0.9)]), nobody); self.assertAlmostEqual(n, long, delta=0.08)     # a "Thank you." over silence keeps no tap
        n, _, _ = cut('no first', np.concatenate([word(0.12, -6), z(0.6)]), z(0.5), [(0.0, 0.2), *said]); self.assertGreater(n, long + 0.6)

    def test_studio_keeps_the_s_down_and_the_quiet_quiet(self):
        rng = np.random.default_rng(7); breath = noise(int(0.4 * RATE), -3, rng, 400, 7000) * np.hanning(int(0.4 * RATE)) ** 0.5
        breath *= 10 ** ((np.percentile(speech.level(self.dry * polish.FULL) - speech.FULL, 95) - 22) / 20); pad = np.zeros(RATE // 2); x = np.concatenate([self.dry, pad, breath, pad, self.dry])
        at = slice(int(1.2 * RATE) + len(self.dry) + len(pad), int(1.2 * RATE) + len(self.dry) + len(pad) + len(breath)); loud = lambda y: 10 * np.log10(np.mean(y[at] ** 2)) - measure.level_of(y * polish.FULL)
        for more in (8, 14, 20, 0):
            y = recorded(polish.ff(x, f'highshelf=f=5000:g={more}'), 'quiet room'); clean, _ = polish.cleaned(y, polish.hear(y)); studio, _ = polish.studio(clean)
            self.assertLess(polish.tone_of(studio)[2], max(polish.tone_of(clean)[2], polish.ESS) + 1, more)      # the s sounds against the vowels
            if not more: self.assertLess(loud(studio) - loud(clean), 4)

    def test_a_long_echo_is_an_echo(self):
        for ring in (1.0, 1.5, 2.5):
            rng = np.random.default_rng(3); x = recorded(self.dry, 'quiet room'); n = len(x); k = int(ring * RATE); h = rng.normal(0, 1, k) * 10 ** (-3 * np.arange(k) / RATE / ring)
            h[:RATE // 250] = 0; h *= 1.4 / np.sqrt(np.sum(h ** 2)); h[0] = 1; y = np.fft.irfft(np.fft.rfft(x, 2 * n) * np.fft.rfft(h, 2 * n), 2 * n)[:n]
            self.assertIn('echoes', polish.verdict(polish.hear(y + noise(n, -3, rng) * 10 ** (-72 / 20)))[1], ring)
        for dry in (self.dry, self.dry[:int(1.2 * RATE)]): self.assertNotIn('echoes', polish.verdict(polish.hear(dry * 0.3))[1])

    def test_noise_is_only_told_from_a_pause(self):
        x = voice([(0, 0.4), (0.4, 0.8), (0.8, 1.2)], s=0.05); x = x + np.random.default_rng(2).normal(0, 1e-3, len(x)); m = polish.hear(x)
        self.assertFalse(m['pause']); self.assertNotIn('noise', polish.verdict(m)[1]); self.assertNotIn('noise', ' '.join(polish.cleaned(x, m)[1] + polish.studio(x)[1]))

    def test_a_long_recording_is_measured_once(self):
        p = self.at('long'); x = recorded(self.dry, 'fan'); write(p, np.concatenate([x] * 7)); m = polish.measured(p)[1]; polish.HEARD.clear()
        with mock.patch.object(polish, 'hear', side_effect=AssertionError): again = polish.measured(p)[1]
        self.assertEqual(json.dumps(again, default=list), json.dumps(m, default=list)); a, b = self.at('long', 'a'), self.at('long', 'b')
        polish.polish(p, a, end=5.0); polish.HEARD.clear(); polish.HEARD[os.path.realpath(p), os.path.getmtime(p)] = polish.samples(p) / polish.FULL, m; polish.polish(p, b, end=5.0)
        with open(a, 'rb') as f, open(b, 'rb') as g: self.assertEqual(f.read(), g.read())

    def test_the_verdict(self):
        rating = {room: self.got[room, 'raw']['rating'] for room in ROOMS}
        self.assertEqual(rating, {'quiet room': 'good', 'fan': 'fine', 'street': 'fine', 'hum': 'fine', 'clicks': 'fine', 'too loud': 'again', 'very quiet': 'again', 'echo': 'fine'})
        said = {room: self.got[room, 'raw']['words'] for room in ROOMS}
        for room, word in (('too loud', 'too loud'), ('very quiet', 'very quiet'), ('echo', 'echoes'), ('fan', 'noise')): self.assertIn(word, said[room])
        self.assertTrue(all(w.count('. ') == 0 for w in said.values()), 'one sentence')
        phone = self.at('phone')[:-4] + '.m4a'                                   # an m4a rounds the flat tops: still told
        subprocess.run([film.FFMPEG, '-y', '-v', 'error', '-i', self.at('too loud'), '-c:a', 'aac', '-b:a', '64k', phone], check=True)
        self.assertEqual(polish.verdict(polish.measured(phone)[1])[0], 'again')
        write(self.at('nobody'), np.random.default_rng(1).normal(0, 1e-4, RATE)); self.assertEqual(polish.verdict(polish.measured(self.at('nobody'))[1]), ('again', 'No voice was heard in it.'))
        with self.assertRaises(ValueError): polish.polish(self.at('nobody'), self.at('x'))
        full = self.at('full'); x = recorded(self.dry, 'quiet room'); write(full, x / np.abs(x).max())              # as loud as can be, and whole
        self.assertEqual(polish.measured(full)[1]['clipped'] >= polish.CLIPPED, False)


class InAFilm(unittest.TestCase):
    """A line built from a recording, with the choice in voices/polish.json; own_voice.py's part is written by hand here."""
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='polish-film-'); self.addCleanup(shutil.rmtree, self.d, True); self.film = os.path.join(self.d, 'the-film')
        for d in ('voices', 'audio/own', 'audio/raw'): os.makedirs(os.path.join(self.film, d))
        self.put('voices/spec.py', "LINES = [('V01', 'C01', '', ['Not once.']), ('V02', 'C01', '', ['Not once.'])]\n")
        self.put('voices/cast.json', json.dumps({'C01': dict(name='Agnes', voice_type='own', voice_id=None)}))
        x = recorded(voice(), 'fan'); self.own = os.path.join(self.film, 'audio', 'own', 'kitchen.wav'); write(self.own, np.concatenate([x, x])); long = len(x) / RATE
        for k, (lid, more) in enumerate((('V01', {}), ('V02', {}))):
            a, b = k * long + 0.4, (k + 1) * long - 0.3; take = os.path.join(self.film, 'audio', 'raw', f'{lid}-agnes-1.own.wav')
            write(take, np.concatenate([x, x])[int(a * RATE):int(b * RATE)])
            self.put(f'audio/raw/{lid}-agnes-1.own.stt.json', json.dumps(dict(words=[dict(text='Not', start=0.8, end=1.3), dict(text='once.', start=1.4, end=3)], recording='audio/own/kitchen.wav', cut_from=a, cut_to=b)))
        self.env = dict(os.environ, FILM=self.film, HARNESS_APP=self.d, PYTHONDONTWRITEBYTECODE='1', HARNESS_UV=os.path.join(self.d, 'no-whisper')); self.env.pop('HARNESS_DIR', None)

    def put(self, rel, text):
        with open(os.path.join(self.film, rel), 'w', encoding='utf-8') as fh: fh.write(text)

    def read(self, rel):
        with open(os.path.join(self.film, rel), 'rb') as fh: return fh.read()

    def tool(self, name, *args, code=0):
        r = subprocess.run([sys.executable, os.path.join(HERE, name), *args], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr); return r.stdout + r.stderr

    def lines(self): return {l['id']: l for l in json.loads(self.read('audio/lines.json'))}

    def how(self): return [l['takes'][0]['polish']['how'] for l in self.lines().values()]

    def test_a_line_before_its_character_before_the_default(self):
        out = self.tool('record.py'); self.assertEqual(self.how(), ['clean', 'clean']); self.assertIn('clean: rumble under 80 Hz cut, steady noise taken down; noise ', out)
        first, own = self.read('audio/lines/V01-agnes.wav'), self.read('audio/own/kitchen.wav')
        self.tool('polish.py', 'choose', 'C01', 'studio'); self.tool('polish.py', 'choose', 'V02', 'raw')
        self.assertEqual(json.loads(self.read('voices/polish.json')), {'C01': 'studio', 'V02': 'raw'})
        self.assertIn('NOT built again (pass --redo V01 V02', self.tool('record.py')); self.assertEqual((self.how(), self.read('audio/lines/V01-agnes.wav')), (['clean', 'clean'], first))
        old = self.lines(); self.tool('record.py', '--redo', 'V01', 'V02'); new = self.lines(); self.assertEqual(self.how(), ['studio', 'raw'])
        self.assertEqual([(l['seconds'], l['speech_start'], l['speech_end']) for l in old.values()], [(l['seconds'], l['speech_start'], l['speech_end']) for l in new.values()])
        self.tool('polish.py', 'choose', 'C01', 'V02', 'default'); self.tool('record.py', '--changed'); self.assertEqual(self.how(), ['clean', 'clean'])
        self.assertEqual((self.read('audio/lines/V01-agnes.wav'), self.read('audio/own/kitchen.wav')), (first, own))      # the same edit, the same file
        self.tool('polish.py', 'choose', 'V01', 'Studio'); self.assertEqual(polish.choices(self.film), {'V01': 'studio'}); self.tool('polish.py', 'choose', 'V01', 'default')
        self.assertIn('invalid choice', self.tool('polish.py', 'choose', 'V01', 'loud', code=2)); self.assertIn('name lines (V05)', self.tool('polish.py', 'choose', '../x', 'raw', code=1))

    def test_a_choice_broken_by_hand_is_said_and_kept(self):
        self.tool('record.py'); lines = self.read('audio/lines.json')
        for broken, says in (('{"V01": "raw", "C01": "studio",}', "can't be read"), ('[]', 'has to be'), ('{"V01": "loud", "C01": 3}', '"V01": "loud", "C01": 3, which is none of raw')):
            self.put('voices/polish.json', broken)
            for args in (('record.py', '--changed'), ('polish.py', 'choose', 'V02', 'raw'), ('polish.py', 'preview', self.own, '--line', 'V01'), ('own_voice.py', self.own)): self.assertIn(says, self.tool(*args, code=1), args)
            self.assertEqual((self.read('voices/polish.json').decode(), self.read('audio/lines.json')), (broken, lines))
        self.put('voices/polish.json', '{"V01": "Raw"}'); self.tool('record.py', '--changed'); self.assertEqual(self.how(), ['raw', 'clean'])

    def test_a_take_from_before_stays_as_it_was_made(self):
        note = json.loads(self.read('audio/raw/V01-agnes-1.own.stt.json')); self.put('audio/raw/V01-agnes-1.own.stt.json', json.dumps(dict(note, clean=True)))
        self.tool('record.py'); l = self.lines()['V01']; preview = lambda: json.loads(self.tool('polish.py', 'preview', self.own, '--line', 'V01'))
        self.assertNotIn('polish', l['takes'][0]); self.assertAlmostEqual(measure.speech_level(os.path.join(self.film, l['file'])), polish.LEVEL, delta=0.5)
        now = self.read(l['file']); self.assertNotIn('V01', self.tool('record.py', '--changed')); self.assertEqual(self.read(l['file']), now)
        self.tool('record.py', '--redo', 'V01'); self.assertEqual(self.read(l['file']), now); self.assertFalse(preview()['in_film'])
        # until somebody chooses: then it has that edit, which is what the preview plays; and back
        self.tool('polish.py', 'choose', 'C01', 'studio'); self.assertIn('--redo V01', self.tool('record.py')); self.tool('record.py', '--redo', 'V01'); got = preview()
        with open(got['after_file'], 'rb') as fh: self.assertEqual(fh.read(), self.read(l['file']))
        self.assertEqual((got['in_film'], got['how'], self.how()[0]), (True, 'studio', 'studio'))
        self.tool('polish.py', 'choose', 'C01', 'default'); self.tool('record.py', '--changed'); self.assertEqual(self.read(l['file']), now)

    def test_a_killed_rebuild_changes_nothing(self):
        """The file and what lines.json says of it change together: a raw file never bears the word clean."""
        self.tool('record.py'); had = self.read('audio/lines/V01-agnes.wav'), self.read('audio/lines.json'); self.tool('polish.py', 'choose', 'V01', 'raw')
        killed = f"import os, runpy, sys; sys.path.insert(0, {HERE!r}); import measure; measure.f0 = lambda p: os._exit(9); sys.argv = ['record.py', '--redo', 'V01']; runpy.run_path({os.path.join(HERE, 'record.py')!r}, run_name='__main__')"
        self.assertEqual(subprocess.run([sys.executable, '-c', killed], env=self.env).returncode, 9)      # the new file was made by then
        self.assertEqual((self.read('audio/lines/V01-agnes.wav'), self.read('audio/lines.json')), had)
        self.tool('record.py', '--redo', 'V01'); self.assertEqual(self.how(), ['raw', 'clean']); self.assertNotEqual(self.read('audio/lines/V01-agnes.wav'), had[0]); self.assertFalse(os.path.exists(os.path.join(self.film, 'audio', '.tmp')))

    def test_a_recording_that_is_gone(self):
        os.remove(self.own); self.tool('record.py'); self.assertEqual(self.how(), ['clean', 'clean'])       # from the take: it is as recorded too

    def test_the_preview_is_what_the_film_gets(self):
        self.tool('record.py'); before = sorted(os.path.join(d, f) for d, _, fs in os.walk(self.film) for f in fs)
        ask = lambda *a: json.loads(self.tool('polish.py', 'preview', self.own, *a)); got = ask('--line', 'V02')
        with open(got['after_file'], 'rb') as fh: self.assertEqual(fh.read(), self.read('audio/lines/V02-agnes.wav'))
        self.assertTrue(got['after_file'].startswith(os.path.join(self.d, 'harness', 'voice-previews') + os.sep))
        self.assertEqual(sorted(os.path.join(d, f) for d, _, fs in os.walk(self.film) for f in fs), before)
        a, b = (measure.speech_level(got[k]) for k in ('before_file', 'after_file')); self.assertAlmostEqual(a, b, delta=0.5); self.assertEqual(measure.dur(got['before_file']), measure.dur(got['after_file']))
        made = os.stat(got['after_file']).st_mtime_ns; self.assertEqual(ask('--line', 'V02'), got); self.assertEqual(os.stat(got['after_file']).st_mtime_ns, made)      # kept, not made twice
        self.assertNotEqual(ask('--line', 'V02', '--how', 'studio')['after_file'], got['after_file'])
        home = os.path.dirname(os.path.dirname(got['after_file'])); os.utime(os.path.dirname(got['after_file']), (1, 1)); ask(); self.assertEqual(len(os.listdir(home)), 2)     # an old one goes
        self.assertEqual(json.loads(self.tool('polish.py', 'check', self.own))['rating'], 'fine')
        with open(os.path.join(self.d, 'notes.m4a'), 'w') as fh: fh.write('no sound at all')
        self.assertEqual(json.loads(self.tool('polish.py', 'check', fh.name))['words'], "This file can't be read as sound."); self.assertIn("can't be read as sound", self.tool('polish.py', 'preview', fh.name, code=1))
        self.assertIn('no such recording', self.tool('polish.py', 'preview', os.path.join(self.d, 'nothing.m4a'), code=1))


if __name__ == '__main__':
    unittest.main()
