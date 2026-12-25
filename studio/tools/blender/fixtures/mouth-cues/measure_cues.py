"""How well lipsync.py's cues are timed, against speech whose every sound has a known time (README, Mouth cues).

    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/fixtures/mouth-cues/measure_cues.py [--lines 61-90] [--jobs 4] [--no-rhubarb | --phonetic]

The speech is CMU ARCTIC's (festvox.org/cmu_arctic): three American speakers reading the same sentences, slt (a woman),
bdl and rms (men), with the phone times its makers got by aligning the words to the sound. Free for any use, with its
copyright notice kept: Copyright (c) 2003 Carnegie Mellon University. The files are downloaded into
scratch.nosync/arctic/ and never committed. lipsync.py's levels were set on sentences 1 to 30, its edge and breath rules on
31 to 60, the breath rule again on 91 to 150; the README's numbers are from 61 to 90.
Each sentence becomes a recorded line as record.py makes one (voices/film.py's trim, a (beat) as silence between two), and
dialogue.py and lipsync.py run on it, scene by scene: by loudness, and by Rhubarb when it is found. Prints, for each:
    the time from a sound's own start or end to the mouth's, in ms (+ is late), at the lines' ends and at pauses
    the shift of the whole line that fits its cues to its sounds best (0: in time)
    how often an open vowel shows an open mouth, an m, b or p a shut one, and any vowel a shut one (wrong)
then, for a breath put before each line, how often the mouth opens on it. --phonetic
asks Rhubarb for its sound-by-sound mode, the one for other languages. Rhubarb takes about 1.2 s per second of speech, and
several times that on a busy machine.
ffmpeg and ffprobe on PATH; no service calls but the download."""
import argparse, contextlib, io, json, multiprocessing, os, re, shutil, sys, tempfile, urllib.request, wave

sys.dont_write_bytecode = True
BLENDER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.dirname(BLENDER)
sys.path[:0] = [BLENDER, os.path.join(TOOLS, 'voices')]
import numpy as np
import dialogue, film as voices, lipsync, measure as sound

URL = 'http://festvox.org/cmu_arctic/cmu_arctic/cmu_us_{}_arctic/'
SCRATCH = os.path.join(os.path.dirname(TOOLS), 'scratch.nosync')
KEPT = os.path.join(SCRATCH, 'arctic')
SPEAKERS = ('slt', 'bdl', 'rms')
BEATS = (0.2, 0.3, 0.5, 0.8)             # s of a (beat) between two sentences
REST = {'pau', 'ssil'}
OPEN = set('aa ae ah ao aw ay eh ow oy'.split())
VOWELS = OPEN | set('er ey ih iy uh uw ax'.split())
SHUT = set('mbp')
HOW_OPEN = {**{p: 2 for p in 'aa ae ao aw ay oy'.split()}, **{p: 1.5 for p in 'ah eh ow ey'.split()},
            **{p: 1 for p in 'er ih iy uh uw ax'.split()}, **{p: 0 for p in SHUT | REST}}      # any other sound 0.7
SHOWN = {**{c: 0 for c in 'XA'}, **{c: 1 for c in 'BEFGH'}, **{c: 2 for c in 'CD'}}
FRAME = 1000 / 24


def kept(speaker, rel):
    """A file of a speaker's, downloaded once."""
    p = os.path.join(KEPT, speaker, os.path.basename(rel))
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        for left in (3, 2, 1, 0):        # the server is slow to answer now and then
            try:
                with urllib.request.urlopen(URL.format(speaker) + rel, timeout=30) as r, open(p + '.part', 'wb') as fh: shutil.copyfileobj(r, fh)
                break
            except OSError:
                if not left: raise
        os.replace(p + '.part', p)
    return p


def recording(speaker, n): return kept(speaker, f'wav/arctic_a{n:04d}.wav')


def words(n):
    with open(kept('slt', 'etc/txt.done.data'), encoding='utf-8') as fh:
        return re.search(rf'arctic_a{n:04d} "(.*)" \)', fh.read()).group(1)


def phones(speaker, n):
    """[(start s, end s, phone)] of a recording."""
    with open(kept(speaker, f'lab/arctic_a{n:04d}.lab')) as fh: rows = [r for r in map(str.split, fh) if len(r) == 3]
    ends = [float(r[0]) for r in rows]
    return list(zip([0.0] + ends, ends, [r[2] for r in rows]))


def line(film, vid, speaker, sentences, beat):
    """A recorded line of the sentences, a beat of silence between them: its record, and its phones in the file's time."""
    tmp = lambda n: os.path.join(film, 'audio', f'{vid}-{n}.wav')
    pieces, told, at = [], [], 0.0
    for k, n in enumerate(sentences):
        if k: voices.silence(beat, tmp(f'{k}-beat')); pieces.append(tmp(f'{k}-beat')); at += beat
        src = recording(speaker, n); voices.trim(src, tmp(k)); pieces.append(tmp(k))
        cut, long = max(0, sound.speech_edges(src, cut=True)[0] - 0.1), voices.dur(tmp(k))
        told += [(max(at, at + a - cut), min(at + long, at + b - cut), p) for a, b, p in phones(speaker, n) if b > cut and a - cut < long]
        at += long
    rel = f'audio/lines/{vid}.wav'; path = os.path.join(film, rel)
    voices.concat(pieces, path)
    a, b = sound.speech_edges(path)
    return dict(id=vid, character='C01', name='Ann', file=rel, text=' (beat) '.join(map(words, sentences)), seconds=voices.dur(path),
                speech_start=a, speech_end=b), told


def run(tool, *args):
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err): code = tool.main(list(args))
    if code: raise SystemExit(err.getvalue())
    return err.getvalue()


def scene(job):
    """The lines [(speaker, sentences, beat)] as one scene through the tools: [(method, line, its cues, its phones)]."""
    lines, methods, more = job
    with tempfile.TemporaryDirectory(prefix='arctic-', dir=SCRATCH) as film:
        for d in ('audio/lines', 'voices', 'blender', 'previz/S1', 'generations/S1'): os.makedirs(os.path.join(film, d))
        def put(rel, data):
            with open(os.path.join(film, rel), 'w', encoding='utf-8') as fh: json.dump(data, fh)
        made = [line(film, f'V{k:02d}', *l) for k, l in enumerate(lines, 1)]
        plan, t = [], 1.0
        for r, _ in made:
            long = r['speech_end'] - r['speech_start']
            plan.append(dict(who='ANN', id=r['id'], text=r['text'], t=[round(t, 3), round(t + long, 3)])); t += long + 0.8
        put('blender/style.json', dict(id='arctic', version=1, name='Arctic', face=dict(lipsync='visemes')))
        put('voices/cast.json', {'C01': {'name': 'Ann'}}); put('audio/lines.json', [r for r, _ in made])
        put('previz/S1/S1-previz-take-1.json', dict(fps=24, frames=int((t + 0.5) * 24), lines=plan))
        run(dialogue, '--film', film, '--id', 'S1')
        with open(os.path.join(film, 'generations/S1/blender/S1-dialogue.json'), encoding='utf-8') as fh: offsets = [l['offset'] for l in json.load(fh)['lines']]
        out = []
        for m in methods:
            said = run(lipsync, '--film', film, '--id', 'S1', '--method', m, *more)
            with open(os.path.join(film, 'generations/S1/blender/S1-mouth-C01.json'), encoding='utf-8') as fh: data = json.load(fh)
            if data['method'] != m: raise SystemExit(said)
            cues = [(1000 * c['start'], 1000 * c['end'], c['value']) for c in data['cues']]
            out += [(m, l, cues, [(1000 * (a + o), 1000 * (b + o), p) for a, b, p in told])
                    for l, o, (_, told) in zip(data['lines'], offsets, made)]
        return out


def every10(pieces, value, t0, n):
    """value(letter or phone) at n times, 10 ms apart, from t0."""
    at = t0 + 10 * np.arange(n); y = np.zeros(len(at))
    for a, b, v in pieces: y[(at >= a) & (at < b)] = value(v)
    return y


def score(rows):
    """The errors and the hits of one method's lines."""
    E = {k: [] for k in ('opens at the line\'s start', 'shuts at its end', 'rests when a pause starts', 'opens when it ends', 'best shift of the line')}
    hits = {k: [] for k in ('open vowels shown open', 'm, b, p shown shut', 'vowels shown shut', 'speech with the mouth in use')}
    start, end, rest, back, shift = E.values()
    for _, l, cues, told in rows:
        s0, s1 = (1000 * t for t in l['sound'])
        said = [p for p in told if p[2] not in REST]
        mine = [c for c in cues if c[2] != 'X' and c[1] > s0 and c[0] < s1]
        start.append(mine[0][0] - said[0][0]); end.append(mine[-1][1] - said[-1][1])
        gaps = [(a[1], b[0]) for a, b in zip(said, said[1:]) if b[0] - a[1] >= lipsync.PAUSE]
        for a, b in gaps:
            x = next((c for c in cues if c[2] == 'X' and min(c[1], b) - max(c[0], a) > (b - a) / 2), None)
            if x: rest.append(x[0] - a); back.append(x[1] - b)
            else: rest.append(b - a); back.append(b - a)                  # missed: as late as the pause is long
        n, far = int((s1 - s0) // 10), range(-150, 160, 10)
        want = every10(told, lambda p: HOW_OPEN.get(p, 0.7), s0, n)
        shift.append(max(far, key=lambda d: np.corrcoef(every10(cues, SHOWN.get, s0 + d, n), want)[0, 1]))
        used = every10(cues, lambda v: v != 'X', s0, n)[every10(told, lambda p: p not in REST, s0, n) > 0]
        hits['speech with the mouth in use'].append(used.mean())
        for a, b, p in said:
            near = lambda more: {SHOWN[c[2]] for c in cues if c[1] > a - more and c[0] < b + more}
            if p in OPEN and b - a > 50: hits['open vowels shown open'].append(2 in near(0))
            if p in SHUT: hits['m, b, p shown shut'].append(0 in near(FRAME))
            if p in VOWELS and b - a > 50: hits['vowels shown shut'].append(SHOWN[next(c[2] for c in cues if c[0] <= (a + b) / 2 < c[1])] == 0)
    return E, hits


def breath(job):
    """A sentence with a breath before it (shaped noise, down dB from the voice, gap s before the first sound), trimmed as
    record.py does: ms from the first sound to where the line's sound is taken to start."""
    speaker, n, down, gap = job
    with wave.open(recording(speaker, n)) as w: rate = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float)
    rng, lead, k = np.random.default_rng(n), int(0.8 * rate), int(phones(speaker, n)[1][0] * rate)
    loud = 10 ** (np.percentile(lipsync.level(np.interp(np.arange(0, len(x), rate / lipsync.RATE), np.arange(len(x)), x)), 95) / 20)
    b = rng.normal(size=int(0.3 * rate)); f = np.fft.rfft(b); hz = np.fft.rfftfreq(len(b), 1 / rate)
    b = np.fft.irfft(f * np.exp(-(np.log((hz + 1) / 1500) ** 2) / 0.8), len(b)) * np.hanning(len(b))
    b *= loud * 10 ** (down / 20) / np.sqrt(np.mean(b[len(b) // 3:-len(b) // 3] ** 2))
    before = rng.normal(0, loud * 10 ** (-50 / 20), lead); to = lead - int(gap * rate); before[to - len(b):to] += b
    with tempfile.TemporaryDirectory(prefix='arctic-', dir=SCRATCH) as d:
        raw, cut = os.path.join(d, 'raw.wav'), os.path.join(d, 'line.wav')
        with wave.open(raw, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes(np.clip(np.concatenate([before, x[k:]]), -32768, 32767).astype('<i2').tobytes())
        voices.trim(raw, cut)
        speech = [int(1000 * t) for t in sound.speech_edges(cut)]
        samples = dialogue.decode(cut)
        a, _ = lipsync.heard(lipsync.hear(samples)[1], speech, len(samples) * 1000 // lipsync.RATE)
        word = 800 - 1000 * max(0, sound.speech_edges(raw, cut=True)[0] - 0.1)
        return down, gap, a - word, speech[0] - word


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--lines', default='61-90'); ap.add_argument('--jobs', type=int, default=4); ap.add_argument('--no-rhubarb', action='store_true'); ap.add_argument('--phonetic', action='store_true')
    a = ap.parse_args(); lo, hi = map(int, a.lines.split('-')); numbers = range(lo, hi + 1)
    methods = ['loudness'] + ['rhubarb'] * (not a.no_rhubarb)
    more, jobs = ['--phonetic'] * a.phonetic, []
    for s in SPEAKERS:
        for n in numbers: recording(s, n); phones(s, n)                                 # downloaded before the jobs start
        jobs += [([(s, [n], 0) for n in numbers[k:k + 5]], methods, more) for k in range(0, len(numbers), 5)]
        jobs.append(([(s, numbers[2 * k:2 * k + 2], b) for k, b in enumerate(BEATS) if len(numbers) > 2 * k + 1], methods, more))
    words(lo)
    with multiprocessing.Pool(a.jobs) as pool:
        rows = [r for rs in pool.imap(scene, jobs) for r in rs]
        breaths = pool.map(breath, [(s, n, d, g) for d in (-30, -25, -20, -16) for g in (0, 0.06, 0.15) for s in SPEAKERS for n in numbers])
    for m in methods:
        E, hits = score([r for r in rows if r[0] == m])
        print(f'\n{m}: {len([r for r in rows if r[0] == m])} lines\n{"":29}count  median  |error| median  9 in 10 within  within 1 frame  2 frames')
        for k, v in E.items():
            v = np.array(v)
            print(f'{k:29}{len(v):5}{np.median(v):+8.0f}{np.median(abs(v)):16.0f}{np.percentile(abs(v), 90):16.0f}{np.mean(abs(v) <= FRAME):16.0%}{np.mean(abs(v) <= 2 * FRAME):10.0%}')
        for k, v in hits.items(): print(f'{k:29}{len(v):5}{np.mean(v):8.0%}' + (f' (lowest line {min(v):.0%})' if k.startswith('speech') else ''))
    print('\na breath before the line: lines whose mouth opens more than 100 ms early (whose record starts on the breath)')
    for d in (-30, -25, -20, -16):
        print(f'{d} dB: ' + ', '.join(f'{int(g * 1000)} ms before it {sum(e < -100 for e, _ in v)} ({sum(r < -100 for _, r in v)}) of {len(v)}'
                                      for g in (0, 0.06, 0.15) for v in [[(e, r) for x, y, e, r in breaths if (x, y) == (d, g)]]))


if __name__ == '__main__':
    main()
