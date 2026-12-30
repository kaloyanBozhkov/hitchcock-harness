"""Shared plumbing for the voice scripts in tools/voices/.
- film_root(): the film folder, from --film PATH or the FILM environment variable
- load_spec(): the film's own tables in <film>/voices/spec.py (copy spec_template.py there)
- lines.json read/write, lock_lines() for a run that does both, a snapshot before a run changes it, and keep_previous() for a file about to be replaced
- canon(): transcript folding so "23" matches "twenty-three" and "I'm" matches "I am"; as_written(): a recording's numbers,
  years and ranges as the script has them, in digits or in words; says(): whether a transcript is a line; whole_words(): where words stand in what was heard
- stt_words(), stt_text(), words_of(): word times from Whisper on this Mac (tools/lib/stt.py); words_of() caches them in
  a <file>.stt.json beside the file; words_for(): cached in audio/caption-words.json under "LID:seconds"
- the lines' input: parts_of() (a line's parts at its (beat)s), clean() (a part's words without [directions]),
  raw_take() (the newest raw take of a part in audio/raw/), todo() (the parts still to speak), shared by record.py and
  fal_tts.py
- a person's own recordings (own_voice.py): own() says whether a character speaks with them, own_take() finds a line's,
  take_note() reads what is written beside one; on_blender() says whether the film can have them at all
- a voice on fal.ai: fal_id() makes "fal:<endpoint>#<voice>", the voice id a fal pick records; fal_voice() reads it
  back; fal_label() is the endpoint's name in tools/fal/endpoints.json
- small ffmpeg helpers (trim to speech edges, silence, concat, atempo, dur)"""
import importlib.util, json, os, re, shutil, subprocess, sys, time, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib'))
import stt as _stt                                   # tools/lib/stt.py: Whisper through uv
FFMPEG = os.environ.get('HARNESS_FFMPEG') or 'ffmpeg'
FFPROBE = os.environ.get('HARNESS_FFPROBE') or 'ffprobe'
FAL_DIR = os.path.join(os.path.dirname(HERE), 'fal')
OWN = 'own'                                          # the voice_type of a character who speaks with a person's recordings
OWN_TAKE = re.compile(r'\.own\.wav$', re.I)
OWN_NOTHING = 'speaks with own recordings: no voice is made for them, nothing is paid and nothing is sent anywhere'
FAL_ID = re.compile(r'^fal:([a-z0-9][a-z0-9._-]*(?:/[a-z0-9._-]+)+)#(.+)$')


def film_root(argv=None):
    argv = sys.argv if argv is None else argv
    if '-h' in argv or '--help' in argv:
        print(getattr(sys.modules.get('__main__'), '__doc__', None) or 'FILM=<film folder> .venv/bin/python <script>')
        sys.exit(0)
    path = None
    if '--film' in argv:
        i = argv.index('--film'); path = argv[i + 1]; del argv[i:i + 2]
    path = path or os.environ.get('FILM')
    if not path:
        sys.exit('Point at the film folder: FILM=<film folder> .venv/bin/python tools/voices/<script> ...  or  --film <film folder>')
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.isdir(path):
        sys.exit(f'not a folder: {path}')
    os.environ['FILM'] = path
    return path


def load_spec(F, required=True):
    p = os.path.join(F, 'voices', 'spec.py')
    if not os.path.exists(p):
        if required:
            sys.exit(f'missing {p}: copy {os.path.join(HERE, "spec_template.py")} there and fill it from story.md')
        return None
    s = importlib.util.spec_from_file_location('film_voice_spec', p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


def path_of(F, rel):
    """A file path from lines.json: relative to the film root, or to audio/."""
    if os.path.isabs(rel): return rel
    p = os.path.join(F, rel)
    return p if os.path.exists(p) else os.path.join(F, 'audio', rel)


def lines_file(F): return os.path.join(F, 'audio', 'lines.json')


def own(row):
    """Whether a character's row in voices/cast.json says that a person's own recordings are its voice (pick.py --own)."""
    return (row or {}).get('voice_type') == OWN


def harness_dir():
    """The app's own folder, outside every film: $HARNESS_DIR, else HARNESS_DIR in its .env.local, else harness/ in the app."""
    if FAL_DIR not in sys.path: sys.path.insert(0, FAL_DIR)
    import fallib                                   # here, not at the top: most voice scripts never need it
    app = os.environ.get('HARNESS_APP') or os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    return os.path.join(app, os.environ.get('HARNESS_DIR') or fallib.setting('HARNESS_DIR') or 'harness')


def on_blender(F):
    """Whether the film, or a scene of it, is made in Blender: only there can a person speak a character themselves."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'blender'))
    import film_video                               # here, not at the top: most voice scripts never need it
    found = film_video.read_film(F); video = film_video.brief_video(found[1])[0] if found else None
    return bool(video) and any(r['backend'] == 'blender' for r in (video, *video['scenes'].values()))


def fal_id(endpoint, voice): return f'fal:{endpoint}#{voice}'


def fal_voice(vid):
    """(endpoint, voice) of a fal voice id "fal:<endpoint>#<voice>"; None for any other id."""
    m = FAL_ID.match(vid or '')
    return (m.group(1), m.group(2)) if m else None


def fal_label(endpoint):
    """The endpoint's label in the fal catalogue ("ElevenLabs v4"); the id itself when it is not there."""
    if FAL_DIR not in sys.path:
        sys.path.insert(0, FAL_DIR)
    import fallib                                   # here, not at the top: most voice scripts never need it
    try:
        return fallib.catalogue()['endpoints'][endpoint]['label']
    except (fallib.FalError, KeyError):
        return endpoint


def parts_of(tags, parts, beat):
    """A line's parts as (text, tags, silence before it): a plain part takes the line's tags, and beat s after the first."""
    return [p if isinstance(p, tuple) else (p, tags, beat if k else 0) for k, p in enumerate(parts)]


def clean(s):
    """The script text of a part: inline [directions] removed (CAPS for stress are kept)."""
    return re.sub(r'\s+', ' ', re.sub(r'\[[^\]]*\]', ' ', s)).strip()


def raw_take(F, lid, k, nparts):
    """The newest raw take of part k (1-based) of a line: audio/raw/<VID>-<anything>-<k>.<ext>; a one-part line takes
    any audio/raw/<VID>-* file. Never a person's own recording: that is own_take()'s."""
    d = os.path.join(F, 'audio', 'raw')
    if not os.path.isdir(d): return None
    pat = re.compile(re.escape(lid) + r'-(?:.*-)?' + str(k) + r'\.(mp3|wav|m4a|flac)$', re.I)
    anyp = re.compile(re.escape(lid) + r'-.*\.(mp3|wav|m4a|flac)$', re.I)
    fs = [f for f in os.listdir(d) if (pat.match(f) or (nparts == 1 and anyp.match(f))) and '.stt.' not in f and not OWN_TAKE.search(f)]
    fs = [os.path.join(d, f) for f in fs]
    return max(fs, key=os.path.getmtime) if fs else None


def own_take(F, lid):
    """The newest take of a line that own_voice.py cut from a person's recording: audio/raw/<VID>-<name>-<n>.own.wav, the
    whole line with its own pauses."""
    d = os.path.join(F, 'audio', 'raw')
    fs = [os.path.join(d, f) for f in (os.listdir(d) if os.path.isdir(d) else []) if f.startswith(lid + '-') and OWN_TAKE.search(f)]
    return max(fs, key=lambda p: (os.path.getmtime(p), len(p), p)) if fs else None


def take_note(path):
    """What own_voice.py wrote beside a take (<take>.stt.json): its words, and where they come from (recording, cut_from,
    cut_to, clean, said). Nothing for a take that lost it."""
    try:
        with open(os.path.splitext(path)[0] + '.stt.json', encoding='utf-8') as fh: return json.load(fh)
    except (OSError, ValueError):
        return dict(words=[])


def todo(F, LINES, beat):
    """The parts still to speak in an AI voice, as record.py --todo lists them: each part with no raw take, of every line
    not built yet (no line file) whose character has no own recordings: [{vid, cid, part (1-based), nparts, text (with its
    [directions]), tags}], in the script's order."""
    cp = os.path.join(F, 'voices', 'cast.json')
    cast = {}
    if os.path.exists(cp):
        with open(cp, encoding='utf-8') as fh: cast = json.load(fh)
    built = {l['id'] for l in load_lines(F) if os.path.exists(path_of(F, l['file']))}
    out = []
    for lid, cid, tags, parts in LINES:
        if lid in built or own(cast.get(cid)): continue
        P = parts_of(tags, parts, beat)
        out += [dict(vid=lid, cid=cid, part=k + 1, nparts=len(P), text=P[k][0], tags=P[k][1])
                for k in range(len(P)) if not raw_take(F, lid, k + 1, len(P))]
    return out


def load_lines(F):
    p = lines_file(F)
    if not os.path.exists(p): return []
    with open(p, encoding='utf-8') as fh: return json.load(fh)


def save_lines(F, L):
    os.makedirs(os.path.join(F, 'audio'), exist_ok=True)
    p = lines_file(F)                               # whole or not at all: others read it without the lock
    with open(p + '.tmp', 'w', encoding='utf-8') as fh: json.dump(L, fh, indent=1, ensure_ascii=False)
    os.replace(p + '.tmp', p)


def lock_lines(F, wait=True):
    """audio/lines.json for this run alone, from before it is read until the run ends (keep what this returns): two runs that
    read it at once would each write back without the other's lines. Waits for the one that has it, or without wait gives None. The lock is on the audio
    folder itself, so no file is left behind, and the system lets go of it when a run ends, however it ends. One that was started
    with the lock (HARNESS_LINES_LOCK, its number) has it already."""
    import fcntl
    if os.environ.get('HARNESS_LINES_LOCK'): return int(os.environ['HARNESS_LINES_LOCK'])
    os.makedirs(os.path.join(F, 'audio'), exist_ok=True); lock = os.open(os.path.join(F, 'audio'), os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        if not wait: os.close(lock); return None
        print('audio/lines.json is being written by another run: waiting for it', file=sys.stderr, flush=True); fcntl.flock(lock, fcntl.LOCK_EX)
    return lock


def snapshot_lines(F, label):
    """Copy lines.json to audio/history/lines-<label>.json before a run changes it (every version stays readable)."""
    p = lines_file(F)
    if not os.path.exists(p): return None
    d = os.path.join(F, 'audio', 'history'); os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, f'lines-{label}-{time.strftime("%Y%m%d-%H%M%S")}.json'); shutil.copy(p, dst)
    return os.path.relpath(dst, F)


def keep_previous(F, path, tag='t'):
    """Copy a recording that is about to be replaced to audio/takes/<stem>-<tag>N<ext>; returns the film-relative path."""
    if not os.path.exists(path): return None
    d = os.path.join(F, 'audio', 'takes'); os.makedirs(d, exist_ok=True)
    stem, ext = os.path.splitext(os.path.basename(path)); n = 1
    while os.path.exists(os.path.join(d, f'{stem}-{tag}{n}{ext}')): n += 1
    dst = os.path.join(d, f'{stem}-{tag}{n}{ext}'); shutil.copy(path, dst)
    return os.path.relpath(dst, F)


# spellings and numbers the transcriber may choose for the same spoken words; a film adds its own numbers in
# spec.EQUIV ('100': 'a hundred'), one word a key; 0 to 99, years, ranges and % are known (number(), as_written())
EQUIV = {'summarize': 'summarise', 'summarized': 'summarised', 'neighbor': 'neighbour', 'honor': 'honour', 'ok': 'okay'}
# a Bulgarian number's short form is the long one: двайсет, единайсет
EQUIV.update({'двайсет': 'двадесет', 'трийсет': 'тридесет', 'четирийсет': 'четиридесет', 'шейсет': 'шестдесет'},
             **{f'{n}найсет': f'{n}надесет' for n in 'еди два три четири пет шест седем осем девет'.split()})
CONTRACTED = {"can't": 'can not', 'cannot': 'can not', "won't": 'will not', "shan't": 'shall not', "i'm": 'i am'}      # not let's: "let us go" can ask to be let go
IS = {"it's", "he's", "she's", "that's", "there's", "here's", "what's", "who's", "where's", "how's", "when's", "why's"}      # no name's: Agnes's


def whole(t):
    """A contraction as the words it stands for ("don't": "do not"); anything else as it is, and so are words of their own (gonna,
    ain't). "It's" is "it is", "I'd" is "I would": said for "it has", "I had", they are asked about."""
    if t in CONTRACTED: return CONTRACTED[t]
    if t in IS: return t[:-2] + ' is'
    m = re.fullmatch(r"(\w+)(n't|'re|'ve|'ll)", t)
    if m and t != "ain't": return f'{m[1]} ' + {"n't": 'not', "'re": 'are', "'ve": 'have', "'ll": 'will'}[m[2]]
    return re.sub(r"^(i|you|he|she|it|we|they)'d$", r'\1 would', t)


ONES = ('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen '
        'eighteen nineteen').split()
TENS = 'twenty thirty forty fifty sixty seventy eighty ninety'.split()


def number(t):
    """A plain number of 0 to 99 in words ("40": "forty"), as Whisper writes digits for them; anything else as it is."""
    if not re.fullmatch(r'\d|[1-9]\d', t): return t
    n = int(t)
    return ONES[n] if n < 20 else ' '.join([TENS[n // 10 - 2]] + ([ONES[n % 10]] if n % 10 else []))


MONEY = {'£': 'pound', '$': 'dollar', '€': 'euro'}


def letters(c):
    """A character as words() keeps it: a letter of any alphabet and its marks, a digit, an apostrophe; a Latin letter without
    its accent (Whisper writes "café" both ways); a sign (£, °) as a word of its own; anything else is a space, and so is the
    ♪ Whisper puts where it hears music."""
    if c in '♩♪♫♬': return ' '
    if unicodedata.category(c)[0] == 'S': return f' {c} '
    if c != "'" and unicodedata.category(c)[0] not in 'LMN': return ' '
    return unicodedata.normalize('NFD', c)[0] if unicodedata.name(c, '').startswith('LATIN') else c


def words(t):
    """Lower-case word tokens, with [tags] removed. Money, % and & as they are said: "$40" is forty dollars."""
    t = unicodedata.normalize('NFC', re.sub(r'\[[^\]]*\]', ' ', t)).lower().replace('’', "'")
    t = re.sub(r'([£$€])\s?(\d+)', lambda m: f' {m[2]} {MONEY[m[1]]}{"" if m[2] == "1" else "s"} ', t)
    t = re.sub(r'(\d+)\s?([£$€])', lambda m: f' {m[1]} {MONEY[m[2]]}{"" if m[1] == "1" else "s"} ', t)
    t = re.sub(r'\bper cent\b', 'percent', t.replace('%', ' percent ').replace('&', ' and '))
    return ''.join(map(letters, t)).split()


def canon(text, extra=None):
    eq = dict(EQUIV); eq.update(extra or {})
    out, unit = [], None
    for t in words(text):
        t = t.strip("'")
        if t == unit: unit = None; continue          # the film's own {'5': 'five dollars'} has said it already
        unit = next((w for w in eq[t].split()[-1:] if w.rstrip('s') in MONEY.values()), None) if t in eq else None
        for u in eq.get(t, t).split() if t else ():
            for v in whole(u).split(): out.extend(number(v).split())
    return out


def whole_words(toks, want):
    """Where the words want (as canon has them) stand in what was heard, toks: [(which word, a word of canon's)]: the place of the first
    in toks, None when they do not. On whole words only: "I can" is not in "I can't", which canon has as three."""
    n = len(want)
    return next((j for j in range(len(toks) - n + 1) if n and [t for _, t in toks[j:j + n]] == want
                 and sum(toks[j][0] <= i <= toks[j + n - 1][0] for i, _ in toks) == n), None)


def _bulgarian():
    """{0 to 99: [its words, one form a gender]}"""
    ones = [['нула'], ['един', 'една', 'едно'], ['два', 'две'], ['три'], ['четири'], ['пет'], ['шест'], ['седем'], ['осем'], ['девет']]
    out = {n: [(w,) for w in ws] for n, ws in enumerate(ones)}; out[10] = [('десет',)]
    out.update({10 + n: [(w + 'надесет',)] for n, w in enumerate('еди два три четири пет шест седем осем девет'.split(), 1)})
    for t, w in enumerate('двадесет тридесет четиридесет петдесет шестдесет седемдесет осемдесет деветдесет'.split(), 2):
        out[10 * t] = [(w,)]
        out.update({10 * t + n: [(w, 'и', one) for one in ones[n]] for n in range(1, 10)})
    return out


BULGARIAN = _bulgarian()
BULGARIAN_IS = {form: n for n, forms in BULGARIAN.items() for form in forms}


def year(n):
    """How a year is said in English: 2015 is twenty fifteen, or two thousand (and) fifteen."""
    h, u = divmod(n, 100); low = number(str(u)); high = number(str(h))
    if 2000 <= n < 2010: return ['two thousand'] if not u else [f'two thousand {low}', f'two thousand and {low}', f'twenty oh {low}']
    if not u: return [f'{high} hundred']
    return ([f'{high} oh {low}'] if u < 10 else [f'{high} {low}']) + [f'{x} {low}' for x in ([f'two thousand', 'two thousand and'] if h == 20 else [f'{high} hundred', f'{high} hundred and'])]


def said(n):
    """The words a number in digits is said with: 0 to 99 in English and in Bulgarian, a year from 1100 to 2099 in English; else none."""
    if re.fullmatch(r'\d|[1-9]\d', n): return [number(n), *(' '.join(f) for f in BULGARIAN[int(n)])]
    return year(int(n)) if re.fullmatch(r'(1[1-9]|20)\d\d', n) else []


DASH = '[-\u2010\u2011\u2013\u2014\u2212]'
RANGE = re.compile(rf'(\d+)(\s?%)?\s?{DASH}\s?(\d+)')           # "1-4", and as Whisper cuts it: "1 -4", "1 - 4", "1% -4%"
PER_CENT = ('процента', 'процент', 'на сто')


def ranges(m):
    """How a range is said ("1-4": 1 to 4, един до четири). 0 to 99 stay in digits, which canon() has as the English words."""
    ways = lambda n: [n, *said(n)[1:]] if len(n) < 3 else said(n) or [n]
    for a in ways(m[1]):
        for b in ways(m[3]):
            for unit in ('', ' percent') if m[2] else ('',):
                bg = [bool(re.search('[а-я]', x)) for x in (a, b)]
                if bg[0] == bg[1]: yield f'{a}{unit} {"до" if bg[0] else "to"} {b}'


def as_written(W, texts, extra=None):
    """The words heard in a recording, with what can be written in digits or in words put as the lines have it, since Whisper writes the one or
    the other: a number of 0 to 99 ("5", "пет"; "една" is never "един"), a year ("2015": twenty fifteen), a range ("1 -4": one to four, for "one
    four" says something else) and, in Bulgarian, a "%". texts: the lines' words. Only what a line has is put so; everything else stays, for the
    person to be asked about. A name Whisper keeps misspelling goes into the film's EQUIV."""
    lines = [' ' + ' '.join(canon(t, extra)) + ' ' for t in texts]; has = lambda toks: any(f' {" ".join(toks)} ' in l for l in lines); fold = lambda t: tuple(canon(t, extra))
    # what the lines have in digits, by the words it is said with
    digits = {fold(s): m[0] for t in texts for m in re.finditer(r'(?<!\d)\d{4}(?!\d)', t) for s in said(m[0])}
    digits.update({fold(s): m[0] for t in texts for m in RANGE.finditer(t) for s in ranges(m)}); digits[('per', 'cent')] = 'percent'; most = max(3, *map(len, digits))           # 3: двадесет и пет
    toks = [fold(w['text']) for w in W]; out, i = [], 0

    def put(i):
        """(what stands there as the lines have it, how many words of W it is); None: as it was heard"""
        for k in range(min(4, len(W) - i), 0, -1):
            m = re.fullmatch(rf'(\D*?)({RANGE.pattern})(\D*)', ' '.join(w['text'] for w in W[i:i + k]))
            if m and (k == 1 or re.search(r'\d', W[i]['text'])):
                after = [m[6], *(m[6].replace('%', f' {u}') for u in PER_CENT if '%' in m[6])]
                for s in ranges(RANGE.fullmatch(m[2])):
                    for end in after:
                        if has(fold(s + end)): return m[1] + s + end, k
        for k in range(min(most, len(W) - i), 0, -1):
            form = tuple(t for x in toks[i:i + k] for t in x)
            if form in digits and not has(form) and (k > 1 or len(form) > 1): return digits[form], k
            if k in (3, 1) and form in BULGARIAN_IS and not has(form) and has(fold(str(BULGARIAN_IS[form]))): return str(BULGARIAN_IS[form]), k
        if has(toks[i]): return None
        bare = words(W[i]['text'])
        if len(bare) == 1 and bare[0].isdigit(): return next(((s, 1) for s in said(bare[0]) if has(fold(s))), None)
        if bare and bare[-1] == 'percent' and '%' in W[i]['text']:                   # "4%", or "%" after the number
            before = [f'{s} ' for s in said(bare[0])] if len(bare) == 2 else ['']; last = fold(out[-1]['text'])[-1:] if out and len(bare) == 1 else ()
            return next(((s + u, 1) for s in before for u in PER_CENT if has(last + fold(s + u))), None)

    while i < len(W):
        text, k = put(i) or (None, 1)
        out.append(W[i] if text is None else dict(W[i], text=text, **({'end': W[i + k - 1]['end']} if k > 1 and 'end' in W[i] else {}))); i += k
    return out


def says(heard, text, extra=None):
    """Whether these words, a transcript, are the text's: as they are compared, with numbers put as the text has them."""
    return canon(' '.join(w['text'] for w in as_written([dict(text=t) for t in heard.split()], [text], extra)), extra) == canon(text, extra)


def language_of(spec, cid):
    """The language a character speaks, as Whisper names it: LANGUAGE in spec.py ('bg', or {'C01': 'bg', 'default': 'en'})."""
    l = getattr(spec, 'LANGUAGE', 'en')
    return l.get(cid, l.get('default', 'en')) if isinstance(l, dict) else l


def stt_words(path, language='en'):
    """Word times of any audio file: [{text, start, end, type}, ...] (Whisper on this Mac, free)."""
    return _stt.stt_words(path, language=language)


def stt_text(path, language='en'):
    return ' '.join(w['text'] for w in stt_words(path, language) if w.get('type', 'word') == 'word')


def words_of(path, again=False, language='en'):
    """Word times of a file, cached as <file without extension>.stt.json beside it (a list, or {"words": [...]}, with its
    "language" when it is not English). The one beside a person's own take (.own.wav) is own_voice.py's note: never written here."""
    if OWN_TAKE.search(path): return take_note(path)['words']
    sj = os.path.splitext(path)[0] + '.stt.json'
    if os.path.exists(sj) and not again and os.path.getmtime(sj) >= os.path.getmtime(path):
        with open(sj, encoding='utf-8') as fh: d = json.load(fh)
        if (d.get('language') or language if isinstance(d, dict) else 'en') == language: return d['words'] if isinstance(d, dict) else d
    W = stt_words(path, language)
    with open(sj, 'w', encoding='utf-8') as fh: json.dump(W if language == 'en' else dict(language=language, words=W), fh, indent=1, ensure_ascii=False)
    return W


def words_for(F, lid, path, seconds):
    """Word timestamps of a recording (type 'word' only), transcribed once and cached under "LID:seconds"."""
    cache = os.path.join(F, 'audio', 'caption-words.json'); C = json.load(open(cache)) if os.path.exists(cache) else {}
    k = f'{lid}:{seconds}'
    if k not in C:
        C[k] = [w for w in stt_words(path) if w.get('type', 'word') == 'word']
        json.dump(C, open(cache, 'w'))
    return C[k]


def ff(*a):
    subprocess.run([FFMPEG, '-y', '-v', 'error', *a], check=True)


LEAD, TAIL, FADE = 0.10, 0.35, 0.04        # s: the room a line keeps before its first word and after its last, and its fades


def trim(src, dst, lead=LEAD, tail=TAIL, fade=FADE):
    """Cut a take to its speech with room either side: lead s before the first word, tail s after the last, and a short
    fade at both ends. Where the speech is: measure.py's speech_edges(). Spacing between lines is set from the speech edges
    (record.py's table read), so the room here does not lengthen the gaps."""
    sys.path.insert(0, HERE); from measure import speech_edges
    a, b = speech_edges(src, cut=True); a = max(0, a - lead); b = min(b + tail, _dur(src)); d = b - a
    ff('-ss', str(a), '-to', str(b), '-i', src, '-af', f'afade=t=in:d={fade},afade=t=out:st={max(0, d - fade):.3f}:d={fade}',
       '-ar', '44100', '-ac', '1', dst)


def _dur(p):
    return float(subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p],
                                capture_output=True, text=True).stdout.strip())


dur = _dur


def silence(sec, dst):
    ff('-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=mono', '-t', f'{max(0.0, sec):.3f}', dst)


def concat(files, dst):
    # a quote in a path is written '\'' (ffmpeg's concat list)
    lst = dst + '.concat.txt'; open(lst, 'w').write(''.join("file '%s'\n" % os.path.abspath(f).replace("'", "'\\''") for f in files))
    ff('-f', 'concat', '-safe', '0', '-i', lst, '-ar', '44100', '-ac', '1', dst); os.remove(lst)


def even(src, dst, gain):
    """The same sound gain dB louder (or softer), its peaks held under -1.5 dBFS."""
    ff('-i', src, '-af', f'volume={gain:.2f}dB,alimiter=limit=0.841:level=disabled:latency=1', '-ar', '44100', '-ac', '1', dst)


def atempo(src, dst, factor):
    """Pitch-kept speed change; factor 1.2 = 20 % faster."""
    ff('-i', src, '-filter:a', f'atempo={factor:.4f}', '-ar', '44100', '-ac', '1', dst)
