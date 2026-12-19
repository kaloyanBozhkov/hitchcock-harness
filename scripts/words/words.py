"""Local word times for a take, on a Mac with Apple Silicon (MLX). Free, on this Mac, nothing
sent anywhere. Run by the words env's Python (scripts/words-setup.sh makes it), never by the system Python:

    <words home>/env/.venv/bin/python scripts/words/words.py <media file> --out <json> [--lines <file>]

1. ffmpeg rips the sound to 16 kHz mono (a temporary wav, removed after).
2. NVIDIA Parakeet TDT 0.6B v2 (English, MLX: parakeet-mlx) hears the words.
3. wav2vec2-base-960h's letters (CTC, run in MLX through mlx-audio's model, with its own CTC head here) place each word
   by a forced alignment of Parakeet's words onto the sound (Parakeet's own times are coarse: 80 ms steps, a word's end
   runs into the pause after it). A word the aligner cannot spell (digits) keeps Parakeet's times.
4. A word both models doubt (Parakeet's confidence and the aligner's letter score both low) is dropped: on takes with
   no speech those are the invented words (a grunt heard as "uh", a crowd as "I'm gonna go").

--lines: the planned lines (a JSON list of strings or {"text"}, or {"lines": [...]}); used only when Parakeet heard no
word at all (then nothing is forced, and the result is empty) -- reserved: forcing the plan measured worse.
Writes --out: {"by": "<models>", "words": [{text, start, end, type: "word", logprob}], "seconds": <sound length>}.
Exit 0 on success; 2 when a model or ffmpeg is missing; 1 on any other failure (the message on stderr)."""
import argparse, json, math, os, re, subprocess, sys, tempfile, time

PARAKEET = 'mlx-community/parakeet-tdt-0.6b-v2'
PARAKEET_REV = '8ae155301e23d820d82aa60d24817c900e69e487'      # pinned (Hugging Face commit, 10 May 2025)
W2V = 'facebook/wav2vec2-base-960h'
W2V_REV = '22aad52d435eb6dbaf354bdad9b0da84ce7d6156'           # pinned (14 Nov 2022)
HOME = os.environ.get('WORDS_HOME') or os.path.expanduser('~/Library/Application Support/hitchcock-harness/words')
# words-setup.sh keeps Parakeet as bf16 here (it runs in bf16 anyway; half the disk of the published fp32 file)
PARAKEET_BF16 = os.path.join(HOME, 'models', 'parakeet-tdt-0.6b-v2-bf16')
BY = 'parakeet-tdt-0.6b-v2 + wav2vec2-base-960h alignment (local, scripts/words/words.py)'
ALNUM = re.compile(r'[A-Za-z0-9]')
# a word is dropped when both are under these (measured on takes with no speech: the "invented words")
DROP_CONF, DROP_SCORE = 0.9, -1.0


def r3(x):
    return round(float(x), 3)


def rip(media, wav):
    ff = os.environ.get('FFMPEG') or 'ffmpeg'
    r = subprocess.run([ff, '-nostdin', '-v', 'error', '-i', media, '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', '-y', wav],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f'ffmpeg could not read the sound of {media}: {r.stderr.strip()[:300]}')


ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'x x twenty thirty forty fifty sixty seventy eighty ninety'.split()


def say_number(n):
    """An integer as spoken words (for the aligner's letters): 60 -> sixty, 2026 -> twenty twenty six."""
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ('' if n % 10 == 0 else ' ' + ONES[n % 10])
    if 1100 <= n <= 2099 and n % 100 != 0 and not 2000 <= n <= 2009:     # a year, said in pairs
        return say_number(n // 100) + ' ' + (say_number(n % 100) if n % 100 >= 10 else 'oh ' + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + ' hundred' + ('' if n % 100 == 0 else ' ' + say_number(n % 100))
    if n < 1000000:
        return say_number(n // 1000) + ' thousand' + ('' if n % 1000 == 0 else ' ' + say_number(n % 1000))
    return ' '.join(ONES[int(d)] for d in str(n))


def spoken(text):
    """A word as the aligner spells it: digits said as words, the rest as written."""
    return re.sub(r'\d+', lambda m: ' ' + say_number(int(m.group(0))) + ' ', text)


def tokens_to_words(toks):
    """(text, start, end, confidence) subword tokens, a new word at a leading space -> words with the geometric mean of
    their tokens' confidence; punctuation joins its word, not its time."""
    words = []
    for text, s, e, c in toks:
        t = (text or '').strip()
        if not t:
            continue
        # a new word at a leading space, or after a word that ended in punctuation ("remember?" then "2026")
        new = text.startswith(' ') or not words or (ALNUM.search(t[0]) is not None and re.search(r'[.?!,;:]$', words[-1]['text']) is not None)
        if new and ALNUM.search(t) is None and words:
            words[-1]['text'] += t
            continue
        if new:
            words.append({'text': t, 'start': s, 'end': e, 'timed': ALNUM.search(t) is not None, 'logc': [math.log(max(c, 1e-6))]})
            continue
        w = words[-1]
        w['text'] += t
        w['logc'].append(math.log(max(c, 1e-6)))
        if ALNUM.search(t):
            if not w['timed']:
                w['start'] = s; w['timed'] = True
            w['end'] = e
    return [{'text': w['text'], 'start': w['start'], 'end': max(w['end'], w['start']), 'conf': math.exp(sum(w['logc']) / len(w['logc']))}
            for w in words if w['timed']]


def ctc_viterbi(lp, toks, blank):
    """The best CTC path through the token list: [(frame, index into toks)] of the frames that emit a token."""
    import numpy as np
    T, S = lp.shape[0], 2 * len(toks) + 1
    if not toks or len(toks) > T:
        return None
    ext = np.array([blank if s % 2 == 0 else toks[s // 2] for s in range(S)])
    NEG = -1e30
    allow2 = np.zeros(S, dtype=bool)
    for s in range(2, S):
        allow2[s] = s % 2 == 1 and ext[s] != ext[s - 2]
    dp = np.full(S, NEG)
    dp[0] = lp[0, ext[0]]
    if S > 1:
        dp[1] = lp[0, ext[1]]
    bp = np.zeros((T, S), dtype=np.int8)
    for t in range(1, T):
        c1 = np.concatenate([[NEG], dp[:-1]])
        c2 = np.where(allow2, np.concatenate([[NEG, NEG], dp[:-2]]), NEG)
        st = np.stack([dp, c1, c2])
        k = st.argmax(0)
        dp = st[k, np.arange(S)] + lp[t, ext]
        bp[t] = k
    s = S - 1 if S == 1 or dp[S - 1] >= dp[S - 2] else S - 2
    path = []
    for t in range(T - 1, -1, -1):
        if s % 2 == 1:
            path.append((t, s // 2))
        s -= int(bp[t, s])
    return path[::-1]


class Aligner:
    """wav2vec2-base-960h in MLX (mlx-audio's Wav2Vec2Model) with its CTC head (lm_head) applied here."""

    def __init__(self):
        import mlx.core as mx
        from huggingface_hub import snapshot_download
        from mlx_audio.stt.models.wav2vec.wav2vec import ModelConfig, Wav2Vec2Model
        p = snapshot_download(W2V, revision=W2V_REV, allow_patterns=['model.safetensors', 'config.json', 'vocab.json'])
        self.mx = mx
        self.m = Wav2Vec2Model(ModelConfig.from_dict(json.load(open(os.path.join(p, 'config.json')))))
        W = mx.load(os.path.join(p, 'model.safetensors'))
        self.hw, self.hb = W['lm_head.weight'], W['lm_head.bias']
        self.m.load_weights(list(self.m.sanitize(W).items()))
        mx.eval(self.m.parameters())
        self.m.eval()                                   # no dropout
        self.vocab = json.load(open(os.path.join(p, 'vocab.json')))

    def logprobs(self, audio):
        import numpy as np
        mx = self.mx
        x = (audio - audio.mean()) / np.sqrt(audio.var() + 1e-7)
        h = self.m(mx.array(x)[None], output_hidden_states=False).last_hidden_state
        z = h @ self.hw.T + self.hb
        return np.array((z - mx.logsumexp(z, axis=-1, keepdims=True))[0]).astype('float64')

    def align(self, audio, words):
        """words [{text, start, end, ...}] -> the same words with start/end from the alignment and 'score' (the mean
        log-probability of its letters on their frames; None when it has no letter the model knows)."""
        if not words:
            return words
        lp = self.logprobs(audio)
        fs = len(audio) / 16000 / lp.shape[0]
        blank, sep = self.vocab['<pad>'], self.vocab['|']
        toks, owner = [], []
        for i, w in enumerate(words):
            letters = [self.vocab[c] for c in spoken(w['text']).upper().replace('’', "'") if c in self.vocab and c not in ('|', '<pad>', '<s>', '</s>', '<unk>')]
            if not letters:
                continue
            if toks:
                toks.append(sep); owner.append(-1)
            for c in letters:
                toks.append(c); owner.append(i)
        path = ctc_viterbi(lp, toks, blank)
        if not path:
            return words
        frames = {}
        for f, k in path:
            if owner[k] >= 0:
                frames.setdefault(owner[k], []).append((f, lp[f, toks[k]]))
        out = []
        for i, w in enumerate(words):
            fr = frames.get(i)
            if fr:
                w = dict(w, start=min(f for f, _ in fr) * fs, end=(max(f for f, _ in fr) + 1) * fs, score=sum(v for _, v in fr) / len(fr))
            else:
                w = dict(w, score=None)
            out.append(w)
        # keep the order: a word left with the transcriber's times must not overlap its aligned neighbours
        for i in range(1, len(out)):
            if out[i]['start'] < out[i - 1]['end']:
                out[i]['start'] = out[i - 1]['end']
                out[i]['end'] = max(out[i]['end'], out[i]['start'])
        return out


def load_parakeet():
    from parakeet_mlx import from_pretrained
    if os.path.isfile(os.path.join(PARAKEET_BF16, 'model.safetensors')):
        return from_pretrained(PARAKEET_BF16)
    from huggingface_hub import snapshot_download
    return from_pretrained(snapshot_download(PARAKEET, revision=PARAKEET_REV, allow_patterns=['config.json', 'model.safetensors']))


def doubted(w):
    return w['conf'] < DROP_CONF and (w.get('score') is None or w['score'] < DROP_SCORE)


def gentle_memory():
    """Keep MLX's buffer cache small (the Mac also renders video): freed buffers go back at once rather than being
    held for reuse. Measured: no slower; peak 2.3 GB on a 10 s take (3.7 without), 2.8 GB on 30 s (6.1 without)."""
    import mlx.core as mx
    mx.set_cache_limit(int(os.environ.get('WORDS_MLX_CACHE_MB', '64')) * 1024 * 1024)


def words_of(media, parakeet=None, aligner=None, keep_doubted=False):
    import soundfile as sf
    import mlx.core as mx
    gentle_memory()
    with tempfile.TemporaryDirectory(prefix='hh-words-') as d:
        wav = os.path.join(d, 'a.wav')
        rip(media, wav)
        audio, _ = sf.read(wav, dtype='float32')
        if parakeet is None:
            parakeet = load_parakeet()
        r = parakeet.transcribe(wav)
    ws = tokens_to_words([(t.text, t.start, t.end, getattr(t, 'confidence', 1.0)) for s in r.sentences for t in s.tokens])
    mx.clear_cache()
    if aligner is None:
        aligner = Aligner()
    ws = aligner.align(audio, ws)
    if not keep_doubted:
        ws = [w for w in ws if not doubted(w)]
    out = [{'text': w['text'], 'start': r3(w['start']), 'end': r3(w['end']), 'type': 'word', 'logprob': r3(math.log(max(w['conf'], 1e-6)))}
           for w in ws]
    return out, len(audio) / 16000


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('media')
    ap.add_argument('--out', required=True)
    ap.add_argument('--lines')
    A = ap.parse_args()
    t0 = time.time()
    try:
        import mlx.core  # noqa: F401
        import parakeet_mlx  # noqa: F401
        import mlx_audio  # noqa: F401
    except ImportError as e:
        print(f'the words env is not installed (run scripts/words-setup.sh): {e}', file=sys.stderr)
        sys.exit(2)
    try:
        words, secs = words_of(A.media)
    except FileNotFoundError as e:
        print(f'missing: {e}', file=sys.stderr)
        sys.exit(2)
    except Exception as e:  # noqa: BLE001
        print(f'{type(e).__name__}: {e}', file=sys.stderr)
        sys.exit(1)
    tmp = A.out + '.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'by': BY, 'words': words, 'seconds': r3(secs), 'took': r3(time.time() - t0)}, f, ensure_ascii=False)
    os.replace(tmp, A.out)


if __name__ == '__main__':
    main()
