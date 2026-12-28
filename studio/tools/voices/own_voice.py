"""Hand in a person's own recording as a character's lines, in place of an AI voice: one line, or several in one recording,
found by their words. Runs on this Mac and calls no service: nothing is paid and nothing is sent anywhere.
    FILM=<film> .venv/bin/python tools/voices/own_voice.py <recording>                    every line of the characters who speak
                                                              with own recordings (pick.py C01 --own) that is heard in it
    FILM=<film> .venv/bin/python tools/voices/own_voice.py <recording> --lines V05 V07    these lines; each has to be in it
    FILM=<film> .venv/bin/python tools/voices/own_voice.py <recording> --character C01    only this character's lines
        [--no-clean]         leave the room's noise in
        [--said V05]         the person says that what a run before showed for this line does have the script's words, and was
                             only heard wrong: that stretch of the recording is filed, for the script's text of now
        [--whisper <json>]   words Whisper already wrote for this file (tools/stt), instead of running it
The recording is any file ffmpeg reads, by its path from here or from the film's folder (audio/own/V05-page-1.m4a): m4a, mp3, wav, ogg or opus (a chat's voice note). It is copied to audio/own/ and
that copy, like the file itself, is never changed. Whisper hears it once (the words are kept beside the copy).
A line is found when all its words are heard, in order, with no other word run on to them (a pause under RUN_ON). A line said
more than once is taken from the last time. Speech that goes on within GOES_ON after a line, when the line was named or a long
pause comes next, makes it a line said in other words: "under the mat, the red one". Two lines with the same words are found in the script's order, one that has no
recording yet first. Each found line is
cut in the pauses around it, its low rumble and steady noise taken down (CLEAN; only when there is some), and written to
audio/raw/<VID>-<name>-<n>.own.wav. Then record.py builds the lines: ends trimmed, as loud as the other characters' lines,
never sped up; and lines.json has their real length, which the previz lines, the dialogue track and the mouth cues follow.
The person was meant to speak the lines named, or, with none named, every line of theirs that has no recording yet: one of
these that was not filed is said, and the exit code is 1. So name the lines when only some were recorded.
The same words in another spelling are the same words: digits, contractions (I'm, I am), a number in Bulgarian, a cast name with one
letter off; an "um" right before a line is no part of it, and a "Thank you." that Whisper wrote over silence at the end is nobody's.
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
GOES_ON = 1000                   # ms: words after a line and a shorter pause may still be the sentence
ROOM = 1000                      # ms: no more than this is kept before a line's first word and after its last
ALIKE = 0.5                      # how much of a line has to be heard, anywhere, for it to be the line said in other words
FILLERS = {'um', 'umm', 'uhm', 'uh', 'uhh', 'erm', 'hm', 'hmm', 'ъ', 'ъъ', 'ъм'}
INVENTED = (('thank', 'you'), ('thank', 'you', 'for', 'watching'), ('thanks', 'for', 'watching'))     # what Whisper writes over silence
NOISY = 50                       # dB: noise further than this under the voice is left alone
CLEAN = 'highpass=f=70,afftdn=nr=10:nf={floor:.0f}'


def heard_tokens(W, eq):
    """[(which word of W, a folded word)] of the words heard."""
    return [(i, t) for i, w in enumerate(W) for t in film.canon(w['text'], eq)]


def find(W, pauses, lines, eq, script=(), meant=(), again=(), named=(), said=None):
    """Where each line is in the words heard. W: the words; pauses[i]: ms of silence between word i and i + 1; lines: [(id,
    text)], of two with the same words the one to find first before the other; script: every line's id in the script's order;
    meant: the lines the person was to speak now, so that anything said in such a line's place is taken for it, whatever the
    words; again: those that have a recording, for which that holds only between two lines that were found; named: those the
    person named; said: {id: (first word, last word)} of the lines the person has vouched for, which are found there. Returns ({id: (first word, last word)}, {id: the same, of a line said in other words}, [the words of
    neither, as (first, last)])."""
    toks = heard_tokens(W, eq); T = [t for _, t in toks]; want = {lid: film.canon(text, eq) for lid, text in lines}
    said = said or {}; found, other = dict(said), {}
    used = {w for i, j in said.values() for w in range(i, j + 1)}               # words of W that belong to a line
    pause = lambda i: pauses[i] if 0 <= i < len(W) - 1 else float('inf')        # after word i
    free = lambda i, j: not used & set(range(i, j + 1))
    heard_as = {w: [t for a, t in toks if a == w] for w in range(len(W))}; ours = {t for w in want.values() for t in w}
    filler = lambda w: bool(heard_as.get(w)) and all(t in FILLERS and t not in ours for t in heard_as[w])      # "Um," before a line, when no line has one
    def opens(i):
        """Where the go that word i begins has begun, with the fillers right before it."""
        while filler(i - 1) and pause(i - 1) < RUN_ON: i -= 1
        return i
    alone = lambda i, j: (pause(opens(i) - 1) >= RUN_ON or opens(i) - 1 in used) and (pause(j) >= RUN_ON or j + 1 in used)
    take = lambda place, lid, i, j: (place.__setitem__(lid, (i, j)), used.update(range(i, j + 1)))

    def goes(most):
        """The words that belong to no line, as goes: runs of them with no pause of most ms or longer inside."""
        out = []
        for i in range(len(W)):
            if i in used: continue
            if out and out[-1][1] == i - 1 and pause(i - 1) < most: out[-1] = (out[-1][0], i)
            else: out.append((i, i))
        return out

    # 1. word for word, the longest line first: "No." is not looked for inside "No, I won't."
    for words in sorted({tuple(w) for w in want.values() if w}, key=len, reverse=True):
        n = len(words); twins = [lid for lid, _ in lines if tuple(want[lid]) == words and lid not in said]; at = []
        for k in range(len(T) - n + 1):
            i, j = toks[k][0], toks[k + n - 1][0]
            if tuple(T[k:k + n]) == words and sum(i <= a <= j for a, _ in toks) == n and free(i, j) and (not at or i > at[-1][1]): at.append((i, j))
        for lid, (i, j) in zip(twins, at[-len(twins):] if twins else ()): take(found, lid, i, j)
    for lid in [l for l, (i, j) in found.items() if l not in said and not alone(i, j)]:
        i, j = found.pop(lid); used -= set(range(i, j + 1))                    # said with more words around it

    # 2. the lines not found, against the goes left: first the ones that are like one line and no other
    phrases = goes(RUN_ON); like = {}
    def likeness(lid, i, j):
        if (lid, i, j) not in like:
            heard = [t for w, t in toks if i <= w <= j]; ratio = lambda a, b: difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
            like[lid, i, j] = (ratio(want[lid], heard), ratio(' '.join(want[lid]), ' '.join(heard)))
        return like[lid, i, j]
    def windows(lid, k):
        """Go k, and with the goes after it as long as they may still be the one line."""
        for m in range(k, len(phrases)):
            i, j = phrases[k][0], phrases[m][1]
            if not free(i, j) or (m > k and j - i > 2 * len(want[lid]) + 6): return
            yield m, i, j
    def alike(fair):
        """The likest pair first, the last time when it was said twice; fair: not where a second line is as like."""
        pairs = sorted(((*likeness(lid, i, j), i, j, lid) for lid, _ in lines if lid not in found and lid not in other
                        for k in range(len(phrases)) for _, i, j in windows(lid, k) if likeness(lid, i, j)[0] >= ALIKE), reverse=True)
        unsure = set()
        for a, _, i, j, lid in pairs:
            if lid in other or lid in unsure or not free(i, j): continue
            if fair and any(b >= a and l != lid and l not in other and p <= j and q >= i for b, _, p, q, l in pairs): unsure.add(lid)
            else: take(other, lid, i, j)
    alike(True)

    # 3. then by place, in the script's order: the lines missing between two others, against what was said between those
    order = [l for l in script or [l for l, _ in lines] if l in want]
    gaps = {}
    for lid in order:
        if lid in found or lid in other: continue
        k = order.index(lid); at = {**found, **other}
        a = max((at[l][1] for l in order[:k] if l in at), default=-1); b = min((at[l][0] for l in order[k + 1:] if l in at), default=len(W))
        if a > b: a, b = -1, len(W)                          # not said in the script's order: anywhere
        if lid in meant or (lid in again and a >= 0 and b < len(W)): gaps.setdefault((a, b), []).append(lid)
    for (a, b), missing in gaps.items():
        here = [k for k, (i, j) in enumerate(phrases) if a < i and j < b and free(i, j)]
        sure = len(missing) <= len(here)                     # else some were left out, and which one is a guess
        done = {}
        def best(l, p):
            """The most of the missing lines from l on that the goes from p on can be, in order: (how many still to record, how
            many, how like they are, where)."""
            if l == len(missing) or p == len(here): return (0, 0, 0.0, ())
            if (l, p) not in done:
                lid = missing[l]; ways = [best(l + 1, p), best(l, p + 1)]
                for m, i, j in windows(lid, here[p]):
                    if j >= b: break
                    words, letters = likeness(lid, i, j)
                    if sure or words >= ALIKE or letters >= ALIKE:
                        n, c, s, where = best(l + 1, p + m - here[p] + 1)
                        ways.append((n + (lid in meant), c + 1, s + words + letters, ((lid, i, j), *where)))
                done[l, p] = max(ways, key=lambda w: w[:3])
            return done[l, p]
        for lid, i, j in best(0, 0)[3]: take(other, lid, i, j)
    alike(False)                                             # what is like a line, wherever it was said

    # 4. a line that was found, but went on after a short pause: that is another line than the script's
    for lid in [l for l in found if l not in said and (l in named or l in meant)]:
        i, j = found[lid]
        for a, b in goes(GOES_ON):
            if b < i and all(map(filler, range(a, b + 1))): continue
            heard = [t for w, t in toks if a <= w <= b]
            # said before the good one: a false start, or an earlier go at the line
            again_ = heard == want[lid][:len(heard)] or difflib.SequenceMatcher(None, want[lid], heard, autojunk=False).ratio() >= ALIKE
            after = a == j + 1 and pause(j) < GOES_ON and (lid in named or pause(b) >= max(GOES_ON, 2 * pause(j)))
            before = b == i - 1 and pause(b) < GOES_ON and lid in named and not again_
            if after or before:
                found.pop(lid, None); i, j = min(i, a), max(j, b); take(other, lid, i, j)
    return found, other, goes(float('inf'))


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


def invented(W, silences, texts, eq):
    """How many words at the end nobody said: Whisper ends a silence with "Thank you." now and then. Only when they lie in silence
    altogether, and no line has them; the same words with a voice under them stay."""
    def silent(w):
        a, b = 1000 * w['start'], 1000 * w['end']
        return sum(max(0, min(b, q) - max(a, p)) for p, q in silences) >= 0.9 * (b - a) if b > a else any(p <= a <= q for p, q in silences)
    lines = [' ' + ' '.join(film.canon(t, eq)) + ' ' for t in texts]
    for n in range(min(4, len(W) - 1), 0, -1):
        said = [t for w in W[-n:] for t in film.canon(w['text'], eq)]
        if tuple(said) in INVENTED and all(map(silent, W[-n:])) and not any(f' {" ".join(said)} ' in l for l in lines): return n
    return 0


def listen(x, W, texts=(), names=None, eq=None):
    """What was heard in a recording x, made ready for find(): (its words on their sound, the silence between each two of them as
    (from, to) in ms, how loud the voice is and the room, in dBFS); None when nobody speaks in it. W: what Whisper wrote. texts:
    the script's lines, all of them, and names (film.names_of): the same words in another spelling are put as the lines have
    them (film.as_written), and words nobody said are left out."""
    W = [w for w in W if w.get('type', 'word') == 'word']
    if not W or speech.empty(x): return None
    silences, loud, floor = silences_of(x, W); W = W[:len(W) - invented(W, silences, texts, eq)]
    W = on_sound(film.as_written(W, texts, names, eq), silences)
    return W, [between(silences, W, i) for i in range(len(W) - 1)], loud, floor


def keep_original(F, src):
    """The recording copied into audio/own/ as it came, never over another; its path there (the same bytes are kept once).
    No two share a name but for the ending, as each has its words in <name>.stt.json."""
    d = os.path.join(F, 'audio', 'own'); os.makedirs(d, exist_ok=True)
    if os.path.realpath(os.path.dirname(src)) == os.path.realpath(d): return os.path.join(d, os.path.basename(src))
    with open(src, 'rb') as fh: data = fh.read()
    same = lambda f, name: os.path.splitext(f)[0].lower() == name.lower()       # as a Mac's disk sees it
    stem, ext = os.path.splitext(os.path.basename(src))
    stem = re.sub(r'[^A-Za-z0-9._]+', '-', stem).strip('-.') or 'recording'; n = 1
    while True:
        name = stem + (f'-{n}' if n > 1 else '')
        there = [f for f in os.listdir(d) if same(f, name)]
        for f in there:
            with open(os.path.join(d, f), 'rb') as fh:
                if fh.read() == data: return os.path.join(d, f)
        if not there:
            with open(os.path.join(d, name + ext.lower()), 'xb') as fh: fh.write(data)
            return fh.name
        n += 1


def new_take(F, lid, name):
    """A free name for a line's take: audio/raw/<VID>-<name>-<n>.own.wav."""
    d = os.path.join(F, 'audio', 'raw'); os.makedirs(d, exist_ok=True); n = 1
    while glob.glob(os.path.join(glob.escape(d), f'{lid}-*-{n}.own.wav')): n += 1
    return os.path.join(d, f'{lid}-{re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "own"}-{n}.own.wav')


def shown_file(kept): return os.path.splitext(kept)[0] + '.shown.json'


def shown(kept):
    """What the runs before showed the person of this recording: {line id: {text (the script's then), heard, words (the first
    and the last)}}."""
    try:
        with open(shown_file(kept), encoding='utf-8') as fh: return json.load(fh)
    except (OSError, ValueError):
        return {}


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
    """Files what is found, shows what is not, and keeps what it showed: --said goes by that."""
    F = film.film_root(); src, opt = options(sys.argv[1:]); S = film.load_spec(F); eq = getattr(S, 'EQUIV', {})
    if not os.path.isfile(src): src = next(filter(os.path.isfile, [os.path.join(F, os.path.relpath(src))]), src)      # audio/own/…, as the film has it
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
    spoken = {l: film.language_of(S, who[l]) for l in pool if who[l] in opt.get('--character', [who[l]]) and (not asked or l in asked)}
    if len(set(spoken.values())) > 1: sys.exit(f'these lines are in {" and ".join(sorted(set(spoken.values())))}: hand them in one language at a time (--character, --lines)')
    language = next(iter(spoken.values()), 'en'); pool = [l for l in pool if film.language_of(S, who[l]) == language]
    wanted = [l for l in pool if (l in asked if asked else True) and who[l] in opt.get('--character', [who[l]])]
    meant = [l for l in wanted if asked or l not in have]
    pool.sort(key=lambda l: (l not in wanted, l in have))    # of two lines with the same words, the one to find first

    kept = keep_original(F, src); rel = os.path.relpath(kept, F); x = samples(kept)
    print(f'{os.path.basename(src)}: kept as it is in {rel}, {len(x) / speech.RATE:.1f} s')
    if not len(x): sys.exit('there is no sound in it')
    if '--whisper' in opt:
        with open(opt['--whisper'][0], encoding='utf-8') as fh: W = json.load(fh)
        with open(os.path.splitext(kept)[0] + '.stt.json', 'w', encoding='utf-8') as fh: json.dump(dict(language=language, words=W), fh, indent=1, ensure_ascii=False)
    else:
        if language != 'en': print(f'Whisper listens in "{language}" (the first time, it downloads a model of about 1.6 GB)', flush=True)
        W = film.words_of(kept, language=language)
    heard = listen(x, W, text.values(), film.names_of(F), eq)
    if not heard: sys.exit('no speech was heard in it: listen to it, and record it again')
    W, gaps, loud, floor = heard
    words = lambda i, j: ' '.join(w['text'] for w in W[i:j + 1])
    seen, said = shown(kept), {}
    for lid in wanted:           # what was shown for it, and nothing else that may be found now; once vouched for, it stays so
        s = seen.get(lid) or {}
        if (lid in opt.get('--said', []) or s.get('said')) and s.get('text') == text[lid] and words(*s['words']) == s['heard']: said[lid] = tuple(s['words'])
    found, other, left = find(W, [b - a for a, b in gaps], [(l, text[l]) for l in pool], eq, list(text), meant, set(wanted) - set(meant), asked, said)
    for lid in opt.get('--said', []):
        if lid not in found: other.pop(lid, None); print(f'{lid}: nothing was shown for it yet in this recording, or the script has changed: run this without --said first')
    dirty = '--no-clean' not in opt and bool(loud - floor < NOISY)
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
        note = dict(words=heard, recording=rel, cut_from=round(a, 3), cut_to=round(b, 3), clean=dirty, **(dict(said=text[lid]) if lid in said else {}))
        with open(os.path.splitext(dst)[0] + '.stt.json', 'w', encoding='utf-8') as fh: json.dump(note, fh, indent=1, ensure_ascii=False)
        os.replace(part, dst)
        filed.append(lid); print(f'{lid} {name(who[lid])}: found, {span(i, j)}: "{words(i, j)}"')
    for lid, (i, j) in [(l, p) for l, p in other.items() if l in wanted]:
        near = max(difflib.SequenceMatcher(None, *map(f, (text[lid], words(i, j)))).ratio() for f in (lambda t: film.canon(t, eq), lambda t: ' '.join(film.canon(t, eq))))
        seen[lid] = dict(text=text[lid], heard=words(i, j), words=[i, j])
        print(f'{lid} {name(who[lid])}: OTHER WORDS, not used ({span(i, j)})\n    script:    "{text[lid]}"\n    recording: "{words(i, j)}"\n'
              + ('' if near >= ALIKE else '    only its place tells that this may be the line; if it was just talk, the line is still to record\n') +
              '    keep the recording: change the line in voices/spec.py and script.md to its words, then run this again\n'
              '    keep the script: record the line again and hand that in\n'
              f'    it does say the script\'s words, and was only heard wrong: run this again with --said {lid}')
    for lid in filed:
        if lid in said: seen[lid]['said'] = True
        else: seen.pop(lid, None)
    if seen or os.path.exists(shown_file(kept)):
        with open(shown_file(kept), 'w', encoding='utf-8') as fh: json.dump(seen, fh, indent=1, ensure_ascii=False)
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
