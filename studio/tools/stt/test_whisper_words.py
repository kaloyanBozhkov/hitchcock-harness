"""Offline tests of whisper_words.py, with a stand-in for faster-whisper (nothing is downloaded or heard).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/stt/test_whisper_words.py [-v]
Needs numpy and ffmpeg."""
import json, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
# it hears "Yes." in the first half minute, and " You" in the one frame that is left at the end, where the real one has nothing to time it by
STAND_IN = '''import os, types
class WhisperModel:
    def __init__(self, *a, **k): pass
    def find_alignment(self, tokenizer, tokens, encoded, frames, width=7):
        if frames < 2: raise IndexError('boolean index did not match indexed array along axis 0')
        return [[t] for t in tokens]
    def transcribe(self, audio, **k):
        def segments():
            if len(audio) != 16000: yield types.SimpleNamespace(end=0.2, words=[types.SimpleNamespace(word=str(len(audio)), start=0.1, end=0.2, probability=0.9)]); return
            for end, frames, text in ((30.0, 3000, ' Yes.'), (60.0, 1, ' You')):
                if end == 60.0 and 'FAR' in os.environ: print(open(os.environ['FAR']).read())
                yield types.SimpleNamespace(end=end, words=[types.SimpleNamespace(word=w, start=1.0, end=2.0, probability=0.9) for ws in self.find_alignment(None, [text], None, frames) for w in ws])
        return segments(), types.SimpleNamespace(duration=60.01)
'''


class Words(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='whisper-words-'); self.addCleanup(shutil.rmtree, self.root, True); self.wav = os.path.join(self.root, 'a.wav')
        with open(os.path.join(self.root, 'faster_whisper.py'), 'w') as fh: fh.write(STAND_IN)
        subprocess.run([os.environ.get('HARNESS_FFMPEG') or 'ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=d=1', self.wav], check=True)

    def run_(self, *args, **env):
        out = os.path.join(self.root, 'out.json'); r = subprocess.run([sys.executable, os.path.join(HERE, 'whisper_words.py'), self.wav, out, *args], env={**os.environ, 'PYTHONPATH': self.root, **env}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(out) as fh: return [w['text'] for w in json.load(fh)], r.stdout

    def test_a_last_frame_with_a_word_in_it(self):
        self.assertEqual(self.run_()[0], ['Yes.'])

    def test_these_seconds_only(self):
        self.assertEqual(self.run_('--only', '0.25-0.75,0.5-0.6')[0], ['8000', '1600'])
        with open(os.path.join(self.root, 'out.json')) as fh: self.assertEqual([(w['start'], w['end']) for w in json.load(fh)], [(0.35, 0.45), (0.6, 0.7)])      # as the whole counts

    def test_how_far_it_is(self):
        far = os.path.join(self.root, 'far'); self.assertEqual(json.loads(self.run_('--progress', far, FAR=far)[1]), dict(heard=30.0, of=1.0))       # as it stands after the first stretch
        with open(far) as fh: self.assertEqual(json.load(fh)['heard'], 60.0)


if __name__ == '__main__': unittest.main()
