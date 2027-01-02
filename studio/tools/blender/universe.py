"""Universes: a page or a show with its own characters and their voices, films, usual style, brand and private moments. Whoever makes a film asks here
who and what belongs together, and the app's Workshop shows one at a time.

    python3 tools/blender/universe.py list                          a line each: how many characters and films
    python3 tools/blender/universe.py show <id> [--json]            all of it: who is in it and how far they are, its films, its brand
    python3 tools/blender/universe.py show --film <film> [--json]   the same, of the universe the film is in
    python3 tools/blender/universe.py new <id> --name "Sunny Bakery" [--style cute] [--in grumpy-baker …]
    python3 tools/blender/universe.py set <id> [--name …] [--style cute|none] [--in <model> …] [--out <model> …] [--moment <m> …] [--no-moment <m> …]
    python3 tools/blender/universe.py brand <id> [--web …] [--colour "crust=#C98B3C" …] [--logo <file>] [--outro <m>] [--note …]
    python3 tools/blender/universe.py voice <id> <character|narrator> <voice|own|none> [--how raw|clean|studio]     whose voice it has in every film
    python3 tools/blender/universe.py film <film> --in <id> | --out [--replace]      puts a film in one, or takes it out
    python3 tools/blender/universe.py remove <id>                   puts it aside; its characters and films stay
    python3 tools/blender/universe.py check [<id>]                  "ok: 2 universes", or every fault, a line each
Exit 0 ok (a film in no universe too), 1 refused or faults, 2 no such universe, film, model or moment. Each change is made whole or not at all.

The file is <library>/universes/<id>/universe.json, with brand/ beside it for pictures (the library is style.py's). This tool is the only
one that writes it; the app reads it (src/server/library/universes.ts) and runs this:
    format 1 · id, the folder's name, which never changes · name, 1 to 60 characters · was, its names before · style, its usual one, or left
    out · characters, ids of library models · voices, {character or "narrator": {voice: "own", the person's, or one of the voice box's, how: its
    edit, left out for clean}} · moments, private ones, each in one universe · brand: web, colours [{name, hex}], logo, outro, note
A character may be in two universes: it is on both lists, and nothing is written into the model. A film's universe is its brief's
"- Project:" line (tools/lib/project.py): the name of a universe, or one it had before, so a renamed one keeps its films.
brand changes only what is given, and "none" takes that part away; --colour gives all the colours at once. A logo is copied in, under
a new name when there is another of that name. --outro puts the moment on the universe's list too.
A voice is for the lines that a person records: a film starts with it (tools/voices/record_page.py make), and one chosen in the film stays.

    read_universes() -> ([universe], [(id, [faults])])   what is there; one that can't be read is left out and named
    universe_of(project, universes) -> universe | None   whose film it is: by its name, else by one it had before
    fixtures/universe-cases.json holds these two, and the brief's line, to what the app says of the same.
    of_film(film, universes) -> universe | None     the same, by the film's folder
    who_is_who(film, names, u) -> {CID: character | 'narrator'}        whom of the universe the characters of a film are; the others are left out
    about(u, universes), shown(about)                    all of one, as data and in words
Standard library only. Tested by tools/blender/test_universe.py and the app's scripts/blender-universe-test.ts and scripts/universes-test.ts."""
import argparse, contextlib, datetime, filecmp, json, os, re, shutil, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib'))
import film_video, filmpath, model as models, person, project, style as styles, voice_choice
from person import latin
from schema import REQUIRED, Changed, Leaf, locked, parse, rel, replace_whole, text, walk, write_whole

FILE, NARRATOR = 'universe.json', 'narrator'
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,120}')                         # as a model's (src/server/library/store.ts LIBRARY_ID)
NAME_MAX, COLOURS_MAX, LOGO_MAX = 60, 8, 5 * 1024 * 1024
LOGO = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*\.(?:png|jpe?g|webp)', re.I | re.A)
WEB = re.compile(r'(?:https?://)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?::\d+)?(?:/[!-~]*)?', re.I | re.A)


class Refused(Exception):
    """What was asked is not done, and why"""


class Missing(Refused):
    """There is no such universe, film, model or moment"""


# ---- the file

def _name(v): return isinstance(v, str) and 1 <= len(v) <= NAME_MAX and project.project_name(v) == v
def _id(v): return isinstance(v, str) and bool(ID.fullmatch(v))
def _list(rule, least=0, most=10 ** 6): return lambda v: isinstance(v, list) and least <= len(v) <= most and all(map(rule, v)) and all(x not in v[:i] for i, x in enumerate(v))


def _voice(v): return isinstance(v, dict) and _id(v.get('voice')) and not set(v) - {'voice', 'how'} and v.get('how', voice_choice.DEFAULT) in voice_choice.HOW


IDS = Leaf([], 'a list of ids, each once', _list(_id), None)
SCHEMA = {
    'format': Leaf(REQUIRED, '1', lambda v: v == 1 and not isinstance(v, bool), None),
    'id': Leaf(REQUIRED, 'an id: lower case, digits and hyphens', _id, None),
    'name': Leaf(REQUIRED, f'a name on one line, 1 to {NAME_MAX} characters', _name, None),
    'was': Leaf([], 'a list of its names before, each once', _list(_name), None),
    'style': Leaf(None, 'a style id', _id, None),
    'characters': IDS,
    'voices': Leaf({}, 'for each character, by its id, or "narrator": {"voice": "own" or one of the voice box\'s, "how": "raw", "clean" or "studio"}',
                   lambda v: isinstance(v, dict) and all(_id(k) and _voice(x) for k, x in v.items()), None),
    'moments': IDS,
    'brand': {
        'web': Leaf(None, 'a web address of up to 200 characters, as sunnybakery.example', lambda v: isinstance(v, str) and len(v) <= 200 and bool(WEB.fullmatch(v)), None),
        'colours': Leaf(None, f'1 to {COLOURS_MAX} colours, each a name of up to 40 characters and #RRGGBB', _list(lambda c: isinstance(c, dict) and set(c) == {'name', 'hex'}
            and isinstance(c['name'], str) and 1 <= len(c['name']) <= 40 and isinstance(c['hex'], str) and bool(re.fullmatch('#[0-9A-Fa-f]{6}', c['hex'])), 1, COLOURS_MAX), None),
        'logo': Leaf(None, 'a png, jpg or webp in brand/, by its name', lambda v: isinstance(v, str) and bool(LOGO.fullmatch(v)), None),
        'outro': Leaf(None, 'the id of a moment', _id, None),
        'note': text(None, 400)},
}


def problems(data, where=None):
    """What keeps a file from being read, one text each"""
    if not isinstance(data, dict):
        return ['is no universe']
    out = []
    walk(data, SCHEMA, '', 'a universe', out, 'key', 'every universe has one')
    if '_about' in data: out.append('_about: not a key of a universe')         # walk lets it by for the files that are written by hand
    brand = data.get('brand') if isinstance(data.get('brand'), dict) else {}
    if where and isinstance(data.get('id'), str) and data['id'] != os.path.basename(os.path.dirname(where)):
        out.append('id: is not the name of its folder')
    if brand.get('outro') and isinstance(data.get('moments', []), list) and brand['outro'] not in data.get('moments', []):
        out.append('brand.outro: is not one of its moments')
    return out


def root(): return os.path.join(styles.library_root(), 'universes')
def folder(i): return os.path.join(root(), i)
def file_of(i): return os.path.join(folder(i), FILE)


def _read(i):
    """A universe with every list there, and its faults. A link is one: what is written through it would land somewhere else"""
    path = file_of(i)
    if os.path.islink(folder(i)): return None, ['its folder is a link to another place']
    try:
        with open(path, encoding='utf-8') as fh: data, faults = parse(fh.read(), problems, path)
    except FileNotFoundError: return None, [f'has no {FILE}']
    except (OSError, ValueError) as e: return None, [f'cannot be read: {e}']
    return (None, faults) if faults else ({'was': [], 'characters': [], 'voices': {}, 'moments': [], 'brand': {}, **data}, [])


def read_universes():
    ids = sorted(d for d in (os.listdir(root()) if os.path.isdir(root()) else ()) if ID.fullmatch(d) and (os.path.isdir(folder(d)) or os.path.islink(folder(d))))
    read = [(i, *_read(i)) for i in ids]
    return [u for _, u, faults in read if not faults], [(i, faults) for i, _, faults in read if faults]


def universe_of(name, universes):
    key = project.same_key(name) if name else None
    return next((u for names in (lambda u: [u['name']], lambda u: u['was']) for u in universes if key in map(project.same_key, names(u))), None)


def one(i):
    """The universe of this id"""
    if not ID.fullmatch(i) or not os.path.lexists(folder(i)):
        raise Missing(f'there is no universe {i}: {", ".join(u["id"] for u in read_universes()[0]) or "none is made yet"}')
    u, faults = _read(i)
    if faults: raise Refused(f'refused: {rel(file_of(i), styles.STUDIO)} cannot be read: {"; ".join(faults)}')
    return u


@contextlib.contextmanager
def _writing():
    """One writer of the universes at a time: a name and a moment are held against the others' files"""
    if not os.path.isdir(os.path.dirname(os.path.abspath(styles.library_root()))): raise Refused(f'refused: the library is not there ({styles.library_root()})')
    os.makedirs(root(), exist_ok=True)
    try:
        with locked(os.path.join(root(), '')): yield
    except Changed: raise Refused('refused: the universes are being written by somebody else; nothing written, try again') from None


def _dump(u):
    kept = {k: u[k] for k in SCHEMA if u.get(k) is not None and (k not in ('brand', 'voices') or u[k])}
    return json.dumps(kept, indent=1, ensure_ascii=False) + '\n'


def _checked(u):
    faults = problems(u)
    if faults: raise Refused('\n'.join(f'refused: {f}' for f in faults))
    return u


# ---- what it names

def model_there(i): return _id(i) and os.path.isfile(os.path.join(models.models_root(), i, models.META_FILE))
def moment_there(i): return _id(i) and os.path.isfile(os.path.join(styles.library_root(), 'moments', i, 'card.json'))


def _there(ids, exists, what, listed=()):
    """The ids, when each is in the library, or on the list already (one that is gone can still be taken off)"""
    gone = next((i for i in ids if i not in listed and not exists(i)), None)
    if gone: raise Missing(f'there is no {what} {gone} in the library')
    return ids


def _moments(ids, others):
    for i in ids:
        if not moment_there(i) and _id(i) and os.path.isfile(os.path.join(styles.STUDIO, 'moments', i, 'card.json')):
            raise Refused(f'refused: the moment {i} comes with the app and is for every universe')
        its = next((u for u in others if i in u['moments']), None)
        if its: raise Refused(f'refused: the moment {i} is {its["name"]}\'s, and a moment is in one universe only')
    return _there(ids, moment_there, 'moment')


def _style(i):
    if i is None or i.lower() == 'none': return None
    found = styles.usable(i)
    if isinstance(found, tuple): raise Refused(f'refused: style {i}: {found[1]}')
    return i


def _called(raw, others):
    """The name as it is kept, when no other universe has it or had it"""
    name = project.project_name(raw)
    if not name: raise Refused(f'refused: "{raw}" is no name')
    if len(name) > NAME_MAX: raise Refused(f'refused: the name is longer than {NAME_MAX} characters')
    its = universe_of(name, others)
    if its: raise Refused(f'refused: {its["name"]} ' + ('has that name already' if project.same_key(its['name']) == project.same_key(name) else f'was called {name} before, and its films may still say so'))
    return name


def _with(there, more, less):
    """A list with some more at its end and without others"""
    both = sorted(set(more) & set(less))
    if both: raise Refused(f'refused: {", ".join(both)}: in and out at once')
    return [x for x in dict.fromkeys([*there, *more]) if x not in less]


# ---- what changes it

def new(i, name, style=None, characters=()):
    if not ID.fullmatch(i): raise Refused(f'refused: "{i}" is no id: lower case, digits and hyphens')
    def made():
        if os.path.lexists(folder(i)): raise Refused(f'refused: there is a universe {i} already')
        return _checked({'format': 1, 'id': i, 'name': _called(name, read_universes()[0]), 'was': [], 'characters': _with([], _there(characters, model_there, 'model'), []), 'moments': [], 'brand': {},
                      **({'style': style} if _style(style) else {})})
    made()                                                             # what is refused leaves no folder behind
    with _writing():
        u = made()
        part = os.path.join(root(), f'.new-{i}-{os.getpid()}')
        os.mkdir(part)
        try:
            write_whole(os.path.join(part, FILE), _dump(u))
            os.rename(part, folder(i))
        except BaseException:
            shutil.rmtree(part, ignore_errors=True)
            raise
    return u


def change(i, do):
    """A universe with do(it, the others) made of it, in one write"""
    one(i)                                                             # before a folder is made for it
    with _writing():
        u = one(i)
        now = _checked(do(u, [o for o in read_universes()[0] if o['id'] != i]))
        if now != u: write_whole(file_of(i), _dump(now), file_of(i))
    return now


def edit(i, name=None, style=None, into=(), out=(), moments=(), no_moments=()):
    def do(u, others):
        if u['brand'].get('outro') in no_moments: raise Refused(f'refused: the moment {u["brand"]["outro"]} is its outro; take that away first: brand {i} --outro none')
        now = {**u, 'characters': _with(u['characters'], _there(into, model_there, 'model'), _there(out, model_there, 'model', u['characters'])),
               'moments': _with(u['moments'], _moments(moments, others), _there(no_moments, moment_there, 'moment', u['moments']))}
        now['voices'] = {k: v for k, v in u['voices'].items() if k not in out}
        if style is not None: now['style'] = _style(style)
        if name is not None:
            now['name'], key = _called(name, others), project.same_key
            now['was'] = [w for w in [*u['was'], u['name']] if key(w) != key(now['name'])]
        return {k: v for k, v in now.items() if v is not None}
    return change(i, do)


def _logo(i, path):
    """A picture copied into brand/, never over another one: its name there"""
    path = os.path.expanduser(path)
    if not os.path.isfile(path): raise Refused(f'refused: there is no file {path}')
    if os.path.getsize(path) > LOGO_MAX: raise Refused(f'refused: the logo is larger than {LOGO_MAX // 1024 // 1024} MB')
    with open(path, 'rb') as fh: head = fh.read(12)
    ext = '.png' if head.startswith(b'\x89PNG\r\n\x1a\n') else '.jpg' if head.startswith(b'\xff\xd8\xff') else '.webp' if head[:4] == b'RIFF' and head[8:] == b'WEBP' else None
    if not ext: raise Refused('refused: a logo is a png, jpg or webp')
    stem = re.sub(r'[^A-Za-z0-9_-]+', '-', latin(os.path.splitext(os.path.basename(path))[0])).strip('-_')[:80] or 'logo'
    there = os.path.join(folder(i), 'brand')
    if os.path.islink(there): raise Refused('refused: brand/ is a link to another place, so no logo is put there')
    os.makedirs(there, exist_ok=True)
    n = 1
    while os.path.lexists(to := os.path.join(there, f'{stem}{"" if n == 1 else f"-{n}"}{ext}')):
        if os.path.isfile(to) and filecmp.cmp(path, to, shallow=False): return os.path.basename(to)
        n += 1
    part = os.path.join(there, f'.{os.getpid()}.part')
    try:
        shutil.copyfile(path, part)
        os.rename(part, to)
    finally:
        if os.path.exists(part): os.unlink(part)
    return os.path.basename(to)


def _colours(given):
    pairs = [c.rpartition('=') for c in given]
    bad = next((c for c, (name, _, hex_) in zip(given, pairs) if not name.strip() or not re.fullmatch('#[0-9A-Fa-f]{6}', hex_.strip())), None)
    if bad: raise Refused(f'refused: "{bad}" is no colour: say it as "crust=#C98B3C"')
    return [{'name': ' '.join(name.split()), 'hex': hex_.strip().upper()} for name, _, hex_ in pairs]


def brand(i, web=None, colours=None, logo=None, outro=None, note=None):
    given = {k: v for k, v in dict(web=web, colours=colours, logo=logo, outro=outro, note=note).items() if v}
    made = {k: v for k, v in given.items() if ' '.join([v] if isinstance(v, str) else v).strip().lower() != 'none'}       # the others are taken away
    def do(u, others):
        its, moments = {k: v for k, v in u['brand'].items() if k not in given}, u['moments']
        if 'web' in made: its['web'] = made['web'].strip()
        if 'colours' in made: its['colours'] = _colours(made['colours'])
        if 'note' in made: its['note'] = ' '.join(made['note'].split())
        if 'outro' in made: its['outro'], moments = made['outro'], _with(moments, _moments([made['outro']], others), [])
        now = _checked({**u, 'brand': its, 'moments': moments})
        return {**now, 'brand': {**its, 'logo': _logo(i, made['logo'])}} if 'logo' in made else now                       # copied once all the rest holds
    return change(i, do)


def voice(i, who, its, how=None):
    """The voice of one of its characters, or of its narrator, in every film from now on; None takes it away. Without how, the edit it had stays"""
    def do(u, others):
        edit = how or u['voices'].get(who, {}).get('how')
        if who != NARRATOR and who not in [*u['characters'], *u['voices']]:
            raise Missing(f'{who} is no character of {u["name"]}, whose voices are for {", ".join([*u["characters"], NARRATOR])}' + (f'; it goes in with: set {i} --in {who}' if model_there(who) else ''))
        if its not in (None, 'own', *voice_choice.box_voices()): raise Missing(f'there is no voice {its}: own, or {", ".join(voice_choice.box_voices())}')
        return _checked({**u, 'voices': {**{k: v for k, v in u['voices'].items() if k != who}, **({who: {'voice': its, **({'how': edit} if edit else {})}} if its else {})}})
    return change(i, do)


def remove(i):
    if not ID.fullmatch(i) or not os.path.lexists(folder(i)): one(i)
    with _writing():
        to = os.path.join(root(), f'.removed-{i}-{datetime.datetime.now():%Y%m%d-%H%M%S-%f}')
        os.rename(folder(i), to)
    return to


# ---- the films

def film_folder(ref):
    try: return filmpath.film_dir(ref, 'universe.py')
    except SystemExit as e: raise Missing(str(e)) from None


def _brief(film):
    """The brief the app reads for a film, as (path, text), its line ends as they are; None without one"""
    found = film_video.read_film(film)
    if not found: return None
    with open(found[0], encoding='utf-8', errors='replace', newline='') as fh: return found[0], fh.read()


def project_of(d):
    """The project in the brief of the film in this folder, or None"""
    brief = _brief(d)
    return project.brief_project(brief[1]) if brief else None


def of_film(d, universes):
    """The universe the film in this folder is in, or None"""
    return universe_of(project_of(d), universes)


def films():
    """The folders of the films the app shows (films.txt; a series by its episodes)"""
    try:
        with open(os.path.join(styles.STUDIO, 'films.txt'), encoding='utf-8') as fh: names = [l.strip() for l in fh if l.strip() and not l.strip().startswith('#')]
    except OSError: names = sorted(os.listdir(filmpath.FILMS)) if os.path.isdir(filmpath.FILMS) else []
    for d in (os.path.join(filmpath.FILMS, n) for n in dict.fromkeys(names)):
        inside = sorted(os.listdir(d)) if os.path.isdir(d) else []
        parts = [x for x in inside if re.match(r'ep\d', x) and os.path.isdir(os.path.join(d, x))]
        yield from [os.path.join(d, x) for x in parts] if parts and not {'brief.md', 'story.md', 'script.md'} & set(inside) else [d] if inside else []


def films_of(u, universes, all_=None):
    """[(folder, brief)] of a universe's films. all_: [(folder, brief)] when they are read already"""
    return [(d, b) for d, b in (all_ if all_ is not None else _films_read()) if (its := universe_of(project.brief_project(b), universes)) and its['id'] == u['id']]


def _films_read(): return [(d, b[1]) for d in films() if (b := _brief(d))]


def put_film(film, i, replace=False):
    """A film's Project line written (i: a universe) or taken away (None). Returns what was done, in words"""
    d = film_folder(film)
    found, name = _brief(d), os.path.basename(d)
    if not found: raise Refused('refused: ' + film_video.NO_BRIEF.format(rel(d, styles.STUDIO)))
    path, before = os.path.realpath(found[0]), styles._brief_text(found[0])
    if before is None: raise Refused(f'refused: {rel(found[0], styles.STUDIO)} is not UTF-8 all through, so it is not written here')
    universes, now = read_universes()[0], project.brief_project(before)
    its, u = universe_of(now, universes), one(i) if i else None
    if (its and u and its['id'] == i) or (not now and not u): return f'{name} is in {u["name"]} already; nothing changed' if u else f'{name} is in no universe; nothing changed'
    if now and not replace and (u or not its): raise Refused(f'refused: the project of {name} is {now}' + (f' ({its["id"]})' if its else ', which is no universe') + '; --replace ' + ('puts the film in ' + u['name'] if u else 'takes it away') + ' all the same')
    try: replace_whole(path, before, project.with_project(before, u and u['name']))
    except (Changed, ValueError, OSError) as e: raise Refused(f'refused: {rel(found[0], styles.STUDIO)}: {e}') from None
    return f'{name} is in {u["name"]} now' if u else f'{name} is in no universe now'


def who_is_who(d, names, u):
    """names: {CID: the character's name in the film}. By the library model the film's cast has pinned for it (a look's, C01b, is its person's, and a
    person's that of all their looks when it is one), else by the name, when one character of the universe has it; Narrator is the universe's narrator"""
    try:
        with open(models.cast_file(d), encoding='utf-8') as fh: pins = list(json.load(fh)['cast'].values())
    except (OSError, ValueError, LookupError, TypeError, AttributeError): pins = []
    pinned = {p['cid']: m[1] for p in pins if isinstance(p, dict) and isinstance(p.get('cid'), str) and (m := re.fullmatch(r'library:(.+)@v\d+', str(p.get('from'))))}
    known = {i: _model_name(i) for i in u['characters'] if model_there(i)}; base = lambda cid: re.sub('[a-z]$', '', cid)
    def named(name):
        i = person.find(name, known)
        return i if i and sum(person.spelt(n) == person.spelt(known[i]) for n in known.values()) == 1 else None
    def one_(cid, name):
        looks = {i for c, i in pinned.items() if base(c) == cid}
        its = pinned.get(cid) or pinned.get(base(cid)) or (looks.pop() if len(looks) == 1 else None)
        return (its if its in u['characters'] else None) if its else NARRATOR if person.same(name, NARRATOR) else named(name)
    return {cid: who for cid, name in names.items() if (who := one_(cid, name))}


# ---- what is told of one

def _model_name(i):
    """A model's name, or its id when its record cannot be read"""
    try: return models._library(os.path.join(models.models_root(), i))[0]['name']
    except (models.ModelError, OSError, ValueError): return i


def voice_words(v):
    """"Gentleman, studio": a voice and its edit"""
    return ', '.join([{**voice_choice.box_voices(), 'own': "the person's own voice"}.get(v['voice'], v['voice']), v.get('how', voice_choice.DEFAULT)])


def _character(i, u, others):
    where = os.path.join(models.models_root(), i)
    out = {'id': i, 'also': [o['name'] for o in others if i in o['characters']]}
    try: meta, state, _ = models._library(where)
    except (models.ModelError, OSError, ValueError): return {**out, 'name': i, 'standing': [f'its record cannot be read: model.py check {i}']}
    ok, newest = state['approved'], state['lockedThrough']
    record, _ = models.read(os.path.join(where, f'v{ok}', 'model.json')) if ok else (None, None)
    height = record.get('height') if isinstance(record, dict) else None
    picture = os.path.join(where, f'v{ok or newest}', 'turntable.png')
    says = [f'approved v{ok}' + (f', {models.n(height)} m' if models.is_num(height) else '')] if ok else []
    says += [f'v{newest} waits for approval'] if models._waits(meta, state) else [f'v{newest + 1} is being made'] if state['status'] == 'draft' else []
    if 'discarded' in (meta.get('tags') or []): says.append('discarded')
    return {**out, 'name': meta['name'], 'style': meta['style'], 'approved': ok, **({'height': height} if height else {}), 'standing': says,
            **({'picture': rel(picture, styles.STUDIO)} if os.path.isfile(picture) else {}), **({'apart': True} if u.get('style') and meta['style'] != u['style'] else {})}


def _film(d, brief):
    route = film_video.video_of(film_video.brief_video(brief)[0])
    title = next((l[1:].strip() for l in brief.splitlines() if re.match(r'#\s', l)), os.path.basename(d))
    where = os.path.join(d, 'locations')
    return {'film': os.path.basename(d), 'title': title.partition(' (')[0], 'video': ', '.join(filter(None, [route['backend'].capitalize(), route.get('style')])), 'folder': rel(d, styles.STUDIO),
            'places': [m.group(1) for n in (sorted(os.listdir(where)) if os.path.isdir(where) else ()) if (m := re.fullmatch(r'L\d+-(.+)', n))]}


def about(u, universes):
    """All of one, as data (show --json). A character or a moment that is gone is left out; check names it"""
    others, logo = [o for o in universes if o['id'] != u['id']], os.path.join(folder(u['id']), 'brand', u['brand'].get('logo') or '')
    return {'id': u['id'], 'name': u['name'], 'was': u['was'], 'style': u.get('style'), 'folder': rel(folder(u['id']), styles.STUDIO),
            'characters': [_character(i, u, others) for i in u['characters'] if model_there(i)],
            'voices': {k: v for k, v in u['voices'].items() if k == NARRATOR or k in u['characters'] and model_there(k)}, 'films': [_film(d, b) for d, b in films_of(u, universes)],
            'brand': {**{k: v for k, v in u['brand'].items() if k != 'logo' and (k != 'outro' or moment_there(v))}, **({'logo': rel(logo, styles.STUDIO)} if os.path.isfile(logo) else {})}, 'moments': [m for m in u['moments'] if moment_there(m)]}


def shown(a):
    who = lambda c: ' · '.join(filter(None, [c['id'], c['name'], c.get('style'), *c['standing'], c.get('picture'), c['also'] and 'also in ' + ', '.join(c['also']),
                                             c.get('apart') and f'another style than {a["style"]}: not in one film with the others']))
    film = lambda f: ' · '.join(filter(None, [f['film'], f['title'], f['video'], f['folder'], f['places'] and 'places: ' + ', '.join(f['places'])]))
    b = a['brand']
    brand_ = ' · '.join(filter(None, [b.get('web'), ', '.join(f'{c["name"]} {c["hex"]}' for c in b.get('colours', ())), b.get('logo') and f'logo {b["logo"]}', b.get('outro') and f'outro {b["outro"]}', b.get('note') and f'"{b["note"]}"']))
    return '\n'.join([f'{a["name"]} ({a["id"]})', *([f'  was called: {", ".join(a["was"])}'] if a['was'] else []), f'  usual style: {a["style"] or "not yet"}',
                      '  characters:' + ('' if a['characters'] else ' nobody yet'), *('    ' + who(c) for c in a['characters']),
                      '  voices:' + ('' if a['voices'] else ' none yet'), *(f'    {k} · {voice_words(v)}' for k, v in a['voices'].items()), '  films:' + ('' if a['films'] else ' none yet'), *('    ' + film(f) for f in a['films']),
                      f'  brand: {brand_ or "none yet"}', f'  moments: {", ".join(a["moments"]) or "none"}'])


def faults_of(u, universes):
    """What a universe names that isn't there, or that another one has too"""
    others = [o for o in universes if o['id'] != u['id']]
    out = [f'{i}: this character is not in the library' for i in u['characters'] if not model_there(i)] + [f'{m}: this moment is not in the library' for m in u['moments'] if not moment_there(m)]
    out += [f'{m}: this moment is in {o["name"]} too' for o in others for m in u['moments'] if m in o['moments']]
    out += [f'name: {n} is a name of {its["name"]} ({its["id"]}) too' for n in [u['name'], *u['was']] if (its := universe_of(n, others))]
    out += [f'voices.{k}: {k} is not one of its characters' for k in u['voices'] if k != NARRATOR and k not in u['characters']]
    out += [f'voices.{k}: there is no voice {v["voice"]}' for k, v in u['voices'].items() if v['voice'] not in ('own', *voice_choice.box_voices())]
    if u.get('style') and isinstance(styles.usable(u['style']), tuple): out.append(f'style: {u["style"]}: {styles.usable(u["style"])[1]}')
    if u['brand'].get('logo') and not os.path.isfile(os.path.join(folder(u['id']), 'brand', u['brand']['logo'])): out.append(f'brand.logo: {u["brand"]["logo"]} is not in brand/')
    return out


def _count(n, what): return f'{n} {what}{"" if n == 1 else "s"}'
def _said(u): return f'ok: {u["name"]} ({u["id"]}): {_count(len(u["characters"]), "character")}, ' + (f'usual style {u["style"]}' if u.get('style') else 'no usual style yet')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='do', required=True)
    several = dict(nargs='+', action='extend', default=[])
    sub.add_parser('list', help='a line each')
    p = sub.add_parser('show', help='all of one'); which = p.add_mutually_exclusive_group(required=True); which.add_argument('id', nargs='?'); which.add_argument('--film', help='the one this film is in'); p.add_argument('--json', action='store_true')
    p = sub.add_parser('new', help='make one'); p.add_argument('id'); p.add_argument('--name', required=True); p.add_argument('--style', help='its usual style'); p.add_argument('--in', dest='into', metavar='MODEL', **several)
    p = sub.add_parser('set', help='change its name, its style, who is in it and its moments'); p.add_argument('id'); p.add_argument('--name'); p.add_argument('--style', help='a style, or none')
    for flag, dest, metavar in (('--in', 'into', 'MODEL'), ('--out', 'out', 'MODEL'), ('--moment', 'moments', 'MOMENT'), ('--no-moment', 'no_moments', 'MOMENT')): p.add_argument(flag, dest=dest, metavar=metavar, **several)
    p = sub.add_parser('brand', help='change its brand; none takes a part away'); p.add_argument('id'); p.add_argument('--web'); p.add_argument('--colour', dest='colours', metavar='NAME=#RRGGBB', help='all of them at once', **several)
    p.add_argument('--logo', help='a png, jpg or webp, copied in'); p.add_argument('--outro', help='a moment'); p.add_argument('--note')
    p = sub.add_parser('voice', help='whose voice a character has in every film'); p.add_argument('id'); p.add_argument('who', metavar='character|narrator')
    p.add_argument('voice', metavar='voice|own|none', help='one of the voice box (tools/voices/voice_box.py voices), or the person\'s own'); p.add_argument('--how', type=str.lower, choices=voice_choice.HOW, help=f'how it sounds; left out: as it was, at first {voice_choice.DEFAULT}')
    p = sub.add_parser('film', help='put a film in one, or take it out'); p.add_argument('film'); to = p.add_mutually_exclusive_group(required=True); to.add_argument('--in', dest='into', metavar='ID'); to.add_argument('--out', action='store_true')
    p.add_argument('--replace', action='store_true', help='also when it has another project')
    p = sub.add_parser('remove', help='put one aside; its characters and films stay'); p.add_argument('id')
    p = sub.add_parser('check', help='ok, or every fault'); p.add_argument('id', nargs='?')
    A = ap.parse_args()
    try: sys.exit(run(A))
    except Refused as e:
        print(e, file=sys.stderr); sys.exit(2 if isinstance(e, Missing) else 1)
    except (OSError, UnicodeError) as e:
        print(f'refused: could not be written: {getattr(e, "strerror", None) or e}', file=sys.stderr); sys.exit(1)


def run(A):
    universes, broken = read_universes()
    if A.do in ('list', 'show'):
        for i, faults in broken: print(f'{rel(file_of(i), styles.STUDIO)} cannot be read: {"; ".join(faults)}', file=sys.stderr)
    if A.do == 'list':
        all_ = _films_read() if universes else []
        print('\n'.join(f'{u["id"]} · {u["name"]} · {_count(sum(map(model_there, u["characters"])), "character")} · {_count(len(films_of(u, universes, all_)), "film")}' for u in universes) or 'no universe yet')
    elif A.do == 'show':
        u = of_film(film_folder(A.film), universes) if A.film else one(A.id)
        print(json.dumps(u and about(u, universes), indent=1, ensure_ascii=False) if A.json else shown(about(u, universes)) if u else 'This film is in no universe.')
    elif A.do == 'new': print(_said(new(A.id, A.name, A.style, A.into)))
    elif A.do == 'set':
        if A.name is None and A.style is None and not (A.into or A.out or A.moments or A.no_moments): raise Refused('refused: say what to change')
        print(_said(edit(A.id, A.name, A.style, A.into, A.out, A.moments, A.no_moments)))
    elif A.do == 'brand':
        if not (A.web or A.colours or A.logo or A.outro or A.note): raise Refused('refused: say what to change')
        u = brand(A.id, A.web, A.colours, A.logo, A.outro, A.note)
        print(f'ok: {u["name"]} ({u["id"]}): ' + (', '.join(k for k in SCHEMA['brand'] if u['brand'].get(k)) or 'no brand yet'))
    elif A.do == 'voice':
        its = None if A.voice.lower() == 'none' else A.voice
        if A.how and not its: raise Refused('refused: none has no --how')
        u = voice(A.id, A.who, its, A.how)
        print(f'ok: {u["name"]} ({u["id"]}): {A.who}: ' + (voice_words(u['voices'][A.who]) if its else 'no voice yet'))
    elif A.do == 'film': print(put_film(A.film, None if A.out else A.into, A.replace))
    elif A.do == 'remove': print(f'removed: {A.id}; its files are in {rel(remove(A.id), styles.STUDIO)}')
    else:
        if A.id and A.id not in [i for i, _ in broken]: one(A.id)
        out = [f'{rel(file_of(i), styles.STUDIO)}: {f}' for i, faults in [*broken, *((u['id'], faults_of(u, universes)) for u in universes)] if not A.id or i == A.id for f in faults]
        print('\n'.join(out) or f'ok: {_count(1 if A.id else len(universes), "universe")}')
        return 1 if out else 0
    return 0


if __name__ == '__main__': main()
