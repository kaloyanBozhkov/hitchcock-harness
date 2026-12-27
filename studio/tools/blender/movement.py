"""The movement library (#175): a movement by name that any person can play (kit/movements.py: play()), as data.

    .venv/bin/python tools/blender/movement.py check <name | path>
    .venv/bin/python tools/blender/movement.py use <name> --film <film> [--replace]

check prints "ok: wave v1 (<file>)", or every problem, one "<file>: <key>: <problem>" line each.
use copies a movement into the film as $FILM/previz/movements/<name>.json, the only place play() reads, and notes in it where it
came from (copied: {"from": "library:wave@v2", "sha1": ...}). A film keeps its copy: a later version in the library changes
nothing in it, and a copy that differs is refused; --replace takes the library's.
Exit 0 ok, 1 problems or refused, 2 no such movement (or no film).

Where they live: movements/<name>/<name>.json in this studio (shipped with the app, which is public: ours or CC0 only), and
<library>/movements/<name>/v<n>/<name>.json (your own, its newest version; the library is style.py's). The library wins by name.
The file, with an example of every part: tools/blender/README.md, Movements.

    slug(name) -> str                          'High five' as a file's name: high-five
    problems(data, where=None) -> [str]        every problem, "<key>: <problem>"; where: the file, named as its movement
    read(path) -> (data, [problems])           a movement's file, read and checked
    find(name), known()                        a movement's (file, where from), None without one; every name there is, as words
    film_file(film, name) -> path              the film's own copy
    use(film, name, replace=False) -> (status, message)    written, same, replaced, refused or missing
    digest(data), origin(data) -> str          its sha1, without the note of where it came from; "library:wave@v2", or "film"
                                               for one made in the film or changed there
Standard library only. Tested by tools/blender/test_movement.py and the app's scripts/blender-movements-test.ts."""
import argparse, hashlib, json, math, os, re, sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model as models, style as styles
from schema import Leaf, REQUIRED, flag, got, integer, is_num, number, one_of, or_null, read as _read, rel, walk, write_whole

SHIPPED = os.path.join(styles.STUDIO, 'movements')
NAME = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
VERSION = re.compile(r'^v([1-9]\d*)$')
BODY = ('upper', 'whole', 'either')                     # what it moves; either: a whole one that can be played as its upper half too
PLACES = ('mouth', 'brow', 'cheek', 'chest', 'belly', 'side', 'hip', 'thigh', 'other hand', 'floor', 'prop', "partner's hand", "partner's back")
NEEDS = ('chair', 'table', 'prop', 'partner', 'floor')
MOODS = tuple(styles.DEFAULT_MOODS)                     # what a face can feel (kit/moods.py)
FORMAT = 1                                              # of the file: a change that gives a key another meaning takes the next one
FAR = 1.0                                               # arms: no hand gets farther from its shoulder
LEAST = 0.1                                             # and none is at the shoulder itself
EXIT = {'written': 0, 'same': 0, 'replaced': 0, 'refused': 1, 'missing': 2}


def _point(default, most, unit):
    return Leaf(default, f'[outward, forward, up], three numbers from {-most:g} to {most:g} ({unit})',
                lambda v: isinstance(v, list) and len(v) == 3 and all(is_num(c) and abs(c) <= most for c in v), None)


def _list(want, ok, default=()):
    return Leaf(default, want, lambda v: isinstance(v, list) and all(map(ok, v)), None)


def _number(v): return is_num(v) and math.isfinite(v)
def _span(v): return isinstance(v, list) and len(v) == 2 and all(map(_number, v)) and 0 <= v[0] < v[1]


# What a moment says of each part of the body. Left and right are said as outward (from the middle, on the hand's own side), so
# a movement is mirrored without being changed. Degrees but where a unit is given
ANGLES = {'lean': number(0, -120, 120), 'turn': number(0, -1080, 1080), 'tilt': number(0, -90, 90)}
HAND = {
    'at': _point(None, 1.5, 'arm lengths from the shoulder'),       # the fingertips' place in the air ...
    'on': one_of(None, *PLACES),                                    # ... or what it touches
    'off': _point(None, 1.0, 'arm lengths from the place it is on'),
    'with': one_of('palm', 'palm', 'fingers', 'prop'),              # what of it touches: a cup's rim, not the hand, gets to the mouth
    'elbow': _point(None, 2.0, 'arm lengths from the shoulder, where the elbow points'),
    'palm': _point(None, 1.0, 'the way the palm faces'),            # left out: as the arm turns it
    'wrist': number(0, 0, 2),                                       # 0 as the arm bends it, 1 the fingers up
    'tip': number(0, -180, 180),                                    # a held thing stays upright: this far tipped to the face
}
FOOT = {'at': _point([0, 0, 0], 3, 'leg lengths from where it stood'), 'pitch': number(0, -90, 90), 'turn': number(0, -180, 180), 'knee': _point(None, 2.0, 'leg lengths from the hip, where the knee points')}
PARTS = {
    'hand': HAND, 'other': HAND,
    'spine': ANGLES,
    'head': {'nod': number(0, -60, 60), 'turn': number(0, -80, 80), 'tilt': number(0, -45, 45), 'own': flag(False)},
    'hips': {'at': _point([0, 0, 0], 3, 'leg lengths from where they were'), **ANGLES},
    'foot': FOOT, 'other foot': FOOT,
}
LEGS = ('hips', 'foot', 'other foot')
HANDS = ('hand', 'other')
HOLD = {'hand': one_of('hand', *HANDS), 'from': or_null(number(None, 0, 600)), 'to': or_null(number(None, 0, 600))}
FEEL = {'mood': one_of(REQUIRED, *MOODS), 'much': number(1.0, 0, 1)}
ROLE = {                                                # what one person does: the movement's own, and its partner's
    'moments': Leaf(REQUIRED, 'a list of one moment or more', lambda v: isinstance(v, list) and len(v) > 0, None),
    'short': Leaf(None, 'null, or other moments, for a body that cannot reach', lambda v: v is None or isinstance(v, list) and len(v) > 0, None),
    'long': Leaf(None, 'null, or other moments, for a long head: a snout or a beak', lambda v: v is None or isinstance(v, list) and len(v) > 0, None),
    'holds': _list('a list of {hand, from, to}: when a hand takes the prop and lets it go', lambda v: isinstance(v, dict)),
    'air': _list('a list of [from, to] in seconds: no foot on the floor', _span),
    'feel': Leaf(None, 'null, or what its face shows meanwhile: {mood, much}', lambda v: v is None or isinstance(v, dict), None),
}
SCHEMA = {
    'format': Leaf(REQUIRED, f'{FORMAT}, the kind of file this tool reads (a newer one needs a newer app)', lambda v: v == FORMAT and not isinstance(v, bool), None),
    'name': Leaf(REQUIRED, 'a movement\'s name (lower case, digits and hyphens)', lambda v: isinstance(v, str) and bool(NAME.match(v)), None),
    'version': integer(REQUIRED, 1),
    'words': _list('a list of words it is asked for by', lambda v: isinstance(v, str) and bool(v)),
    'length': number(REQUIRED, 0.2, 60),
    'loop': Leaf(None, 'null, or [from, to] in seconds: the stretch that may repeat', lambda v: v is None or _span(v), None),
    'in': number(0.25, 0.05, 3), 'out': number(0.35, 0.05, 3),
    'body': one_of(REQUIRED, *BODY),
    'needs': _list('a list of ' + ', '.join(NEEDS), lambda v: v in NEEDS),
    **ROLE,
    'partner': Leaf(None, 'null, or what the second person does: ' + ', '.join(ROLE), lambda v: v is None or isinstance(v, dict), None),
    'provenance': Leaf(REQUIRED, 'an object with kind and its keys', lambda v: isinstance(v, dict), None),
    'copied': Leaf(None, '{from, sha1}, written by movement.py use', lambda v: isinstance(v, dict) and all(isinstance(v.get(k), str) for k in ('from', 'sha1')), None),
}


class NoMovement(Exception):
    """A movement that is not there or cannot be used: its problems, one per line."""


def slug(name):
    return re.sub(r'[\s_-]+', '-', str(name).strip().lower())


def _moments(ms, data, path, out):
    """a list of moments: each one's parts, in the order of time, inside the movement"""
    length, last, seen = data.get('length'), None, set()
    for i, m in enumerate(ms, 1):
        at = f'{path} {i}'
        if not isinstance(m, dict): out.append(f'{at}: an object with t and what the body does then (got {got(m)})'); continue
        t = m.get('t')
        if not _number(t) or t < 0: out.append(f'{at}.t: ' + ('missing (every moment has its time, in seconds)' if 't' not in m else f'seconds from the start, 0 or more (got {got(t)})'))
        else:
            if last is not None and t <= last: out.append(f'{at}.t: {t:g} s is not after the moment before it ({last:g} s)')
            if is_num(length) and t > length: out.append(f'{at}.t: {t:g} s is past the movement\'s end ({length:g} s)')
            last = t
        for k, v in m.items():
            if k == 't': continue
            if k not in PARTS: out.append(f'{at}.{k}: not a part of the body (a moment has t, {", ".join(PARTS)})'); continue
            if v is None:                               # let go: back to what the person does anyway
                if k not in seen: out.append(f'{at}.{k}: null lets go of what an earlier moment said, and none did')
                continue
            if not isinstance(v, dict) or not v: out.append(f'{at}.{k}: an object with {", ".join(PARTS[k])}, or null to let go (got {got(v)})'); continue
            walk(v, PARTS[k], f'{at}.{k}.', 'it', out, f'key of a moment\'s {k}', '')
            if k in HANDS:
                if ('at' in v) == ('on' in v): out.append(f'{at}.{k}: ' + ('at or on, not both: a place in the air, or what it touches' if 'at' in v else 'where? at [outward, forward, up], or on a place'))
                elif 'at' in v and HAND['at'].ok(v['at']) and math.hypot(*v['at']) > FAR: out.append(f'{at}.{k}.at: {math.hypot(*v["at"]):.2f} arm lengths from the shoulder, farther than an arm reaches ({FAR:g})')
                elif 'at' in v and HAND['at'].ok(v['at']) and math.hypot(*v['at']) < LEAST: out.append(f'{at}.{k}.at: at the shoulder itself ({LEAST:g} arm lengths from it at least)')
                if 'off' in v and 'on' not in v: out.append(f'{at}.{k}.off: goes with on')
            if k in LEGS and data.get('body') == 'upper': out.append(f'{at}.{k}: an upper-body movement leaves the legs alone (body: whole, or either)')
            seen.add(k)


def _loop(ms, loop, path, out):
    """a loop closes: it goes from one moment to another that leaves the body in the same place"""
    now, at = {}, {}
    for m in (m for m in ms if isinstance(m, dict) and is_num(m.get('t'))):
        for k, v in m.items():
            if k == 't': continue
            was = {q: w for q, w in (now.get(k) or {}).items() if not (k in HANDS and isinstance(v, dict) and q in (('at', 'on') if 'on' in v else ('at', 'on', 'off', 'with')))}      # (a hand is at one place; in the air it touches with nothing)
            now = {**now, k: {**was, **v} if isinstance(v, dict) else None}      # (what a moment leaves out is as it was)
        at[m['t']] = {k: v for k, v in now.items() if v}
    if not set(loop) <= set(at): out.append(f'loop: from one moment\'s time to another\'s in {path} (got {got(loop)})')
    elif at[loop[0]] != at[loop[1]]: out.append(f'loop: does not close in {path}: the body is not at {loop[1]:g} s where it was at {loop[0]:g} s')


def _role(d, data, path, out):
    """what one person does"""
    for k in ('moments', 'short', 'long'):
        if not isinstance(d.get(k), list) or not d[k]: continue
        _moments(d[k], data, path + k, out)
        if _span(data.get('loop')): _loop(d[k], data['loop'], path + k, out)
    for i, h in enumerate(d['holds'] if isinstance(d.get('holds'), list) else (), 1):
        if isinstance(h, dict):
            walk(h, HOLD, f'{path}holds {i}.', 'a hold', out, 'key of a hold', '')
            if _number(h.get('from')) and _number(h.get('to')) and h['to'] <= h['from']: out.append(f'{path}holds {i}.to: {h["to"]:g} s is not after its start ({h["from"]:g} s)')
    if isinstance(d.get('feel'), dict): walk(d['feel'], FEEL, f'{path}feel.', 'a feel', out, 'key of a feel', '')
    for v in d['air'] if isinstance(d.get('air'), list) else ():
        if _span(v) and is_num(data.get('length')) and v[1] > data['length']: out.append(f'{path}air: {got(v)} is past the movement\'s end ({data["length"]:g} s)')


def problems(data, where=None):
    """Every problem of a movement, "<key>: <problem>"; [] for a good one. where: its file, which has its name."""
    if not isinstance(data, dict): return ['not a movement: a JSON object is wanted']
    out = []; walk(data, SCHEMA, '', 'a movement', out, 'movement key', 'every movement has name, version, length, body, moments and provenance')
    _role(data, data, '', out)
    if isinstance(data.get('partner'), dict):
        walk(data['partner'], ROLE, 'partner.', 'partner', out, 'key of a partner', 'what the second person does')
        _role(data['partner'], data, 'partner.', out)
    if _span(data.get('loop')) and is_num(data.get('length')) and data['loop'][1] > data['length']: out.append(f'loop: {got(data["loop"])} is past the movement\'s end ({data["length"]:g} s)')
    fades = [data.get(k, SCHEMA[k].default) for k in ('in', 'out')]
    if all(map(_number, fades)) and _number(data.get('length')) and sum(fades) > data['length']: out.append(f'in: with out, {sum(fades):g} s, longer than the movement ({data["length"]:g} s)')
    p = data.get('provenance')
    if isinstance(p, dict):
        if p.get('kind') in ('built', 'asset'): models._provenance(p, 'provenance.', out)
        else: out.append(f'provenance.kind: built (made here) or asset (a ready-made clip) (got {got(p.get("kind"))})')
    name = os.path.splitext(os.path.basename(where))[0] if where else None
    if name and isinstance(data.get('name'), str) and data['name'] != name: out.append(f'name: {got(data["name"])} but the file is {name}.json')
    return out


def read(path):
    """A movement's file as (data, problems); data is None when it is not JSON."""
    return _read(path, problems)


def library_dir(): return os.path.join(styles.library_root(), 'movements')


def _versions(name):
    """a library movement's [(n, file)], the newest first"""
    folder = os.path.join(library_dir(), name)
    got_ = [(int(VERSION.match(v).group(1)), os.path.join(folder, v, name + '.json')) for v in (os.listdir(folder) if os.path.isdir(folder) else ()) if VERSION.match(v)]
    return sorted((g for g in got_ if os.path.isfile(g[1])), reverse=True)


def find(name):
    """A movement's (file, "library" or "app"): the library's newest version, else the shipped one. None without one."""
    name = slug(name)
    if not NAME.match(name): return None
    for n, path in _versions(name): return path, 'library'
    path = os.path.join(SHIPPED, name, name + '.json')
    return (path, 'app') if os.path.isfile(path) else None


def known():
    """Every movement's name, as words"""
    names = {n for root in (library_dir(), SHIPPED) if os.path.isdir(root) for n in os.listdir(root) if find(n)}
    return ', '.join(sorted(names)) or 'none'


def film_file(film, name): return os.path.join(film, 'previz', 'movements', slug(name) + '.json')


def digest(data):
    """a movement's sha1, without the note of where it was copied from"""
    return hashlib.sha1(json.dumps({k: v for k, v in data.items() if k != 'copied'}, sort_keys=True).encode()).hexdigest()


def origin(data):
    """where a film's movement comes from: "library:wave@v2", "app:wave@v1", or "film" for one made or changed there"""
    c = data.get('copied'); return c['from'] if c and c['sha1'] == digest(data) else 'film'


def use(film, name, replace=False):
    """A movement copied into a film. Returns (status, message)."""
    if not os.path.isdir(film): return 'missing', f'no film at {film}'
    found = find(name)
    if not found: return 'missing', f'no movement {got(slug(name))} (there are: {known()})'
    path, source = found; data, wrong = read(path)
    if wrong: return 'refused', f'refused: {slug(name)} has problems; run tools/blender/movement.py check {slug(name)}'
    new = dict({k: v for k, v in data.items() if k != 'copied'}, copied={'from': f'{source}:{data["name"]}@v{data["version"]}', 'sha1': digest(data)})
    target = film_file(film, name); there = os.path.isfile(target); short = rel(target, film)
    if there:
        old, _ = read(target); was = 'a file that is no movement' if not isinstance(old, dict) else f'{origin(old)}' if old.get('copied') and origin(old) != 'film' else 'the film\'s own'
        if isinstance(old, dict) and digest(old) == digest(new): return 'same', f'{short} already holds {new["copied"]["from"]}; left as it is'
        if not replace: return 'refused', f'refused: {short} is {was}, and differs from {new["copied"]["from"]}; a film keeps its movements (--replace takes the new one: then render the previz again)'
    os.makedirs(os.path.dirname(target), exist_ok=True); write_whole(target, json.dumps(new, indent=1, ensure_ascii=False) + '\n', target if there else None)
    return ('replaced', f'{short} replaced ({was}): {new["copied"]["from"]}. Render the previz of the scenes that play it again') if there else ('written', f'{short} written: {new["copied"]["from"]}')


def _check(ref):
    """check: the lines and the exit code"""
    found = (ref, None) if os.path.isfile(ref) else find(ref)
    if not found: print(f'no movement {got(ref)} (there are: {known()})', file=sys.stderr); return 2
    data, wrong = read(found[0]); short = rel(found[0], styles.STUDIO)
    for w in wrong: print(f'{short}: {w}', file=sys.stderr)
    if not wrong: print(f'ok: {data["name"]} v{data["version"]} ({short})')
    return 1 if wrong else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('check', help='every problem of a movement, or ok'); p.add_argument('ref', help='a movement\'s name, or the path of its file')
    p = sub.add_parser('use', help='copy a movement into a film'); p.add_argument('name'); p.add_argument('--film', required=True, help='the film folder')
    p.add_argument('--replace', action='store_true', help='over a copy that differs')
    A = ap.parse_args()
    if A.command == 'check': sys.exit(_check(A.ref))
    status, message = use(A.film, A.name, A.replace); print(message, file=sys.stdout if EXIT[status] == 0 else sys.stderr); sys.exit(EXIT[status])


if __name__ == '__main__':
    main()
