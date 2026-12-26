"""One character's name in its many spellings. The user writes "lil jimmy jim-jam", "Zoë", "D'Arcy", "Мая" or "小明"; script.md may have it in
capitals, a previz tag holds only A-Z, 0-9 and _ (LIL_JIMMY_JIM_JAM, schema.TAG), and a line says any of them. Every tool that asks
whose line, tag or model it is asks here, so "Jim" is never "Lil Jimmy Jim-Jam" and "Jim Jam" beside "Jim-Jam" stays two.
    tag(name) -> str               the previz tag made from a name; '' when none can be (小明: film.json's cast says which tag is its)
    same(a, b) -> bool             whether two spellings are one name: as written but for capitals, spaces and the shape of a hyphen or an
                                   apostrophe, or by their Latin letters and digits
    find(who, people) -> key|None  whose name `who` is among people ({key: its name, or a list of its names}): the one written so, else the
                                   only one with the same letters; None for nobody, or when two names fit alike. Several keys with one name
                                   (a character's looks: C01 Ines, C01a Ines) are one speaker: the first
    whose(word, cast) -> [tag]     whom a word of a scene means in cast ({TAG: name or None}), one rule for figure(), a line's who and in_frame: a tag
                                   as it is typed, a name as it is written, then either by its letters. [] for nobody, two when it is one's
                                   tag and another's name ("Bobi" beside "Боби", BOBI): two() says so, and nothing is guessed
    spelt(name) -> str             a name as it is written, but for capitals, spaces and the shape of a hyphen or an apostrophe: one name's key
    latin(s) -> str                a name's letters in the Latin alphabet, as the app writes them (src/lib/latin.ts, where the why is)
Standard library only. The app's own is src/lib/person.ts. Tested by tools/blender/test_names.py."""
import re, unicodedata

_LATIN = ('а a б b в v г g д d е e ж zh з z и i й y к k л l м m н n о o п p р r с s т t у u ф f х h ц ts ч ch ш sh щ sht ъ a ю yu я ya '
          'ё yo ы y э e і i ї yi є ye ґ g ў u ј j љ lj њ nj ћ c ђ dj џ dz ѓ g ќ k ѕ dz '
          'α a β v γ g δ d ε e ζ z η i θ th ι i κ k λ l μ m ν n ξ x ο o π p ρ r σ s ς s τ t υ y φ f χ ch ψ ps ω o '
          'ß ss ø o ł l đ d æ ae œ oe ı i ð d þ th').split()
LATIN = dict(zip(_LATIN[::2], _LATIN[1::2]))
_ALIKE = str.maketrans({**dict.fromkeys('‐‑‒–—−', '-'), **dict.fromkeys('‘’ʼ′`´', "'"), '_': ' '})


def latin(s):
    out, s = [], unicodedata.normalize('NFC', s)
    for c in re.sub('ь', '', re.sub('ь(?=о)', 'й', s, flags=re.I), flags=re.I):
        bare = ''.join(x for x in unicodedata.normalize('NFKD', c) if not unicodedata.category(x).startswith('M'))
        to = next((LATIN[x] for x in (c, c.lower(), bare, bare.lower()) if x in LATIN), None)
        if to is None:
            out.append(bare)
        else:
            out.append(to if c == c.lower() else to[:1].upper() + to[1:])
    return ''.join(out)


def spelt(name):
    """a name as it is written, but for capitals, spaces and the shape of a hyphen or an apostrophe"""
    return ' '.join(unicodedata.normalize('NFKC', str(name or '')).translate(_ALIKE).split()).casefold()


def _letters(name):
    """a name's Latin letters and digits, in words; '' when a letter of it has none (小明, "Bob 小"), which only the name as written tells"""
    s = latin(unicodedata.normalize('NFKC', str(name or '')).translate(_ALIKE)).lower()
    return '' if any(unicodedata.category(c)[0] in 'LN' and not c.isascii() for c in s) else ' '.join(re.findall(r'[a-z0-9]+', s))


def tag(name):
    t = re.sub(r'[^A-Z0-9]+', '_', latin(str(name or '')).upper()).strip('_')
    return t if re.fullmatch(r'[A-Z][A-Z0-9_]*', t) else ''


def same(a, b):
    return bool(spelt(a)) and (spelt(a) == spelt(b) or bool(_letters(a)) and _letters(a) == _letters(b))


def find(who, people):
    of = {k: [n for n in (v if isinstance(v, (list, tuple, set)) else [v]) if n] for k, v in people.items()}
    for by in (spelt, _letters):
        w = by(who); got = [(k, n) for k, names in of.items() for n in names if w and by(n) == w]
        if got: return got[0][0] if len({spelt(n) for _, n in got}) == 1 else None
    return None


def whose(word, cast):
    tagged = '_'.join(str(word or '').strip().upper().split()); w = spelt(word); names = [t for t, n in cast.items() if w and spelt(n) == w]
    typed = next((t for t in (str(word or '').strip().upper(), tagged) if t in cast), None); plain = typed and ' ' not in str(word).strip()
    if typed and ('_' in str(word) or typed in names or not names): return [typed]
    if names: return ([typed] if plain else []) + names[:1]
    w = _letters(word); by = {}
    for t, n in cast.items():
        if w and w in (_letters(n), _letters(t)): by.setdefault(spelt(n) or t, t)
    return list(by.values())


def two(word, tags, cast, ids={}):
    """what to say when whose() finds two: who they are, and what to write instead. ids: {tag: C01}, what a line can say it with"""
    a, b = ((cast.get(t) or t, t) for t in tags[:2])
    return f'"{word}" can be {a[0]} ({a[1]}) or {b[0]} ({b[1]}): write {a[1] if a[1] != str(word).upper() else a[0]} or {b[1]}' \
           + (f". A line keeps the name and adds character='{ids[a[1]]}' or character='{ids[b[1]]}'" if a[1] in ids and b[1] in ids else '')
