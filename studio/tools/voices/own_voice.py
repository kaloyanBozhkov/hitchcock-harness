"""Hand in a person's own recording as a character's lines, in place of an AI voice: one line, or several in one recording,
found by their words. Runs on this Mac and calls no service: nothing is paid and nothing is sent anywhere.
    FILM=<film> .venv/bin/python tools/voices/own_voice.py <recording>                    every line of the characters who speak
                                                              with own recordings (pick.py C01 --own) that is heard in it
    FILM=<film> .venv/bin/python tools/voices/own_voice.py <recording> --lines V05 V07    these lines; each has to be in it
    FILM=<film> .venv/bin/python tools/voices/own_voice.py <recording> --character C01    only this character's lines
        [--no-clean]         leave the room's noise in
        [--said V05]         the person says that the recording does have the script's words and was only heard wrong
        [--whisper <json>]   words Whisper already wrote for this file (tools/stt), instead of running it
The recording is any file ffmpeg reads: m4a, mp3, wav, ogg or opus (a chat's voice note). It is copied to audio/own/ and
that copy, like the file itself, is never changed. Whisper hears it once (the words are kept beside the copy).
A line is found when all its words are heard, in order, with no other word run on to them (a pause under RUN_ON). A line said
more than once is taken from the last time. Two lines with the same words are found in the script's order, one that has no
recording yet first. Each found line is
cut in the pauses around it, its low rumble and steady noise taken down (CLEAN; only when there is some), and written to
audio/raw/<VID>-<name>-<n>.own.wav. Then record.py builds the lines: ends trimmed, as loud as the other characters' lines,
never sped up; and lines.json has their real length, which the previz lines, the dialogue track and the mouth cues follow.
The person was meant to speak the lines named, or, with none named, every line of theirs that has no recording yet: one of
these that was not filed is said, and the exit code is 1. So name the lines when only some were recorded.
A line whose words differ is not used: both versions are printed, and the person chooses between changing the script (this
tool never does) and recording the line again. Exit codes: 0 every line the person was meant to speak is
filed, 1 one is not, or nothing was."""
import difflib, glob, json, os, re, shutil, subprocess, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import film, speech
from measure import samples

RUN_ON = 350                     # ms: words with a shorter pause between them were said in one go
ROOM = 1000                      # ms: no more than this is kept before a line's first word and after its last
ALIKE = 0.5                      # how much of a line has to be heard, anywhere, for it to be the line said in other words
NOISY = 50                       # dB: noise further than this under the voice is left alone
CLEAN = 'highpass=f=70,afftdn=nr=10:nf={floor:.0f}'


def heard_tokens(W, eq):
    """[(which word of W, a folded word)] of the words heard."""
    return [(i, t) for i, w in enumerate(W) for t in film.canon(w['text'], eq)]


def find(W, pauses, lines, eq, script=(), meant=(), again=()):
    """Where each line is in the words heard. W: the words; pauses[i]: ms of silence between word i and i + 1; lines: [(id,
    text)], of two with the same words the one to find first before the other; script: every line's id in the script's order;
    meant: the lines the person was to speak now, so that anything said in such a line's place is taken for it, whatever the
    words; again: those that have a recording, for which that holds only between two lines that were found. Returns ({id:
    (first word, last word)}, {id: the same, of a line said in other words}, [the words of neither, as (first, last)])."""
    toks = heard_tokens(W, eq); T = [t for _, t in toks]; want = {lid: film.canon(text, eq) for lid, text in lines}
    used = set()                 # words of W that belong to a line
    near = lambda i: i >= 0 and i + 1 < len(W) and pauses[i] < RUN_ON
    free = lambda i, j: not used & set(range(i, j + 1))
    alone = lambda i, j: not (near(i - 1) and i - 1 not in used) and not (near(j) and j + 1 not in used)

    def places(words):
        n = len(words)
        at = [(toks[k][0], toks[k + n - 1][0]) for k in range(len(T) - n + 1) if n and T[k:k + n] == words]
        return [(i, j) for i, j in at if sum(a in range(i, j + 1) for a, _ in toks) == n and free(i, j)]

    def spread(i, j):
        """The words i to j with every free word that runs on to them."""
        while near(i - 1) and i - 1 not in used: i -= 1
        while near(j) and j + 1 not in used: j += 1
        return i, j

    found, other = {}, {}
    longest = sorted({tuple(w) for w in want.values()}, key=len, reverse=True)
    for words in longest:        # the longest first: "No." is not looked for inside "No, I won't."
        twins = [lid for lid, _ in lines if tuple(want[lid]) == words]; at = []
        for p in places(list(words)):
            if not at or p[0] > at[-1][1]: at.append(p)
        for lid, (i, j) in zip(twins, at[-len(twins):]):
            found[lid] = (i, j); used |= set(range(i, j + 1))
    for lid in [l for l, (i, j) in found.items() if not alone(i, j)]:
        used -= set(range(found[lid][0], found[lid][1] + 1)); del found[lid]        # said with more words around it
    # what is left, as goes (the words between two pauses), against the lines not found: the likest pair first. With few or no
    # words in common, a go is still the line when it was said where the line belongs, between the lines around it
    phrases = [spread(i, i) for i in range(len(W)) if i not in used and not (near(i - 1) and i - 1 not in used)]
    order = script or [l for l, _ in lines]
    def around(lid):
        k = order.index(lid)
        a = max((found[l][1] for l in order[:k] if l in found), default=-1); b = min((found[l][0] for l in order[k + 1:] if l in found), default=len(W))
        return (a, b) if a < b else (-1, len(W))             # not said in the script's order: anywhere
    pairs = []
    for lid, _ in lines:
        if lid in found: continue
        a, b = around(lid)
        for k in range(len(phrases)):
            for m in range(k, len(phrases)):
                (i, _), (_, j) = phrases[k], phrases[m]
                if not free(i, j) or (m > k and j - i > 2 * len(want[lid]) + 6): break
                said = [t for w, t in toks if i <= w <= j]
                alike = difflib.SequenceMatcher(None, want[lid], said, autojunk=False).ratio()
                letters = difflib.SequenceMatcher(None, ' '.join(want[lid]), ' '.join(said), autojunk=False).ratio()
                here = a < i and j < b and (lid in meant or (lid in again and a >= 0 and b < len(W)))
                if alike >= ALIKE or here: pairs.append((alike, letters, i, j, lid))
    for _, _, i, j, lid in sorted(pairs, reverse=True):      # as good twice: the last time
        if lid not in other and free(i, j): other[lid] = (i, j); used |= set(range(i, j + 1))
    left = []
    for i in range(len(W)):
        if i in used: continue
        if left and left[-1][1] == i - 1 and i - 1 not in used: left[-1] = (left[-1][0], i)
        else: left.append((i, i))
    return found, other, left


def silences_of(x, W):
    """(the recording's silences as spans in ms, how loud its voice is and its background, in dBFS). The voice is measured on
    the words only: a recording can be mostly silence."""
    e = speech.level(x); said = np.zeros(len(e), bool)
    for w in W: said[int(1000 * w['start'] / speech.HOP):int(1000 * w['end'] / speech.HOP) + 1] = True
    loud = np.percentile(e[said] if said.any() else e, 95)
    return speech.silences(e - loud), loud - speech.FULL, float(np.percentile(e, 3)) - speech.FULL


def on_sound(W, silences):
    """The words with the silence at either end of them left out: Whisper stretches a word over the silence next to it (the
    first one back to 0 s), and a pause would be seen after a word that was before it. One with no sound in it stays."""
    out = []
    for w in W:
        a, b = 1000 * w['start'], 1000 * w['end']
        s = next((min(q, b) for p, q in silences if p <= a < q), a); e = next((max(p, a) for p, q in silences if p < b <= q), b)
        out.append(dict(w, start=s / 1000, end=e / 1000) if s < e else w)
    return out


def between(silences, W, i):
    """The longest silence between word i and the next, looked for from the middle of one to the middle of the other, as
    Whisper's word times are a little off: (from, to) in ms; no length where they run on."""
    mid = lambda w: 500 * (w['start'] + w['end'])
    a, b = mid(W[i]), mid(W[i + 1]); edge = 500 * (W[i]['end'] + W[i + 1]['start'])
    return max(((max(p, a), min(q, b)) for p, q in silences if q > a and p < b), key=lambda s: s[1] - s[0], default=(edge, edge))


def keep_original(F, src):
    """The recording copied into audio/own/ as it came, never over another; its path there (the same bytes are kept once).
    No two share a name but for the ending, as each has its words in <name>.stt.json."""
    d = os.path.join(F, 'audio', 'own'); os.makedirs(d, exist_ok=True)
    if os.path.realpath(os.path.dirname(src)) == os.path.realpath(d): return os.path.join(d, os.path.basename(src))
    with open(src, 'rb') as fh: data = fh.read()
    stem, ext = os.path.splitext(os.path.basename(src))
    stem = re.sub(r'[^A-Za-z0-9._]+', '-', stem).strip('-.') or 'recording'; n = 1
    while True:
        name = stem + (f'-{n}' if n > 1 else '')
        there = [f for f in os.listdir(d) if os.path.splitext(f)[0] == name]
        for f in there:
            with open(os.path.join(d, f), 'rb') as fh:
                if fh.read() == data: return os.path.join(d, f)
        if not there: return shutil.copyfile(src, os.path.join(d, name + ext.lower()))
        n += 1


def new_take(F, lid, name):
    """A free name for a line's take: audio/raw/<VID>-<name>-<n>.own.wav."""
    d = os.path.join(F, 'audio', 'raw'); os.makedirs(d, exist_ok=True); n = 1
    while glob.glob(os.path.join(glob.escape(d), f'{lid}-*-{n}.own.wav')): n += 1
    return os.path.join(d, f'{lid}-{re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "own"}-{n}.own.wav')


def options(a):
    """The command line: (the recording, {option: its values})."""
    got, files, key = {}, [], None
    for x in a:
        if x in ('--no-clean',): got[x] = []; key = None
        elif x in ('--lines', '--character', '--said', '--whisper'): key = x; got[key] = []
        elif x.startswith('--'): sys.exit(f'own_voice.py has no {x} (see --help)')
        elif key: got[key].append(x); key = key if key in ('--lines', '--said') else None
        else: files.append(x)
    if len(files) != 1: sys.exit('name one recording, before the options: own_voice.py <recording> [--lines V05 …]')
    for k, v in got.items():
        if k != '--no-clean' and not v: sys.exit(f'{k} needs a value')
    return os.path.abspath(os.path.expanduser(files[0])), got


def main():
    F = film.film_root(); src, opt = options(sys.argv[1:]); S = film.load_spec(F); eq = getattr(S, 'EQUIV', {})
    if not os.path.isfile(src): sys.exit(f'no such recording: {src}')
    cp = os.path.join(F, 'voices', 'cast.json')
    cast = json.load(open(cp, encoding='utf-8')) if os.path.exists(cp) else {}
    name = lambda cid: (cast.get(cid) or {}).get('name') or cid
    text = {lid: ' '.join(film.clean(p[0]) for p in film.parts_of(tags, parts, 0)) for lid, _, tags, parts in S.LINES}
    who = {lid: cid for lid, cid, _, _ in S.LINES}
    asked = [*opt.get('--lines', []), *opt.get('--said', [])]
    unknown = sorted(set(asked) - set(text)) + sorted(set(opt.get('--character', [])) - set(who.values()))
    if unknown: sys.exit(f'voices/spec.py has no line or character {", ".join(unknown)}')
    not_own = sorted({c for c in [*(who[l] for l in asked), *opt.get('--character', [])] if not film.own(cast.get(c))})
    if not_own: sys.exit(f'{" and ".join(f"{c} {name(c)}" for c in not_own)}: not marked as speaking with own recordings. When the user wants that: '
                         f'pick.py {not_own[0]} --own --note \'<the user\'s words, the date>\'')
    if not any(film.own(cast.get(c)) for c in who.values()):
        sys.exit('nobody in this film is marked as speaking with own recordings: pick.py <CID> --own --note \'<the user\'s words, the date>\'')
    have = {l['id'] for l in film.load_lines(F) if l.get('own') and l['id'] in text       # recorded, with the words of now
            and film.canon(l.get('text', '').replace('(beat)', ' '), eq) == film.canon(text[l['id']], eq)}
    pool = [l for l in text if film.own(cast.get(who[l]))]   # all are looked for, so that no line takes another's words
    wanted = [l for l in pool if (l in asked if asked else True) and who[l] in opt.get('--character', [who[l]])]
    meant = [l for l in wanted if asked or l not in have]
    pool.sort(key=lambda l: (l not in wanted, l in have))    # of two lines with the same words, the one to find first

    kept = keep_original(F, src); rel = os.path.relpath(kept, F); x = samples(kept)
    print(f'{os.path.basename(src)}: kept as it is in {rel}, {len(x) / speech.RATE:.1f} s')
    if not len(x): sys.exit('there is no sound in it')
    if '--whisper' in opt:
        with open(opt['--whisper'][0], encoding='utf-8') as fh: W = json.load(fh)
        with open(os.path.splitext(kept)[0] + '.stt.json', 'w', encoding='utf-8') as fh: json.dump(W, fh, indent=1, ensure_ascii=False)
    else: W = film.words_of(kept)
    W = [w for w in W if w.get('type', 'word') == 'word']
    if not W or speech.empty(x): sys.exit('no speech was heard in it: listen to it, and record it again')
    silences, loud, floor = silences_of(x, W); W = on_sound(W, silences)
    gaps = [between(silences, W, i) for i in range(len(W) - 1)]
    found, other, left = find(W, [b - a for a, b in gaps], [(l, text[l]) for l in pool], eq, list(text), meant, set(wanted) - set(meant))
    for lid in opt.get('--said', []):
        if lid in other: found[lid] = other.pop(lid)
        elif lid not in found: print(f'{lid}: nothing like it was heard, so --said has nothing to stand on')
    dirty = '--no-clean' not in opt and bool(loud - floor < NOISY)
    words = lambda i, j: ' '.join(w['text'] for w in W[i:j + 1])
    span = lambda i, j: f'{W[i]["start"]:.1f} to {W[j]["end"]:.1f} s'
    filed = []
    for lid in sorted(set(found) & set(wanted), key=lambda l: found[l]):
        i, j = found[lid]
        a = max(sum(gaps[i - 1]) / 2 if i else 0, 1000 * W[i]['start'] - ROOM, 0) / 1000
        b = min(sum(gaps[j]) / 2 if j + 1 < len(W) else len(x) / speech.RATE * 1000, 1000 * W[j]['end'] + ROOM) / 1000
        dst = new_take(F, lid, name(who[lid])); part = os.path.join(os.path.dirname(dst), '.cut.wav')   # whole before it has its name
        # the whole recording goes through the clean-up before the cut, so that it has heard the noise when the line begins
        film.ff('-i', kept, '-vn', '-af', (CLEAN.format(floor=min(max(floor, -80), -20)) + ',' if dirty else '') + f'atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS',
                '-ac', '1', '-ar', '44100', '-c:a', 'pcm_s16le', part)
        heard = [dict(w, start=round(max(0.0, w['start'] - a), 3), end=round(w['end'] - a, 3)) for w in W[i:j + 1]]
        note = dict(words=heard, recording=rel, cut_from=round(a, 3), cut_to=round(b, 3), clean=dirty, **(dict(said=text[lid]) if lid in opt.get('--said', []) else {}))
        with open(os.path.splitext(dst)[0] + '.stt.json', 'w', encoding='utf-8') as fh: json.dump(note, fh, indent=1, ensure_ascii=False)
        os.replace(part, dst)
        filed.append(lid); print(f'{lid} {name(who[lid])}: found, {span(i, j)}: "{words(i, j)}"')
    for lid, (i, j) in [(l, p) for l, p in other.items() if l in wanted]:
        print(f'{lid} {name(who[lid])}: OTHER WORDS, not used ({span(i, j)})\n    script:    "{text[lid]}"\n    recording: "{words(i, j)}"\n'
              '    keep the recording: change the line in voices/spec.py and script.md to its words, then run this again\n'
              '    keep the script: record the line again and hand that in\n'
              f'    it does say the script\'s words, and was only heard wrong: run this again with --said {lid}')
    absent = [l for l in meant if l not in found and l not in other]
    if absent:
        print('NOT HEARD in it, and still to record:')
        for l in absent: print(f'  {l} {name(who[l])}: "{text[l]}"')
        if not asked: print('  (when only some lines were recorded, name them: --lines V05 …)')
    more = [l for l in text if l in found and l not in wanted]
    if more: print('also in it, not asked for:', ' '.join(more))
    if left: print('also heard, and left out:', '; '.join(f'{span(i, j)} "{words(i, j)}"' for i, j in left))
    if filed: print('its noise was taken down a little (--no-clean leaves it in)' if dirty else 'its noise was left in' if '--no-clean' in opt else 'no clean-up needed')
    code = 0
    if filed:
        sys.stdout.flush()
        code = subprocess.run([sys.executable, os.path.join(HERE, 'record.py'), '--redo', *filed], env=dict(os.environ, FILM=F)).returncode
        if code: print(f'the takes are in audio/raw/, but record.py stopped: when that is put right, run record.py --redo {" ".join(filed)}')
    sys.exit(1 if code or set(other) & set(wanted) or not filed or absent else 0)


if __name__ == '__main__': main()
