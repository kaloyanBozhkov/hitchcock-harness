"""A Blender model's record, as data: what it is, where it came from, how it is rigged and how its mouth works.

Each version of a character (or prop) has one model.json beside its .blend: $FILM/cast/<CID>-<name>/model/v<N>/ in a film,
<library>/models/<id>/v<N>/ in the library; model/source/ (or models/<id>/source/) keeps the files as received, for
every version. A film's blender/cast.json pins each previz tag to a character and one model version. The schema:
tools/blender/README.md, Models.

    python tools/blender/model.py check <model.json | v<N> folder | cast.json>
    python tools/blender/model.py check --film <film>
    python tools/blender/model.py credits --film <film> [--json]

check prints "ok: <id> <name> v<n> (<file>)" (a cast list: "ok: cast list, <n> tags (<file>)"), or every problem, one
"<file>: <key>: <problem>" line each. A file named cast.json is checked as a cast list. A model.json in a model folder
must match it: its id, its version, the .blend beside it and its files in source/.
check --film checks every cast/*/model/v*/model.json and blender/cast.json, one line per file, and that each pin finds
its model, in the film's style and under a tag of previz/film.json (a broken blender/style.json is a problem).
credits --film prints the credit lines the models pinned in blender/cast.json owe (any CC-BY licence, through a built
model's base too), sorted, each once; --json prints [{tag, cid, version, title, author, licence, url, line}].
Exit 0 ok, 1 problems, 2 no such file or film (credits: no cast list).

    SCHEMA, PROVENANCE, CAST                   model.json's keys, each provenance kind's, the cast list's
    problems(data, where=None) -> [str]        every problem, "<dotted.key>: <problem>"; where enables the folder check
    cast_problems(data, _where=None) -> [str]  a cast list's problems (_where: as problems', unused)
    read(path) -> (data, [problems])           a model.json or cast.json, read and checked (bad JSON is one problem)
    load(path) -> dict                         a model.json with no problems; ModelError
    model_dir(film, cid) -> path | None        cast/<cid>-<name>/model, when the film has exactly one folder for cid
    version_file(film, cid, n) -> path | None  that folder's v<n>/model.json
    cast_list(film) -> dict                    blender/cast.json's cast, when it has no problems; NoModel, ModelError
    film_problems(film) -> [(file, [problems])]   every model and the cast list of a film, with the film's own checks
    credits(film) -> [{tag, cid, version, title, author, licence, url, line}]   the credits the pinned models owe
The schema is built with tools/blender/schema.py, its style words from style.py.
Standard library only. Tested by tools/blender/test_model.py and the app's scripts/blender-model-test.ts."""
import argparse, datetime, glob, json, math, os, re, sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'previz'))
import style as styles
from schema import Leaf, REQUIRED, number, integer, text, one_of, or_null, walk, valid, got, n, is_num, is_whole, rel, read as read_json
from kit.film import Film                                       # plain Python outside Blender

CID = re.compile(r'^C\d+[a-z]?$')
CAST_DIR = re.compile(r'^(C\d+[a-z]?(?:-C\d+[a-z]?)*)-(.+)$')    # the app's (src/server/films/read/cast.ts)
SLUG = styles.STYLE_ID                                          # a library id and a bone-map id: a style id's rule
TAG = re.compile(r'^[A-Z][A-Z0-9_]*$')
VERSION_DIR = re.compile(r'^v([1-9]\d*)$')
LIBRARY_REF = r'library:[a-z0-9][a-z0-9-]*@v[1-9]\d*'
FROM = re.compile(f'^{LIBRARY_REF}$')
REF = re.compile(rf'^(?:{LIBRARY_REF}|film:C\d+[a-z]?@v[1-9]\d*|source/(?!\.\.?\Z)[^/\n]+)$')   # used with fullmatch
OWNER_YES = re.compile(r'^(\d{4}-\d{2}-\d{2}) · \S')
LICENCES = ('CC0-1.0', 'CC-BY-3.0', 'CC-BY-4.0', 'CC-BY-SA-3.0', 'CC-BY-SA-4.0', 'CC-BY-ND-4.0', 'CC-BY-NC-4.0',
            'CC-BY-NC-SA-4.0', 'CC-BY-NC-ND-4.0', 'sketchfab-standard')
HELD = {'-NC': 'does not allow use in a film you may earn from',      # refused unless licence_ok has the owner's yes
        '-ND': 'does not allow changes, and rigging and restyling are changes'}
DEEPEST = 4                                                     # provenances, a built model's base's base ...
NAME = 63                                                       # Blender's longest name


class ModelError(Exception):
    """A model record or cast list that cannot be used: its problems, one per line."""


class NoModel(ModelError):
    """No such file, film or cast list."""


def _date(v):
    if not (isinstance(v, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', v)):
        return False
    try:
        return bool(datetime.date.fromisoformat(v))
    except ValueError:
        return False


def _is(kind, rule=None):
    """A test: an instance of kind (str, list or dict) and, when given, passing rule."""
    return lambda v: isinstance(v, kind) and (rule is None or bool(rule(v)))


def _block(default, keys):
    """A key that holds a block checked on its own (a dict of Leafs, or one of several)."""
    return Leaf(default, f'an object with {keys}', _is(dict), None)


SPEND = {                                                       # a paid job: generated, and rig.paid
    'service': text(REQUIRED, 80),
    'endpoint': Leaf(REQUIRED, 'a fal endpoint id in lower case, owner/model (more /parts allowed)',
                     _is(str, styles.GENERATOR.fullmatch), None),
    'job_id': text(REQUIRED, 200),
    'cost': _block(REQUIRED, 'amount and currency'),
}
COST = {
    'amount': Leaf(REQUIRED, 'a number of 0 or more', lambda v: is_num(v) and math.isfinite(v) and v >= 0, None),
    'currency': one_of(REQUIRED, 'EUR', 'USD'),
}
KINDS = ('generated', 'asset', 'user', 'built')
PROVENANCE = {
    'generated': {'kind': one_of(REQUIRED, *KINDS), **SPEND, 'prompt': text(None, 4000),
                  'images': Leaf(None, 'a list of one or more paths, from the model folder',
                                 _is(list, lambda v: v and all(isinstance(s, str) and s for s in v)), None)},
    'asset': {'kind': one_of(REQUIRED, *KINDS),
              'source': one_of(REQUIRED, 'polyhaven', 'polypizza', 'sketchfab', 'other'),
              'id': text(REQUIRED, 200),
              'url': Leaf(REQUIRED, 'a link starting https://', _is(str, lambda v: v.startswith('https://') and len(v) > 8), None),
              'title': text(REQUIRED, 200),
              'author': text(None, 200),
              'licence': one_of(REQUIRED, *LICENCES),
              'attribution': text(None, 500),
              'licence_ok': Leaf(None, 'the owner\'s yes, "<YYYY-MM-DD> · <the owner\'s words>"',
                                 _is(str, lambda v: OWNER_YES.match(v) and _date(OWNER_YES.match(v).group(1))), None)},
    'user': {'kind': one_of(REQUIRED, *KINDS),
             'file': Leaf(REQUIRED, 'a file name in model/source/ (no /)', _is(str, lambda v: v not in ('', '.', '..') and '/' not in v), None),
             'from': text(None)},
    'built': {'kind': one_of(REQUIRED, *KINDS),
              'by': text('modeler', 80),
              'base': or_null(_block(None, 'ref and provenance'), True)},
}
NEEDS = {                                                       # the words after "missing", by kind
    'generated': 'a generated model records its service, endpoint, job id and cost',
    'asset': 'an asset needs its source, id, url, title and licence',
    'user': 'a model of your own names its file in model/source/',
    'built': 'a built model has its kind',                    # never printed: kind is there when its keys are walked
    'paid': 'a paid rig records its service, endpoint, job id and cost',
}
BASE = {
    'ref': Leaf(REQUIRED, 'library:<id>@v<n>, film:<CID>@v<n> or source/<file>', _is(str, REF.fullmatch), None),
    'provenance': _block(REQUIRED, 'kind and its keys'),
}
RIG = {
    'kind': one_of(REQUIRED, 'rigid_parts', 'auto_weights', 'external'),
    'map': or_null(Leaf(None, 'a bone-map id (lower case, digits and hyphens)', _is(str, SLUG.fullmatch), None), True),
    'paid': or_null(_block(None, ', '.join(SPEND)), True),
}
FACE = {
    'mouth': one_of(REQUIRED, 'texture', 'shape_keys', 'bone', 'none'),
    'shapes': _block(None, 'the letters ' + ' '.join(styles.LETTERS)),
    'jaw': text(None, NAME),
    'blink': one_of('none', 'none', 'texture', 'shape_keys'),
    'blink_key': text(None, NAME),
}
CHECKS = ('not_run', 'pass', 'fail', 'n/a')
SCHEMA = {
    'id': Leaf(REQUIRED, 'a character id (C01, C01a) or a library id (lower case, digits and hyphens)',
               _is(str, lambda v: CID.fullmatch(v) or SLUG.fullmatch(v)), None),
    'name': text(REQUIRED, 40),
    'kind': one_of('character', 'character', 'prop'),
    'version': integer(REQUIRED, 1),
    'made': Leaf(REQUIRED, 'a date, YYYY-MM-DD', _date, None),
    'height': number(None, 0.05, 20),
    'style': _block(REQUIRED, 'id and version'),
    'provenance': _block(REQUIRED, 'kind and its keys'),
    'rig': or_null(_block(None, ', '.join(RIG)), True),
    'face': or_null(_block(None, ', '.join(FACE)), True),
    'checks': {k: one_of('not_run', *CHECKS) for k in ('proportions', 'weights', 'mouth')},
    'notes': text(''),
}
STYLE = {'id': styles.SCHEMA['id'], 'version': styles.SCHEMA['version']}
CAST = {'cast': _block(REQUIRED, 'a pin for each tag')}
PIN = {
    'cid': Leaf(REQUIRED, 'a character id (C01, C01a)', _is(str, CID.fullmatch), None),
    'version': integer(REQUIRED, 1),
    'from': Leaf(None, 'library:<id>@v<n>', _is(str, FROM.fullmatch), None),
}


def _absent(block, schema, key):
    """A key left out, or null where null is allowed: a rule that needs it says "missing"."""
    return key not in block or (block[key] is None and schema[key].ok(None))


def _given(block, schema, key):
    """A key with a value that is valid and not null: a rule that refuses it says "not with". (A value that is not
    valid is named by walk already, once.)"""
    return block.get(key) is not None and schema[key].ok(block[key])


def _provenance(p, path, out, depth=1):
    """A provenance's problems, its kind's keys and rules; a built model's base is checked by the same rules."""
    kind = p.get('kind')
    if kind not in PROVENANCE:
        out.append(f'{path}kind: ' + (f'one of {", ".join(KINDS)} (got {got(kind)})' if 'kind' in p
                                       else f'missing (one of {", ".join(KINDS)})'))
        return
    walk(p, PROVENANCE[kind], path, 'it', out, f'key of {"an" if kind == "asset" else "a"} {kind} provenance', NEEDS[kind])
    if kind == 'generated':
        _spend(p, path, out)
        if _absent(p, PROVENANCE[kind], 'prompt') and _absent(p, PROVENANCE[kind], 'images'):
            out.append(f'{path}prompt: missing (a generated model records its prompt, its images or both)')
    elif kind == 'asset':
        _licence(p, path, out)
    elif kind == 'built' and isinstance(p.get('base'), dict):
        base = p['base']
        walk(base, BASE, path + 'base.', 'base', out, 'base key', 'a base is its ref and its own provenance')
        if isinstance(base.get('provenance'), dict):
            if depth == DEEPEST:
                out.append(f'{path}base.provenance: more than {DEEPEST} provenances deep')
            else:
                _provenance(base['provenance'], path + 'base.provenance.', out, depth + 1)


def _spend(p, path, out):
    """A paid job's cost block."""
    if isinstance(p.get('cost'), dict):
        walk(p['cost'], COST, path + 'cost.', 'cost', out, 'cost key', 'a cost is its amount and currency')


def _licence(p, path, out):
    """An asset's licence rules: a BY licence owes a credit, an NC or ND one needs the owner's yes."""
    schema = PROVENANCE['asset']
    licence = valid(p, schema, 'licence')
    if licence is None:
        return
    if '-BY' in licence and _absent(p, schema, 'author') and _absent(p, schema, 'attribution'):
        out.append(f'{path}author: missing ({licence} asks for a credit: give author or attribution)')
    held = [why for mark, why in HELD.items() if mark in licence]
    if held and _absent(p, schema, 'licence_ok'):
        out.append(f'{path}licence: refused: {licence} {" and ".join(held)}; licence_ok records the owner\'s yes')


def _rig(rig, out):
    walk(rig, RIG, 'rig.', 'rig', out, 'rig key', 'a rig has its kind')
    kind = valid(rig, RIG, 'kind')
    if kind == 'external' and _absent(rig, RIG, 'map'):
        out.append('rig.map: missing (an external rig needs its bone map: mixamo, meshy, rigify, vrm, ...)')
    elif kind in ('rigid_parts', 'auto_weights') and _given(rig, RIG, 'map'):
        out.append(f'rig.map: not with kind {kind} (it is rigged to the kit skeleton)')
    if isinstance(rig.get('paid'), dict):
        walk(rig['paid'], SPEND, 'rig.paid.', 'paid', out, 'key of a paid rig', NEEDS['paid'])
        _spend(rig['paid'], 'rig.paid.', out)
        if kind is not None and kind != 'external':
            out.append(f'rig.paid: not with kind {kind} (a paid rig is external)')


def _face(face, out):
    walk(face, FACE, 'face.', 'face', out, 'face key', 'a face has its mouth')
    mouth, blink = valid(face, FACE, 'mouth'), valid(face, FACE, 'blink')
    shapes = face.get('shapes')
    if mouth in ('bone', 'none') and _given(face, FACE, 'shapes'):
        out.append(f'face.shapes: not with mouth {mouth} (only texture and shape_keys map the cues)')
    elif mouth == 'shape_keys' and _absent(face, FACE, 'shapes'):
        out.append('face.shapes: missing (mouth shape_keys maps each cue to one of the model\'s shape keys)')
    elif mouth in ('texture', 'shape_keys') and isinstance(shapes, dict):
        wrong = styles.cue_letters(shapes)
        if wrong:
            out.append(f'face.shapes: {wrong}')
        else:
            for c in styles.LETTERS:
                v = shapes[c]
                if mouth == 'texture' and not (isinstance(v, str) and styles.MOUTH_IMAGE.fullmatch(v)):
                    out.append(f'face.shapes.{c}: {styles.MOUTH_IMAGE_RULE} (got {got(v)})')
                elif mouth == 'shape_keys' and not (isinstance(v, str) and 1 <= len(v) <= NAME):
                    out.append(f'face.shapes.{c}: a shape-key name, a string of 1 to {NAME} characters (got {got(v)})')
    if mouth == 'bone' and _absent(face, FACE, 'jaw'):
        out.append('face.jaw: missing (mouth bone needs its jaw bone\'s name)')
    elif mouth not in (None, 'bone') and _given(face, FACE, 'jaw'):
        out.append(f'face.jaw: not with mouth {mouth} (only a bone mouth has a jaw)')
    if blink == 'shape_keys' and _absent(face, FACE, 'blink_key'):
        out.append('face.blink_key: missing (blink shape_keys needs the blink\'s shape key)')
    elif blink not in (None, 'shape_keys') and _given(face, FACE, 'blink_key'):
        out.append(f'face.blink_key: not with blink {blink}')


def _sources(data):
    """The files a record says are in source/, with the key that says so."""
    p = data.get('provenance')
    if not isinstance(p, dict):
        return []
    if p.get('kind') == 'user' and isinstance(p.get('file'), str):
        return [('provenance.file', p['file'])]
    ref = (p.get('base') or {}).get('ref') if p.get('kind') == 'built' and isinstance(p.get('base'), dict) else None
    return [('provenance.base.ref', ref[len('source/'):])] if isinstance(ref, str) and REF.fullmatch(ref) and ref.startswith('source/') else []


def _folder(data, where, out):
    """The folder check: a model.json in cast/<CID>-<name>/model/v<N>/ or models/<id>/v<N>/ holds that id and version,
    has <id>-model-v<N>.blend beside it and its source files in ../source/. Elsewhere (a template) nothing is checked."""
    here = os.path.abspath(where)
    version_dir = os.path.dirname(here)
    m = VERSION_DIR.fullmatch(os.path.basename(version_dir))
    if os.path.basename(here) != 'model.json' or not m:
        return
    parent = os.path.dirname(version_dir)
    up = os.path.dirname(parent)
    if os.path.basename(parent) == 'model' and os.path.basename(os.path.dirname(up)) == 'cast':
        folder = os.path.basename(up)
        d = CAST_DIR.fullmatch(folder)
        if not d or '-' in d.group(1):
            out.append(f'folder: {got(folder)} is not one character\'s cast folder; a model lives in cast/<CID>-<name>/model/')
            return
        want = d.group(1)
    elif os.path.basename(up) == 'models':
        folder = want = os.path.basename(parent)
    else:
        return
    if isinstance(data.get('id'), str) and data['id'] != want:
        out.append(f'id: {got(data["id"])} but the folder is {got(folder)}')
    n = int(m.group(1))
    if is_whole(data.get('version')) and int(data['version']) != n:
        out.append(f'version: {int(data["version"])} but the folder is v{n}')
    blend = f'{want}-model-v{n}.blend'
    if not os.path.isfile(os.path.join(version_dir, blend)):
        out.append(f'blend: no {blend} beside model.json')
    for key, name in _sources(data):
        if not os.path.isfile(os.path.join(parent, 'source', name)):
            out.append(f'{key}: no source/{name} (the files as received are kept in source/)')


def problems(data, where=None):
    """Every problem of a model record, one per line as "<dotted.key>: <problem>"; [] for a good one. where is the file:
    in a model folder it must match it (_folder)."""
    if not isinstance(data, dict):
        return [f'not a model record: a JSON object is wanted (got {type(data).__name__ if data is not None else "null"})']
    out = []
    walk(data, SCHEMA, '', 'a model', out, 'model key', 'every model has id, name, version, made, style and provenance')
    kind = valid(data, SCHEMA, 'kind')
    if kind == 'character' and 'height' not in data:
        out.append('height: missing (a character needs its standing height in metres)')
    if isinstance(data.get('style'), dict):
        walk(data['style'], STYLE, 'style.', 'style', out, 'style key', 'a model\'s style is its id and version')
    if isinstance(data.get('provenance'), dict):
        _provenance(data['provenance'], 'provenance.', out)
    for key, check in (('rig', _rig), ('face', _face)):
        if kind == 'prop' and _given(data, SCHEMA, key):
            out.append(f'{key}: a prop has none (null)')
        elif isinstance(data.get(key), dict):
            check(data[key], out)
    if where:
        _folder(data, where, out)
    return out


def cast_problems(data, _where=None):
    """Every problem of a cast list (blender/cast.json): its tags and their pins."""
    if not isinstance(data, dict):
        return [f'not a cast list: a JSON object is wanted (got {type(data).__name__ if data is not None else "null"})']
    out = []
    walk(data, CAST, '', 'a cast list', out, 'cast list key', 'a cast list has its cast')
    for tag, pin in (data['cast'].items() if isinstance(data.get('cast'), dict) else ()):
        if not TAG.fullmatch(tag):
            out.append(f'cast.{tag}: not a tag (upper case, digits and _, from a letter, as figure() names it)')
        if isinstance(pin, dict):
            walk(pin, PIN, f'cast.{tag}.', tag, out, 'pin key', 'a pin is its cid and version')
        else:
            out.append(f'cast.{tag}: an object with {", ".join(PIN)} (got {got(pin)})')
    return out


def _is_cast(path):
    return os.path.basename(path) == 'cast.json'


def read(path):
    """A model.json or cast.json (by its name) as (data, problems); data is None when the file is not JSON."""
    return read_json(path, cast_problems if _is_cast(path) else problems)


def load(path):
    """A model record with no problems. Raises NoModel when there is no file, ModelError with every problem."""
    if not os.path.isfile(path):
        raise NoModel(f'no model file at {path}')
    data, probs = read(path)
    if probs:
        raise ModelError('\n'.join(f'{rel(path, styles.STUDIO)}: {p}' for p in probs))
    return data


def _cast_folders(film):
    """The film's cast folders by CID, each a list (a pair folder, C01-C02-..., under each of its CIDs)."""
    root, out = os.path.join(film, 'cast'), {}
    for name in sorted(os.listdir(root)) if os.path.isdir(root) else ():
        m = CAST_DIR.fullmatch(name)
        if m and os.path.isdir(os.path.join(root, name)):
            for cid in m.group(1).split('-'):
                out.setdefault(cid, []).append(name)
    return out


def _single(folders):
    return [f for f in folders if '-' not in CAST_DIR.fullmatch(f).group(1)]


def model_dir(film, cid):
    """cast/<cid>-<name>/model when the film has exactly one cast folder of cid alone; else None."""
    single = _single(_cast_folders(film).get(cid, []))
    return os.path.join(film, 'cast', single[0], 'model') if len(single) == 1 else None


def version_file(film, cid, n):
    """cast/<cid>-<name>/model/v<n>/model.json (there or not); None when model_dir is."""
    d = model_dir(film, cid)
    return os.path.join(d, f'v{n}', 'model.json') if d else None


def cast_file(film):
    return os.path.join(film, 'blender', 'cast.json')


def cast_list(film):
    """blender/cast.json's cast. Raises NoModel when there is none, ModelError with its problems."""
    path = cast_file(film)
    if not os.path.isfile(path):
        raise NoModel('no cast list: blender/cast.json')
    data, probs = read(path)
    if probs:
        raise ModelError('\n'.join(f'blender/cast.json: {p}' for p in probs))
    return data['cast']


def _label(data):
    """"cute v1", the style a record or a style file names."""
    return f'{data["id"]} v{n(data["version"])}'


def _previz_tags(film):
    """The tags of previz/film.json's cast, as the kit reads them (Film.cast); None when it has none, or the file cannot
    be read (the previz names that)."""
    try:
        return set(Film(film).cast) or None
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def _film_style(film):
    """The film's frozen style, resolved, and a problem when it is broken; (None, None) when the film has none."""
    try:
        return styles.load(None, film), None
    except styles.NoStyle:
        return None, None
    except styles.StyleError:
        return None, (f'style: it has problems, so no pin can be checked against it; '
                      f'run tools/blender/style.py check {styles.frozen(film)}')


def _pins(film, cast, frozen):
    """The film's own checks of a valid cast list: each pin finds a good model, in the film's style (frozen, when it
    has one), under a tag of previz/film.json."""
    out, folders = [], _cast_folders(film)
    tags = _previz_tags(film)
    for tag, pin in cast.items():
        cid, v = pin['cid'], int(pin['version'])
        if tags is not None and tag not in tags:
            out.append(f'cast.{tag}: not a tag of previz/film.json (its cast: {", ".join(sorted(tags))})')
        single = _single(folders.get(cid, []))
        if len(single) != 1:
            out.append(f'cast.{tag}: ' + (f'{cid} has no cast folder (cast/{cid}-<name>/)' if not single
                                          else f'{cid} has {len(single)} cast folders ({", ".join(single)})'))
            continue
        path = version_file(film, cid, v)
        shown = rel(path, film)
        if not os.path.isfile(path):
            out.append(f'cast.{tag}: no {shown}')
            continue
        data, probs = read(path)
        if probs:
            out.append(f'cast.{tag}: {cid} v{v} has problems ({shown})')
        elif frozen and (data['style']['id'], data['style']['version']) != (frozen['id'], frozen['version']):
            out.append(f'cast.{tag}: {cid} v{v} was made in {_label(data["style"])}; the film is {_label(frozen)}')
    return out


def _film_files(film):
    """film_problems, each file's data with it: (path, data, problems)."""
    out, folders = [], _cast_folders(film)
    for path in sorted(glob.glob(os.path.join(film, 'cast', '*', 'model', 'v*', 'model.json'))):
        data, probs = read(path)
        d = CAST_DIR.fullmatch(os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(path)))))
        many = _single(folders.get(d.group(1), [])) if d and '-' not in d.group(1) else []
        if len(many) > 1:
            probs.append(f'folder: {d.group(1)} has {len(many)} cast folders ({", ".join(many)}); a character has one')
        out.append((path, data, probs))
    path = cast_file(film)
    if os.path.isfile(path):
        frozen, broken = _film_style(film)
        if broken:
            out.append((styles.frozen(film), None, [broken]))
        data, probs = read(path)
        out.append((path, data, probs or _pins(film, data['cast'], frozen)))
    return out


def film_problems(film):
    """Every model.json of the film's cast folders, then blender/cast.json when there is one, as (path, problems); a CID
    with more than one cast folder is a problem of each of its models, each pin must find its model (_pins), and a
    broken frozen style (blender/style.json) is a problem of its own, as the pins cannot be checked against it."""
    return [(path, probs) for path, _, probs in _film_files(film)]


def _owed(p, depth=1):
    """The assets in a provenance chain (a built model's base, its base ...) whose licence asks for a credit."""
    if not isinstance(p, dict) or depth > DEEPEST:
        return []
    if p.get('kind') == 'asset':
        return [p] if '-BY' in p.get('licence', '') else []
    base = p.get('base') if p.get('kind') == 'built' else None
    return _owed(base.get('provenance'), depth + 1) if isinstance(base, dict) else []


def credits(film):
    """The credits the models pinned in blender/cast.json owe, one per tag and asset, by tag. Raises NoModel when there
    is no cast list, ModelError when it or a pinned model has problems (check --film names them)."""
    out, broken = [], []
    for tag, pin in sorted(cast_list(film).items()):
        cid, v = pin['cid'], int(pin['version'])
        path = version_file(film, cid, v)
        data, probs = read(path) if path and os.path.isfile(path) else (None, ['no model'])
        if probs:
            broken.append(f'cast.{tag}: {cid} v{v} cannot be read for its credits; run tools/blender/model.py check --film {film}')
            continue
        for a in _owed(data['provenance']):
            line = a.get('attribution') or f'"{a["title"]}" by {a["author"]}, {a["licence"]} ({a["url"]})'
            out.append({'tag': tag, 'cid': cid, 'version': v, 'title': a['title'], 'author': a.get('author'),
                        'licence': a['licence'], 'url': a['url'], 'line': line})
    if broken:
        raise ModelError('\n'.join(broken))
    return out


def _ok(path, data, shown):
    if _is_cast(path):
        k = len(data['cast'])
        return f'ok: cast list, {k} tag{"" if k == 1 else "s"} ({shown})'
    return f'ok: {data["id"]} {data["name"]} v{int(data["version"])} ({shown})'


def _report(path, data, probs, shown):
    """One file's lines: ok, or its problems. Returns whether it is ok."""
    for p in probs:
        print(f'{shown}: {p}')
    if not probs:
        print(_ok(path, data, shown))
    return not probs


def _check(ref):
    path = os.path.join(ref, 'model.json') if os.path.isdir(ref) else ref
    if not os.path.isfile(path):
        print(f'no model file at {ref}', file=sys.stderr)
        return 2
    return 0 if _report(path, *read(path), rel(path, styles.STUDIO)) else 1


def _check_film(film):
    if not os.path.isdir(film):
        print(f'no such film: {film}', file=sys.stderr)
        return 2
    files = _film_files(film)
    if not files:
        print(f'no models in {film} yet')
    results = [_report(path, data, probs, rel(path, film)) for path, data, probs in files]
    return 0 if all(results) else 1


def _credits(film, as_json):
    if not os.path.isdir(film):
        print(f'no such film: {film}', file=sys.stderr)
        return 2
    try:
        owed = credits(film)
    except NoModel as e:
        print(e, file=sys.stderr)
        return 2
    except ModelError as e:
        print(e, file=sys.stderr)
        return 1
    if as_json:
        print(json.dumps(owed, indent=1, ensure_ascii=False))
    else:
        print('\n'.join(sorted({c['line'] for c in owed})) or 'no credits needed')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('check', help='every problem of a model record or cast list, or of a film\'s; or ok')
    p.add_argument('path', nargs='?', help='a model.json, its v<N> folder, or a cast.json')
    p.add_argument('--film', help='the film folder: every model and the cast list')
    p = sub.add_parser('credits', help='the credit lines a film\'s pinned models owe')
    p.add_argument('--film', required=True, help='the film folder')
    p.add_argument('--json', action='store_true', help='print the credits as JSON, one per tag and asset')
    A = ap.parse_args()

    if A.command == 'credits':
        sys.exit(_credits(A.film, A.json))
    if (A.path is None) == (A.film is None):
        ap.error('check takes a path or --film, one of them')
    sys.exit(_check_film(A.film) if A.film else _check(A.path))


if __name__ == '__main__':
    main()
