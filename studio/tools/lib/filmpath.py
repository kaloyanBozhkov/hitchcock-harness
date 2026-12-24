"""Find a film folder: --film PATH or NAME (a name under the studio's assets/films/), else $FILM, else the film
folder the working directory sits in (assets/films/<film>/...). Shared by the tools/release scripts and
tools/blender/dialogue.py. location_dir(film, "L01", "bakery"): a location's folder in it, and next_round(folder): that
location's next round of pictures (tools/blender/photo.py, place.py)."""
import os, re, sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILMS = os.path.join(REPO, 'assets', 'films')


def film_dir(arg=None, who='script', required=True):
    cand = arg or os.environ.get('FILM')
    if cand:
        p = os.path.abspath(os.path.expanduser(cand))
        if os.path.isdir(p):
            return p
        q = os.path.join(FILMS, cand)
        if os.path.isdir(q):
            return q
        sys.exit(f'{who}: no film folder "{cand}" (looked at {p} and {q})')
    d = os.getcwd()
    while True:
        if os.path.basename(os.path.dirname(d)) == 'films':
            return d
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    if required:
        sys.exit(f'{who}: give --film <path, or a name under {FILMS}>, set FILM, or run it from inside the film folder')
    return None


def location_dir(film, lid, name=None):
    """locations/<LID>-<name> of the film, the one there or a new one (made); ValueError, in one line, when it cannot be"""
    if not re.fullmatch(r'L\d+', lid):
        raise ValueError(f'a location\'s id is as L01 (got {lid})')
    root = os.path.join(film, 'locations')
    there = sorted(d for d in (os.listdir(root) if os.path.isdir(root) else ()) if d.startswith(lid + '-') and os.path.isdir(os.path.join(root, d)))
    slug = there[0] if there else re.sub(r'[^a-z0-9]+', '-', (name or '').lower()).strip('-')
    if not slug:
        raise ValueError(f'{lid} is a new location: say its name, as bakery')
    d = os.path.join(root, slug if there else f'{lid}-{slug}')
    if not os.path.realpath(d).startswith(os.path.realpath(film) + os.sep):
        raise ValueError(f'{os.path.relpath(d, film)} is a link out of the film: nothing is written there')
    os.makedirs(d, exist_ok=True)
    return d


def next_round(folder):
    """a new round of pictures in a location's folder, made: (r<n>'s path, its name). Two at once never get the same one"""
    n = 1 + max((int(m.group(1)) for d in os.listdir(folder) for m in [re.match(r'r(\d+)', d)] if m), default=0)
    while True:
        try:
            os.mkdir(os.path.join(folder, f'r{n}'))
            return os.path.join(folder, f'r{n}'), f'r{n}'
        except FileExistsError:
            n += 1
