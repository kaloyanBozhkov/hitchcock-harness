"""A talk: the owner tells something on their phone, in parts, and the film comes after (the app's /talk/<slug>). Python's own library
only, so whoever goes on with it runs this anywhere.

    python3 tools/voices/talk.py new --title "How we met" [--ask "Where did it begin?" ...] [--language en|bg] [--slug how-we-met]
        makes assets/talks/<slug>/ with talk.json (title, prompts, language), and prints the page's link. --ask: what to talk about,
        two to four, shown while they record. --slug: the folder's name, when the title's own won't do. A name that is taken is never
        used again: without --slug the next one gets a number.

The rest of the folder is the app's: page.json (the parts and which recording counts), recordings/ (each as it came, never changed or
deleted) and .incoming/ (what is still on its way, or was no recording). src/server/talks/ has how."""
import argparse, datetime, json, os, re, sys, unicodedata
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(TOOLS, 'lib')]
import person, record_page

LANGUAGES = ('en', 'bg')            # src/lib/talk.ts LANGUAGES
TITLE, ASK, ASKS = 120, 300, 8      # letters, letters a prompt, prompts


def talks_dir(): return os.path.join(os.environ.get('HARNESS_FILM_REPO') or os.path.dirname(TOOLS), 'assets', 'talks')


def slug_of(title):
    """As the app makes it (src/lib/newFilm.ts slugOf, of the title in Latin letters)."""
    t = re.sub("['’]", '', re.sub('[\u0300-\u036f]', '', unicodedata.normalize('NFKD', person.latin(title))).lower())
    return re.sub('[^a-z0-9]+', '-', t).strip('-')[:60].rstrip('-') or 'talk'


def one_line(s): return ' '.join(s.split())


def new(title, asks, language, slug=None):
    """The new talk's folder."""
    title, asks = one_line(title), [one_line(a) for a in asks if one_line(a)]
    if not title or len(title) > TITLE: sys.exit(f'a title of 1 to {TITLE} letters')
    if len(asks) > ASKS or any(len(a) > ASK for a in asks): sys.exit(f'{ASKS} prompts at most, {ASK} letters each')
    if slug is not None and not re.fullmatch('[a-z0-9][a-z0-9-]{0,80}', slug): sys.exit('--slug: small letters, digits and dashes')
    os.makedirs(talks_dir(), exist_ok=True); base = slug or slug_of(title)
    for n in range(1, 1000):
        folder = os.path.join(talks_dir(), base if n == 1 else f'{base}-{n}')
        try: os.mkdir(folder); break                                           # whoever makes the folder has the name
        except FileExistsError:
            if slug: sys.exit(f'there is a talk of that name already: {folder}')
    else: sys.exit('no free name')
    made = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    with open(os.path.join(folder, 'talk.json'), 'x', encoding='utf-8') as fh:
        json.dump(dict(version=1, title=title, ask=asks, language=language, made=made), fh, indent=1, ensure_ascii=False); fh.write('\n')
    return folder


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True)
    mk = sub.add_parser('new', help='make a talk and print its link')
    mk.add_argument('--title', required=True); mk.add_argument('--ask', nargs='+', action='extend', default=[], metavar='PROMPT')
    mk.add_argument('--language', choices=LANGUAGES, default='en'); mk.add_argument('--slug')
    A = ap.parse_args()
    folder = new(A.title, A.ask, A.language, A.slug)
    phone = record_page.phone_address()
    print(f'{folder}\n{(phone or os.environ.get("HARNESS_URL") or "").rstrip("/")}/talk/{os.path.basename(folder)}')
    if not phone: print('This is no address a phone can open: start the app with "npm run dev:remote" (the app\'s README, Your phone), or put the app\'s own address before it.')


if __name__ == '__main__': main()
