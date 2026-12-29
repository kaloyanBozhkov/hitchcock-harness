"""Word-level transcript of one audio or video file with Whisper (faster-whisper), run on this Mac, free.

Not run on the studio's own Python: transcribe.py starts it through uv, which brings its own Python and packages:
    uv run --quiet --no-project --python 3.12 --with faster-whisper==1.2.1 python tools/stt/whisper_words.py IN OUT.json [--model small.en]
Writes OUT.json: a list of {"text", "start", "end", "type": "word", "probability"}, in seconds, in the order spoken.
The first run downloads the model (small.en, about 480 MB) into the Hugging Face cache; later runs reuse it.
--progress FILE: how far it is, after every stretch: {"heard": seconds, "of": seconds}.
--only 2.0-8.5,8.2-14.0: these seconds, each heard for itself, with the times of the whole: Whisper leaves out speech now and then that it
hears in a short piece."""
import argparse, json, os, subprocess, sys

ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
ap.add_argument('audio')
ap.add_argument('out')
ap.add_argument('--model', default='small.en')
ap.add_argument('--language', default='en')
ap.add_argument('--progress')
ap.add_argument('--only')
A = ap.parse_args()

import numpy as np
from faster_whisper import WhisperModel

# decoded by ffmpeg (16 kHz mono float), so the package's own decoder is never needed
ffmpeg = os.environ.get('HARNESS_FFMPEG') or 'ffmpeg'
pcm = subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-i', A.audio, '-vn', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
                     capture_output=True, check=True).stdout
audio = np.frombuffer(pcm, dtype=np.float32)

# faster-whisper 1.2.1 stops with an IndexError when what is left at the end is one frame, 10 ms, and it "hears" a word in that:
# there is nothing to time it by. Such a piece has no words
timed = WhisperModel.find_alignment
WhisperModel.find_alignment = lambda self, tokenizer, tokens, encoded, frames, *a, **k: timed(self, tokenizer, tokens, encoded, frames, *a, **k) if frames >= 2 else [[] for _ in tokens]

model = WhisperModel(A.model, device='cpu', compute_type='int8')
RATE = 16000
length = len(audio) / RATE


def heard():
    """(a stretch of what was said, the second its own times count from)"""
    how = dict(language=A.language, word_timestamps=True, beam_size=5, condition_on_previous_text=False, vad_filter=False)
    for a, b in [map(float, p.split('-')) for p in A.only.split(',')] if A.only else [(0, length)]:
        for seg in model.transcribe(audio[int(a * RATE):int(b * RATE)], **how)[0]: yield seg, a


words = []
for seg, at in heard():
    if A.progress:
        with open(A.progress + '.new', 'w') as f: json.dump({'heard': round(at + seg.end, 1), 'of': round(length, 1)}, f)
        os.replace(A.progress + '.new', A.progress)
    for w in seg.words or []:
        t = w.word.strip()
        if t:
            words.append({'text': t, 'start': round(at + w.start, 3), 'end': round(at + w.end, 3), 'type': 'word',
                          'probability': round(w.probability, 3)})
with open(A.out, 'w', encoding='utf-8') as f:
    json.dump(words, f, indent=1, ensure_ascii=False)
print(f'{len(words)} words, {length:.2f} s of audio', file=sys.stderr)
