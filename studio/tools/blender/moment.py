"""Moments: things that worked in a film, found by what they say, to be used again. Look here before an effect is made anew.

    python3 tools/blender/moment.py find "messages pouring in" [--universe <id>]   the best few: what each means, when not, its call with the code's own defaults
    python3 tools/blender/moment.py list [--universe <id>]          all of them, a line each; --universe leaves out what is only for another one
    python3 tools/blender/moment.py show <id>                       one, whole
    python3 tools/blender/moment.py check [<id> …]                  "ok: 6 moments", or every fault, a line each
    python3 tools/blender/moment.py clip <id> --from <video> --at 40.9 --to 45.2 [--top | --down 0.1]
                                                                    cuts its clip out of a finished film, into the library
Exit 0 ok (also when nothing fits), 1 faults or refused, 2 no such moment or universe.

A moment is a card: moments/<id>/card.json in this studio (shipped with the app, which is public: nobody's own things in it), and
<library>/moments/<id>/card.json (your own; it wins by id. The library is style.py's). One of your own may be only for one universe, a page or
a show of yours (universe.py: its list of moments): find, list and show say so. The code it calls stays in the kit
(tools/previz/kit/), and check holds the card against it: a card names no function and no knob that isn't there. The clip is only in the
library: <library>/moments/<id>/clip.mp4, 4:5, with clip.json beside it. How a card is written: tools/blender/README.md, Moments.

    words(text) -> [str]                       a text as it is searched: no small words, no ends (src/lib/momentSearch.ts does the same;
                                               moments/search-cases.json holds both to it. Whole words only: the page alone finds
                                               one that is half typed, too)
    find(text, cards) -> [(points, card)]      the best first
    cards(roots) -> ({id: (card, folder)}, [faults])   a card that can't be read is a fault, and nothing else; roots: where from (the shipped ones and your own)
    kit() -> {name: [(where, {argument: default as it is written}, what it takes besides (Rest), is a method)]}     by reading the files: Blender isn't needed
    whose(all_) -> {id: universe}              the one a moment of your own is only for
    problems(card, all_) -> [str]
    private(card) -> [(where, name)]           names that are the owner's alone: a shipped card has none
Standard library only. Tested by tools/blender/test_moment.py and the app's scripts/blender-moments-test.ts."""
import argparse, ast, collections, datetime, functools, json, os, re, shutil, subprocess, sys, unicodedata

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style as styles, universe as worlds

SHIPPED = os.path.join(styles.STUDIO, 'moments')
KIT = os.path.join(styles.STUDIO, 'tools', 'previz', 'kit')
ID = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*')
SMALL = set('a an and are as at be but by for from has have i in is it its me my of on one or she he so some somebody someone something that the their '
            'them then there they thing things this to too up us was we what when who will with you your'.split())
POINTS = (('means', 3), ('says', 3), ('name', 2), ('when', 1))
FEW = 3                                                 # find shows so many
SIZE, LONGEST, FREE = (432, 540), {'effect': 6.0, 'story': 8.0}, 2e9
CODE = re.compile(r'\w+(_\w+)+|\w+\(|[=/\\]|\bNone\b')              # what whoever looks for a moment should not have to read
MADE_ONCE = 'Made for one film so far: there is no call yet.'
ONE_WORD = ' (one word: when the card only means the word, leave it)'
NOTHING = 'Nothing fits. Make it new, and say so in the plan.'


# ---- finding one by what it says

def stem(w):
    for end in ('ing', 'ed'):
        if w.endswith(end) and len(w) - len(end) >= 3:
            w = w[:-len(end)]; w = w[:-1] if w[-1] == w[-2] and w[-1] not in 'aeiou' else w; break
    else: w = w[:-2] if re.search(r'(s|x|z|ch|sh)es$', w) else w[:-1] if len(w) > 3 and w.endswith('s') and not w.endswith('ss') else w
    return w[:-1] if w.endswith('e') else w


def words(text):
    plain = ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if not unicodedata.combining(c))
    return list(dict.fromkeys(stem(w) for w in re.findall(r'[^\W_]+', plain) if len(w) > 1 and w not in SMALL))


def find(text, cards):
    want = words(text); out = []
    for card in cards:
        there = [(n, set(words(' '.join(card[k]) if isinstance(card[k], list) else card[k]))) for k, n in POINTS]
        got = [next((n for n, ws in there if w in ws), 0) for w in want]
        if not text.strip() or want and 2 * sum(map(bool, got)) >= len(want): out.append((sum(got), card))
    return sorted(out, key=lambda x: (-x[0], x[1]['id']))


# ---- the cards

def library_dir(): return os.path.join(styles.library_root(), 'moments')


def cards(roots=None):
    out, faults = {}, []
    for root in roots or (SHIPPED, library_dir()):
        for d in sorted(os.listdir(root)) if os.path.isdir(root) else ():
            p = os.path.join(root, d, 'card.json')
            if not os.path.isfile(p): continue                                 # a clip alone, of a shipped one
            try:
                with open(p, encoding='utf-8') as fh: card = json.load(fh)
            except (OSError, ValueError) as e: faults.append(f'{p}: does not read: {e}'); continue
            bad = shape(card, d)
            if bad: faults += [f'{p}: {b}' for b in bad]; continue
            out[d] = card, os.path.dirname(p)
    return out, faults


def whose(all_):
    """{a moment: the universe it is only for}. Only your own are on such a list: a shipped one is for everybody"""
    mine = library_dir() + os.sep
    return {m: u for u in worlds.read_universes()[0] for m in u['moments'] if m in all_ and all_[m][1].startswith(mine)}


def shape(card, folder):
    """What is wrong with a card by itself, and keeps it from being shown."""
    if not isinstance(card, dict): return ['is no card']
    text = lambda v: isinstance(v, str) and v.strip(); texts = lambda v: isinstance(v, list) and v and all(map(text, v)); out = []
    span = lambda v: isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v) and 0 < v[0] <= v[1]
    def want(key, ok, what, needed=True):
        if key not in card and not needed: return
        if not ok(card.get(key)): out.append(f'{key}: {what}')
    want('format', lambda v: v == 1, 'is 1'); want('id', lambda v: isinstance(v, str) and ID.fullmatch(v) and v == folder, f'is the name of its folder, {folder}: small letters, digits and hyphens')
    want('kind', lambda v: v in ('effect', 'story'), 'is effect or story'); want('says', texts, 'is a list of phrases'); want('seconds', span, 'is [the least, the most]')
    for k in ('name', 'means', 'when', 'not'): want(k, text, 'is a text')
    for k in ('use', 'build', 'sound'): want(k, text, 'is a text', False)
    for k in ('needs', 'goes_with'): want(k, lambda v: v == [] or texts(v), 'is a list of texts', False)
    want('knobs', lambda v: isinstance(v, list) and all(isinstance(k, dict) and set(k) == {'name', 'does'} and all(map(text, k.values())) for k in v), 'is a list of {name, does}', False)
    want('beats', lambda v: isinstance(v, list) and v and all(isinstance(b, dict) and text(b.get('what')) and span(b.get('seconds')) and set(b) <= {'what', 'seconds', 'moment'} for b in v), 'is a list of {what, seconds, moment}', card.get('kind') == 'story')
    if card.get('kind') == 'story' and ('use' in card or 'knobs' in card): out.append('a story has beats, and no use or knobs')
    if card.get('kind') == 'effect' and 'beats' in card: out.append('an effect has no beats')
    more = set(card) - {'format', 'id', 'name', 'kind', 'means', 'says', 'when', 'not', 'use', 'knobs', 'build', 'beats', 'seconds', 'sound', 'needs', 'goes_with'}
    return out + ([f'{", ".join(sorted(more))}: no part of a card'] if more else [])


def own_names():
    """What is the owner's alone and never goes out with the app: their characters, their universes with the names they had, their films by the folder (of two words and more: one can be any
    word), and what stands in <library>/moments/private.txt, a line each: a part of a longer name, a nickname, a title that isn't its folder's"""
    lib = styles.library_root(); out = []
    for d in sorted(os.listdir(os.path.join(lib, 'models'))) if os.path.isdir(os.path.join(lib, 'models')) else ():
        try:
            with open(os.path.join(lib, 'models', d, 'meta.json'), encoding='utf-8') as fh: out += [d, str(json.load(fh).get('name') or '')]
        except (OSError, ValueError, AttributeError): out.append(d)
    universes, broken = worlds.read_universes()
    out += [x for u in universes for x in (u['id'], u['name'], *u['was'])] + [i for i, _ in broken]
    for films in dict.fromkeys(os.path.join(os.path.expanduser(r), 'films') for r in (os.path.dirname(lib), os.environ.get('HARNESS_DRIVE_ROOT') or os.path.join(styles.STUDIO, 'assets'))):
        out += [d for d in (sorted(os.listdir(films)) if os.path.isdir(films) else ()) if '-' in d]
    try:
        with open(os.path.join(lib, 'moments', 'private.txt'), encoding='utf-8') as fh: out += fh.read().split('\n')
    except OSError: pass
    return list(dict.fromkeys(w for w in (' '.join(re.findall(r'\w+', x.lower())) for x in out) if len(w) > 2))


def private(card):
    """[(where, the name)] of what is the owner's alone in a card"""
    def said(v, at=''):
        if isinstance(v, str): yield at, ' ' + ' '.join(re.findall(r'\w+', v.lower())) + ' '
        for k, x in v.items() if isinstance(v, dict) else enumerate(v) if isinstance(v, list) else (): yield from said(x, at or str(k))
    names = own_names(); return [(at, n) for at, text in said(card) for n in names if f' {n} ' in text]


# ---- the code, as it is

# places: how many arguments it takes without a name (None: any number); more: it takes others by name; to: the calls it hands those on to,
# as (function, the ones it gives itself, how many without a name)
Rest = collections.namedtuple('Rest', 'places more to')


@functools.cache
def kit():
    out = {}
    def add(f, where, values, method):
        a = f.args; names = [x.arg for x in a.posonlyargs + a.args]; late = dict(zip(names[len(names) - len(a.defaults):], a.defaults)); late.update({x.arg: d for x, d in zip(a.kwonlyargs, a.kw_defaults) if d is not None})
        said = lambda d: ast.unparse(values.get(d.id, d) if isinstance(d, ast.Name) else d)
        to = [(c.func.id, [k.arg for k in c.keywords if k.arg], len(c.args)) for c in ast.walk(f) if a.kwarg and isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and any(k.arg is None and isinstance(k.value, ast.Name) and k.value.id == a.kwarg.arg for k in c.keywords)]
        names = names[1:] if method else names
        out.setdefault(f.name, []).append((where, {n: said(late[n]) if n in late else None for n in names + [x.arg for x in a.kwonlyargs]}, Rest(None if a.vararg else len(names), a.kwarg is not None, to), method))
    for name in sorted(os.listdir(KIT)):
        if not name.endswith('.py'): continue
        with open(os.path.join(KIT, name), encoding='utf-8') as fh: tree = ast.parse(fh.read())
        values = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name) and isinstance(n.value, ast.Constant)}
        for n in tree.body:
            if isinstance(n, ast.FunctionDef): add(n, name, values, False)
            elif isinstance(n, ast.ClassDef):
                for m in n.body:
                    if isinstance(m, ast.FunctionDef): add(m, f'{name} {n.name}', values, True)
    return out


def calls(use):
    """[(a function's name, is it a method, the arguments it is given by name, how many without a name, are there others by * or **)] of a card's call, in its order"""
    out = []
    for n in ast.walk(ast.parse(use)):
        if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute)):
            method = isinstance(n.func, ast.Attribute); out.append((n.lineno, n.col_offset, n.func.attr if method else n.func.id, method, [k.arg for k in n.keywords if k.arg], len([a for a in n.args if not isinstance(a, ast.Starred)]), any(isinstance(a, ast.Starred) for a in n.args) or any(k.arg is None for k in n.keywords)))
    return [c[2:] for c in sorted(out)]


def takes_besides(rest):
    """{name: its default} of what a function takes by handing it on; None when it doesn't say to whom"""
    out = {}
    for name, given, n in rest.to:
        for _, args, its, _ in of_kit(name, False): out = {**((its.more and takes_besides(its)) or {}), **{a: args[a] for a in list(args)[n:] if a not in given}, **out}
    return out or None


def misfit(function, given, n, others):
    """What keeps a call from running, one text each: Python would say it only while the scene is built"""
    _, args, rest, _ = function; names = list(args); placed = names[:n] if rest.places is None else names[:min(n, rest.places)]; besides = takes_besides(rest) if rest.more else {}
    out = [f'{n} are given without a name'] if rest.places is not None and n > rest.places else []
    out += [f'there is no {g}' for g in given if g not in args and besides is not None and g not in besides]
    out += [f'{g} is given twice' for g in given if g in placed]
    return out + [f'{a} is missing' for a in names if args[a] is None and a not in placed and a not in given and not others]


def all_of(function):
    """({every name it takes: its default}, may there be others that nobody can tell from here)"""
    _, args, rest, _ = function; besides = takes_besides(rest) if rest.more else {}
    return {**(besides or {}), **args}, besides is None


def of_kit(name, method): return [k for k in kit().get(name, []) if k[3] == method]


def knobs(card):
    """[(knob, what it does, its default, or None where it has to be given)] by the code; a knob that is nowhere has no default either"""
    called = [f for name, method, *_ in (calls(card['use']) if 'use' in card else ()) for f in of_kit(name, method)]
    return [(k['name'], k['does'], next((a[k['name']] for a, _ in map(all_of, called) if k['name'] in a), None)) for k in card.get('knobs', [])]


def problems(card, all_):
    plain = [(k, t) for k in ('name', 'means', 'when', 'not', 'sound', 'says', 'needs') for t in ([card[k]] if isinstance(card.get(k), str) else card.get(k, []))] + [(f'knobs: {k["name"]}', k['does']) for k in card.get('knobs', [])] + [('beats', b['what']) for b in card.get('beats', [])]
    out = [f'{k}: "{CODE.search(t)[0]}" is code: say it in plain words, and the rest in build' for k, t in plain if CODE.search(t)]
    out += [f'goes_with: there is no moment {m}' for m in card.get('goes_with', []) if m not in all_ or m == card['id']]
    out += [f'beats: there is no moment {b["moment"]}' for b in card.get('beats', []) if 'moment' in b and b['moment'] not in all_]
    if all_.get(card['id'], (0, ''))[1].startswith(SHIPPED + os.sep): out += [f'{at}: "{name}" is a name of your own{"" if " " in name else ONE_WORD}, and this card goes out with the app' for at, name in private(card)]
    if 'use' not in card: return out + (['knobs: there is no use that takes them'] if card.get('knobs') else [])
    try: called = calls(card['use'])
    except SyntaxError as e: return out + [f'use: is no Python: {e.msg} in line {e.lineno}']
    if not called: out.append('use: calls nothing')
    known = []
    for name, method, given, n, others in called:
        there = of_kit(name, method)
        if not there: out.append(f'use: the kit has no {"method " if method else ""}{name}()'); continue
        known += there
        wrong = [misfit(f, given, n, others) for f in there]
        if all(wrong): out.append(f'use: {name}() takes {", ".join(there[0][1])}; {"; ".join(wrong[0])}')
    return out + [f'knobs: {k["name"]}: nothing in use has it' for k in card.get('knobs', []) if not any(k['name'] in args or others for args, others in map(all_of, known))]


# ---- shown

def clip_of(card):
    p = os.path.join(library_dir(), card['id'], 'clip.mp4')
    return p if os.path.isfile(p) else None


def seconds(v): return f'{v[0]:g} s' if v[0] == v[1] else f'{v[0]:g} to {v[1]:g} s'


def shown(card, only=None, whole=False):
    out = [f'{card["id"]} · {card["name"]}', *([f'  only for: {only["name"]}'] if only else []), f'  means: {card["means"]}', f'  when: {card["when"]}', f'  not: {card["not"]}']
    if card['kind'] == 'story': out += ['  beats:'] + [f'    {seconds(b["seconds"])}: {b["what"]}' + (f'  ({b["moment"]})' if 'moment' in b else '') for b in card['beats']]
    elif 'use' in card:
        out += ['  use:'] + [f'    {l}' for l in card['use'].split('\n')] + ['  what can be changed:'] * bool(card.get('knobs'))
        out += [f'    {name}' + (f' = {default}' if default is not None else '') + f': {does}' for name, does, default in knobs(card)]
    else: out.append(f'  {MADE_ONCE}')
    if 'build' in card: out.append(f'  to build it: {card["build"]}')
    out.append(f'  how long: {seconds(card["seconds"])}' + (f' · sound: {card["sound"]}' if 'sound' in card else ''))
    if card.get('needs'): out.append(f'  needs: {", ".join(card["needs"])}')
    if card.get('goes_with'): out.append(f'  goes with: {", ".join(card["goes_with"])}')
    if whole: out.append(f'  says: {"; ".join(card["says"])}')
    return '\n'.join(out + [f'  clip: {clip_of(card) or "none here"}'])


# ---- a clip, out of a finished film

def ff(name): return os.environ.get('HARNESS_' + name.upper()) or name


def clip(card, video, start, end, down):
    """Cuts it, whole or not at all; (its path, how long it is). down: how far down the picture the 4:5 part begins, 0 at the top, 1 at the bottom."""
    if not os.path.isfile(video): sys.exit(f'there is no video {video}')
    folder = os.path.join(library_dir(), card['id'])
    if os.path.realpath(folder) != os.path.join(os.path.realpath(styles.library_root()), 'moments', card['id']): sys.exit(f'{folder} is a link to another place: nothing is written there')
    r = subprocess.run([ff('ffprobe'), '-v', 'error', '-show_entries', 'stream=codec_type,width,height,avg_frame_rate:format=duration', '-of', 'json', video], capture_output=True, text=True); info = json.loads(r.stdout or '{}')
    pic = next((s for s in info.get('streams', []) if s['codec_type'] == 'video'), None)
    if not pic: sys.exit(f'{os.path.basename(video)} is no video')
    a, _, b = pic.get('avg_frame_rate', '').partition('/')
    try: long, fps = float(info['format']['duration']), float(a) / float(b or 1)
    except (KeyError, ValueError, ZeroDivisionError): long = fps = 0
    if not (long > 0 and fps > 0): sys.exit(f'{os.path.basename(video)} is no film that a clip can be cut from: a picture, a sound, or a video that does not say how long it is')
    end = min(end, long) if end <= long + 0.1 else end; most = LONGEST[card['kind']]
    if not 0 <= start < end <= long: sys.exit(f'--at and --to are seconds of the video, 0 to {long:.2f}, the first one smaller')
    if not 0.5 <= end - start <= most + 1e-6: sys.exit(f'a clip is 0.5 to {most:g} s long, and this is {end - start:.2f}')
    # by whole frames, or the last one is the first of the next shot: from is the first that is in it, to the first that isn't
    first, n = round(start * fps), max(1, round(end * fps) - round(start * fps)); start, end = first / fps, (first + n) / fps
    root = folder
    while not os.path.isdir(root): root = os.path.dirname(root)
    if shutil.disk_usage(root).free < FREE: sys.exit('less than 2 GB are free: no clip is made')
    w, h = pic['width'], pic['height']; cw, ch = (w, w * SIZE[1] / SIZE[0]) if w * SIZE[1] <= h * SIZE[0] else (h * SIZE[0] / SIZE[1], h); even = lambda v: 2 * int(v / 2 + 1e-6)
    sound = any(s['codec_type'] == 'audio' for s in info['streams']); os.makedirs(folder, exist_ok=True); half = os.path.join(folder, f'.clip-{os.getpid()}.mp4')
    try:
        subprocess.run([ff('ffmpeg'), '-y', '-v', 'error', '-nostdin', '-ss', f'{max(0.0, start - 0.4 / fps):.4f}', '-i', video, '-t', f'{end - start:.4f}', '-map', '0:v:0', '-frames:v', str(n), '-r', pic['avg_frame_rate'], *(['-map', '0:a:0', '-c:a', 'aac', '-b:a', '96k', '-ac', '2'] if sound else []),
                        '-vf', f'crop={even(cw)}:{even(ch)}:{even((w - cw) / 2)}:{even((h - ch) * down)},scale={SIZE[0]}:{SIZE[1]}:flags=lanczos,setsar=1', '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-pix_fmt', 'yuv420p', '-map_metadata', '-1', '-movflags', '+faststart', half], check=True)
        with open(half + '.json', 'w', encoding='utf-8') as fh:
            json.dump({'format': 1, 'from': 'film', 'video': os.path.basename(video), 'at': [round(start, 3), round(end, 3)], 'seconds': round(end - start, 3), 'sound': sound, 'made': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')}, fh, indent=1, ensure_ascii=False)
        os.replace(half, os.path.join(folder, 'clip.mp4')); os.replace(half + '.json', os.path.join(folder, 'clip.json'))
    except subprocess.CalledProcessError: sys.exit('ffmpeg could not cut it: the clip that was there stays')
    finally:
        for p in (half, half + '.json'):
            if os.path.exists(p): os.remove(p)
    return os.path.join(folder, 'clip.mp4'), end - start


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='do', required=True)
    fi = sub.add_parser('find', help='the best few for what it should say'); fi.add_argument('text', nargs='+'); li = sub.add_parser('list', help='all of them, a line each'); sub.add_parser('show', help='one, whole').add_argument('id')
    sub.add_parser('check', help='every card against the kit').add_argument('id', nargs='*'); cl = sub.add_parser('clip', help='cuts a clip out of a finished film'); cl.add_argument('id'); cl.add_argument('--from', dest='video', required=True, metavar='VIDEO')
    cl.add_argument('--at', type=float, required=True); cl.add_argument('--to', type=float, required=True); where = cl.add_mutually_exclusive_group(); where.add_argument('--top', action='store_true', help='the top of an upright picture, without its captions'); where.add_argument('--down', type=float, default=0.5, metavar='0-1', help='how far down the picture it begins (0.5: the middle)')
    for p in (fi, li): p.add_argument('--universe', metavar='ID', help='the one it is for: what is only for another one is left out')
    A = ap.parse_args(); all_, faults = cards(); asked = A.id if isinstance(getattr(A, 'id', None), list) else [A.id] if getattr(A, 'id', None) is not None else []
    if A.do != 'check': [print(f, file=sys.stderr) for f in faults]
    for i in asked:
        if i in all_: continue
        its = [f for f in faults if f'{os.sep}{i}{os.sep}card.json: ' in f]
        if its and A.do == 'check': print('\n'.join(its)); sys.exit(1)
        if not its: print(f'there is no moment {i}: {", ".join(sorted(all_))}', file=sys.stderr)
        sys.exit(2)
    only = whose(all_) if A.do in ('find', 'list', 'show') else {}
    if A.do != 'clip': [print(f'{worlds.file_of(i)} cannot be read: {"; ".join(why)}' + ('; its names are not looked for in the cards' if A.do == 'check' else ''), file=sys.stderr) for i, why in worlds.read_universes()[1]]      # what is only for that one is not known, nor what it was called
    if getattr(A, 'universe', None) is not None:
        try: here = worlds.one(A.universe)['id']
        except worlds.Refused as e: print(e, file=sys.stderr); sys.exit(2 if isinstance(e, worlds.Missing) else 1)
        all_ = {i: v for i, v in all_.items() if i not in only or only[i]['id'] == here}
    if A.do == 'find': print('\n\n'.join(shown(c, only.get(c['id'])) for _, c in find(' '.join(A.text), [c for c, _ in all_.values()])[:FEW]) or NOTHING)
    elif A.do == 'list': print('\n'.join(f'{i}: {c["means"]}' + ('' if c['kind'] == 'story' or 'use' in c else '  (made for one film so far)') + (f'  (only for: {only[i]["name"]})' if i in only else '') for i, (c, _) in sorted(all_.items())) or 'no moment yet')
    elif A.do == 'show': print(shown(all_[A.id][0], only.get(A.id), whole=True))
    elif A.do == 'clip':
        if not 0 <= A.down <= 1: sys.exit('--down is 0 to 1')
        p, long = clip(all_[A.id][0], A.video, A.at, A.to, 0.0 if A.top else A.down); print(f'{p} · {long:.1f} s · {os.path.getsize(p) / 1e6:.2f} MB')
    else:
        # what goes out has to hold by itself: also a card that one of your own stands in for, and without a moment that only you have
        ships = cards((SHIPPED,))[0]; own = {i: v for i, v in all_.items() if i not in ships or v[1] != ships[i][1]}
        out = ([] if asked else faults) + [f'{os.path.join(d, "card.json")}: {p}' for these, beside in ((ships, ships), (own, all_)) for i, (c, d) in sorted(these.items()) if not asked or i in asked for p in problems(c, beside)]
        print('\n'.join(out) or f'ok: {len(asked or all_)} moment{"" if len(asked or all_) == 1 else "s"}'); sys.exit(1 if out else 0)


if __name__ == '__main__': main()
