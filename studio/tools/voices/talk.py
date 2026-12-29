"""A talk: the owner tells something on their phone, in parts, and the film comes after (the app's /talk/<slug>). Python's own library
only, so whoever goes on with it runs this anywhere.

    python3 tools/voices/talk.py new --title "How we met" [--ask "Where did it begin?" ...] [--language en|bg] [--slug how-we-met]
        makes assets/talks/<slug>/ with talk.json (title, prompts, language), and prints the page's link. --ask: what to talk about,
        two to four, shown while they record. The folder is named after the day and four letters (2026-12-29-k7qd) and not after the
        title, which can be private: a folder's name stands in logs. --slug: a name of your own.
    python3 tools/voices/talk.py list
        the talks there are, the newest first: title, day, how much of it counts, state, link; and which can't be read.

The rest of the folder is the app's: page.json (the parts and which recording counts), recordings/ (each as it came, never changed or
deleted) and .incoming/ (what is still on its way, or was no recording). src/server/talks/ has how. No link in the folder is followed, by
the app or here, and a file is written whole or not at all."""
import argparse, datetime, json, os, re, secrets, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import record_page

LANGUAGES = ('en', 'bg')            # src/lib/talk.ts LANGUAGES
TITLE, ASK, ASKS = 120, 300, 8      # letters, letters a prompt, prompts


def talks_dir(): return os.path.join(os.environ.get('HARNESS_FILM_REPO') or os.path.dirname(TOOLS), 'assets', 'talks')


LETTERS = 'abcdefghjkmnpqrstuvwxyz23456789'                                    # none that can be taken for another


def name_of(day): return f'{day:%Y-%m-%d}-' + ''.join(secrets.choice(LETTERS) for _ in range(4))       # as the app names one (store.ts nameOf)


class Linked(Exception):
    """A file in a talk's folder that is a link to another place."""


def own(folder, rel):
    """The path of a file in a talk's folder, when neither it nor a folder on the way there is a link."""
    at = folder
    for step in rel.split('/'):
        at = os.path.join(at, step)
        if os.path.islink(at): raise Linked(f'{at} is a link to another place, and that is not followed')
    return at


def whole(folder, rel, text, fresh=False):
    """Written whole or not at all, and on the disk when this returns. fresh: only where there is none."""
    path = own(folder, rel); half = os.path.join(os.path.dirname(path), '.half-' + secrets.token_hex(6))
    fd = os.open(half, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh: fh.write(text); fh.flush(); os.fsync(fh.fileno())
        if fresh and os.path.lexists(path): raise FileExistsError(path)
        os.replace(half, path)
    finally:
        if os.path.lexists(half): os.remove(half)
    fd = os.open(os.path.dirname(path), os.O_RDONLY)
    try: os.fsync(fd)
    except OSError: pass                                                       # a disk that has no such thing
    finally: os.close(fd)


def read_json(folder, rel, default=None):
    """What a file of a talk holds, when it is an object; default when it is not there or does not read."""
    try:
        with open(own(folder, rel), encoding='utf-8', opener=lambda p, how: os.open(p, how | os.O_NOFOLLOW)) as fh: d = json.load(fh)
    except (OSError, ValueError): return default
    return d if isinstance(d, dict) else default


def one_line(s): return ' '.join(s.split())


def new(title, asks, language, slug=None):
    """The new talk's folder."""
    title, asks = one_line(title), [one_line(a) for a in asks if one_line(a)]
    if not title or len(title) > TITLE: sys.exit(f'a title of 1 to {TITLE} letters')
    if len(asks) > ASKS or any(len(a) > ASK for a in asks): sys.exit(f'{ASKS} prompts at most, {ASK} letters each')
    if slug is not None and not re.fullmatch('[a-z0-9][a-z0-9-]{0,80}', slug): sys.exit('--slug: small letters, digits and dashes')
    os.makedirs(talks_dir(), exist_ok=True)
    for _ in range(1000):
        folder = os.path.join(talks_dir(), slug or name_of(datetime.date.today()))
        try: os.mkdir(folder); break                                           # whoever makes the folder has the name
        except FileExistsError:
            if slug: sys.exit(f'there is a talk of that name already: {folder}')
    else: sys.exit('no free name')
    made = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    whole(folder, 'talk.json', json.dumps(dict(version=1, title=title, ask=asks, language=language, made=made), indent=1, ensure_ascii=False) + '\n', fresh=True)
    return folder


def link(slug):
    """(the page's address, whether a phone can open it)"""
    phone = record_page.phone_address()
    return f'{(phone or os.environ.get("HARNESS_URL") or "").rstrip("/")}/talk/{slug}', bool(phone)


def clock(s): return f'{int(s) // 60}:{int(s) % 60:02d}'


def the_list():
    """A line a talk, the newest first; and one for those that can't be read, whatever is wrong with them: none may hide the others."""
    try: slugs = sorted(s for s in os.listdir(talks_dir()) if re.fullmatch('[a-z0-9][a-z0-9-]{0,80}', s))
    except OSError: slugs = []
    good, bad = [], []
    for slug in slugs:
        folder = os.path.join(talks_dir(), slug)
        if os.path.islink(folder) or not os.path.isdir(folder): continue
        try:
            talk = read_json(folder, 'talk.json'); page = read_json(folder, 'page.json', None if os.path.lexists(os.path.join(folder, 'page.json')) else {})
            good.append((str(talk['made']), in_one_line(slug, talk, page)))
        except (Linked, OSError, LookupError, TypeError, ValueError, AttributeError): bad.append(slug)
    return [line for _, line in sorted(good, reverse=True)] + ([f"can't be read, their recordings are safe in the folder: {', '.join(bad)}"] if bad else [])


def in_one_line(slug, talk, page):
    if not isinstance(talk['title'], str) or not isinstance(talk['made'], str): raise TypeError
    parts = [p for p in page.get('parts', []) if not p.get('out')]; seconds = sum(r['seconds'] for p in parts for r in p['recordings'] if r['id'] == p['counts'])
    much = f"{len(parts)} part{'' if len(parts) == 1 else 's'}, {clock(seconds)}" if parts else 'nothing recorded yet'
    return f"{talk['title']} · {talk['made'][:10]} · {much} · {'done' if page.get('done') else 'open'} · {link(slug)[0]}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True)
    mk = sub.add_parser('new', help='make a talk and print its link')
    mk.add_argument('--title', required=True); mk.add_argument('--ask', nargs='+', action='extend', default=[], metavar='PROMPT')
    mk.add_argument('--language', choices=LANGUAGES, default='en'); mk.add_argument('--slug')
    sub.add_parser('list', help='the talks there are')
    A = ap.parse_args()
    if A.do == 'list': print('\n'.join(the_list()) or 'no talk yet'); return
    folder = new(A.title, A.ask, A.language, A.slug); address, phone = link(os.path.basename(folder))
    print(f'{folder}\n{address}')
    if not phone: print('This is no address a phone can open: start the app with "npm run dev:remote" (the app\'s README, Your phone), or put the app\'s own address before it.')


if __name__ == '__main__': main()
