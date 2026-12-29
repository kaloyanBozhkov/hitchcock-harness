"""Mouth cues for a Blender scene: when each speaking character's mouth takes which shape, from the recorded lines.

    python tools/blender/lipsync.py --film <film> --id <G> [--method rhubarb|loudness] [--phonetic] [--json]

Reads the scene's dialogue track, <G>-dialogue.json (dialogue.py: run it first), and writes beside it, for each character
who speaks, <G>-mouth-<CID>.json: its cues in scene seconds, covering the whole scene, each a Rhubarb letter (A to H, X).
The shape: tools/blender/README.md, Mouth cues. Each line is heard in its own file, so nobody else's voice is in it; one that
was said again in another voice (tools/voices/voice_box.py) in the person's own (the track's "plain"), at the same moments.
How a line's cues are made follows the character's face (its pinned model's face, else the film's style):
    more mouths than loudness can show    Rhubarb Lip Sync, told the line's words (all nine; blocky's five)
    no more than those                    the line's loudness between 300 and 3000 Hz: D loud, B softer, A nearly shut
--method picks one for every line. Either way the mouth is at rest (X) outside the line's sound and in every silence of
PAUSE or more; where Rhubarb rests in the middle of sound, the loudness fills in; a shape shorter than CRUMB joins its
neighbour. The line's sound is its speech (the track's), and up to REACH more on either side where a soft first or last
sound runs on from it. A breath, a click and the room's noise are none of it (quiet() and heard() in lib/speech.py say how they are told).
Rhubarb is RHUBARB_BIN (the environment, else the app's .env.local; a line says so when it names no program here, as a Mac's
path does in the sandbox), else the one setup.sh installed, else rhubarb on the PATH, else the Mac's job runner (scripts/blender-runner/submit.py: from the sandbox, for a film in the repo folder). With
none of them, when it fails on a line, or once it has not answered in time, the loudness is used and one line says so.
It knows English words only. Words in another alphabet are left to its sound-by-sound mode, and a line says so; --phonetic
asks for that mode on every line (Spanish, Italian, ...). A recording with nothing in it leaves the mouth at rest, said too.
Refused, nothing written: a line file, or the previz take, changed since the track was made (dialogue.py again).
The same track gives the same files. A character with no line has no file; one left from before is removed.
Exit codes: 0 written, 1 refused, 2 no film, no such scene id or no dialogue track. numpy; ffmpeg (HARNESS_FFMPEG) decodes
the line files. Tested by tools/blender/test_lipsync.py."""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile, unicodedata, wave

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'lib')]
import numpy as np
import filehash, filmpath, scene_id
import model as models, style as styles
from dialogue import RATE, Refused, decode, out_dir
from speech import PAUSE, empty, heard, joined, level, runs, silences

ABOUT = ('One character\'s mouth cues in a scene (tools/blender/lipsync.py), in scene seconds. '
         'Read by the kit\'s faces and take.py.')
SETUP = os.path.expanduser('~/Library/Application Support/hitchcock-harness/rhubarb/rhubarb')   # scripts/blender-setup.sh's
SUBMIT = os.path.join(os.path.dirname(STUDIO), 'scripts', 'blender-runner', 'submit.py')
NOT_RUN = 200                            # submit.py's own exit codes start here: Rhubarb never ran, or was lost
RETURNED = 8192                          # and it gives back only this much of the end of what Rhubarb printed
TIMED_OUT = (143, 137)                   # and its codes for a job stopped at its time limit
PATIENCE = (60, 15)                      # Rhubarb's time limit: s, and s for each s of the line (a busy Mac took 9)
# times are whole milliseconds. What counts as sound is lib/speech.py's; after a change to any of these, run
# fixtures/mouth-cues/measure_cues.py: the tests do not hold them all (README, How well it is timed)
CRUMB = 40                               # a shorter shape is not seen (a frame at 24 fps is 42)
BAND = (300, 3000)                       # Hz: strong in open vowels, weak in m, b, p, s and f
BY_LOUDNESS = 'XABD'                     # the only letters it gives: a face with other mouths too needs Rhubarb
LOUD, SHUT = -8, -16                     # dB under the band's loud parts: D above LOUD, A below SHUT, else B


class NoRhubarb(Exception):
    """Rhubarb gave no cues; gone: it will not for the next line either."""
    def __init__(self, why, gone):
        super().__init__(why)
        self.gone = gone


# ---- cues as pieces: [(from ms, to ms, letter)] ----

def minus(pieces, spans):
    """The pieces with the spans [(a, b)] cut out."""
    for a, b in spans:
        pieces = [q for x, y, v in pieces for q in ((x, min(y, a), v), (max(x, b), y, v)) if q[1] > q[0]]
    return pieces


def over(under, top):
    """top's pieces laid over under's, in order."""
    return sorted(minus(under, [p[:2] for p in top]) + top)


def tidy(pieces):
    """No piece shorter than CRUMB: the shortest first, each joins the longer neighbour it touches (none: it goes)."""
    pieces = joined(pieces)
    while pieces:
        i = min(range(len(pieces)), key=lambda k: pieces[k][1] - pieces[k][0])
        a, b, _ = pieces[i]
        if b - a >= CRUMB: break
        near = [p for p in pieces[max(0, i - 1):i + 2] if p[1] == a or p[0] == b]
        rest = pieces[:i] + pieces[i + 1:]
        if near:
            x, y, v = max(near, key=lambda p: p[1] - p[0])
            rest[rest.index((x, y, v))] = (min(x, a), max(y, b), v)
        pieces = joined(rest)
    return pieces


# ---- the line's sound ----

def band(x):
    """Only the sound inside BAND."""
    f = np.fft.rfft(x); hz = np.fft.rfftfreq(len(x), 1 / RATE)
    f[(hz < BAND[0]) | (hz > BAND[1])] = 0
    return np.fft.irfft(f, len(x))


def hear(samples):
    """(the line's loudness as pieces of D, B and A, its silences as spans), in the line file's time; no piece when there
    is no voice in it."""
    x = np.array(samples, dtype=float)
    if empty(x): return [], []
    e, b = level(x), level(band(x))
    e -= np.percentile(e, 95); b -= np.percentile(b, 95)
    return (runs('D' if v > LOUD else 'A' if v < SHUT else 'B' for v in b), silences(e))


# ---- Rhubarb ----

def program(path):
    """Whether the path is a file that may be run, by its own mode: on the sandbox's shared folder os.access() says yes to all."""
    return os.path.isfile(path) and bool(os.stat(path).st_mode & 0o111)


def rhubarb_setting():
    """RHUBARB_BIN as scripts/blender-setup.sh's setting() reads it: the environment, else its last line in the app's
    .env.local without a trailing " # comment" and quotes, a leading ~/ made the home folder; '' when it is not set."""
    given = os.environ.get('RHUBARB_BIN')
    if given: return given
    app = os.environ.get('HARNESS_APP') or os.path.dirname(STUDIO)
    try:
        with open(os.path.join(app, '.env.local'), encoding='utf-8', errors='replace') as fh:
            found = re.findall(r'^[ \t]*(?:export[ \t]+)?RHUBARB_BIN=(.*)$', fh.read(), re.M)
    except OSError:
        return ''
    v = re.sub(r'\s+#.*$', '', found[-1]).rstrip() if found else ''
    v = re.sub(r'["\']$', '', re.sub(r'^["\']', '', v))
    return os.path.expanduser(v) if v.startswith('~/') else v


def rhubarb_command(seconds):
    """Rhubarb on this machine, else through the Mac's job runner, and the time limit of a run here (the runner keeps its
    job's own, and submit.py how long the job may wait for its turn)."""
    here = next(filter(program, (rhubarb_setting(), SETUP)), None) or shutil.which('rhubarb')
    if here: return [here], seconds
    if os.path.isfile(SUBMIT): return [sys.executable, SUBMIT, 'rhubarb', '--timeout', str(min(seconds, 3600)), '--'], None
    raise NoRhubarb('it is not installed (./setup.sh)', True)


def other_alphabet(words):
    """Whether the words have a letter of another alphabet: Rhubarb would drop them without a word. Not one: a letter-like
    sign of a Latin text (the apostrophe U+02BC, 1ª, the µ of 5 µm)."""
    return any(unicodedata.category(c) in ('Lu', 'Ll', 'Lt', 'Lo') and c != '\u03bc' and not unicodedata.name(c, '').startswith('LATIN')
               for c in unicodedata.normalize('NFKC', words))


def rhubarb(d, samples, words):
    """Rhubarb's cues for a line, as pieces without its X; NoRhubarb when there are none. words: None for its sound-by-sound
    mode. d is where its input files go for the run: the job runner only reads files in the repo folder."""
    command, limit = rhubarb_command(int(np.ceil(PATIENCE[0] + PATIENCE[1] * len(samples) / RATE)))
    with tempfile.TemporaryDirectory(prefix='.mouth-', dir=d) as t:
        wav, txt = os.path.join(t, 'line.wav'), os.path.join(t, 'line.txt')
        with wave.open(wav, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(np.array(samples, dtype='<i2').tobytes())
        if words is not None:
            with open(txt, 'w', encoding='utf-8') as fh: fh.write(words + '\n')
        try:                             # tsv: the shortest answer, for RETURNED
            r = subprocess.run(command + ['-q', '-f', 'tsv', '--extendedShapes', 'GHX']
                               + (['-r', 'phonetic'] if words is None else ['-d', txt]) + [wav],
                               stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8', errors='replace', timeout=limit)
        except subprocess.TimeoutExpired:
            raise NoRhubarb(f'no answer in {limit} s', True)
        except OSError as e:
            raise NoRhubarb(str(e), True)
    if r.returncode:
        said = [l for l in r.stderr.splitlines() if l.strip()]
        raise NoRhubarb(said[-1].strip()[:300] if said else f'exit {r.returncode}', r.returncode >= NOT_RUN or r.returncode in TIMED_OUT)
    marks = [(int(round(float(t) * 1000)), v) for t, v in re.findall(r'^(\d+\.\d+)\t([A-HX])\s*$', r.stdout, re.M)]
    if marks and (marks[0][0] or (limit is None and len(r.stdout) >= RETURNED)):
        raise NoRhubarb('the start of its answer is missing, as when a line is too long for the job runner', False)
    cues = [(a, b, v) for (a, v), (b, _) in zip(marks, marks[1:]) if v != 'X' and b > a]
    if not cues: raise NoRhubarb('it heard no speech', False)
    return cues


# ---- the scene ----

def way(shapes):
    """How a face's cues are made: by Rhubarb when its shapes have a mouth that the loudness never shows, else by loudness."""
    mouths = lambda letters: {json.dumps(shapes[c], sort_keys=True) for c in letters}
    return 'rhubarb' if mouths(styles.LETTERS) > mouths(BY_LOUDNESS) else 'loudness'


def faces(F):
    """{cid: (how many mouths its pinned models show, as a style's lipsync; its way())}, and the film's style's own two."""
    try:
        face = styles.load(None, F)['face']
        own = face['lipsync'], way(face['shapes']) if face.get('shapes') else 'rhubarb' if face['lipsync'] == 'visemes' else 'loudness'
        cast = models.cast_list(F) if os.path.isfile(models.cast_file(F)) else {}
        out = {}
        for pin in cast.values():
            path = models.version_file(F, pin['cid'], int(pin['version']))
            face = (models.load(path) if path else {}).get('face') or {}
            if face.get('mouth') == 'bone': out[pin['cid']] = 'open_close', 'loudness'
            elif face.get('shapes'):
                n = len({json.dumps(v, sort_keys=True) for v in face['shapes'].values()})
                out[pin['cid']] = next((m for m in ('open_close', 'shapes') if n <= styles.MOUTH_IMAGES[m][1]), 'visemes'), way(face['shapes'])
        return out, own
    except (styles.StyleError, models.ModelError) as e:
        raise Refused(1, str(e))


def track(F, G, d):
    """The dialogue track's JSON, still true of the files it was made from; Refused."""
    p, again = os.path.join(d, f'{G}-dialogue.json'), f'run tools/blender/dialogue.py --id {G} again'
    try:
        with open(p, encoding='utf-8') as fh: T = json.load(fh)
        wav = os.path.join(d, T['wav'])
        if not T['fps'] > 0 or not T['frames'] > 0: raise ValueError
        lines = [(l['id'], l['character'], l['spoken'], l['file'], l['sha1'], l['offset'], l['speech'][0], l['speech'][1]) for l in T['lines']]
    except FileNotFoundError:
        raise Refused(2, f'no dialogue track of {G} ({os.path.relpath(p, F)}): run tools/blender/dialogue.py --id {G} first')
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        raise Refused(2, f'{os.path.relpath(p, F)} is not a dialogue track: {again}')
    nobody = next((vid for vid, cid, *_ in lines if not cid), None)
    if nobody:
        raise Refused(1, f'{G}: {nobody} has no character in audio/lines.json: build the lines again (tools/voices/record.py), then {again}')
    if not os.path.isfile(wav):
        raise Refused(1, f'{G}: the track {T["wav"]} is missing: {again}')
    take = os.path.join(F, T.get('from') or '')
    if os.path.isfile(take) and filehash.sha1(take) != T.get('from_sha1'):
        raise Refused(1, f'{G}: {T["from"]} has changed since the dialogue track was made: {again}')
    for vid, _, _, file, sha1, *_ in lines + [(l['id'], 0, 0, l['plain'], l.get('plain_sha1')) for l in T['lines'] if l.get('plain')]:
        path = os.path.join(F, file)
        if not os.path.isfile(path):
            raise Refused(1, f'{G}: {vid}\'s line file {file} is missing: {again}')
        if filehash.sha1(path) != sha1:
            raise Refused(1, f'{G}: {vid}\'s line file {file} has changed since the dialogue track was made: {again}')
    return T, wav


def build(F, G, d, method=None, phonetic=False):
    """{cid: its cue file's data}; phonetic: Rhubarb's sound-by-sound mode on every line. Refused before anything is written."""
    T, wav = track(F, G, d)
    own, style = faces(F)
    ms = lambda s: int(round(s * 1000))
    end, sha1 = ms(T['frames'] / T['fps']), filehash.sha1(wav)
    out, gone = {}, None                 # gone: why Rhubarb cannot be asked any more
    given = rhubarb_setting(); wrong = given and not program(given)
    for l in T['lines']:
        cid = l['character']; mode, usual = own.get(cid, style)
        c = out.setdefault(cid, dict(mode=mode, lines=[], talk=[], warnings=[]))
        samples = decode(os.path.join(F, l.get('plain') or l['file']))
        pieces, silences = hear(samples)
        how = method or usual
        if not pieces:
            how = 'loudness'
            c['warnings'].append(f'{G} {l["id"]}: no voice in {l["file"]}, so the mouth stays at rest: listen to it, and record it again')
        if how == 'rhubarb':
            by_sound = phonetic or other_alphabet(l['spoken'])
            if wrong:                    # said once
                c['warnings'].append(f'{G} {l["id"]}: RHUBARB_BIN is {given}, which is no program here: looking for Rhubarb elsewhere')
                wrong = False
            try:
                if gone: raise NoRhubarb(gone, True)
                pieces = over(pieces, rhubarb(d, samples, None if by_sound else l['spoken']))
                if by_sound and not phonetic:
                    c['warnings'].append(f'{G} {l["id"]}: its words are not in the Latin alphabet: Rhubarb followed the sounds, not the words')
            except NoRhubarb as e:
                how = 'loudness'
                if not gone:
                    c['warnings'].append(f'{G} {l["id"]}: no Rhubarb ({e}): the mouth follows the loudness'
                                         + (' on every line from here' if e.gone else ''))
                gone = gone or (str(e) if e.gone else None)
        at = ms(l['offset']); s0, s1 = map(ms, l['speech'])
        a, b = heard(silences, (s0 - at, s1 - at), len(samples) * 1000 // RATE)
        before = [ms(x['sound'][1]) for x in c['lines']]; after = [ms(x['speech'][0]) for x in T['lines'] if x['character'] == cid]
        s0 = max([a + at, 0] + [t for t in before if t <= s0]); s1 = min([b + at, end] + [t for t in after if t >= s1])
        spoken = minus([(p + at, q + at, v) for p, q, v in pieces],
                       [(-10 ** 9, s0), (s1, 10 ** 9)] + [(p + at, q + at) for p, q in silences if q - p >= PAUSE])
        c['talk'] = over(c['talk'], tidy(spoken))          # a line that starts before the last one ends takes the mouth
        c['lines'].append(dict(id=l['id'], spoken=l['spoken'], sha1=l['sha1'], speech=l['speech'],
                               sound=[s0 / 1000, s1 / 1000], method=how))
    return {cid: dict(about=ABOUT, generation=G, character=cid, wav=T['wav'], wav_sha1=sha1, fps=T['fps'], frames=T['frames'],
                      duration=end / 1000, mode=c['mode'],
                      method=c['lines'][0]['method'] if len({l['method'] for l in c['lines']}) == 1 else 'mixed', lines=c['lines'],
                      cues=[dict(start=a / 1000, end=b / 1000, value=v) for a, b, v in joined(over([(0, end, 'X')], tidy(c['talk'])))],
                      warnings=c['warnings']) for cid, c in out.items()}


def text(data):
    """A cue file's JSON, one cue a line."""
    cues = ',\n  '.join(json.dumps(c) for c in data['cues'])
    return json.dumps(dict(data, cues=[]), indent=1, ensure_ascii=False).replace('\n "cues": []', f'\n "cues": [\n  {cues}\n ]') + '\n'


def write(d, G, made):
    """Each character's file, written whole; one of a character who no longer speaks removed. The paths by cid."""
    paths = {cid: os.path.join(d, f'{G}-mouth-{cid}.json') for cid in made}
    try:
        for cid, p in paths.items():
            with open(p + '.part', 'w', encoding='utf-8') as fh: fh.write(text(made[cid]))
        for p in paths.values(): os.replace(p + '.part', p)
        for p in glob.glob(os.path.join(glob.escape(d), f'{G}-mouth-*.json')):
            if p not in paths.values(): os.remove(p)
    except OSError as e:
        raise Refused(1, f'{G}: could not write the mouth cues in {d}: {e}')
    finally:
        for p in paths.values():
            if os.path.exists(p + '.part'): os.remove(p + '.part')
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(prog='lipsync.py', description='Mouth cues for a Blender scene, from its dialogue track.')
    ap.add_argument('--film'); ap.add_argument('--id', required=True)
    ap.add_argument('--method', choices=('rhubarb', 'loudness')); ap.add_argument('--json', action='store_true')
    ap.add_argument('--phonetic', action='store_true', help='for a language other than English: Rhubarb follows the sounds, not the words')
    a = ap.parse_args(argv)
    try:
        try:
            F = filmpath.film_dir(a.film, who='lipsync.py')
        except SystemExit as e:
            raise Refused(2, str(e.code))
        G = scene_id.scene_id_key(a.id)
        if not G:
            raise Refused(2, f'{a.id!r} is not a scene id (S3, S3b, S3.1)')
        d = out_dir(F, G)
        made = build(F, G, d, a.method, a.phonetic)
        paths = write(d, G, made)
    except Refused as e:
        print(f'lipsync.py: {e}', file=sys.stderr)
        return e.code
    for c in made.values():
        for w in c['warnings']: print(f'lipsync.py: WARN {w}', file=sys.stderr)
    if a.json:
        print(json.dumps(list(made.values()), indent=1, ensure_ascii=False))
    elif not made:
        print(f'no lines in {G}: no mouth cues')
    else:
        for cid, c in made.items():
            print(f'{G} {cid}: {len(c["cues"])} cues, {len(c["lines"])} line{"s" * (len(c["lines"]) != 1)}, by {c["method"]}'
                  f' ({c["mode"]}) → {os.path.relpath(paths[cid], F)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
