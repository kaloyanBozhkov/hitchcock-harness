"""A line the owner said in a talk already, word for word, as a recording of the film's (#253). The app runs it for the record page
(src/server/record/fromTalk.ts); record_page.py make --talk <slug> has found where each such line is.
    FILM=<film> .venv/bin/python tools/voices/talk_lines.py cut --line V05
Reads the list (voices/record/sheet.json, never spec.py) and that stretch of the talk's recording, looks once more whether its words
are the line's, and writes audio/own/V05-talk-<n>.wav with its words beside it (.stt.json), so that own_voice.py files it as any
other recording and nobody hears it again. The talk itself is only read. Prints one line of JSON:
    {line, state: "cut", file, seconds, fold}   the new recording, and the words it is for, as they are compared
    {line, state: "gone"}                       the talk does not have it (any more), or not in these words
Exit 0 for both; anything else: it could not be done, and stderr says why.

Where it is cut. own_voice.py cuts in pauses. In a talk the words may run on, so the cut goes to the quietest moment between the two
words, with a fade of FADE. Beyond it there is no room to hear, and a line needs some: a pause to end in, and for the clean-up to
measure the noise in (polish.py). That is the recording's own, from its quietest moment near the line (room()). With a pause there,
up to its middle is kept as it is.
Needs numpy and ffmpeg. Tested by tools/voices/test_talk_lines.py; how clean the cuts are: fixtures/talk/measure_cuts.py."""
import argparse, json, os, re, subprocess, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import film, record_page, speech, talk

RATE = speech.RATE
AROUND = 15.0                       # s of the talk read on either side of the line: for its words' neighbours, and for the room
KEEP = 1.0                          # s: no more of a real pause than this is kept
ROOM = 0.45                         # s of quiet a line has at least on either side: more than record.py keeps (film.TAIL)
FADE = 0.010                        # s
STILL = 0.25                        # s: the piece of the room that is laid out
FINE = 5                            # ms: how finely the quietest moment is looked for


def stretch(path, start, end):
    """The recording's samples from start to end (s), 1.0 the loudest. Only that much is read."""
    # -ss before -i: ffmpeg goes there by itself, and leaves out what it had to read before
    r = subprocess.run([film.FFMPEG, '-v', 'error', '-nostdin', '-ss', f'{start:.3f}', '-t', f'{end - start:.3f}', '-i', path, '-vn', '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], capture_output=True)
    if r.returncode or not r.stdout: raise talk.Refused('the talk\'s recording could not be read: ' + (r.stderr.decode(errors='replace').strip().split('\n')[-1] or 'no sound in it'))
    return np.frombuffer(r.stdout, '<f4').astype(float)


def loudness(x, ms=FINE):
    """dB of each ms-long piece of x, over a window twice as long."""
    n = RATE * ms // 1000; total = np.concatenate([[0.0], np.cumsum(np.pad(x, (n // 2, 2 * n)) ** 2)]); at = np.arange(0, len(x), n)
    return 10 * np.log10((total[at + 2 * n] - total[at]) / (2 * n) + 1e-12)


def pauses(x, W):
    """The silences of x as spans in s, against how loud the words are."""
    e = speech.level(32768 * x); said = np.zeros(len(e), bool)
    for w in W: said[max(0, int(1000 * w['start'] / speech.HOP)):max(0, int(1000 * w['end'] / speech.HOP) + 1)] = True
    return [(a / 1000, b / 1000) for a, b in speech.silences(e - np.percentile(e[said] if said.any() else e, 95))]


def border(x, still, before, after):
    """Where to cut between two words (s), and how much of the pause there is on either side of the cut: (at, quiet before, quiet after)."""
    a, b = (before['start'] + before['end']) / 2, (after['start'] + after['end']) / 2
    p, q = max(((max(p, a), min(q, b)) for p, q in still if q > a and p < b), key=lambda s: s[1] - s[0], default=(0, 0))
    if q > p: at = (p + q) / 2; return at, at - p, q - at
    a, b = max(a, before['end'] - 0.12), min(b, after['start'] + 0.12); e = loudness(x); k = np.arange(int(1000 * a / FINE), max(int(1000 * a / FINE) + 1, int(1000 * b / FINE)))
    k = k[k < len(e)]; return (float(k[np.argmin(e[k])] + 0.5) * FINE / 1000 if len(k) else before['end']), 0.0, 0.0


def room(x, still):
    """STILL seconds of the room alone, the quietest in x; None when nothing in it is still that long."""
    n, best = int(STILL * RATE), None; e = loudness(x); m = int(1000 * STILL / FINE)
    for p, q in still:
        for k in range(int(1000 * p / FINE) + 1, int(1000 * q / FINE) - m):
            top = e[k:k + m].max()
            if best is None or top < best[0]: best = (top, k * RATE * FINE // 1000)
    return x[best[1]:best[1] + n] if best else None


def laid_out(piece, n):
    """The room, n samples of it: there and back again, so that it has no seam."""
    both = np.concatenate([piece, piece[::-1]]); return np.tile(both, n // len(both) + 1)[:n]


def joined(a, b):
    """a and then b, the one fading into the other over FADE."""
    n = min(int(FADE * RATE), len(a), len(b))
    if not n: return np.concatenate([a, b])
    t = np.linspace(0, np.pi / 2, n); return np.concatenate([a[:-n], a[-n:] * np.cos(t) + b[:n] * np.sin(t), b[n:]])


def cut(x, W, first, last):
    """The words first to last of W, cut out of x: (the samples, where they start in x in s, what was laid before them in s). W is in the
    times of x and has the words beside them too."""
    still = pauses(x, W); end = len(x) / RATE
    a, _, before = border(x, still, W[first - 1], W[first]) if first else (0.0, 0.0, W[first]['start'])
    b, after, _ = border(x, still, W[last], W[last + 1]) if last + 1 < len(W) else (end, end - W[last]['end'], 0.0)
    if before > KEEP: a += before - KEEP; before = KEEP
    if after > KEEP: b -= after - KEEP; after = KEEP
    y = x[int(a * RATE):int(b * RATE)]; quiet = room(x, still); lead = 0.0
    if quiet is None: return faded(y), a, 0.0
    f = int(FADE * RATE)
    if before < ROOM: n = int((ROOM - before) * RATE); y = joined(laid_out(quiet, n + f), y); lead = n / RATE
    if after < ROOM: y = joined(y, laid_out(quiet, int((ROOM - after) * RATE) + f))
    return faded(y), a, lead


def faded(y):
    n = min(int(FADE * RATE), len(y) // 2); y = y.copy()
    if n: y[:n] *= np.linspace(0, 1, n); y[-n:] *= np.linspace(1, 0, n)
    return y


def new_name(F, line):
    """audio/own/V05-talk-<n>, free with any ending."""
    d = os.path.join(F, 'audio', 'own'); os.makedirs(d, exist_ok=True)
    taken = [int(m[1]) for f in os.listdir(d) for m in [re.match(rf'{re.escape(line)}-talk-(\d+)\.', f)] if m]
    return f'audio/own/{line}-talk-{max(taken, default=0) + 1}'


def line_cut(F, lid):
    """One line's recording out of the talk; what main() prints."""
    S = record_page.read_json(record_page.path_of(F)); eq = S.get('equiv', {}); gone = dict(line=lid, state='gone')
    line = next((l for s in S.get('scenes', []) for l in s['lines'] if l['id'] == lid), None)
    if not line: raise talk.Refused(f'voices/record/sheet.json has no line {lid}')
    if not S.get('talk') or not line.get('talk'): return gone
    folder, _, P = talk.open_talk(str(S['talk'])); at = line['talk']
    place, part = next(((k, p) for k, p in enumerate(P['parts'], 1) if not p.get('out') and p['counts'] == at.get('recording')), (0, None))
    said = talk.part_of(folder, part, place) if part else {'words': []}; W = said['words']
    texts = [l['words'] for s in S['scenes'] for l in s['lines'] if l['character'] in S['own']]
    i, j = (next((k for k, w in enumerate(W) if w['n'] == at.get(e)), None) for e in ('first', 'last'))
    if i is None or j is None or record_page.fold_of(W[i:j + 1], texts, eq) != line['fold']: return gone
    start = max(0.0, W[i]['start'] - AROUND); end = min(said['seconds'], W[j]['end'] + AROUND)
    x = stretch(talk.own(folder, said['file']), start, end)
    near = [k for k, w in enumerate(W) if w['end'] > start and w['start'] < start + len(x) / RATE]
    here = [dict(w, start=w['start'] - start, end=w['end'] - start) for w in (W[k] for k in near)]
    y, a, lead = cut(x, here, near.index(i), near.index(j)); seconds = len(y) / RATE
    if not len(y) or speech.empty(32768 * y): return gone
    name = new_name(F, lid); path = os.path.join(F, name); half = f'{os.path.dirname(path)}/.{os.path.basename(path)}.half'
    subprocess.run([film.FFMPEG, '-y', '-v', 'error', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-c:a', 'pcm_s16le', '-f', 'wav', half], input=y.astype('<f4').tobytes(), check=True)
    on = lambda s: round(min(max(s - a + lead, 0.0), seconds), 3)
    words = [dict(text=w['text'], start=on(w['start']), end=on(w['end']), type='word') for w in here[near.index(i):near.index(j) + 1]]
    note = dict(language=said['language'], words=words, talk=dict(slug=S['talk'], recording=said['recording'], start=round(start + a, 3), end=round(start + a + seconds, 3)))
    record_page.write_whole(path + '.stt.json', note); os.replace(half, path + '.wav')
    os.utime(path + '.stt.json')                                              # film.words_of() goes by the newer one
    return dict(line=lid, state='cut', file=name + '.wav', seconds=round(seconds, 3), fold=line['fold'])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True); ct = sub.add_parser('cut', help='one line\'s recording out of the talk (the app runs it)')
    ct.add_argument('--film', help='the film folder (else $FILM)'); ct.add_argument('--line', required=True, metavar='VID'); A = ap.parse_args()
    try: print(json.dumps(line_cut(film.film_root(['--film', A.film] if A.film else []), A.line), ensure_ascii=False))
    except talk.Refused as e: sys.exit(str(e))


if __name__ == '__main__': main()
