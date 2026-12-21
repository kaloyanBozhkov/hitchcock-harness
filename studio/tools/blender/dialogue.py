"""A Blender scene's dialogue track: the film's recorded lines placed at the scene's previz times, as one wav on the previz
clock, and a JSON of every placed line and each character's speech spans (read by lipsync.py and take.py).

    python tools/blender/dialogue.py --film <film> --id <G> [--take N | --from <take json>] [--json]

The take is previz/<G>/<G>-previz-take-N.json (--take N, else the newest), or any take JSON of that shape (--from, such as
a beauty render's plan): its fps, frames and lines [{who, text, t: [t0, t1]}]. Each line is matched to its record in
audio/lines.json (tools/voices/record.py): by the line's own id when it has one ("id": "V03"), else by the character
(voices/cast.json's name, in capitals, is the line's who) and the same words; a line said twice is matched in order. The
line's wav is placed so its first word (the record's speech_start) lands on t0; lines that overlap are summed, and the
whole track is turned down to a -1 dBFS peak only when the sum goes over it. Writes, in the scene's generation folder
(generations/<G>, else blocks/<G>, as the previz kit finds it):
    blender/<G>-dialogue.wav    mono, 48 kHz, 16-bit, exactly round(frames * 48000 / fps) samples (silence for no lines)
    blender/<G>-dialogue.json   the placed lines (id, character, who, text, t, file, sha1, offset, speech, cut_head,
                                cut_tail), spans by character, gain_db and the warnings
Both are written again on every run. Warnings (in the JSON and on stderr): speech running past the line's t1 by more than a
frame, a line cut at the scene's end, lead room cut at 0 s, the peak turned down. Exit codes: 0 written, 1 a line or a file
refused (nothing written), 2 no film, no such scene id or no take JSON. ffmpeg (HARNESS_FFMPEG) decodes the line files;
standard library otherwise. Tested by tools/blender/test_dialogue.py."""
import argparse, array, json, math, operator, os, re, subprocess, sys, time, wave

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
for _d in ('lib', 'previz', 'voices'):
    sys.path.insert(0, os.path.join(TOOLS, _d))
import filehash, filmpath, scene_id
import film as voices                    # tools/voices/film.py: canon(), path_of(), lines.json, FFMPEG
from kit.film import Film                # the previz kit's film config: generation_dir(), plain Python

RATE = 48000
PEAK = 32767 * 10 ** (-1 / 20)           # -1 dBFS
FADE = 0.04                              # s of fade-out where the scene's end cuts a line
ABOUT = ('The scene\'s dialogue track (tools/blender/dialogue.py): the recorded lines at the previz times. '
         'Read by lipsync.py and take.py.')
TAKE = re.compile(r'-previz-take-(\d+)\.json$')


class Refused(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def take_json(F, G, take=None, src=None):
    """The take JSON's path: --from, else previz/<G>/<G>-previz-take-N.json (take N, else the newest)."""
    if src:
        p = os.path.expanduser(src)
        p = os.path.join(F, p) if not os.path.isabs(p) and os.path.exists(os.path.join(F, p)) else os.path.abspath(p)
        if not os.path.isfile(p):
            raise Refused(2, f'no take JSON at {src}')
        return p
    d = os.path.join(F, 'previz', G)
    found = {int(m.group(1)): os.path.join(d, n) for n in (os.listdir(d) if os.path.isdir(d) else [])
             for m in [TAKE.search(n)] if m and n.startswith(G + '-previz-take-')}
    if take is not None and take not in found:
        raise Refused(2, f'no previz take {take} of {G} (previz/{G}/{G}-previz-take-{take}.json)')
    if not found:
        raise Refused(2, f'no previz take of {G} (previz/{G}/{G}-previz-take-N.json): render the previz first')
    return found[take if take is not None else max(found)]


def words(text):
    """A line's words as voices/film.py folds them, a written (beat) left out."""
    return voices.canon(re.sub(r'\(beat\)', ' ', text or '', flags=re.I))


def match(G, lines, records, cast):
    """Each previz line's record in lines.json: by its id, else by who and words, repeats in order; Refused for a miss."""
    by_id = {r.get('id'): r for r in records}
    who = lambda r: ((cast.get(r.get('character')) or {}).get('name') or r.get('name') or '').upper()
    used, out = set(), []
    for l in lines:
        if l.get('id'):
            r = by_id.get(l['id'])
        else:
            w = words(l.get('text'))
            r = next((r for r in records if id(r) not in used and who(r) == l['who'] and words(r.get('text')) == w), None)
        if r is None:
            raise Refused(1, f'{G}: no recorded line for {l["who"]} at {l["t"][0]:.2f} s "{l.get("text", "")}"'
                             + (f' (id {l["id"]} is not in audio/lines.json)' if l.get('id') else '')
                             + ': record it (tools/voices/record.py --todo lists the takes still to speak), or give the previz'
                               ' line its id (id: \'V03\') in the scene script')
        used.add(id(r))
        out.append((l, r))
    return out


def decode(path):
    """A line file as 16-bit mono samples at 48 kHz (ffmpeg on a pipe)."""
    r = subprocess.run([voices.FFMPEG, '-v', 'error', '-i', path, '-f', 's16le', '-ac', '1', '-ar', str(RATE), '-'],
                       capture_output=True)
    if r.returncode:
        raise Refused(1, f'ffmpeg could not read {path}: {r.stderr.decode(errors="replace").strip()[-300:]}')
    a = array.array('h'); a.frombytes(r.stdout[:len(r.stdout) // 2 * 2])
    if sys.byteorder == 'big': a.byteswap()
    return a


def build(F, G, take=None, src=None):
    """The track's samples and its JSON; Refused before anything is written."""
    p = take_json(F, G, take, src)
    try:
        with open(p, encoding='utf-8') as fh: T = json.load(fh)
        fps, frames = T['fps'], int(T['frames'])
        if not fps > 0: raise ValueError
        lines = sorted((dict(l, who=str(l.get('who', '')).upper(), t=[float(l['t'][0]), float(l['t'][1])])
                        for l in T.get('lines') or []), key=lambda l: l['t'][0])
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        raise Refused(2, f'{os.path.relpath(p, F)} is not a take JSON (it needs fps, frames and lines with who, text and t)')
    n = int(round(frames * RATE / fps)); dur = n / RATE; frame = 1 / fps
    placed, warnings, track = [], [], array.array('i', bytes(4 * n))
    if lines:
        if not os.path.exists(voices.lines_file(F)):
            raise Refused(1, f'{G}: no audio/lines.json in the film: build the lines first (tools/voices/record.py)')
        cp = os.path.join(F, 'voices', 'cast.json')
        cast = {}
        if os.path.exists(cp):
            with open(cp, encoding='utf-8') as fh: cast = json.load(fh)
        pairs = match(G, lines, voices.load_lines(F), cast)
        for l, r in pairs:
            if not os.path.isfile(voices.path_of(F, r['file'])):
                raise Refused(1, f'{G}: {r["id"]}\'s line file {r["file"]} is missing: build it again (tools/voices/record.py --redo {r["id"]})')
        for l, r in pairs:
            wav = voices.path_of(F, r['file']); a = decode(wav)
            t0, t1 = l['t']
            s0 = float(r.get('speech_start') or 0.0); s1 = float(r.get('speech_end') or r.get('seconds') or len(a) / RATE)
            off = int(round((t0 - s0) * RATE)); i0 = max(0, -off); i1 = max(i0, min(len(a), n - off))
            seg = a[i0:i1]
            if i1 < len(a):                                     # the scene's end cuts it: a short fade-out
                k = min(len(seg), int(FADE * RATE))
                for j in range(k): seg[len(seg) - k + j] = int(round(seg[len(seg) - k + j] * (k - 1 - j) / k))
            track[off + i0:off + i1] = array.array('i', map(operator.add, track[off + i0:off + i1], seg))
            o = off / RATE; speech = [round(min(max(o + s0, 0.0), dur), 3), round(min(max(o + s1, 0.0), dur), 3)]
            tag = f'{G} {r["id"]} {l["who"]} at {t0:.2f} s'
            if i0: warnings.append(f'{tag}: {i0 / RATE:.3f} s of its lead room before the first word is cut at 0 s')
            if i1 < len(a): warnings.append(f'{tag}: cut at the scene\'s end ({(len(a) - i1) / RATE:.3f} s cut, {FADE * 1000:.0f} ms fade-out)')
            if o + s1 > t1 + frame:
                warnings.append(f'{tag}: the speech runs to {o + s1:.3f} s, {o + s1 - t1:.3f} s past its previz end {t1:.3f} s:'
                                ' re-time the previz (Flow 5)')
            placed.append(dict(id=r['id'], character=r.get('character'), who=l['who'], text=l.get('text', ''), t=[t0, t1],
                               file=os.path.relpath(wav, F), sha1=filehash.sha1(wav), offset=round(o, 3), speech=speech,
                               cut_head=round(i0 / RATE, 3), cut_tail=round((len(a) - i1) / RATE, 3)))
    peak = max(max(track, default=0), -min(track, default=0))
    gain_db = math.floor(20 * math.log10(PEAK / peak) * 100) / 100 if peak > PEAK else 0.0   # the gain applied is the one recorded
    gain = 10 ** (gain_db / 20)
    if gain < 1:
        warnings.append(f'{G}: the lines sum to a peak over -1 dBFS: the whole track is turned down {gain_db:.2f} dB')
    samples = array.array('h', (int(round(x * gain)) for x in track) if gain < 1 else track)
    spans = {}
    for x in placed: spans.setdefault(x['character'], []).append(x['speech'])
    data = dict(about=ABOUT, generation=G, **{'from': os.path.relpath(p, F)}, fps=fps, frames=frames, duration=T.get('duration'),
                sample_rate=RATE, samples=n, wav=f'{G}-dialogue.wav', gain_db=gain_db,
                made=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), lines=placed,
                spans={c: sorted(s) for c, s in sorted(spans.items(), key=lambda kv: str(kv[0]))}, warnings=warnings)
    return samples, data


def out_dir(F, G):
    """<generation folder>/blender, the generation folder as the previz kit finds it."""
    try:
        return os.path.join(Film(F).generation_dir(G), 'blender')
    except ValueError as e:                             # a film.json the kit refuses (its ratio)
        raise Refused(2, str(e))


def write(d, G, samples, data):
    """<G>-dialogue.wav and .json in d, each written whole; the wav's path."""
    os.makedirs(d, exist_ok=True)
    wav = os.path.join(d, data['wav'])
    if sys.byteorder == 'big': samples = array.array('h', samples); samples.byteswap()
    with wave.open(wav + '.part', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(samples.tobytes())
    js = os.path.join(d, f'{G}-dialogue.json')
    with open(js + '.part', 'w', encoding='utf-8') as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False); fh.write('\n')
    os.replace(wav + '.part', wav); os.replace(js + '.part', js)
    return wav


def main(argv=None):
    ap = argparse.ArgumentParser(prog='dialogue.py', description='A Blender scene\'s dialogue track from its recorded lines at the previz times.')
    ap.add_argument('--film'); ap.add_argument('--id', required=True)
    g = ap.add_mutually_exclusive_group(); g.add_argument('--take', type=int); g.add_argument('--from', dest='src')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    try:
        try:
            F = filmpath.film_dir(a.film, who='dialogue.py')
        except SystemExit as e:
            raise Refused(2, str(e.code))
        G = scene_id.scene_id_key(a.id)
        if not G:
            raise Refused(2, f'{a.id!r} is not a scene id (S3, S3b, S3.1)')
        d = out_dir(F, G)
        samples, data = build(F, G, a.take, a.src)
        wav = write(d, G, samples, data)
    except Refused as e:
        print(f'dialogue.py: {e}', file=sys.stderr)
        return e.code
    for w in data['warnings']: print(f'dialogue.py: WARN {w}', file=sys.stderr)
    if a.json:
        print(json.dumps(data, indent=1, ensure_ascii=False))
    elif not data['lines']:
        print(f'no lines in {G}: a silent track, {data["samples"] / RATE:.3f} s → {os.path.relpath(wav, F)}')
    else:
        print(f'{G}: {len(data["lines"])} line{"s" * (len(data["lines"]) != 1)}, {len(data["spans"])} character'
              f'{"s" * (len(data["spans"]) != 1)}, {data["samples"] / RATE:.3f} s → {os.path.relpath(wav, F)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
