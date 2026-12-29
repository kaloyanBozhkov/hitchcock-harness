"""How near the cuts of talk_lines.py lie to where words really end and begin, on real speech with known word times. Run it after a change to
talk_lines.py, word_border.py or its net; the tests hold the rules, not how good a cut is.
    .venv/bin/python tools/voices/fixtures/talk/measure_cuts.py <LibriSpeech/dev-clean> <word times/dev-clean> [--readers 12] [--keep <folder>]
Where the two folders are from: learn_borders.py beside this file. The readers are those the net never heard. Whisper writes two minutes of each
down, as in a talk, and lines of 4 to 12 words are cut out of the middle of it. Printed for the edges where words run on, and for those with a
pause: how many are cut into the line (over 20 and 40 ms), and how many keep some of the word beside it (over 30 and 60 ms). --keep: some of the
cuts as wav files, to listen to. Needs soundfile."""
import argparse, difflib, os, random, re, sys, tempfile
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); VOICES = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, VOICES]
import numpy as np, soundfile as sf
import film, talk_lines
from readings import left_out, word_times

RATE = talk_lines.RATE


def reading(audio, times, reader, most=120):
    """(samples, true words) of the first chapter of a reader, most seconds of it."""
    chapter = sorted(os.listdir(f'{audio}/{reader}'))[0]; X, W, at = [], [], 0.0
    for f in sorted(os.listdir(f'{audio}/{reader}/{chapter}')):
        grid = f'{times}/{reader}/{chapter}/{f[:-5]}.TextGrid'
        if not f.endswith('.flac') or not os.path.exists(grid) or at > most: continue
        x, r = sf.read(f'{audio}/{reader}/{chapter}/{f}'); W += [(at + a, at + b, w) for a, b, w in word_times(grid) if w]; at += len(x) / r
        X.append(np.interp(np.arange(0, len(x), r / RATE), np.arange(len(x)), x))
    return np.concatenate(X), W


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('audio'); ap.add_argument('times'); ap.add_argument('--readers', type=int, default=12); ap.add_argument('--keep'); A = ap.parse_args()
    plain = lambda s: re.sub(r"[^a-z']", '', s.lower()); R = random.Random(1); edges = {'words that run on': [], 'a pause': []}
    for reader in left_out(A.audio)[:A.readers]:
        x, true = reading(A.audio, A.times, reader)
        with tempfile.TemporaryDirectory() as d: sf.write(f'{d}/x.wav', x, RATE); W = [w for w in film.stt_words(f'{d}/x.wav') if w['type'] == 'word']
        same = {a + i: b + i for a, b, n in difflib.SequenceMatcher(None, [plain(w['text']) for w in W], [plain(w[2]) for w in true], autojunk=False).get_matching_blocks() for i in range(n)}
        good = [i for i in range(1, len(W) - 14) if all(same.get(k) == same.get(i - 1, -99) + k - i + 1 for k in range(i - 1, i + 14))]
        for n, i in enumerate(R.sample(good, min(25, len(good)))):
            j = i + R.randint(3, 11); s = max(0.0, W[i]['start'] - talk_lines.AROUND); part = x[int(s * RATE):int((W[j]['end'] + talk_lines.AROUND) * RATE)]
            near = [k for k, w in enumerate(W) if w['end'] > s and w['start'] < s + len(part) / RATE]; here = [dict(W[k], start=W[k]['start'] - s, end=W[k]['end'] - s) for k in near]; still = talk_lines.pauses(part, here); I, J = near.index(i), near.index(j)
            a, b = (s + talk_lines.between(part, still, here[k], here[k + 1])[0] for k in (I - 1, J)); p, f, l, q = (true[same[k]] for k in (i - 1, i, j, j + 1))
            for off, gap in ((a - f[0], f[0] - p[1]), (l[1] - b, q[0] - l[1])): edges['words that run on' if gap < 0.03 else 'a pause'].append(1000 * off)
            if A.keep and n < 3: os.makedirs(A.keep, exist_ok=True); sf.write(f'{A.keep}/{reader}-{n + 1}.wav', talk_lines.cut(part, here, I, J)[0], RATE)
        print(reader, len(good), 'places', flush=True)
    for name, e in edges.items():
        e = np.array(e); share = lambda m: f'{100 * m.mean():.0f} %'
        print(f'{name}: {len(e)} edges. Cut into the line, over 20 ms {share(e > 20)}, over 40 ms {share(e > 40)}' + ('' if name == 'a pause' else f'; some of the other word left, over 30 ms {share(e < -30)}, over 60 ms {share(e < -60)}'))


if __name__ == '__main__': main()
