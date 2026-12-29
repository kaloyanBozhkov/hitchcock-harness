"""A line the owner said in a talk already, word for word, as a recording of the film's (#253). The app runs it for the record page
(src/server/record/fromTalk.ts); record_page.py make --talk <slug> has found where each such line is, and that it can be cut out there.
    FILM=<film> .venv/bin/python tools/voices/talk_lines.py cut --line V05
Reads the list (voices/record/sheet.json, never spec.py) and that stretch of the talk's recording, looks once more whether its words
are the line's and the voice rests at both ends (talk.py rest_between()), and writes audio/own/V05-talk-<n>.wav, with its words beside it
(.stt.json), so that own_voice.py files it as any other recording and nobody hears it again. The talk is only read.
Prints one line of JSON:
    {line, state: "cut", file, seconds, fold}   the new recording, and the words it is for, as they are compared
    {line, state: "gone"}                       the talk does not have it (any more), or not so that it can be cut out
Exit 0 for both; anything else: it could not be done, and stderr says why.
The cut is in the middle of the rest right beside the line, KEEP from it at most, with a fade of FADE at the edge.
Needs numpy and ffmpeg. Tested by tools/voices/test_talk_lines.py."""
import argparse, json, os, re, subprocess, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import film, record_page, speech, talk

RATE = speech.RATE
KEEP = 1.0                          # s of a rest that are kept, and half of it at most: the word beside it begins softly, or dies away
FADE = 0.010                        # s


def stretch(path, start, end):
    """The recording's samples from start to end (s), 1.0 the loudest. Only that much is read."""
    # -ss before -i: ffmpeg goes there by itself, and leaves out what it had to read before
    r = subprocess.run([film.FFMPEG, '-v', 'error', '-nostdin', '-ss', f'{start:.3f}', '-t', f'{end - start:.3f}', '-i', path, '-vn', '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], capture_output=True)
    if r.returncode or not r.stdout: raise talk.Refused('the talk\'s recording could not be read: ' + (r.stderr.decode(errors='replace').strip().split('\n')[-1] or 'no sound in it'))
    return np.frombuffer(r.stdout, '<f4').astype(float)


def ends(part, i, j):
    """(from, to) in s of the words i to j of a part, with the rest at either end; None when they run on into others."""
    W, rests = part['words'], part.get('rests', []); before, after = (talk.rest_between(W, k, rests) if 0 < k < len(W) else None for k in (i, j + 1))
    if before == [] or after == []: return None
    a = max(0.0, W[i]['start'] - KEEP) if before is None else max(sum(before[-1]) / 2, before[-1][1] - KEEP)      # the rest nearest to the line: an "um" before it stays out
    b = min(part['seconds'], W[j]['end'] + KEEP) if after is None else min(sum(after[0]) / 2, after[0][0] + KEEP)
    return a, b


def new_name(F, line):
    """audio/own/V05-talk-<n>, free with any ending."""
    d = os.path.join(F, 'audio', 'own'); os.makedirs(d, exist_ok=True)
    taken = [int(m[1]) for f in os.listdir(d) for m in [re.match(rf'{re.escape(line)}-talk-(\d+)\.', f)] if m]
    return f'audio/own/{line}-talk-{max(taken, default=0) + 1}'


def cut(F, lid):
    """One line's recording out of the talk; what main() prints."""
    S = record_page.read_json(record_page.path_of(F)); eq = S.get('equiv', {}); gone = dict(line=lid, state='gone')
    line = next((l for s in S.get('scenes', []) for l in s['lines'] if l['id'] == lid), None)
    if not line: raise talk.Refused(f'voices/record/sheet.json has no line {lid}')
    if not S.get('talk') or not line.get('talk'): return gone
    folder, _, P = talk.open_talk(str(S['talk'])); at = line['talk']
    place, part = next(((k, p) for k, p in enumerate(P['parts'], 1) if not p.get('out') and p['counts'] == at.get('recording')), (0, None))
    said = talk.part_of(folder, part, place) if part else {'words': []}; W = said['words']; texts = [l['words'] for s in S['scenes'] for l in s['lines'] if l['character'] in S['own']]
    i, j = (next((k for k, w in enumerate(W) if w['n'] == at.get(e)), None) for e in ('first', 'last'))
    if i is None or j is None or record_page.fold_of(W[i:j + 1], texts, eq) != line['fold']: return gone
    span = ends(said, i, j)
    if not span: return gone
    y = stretch(talk.own(folder, said['file']), *span).copy(); n = min(int(FADE * RATE), len(y) // 2); y[:n] *= np.linspace(0, 1, n); y[len(y) - n:] *= np.linspace(1, 0, n)
    if speech.empty(32768 * y): return gone
    name, seconds = new_name(F, lid), len(y) / RATE; path = os.path.join(F, name); half = f'{os.path.dirname(path)}/.{os.path.basename(path)}.half'
    subprocess.run([film.FFMPEG, '-y', '-v', 'error', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-c:a', 'pcm_s16le', '-f', 'wav', half], input=y.astype('<f4').tobytes(), check=True)
    on = lambda s: round(min(max(s - span[0], 0.0), seconds), 3)
    words = [dict(text=w['text'], start=on(w['start']), end=on(w['end']), type='word') for w in W[i:j + 1]]
    record_page.write_whole(path + '.stt.json', dict(language=said['language'], words=words, talk=dict(slug=S['talk'], recording=said['recording'], start=round(span[0], 3), end=round(span[1], 3))))
    os.replace(half, path + '.wav'); os.utime(path + '.stt.json')             # film.words_of() goes by the newer one
    return dict(line=lid, state='cut', file=name + '.wav', seconds=round(seconds, 3), fold=line['fold'])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True); ct = sub.add_parser('cut', help='one line\'s recording out of the talk (the app runs it)')
    ct.add_argument('--film', help='the film folder (else $FILM)'); ct.add_argument('--line', required=True, metavar='VID'); A = ap.parse_args()
    try: print(json.dumps(cut(film.film_root(['--film', A.film] if A.film else []), A.line), ensure_ascii=False))
    except talk.Refused as e: sys.exit(str(e))


if __name__ == '__main__': main()
