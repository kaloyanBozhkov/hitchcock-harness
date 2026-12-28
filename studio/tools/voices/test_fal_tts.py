"""Offline tests of the voices on fal.ai (tools/voices/fal_tts.py) and of a Higgsfield film's voices stage, unchanged.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/voices/test_fal_tts.py [-v]
Never calls fal: every request goes to the stand-in on 127.0.0.1 (tools/fal/standin.py, HARNESS_FAL_TEST_URL) with a
fake key. Each case works in a tiny film of its own under the studio's scratch.nosync/, removed after. The audio is tones
made by ffmpeg, and each take's words are written in a .stt.json beside it, so Whisper never runs. The Higgsfield case
compares with fixtures/higgsfield-voices/expected.json, written by the tools before #40 (its measured numbers with room)."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
STUDIO = os.path.dirname(TOOLS)
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
NEW_FILM = os.path.join(TOOLS, 'film', 'new_film.py')
FFMPEG = os.environ.get('HARNESS_FFMPEG') or 'ffmpeg'
EXPECTED = os.path.join(HERE, 'fixtures', 'higgsfield-voices', 'expected.json')

SPEC = '''TITLE = 'Two Voices'
SPEC = {
 'C01': dict(name='Agnes', desc='A low, dry alto.', instruction='low and dry',
   text='This is how I look and this is how I sound. The lamp has not gone out in forty years.'),
 'C02': dict(name='Bram', desc='A warm baritone.', instruction='warm',
   text='This is how I look and this is how I sound. Come in out of the rain.'),
}
LINES = [
 ('V01', 'C01', 'flat, tired', ["Who's there?"]),
 ('V02', 'C02', 'dry, then softer', ["Forty years.", "Not once."]),
 ('V03', 'C01', 'quiet', ["Yes."]),
 ('V04', 'C02', 'warm', ["Come in. [suddenly wary] Who sent you?"]),
]
GAP, BEAT = 0.5, 0.8
GAP_BEFORE = {'V03': 1.0}
TEMPO = 1.2
EQUIV = {'40': 'forty'}
ALLOW_EVENTS = set()
'''
# each raw take: (file name, its words); a take may speak the line before it (V03 speaks V02's last part first)
TAKES = [('V01-agnes-1', "Who's there?"), ('V02-bram-1', 'Forty years.'), ('V02-bram-2', 'Not once.'),
         ('V03-agnes-1', 'Not once. Yes.'), ('V04-bram-1', 'Come in. Who sent you?')]
HZ = {'agnes': 150, 'bram': 110}


def tone(path, words, hz, gap=0.3):
    """A take of these words: one tone a word (0.3 s, 0.08 s apart) after gap s of silence, then 0.4 s of silence; and its
    word times in <path without extension>.stt.json, as Whisper would write them."""
    ws = words.split()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out = [{'text': w, 'start': round(gap + 0.38 * i, 3), 'end': round(gap + 0.38 * i + 0.3, 3), 'type': 'word'}
           for i, w in enumerate(ws)]
    on = '+'.join(f'between(t\\,{w["start"]}\\,{w["end"]})' for w in out)       # commas escaped for lavfi
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    f'aevalsrc=0.25*sin(2*PI*{hz}*t)*({on}):s=44100:d={out[-1]["end"] + 0.4:.3f}',
                    '-c:a', 'pcm_s16le', path], check=True)
    with open(os.path.splitext(path)[0] + '.stt.json', 'w') as fh:
        json.dump(out, fh)


def run(env, *args):
    r = subprocess.run([sys.executable, *args], env=env, capture_output=True, text=True, cwd=STUDIO)
    return r.returncode, r.stdout, r.stderr


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def tree(folder):
    """Every file under a folder with its bytes, by its path in it."""
    return {os.path.relpath(p, folder): read_bytes(p) for r, _, ns in os.walk(folder) for p in (os.path.join(r, n) for n in ns)}


def read_bytes(path):
    with open(path, 'rb') as fh:
        return fh.read()


def higgsfield_film(d, env):
    """The Higgsfield fixture: a film with two characters and four lines (one with a (beat), one a single word, one with a
    direction inside it), a candidate each recorded and picked, the takes still to speak listed, then the takes spoken
    and the lines built. Returns what the commands printed and wrote (the expected.json shape)."""
    film = os.path.join(d, 'higgs')
    code, out, err = run(env, NEW_FILM, film, '--title', 'Two Voices', '--code', 'TV', '--date', '2026-12-21')
    assert code == 0, err
    with open(os.path.join(film, 'voices', 'spec.py'), 'w') as fh:
        fh.write(SPEC)
    voices = os.path.join(TOOLS, 'voices')
    got = {'stdout': []}

    def step(*args):
        code, out, err = run(dict(env, FILM=film), *args)
        got['stdout'].append({'args': [os.path.basename(args[0]), *(a.replace(d, '<tmp>') for a in args[1:])], 'code': code,
                              'out': out, 'err': err})

    tone(os.path.join(d, 'in', 'agnes.wav'), 'This is how I look and this is how I sound', HZ['agnes'])
    tone(os.path.join(d, 'in', 'bram.wav'), 'This is how I look and this is how I sound', HZ['bram'])
    step(os.path.join(voices, 'hf_candidates.py'), 'add', 'C01', '--round', 'r1', '--kind', 'preset', '--file',
         os.path.join(d, 'in', 'agnes.wav'), '--voice-id', 'preset-agnes')
    step(os.path.join(voices, 'hf_candidates.py'), 'add', 'C02', '--round', 'r1', '--kind', 'face', '--file',
         os.path.join(d, 'in', 'bram.wav'), '--job', 'job-bram')
    step(os.path.join(voices, 'pick.py'), 'C01', '1', '--note', 'The user, 2026-12-21: "that one"')
    step(os.path.join(voices, 'pick.py'), 'C02', '1', '--note', 'The user, 2026-12-21: "warm"')
    step(os.path.join(voices, 'record.py'), '--todo')
    for name, words in TAKES:
        tone(os.path.join(film, 'audio', 'raw', name + '.wav'), words, HZ[name.split('-')[1]])
    step(os.path.join(voices, 'record.py'))
    step(os.path.join(voices, 'record.py'), '--todo')
    for rel in ('voices/options.json', 'voices/cast.json', 'audio/lines.json'):
        got[rel] = read(os.path.join(film, rel))
    got['audio'] = sorted(os.path.relpath(os.path.join(r, n), os.path.join(film, 'audio'))
                          for r, _, ns in os.walk(os.path.join(film, 'audio')) for n in ns)
    return got


sys.path.insert(0, os.path.join(TOOLS, 'fal'))
import fallib
import film as voices_film
from test_fal import Fal, KEY

FAL_TTS = os.path.join(HERE, 'fal_tts.py')
PICK = os.path.join(HERE, 'pick.py')
RECORD = os.path.join(HERE, 'record.py')
ELEVEN, MINIMAX = 'elevenlabs/tts/eleven-v4', 'fal-ai/minimax/speech-2.8-hd'


def audio(path, seconds, ext_args=()):
    """A tone of these seconds (a voice to the measures), as the stand-in's audio or a film's candidate."""
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'lavfi', '-i', f'sine=f=160:r=44100:d={seconds}', '-ac', '1',
                    *ext_args, path], check=True)


class FalVoices(Fal):
    """A Blender film's voices on the stand-in: candidates, the pick, the takes, record.py after them, a clone."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        os.makedirs(SCRATCH, exist_ok=True)
        cls.mp3_dir = tempfile.mkdtemp(prefix='voicesaudio-', dir=SCRATCH)
        p = os.path.join(cls.mp3_dir, 'take.mp3')
        audio(p, 3)
        cls.mp3 = read_bytes(p)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.mp3_dir, True)
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        self.stand.audio = self.mp3
        with open(os.path.join(self.film, 'voices', 'spec.py'), 'w') as fh:
            fh.write(SPEC)

    def tts(self, *args, env=None, film=None):
        r = subprocess.run([sys.executable, FAL_TTS, *args], env={**self.env, 'FILM': film or self.film, **(env or {})},
                           capture_output=True, text=True, cwd=STUDIO)
        self.outputs += [r.stdout, r.stderr]
        return r.returncode, r.stdout, r.stderr

    def tool(self, script, *args):
        r = subprocess.run([sys.executable, script, *args], env={**self.env, 'FILM': self.film}, capture_output=True,
                           text=True, cwd=STUDIO)
        self.outputs += [r.stdout, r.stderr]
        return r.returncode, r.stdout, r.stderr

    def jfile(self, rel):
        with open(os.path.join(self.film, rel), encoding='utf-8') as fh:
            return json.load(fh)

    def picked(self, cid, voice):
        """A first round of one candidate (the script lock covers it), run and picked."""
        code, out, err = self.tts('preview', 'quote', cid, '--round', 'r1', '--voice', voice)
        self.assertEqual((code, err), (0, ''))
        qid = out.split('quote ', 1)[1].split(':', 1)[0]
        code, out, err = self.tts('run', '--quote', qid)
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual(self.tool(PICK, cid, '1', '--note', 'The user, 2026-12-21: "this one"')[0], 0)
        return qid

    def text(self, cid):
        return voices_film.load_spec(self.film).SPEC[cid]['text']

    def quotes(self, out):
        return [l.split('quote ', 1)[1].split(':', 1)[0] for l in out.split('\n') if l.startswith('quote ')]

    def words(self):
        """Each raw take's .stt.json, its words spread over the tone, as Whisper would hear the text that was sent."""
        raw = os.path.join(self.film, 'audio', 'raw')
        sent = {}
        for f in sorted(os.listdir(os.path.join(self.film, 'voices', 'fal'))):
            if f.endswith('.plan.json'):
                plan = self.jfile(os.path.join('voices', 'fal', f))
                if plan['kind'] == 'record':
                    sent.update({(w['vid'], w['part']): w['text'] for w in plan['items']})
        for f in os.listdir(raw):
            if '.stt.' in f:
                continue
            vid, part = f.split('-')[0], int(os.path.splitext(f)[0].rsplit('-', 1)[1])
            text = re.sub(r'\[[^\]]*\]|\([^)]*\)|<#[^#]*#>', ' ', sent[(vid, part)]).split()
            step = 2.4 / len(text)
            with open(os.path.join(raw, os.path.splitext(f)[0] + '.stt.json'), 'w') as fh:
                json.dump([{'text': w, 'start': round(0.3 + i * step, 3), 'end': round(0.3 + (i + 0.8) * step, 3),
                            'type': 'word'} for i, w in enumerate(text)], fh)

    def todo_agrees(self):
        """record.py --todo and film.todo() name the same takes still to speak; those takes."""
        code, out, err = self.tool(RECORD, '--todo')
        self.assertEqual(code, 0, err)
        listed = sorted(re.findall(r'audio/raw/(V\d+)-\w+-(\d+)\.mp3', out))
        spec = voices_film.load_spec(self.film)
        self.assertEqual(listed, sorted((w['vid'], str(w['part'])) for w in voices_film.todo(self.film, spec.LINES, spec.BEAT)))
        return listed

    def test_round_trip_two_characters_then_record_py(self):
        self.picked('C01', f'{ELEVEN}#Aria')
        self.picked('C02', f'{MINIMAX}#Deep_Voice_Man')
        cast = self.jfile('voices/cast.json')
        self.assertEqual({k: cast['C01'][k] for k in ('voice_id', 'voice_type', 'model', 'fal')},
                         {'voice_id': f'fal:{ELEVEN}#Aria', 'voice_type': 'fal', 'model': 'ElevenLabs v4',
                          'fal': {'endpoint': ELEVEN, 'voice': 'Aria', 'settings': {}}})
        self.assertEqual(cast['C02']['voice_id'], f'fal:{MINIMAX}#Deep_Voice_Man')
        self.assertEqual(len(self.todo_agrees()), 5)
        code, out, err = self.tts('record', 'quote')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('\ntotal: €', out)
        self.assertIn(' for 5 takes in 2 quotes; fal budget: €', out)
        qs = self.quotes(out)
        self.assertEqual(qs, ['C01-lines-1', 'C02-lines-1'])
        for qid in qs:
            code, out, err = self.tts('run', '--quote', qid)
            self.assertEqual((code, err), (0, ''), out)
            self.assertTrue(out.endswith('next: run record.py (it builds the lines and the table read from audio/raw/)\n'))
            self.assertEqual(len(self.todo_agrees()), 3 if qid.startswith('C01') else 0)
        raw = sorted(f for f in os.listdir(os.path.join(self.film, 'audio', 'raw')))
        self.assertEqual(raw, ['V01-agnes-1.mp3', 'V02-bram-1.mp3', 'V02-bram-2.mp3', 'V03-agnes-1.mp3', 'V04-bram-1.mp3'])
        self.words()
        code, out, err = self.tool(RECORD)
        self.assertEqual(code, 0, err)
        lines = self.jfile('audio/lines.json')
        self.assertEqual([(l['id'], l['verified']) for l in lines], [('V01', True), ('V02', True), ('V03', True), ('V04', True)])
        self.assertEqual(lines[2]['takes'][0]['raw'], 'audio/raw/V03-agnes-1.mp3')
        self.assertIn('cut_from', lines[2]['takes'][0])            # "Yes." cut out of the take that spoke the line before
        for f in ('table-read-v1.wav', 'table-read-v1.mp3', 'lines/V02-bram.wav'):
            self.assertTrue(os.path.isfile(os.path.join(self.film, 'audio', f)), f)
        self.assertEqual(sorted(os.listdir(os.path.join(self.film, 'audio', 'lines'))),
                         ['V01-agnes.wav', 'V02-bram.wav', 'V03-agnes.wav', 'V04-bram.wav'])
        rows = self.fal_rows()
        self.assertEqual(len(rows), 2 + 5)                             # a row per request: 2 candidates, 5 takes
        self.assertIn('| 3 Voices | fal.ai · ElevenLabs v4 |', rows[2])
        # a redo: its new take lands beside the old one, and record.py --redo builds the line from the newest
        self.stand.audio = self.mp3 + b'a second take'
        self.assertEqual(self.tts('record', 'quote', '--redo', 'V01')[0], 0)
        self.answer('GO-FAL-C01-lines-2', True)
        self.assertEqual(self.tts('run', '--quote', 'C01-lines-2')[0], 0)
        self.words()
        code, out, err = self.tool(RECORD, '--redo', 'V01')
        self.assertEqual(code, 0, err)
        self.assertEqual(self.jfile('audio/lines.json')[0]['takes'][0]['raw'], 'audio/raw/V01-agnes-t2-1.mp3')

    def test_own_recordings_are_never_quoted_or_sent(self):
        """A character marked as speaking with a person's own recordings: no round, no clone, no take, and a quote that was
        made and approved before the mark is not run."""
        self.picked('C01', f'{ELEVEN}#Aria')
        self.picked('C02', f'{MINIMAX}#Deep_Voice_Man')
        self.assertEqual(self.tts('record', 'quote')[0], 0)
        others = [self.card(f'GO-FAL-{q}') for q in ('C02-lines-1', 'C01-voice-1')]
        code, out, err = self.tool(PICK, 'C01', '--own')
        self.assertEqual((code, err), (0, '')); self.assertIn('closed, nothing of it was sent or paid: GO-FAL-C01-lines-1\n', out)
        self.assertEqual([self.card(f'GO-FAL-{q}') for q in ('C02-lines-1', 'C01-voice-1')], others)      # Bram's, and one that ran
        self.assertIn('own recordings', self.card('GO-FAL-C01-lines-1')['answer']['note'])
        self.stand.payloads.clear()
        # neither its own tool nor the client itself runs it, and it no longer counts as money to be spent; not even with a new yes
        run = ('run', self.film, '--quote', 'C01-lines-1', '--out', 'voices/fal/x', '--name', 'x')
        self.assertEqual([self.tts('run', '--quote', 'C01-lines-1')[0], self.fal(*run)[0]], [3, 3])
        self.answer('GO-FAL-C01-lines-1', True)
        for code, out, err in (self.tts('run', '--quote', 'C01-lines-1'), self.fal(*run)):
            self.assertEqual((code, out), (1, '')); self.assertIn('items 1, 2 not sent: C01 speaks with own recordings now', err)
        self.assertEqual([q['id'] for q, _ in fallib.open_quotes(self.film)], ['C02-lines-1'])
        for args in (('preview', 'quote', 'C01', '--round', 'r2', '--voice', f'{ELEVEN}#Aria', '--go', 'yes'),
                     ('clone', 'quote', 'C01', '--from', 'voices/options/C01-agnes-r1-1.mp3', '--go', 'yes'),
                     ('record', 'quote', 'C01', '--go', 'yes'), ('record', 'quote', '--redo', 'V01', '--go', 'yes')):
            code, out, err = self.tts(*args)
            self.assertEqual((code, out), (1, ''), args)
            self.assertIn('C01 Agnes speaks with own recordings', err)
        code, out, err = self.tts('record', 'quote')                   # the other character's lines are quoted without hers
        self.assertEqual((code, err, self.quotes(out)), (0, '', ['C02-lines-2']))
        self.assertEqual(self.stand.payloads, [])

    def own_lines(self, how='clean'):
        """C01 speaks V01 and V03 herself: built lines of 1.5 and 3 s, as record.py leaves them; C02's V02 is an AI voice's."""
        self.tool(PICK, 'C01', '--own'); lines = os.path.join(self.film, 'audio', 'lines'); os.makedirs(lines, exist_ok=True); L = []
        for vid, name, cid, s in (('V01', 'agnes', 'C01', 1.5), ('V02', 'bram', 'C02', 2), ('V03', 'agnes', 'C01', 3)):
            f = f'audio/lines/{vid}-{name}.wav'; audio(os.path.join(self.film, f), s)
            L.append({'id': vid, 'character': cid, 'file': f, **({'own': True, 'takes': [{'recording': 'audio/own/a.m4a', 'polish': {'how': how}}]} if cid == 'C01' else {})})
        voices_film.save_lines(self.film, L)
        uv = os.path.join(self.d, 'uv')             # Whisper's stand-in: one word, a little later in the new voice
        with open(uv, 'w') as fh:
            fh.write(f'''#!{sys.executable}
import json, sys
audio, out = sys.argv[sys.argv.index("--model") - 2:][:2]; late = 0.03 if audio.endswith(".mp3") else 0
json.dump([dict(text="Yes.", start=0.1 + late, end=1 + late, type="word")], open(out, "w"))
''')
        os.chmod(uv, 0o755); self.env['HARNESS_UV'] = uv

    def test_own_lines_in_another_voice(self):
        """The built lines go out, by the second, for an hour at most; what comes back lies beside them."""
        self.own_lines(); before = tree(self.film)
        code, out, err = self.tts('change', 'quote', 'V01', 'V03', '--voice', 'Jessica', 'Will', '--dry-run')
        self.assertEqual((code, err, tree(self.film)), (0, '', before)); self.assertIn("own recording leaves this Mac", out)
        code, out, err = self.tts('change', 'quote', 'V01', 'V03', '--voice', 'Jessica', 'Will'); self.assertEqual((code, err), (0, ''))
        card, q = self.card('GO-FAL-C01-voice-change-1'), self.quote_file('C01-voice-change-1')
        self.assertEqual((card['ask'], card['at']), ('go', 'voices')); self.assertEqual([i['file'] for i in card['items']], ['audio/lines/V01-agnes.wav', 'audio/lines/V03-agnes.wav'] * 2)
        for words in ('own recording leaves this Mac: V01, V03', 'The raw recording stays', 'within an hour', 'this would be $1.20'): self.assertIn(words, card['text'])
        self.assertEqual(q['price']['per_item_usd'], [0.0075, 0.015] * 2); self.assertEqual(self.stand.estimates, [])      # 1.5 and 3 s at $0.30 a minute
        self.assertEqual((self.tts('run', '--quote', q['id'])[0], self.stand.submits, self.stand.uploads), (3, 0, {}))       # no go, nothing leaves
        self.tool(PICK, 'C01', '--own'); self.assertNotIn('answer', self.card(q['card']))                                 # the mark is for made voices only
        self.answer(q['card'], True); self.stand.headers.clear()
        code, out, err = self.tts('run', '--quote', q['id']); self.assertEqual((code, err), (0, ''))
        self.assertEqual([(p['voice'], p['model_id'], p['voice_changer_mode']) for p in self.stand.payloads], [(v, 'eleven_voice_changer_v2', 'speech') for v in ('Jessica', 'Jessica', 'Will', 'Will')])
        line = lambda v: read_bytes(os.path.join(self.film, f'audio/lines/{v}-agnes.wav'))
        self.assertEqual(list(self.stand.uploads.values()), [line('V01'), line('V03')] * 2)
        hour = {'X-Fal-Object-Lifecycle-Preference': '{"expiration_duration_seconds": 3600}'}
        self.assertEqual([h for _, h in self.stand.headers], [{**hour, 'X-Fal-Object-Lifecycle': hour['X-Fal-Object-Lifecycle-Preference']}, {**hour, 'X-Fal-Store-IO': '0'}] * 4)
        self.assertEqual(self.stand.deleted, [p['audio_url'] for p in self.stand.payloads]); self.assertTrue(all(u.endswith('-recording.wav') for u in self.stand.deleted))
        got = self.jfile('audio/changed/changed.json'); self.assertEqual(sorted(got), ['V01-jessica.mp3', 'V01-will.mp3', 'V03-jessica.mp3', 'V03-will.mp3'])
        self.assertAlmostEqual(got['V03-will.mp3']['seconds'], 3, delta=0.1); self.assertEqual(got['V03-will.mp3']['line_seconds'], 3)
        self.assertIn('the same words, at most 0.03 s off', out)
        self.assertEqual([r.split(' | ')[4:6] for r in self.fal_rows()], [['1.5 s', '$0.30 a minute'], ['3 s', '$0.30 a minute']] * 2)
        after = tree(self.film); self.assertEqual({k: after[k] for k in before if k.startswith('audio/')}, {k: v for k, v in before.items() if k.startswith('audio/')})
        self.assertEqual((self.tts('run', '--quote', q['id'])[0], self.stand.submits, self.jfile('audio/changed/changed.json')), (0, 4, got))      # once more: nothing new

    def test_a_voice_change_that_is_refused(self):
        """A raw recording, an AI voice's line, an unknown voice, one built again since: nothing of them is sent."""
        self.own_lines('raw')
        for args, why in ((('V01', '--voice', 'Will'), 'raw recording is never sent'), (('V02', '--voice', 'Will'), 'not spoken by a person'), (('V09', '--voice', 'Will'), 'no such line')):
            code, out, err = self.tts('change', 'quote', *args, '--go', 'yes'); self.assertEqual((code, out), (1, ''), args); self.assertIn(why, err)
        self.own_lines()
        for args, why in ((('--voice', 'Nobody'), 'not a voice of'), (('--voice', 'ref:audio/own/a.m4a'), 'never a copy'), (('--voice', 'Will', '--endpoint', ELEVEN), 'not a voice changer')):
            code, out, err = self.tts('change', 'quote', 'V01', *args, '--go', 'yes'); self.assertEqual((code, out), (1, ''), args); self.assertIn(why, err)
        choice = os.path.join(self.film, 'voices', 'polish.json')
        for text, why in (('{"C01": "raw"}', 'raw recording is never sent'), ('{"C01"', "can't be read")):     # chosen, and not built yet; broken by hand
            with open(choice, 'w') as fh: fh.write(text)
            code, out, err = self.tts('change', 'quote', 'V01', '--voice', 'Will', '--go', 'yes'); self.assertEqual((code, out), (1, '')); self.assertIn(why, err)
        os.remove(choice)
        code, _, err = self.fal('quote', self.film, '--endpoint', 'fal-ai/elevenlabs/voice-changer', '--input', self.put('i.json', {'audio_url': {'file': 'audio/lines/V01-agnes.wav'}, 'voice': 'Will'}),
                                '--for', 'C01', '--kind', 'voice', '--what', 'x', '--stage', '3 Voices', '--go', 'yes')
        self.assertEqual(code, 1); self.assertIn('fal_tts.py', err)
        code, out, _ = self.tts('change', 'quote', 'V01', '--voice', 'Will', '--model', 'eleven_multilingual_sts_v2', '--go', 'the owner: "yes you may"'); self.assertEqual(code, 0); self.assertIn('run it now', out)
        self.assertIn('own recording leaves this Mac', out)
        line = os.path.join(self.film, 'audio/lines/V01-agnes.wav'); kept = read_bytes(line); audio(line, 2)
        code, _, err = self.tts('run', '--quote', 'C01-voice-change-1'); self.assertEqual((code, self.stand.uploads), (1, {})); self.assertIn('built again since', err)
        with open(line, 'wb') as fh: fh.write(kept)
        self.env['HARNESS_UV'] = '/nowhere/uv'
        code, out, err = self.tts('run', '--quote', 'C01-voice-change-1'); self.assertEqual((code, err), (0, '')); self.assertIn('V01-will-multilingual.mp3: ', out); self.assertIn('Whisper does not run here', out)
        self.assertNotIn('voice_changer_mode', self.stand.payloads[0])

    def change(self, *more, lines=('V01', 'V03')):
        code, out, err = self.tts('change', 'quote', *lines, '--voice', 'Will', '--go', 'yes', *more); self.assertEqual((code, err), (0, '')); return self.quotes(out)[0], out

    def test_a_line_built_again_in_the_middle_of_a_run(self):
        """What goes out is read once and is what was quoted: a line built again meanwhile stays here, the others go, and what was
        paid for is fetched."""
        self.own_lines(); qid, _ = self.change(); v1, v3 = (os.path.join(self.film, f'audio/lines/{v}-agnes.wav') for v in ('V01', 'V03')); good = read_bytes(v1)
        self.stand.scenario['on_status'] = lambda: audio(v3, 5)
        code, _, err = self.tts('run', '--quote', qid); self.assertEqual((code, list(self.stand.uploads.values()), self.stand.submits), (1, [good], 1)); self.assertIn('V03 was built again since', err)
        self.assertEqual(list(self.jfile('audio/changed/changed.json')), ['V01-will.mp3'])
        self.own_lines(); qid, _ = self.change(); self.stand.uploads.clear()                                  # the same file, but the line is raw now
        L = self.jfile('audio/lines.json'); L[0]['takes'][0]['polish']['how'] = 'raw'; voices_film.save_lines(self.film, L); good = read_bytes(v3)
        self.stand.scenario['on_status'] = None; code, _, err = self.tts('run', '--quote', qid); self.assertEqual((code, list(self.stand.uploads.values())), (1, [good])); self.assertIn('raw recording is never sent', err)
        self.own_lines(); qid, _ = self.change(); self.stand.scenario['status'] = 'hang'; self.assertEqual(self.tts('run', '--quote', qid, '--timeout', '0.2')[0], 5)
        audio(v3, 5); self.stand.scenario['status'] = 'ok'; self.stand.uploads.clear(); code, out, err = self.tts('run', '--quote', qid)
        self.assertEqual((code, self.stand.uploads), (1, {})); self.assertIn('V01-will-2.mp3: ', out); self.assertIn('V03 was built again since', err)
        qid, _ = self.change(lines=['V01']); code, _, err = self.fal('run', self.film, '--quote', qid, '--out', 'voices/fal/x', '--name', 'x')      # past the check
        self.assertEqual((code, self.stand.uploads), (1, {})); self.assertIn('run it with tools/voices/fal_tts.py run', err)

    def test_what_went_up_is_deleted_when_the_job_was_refused(self):
        self.own_lines(); qid, _ = self.change(lines=['V01'])
        for how, code, deleted in (('401', 4, 1), ('exhausted', 6, 1), ('drop', 1, 0)):       # after a broken connection the job may still need it
            self.stand.scenario['submit'] = how; self.stand.deleted.clear(); self.stand.uploads.clear()
            self.assertEqual((self.tts('run', '--quote', qid)[0], len(self.stand.uploads), len(self.stand.deleted)), (code, 1, deleted), how)

    def test_a_paid_result_that_is_gone(self):
        self.own_lines(); qid, _ = self.change(lines=['V01']); self.stand.scenario['gone'] = True
        code, _, err = self.tts('run', '--quote', qid); self.assertEqual(code, 1); self.assertIn('could not be downloaded', err)
        self.assertEqual(self.quote_file(qid)['jobs'][0]['state'], 'submitted')
        q = self.quote_file(qid); q['jobs'][0]['submitted'] = '2026-01-01T00:00:00Z'; fallib.save_quote(self.film, q)
        for _ in range(2):
            code, _, err = self.tts('run', '--quote', qid); self.assertEqual(code, 1); self.assertIn('paid for, but fal keeps such a result for an hour only', err); self.assertNotIn('$0', err)
        self.assertIn('about $0.0075 ', self.fal_rows()[0]); self.assertEqual(self.stand.submits, 1)

    def test_changed_json_is_never_lost(self):
        """Two runs at once each keep the other's entries, and a file that cannot be read is not written over."""
        self.own_lines(); a, _ = self.change(); b, _ = self.change()
        env = {**self.env, 'FILM': self.film}; ps = [subprocess.Popen([sys.executable, FAL_TTS, 'run', '--quote', q], env=env, cwd=STUDIO, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) for q in (a, b)]
        self.assertEqual([(p.communicate()[1], p.returncode) for p in ps], [('', 0)] * 2)
        self.assertEqual(sorted(self.jfile('audio/changed/changed.json')), sorted(f for f in os.listdir(os.path.join(self.film, 'audio/changed')) if f.endswith('.mp3'))); self.assertEqual(len(self.jfile('audio/changed/changed.json')), 4)
        index = os.path.join(self.film, 'audio/changed/changed.json')
        with open(index, 'w') as fh: fh.write('{"V01')
        code, _, err = self.tts('run', '--quote', a); self.assertEqual((code, read_bytes(index)), (1, b'{"V01')); self.assertIn('is not written over', err)

    def test_the_warning_goes_by_fals_own_price(self):
        self.own_lines(); self.stand.scenario.update(unit='minutes', unit_price=0.9); _, out = self.change()
        self.assertIn('this would be $1.80', out); self.assertIn('fal unit price', out)

    def test_a_take_that_may_have_been_sent_is_written_off(self):
        """A command died while it sent an item: marked own after, its card stays open, and the next run writes it off, with its
        spend row, as for any character; nothing is sent."""
        self.picked('C01', f'{ELEVEN}#Aria')
        self.assertEqual(self.tts('record', 'quote', 'C01')[0], 0)
        claim = os.path.join(self.film, 'fal', 'sent', 'C01-lines-1.1'); rows = len(self.fal_rows())
        with open(claim, 'w'): pass
        os.utime(claim, (1.7e9, 1.7e9)); self.stand.payloads.clear()
        self.assertNotIn('closed', self.tool(PICK, 'C01', '--own')[1])
        self.assertIsNone(self.card('GO-FAL-C01-lines-1').get('answer'))
        code, _, err = self.tts('run', '--quote', 'C01-lines-1')
        self.assertEqual(code, 1); self.assertIn('a command that was stopped may have sent it', err)
        self.assertEqual(([j['state'] for j in self.quote_file('C01-lines-1')['jobs']], len(self.fal_rows()) - rows, self.stand.payloads), (['unknown', 'quoted'], 1, []))

    def test_marked_while_a_file_goes_up_or_without_cards(self):
        self.picked('C01', f'{ELEVEN}#Aria')
        self.assertEqual(self.tts('record', 'quote', 'C01')[0], 0)
        os.rename(os.path.join(self.film, 'review', 'cards.json'), os.path.join(self.d, 'cards.json'))
        code, _, err = self.tool(PICK, 'C01', '--own'); self.assertEqual((code, err), (0, ''))
        os.rename(os.path.join(self.d, 'cards.json'), os.path.join(self.film, 'review', 'cards.json'))
        self.stand.payloads.clear()
        with mock.patch.dict(os.environ, self.env, clear=True), mock.patch.object(fallib, 'own_voice', side_effect=[False, True, True]):
            with self.assertRaisesRegex(fallib.FalError, 'items 1, 2 not sent'): fallib.run(self.film, 'C01-lines-1', 'voices/fal/x', 'x')
        self.assertEqual(self.stand.payloads, [])

    def test_a_clone_sent_before_the_mark_asks_for_nothing_more(self):
        self.picked('C01', f'{ELEVEN}#Aria')
        shutil.copyfile(os.path.join(self.film, 'voices/options/C01-agnes-r1-1.mp3'), os.path.join(self.d, 'x.mp3'))
        audio(os.path.join(self.film, 'voices/options/C01-agnes-r1-1.mp3'), 12)
        code, out, err = self.tts('clone', 'quote', 'C01', '--from', 'voices/options/C01-agnes-r1-1.mp3', '--go', 'yes')
        self.assertEqual((code, err), (0, ''))
        with mock.patch.dict(os.environ, self.env, clear=True), mock.patch.object(fallib, 'wait', side_effect=fallib.StillRunning('cut off')):
            with self.assertRaises(fallib.StillRunning): fallib.run(self.film, 'C01-voice-clone-1', 'voices/fal/C01-voice-clone-1', 'C01-voice-clone-1')
        self.assertEqual(self.tool(PICK, 'C01', '--own')[0], 0)
        before = [q['id'] for q in fallib.quotes(self.film)]
        code, out, err = self.tts('run', '--quote', 'C01-voice-clone-1')
        self.assertEqual((code, err), (0, '')); self.assertIn('its first words are not quoted', out)
        self.assertEqual([q['id'] for q in fallib.quotes(self.film)], before)

    def test_a_take_sent_before_the_mark_still_lands(self):
        self.picked('C01', f'{ELEVEN}#Aria')
        self.assertEqual(self.tts('record', 'quote', 'C01')[0], 0)
        with mock.patch.dict(os.environ, self.env, clear=True):        # item 1 is sent, then the command is cut off
            real, n = fallib.submit, []
            def once(*a):
                if n: raise KeyboardInterrupt
                n.append(1); return real(*a)
            with mock.patch.object(fallib, 'submit', once), mock.patch.object(fallib, 'wait', side_effect=fallib.StillRunning('cut off')):
                with self.assertRaises(fallib.StillRunning): fallib.run(self.film, 'C01-lines-1', 'voices/fal/C01-lines-1', 'C01-lines-1')
        self.assertEqual(self.tool(PICK, 'C01', '--own')[0], 0)
        self.assertIsNone(self.card('GO-FAL-C01-lines-1').get('answer'))
        self.stand.payloads.clear()
        code, out, err = self.tts('run', '--quote', 'C01-lines-1')
        self.assertEqual(code, 1); self.assertIn('item 2 not sent', err); self.assertIn('V01-agnes-1.mp3: V01 part 1', out)
        self.assertEqual((self.stand.payloads, [j['state'] for j in self.quote_file('C01-lines-1')['jobs']]), ([], ['done', 'quoted']))

    def test_tags_context_and_dotted_voice_sent(self):
        self.picked('C01', f'{ELEVEN}#Aria')
        self.picked('C02', f'{MINIMAX}#Deep_Voice_Man')
        self.stand.payloads.clear()
        code, out, err = self.tts('record', 'quote')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('C02 Bram: MiniMax Speech 2.8 HD does not read the delivery tags; set the emotion on the voice', out)
        for qid in self.quotes(out):
            self.assertEqual(self.tts('run', '--quote', qid)[0], 0)
        sent = self.stand.payloads
        self.assertEqual(sent[0], {'text': "[flat, tired] Who's there?", 'voice': 'Aria'})
        self.assertEqual(sent[1], {'text': '[quiet] Not once. Yes.', 'voice': 'Aria'})     # 1 word: after the part before
        self.assertEqual(sent[2:], [
            {'output_format': 'url', 'voice_setting': {'voice_id': 'Deep_Voice_Man'}, 'prompt': "Who's there? <#0.4#> Forty years."},
            {'output_format': 'url', 'voice_setting': {'voice_id': 'Deep_Voice_Man'}, 'prompt': 'Forty years. <#0.4#> Not once.'},
            {'output_format': 'url', 'voice_setting': {'voice_id': 'Deep_Voice_Man'}, 'prompt': 'Come in. Who sent you?'}])

    def test_table_and_price_by_characters_no_key(self):
        self.picked('C01', f'{ELEVEN}#Aria')
        self.picked('C02', f'{MINIMAX}#Deep_Voice_Man')
        code, out, err = self.tts('record', 'quote', '--dry-run', env={'FAL_KEY': ''})
        self.assertEqual((code, err), (0, ''))
        a = [len("[flat, tired] Who's there?"), len('[quiet] Not once. Yes.')]
        b = [len("Who's there? <#0.4#> Forty years."), len('Forty years. <#0.4#> Not once.'), len('Come in. Who sent you?')]
        rate, checked = fallib.settings()['eur_per_usd'], fallib.catalogue()['endpoints'][ELEVEN]['price']['checked']
        say = lambda n, usd: (f'€{fallib.cents(sum(fallib.item_eur(round(x * usd / 1000, 6), rate) for x in n))} (about '
                              f'${fallib.cents(round(sum(round(x * usd / 1000, 6) for x in n), 6))}, price table, checked {checked})')
        self.assertEqual(out.split('\n')[:3], [f'C01 Agnes    2 takes  {sum(a)} characters  {say(a, 0.08)}',
                                                f'C02 Bram     3 takes  {sum(b)} characters  {say(b, 0.10)}',
                                                'C02 Bram: MiniMax Speech 2.8 HD does not read the delivery tags; set the '
                                                'emotion on the voice'])
        self.assertFalse(os.path.exists(os.path.join(self.film, 'voices', 'fal', 'C01-lines-1.plan.json')))   # dry: nothing
        code, out, err = self.tts('record', 'quote', env={'FAL_KEY': ''})
        self.assertEqual((code, err), (0, ''))
        self.assertIn('No FAL_KEY yet', self.card('GO-FAL-C01-lines-1')['text'])
        code, out, err = self.tts('run', '--quote', 'C01-lines-1', env={'FAL_KEY': ''})
        self.assertEqual((code, err), (4, fallib.NO_KEY + '\n'))
        self.assertEqual(self.tts('run', '--quote', 'C01-lines-1')[0], 0)
        row = self.fal_rows()[-2]
        self.assertIn(f'| {a[0]} characters | $0.08 a 1000 characters | about ${fallib.cents(round(a[0] * 0.08 / 1000, 6))} ', row)
        self.assertIn('| the voice pick (C01, 2026-12-21) (card GO-FAL-C01-lines-1) |', row)

    def test_run_again_copies_nothing_twice_and_takes_never_overwritten(self):
        self.picked('C01', f'{ELEVEN}#Aria')
        self.picked('C02', f'{MINIMAX}#Deep_Voice_Man')
        code, out, _ = self.tts('record', 'quote', 'C01')
        self.assertEqual(self.quotes(out), ['C01-lines-1'])
        self.assertEqual(self.tts('run', '--quote', 'C01-lines-1')[0], 0)
        submits = self.stand.submits
        code, out, err = self.tts('run', '--quote', 'C01-lines-1')
        self.assertEqual((code, err, self.stand.submits), (0, '', submits))
        self.assertIn('V01 part 1: in audio/raw/ already', out)
        raw = os.path.join(self.film, 'audio', 'raw')
        self.assertEqual(sorted(os.listdir(raw)), ['V01-agnes-1.mp3', 'V03-agnes-1.mp3'])
        self.stand.audio = self.mp3 + b'another take'
        code, out, err = self.tts('record', 'quote', '--redo', 'V01')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.card('GO-FAL-C01-lines-2')['ask'], 'go')       # a redo waits for the user's word
        self.answer('GO-FAL-C01-lines-2', True)
        self.assertEqual(self.tts('run', '--quote', 'C01-lines-2')[0], 0)
        self.assertEqual(sorted(os.listdir(raw)), ['V01-agnes-1.mp3', 'V01-agnes-t2-1.mp3', 'V03-agnes-1.mp3'])

    def test_pick_by_fal_voice_id_from_the_library(self):
        code, out, err = self.tool(PICK, 'C02', '--voice-id', f'fal:{MINIMAX}#Deep_Voice_Man', '--voice-type', 'fal',
                                   '--source', 'library: Old Film C01 Bram (fal voice)')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('next, record the lines (fal_tts.py record quote)', out)
        c = self.jfile('voices/cast.json')['C02']
        self.assertEqual((c['model'], c['fal']), ('MiniMax Speech 2.8 HD', {'endpoint': MINIMAX, 'voice': 'Deep_Voice_Man',
                                                                             'settings': {}}))
        self.assertEqual(self.tool(PICK, 'C02', '--voice-id', 'Roger', '--voice-type', 'fal', '--source', 'x')[0], 1)

    def test_library_clone_records_lines(self):
        clone = f'fal:{MINIMAX}#moss_audio_1234abcd'
        self.assertEqual(self.tool(PICK, 'C02', '--voice-id', clone, '--voice-type', 'fal', '--source', 'x')[0], 0)
        code, out, err = self.tts('record', 'quote', 'C02')      # a clone not from this film nor the library: refused
        self.assertEqual(code, 1)
        self.assertIn('moss_audio_1234abcd is not a voice of', err)
        self.assertEqual(self.tool(PICK, 'C02', '--voice-id', clone, '--voice-type', 'fal', '--source',
                                   'library: Old Film C02 Bram (fal voice)')[0], 0)
        code, out, err = self.tts('record', 'quote', 'C02')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.quote_file('C02-lines-1')['items'][0]['input']['voice_setting'], {'voice_id': 'moss_audio_1234abcd'})
        self.assertFalse(self.tts('preview', 'quote', 'C01', '--round', 'r1', '--voice', f'{MINIMAX}#moss_audio_1234abcd')[0] == 0)

    def test_no_fal_pick_refused_and_more_than_six_candidates(self):
        code, _, err = self.tts('record', 'quote')
        self.assertEqual((code, err.split(':')[0]), (1, 'C01 has no voice on fal.ai in voices/cast.json'))
        code, _, err = self.tts('preview', 'quote', 'C01', '--round', 'r1', *sum((['--voice', f'{ELEVEN}#{v}'] for v in
                                ('Aria', 'Roger', 'Sarah', 'Laura', 'Charlie', 'George', 'Callum')), []))
        self.assertEqual((code, err), (1, '7 candidates: at most 6 a round\n'))
        code, _, err = self.tts('preview', 'quote', 'C01', '--round', 'r1', '--voice', f'{ELEVEN}#Nobody')
        self.assertTrue(err.startswith(f'Nobody is not a voice of {ELEVEN}: one of Aria, Roger'), err)
        code, _, err = self.tts('preview', 'quote', 'C01', '--round', 'r1', '--voice', f'{ELEVEN}#Aria', '--set', 'speed=1.2')
        self.assertEqual((code, err), (1, 'speed is never set on fal: record.py speeds every line by TEMPO\n'))
        self.assertFalse(os.path.isdir(os.path.join(self.film, 'fal', 'quotes')))

    def test_settings_only_the_endpoints_own_never_a_file(self):
        opts = os.path.join(self.film, 'voices', 'options')
        os.makedirs(opts)
        audio(os.path.join(opts, 'someone.wav'), 3)
        chatter = 'resemble-ai/chatterboxhd/text-to-speech'
        for voice, sets in ((f'{chatter}#Aurora', ['audio_url={"file": "voices/options/someone.wav"}']),
                            (f'{MINIMAX}#Deep_Voice_Man', ['voice_setting.voice_id=Wise_Woman']),
                            (f'{MINIMAX}#Deep_Voice_Man', ['output_format=hex']),
                            (f'{ELEVEN}#Aria', ['stability={"file": "voices/options/someone.wav"}'])):
            code, out, err = self.tts('preview', 'quote', 'C01', '--round', 'r1', '--voice', voice, *sum((['--set', x] for x in sets), []))
            self.assertEqual((code, out), (1, ''), sets)
            self.assertIn('not a setting fal_tts.py sends to', err)
        self.assertFalse(os.path.isdir(os.path.join(self.film, 'fal', 'quotes')))
        code, out, err = self.tts('preview', 'quote', 'C01', '--round', 'r1', '--voice', 'Aria', '--set', 'stability=0.3')
        self.assertEqual((code, err), (0, ''))                     # no endpoint named: the default voice endpoint
        self.assertEqual(self.quote_file('C01-voice-1')['items'][0]['input'], {'stability': 0.3, 'voice': 'Aria', 'text': self.text('C01')})
        self.setting('HARNESS_FAL_DEFAULT_VOICE=fal-ai/kokoro/american-english\n')
        self.assertEqual(self.tts('preview', 'quote', 'C01', '--round', 'r2', '--voice', 'af_heart', '--go', 'the user')[0], 0)
        self.assertEqual(self.quote_file('C01-voice-2')['endpoint'], 'fal-ai/kokoro/american-english')

    def test_cast_voice_checked_again_before_lines(self):
        self.picked('C01', f'{ELEVEN}#Aria')
        cast = self.jfile('voices/cast.json')
        for block, why in (({'endpoint': ELEVEN, 'voice': 'Aria', 'settings': {'text': 'something else'}}, 'not a setting'),
                           ({'endpoint': 'resemble-ai/chatterboxhd/text-to-speech', 'voice': 'ref:audio/x.mp3', 'settings': {}},
                            'audio/x.mp3')):
            cast['C01']['fal'] = block
            with open(os.path.join(self.film, 'voices', 'cast.json'), 'w') as fh:
                json.dump(cast, fh)
            code, out, err = self.tts('record', 'quote', 'C01')
            self.assertEqual((code, out), (1, ''), block)
            self.assertIn(why, err)
        code, out, err = self.tool(PICK, 'C01', '--voice-id', 'fal:resemble-ai/chatterboxhd/text-to-speech#ref:voices/options/a.wav',
                                   '--voice-type', 'fal', '--source', 'x')
        self.assertEqual(code, 1)
        self.assertIn('never by --voice-id', err)

    def test_twenty_takes_of_sixty_characters_count_against_the_cap(self):
        line = 'many words ' * 4 + 'and sixteen more'           # 60 characters, long enough to need no context
        with open(os.path.join(self.film, 'voices', 'spec.py'), 'a') as fh:
            fh.write(f"LINES = [('V{{:02d}}'.format(n), 'C01', '', [{line!r}]) for n in range(1, 21)]\n")
        self.picked('C01', f'{ELEVEN}#Aria')
        rate = fallib.settings()['eur_per_usd']
        want = round(20 * fallib.item_eur(60 * 0.08 / 1000, rate), 6)
        code, out, err = self.tts('record', 'quote', env={'FAL_KEY': ''})
        self.assertEqual((code, err), (0, ''))
        q = self.quote_file('C01-lines-1')
        self.assertEqual((len(q['jobs']), q['price']['eur']), (20, want))
        self.assertAlmostEqual(want, 0.09, delta=0.005)
        self.assertNotIn('ask', self.card('GO-FAL-C01-lines-1'))     # covered by the voice pick, within the cap
        self.assertEqual(self.tts('run', '--quote', 'C01-lines-1')[0], 0)
        candidate = self.quote_file('C01-voice-1')['price']['eur']
        self.assertAlmostEqual(fallib.spent(self.film)[0], want + candidate, places=6)   # every sub-cent take counted
        brief = os.path.join(self.film, 'brief.md')
        with open(brief, encoding='utf-8') as fh:
            md = fh.read()
        with open(brief, 'w', encoding='utf-8') as fh:
            fh.write(re.sub(r'(?m)^- fal budget:.*$', f'- fal budget: €{fallib.spent(self.film)[0] + 0.05:.2f}', md))
        code, out, err = self.tts('record', 'quote', '--redo', *[f'V{n:02d}' for n in range(1, 21)], '--go', 'the user')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.card('GO-FAL-C01-lines-2')['ask'], 'go')   # over the cap: it asks, whatever --go says
        self.assertIn(': over it, so the cards wait for your go', out)

    def test_no_film_says_so(self):
        code, out, err = self.tts('record', 'quote', env={'FILM': ''})
        self.assertEqual((code, out), (2, ''))
        self.assertTrue(err.startswith('Point at the film folder: FILM=<film folder>'), err)
        code, _, err = self.tts('record', 'quote', film=os.path.join(self.d, 'nowhere'))
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith('not a folder: '), err)

    def test_higgsfield_film_refused_writes_nothing(self):
        higgs = os.path.join(self.d, 'higgs')
        r = subprocess.run([sys.executable, NEW_FILM, higgs, '--title', 'H', '--code', 'HH'], env=self.env, capture_output=True,
                           text=True, cwd=STUDIO)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(higgs, 'voices', 'spec.py'), 'w') as fh:
            fh.write(SPEC)
        before = sorted((p, read_bytes(os.path.join(p, n))) for p, _, ns in os.walk(higgs) for n in ns)
        for args in (('preview', 'quote', 'C01', '--round', 'r1', '--voice', f'{ELEVEN}#Aria'), ('record', 'quote'),
                     ('clone', 'quote', 'C01', '--from', 'voices/spec.py'), ('run', '--quote', 'C01-lines-1'), ('voices',)):
            code, out, err = self.tts(*args, film=higgs)
            self.assertEqual((code, out), (2, ''), args)
            self.assertTrue(err.startswith('this film\'s voices are on Higgsfield'), err)
        self.assertEqual(sorted((p, read_bytes(os.path.join(p, n))) for p, _, ns in os.walk(higgs) for n in ns), before)
        with open(os.path.join(self.film, 'brief.md'), 'a') as fh:
            fh.write('\n- Voices: Higgsfield\n')
        self.assertEqual(self.tts('record', 'quote')[0], 2)               # the Voices line wins over the route

    def test_clone_from_a_studio_voice_then_its_first_words(self):
        opts = os.path.join(self.film, 'voices', 'options')
        os.makedirs(opts)
        audio(os.path.join(opts, 'C01-agnes-r1-1.wav'), 12)
        audio(os.path.join(opts, 'C01-agnes-r1-2.wav'), 4)
        audio(os.path.join(opts, 'someone.wav'), 12)
        with open(os.path.join(self.film, 'voices', 'options.json'), 'w') as fh:
            json.dump({'C01': {'name': 'Agnes', 'options': [{'option': 1, 'file': 'voices/options/C01-agnes-r1-1.wav'},
                                                            {'option': 2, 'file': 'voices/options/C01-agnes-r1-2.wav'}]}}, fh)
        audio(os.path.join(opts, 'C02-bram-library-old.wav'), 12)
        audio(os.path.join(self.film, 'audio', 'bram.wav'), 12)
        with open(os.path.join(self.film, 'voices', 'cast.json'), 'w') as fh:
            json.dump({'C01': {'name': 'Agnes', 'preview': 'voices/options/someone.wav', 'source': 'the preview someone.wav'},
                       'C02': {'name': 'Bram', 'preview': 'audio/bram.wav', 'source': 'library: Old C02 Bram'}}, fh)
        for src, why in (('voices/options/C01-agnes-r1-2.wav', '4.0 s of voice; a clone needs 10 s or more'),
                         ('voices/options/someone.wav', 'not a voice the studio made'),   # picked, but not a studio voice
                         ('audio/bram.wav', 'not a voice the studio made'),               # from the library, outside options/
                         (os.path.relpath(os.path.join(self.d, 'x.wav'), self.film), 'outside the film')):
            code, out, err = self.tts('clone', 'quote', 'C01', '--from', src)
            self.assertEqual((code, out), (1, ''), src)
            self.assertIn(why, err)
        self.assertFalse(os.path.isdir(os.path.join(self.film, 'fal', 'quotes')))  # refused before any quote
        audio(os.path.join(opts, 'bram-by-hand.wav'), 12)
        with open(os.path.join(self.film, 'voices', 'cast.json'), 'w') as fh:   # copied by hand: not the app's name
            json.dump({'C02': {'name': 'Bram', 'preview': 'voices/options/bram-by-hand.wav', 'source': 'library: Old C02 Bram'}}, fh)
        code, _, err = self.tts('clone', 'quote', 'C02', '--from', 'voices/options/bram-by-hand.wav')
        self.assertEqual(code, 1)
        self.assertIn('not a voice the studio made', err)
        with open(os.path.join(self.film, 'voices', 'cast.json'), 'w') as fh:
            json.dump({'C02': {'name': 'Bram', 'preview': 'voices/options/C02-bram-library-old.wav', 'source': 'library: Old C02 Bram'}}, fh)
        self.assertEqual(self.tts('clone', 'quote', 'C02', '--from', 'voices/options/C02-bram-library-old.wav', '--dry-run')[:2][0], 0)
        code, out, err = self.tts('clone', 'quote', 'C01', '--from', 'voices/options/C01-agnes-r1-1.wav')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(self.card('GO-FAL-C01-voice-clone-1')['ask'], 'go')      # $1.50: always asks without words
        self.answer('GO-FAL-C01-voice-clone-1', True)
        self.stand.payloads.clear()
        code, out, err = self.tts('run', '--quote', 'C01-voice-clone-1')
        self.assertEqual((code, err), (0, ''), out)
        self.assertEqual(self.stand.payloads[1]['voice_setting'], {'voice_id': 'standin-voice-1'})
        self.assertEqual(self.quote_file('C01-voice-1')['go'], 'the clone C01-voice-clone-1')
        o = self.jfile('voices/options.json')['C01']['options'][-1]
        self.assertEqual((o['option'], o['kind'], o['voice_id'], o['file']),
                         (3, 'fal', f'fal:{MINIMAX}#standin-voice-1', 'voices/options/C01-agnes-clone-3.mp3'))
        self.assertEqual(o['fal'], {'endpoint': MINIMAX, 'voice': 'standin-voice-1', 'settings': {},
                                    'clone_of': 'voices/options/C01-agnes-r1-1.wav', 'clone_quote': 'C01-voice-clone-1'})
        code, out, err = self.tts('run', '--quote', 'C01-voice-clone-1')            # again: nothing sent, nothing added
        self.assertEqual((code, len(self.stand.payloads), len(self.jfile('voices/options.json')['C01']['options'])), (0, 2, 3))

    def test_a_models_default_voice_speaks_the_lines(self):
        """A library model's default voice, as the app's giveVoice puts it into a film's cast.json (tools/blender/README.md,
        The default voice), speaks its lines: a preset, a copied recording and a clone; the clone can be made again from its
        clip. A recording under another name, or a row that is not the library's, is refused as before."""
        opts = os.path.join(self.film, 'voices', 'options')
        os.makedirs(opts)
        copy = lambda what, ext='mp3': f'voices/options/C01-agnes-library-baker-voice-1{what}.{ext}'
        for rel in (copy(''), copy('-copied'), copy('-cloned'), 'voices/options/someone.mp3'):
            audio(os.path.join(self.film, rel), 12)
        chatter = 'resemble-ai/chatterboxhd/text-to-speech'
        def row(eid, voice, source='library: model baker v3, its default voice', **more):
            with open(os.path.join(self.film, 'voices', 'cast.json'), 'w') as fh:
                json.dump({'C01': {'name': 'Agnes', 'voice_id': f'fal:{eid}#{voice}', 'voice_type': 'fal', 'model': 'x', 'source': source, 'preview': copy(''),
                                   'fal': {'endpoint': eid, 'voice': voice, 'settings': {}, **more}, 'at': '2026-12-24T10:00:00Z'}}, fh)
        kinds = ((ELEVEN, 'Roger', {}), (chatter, 'ref:' + copy('-copied'), {}), (MINIMAX, 'Voice0a1b2c', {'clone_of': copy('-cloned')}))
        for eid, voice, more in kinds:
            row(eid, voice, **more)
            code, out, err = self.tts('record', 'quote', 'C01', '--dry-run')
            self.assertEqual((code, err), (0, ''), voice)
        self.assertEqual(self.tts('clone', 'quote', 'C01', '--from', copy('-cloned'), '--dry-run')[0], 0)
        row(chatter, 'ref:voices/options/someone.mp3')
        self.assertIn('not a voice the studio made', self.tts('record', 'quote', 'C01', '--dry-run')[2])
        for eid, voice, more in kinds[1:]:
            row(eid, voice, 'by hand', **more)
            self.assertEqual(self.tts('record', 'quote', 'C01', '--dry-run')[0], 1, voice)
        row(*kinds[1][:2])
        qid = self.quotes(self.tts('record', 'quote', 'C01')[1])[0]
        self.stand.payloads.clear()
        self.assertEqual(self.tts('run', '--quote', qid)[0], 0)
        self.assertTrue(self.stand.payloads and all(p.get('audio_url') for p in self.stand.payloads))

    def test_a_bench_round_waits_for_its_go(self):
        """A library model's voices (#116), in its bench: one quote per service, each waiting for the go on its card even
        with --go, since there is no script lock there; then the candidates in options.json with what the Workshop reads,
        and a clone whose first words are a card of their own."""
        env = {'HARNESS_LIBRARY': os.path.join(self.d, 'library')}
        run_ = lambda *args: subprocess.run([sys.executable, os.path.join(TOOLS, 'blender', 'model.py'), *args], env={**self.env, **env}, capture_output=True, text=True, cwd=STUDIO)
        for args in (('new', 'baker', '--name', 'Baker', '--type', 'character', '--style', 'cute', '--asked', 'A grumpy baker'), ('bench', 'baker', '--height', '1.0')):
            r = run_(*args)
            self.assertEqual(r.returncode, 0, r.stderr)
        self.film = os.path.join(self.d, 'library', 'models', 'baker', 'bench')
        code, out, err = self.tts('preview', 'quote', 'C01', '--round', 'r1', '--voice', f'{ELEVEN}#Roger', '--voice', f'{ELEVEN}#Aria',
                                  '--voice', f'{MINIMAX}#Deep_Voice_Man', env=env)
        self.assertEqual((code, err), (0, ''))
        qs = self.quotes(out)
        self.assertEqual(qs, ['C01-voice-1', 'C01-voice-2'])           # one for each service
        for qid in qs:
            card = self.card(f'GO-FAL-{qid}')
            self.assertEqual((card['ask'], card['at']), ('go', 'voices'))
            self.assertNotIn('script lock', card['text'])
            code, _, err = self.tts('run', '--quote', qid, env=env)
            self.assertEqual(code, 3, err)
        self.assertEqual(self.stand.payloads, [])
        self.press(self.film, 'C01-voice-1')
        code, out, err = self.tts('run', '--quote', 'C01-voice-1', env=env)
        self.assertEqual((code, err), (0, ''), out)
        o = self.jfile('voices/options.json')['C01']['options'][1]
        self.assertEqual({k: o[k] for k in ('option', 'round', 'file', 'kind', 'voice_id', 'fal')},
                         {'option': 2, 'round': 'r1', 'file': 'voices/options/C01-baker-r1-2.mp3', 'kind': 'fal', 'voice_id': f'fal:{ELEVEN}#Aria',
                          'fal': {'endpoint': ELEVEN, 'voice': 'Aria', 'settings': {}}})
        self.assertEqual(len(self.stand.payloads), 2)                  # the service without a go was sent nothing
        self.assertEqual(self.tts('preview', 'quote', 'C01', '--round', 'r2', '--voice', f'{ELEVEN}#Aria', '--go', 'the user said yes', env=env)[0], 0)
        self.assertEqual(self.card('GO-FAL-C01-voice-3')['ask'], 'go')
        long = os.path.join(self.film, 'voices', 'options', 'C01-baker-r1-1.mp3')
        audio(long, 12)
        self.assertEqual(self.tts('clone', 'quote', 'C01', '--from', 'voices/options/C01-baker-r1-1.mp3', env=env)[0], 0)
        self.assertIn('come next, on a card of their own', self.card('GO-FAL-C01-voice-clone-1')['text'])
        self.press(self.film, 'C01-voice-clone-1')
        self.assertEqual(self.tts('run', '--quote', 'C01-voice-clone-1', env=env)[0], 3)
        self.assertEqual(self.card('GO-FAL-C01-voice-4')['ask'], 'go')
        self.press(self.film, 'C01-voice-4')
        self.assertEqual(self.tts('run', '--quote', 'C01-voice-4', env=env)[0], 0)
        self.assertEqual(self.jfile('voices/options.json')['C01']['options'][-1]['fal']['clone_of'], 'voices/options/C01-baker-r1-1.mp3')


class HiggsfieldUnchanged(unittest.TestCase):
    """A Higgsfield film's voices stage prints and writes what it did before #40, but for where a new recording's words start
    and end, measured by its own loudness since #147: the lines say so ("edges"), and the numbers move a little."""
    MEASURED = re.compile(r'\d+\.\d+')

    def test_hf_candidates_pick_and_record_as_before(self):
        os.makedirs(SCRATCH, exist_ok=True)
        d = tempfile.mkdtemp(prefix='voicestest-', dir=SCRATCH)
        self.addCleanup(shutil.rmtree, d, True)
        got = higgsfield_film(d, dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        want = json.loads(read(EXPECTED))
        self.maxDiff = None
        for k in want:
            g, w = (x if isinstance(x, str) else json.dumps(x, indent=1) for x in (got[k], want[k]))
            g = g.replace('  "edges": "heard",\n', '')
            self.assertEqual(self.MEASURED.sub('#', g), self.MEASURED.sub('#', w), k)
            for a, b in zip(self.MEASURED.findall(g), self.MEASURED.findall(w)):
                self.assertLess(abs(float(a) - float(b)), 0.1 if float(b) < 60 else 1.0, k)       # s, else the pitch in Hz


if __name__ == '__main__':
    unittest.main()
