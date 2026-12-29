"""Offline tests of a Blender scene's dialogue track (dialogue.py): the lines on time at 24 and 25 fps, overlaps summed,
the exact length, a silent scene, matching by id (first, its speaker checked), by words and repeats in order, the refusals
(nothing written, a failed write too), the head (lead room and speech), tail, overrun and peak warnings, a re-run byte
for byte, --from a beauty render's plan, and the generation folder the previz kit finds (generations/ or blocks/).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_dialogue.py [-v]
Needs ffmpeg (HARNESS_FFMPEG or on PATH). Each case makes a tiny film under the studio's scratch.nosync/: tone bursts with
known silence before and after as the line files (44.1 kHz, as record.py writes them), a hand-written audio/lines.json,
voices/cast.json and previz take JSON. The folder is removed after."""
import array, json, os, shutil, subprocess, sys, tempfile, unittest, wave
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import dialogue
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
DIALOGUE = os.path.join(HERE, 'dialogue.py')
FFMPEG = os.environ.get('HARNESS_FFMPEG') or 'ffmpeg'
RATE = 48000
FLOOR = 32768 * 10 ** (-40 / 20)                         # -40 dBFS
CAST = {'C01': {'name': 'Anna'}, 'C02': {'name': 'Ben'}}


def tone(path, lead, speech, tail, freq=440, volume=1.0):
    """A line file: lead s of silence, a tone of speech s (the words), tail s of silence; 44.1 kHz mono."""
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'lavfi', '-i', f'sine=f={freq}:r=44100:d={speech}',
                    '-af', f'volume={volume},adelay={int(lead * 1000)},apad=pad_dur={tail}', '-ac', '1', '-ar', '44100',
                    '-c:a', 'pcm_s16le', path], check=True)


def run(*args):
    r = subprocess.run([sys.executable, DIALOGUE, *args], capture_output=True, text=True,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    return r.returncode, r.stdout, r.stderr


def samples(path):
    with wave.open(path) as w:
        info = (w.getnchannels(), w.getframerate(), w.getsampwidth())
        a = array.array('h'); a.frombytes(w.readframes(w.getnframes()))
    if sys.byteorder == 'big': a.byteswap()
    return info, a


def onset(a, start):
    """The first sample at or after start above -40 dBFS."""
    return next(i for i in range(start, len(a)) if abs(a[i]) > FLOOR)


class Track(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.dir = tempfile.mkdtemp(prefix='dialogue-', dir=SCRATCH)
        self.film = os.path.join(self.dir, 'the-film')
        for d in ('audio/lines', 'voices', 'previz/S3', 'generations'):
            os.makedirs(os.path.join(self.film, d))
        self.json('voices/cast.json', CAST)
        self.records = []

    def tearDown(self):
        shutil.rmtree(self.dir, True)

    def json(self, rel, data):
        with open(os.path.join(self.film, rel), 'w', encoding='utf-8') as fh: json.dump(data, fh)

    def line(self, vid, cid, text, lead=0.1, speech=0.5, tail=0.35, **kw):
        """A recorded line, as record.py leaves it: its wav and its record in lines.json."""
        rel = f'audio/lines/{vid}-{CAST[cid]["name"].lower()}.wav'
        tone(os.path.join(self.film, rel), lead, speech, tail, **kw)
        self.records.append(dict(id=vid, character=cid, name=CAST[cid]['name'], file=rel, text=text,
                                 seconds=round(lead + speech + tail, 2), speech_start=lead, speech_end=lead + speech))
        self.json('audio/lines.json', self.records)

    def take(self, lines, fps=24, frames=120, n=1, G='S3'):
        self.json(f'previz/{G}/{G}-previz-take-{n}.json', dict(generation=G, take=n, fps=fps, frames=frames,
                  duration=round(frames / fps, 2), ratio='9:16', lines=lines))

    def made(self, G='S3', root='generations'):
        d = os.path.join(self.film, root, G, 'blender')
        info, a = samples(os.path.join(d, f'{G}-dialogue.wav'))
        with open(os.path.join(d, f'{G}-dialogue.json'), encoding='utf-8') as fh: data = json.load(fh)
        return info, a, data

    def nothing_written(self):
        self.assertFalse(os.path.exists(os.path.join(self.film, 'generations', 'S3', 'blender')))

    def test_on_time(self):
        for fps, frames in ((24, 120), (25, 125)):
            with self.subTest(fps=fps):
                self.records = []
                self.line('V01', 'C01', "You're late.", lead=0.1)
                self.line('V02', 'C02', 'I know. (beat) Sorry.', lead=0.13, freq=330)
                self.take([dict(who='ANNA', text="You're late.", t=[0.5, 1.0]),
                           dict(who='BEN', text='I know. Sorry.', t=[2.25, 2.8])], fps, frames)
                code, out, err = run('--film', self.film, '--id', 'S3')
                self.assertEqual(code, 0, err)
                self.assertEqual(out.strip(), 'S3: 2 lines, 2 characters, 5.000 s → generations/S3/blender/S3-dialogue.wav')
                info, a, data = self.made()
                self.assertEqual(info, (1, RATE, 2))
                self.assertEqual(len(a), round(frames * RATE / fps))
                self.assertEqual(data['samples'], len(a))
                for x, rec in zip(data['lines'], self.records):
                    t0 = x['t'][0]
                    self.assertEqual(round((t0 - rec['speech_start']) * RATE), round(x['offset'] * RATE))
                    self.assertLessEqual(abs(onset(a, round((t0 - 0.3) * RATE)) / RATE - t0), 1 / fps)
                self.assertEqual(data['spans'], {'C01': [[0.5, 1.0]], 'C02': [[2.25, 2.75]]})
                self.assertEqual(data['warnings'], [])
                self.assertEqual(data['gain_db'], 0.0)
                self.assertEqual(data['lines'][0]['file'], 'audio/lines/V01-anna.wav')
                self.assertEqual(sorted(data['lines'][0]), ['character', 'cut_head', 'cut_tail', 'file', 'id', 'offset',
                                                            'sha1', 'speech', 'spoken', 't', 'text', 'who'])
                self.assertEqual(data['lines'][1]['spoken'], 'I know. Sorry.')

    def test_offset_sample_exact(self):
        self.line('V01', 'C01', 'Hi.', lead=0.1)
        self.take([dict(who='ANNA', text='Hi.', t=[1.0417, 1.6])])
        self.assertEqual(run('--film', self.film, '--id', 'S3')[0], 0)
        _, a, _ = self.made()
        off = round((1.0417 - 0.1) * RATE)
        src = dialogue.decode(os.path.join(self.film, 'audio/lines/V01-anna.wav'))
        self.assertEqual(list(a[off:off + len(src)]), list(src))
        self.assertTrue(all(x == 0 for x in a[:off]))

    def test_overlap_sums(self):
        self.line('V01', 'C01', 'Listen to me, I was', speech=1.2)
        self.line('V02', 'C02', 'Stop.', freq=330)
        self.take([dict(who='ANNA', text='Listen to me, I was', t=[0.5, 1.7]), dict(who='BEN', text='Stop.', t=[1.2, 1.7])])
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 0, err)
        _, a, data = self.made()
        x = [dialogue.decode(os.path.join(self.film, r['file'])) for r in self.records]
        offs = [round((t0 - 0.1) * RATE) for t0 in (0.5, 1.2)]
        mix = [0] * len(a)
        for src, off in zip(x, offs):
            for i, v in enumerate(src): mix[off + i] += v
        self.assertTrue(all(abs(p - q) <= 1 for p, q in zip(a, mix)))
        self.assertEqual([l['cut_tail'] for l in data['lines']], [0.0, 0.0])
        self.assertEqual(data['spans'], {'C01': [[0.5, 1.7]], 'C02': [[1.2, 1.7]]})

    def test_no_lines(self):
        os.remove(os.path.join(self.film, 'voices', 'cast.json'))
        self.take([], fps=25, frames=101)
        code, out, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 0, err)
        self.assertIn('no lines in S3: a silent track', out)
        info, a, data = self.made()
        self.assertEqual((info, len(a), max(a), min(a)), ((1, RATE, 2), round(101 * RATE / 25), 0, 0))
        self.assertEqual((data['lines'], data['spans'], data['warnings']), ([], {}, []))

    def test_match_by_id_words_and_repeats(self):
        self.line('V01', 'C01', 'Again.')
        self.line('V02', 'C02', 'What did you say?', freq=330)
        self.line('V03', 'C01', 'Again.', freq=550)
        self.line('V04', 'C02', 'Twenty-three [quietly] (beat) steps.', freq=660)
        self.take([dict(who='ANNA', text='Again.', t=[0.3, 0.8]),
                   dict(who='BEN', text='Say what?', t=[1.0, 1.5], id='V02'),
                   dict(who='ANNA', text='again', t=[2.0, 2.5]),
                   dict(who='BEN', text='Twenty three steps!', t=[3.0, 3.5])], frames=120)
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 0, err)
        lines = self.made()[2]['lines']
        self.assertEqual([l['id'] for l in lines], ['V01', 'V02', 'V03', 'V04'])
        self.assertEqual([l['spoken'] for l in lines], ['Again.', 'What did you say?', 'Again.', 'Twenty-three steps.'])
        self.assertEqual(lines[1]['text'], 'Say what?')

    def test_a_narrator_with_no_figure(self):
        """a voice no figure has is placed as any other, with spans of its own; ANNA alone is in the scene"""
        with mock.patch.dict(CAST, C03={'name': 'Narrator', 'voice_type': 'own'}):
            self.json('voices/cast.json', CAST); os.makedirs(os.path.join(self.film, 'blender'))
            self.json('blender/cast.json', {'cast': {'ANNA': {'cid': 'C01', 'version': 1}}}); self.json('previz/film.json', {'cast': {'ANNA': {}}})
            self.line('V01', 'C03', 'Nobody saw it.'); self.line('V02', 'C01', 'I did.', freq=330)
        self.take([dict(who='NARRATOR', text='Nobody saw it.', t=[0.5, 1.0]), dict(who='ANNA', text='I did.', t=[1.5, 2.0])])
        code, out, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual((code, out.split(' → ')[0]), (0, 'S3: 2 lines, 2 characters, 5.000 s'), err)
        _, a, data = self.made()
        self.assertEqual([(l['id'], l['character'], l['who']) for l in data['lines']], [('V01', 'C03', 'NARRATOR'), ('V02', 'C01', 'ANNA')])
        self.assertEqual(data['spans'], {'C03': [[0.5, 1.0]], 'C01': [[1.5, 2.0]]}); self.assertLess(onset(a, 0) / RATE, 0.55)

    def test_ids_claimed_first(self):
        self.line('V01', 'C01', 'Again.')
        self.line('V02', 'C01', 'Again.', freq=550)
        self.line('V03', 'C02', 'No.', freq=330)
        self.take([dict(who='ANNA', text='Again.', t=[0.5, 1.0]), dict(who='ANNA', text='Again.', t=[2.0, 2.5], id='V01')])
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 0, err)
        self.assertEqual([l['id'] for l in self.made()[2]['lines']], ['V02', 'V01'])
        shutil.rmtree(os.path.join(self.film, 'generations', 'S3'))
        for lines, want in (([dict(who='ANNA', text='Again.', t=[0.5, 1.0], id='V01'),
                              dict(who='ANNA', text='Again.', t=[2.0, 2.5], id='V01')], 'two previz lines name V01'),
                            ([dict(who='ANNA', text='No.', t=[0.5, 1.0], id='V03')], "names V03, which is BEN's line")):
            self.take(lines)
            code, _, err = run('--film', self.film, '--id', 'S3')
            self.assertEqual((code, len(err.strip().splitlines())), (1, 1), err)
            self.assertIn(want, err)
            self.nothing_written()

    def test_bad_record_refused(self):
        self.line('V01', 'C01', 'Hello.')
        self.json('audio/lines.json', self.records + [dict(id='V02', character='C02', text='Hi.')])
        self.take([dict(who='ANNA', text='Hello.', t=[0.5, 1.0])])
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual((code, len(err.strip().splitlines())), (1, 1), err)
        self.assertIn('a record in audio/lines.json has no id or file', err)
        self.nothing_written()

    def test_unmatched_refused(self):
        self.line('V01', 'C01', 'Hello.')
        self.take([dict(who='ANNA', text='Goodbye.', t=[0.5, 1.0])])
        code, out, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 1)
        self.assertIn('S3: no recorded line for ANNA at 0.50 s "Goodbye."', err)
        self.assertIn('record.py --todo', err)
        self.assertIn("id: 'V03'", err)
        self.assertEqual(len(err.strip().splitlines()), 1)
        self.nothing_written()
        self.take([dict(who='ANNA', text='Hello.', t=[0.5, 1.0], id='V09')])
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 1)
        self.assertIn('id V09 is not in audio/lines.json', err)
        self.nothing_written()

    def test_missing_files_refused(self):
        self.take([dict(who='ANNA', text='Hello.', t=[0.5, 1.0])])
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 1)
        self.assertIn('no audio/lines.json', err)
        self.line('V01', 'C01', 'Hello.')
        os.remove(os.path.join(self.film, 'audio/lines/V01-anna.wav'))
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 1)
        self.assertIn("V01's line file audio/lines/V01-anna.wav is missing", err)
        self.nothing_written()
        self.assertEqual(run('--film', self.film, '--id', 'S4')[0], 2)
        self.assertEqual(run('--film', self.film, '--id', 'S3', '--take', '7')[0], 2)
        self.assertEqual(run('--film', self.film, '--id', 'nope')[0], 2)
        self.take([], frames=0, n=8)
        self.assertEqual(run('--film', self.film, '--id', 'S3', '--take', '8')[0], 2)
        self.assertEqual(run('--film', os.path.join(self.dir, 'no-film'), '--id', 'S3')[0], 2)
        self.nothing_written()

    def test_cuts_and_overrun_warned(self):
        self.line('V01', 'C01', 'First.', lead=0.1)
        self.line('V02', 'C02', 'Last words here.', speech=1.0, freq=330)
        self.take([dict(who='ANNA', text='First.', t=[0.04, 0.3]), dict(who='BEN', text='Last words here.', t=[4.5, 4.9])])
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 0, err)
        _, a, data = self.made()
        self.assertEqual(len(a), 5 * RATE)
        w = data['warnings']
        self.assertEqual(len(w), 4, w)
        self.assertIn('0.060 s of its lead room before the first word is cut at 0 s', w[0])
        self.assertIn('past its previz end 0.300 s: re-time the previz (Flow 5)', w[1])
        self.assertIn("cut at the scene's end", w[2])
        self.assertIn('past its previz end 4.900 s', w[3])
        self.assertEqual(err.count('dialogue.py: WARN'), 4)
        self.assertEqual(data['lines'][0]['cut_head'], 0.06)
        self.assertEqual(data['lines'][1]['speech'], [4.5, 5.0])
        self.assertAlmostEqual(data['lines'][1]['cut_tail'], 0.85, places=2)
        self.assertLess(abs(a[-1]), 200)                     # faded out

    def test_speech_cut_at_start(self):
        self.line('V01', 'C01', 'Early.', lead=0.1, volume=4)
        self.take([dict(who='ANNA', text='Early.', t=[-0.2, 0.4])])
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 0, err)
        _, a, data = self.made()
        w = data['warnings']
        self.assertIn('0.100 s of its lead room before the first word is cut at 0 s', w[0])
        self.assertIn('0.200 s of speech cut at 0 s (10 ms fade-in)', w[1])
        self.assertEqual(data['lines'][0]['cut_head'], 0.3)
        self.assertEqual(a[0], 0)
        self.assertLess(max(abs(x) for x in a[:48]), max(abs(x) for x in a[480:960]) / 4)

    def test_write_failure_leaves_nothing(self):
        self.take([])
        os.makedirs(os.path.join(self.film, 'generations', 'S3'))
        open(os.path.join(self.film, 'generations', 'S3', 'blender'), 'w').close()
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 1, err)
        self.assertIn('could not write the track', err)
        self.assertEqual(os.listdir(os.path.join(self.film, 'generations', 'S3')), ['blender'])

    def test_peak_guard(self):
        self.line('V01', 'C01', 'Loud.', volume=7.5)
        self.line('V02', 'C02', 'Louder.', volume=7.5)
        self.take([dict(who='ANNA', text='Loud.', t=[0.5, 1.0]), dict(who='BEN', text='Louder.', t=[0.5, 1.0])])
        code, _, err = run('--film', self.film, '--id', 'S3')
        self.assertEqual(code, 0, err)
        _, a, data = self.made()
        self.assertLess(data['gain_db'], 0)
        self.assertIn(f'turned down {-data["gain_db"]:.2f} dB', data['warnings'][-1])
        self.assertLessEqual(max(abs(x) for x in a), round(32767 * 10 ** (-1 / 20)))
        x = [dialogue.decode(os.path.join(self.film, r['file'])) for r in self.records]
        off, g = round(0.4 * RATE), 10 ** (data['gain_db'] / 20)
        for i in range(len(x[0])):
            self.assertLessEqual(abs(a[off + i] - (x[0][i] + x[1][i]) * g), 1)

    def test_rerun_identical(self):
        self.line('V01', 'C01', 'Hello.')
        self.take([dict(who='ANNA', text='Hello.', t=[0.5, 1.0])])
        d = os.path.join(self.film, 'generations', 'S3', 'blender')
        got = []
        for _ in range(2):
            self.assertEqual(run('--film', self.film, '--id', 'S3')[0], 0)
            with open(os.path.join(d, 'S3-dialogue.json'), encoding='utf-8') as fh: data = json.load(fh)
            with open(os.path.join(d, 'S3-dialogue.wav'), 'rb') as fh: wav = fh.read()
            data.pop('made'); got.append((wav, data))
        self.assertEqual(got[0], got[1])

    def test_take_and_from(self):
        self.line('V01', 'C01', 'Hello.')
        self.take([dict(who='ANNA', text='Hello.', t=[0.5, 1.0])], n=1)
        self.take([dict(who='ANNA', text='Hello.', t=[1.5, 2.0])], n=2)
        self.take([dict(who='ANNA', text='Hello.', t=[2.5, 3.0])], n=10)
        # a beauty run's record, as kit/beauty.py names it, with a higher number: never the newest previz take
        beauty = 'previz/S3/beauty/S3-beauty-99.json'
        os.makedirs(os.path.join(self.film, 'previz/S3/beauty'))
        self.json(beauty, dict(generation='S3', take=99, fps=24, frames=96, duration=4.0, beauty=dict(level='final', samples=64),
                               lines=[dict(who='ANNA', text='Hello.', t=[3.0, 3.5])]))
        self.assertEqual(run('--film', self.film, '--id', 'S3')[0], 0)
        self.assertEqual(self.made()[2]['from'], 'previz/S3/S3-previz-take-10.json')
        self.assertEqual(self.made()[2]['from_sha1'], dialogue.filehash.sha1(os.path.join(self.film, 'previz/S3/S3-previz-take-10.json')))
        code, out, _ = run('--film', self.film, '--id', 'S3', '--take', '2', '--json')
        self.assertEqual((code, json.loads(out)['lines'][0]['t']), (0, [1.5, 2.0]))
        code, out, err = run('--film', self.film, '--id', 'S3', '--from', beauty)
        self.assertEqual(code, 0, err)
        _, a, data = self.made()
        self.assertEqual((data['from'], len(a), data['spans']), (beauty, 4 * RATE, {'C01': [[3.0, 3.5]]}))
        self.assertEqual(data['from_sha1'], dialogue.filehash.sha1(os.path.join(self.film, beauty)))

    def test_generation_folder(self):
        self.take([])
        os.rmdir(os.path.join(self.film, 'generations'))
        os.makedirs(os.path.join(self.film, 'blocks', 'S3'))
        self.assertEqual(run('--film', self.film, '--id', 'S3')[0], 0)
        self.assertTrue(os.path.exists(os.path.join(self.film, 'blocks', 'S3', 'blender', 'S3-dialogue.wav')))
        os.makedirs(os.path.join(self.film, 'generations', 'S3'))
        self.assertEqual(run('--film', self.film, '--id', 's3')[0], 0)
        self.assertTrue(os.path.exists(os.path.join(self.film, 'generations', 'S3', 'blender', 'S3-dialogue.wav')))


if __name__ == '__main__':
    unittest.main()
