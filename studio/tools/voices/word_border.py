"""Where one word ends and the next begins when somebody says them in one go, to about 20 ms (talk_lines.py cuts there).
    border(x, about, before, after) -> s     x: 1.0-loudest samples at speech.RATE, some seconds around; about: where Whisper has it (s);
                                             before, after: the two words
Whisper's own times are not good enough for a cut: a third of them are more than 60 ms off, and the quietest moment nearby is often
the shut lips of a "p" inside a word. So a very small net looks at the sound around each moment (FEEL) and at the kind of sound the one
word ends with and the other begins with, told from their letters (ends(), begins()), and says how much it is like a border; how far it
is from Whisper's time counts too. It is word_border.npz, 16,000 numbers, and needs numpy only. On twelve readers it had never heard:
within 20 ms in four of five borders (Whisper: one in four), more than 60 ms off in one of twelve (one in three).
Learnt from LibriSpeech, public domain readings from LibriVox (Panayotov et al., CC BY 4.0), and their word times (Lugosch et al., CC BY
4.0): fixtures/talk/learn_borders.py makes it, measure_cuts.py there measures it. English; Cyrillic letters have their kinds as well, but
nothing was measured in another language."""
import os, re
import numpy as np
import speech

RATE, STEP = speech.RATE, 0.005          # s between two moments looked at
WINDOW, BANDS = 0.020, 20
AROUND = np.arange(-14, 15, 2)           # the moments (in STEPs) whose sound counts for one: 70 ms either way
FAR = 0.25                               # s from Whisper's time that it is looked for,
LATE, WIDE = 0.031, 0.08                 # which is this early, and this far off (s)
KINDS = 'VNSFPBCL'                       # a vowel, m n, s sh z, f v th h, p t k, b d g, ch j, l r w y
ONE = {l: k for k, ls in dict(V='aeiouаъоуеиюя', N='mnмн', S='szxсзшжц', F='fvhфвх', P='ptkcqптк', B='bdgбдг', C='jчщ', L='lrwyлрй').items() for l in ls}
FIRST = dict(one='L', once='L', uni='L', use='L', hour='V', hon='V', wh='L', kn='N', gn='N', wr='L', ps='S', ph='F', th='F', sh='S', ch='C', ce='S', ci='S', cy='S', ge='C')
LAST = dict(ce='S', se='S', ze='S', ge='C', gh='V', mb='N', ng='N', the='F', th='F', ph='F', sh='S', ch='C', es='S')
WHOLE = dict(the='V', be='V', he='V', she='V', we='V', me='V', to='V', of='F')
NET = None


def letters(word): return re.sub(r'[^\w]', '', word.lower())


def begins(word):
    w = letters(word); return next((k for p, k in FIRST.items() if w.startswith(p)), ONE.get(w[:1], 'V'))


def ends(word):
    w = letters(word); known = WHOLE.get(w) or next((k for p, k in LAST.items() if w.endswith(p)), None)
    if known: return known
    if len(w) > 2 and w[-1] == 'e' and w[-2] not in 'aeiou': return ONE.get(w[-2], 'V')      # "take" ends with its k
    return 'V' if w[-1:] in ('y', 'w') else ONE.get(w[-1:], 'V')


def sound(x):
    """The sound every STEP in BANDS, against how loud the whole is."""
    n = int(RATE * WINDOW); mel = lambda f: 2595 * np.log10(1 + f / 700); f = np.fft.rfftfreq(n, 1 / RATE)
    e = 700 * (10 ** (np.linspace(mel(80), mel(7600), BANDS + 2) / 2595) - 1)
    bands = np.stack([np.clip(np.minimum((f - a) / (b - a), (c - f) / (c - b)), 0, None) for a, b, c in zip(e, e[1:], e[2:])])
    X = np.pad(x, (n // 2, n)); at = np.arange(0, len(x), int(RATE * STEP)); w = np.hanning(n)
    E = np.concatenate([10 * np.log10(np.abs(np.fft.rfft(X[a[:, None] + np.arange(n)] * w, axis=1)) ** 2 @ bands.T + 1e-9) for a in np.array_split(at, len(at) // 2000 + 1)])
    return np.clip((E - np.percentile(E.mean(1), 95)) / 15, -4, 2)


def seen(E, k, before, after):
    """What the net is given for the moments k: the sound around each, and the two kinds."""
    kinds = np.zeros((len(k), 2 * len(KINDS))); kinds[:, KINDS.index(before)] = 1; kinds[:, len(KINDS) + KINDS.index(after)] = 1
    return np.hstack([E[np.clip(k[:, None] + AROUND, 0, len(E) - 1)].reshape(len(k), -1), kinds])


def like(v):
    """How much each moment is like a border."""
    global NET
    if NET is None:
        with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'word_border.npz')) as d: NET = [(d[f'w{i}'].astype(float) * d[f's{i}'], d[f'b{i}'].astype(float)) for i in range(3)]
    for w, b in NET[:-1]: v = np.maximum(v @ w.T + b, 0)
    return (v @ NET[-1][0].T + NET[-1][1])[:, 0]


def border(x, about, before, after, E=None):
    E = sound(x) if E is None else E; about += LATE
    k = np.arange(max(1, int((about - FAR) / STEP)), min(len(E) - 1, int((about + FAR) / STEP) + 1))
    if not len(k): return about
    return float(k[np.argmax(like(seen(E, k, ends(before), begins(after))) - ((k * STEP - about) / WIDE) ** 2 / 2)] * STEP)
