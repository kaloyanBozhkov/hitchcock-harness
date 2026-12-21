"""Offline tests of the voices on fal.ai (tools/voices/fal_tts.py) and of a Higgsfield film's voices stage, unchanged.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/voices/test_fal_tts.py [-v]
Never calls fal: every request goes to the stand-in on 127.0.0.1 (tools/fal/standin.py, HARNESS_FAL_TEST_URL) with a
fake key. Each case works in a tiny film of its own under the studio's scratch.nosync/, removed after. The audio is tones
made by ffmpeg, and each take's words are written in a .stt.json beside it, so Whisper never runs. The Higgsfield case
compares with fixtures/higgsfield-voices/expected.json, written by the tools before #40."""
import json, os, shutil, subprocess, sys, tempfile, unittest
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


class HiggsfieldUnchanged(unittest.TestCase):
    """A Higgsfield film's voices stage prints and writes what it did before #40."""
    def test_hf_candidates_pick_and_record_as_before(self):
        os.makedirs(SCRATCH, exist_ok=True)
        d = tempfile.mkdtemp(prefix='voicestest-', dir=SCRATCH)
        self.addCleanup(shutil.rmtree, d, True)
        got = higgsfield_film(d, dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        want = json.loads(read(EXPECTED))
        self.maxDiff = None
        for k in want:
            self.assertEqual(got[k], want[k], k)


if __name__ == '__main__':
    unittest.main()
