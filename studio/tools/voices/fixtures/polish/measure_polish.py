"""How well polish.py works, in numbers: dry speech gets a room, a fan, a street, a hum, clicks and so on, made here, and each
such recording is measured as recorded, clean and studio. Run it after a change to a setting in polish.py; the tests hold the
rules, not how good it sounds. No recording of a person is needed or kept.
    .venv/bin/python tools/voices/fixtures/polish/measure_polish.py [speech.wav …] [--keep <folder>] [--no-whisper]
Without a file it speaks SAY with the Mac's own computer voice (say). Any dry computer voice will do; its words are what
Whisper hears in it. --keep leaves every wav there, to listen to.
Printed for each: the noise under the voice (dB), the voice's loudness and the true peak, how far the length and the words are
from the recording's (ms), and Whisper's wrong words, of how many."""
import argparse, difflib, os, subprocess, sys, tempfile, wave
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import numpy as np
import film, polish, speech
from measure import samples

RATE = polish.RATE
SAY = ('The lamp has not gone out. She sat beside it for forty years.', 'Have you seen the small fish? She sells it by the stairs, I think.')
ROOMS = ('quiet room', 'fan', 'street', 'hum', 'clicks', 'too loud', 'very quiet', 'echo')


def write(p, x):
    with wave.open(p, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((np.clip(x, -1, 1) * 32767).round().astype('<i2').tobytes())


def noise(n, slope, rng, low=20, high=16000):
    """Noise of loudness 1, slope dB an octave."""
    f = np.fft.rfftfreq(n, 1 / RATE); x = np.fft.irfft(np.fft.rfft(rng.normal(0, 1, n)) * np.where((f > low) & (f < high), (np.maximum(f, low) / 1000) ** (slope / 6.02), 0), n)
    return x / np.sqrt(np.mean(x ** 2))


def recorded(dry, room, seed=1):
    """Dry speech as a phone would have it in that room: 1.2 s before it and 1 s after, its loud parts at -26 dBFS."""
    rng = np.random.default_rng(seed); loud = 10 ** (-26 / 20); db = lambda v: 10 ** (v / 20)
    s = dry / np.sqrt(np.mean(dry[np.abs(dry) > 0.02 * np.abs(dry).max()] ** 2)) * loud
    s = np.concatenate([np.zeros(int(1.2 * RATE)), s, np.zeros(RATE)]); n = len(s); t = np.arange(n) / RATE; still = noise(n, -3, rng) * db(-72)
    if room == 'fan': return s + still + noise(n, -5, rng) * loud * db(-20) * (1 + 0.15 * np.sin(2 * np.pi * 7 * t))
    if room == 'street': return s + still + noise(n, -6, rng, 40, 8000) * loud * db(-20) * (1 + 0.6 * np.clip(noise(n, -30, rng, 0.1, 1.5), -1.2, 2))
    if room == 'hum': return s + still + sum(a * np.sin(2 * np.pi * 50 * k * t + k) for k, a in ((1, 1), (2, .6), (3, .5), (4, .2), (5, .3), (7, .15), (9, .1))) * loud * db(-22)
    if room == 'too loud': return np.clip(s * db(22) + still, -0.98, 0.98)
    if room == 'very quiet': return s * db(-26) + noise(n, -1, rng) * db(-76)
    if room == 'echo':
        k = int(0.6 * RATE); h = rng.normal(0, 1, k) * 10 ** (-3 * np.arange(k) / RATE / 0.6); h[:RATE // 250] = 0; h *= db(1) / np.sqrt(np.sum(h ** 2)); h[0] = 1
        return np.fft.irfft(np.fft.rfft(s, 2 * n) * np.fft.rfft(h, 2 * n), 2 * n)[:n] + still
    x = s + still
    if room == 'clicks':
        for at in rng.integers(RATE // 5, n - RATE // 5, int(6 * n / RATE)):
            k = np.arange(rng.integers(12, 60)); x[at:at + len(k)] += rng.choice([-1, 1]) * rng.uniform(0.15, 0.5) * np.exp(-4 * k / len(k)) * np.cos(k * rng.uniform(0.6, 2))
    return x


def words(p): return film.canon(' '.join(w['text'] for w in film.stt_words(p)))


def wrong(heard, want):
    return sum(max(b - a, d - c) for op, a, b, c, d in difflib.SequenceMatcher(None, want, heard, autojunk=False).get_opcodes() if op != 'equal')


def late(y, x):
    """How far the sound of y is behind that of x, in ms, by the loudness of both."""
    a, b = (speech.level(v * polish.FULL) for v in (y, x)); a, b = a - a.mean(), b[:len(a)] - b[:len(a)].mean(); n = 2 * len(a)
    c = np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n); k = int(np.argmax(c)); return (k if k < len(a) else k - n) * speech.HOP


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('speech', nargs='*'); ap.add_argument('--keep'); ap.add_argument('--no-whisper', action='store_true'); A = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.abspath(A.keep or tmp); os.makedirs(d, exist_ok=True); files = A.speech
        for k, text in enumerate(SAY if not files else ()):
            p = os.path.join(d, f'say{k + 1}.wav'); subprocess.run(['say', '-o', p, '--data-format=LEI16@48000', text], check=True); files = [*files, p]
        print('| recording | edit | noise under the voice | loudness | peak | length, words off | wrong words |\n|---|---|---|---|---|---|---|')
        for f in files:
            name = os.path.splitext(os.path.basename(f))[0]; dry = samples(f) / polish.FULL; want = None if A.no_whisper else words(f)
            for room in ROOMS:
                src = os.path.join(d, f'{name}-{room.replace(" ", "-")}.wav'); write(src, recorded(dry, room)); first = None
                for how in polish.HOW:
                    dst = src[:-4] + f'-{how}.wav'; g = polish.polish(src, dst, how); y = samples(dst) / polish.FULL; first = y if first is None else first
                    print(f'| {name}, {room}{" (" + g["rating"] + ")" if how == "raw" else ""} | {how} | {g["after"]:.0f} dB | {g["level"]:.1f} dBFS | {polish.true_peak(y):.1f} dBTP | '
                          f'{(len(y) - len(first)) * 1000 // RATE}, {late(y, first)} ms | {"" if want is None else f"{wrong(words(dst), want)} of {len(want)}"} |', flush=True)


if __name__ == '__main__': main()
