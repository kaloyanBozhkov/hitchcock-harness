"""Posts: finished videos with a cover, a caption and 3 tags, ready for Instagram. The app's page Posts shows them by universe, on the phone
too; the user posts by hand from there and says that it is posted. Nothing is published here.

    python3 tools/blender/post.py list [--universe <id>|none] [--json]    a line each, still to post first
    python3 tools/blender/post.py show <id> [--json]                      all of one, with its files' paths and the text as it is copied
    python3 tools/blender/post.py new <id> --title "The Last Bun" --video <mp4> --cover <png|jpg> --caption "…" | --caption-file <txt>
                                          --tags "baking smallshop cartoon" [--universe <id>] [--posted <day>]
    python3 tools/blender/post.py set <id> [any of these] [--universe none] [--posted today|<day>|none] [--rev <r>]
    python3 tools/blender/post.py remove <id>                             puts it aside; nothing is deleted
    python3 tools/blender/post.py check [<id>]                            "ok: 3 posts", or every fault, a line each
Exit 0 ok, 1 refused or faults, 2 no such post or universe. Each change is made whole or not at all.

A post is whole or it is not there. Its folder is <library>/posts/<id>/ (the library is style.py's), with post.json and its two files, which are
copied in. This tool is the only one that writes it; the app reads it (src/server/library/posts.ts) and runs this:
    format 1 · id, the folder's name, which never changes · title, 1 to 80 characters on one line · universe, its id, or left out: in none ·
    video, an mp4 of up to 300 MB · cover, a png or jpg of up to 10 MB · caption, 1 to 2,000 characters with its line breaks and no hashtag ·
    tags, exactly 3, without the # · created, when it was made · posted, the day, or left out: still to post
The text that is copied is the caption, an empty line, and the tags with their #. A new video or cover gets a free name beside the old one.
--tags is one argument, split at spaces and commas. --rev is the one show has: when the post was changed since, nothing is written.

    read_posts() -> ([post], [(id, [faults])])   what is there, in the page's order; one that can't be read is left out and named
    post_text(post), in_order(posts)             fixtures/post-cases.json holds these, and which file can be read, to what the app says
Standard library only. Tested by tools/blender/test_post.py and the app's scripts/blender-post-test.ts and scripts/posts-test.ts."""
import argparse, contextlib, datetime, filecmp, hashlib, json, os, re, shutil, sys, unicodedata

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib'))
import project, style as styles, universe as worlds
from schema import REQUIRED, Changed, Leaf, day, locked, parse, rel, walk, write_whole
from universe import ID, Missing, Refused

FILE = 'post.json'
TITLE_MAX, CAPTION_MAX, TAG_MAX, TAGS = 80, 2000, 60, 3
MB = 1024 * 1024
VIDEO_MAX, COVER_MAX = 300 * MB, 10 * MB
AT = re.compile(r'(\d{4}-\d{2}-\d{2})T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', re.A)
BOM = chr(0xfeff)
HASHTAG = re.compile(r'(?:^|\W)(#\w*[^\W\d_]\w*)')


# ---- the text

def _kind(c): return unicodedata.category(c)
def _nfc(s): return unicodedata.normalize('NFC', s)


def title_of(raw): return _nfc(project.project_name(raw))


def caption_of(raw):
    """A caption as it is kept: its line breaks, no other invisible controls, nothing empty round it"""
    lines = re.sub(r'\r\n?', '\n', raw).replace('\t', ' ')
    return _nfc(''.join(c for c in lines if c == '\n' or (_kind(c) != 'Cc' and c != BOM))).strip()


def hashtag_in(caption):
    m = HASHTAG.search(caption)
    return m and m.group(1)


def is_tag(t): return isinstance(t, str) and 1 <= len(t) <= TAG_MAX and _nfc(t) == t and all(c == '_' or _kind(c)[0] in 'LMN' for c in t) and any(_kind(c)[0] == 'L' for c in t)
def _again(tags): return next((t for i, t in enumerate(tags) if project.same_key(t) in map(project.same_key, tags[:i])), None)
def post_text(p): return p['caption'] + '\n\n' + ' '.join('#' + t for t in p['tags'])


def _instant(at): return datetime.datetime.fromisoformat(at.replace('Z', '+00:00'))


def in_order(posts):
    """Still to post first, the newest first; then the posted ones, the latest day first"""
    made = sorted(sorted(posts, key=lambda p: p['id']), key=lambda p: _instant(p['created']), reverse=True)
    return [p for p in made if not p.get('posted')] + sorted((p for p in made if p.get('posted')), key=lambda p: p['posted'], reverse=True)


# ---- the file

def _caption(v): return isinstance(v, str) and 1 <= len(v) <= CAPTION_MAX and caption_of(v) == v and not hashtag_in(v) and not any(_kind(c) == 'Cs' for c in v)
def _name(ends): return lambda v: isinstance(v, str) and bool(re.fullmatch(rf'[a-z0-9][a-z0-9-]*\.(?:{ends})', v))


SCHEMA = {
    'format': Leaf(REQUIRED, '1', lambda v: v == 1 and not isinstance(v, bool), None),
    'id': Leaf(REQUIRED, 'an id: lower case, digits and hyphens', lambda v: isinstance(v, str) and bool(ID.fullmatch(v)), None),
    'title': Leaf(REQUIRED, f'a title on one line, 1 to {TITLE_MAX} characters', lambda v: isinstance(v, str) and 1 <= len(v) <= TITLE_MAX and title_of(v) == v, None),
    'universe': Leaf(None, 'the id of a universe', lambda v: isinstance(v, str) and bool(ID.fullmatch(v)), None),
    'video': Leaf(REQUIRED, 'an mp4 in its folder, by its name', _name('mp4'), None),
    'cover': Leaf(REQUIRED, 'a png or jpg in its folder, by its name', _name('png|jpg'), None),
    'caption': Leaf(REQUIRED, f'a caption of 1 to {CAPTION_MAX} characters without a hashtag', _caption, None),
    'tags': Leaf(REQUIRED, f'exactly {TAGS} tags without #, each once', lambda v: isinstance(v, list) and len(v) == TAGS and all(map(is_tag, v)) and not _again(v), None),
    'created': Leaf(REQUIRED, 'a time, as 2027-01-01T18:40:00+02:00', lambda v: isinstance(v, str) and bool((m := AT.fullmatch(v)) and day(m.group(1))), None),
    'posted': Leaf(None, 'a day, as 2027-01-02', lambda v: bool(day(v)), None),
}


def problems(data, where=None):
    """What keeps a file from being read, one text each"""
    if not isinstance(data, dict): return ['is no post']
    out = []
    walk(data, SCHEMA, '', 'a post', out, 'key', 'every post has one')
    if '_about' in data: out.append('_about: not a key of a post')
    if where and isinstance(data.get('id'), str) and data['id'] != os.path.basename(os.path.dirname(where)): out.append('id: is not the name of its folder')
    return out


def root(): return os.path.join(styles.library_root(), 'posts')
def folder(i): return os.path.join(root(), i)
def file_of(i): return os.path.join(folder(i), FILE)
def _shown(path): return rel(path, styles.STUDIO)


def _read(i):
    """A post with its rev, and its faults. A link is one: what is written through it would land somewhere else"""
    if os.path.islink(folder(i)): return None, ['its folder is a link to another place']
    try:
        with open(file_of(i), 'rb') as fh: raw = fh.read()
        data, faults = parse(raw.decode('utf-8'), problems, file_of(i))
    except FileNotFoundError: return None, [f'has no {FILE}']
    except (OSError, ValueError) as e: return None, [f'cannot be read: {e}']
    return (None, faults) if faults else ({**data, 'rev': hashlib.sha256(raw).hexdigest()[:12]}, [])


def read_posts():
    ids = sorted(d for d in (os.listdir(root()) if os.path.isdir(root()) else ()) if ID.fullmatch(d) and (os.path.isdir(folder(d)) or os.path.islink(folder(d))))
    read = [(i, *_read(i)) for i in ids]
    return in_order([p for _, p, faults in read if not faults]), [(i, faults) for i, _, faults in read if faults]


def one(i):
    """The post of this id"""
    if not ID.fullmatch(i) or not os.path.lexists(folder(i)): raise Missing(f'there is no post {i}: {", ".join(p["id"] for p in read_posts()[0]) or "none is made yet"}')
    p, faults = _read(i)
    if faults: raise Refused(f'refused: {_shown(file_of(i))} cannot be read: {"; ".join(faults)}')
    return p


@contextlib.contextmanager
def _writing():
    """One writer of the posts at a time"""
    try:
        with locked(os.path.join(root(), '')): yield
    except Changed: raise Refused('refused: the posts are being written by somebody else; nothing written, try again') from None


def _dump(p):
    """The file's text, checked once more as the app will read it"""
    data = {k: p[k] for k in SCHEMA if p.get(k) is not None}
    faults = problems(data)
    if faults: raise Refused('\n'.join(f'refused: {f}' for f in faults))
    return json.dumps(data, indent=1, ensure_ascii=False) + '\n'


# ---- what is given

def _title(raw):
    title = title_of(raw)
    if not title: raise Refused(f'refused: "{raw}" is no title')
    if len(title) > TITLE_MAX: raise Refused(f'refused: the title is longer than {TITLE_MAX} characters')
    return title


def _text(raw):
    caption = caption_of(raw)
    if not caption: raise Refused('refused: it needs a caption')
    if len(caption) > CAPTION_MAX: raise Refused(f'refused: the caption has {len(caption):,} characters, and {CAPTION_MAX:,} is the most')
    tag = hashtag_in(caption)
    if tag: raise Refused(f'refused: {tag} is a hashtag in the caption; a post has its {TAGS} tags apart, and no more')
    return caption


def _tags(raw):
    tags = [_nfc(t.lstrip('#')) for t in re.split(r'[\s,]+', raw) if t.lstrip('#')]
    if len(tags) != TAGS: raise Refused(f'refused: a post has exactly {TAGS} tags, and this is {len(tags)}')
    bad = next((t for t in tags if not is_tag(t)), None)
    if bad: raise Refused(f'refused: "{bad}" is no tag: letters, digits and _ only, with a letter in it, up to {TAG_MAX}')
    twice = _again(tags)
    if twice: raise Refused(f'refused: #{twice} is there twice')
    return tags


def _universe(i):
    if i.lower() == 'none': return None
    if i not in [u['id'] for u in worlds.read_universes()[0]]: worlds.one(i)                 # which says why not
    return i


def _posted(raw):
    if raw.lower() == 'none': return None
    if raw.lower() == 'today': return datetime.date.today().isoformat()
    if not day(raw): raise Refused(f'refused: "{raw}" is no day: say it as 2027-01-02, or today')
    return raw


def _source(raw, what, most, ends, kind_of):
    """A file that is given, looked at before anything is made: (its path, the ending it gets)"""
    path = os.path.expanduser(raw)
    if not os.path.isfile(path): raise Refused(f'refused: there is no file {raw}')
    size = os.path.getsize(path)
    if size > most: raise Refused(f'refused: the {what} is larger than {most // MB} MB')
    with open(path, 'rb') as fh: kind = kind_of(fh.read(12), path)
    if not kind: raise Refused(f'refused: a {what} is {ends}')
    return path, kind


def _video(raw): return _source(raw, 'video', VIDEO_MAX, 'an mp4', lambda head, path: '.mp4' if head[4:8] == b'ftyp' and head[8:] != b'qt  ' and path.lower().endswith('.mp4') else None)
def _cover(raw): return _source(raw, 'cover', COVER_MAX, 'a png or jpg', lambda head, _: '.png' if head.startswith(b'\x89PNG\r\n\x1a\n') else '.jpg' if head.startswith(b'\xff\xd8\xff') else None)


def given(title=None, video=None, cover=None, caption=None, tags=None, universe=None, posted=None):
    """What was given, each checked: (the keys of the file, {"video" | "cover": (path, ending)})"""
    rules = ((title, 'title', _title), (caption, 'caption', _text), (tags, 'tags', _tags), (universe, 'universe', _universe), (posted, 'posted', _posted))
    return {k: rule(v) for v, k, rule in rules if v is not None}, {k: rule(v) for v, k, rule in ((video, 'video', _video), (cover, 'cover', _cover)) if v is not None}


def _free(i, what, ending):
    """A name for it that nothing in the post's folder has: the-last-bun.mp4, the-last-bun-2.mp4; the-last-bun-cover.png"""
    stem, n = i + ('-cover' if what == 'cover' else ''), 1
    while os.path.lexists(os.path.join(folder(i), name := f'{stem}{"" if n == 1 else f"-{n}"}{ending}')): n += 1
    return name


# ---- what changes it

def new(i, title, video, cover, caption, tags, universe=None, posted=None):
    if not ID.fullmatch(i): raise Refused(f'refused: "{i}" is no id: lower case, digits and hyphens')
    def is_free():
        if os.path.lexists(folder(i)): raise Refused(f'refused: there is a post {i} already')
    is_free()
    keys, files = given(title, video, cover, caption, tags, universe, posted)
    if not os.path.isdir(os.path.dirname(os.path.abspath(styles.library_root()))): raise Refused(f'refused: the library is not there ({styles.library_root()})')
    os.makedirs(root(), exist_ok=True)
    part = os.path.join(root(), f'.new-{i}-{os.getpid()}')
    os.mkdir(part)
    try:
        names = {what: _free(i, what, ending) for what, (_, ending) in files.items()}
        for what, (path, _) in files.items(): shutil.copyfile(path, os.path.join(part, names[what]))
        write_whole(os.path.join(part, FILE), _dump({'format': 1, 'id': i, **keys, **names, 'created': datetime.datetime.now().astimezone().isoformat(timespec='seconds')}))
        with _writing():
            is_free()
            os.rename(part, folder(i))
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise
    return one(i)


def edit(i, rev=None, **what):
    """A post with what is given in its place, in one write"""
    one(i)
    keys, files = given(**what)
    new_ones = {k: f for k, f in files.items() if not (os.path.isfile(now := os.path.join(folder(i), one(i)[k])) and filecmp.cmp(f[0], now, shallow=False))}
    parts, placed = {k: os.path.join(folder(i), f'.{k}-{os.getpid()}.part') for k in new_ones}, []
    try:
        for k, (path, _) in new_ones.items(): shutil.copyfile(path, parts[k])                # before the lock, since it takes its time
        with _writing():
            p = one(i)
            if rev is not None and rev != p['rev']: raise Refused('refused: it was changed in the meantime')
            names = {k: _free(i, k, ending) for k, (_, ending) in new_ones.items()}
            text = _dump({**p, **keys, **names})
            if text == _dump(p): return p
            for k, name in names.items():
                placed.append(os.path.join(folder(i), name))
                os.rename(parts[k], placed[-1])
            write_whole(file_of(i), text, file_of(i))
            placed.clear()
    finally:
        for left in [*parts.values(), *placed]:
            with contextlib.suppress(FileNotFoundError): os.unlink(left)
    return one(i)


def remove(i):
    if not ID.fullmatch(i) or not os.path.lexists(folder(i)): one(i)
    with _writing():
        to = os.path.join(root(), f'.removed-{i}-{datetime.datetime.now():%Y%m%d-%H%M%S-%f}')
        os.rename(folder(i), to)
    return to


# ---- what is told of one

def _state(p): return p.get('posted') or 'to post'


def about(p):
    """All of one, as data (show --json)"""
    return {k: p.get(k) for k in ('id', 'title', 'universe')} | {k: _shown(os.path.join(folder(p['id']), p[k])) for k in ('video', 'cover')} | {k: p.get(k) for k in ('caption', 'tags', 'created', 'posted', 'rev')} | {'text': post_text(p)}


def _file_line(p, what):
    path = os.path.join(folder(p['id']), p[what])
    return f'  {what}: {_shown(path)} · ' + (f'{os.path.getsize(path) / 1e6:.1f} MB' if os.path.isfile(path) else 'it is missing')


def shown(p):
    return '\n'.join([f'{p["title"]} ({p["id"]})', f'  universe: {p.get("universe") or "none"}', f'  {"posted: " + p["posted"] if p.get("posted") else "to post"}', f'  created: {p["created"]}', _file_line(p, 'video'), _file_line(p, 'cover'),
                      f'  rev: {p["rev"]}', '  the text as it is copied:', '', post_text(p)])


def faults_of(p):
    """What a post names that isn't there"""
    there, broken = worlds.read_universes()
    u = p.get('universe')
    gone = [] if not u or u in [x['id'] for x in there] else [f'universe: {u} cannot be read' if u in dict(broken) else f'universe: there is no universe {u} any more']
    return [f'{k}: {p[k]} is missing' for k in ('video', 'cover') if not os.path.isfile(os.path.join(folder(p['id']), p[k]))] + gone


def left_over():
    """The folders of posts that were never finished: the Mac went off while one was made"""
    return sorted(d for d in (os.listdir(root()) if os.path.isdir(root()) else ()) if d.startswith('.new-'))


def _said(p): return f'ok: {p["title"]} ({p["id"]}): ' + (f'in {p["universe"]}' if p.get('universe') else 'in no universe') + ', ' + (f'posted {p["posted"]}' if p.get('posted') else 'to post')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0].replace('\n', ' '), formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='do', required=True)
    p = sub.add_parser('list', help='a line each, still to post first'); p.add_argument('--universe', help='only this one\'s, or none'); p.add_argument('--json', action='store_true')
    p = sub.add_parser('show', help='all of one'); p.add_argument('id'); p.add_argument('--json', action='store_true')
    for do, needed, say in (('new', True, 'make one'), ('set', False, 'change what is given')):
        p = sub.add_parser(do, help=say); p.add_argument('id'); p.add_argument('--title', required=needed)
        p.add_argument('--video', required=needed, metavar='MP4', help='copied in'); p.add_argument('--cover', required=needed, metavar='PNG|JPG', help='copied in')
        words = p.add_mutually_exclusive_group(required=needed); words.add_argument('--caption', help='without hashtags'); words.add_argument('--caption-file', metavar='TXT', help='the caption from a text file')
        p.add_argument('--tags', required=needed, metavar='"A B C"', help='3, in one argument'); p.add_argument('--universe', metavar='ID', help='a universe, or none'); p.add_argument('--posted', metavar='DAY', help='today, a day as 2027-01-02, or none')
        if not needed: p.add_argument('--rev', help='only when the post is still this one (show has it)')
    p = sub.add_parser('remove', help='put one aside'); p.add_argument('id')
    p = sub.add_parser('check', help='ok, or every fault'); p.add_argument('id', nargs='?')
    A = ap.parse_args()
    try: sys.exit(run(A))
    except Refused as e:
        print(e, file=sys.stderr); sys.exit(2 if isinstance(e, Missing) else 1)
    except (OSError, UnicodeError) as e:
        print(f'refused: could not be written: {getattr(e, "strerror", None) or e}', file=sys.stderr); sys.exit(1)


def _from_file(path):
    try:
        with open(os.path.expanduser(path), encoding='utf-8-sig') as fh: return fh.read()
    except (OSError, ValueError) as e: raise Refused(f'refused: {path} cannot be read: {getattr(e, "strerror", None) or "it is not UTF-8"}') from None


def run(A):
    posts, broken = read_posts() if A.do in ('list', 'check') else ([], [])
    if A.do in ('new', 'set'):
        what = {k: getattr(A, k) for k in ('title', 'video', 'cover', 'tags', 'universe', 'posted')} | {'caption': _from_file(A.caption_file) if A.caption_file is not None else A.caption}
        if A.do == 'set' and all(v is None for v in what.values()): raise Refused('refused: say what to change')
        print(_said(new(A.id, **what) if A.do == 'new' else edit(A.id, A.rev, **what)))
    elif A.do == 'show':
        p = one(A.id)
        print(json.dumps(about(p), indent=1, ensure_ascii=False) if A.json else shown(p))
    elif A.do == 'remove': print(f'removed: {A.id}; its files are in {_shown(remove(A.id))}')
    elif A.do == 'list':
        for i, faults in broken: print(f'{_shown(file_of(i))} cannot be read: {"; ".join(faults)}', file=sys.stderr)
        if A.universe is not None:
            i, there = _universe(A.universe), [u['id'] for u in worlds.read_universes()[0]]
            posts = [p for p in posts if (p.get('universe') if p.get('universe') in there else None) == i]
        print(json.dumps([about(p) for p in posts], indent=1, ensure_ascii=False) if A.json else '\n'.join(f'{p["id"]} · {p["title"]} · {p.get("universe") or "no universe"} · {_state(p)}' for p in posts) or 'no post yet')
    else:
        if A.id and A.id not in [i for i, _ in broken]: one(A.id)
        out = [f'{_shown(file_of(i))}: {f}' for i, faults in [*broken, *((p['id'], faults_of(p)) for p in posts)] if not A.id or i == A.id for f in faults]
        if not A.id: out += [f'{_shown(folder(d))}: left over from a post that was not finished; delete it, unless one is being made right now' for d in left_over()]
        n = 1 if A.id else len(posts)
        print('\n'.join(out) or f'ok: {n} post{"" if n == 1 else "s"}')
        return 1 if out else 0
    return 0


if __name__ == '__main__': main()
