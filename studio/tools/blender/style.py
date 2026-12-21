"""A Blender film's look, as data: the style presets, their check, and each film's frozen copy.

A style is one JSON file, styles/<id>/style.json (shipped) or <library>/styles/<id>/style.json (your own; the library
wins by id). The library is HARNESS_LIBRARY, else <HARNESS_DRIVE_ROOT or assets>/library, as the app reads it. A film
that picks a style gets it once, with every default filled in, as $FILM/blender/style.json, and keeps it: an edit to the
preset never changes a film already started. The schema: tools/blender/README.md, Styles.

    python tools/blender/style.py list [--json]
    python tools/blender/style.py check <id | path>
    python tools/blender/style.py copy [<id>] --film <film> [--replace]

list prints one line per style (its id, version, name and where it comes from; a broken one says so).
check prints "ok: <id> v<n> (<file>)", or every problem, one "<file>: <key>: <problem>" line each.
copy writes the film's frozen copy; the film's brief must say "- Video: Blender, style <id>" and the id defaults to its
style. A film whose copy differs (another style, or the preset's later version) is refused; --replace changes it, keeps
the one before as blender/style-v<n>.json (n = 1, 2, ...) and makes the brief's Video line name the new style.
Exit 0 ok, 1 problems or refused, 2 no such style (or no brief).

    SHIPPED, library_dir()                     where the styles live
    DEFAULTS                                   every optional key at its default (face.shapes comes from face.lipsync)
    problems(data, where=None) -> [str]        every problem, "<dotted.key>: <problem>"; where enables the folder check
    resolve(data) -> dict                      the complete style (a valid one), in schema order, without _about
    read(path) -> (data, [problems])           a style file, read and checked (bad JSON is one problem)
    ids(), known(), find(id) -> (path, source) | None   the style ids (as a list, as words); a style's file and where
    usable(id) -> path | (status, problem)     a style's file when it is there and has no problems
    all_styles() -> [{id, version, name, about, source, path, shadows_shipped, problems}]
    load(ref, film=None) -> dict               the resolved style (an id, a path, or the film's frozen copy); StyleError
    copy(film, style_id=None, replace=False) -> (status, message)   written, same, replaced, refused or missing
Standard library only. Tested by tools/blender/test_style.py and the app's scripts/style-presets-test.ts."""
import argparse, collections, copy as copying, json, os, re, shutil, sys, tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film_video

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
SHIPPED = os.path.join(STUDIO, 'styles')
STYLE_ID = film_video.STYLE_ID
LETTERS = 'ABCDEFGHX'                                   # the Rhubarb mouth cues
MOUTH_IMAGE = re.compile(r'^[a-z][a-z0-9_-]{0,23}$')
GENERATOR = re.compile(r'^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)+$')
REQUIRED, FROM_LIPSYNC = object(), object()             # a default that is no value: the key must be there; face.shapes
DEFAULT_SHAPES = {                                      # face.shapes for mouth texture, by lipsync
    'open_close': {c: 'closed' if c in 'AX' else 'open' for c in LETTERS},
    'shapes': {c: 'closed' if c in 'AX' else 'open' if c in 'CD' else 'half' for c in LETTERS},
    'visemes': {c: c.lower() for c in LETTERS},
}
MOUTH_IMAGES = {'open_close': (2, 2), 'shapes': (3, 5), 'visemes': (9, 9)}   # distinct images, fewest and most


class StyleError(Exception):
    """A style that cannot be used: its problems, one per line."""


class NoStyle(StyleError):
    """No style by that id or at that path (or no frozen copy in the film)."""


Leaf = collections.namedtuple('Leaf', 'default want ok cast')


def _n(x):
    """A number as the README writes it: 10, 0.1."""
    return str(int(x)) if float(x).is_integer() else str(x)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_whole(v):
    return _is_num(v) and float(v).is_integer()


def number(default, lo, hi):
    return Leaf(default, f'a number from {_n(lo)} to {_n(hi)}', lambda v: _is_num(v) and lo <= v <= hi, None)


def integer(default, lo, hi=None):
    want = f'an integer from {lo} to {hi}' if hi is not None else f'an integer of {lo} or more'
    return Leaf(default, want, lambda v: _is_whole(v) and lo <= v and (hi is None or v <= hi), int)


def text(default, most=None):
    want = f'a string of 1 to {most} characters' if most else 'a string'
    return Leaf(default, want, lambda v: isinstance(v, str) and (not most or 1 <= len(v) <= most), None)


def one_of(default, *values):
    return Leaf(default, 'one of ' + ', '.join(values), lambda v: isinstance(v, str) and v in values, None)


def flag(default):
    return Leaf(default, 'true or false', lambda v: isinstance(v, bool), None)


def colour(default):
    return Leaf(default, 'a colour, [r, g, b] with three numbers from 0 to 1',
                lambda v: isinstance(v, list) and len(v) == 3 and all(_is_num(c) and 0 <= c <= 1 for c in v), None)


def or_null(leaf):
    return Leaf(leaf.default, leaf.want + ', or null', lambda v: v is None or leaf.ok(v), leaf.cast)


# The schema (v1), in the order a resolved style is written; a dict is a block, a Leaf a key with its default and rule.
SCHEMA = {
    'id': Leaf(REQUIRED, f'a style id ({film_video.STYLE_ID_RULE})', lambda v: isinstance(v, str) and bool(STYLE_ID.match(v)), None),
    'version': integer(REQUIRED, 1),
    'name': text(REQUIRED, 40),
    'about': text(''),
    'modelling': {
        'prompt_prefix': text(''),
        'character_suffix': text('T-pose, full body, plain background'),
        'prop_suffix': text('single object, plain background'),
        'avoid': text(''),
        'generator': Leaf(None, 'a fal endpoint id in lower case, owner/model (more /parts allowed), or null',
                          lambda v: v is None or (isinstance(v, str) and bool(GENERATOR.match(v))), None),
        'poly_budget': integer(30000, 500, 500000),
        'head_to_height': or_null(number(None, 0.1, 0.7)),
    },
    'materials': {
        'shader': one_of('principled', 'flat', 'toon', 'principled'),
        'toon': {
            'bands': integer(2, 2, 4),
            'shadow_tint': colour([0.6, 0.6, 0.75]),
            'rim': number(0, 0, 1),
        },
        'outline': {
            'on': flag(False),
            'width_px': number(2, 0.5, 10),
            'color': colour([0.05, 0.05, 0.05]),
        },
        'texture_filter': one_of('Linear', 'Closest', 'Linear'),
        'saturation': number(1.0, 0, 2),
    },
    'lighting': {
        'rig': one_of('three_point', 'sun_sky', 'three_point', 'soft_key'),
        'key_power': number(1.0, 0.1, 10),
        'fill_ratio': number(0.5, 0, 1),
        'world': colour([0.05, 0.05, 0.05]),
        'shadows': one_of('soft', 'hard', 'soft'),
    },
    'render': {
        'samples_draft': integer(16, 1, 256),
        'samples_final': integer(64, 1, 1024),
        'motion_blur': flag(False),
        'filter_px': number(1.5, 0, 3),
        'view_transform': one_of('Standard', 'Standard', 'AgX'),
        'look': text('None'),
    },
    'animation': {
        'interp': one_of('BEZIER', 'CONSTANT', 'BEZIER'),
        'on_twos': flag(False),
        'idle_amount': number(0.3, 0, 1),
        'walk_bounce': number(0.02, 0, 0.2),
        'head_follow': number(0.6, 0, 1),
    },
    'rig': {
        'default': one_of('auto_weights', 'rigid_parts', 'auto_weights', 'external'),
    },
    'face': {
        'lipsync': one_of('open_close', 'open_close', 'shapes', 'visemes'),
        'mouth': one_of('texture', 'texture', 'shape_keys', 'bone'),
        'shapes': Leaf(FROM_LIPSYNC, 'an object with the letters ' + ' '.join(LETTERS), lambda v: isinstance(v, dict), None),
        'min_hold_frames': integer(2, 1, 12),
        'blink': flag(True),
    },
}


def _defaults(schema):
    """The schema's defaults: every key that has one."""
    return {k: _defaults(s) if isinstance(s, dict) else copying.deepcopy(s.default)
            for k, s in schema.items() if isinstance(s, dict) or s.default not in (REQUIRED, FROM_LIPSYNC)}


DEFAULTS = _defaults(SCHEMA)


def _got(v):
    return json.dumps(v, ensure_ascii=False)


def _walk(data, schema, path, block, out):
    """The problems of one block: unknown keys, keys of the wrong type or range, required keys left out."""
    for k, v in data.items():
        key = path + k
        if path == '' and k == '_about':
            if not (isinstance(v, str) or (isinstance(v, list) and all(isinstance(s, str) for s in v))):
                out.append(f'_about: a string or a list of strings (got {_got(v)})')
        elif k not in schema:
            out.append(f'{key}: not a style key ({block} has {", ".join(schema)})')
        elif isinstance(schema[k], dict):
            if isinstance(v, dict):
                _walk(v, schema[k], key + '.', k, out)
            else:
                out.append(f'{key}: an object with {", ".join(schema[k])} (got {_got(v)})')
        elif not schema[k].ok(v):
            out.append(f'{key}: {schema[k].want} (got {_got(v)})')
    for k, s in schema.items():
        if not isinstance(s, dict) and s.default is REQUIRED and k not in data:
            out.append(f'{path}{k}: missing (every style has id, version and name)')


def _valid(block, schema, key):
    """A block's key, its default when it is left out; None when the block or the value is not valid."""
    if not isinstance(block, dict):
        return None
    v = block.get(key, schema[key].default)
    return v if schema[key].ok(v) else None


def _face(face, out):
    """The face combination rules: which mouth takes which lipsync and shapes map."""
    if not isinstance(face, dict):
        return
    s = SCHEMA['face']
    lipsync, mouth = _valid(face, s, 'lipsync'), _valid(face, s, 'mouth')
    if mouth == 'bone' and lipsync not in (None, 'open_close'):
        out.append(f'face.lipsync: mouth bone takes open_close only (got {_got(lipsync)})')
    if 'shapes' not in face or not isinstance(face['shapes'], dict):
        return
    shapes = face['shapes']
    if mouth in ('shape_keys', 'bone'):
        why = 'the model\'s own keys map the cues, in model.json' if mouth == 'shape_keys' else 'a jaw bone opens and closes'
        out.append(f'face.shapes: not with mouth {mouth} ({why})')
        return
    missing = [c for c in LETTERS if c not in shapes]
    extra = [c for c in shapes if c not in LETTERS]
    if missing or extra:
        out.append(f'face.shapes: needs exactly the letters {" ".join(LETTERS)} ('
                   + '; '.join(p for p in (missing and 'missing ' + ' '.join(missing), extra and 'not a cue: ' + ' '.join(extra)) if p) + ')')
        return
    bad = [c for c in LETTERS if not (isinstance(shapes[c], str) and MOUTH_IMAGE.match(shapes[c]))]
    for c in bad:
        out.append(f'face.shapes.{c}: a mouth image name, lower case, letters, digits, _ and -, up to 24 characters (got {_got(shapes[c])})')
    if bad or mouth != 'texture' or lipsync is None:
        return
    n, (lo, hi) = len(set(shapes.values())), MOUTH_IMAGES[lipsync]
    if not lo <= n <= hi:
        need = str(lo) if lo == hi else f'{lo} to {hi}'
        out.append(f'face.shapes: {lipsync} needs {need} different mouth images (got {n})')


def problems(data, where=None):
    """Every problem of a style, one per line as "<dotted.key>: <problem>"; [] for a good one. where is the file: a
    file at .../styles/<folder>/style.json must be in a folder named as a style id, and hold that id."""
    if not isinstance(data, dict):
        return [f'not a style: a JSON object is wanted (got {type(data).__name__ if data is not None else "null"})']
    out = []
    _walk(data, SCHEMA, '', 'a style', out)
    render = data.get('render')
    draft, final = _valid(render, SCHEMA['render'], 'samples_draft'), _valid(render, SCHEMA['render'], 'samples_final')
    if draft is not None and final is not None and final < draft:
        out.append(f'render.samples_final: {_n(final)} is below samples_draft {_n(draft)} (it must be at least that)')
    _face(data.get('face', {}), out)
    here = os.path.abspath(where) if where else ''
    folder = os.path.basename(os.path.dirname(here))
    if os.path.basename(here) == 'style.json' and os.path.basename(os.path.dirname(os.path.dirname(here))) == 'styles':
        if not STYLE_ID.match(folder):
            out.append(f'folder: {_got(folder)} {film_video.NOT_STYLE_ID}; name it as the style\'s id')
        elif isinstance(data.get('id'), str) and data['id'] != folder:
            out.append(f'id: {_got(data["id"])} but the folder is {_got(folder)}')
    return out


def _merge(data, schema):
    """data over the schema's defaults, in schema order; unknown keys and _about left out."""
    out = {}
    for k, s in schema.items():
        if isinstance(s, dict):
            out[k] = _merge(data.get(k) or {}, s)
        elif k in data:
            out[k] = s.cast(data[k]) if s.cast else copying.deepcopy(data[k])
        elif s.default is FROM_LIPSYNC:
            out[k] = None                                # filled in by resolve
        elif s.default is not REQUIRED:
            out[k] = copying.deepcopy(s.default)
    return out


def resolve(data):
    """The complete style: every default filled in, in schema order, without _about. face.shapes is there for mouth
    texture only, its letters in cue order (the lipsync's default map when the style gives none). data must be valid."""
    out = _merge(data, SCHEMA)
    face = out['face']
    if face['mouth'] != 'texture':
        del face['shapes']
    else:
        given = face['shapes'] or DEFAULT_SHAPES[face['lipsync']]
        face['shapes'] = {c: given[c] for c in LETTERS}
    return out


def read(path):
    """A style file as (data, problems); data is None when the file is not JSON."""
    try:
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
    except json.JSONDecodeError as e:
        return None, [f'not JSON: {e.msg} at line {e.lineno}, column {e.colno}']
    except (OSError, ValueError) as e:
        return None, [f'cannot be read: {e}']
    return data, problems(data, path)


def library_dir():
    """Your own styles: HARNESS_LIBRARY, else <HARNESS_DRIVE_ROOT or the studio's assets>/library, then styles/."""
    lib = os.environ.get('HARNESS_LIBRARY') or os.path.join(os.environ.get('HARNESS_DRIVE_ROOT') or os.path.join(STUDIO, 'assets'), 'library')
    return os.path.join(os.path.expanduser(lib), 'styles')


def _file(root, name):
    p = os.path.join(root, name, 'style.json')
    return p if os.path.isfile(p) else None


def _folders():
    """Every folder name holding a style.json, library and shipped, sorted (a name that is not a style id too)."""
    return sorted({n for root in (library_dir(), SHIPPED) if os.path.isdir(root) for n in os.listdir(root) if _file(root, n)})


def _sources(name):
    """Where a folder name holds a style.json, as (path, source): the library's first, then the shipped one."""
    return [(p, source) for source, p in (('library', _file(library_dir(), name)), ('shipped', _file(SHIPPED, name))) if p]


def ids():
    """Every style id there is, library and shipped, sorted."""
    return [n for n in _folders() if STYLE_ID.match(n)]


def known():
    """The style ids as words: "blocky, cute" ("none" when there is none)."""
    return ', '.join(ids()) or 'none'


def find(style_id):
    """A style's file as (path, "library" or "shipped"); the library wins. None when there is neither."""
    if not isinstance(style_id, str) or not STYLE_ID.match(style_id):
        return None
    return next(iter(_sources(style_id)), None)


def usable(style_id):
    """The file of a style that is there and has no problems; else (status, problem): missing or refused."""
    found = find(style_id)
    if not found:
        return 'missing', f'no such style (the styles are: {known()})'
    if read(found[0])[1]:
        return 'refused', f'it has problems; run tools/blender/style.py check {style_id}'
    return found[0]


def all_styles():
    """Every style, the one that counts for each folder name (the library's over the shipped one), broken ones too."""
    out = []
    for name in _folders():
        (path, source), *shipped = _sources(name)
        data, probs = read(path)
        d = data if isinstance(data, dict) else {}
        out.append({'id': name, 'version': d.get('version'), 'name': d.get('name'), 'about': d.get('about', ''),
                    'source': source, 'path': path, 'shadows_shipped': bool(shipped), 'problems': probs})
    return out


def _rel(path):
    """A path as the studio's tools print it: from the studio folder when it is in it."""
    p = os.path.abspath(path)
    return os.path.relpath(p, STUDIO) if p.startswith(STUDIO + os.sep) else path


def frozen(film):
    """The film's frozen copy: $FILM/blender/style.json."""
    return os.path.join(film, 'blender', 'style.json')


def _locate(ref, film=None):
    """The file a reference means: the film's frozen copy, a style id, or a path (a folder holding style.json)."""
    if film:
        p = frozen(film)
        if not os.path.isfile(p):
            raise NoStyle(f'{p}: no frozen style; run tools/blender/style.py copy --film {film}')
        return p
    if STYLE_ID.match(ref or ''):
        found = find(ref)
        if not found:
            raise NoStyle(f'no such style: {ref} (the styles are: {known()})')
        return found[0]
    p = os.path.join(ref, 'style.json') if os.path.isdir(ref) else ref
    if not os.path.isfile(p):
        raise NoStyle(f'no style file at {ref}')
    return p


def load(ref, film=None):
    """The resolved style: the film's frozen copy when film is given, else the style ref names (an id or a path). Raises
    NoStyle when there is none, StyleError with every problem ("<file>: <problem>" lines) when it has problems."""
    path = _locate(ref, film)
    data, probs = read(path)
    if probs:
        raise StyleError('\n'.join(f'{_rel(path)}: {p}' for p in probs))
    return resolve(data)


def _label(data):
    """"blocky v1", what a style file holds."""
    if isinstance(data, dict) and 'id' in data:
        return f'{data["id"]} v{data.get("version")}'
    return 'something that is not a style'


def _restyle(markdown, old, new):
    """The brief with its film Video line naming style new in place of old, the rest of the line as written; None when
    the line cannot be changed that way."""
    m = film_video.FILM_LINE.search(markdown)
    if not m or m.group(2) is None or old not in m.group(2):
        return None
    out = markdown[:m.start(2)] + m.group(2).replace(old, new, 1) + markdown[m.end(2):]
    return out if film_video.video_of(film_video.brief_video(out)[0]) == {'backend': 'blender', 'style': new} else None


def _brief_text(path):
    """The brief exactly as it is on disk (its line ends too); None when it is not UTF-8 or cannot be read."""
    try:
        with open(path, encoding='utf-8', newline='') as fh:
            return fh.read()
    except (OSError, UnicodeDecodeError):
        return None


def _write(path, text, like=None):
    """Write a file whole or not at all: a temp file in the same folder, then moved into its place. like: the file
    whose permissions it takes (else a new file's, by the umask)."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=f'.{os.path.basename(path)}.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as fh:
            fh.write(text)
        if like:
            shutil.copymode(like, tmp)
        else:
            mask = os.umask(0)
            os.umask(mask)
            os.chmod(tmp, 0o666 & ~mask)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _next_kept(blender):
    """blender/style-v<n>.json, the first n that is free."""
    n = 1
    while os.path.exists(os.path.join(blender, f'style-v{n}.json')):
        n += 1
    return os.path.join(blender, f'style-v{n}.json')


def copy(film, style_id=None, replace=False):
    """Freeze a style into the film as blender/style.json, resolved. The film's brief must be on Blender; the id
    defaults to its style. Returns (status, message): written; same (the file already holds it); refused (another id
    than the brief's, a broken style, or a copy that differs, without replace); missing (no brief, no such style).
    replace keeps the copy before as blender/style-v<n>.json and makes the brief's Video line name the new style."""
    found = film_video.read_film(film)
    if not found:
        return 'missing', film_video.NO_BRIEF.format(film)
    brief_path, markdown = found
    brief = os.path.basename(brief_path)
    route = film_video.video_of(film_video.brief_video(markdown)[0])
    if route['backend'] != 'blender':
        return 'refused', f'refused: {brief} puts the film on {film_video.words(route)}; a style is for a film whose brief says "- Video: Blender, style <id>"'
    was = route.get('style')
    if was is None:
        return 'refused', f'refused: {brief}\'s Video line names no style; add ", style <id>" to it'
    style_id = style_id or was
    if style_id != was and not replace:
        return 'refused', f'refused: {brief} says style {was}, not {style_id}; --replace changes the film\'s style'
    path = usable(style_id)
    if isinstance(path, tuple):
        status, problem = path
        return status, f'{"refused: " if status == "refused" else ""}style {style_id}: {problem}'
    new = resolve(read(path)[0])
    target = frozen(film)
    exists, old = os.path.isfile(target), None
    if exists:
        old_data, old_probs = read(target)
        old = resolve(old_data) if not old_probs else old_data
        if old == new and style_id == was:
            return 'same', f'blender/style.json already holds {_label(new)}; left as it is'
        if old != new and not replace:
            return 'refused', (f'refused: blender/style.json holds {_label(old)}, which differs from the preset {_label(new)}; '
                               f'a film\'s style is frozen once picked (--replace changes it and keeps this one as '
                               f'blender/{os.path.basename(_next_kept(os.path.dirname(target)))})')
    restyled = None
    if style_id != was:
        text = _brief_text(brief_path)
        restyled = _restyle(text, was, style_id) if text is not None else None
        why = (' (it is not UTF-8 or cannot be read)' if text is None
               else ' (it is read-only)' if not os.access(brief_path, os.W_OK) else '')
        if restyled is None or why:
            return 'refused', (f'refused: {brief} cannot be changed by this tool{why}; change its Video line to '
                               f'"- Video: Blender, style {style_id}", then run this again')
    os.makedirs(os.path.dirname(target), exist_ok=True)
    kept = None
    if exists and old != new:                            # the copy before stays, whole, under the next free name
        kept = _next_kept(os.path.dirname(target))
        shutil.copy2(target, kept)
    if not exists or kept:                               # the style first, the brief last
        _write(target, json.dumps(new, indent=2, ensure_ascii=False) + '\n', target if exists else None)
    if restyled is not None:
        _write(brief_path, restyled, brief_path)
    if not exists and restyled is None:
        return 'written', f'blender/style.json written: {_label(new)}, frozen for this film'
    said = [f'blender/style.json now holds {_label(new)}, frozen for this film']
    if kept:
        said.append(f'the one before ({_label(old)}) is kept as blender/{os.path.basename(kept)}')
    if restyled is not None:
        said.append(f'{brief} now says "- Video: Blender, style {style_id}"')
        scenes = film_video.brief_video(restyled)[0]['scenes']
        said += [f'its "Video for {g}" line still names style {was}; change it by hand'
                 for g, r in scenes.items() if r.get('style') == was]
    if kept:
        said.append(f'takes made before were made in {_label(old)}')
    return 'replaced', '; '.join(said)


EXIT = {'written': 0, 'same': 0, 'replaced': 0, 'refused': 1, 'missing': 2}


def _list(as_json):
    styles = all_styles()
    if as_json:
        print(json.dumps(styles, indent=1, ensure_ascii=False))
        return
    if not styles:
        print(f'no styles (shipped: {_rel(SHIPPED)}, library: {library_dir()})')
    for s in styles:
        where = s['source'] + (' (over the shipped one)' if s['shadows_shipped'] else '')
        line = f'{s["id"]}  v{_n(s["version"]) if _is_num(s["version"]) else "?"}  {s["name"] if isinstance(s["name"], str) else "?"}  {where}'
        if s['problems']:
            n = len(s['problems'])
            ref = s['id'] if STYLE_ID.match(s['id']) else f'"{_rel(s["path"])}"'
            line += f'  BROKEN: {n} problem{"" if n == 1 else "s"}, run style.py check {ref}'
        print(line)


def _check(ref):
    try:
        path = _locate(ref)
    except NoStyle as e:
        print(e, file=sys.stderr)
        return 2
    data, probs = read(path)
    for p in probs:
        print(f'{_rel(path)}: {p}')
    if probs:
        return 1
    print(f'ok: {data["id"]} v{_n(data["version"])} ({_rel(path)})')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('list', help='every style, library and shipped')
    p.add_argument('--json', action='store_true', help='print the styles as JSON, their problems with them')
    p = sub.add_parser('check', help='every problem of a style, or ok')
    p.add_argument('ref', help='a style id, or the path of a style.json')
    p = sub.add_parser('copy', help='freeze a style into a film as blender/style.json')
    p.add_argument('id', nargs='?', help='the style id (default: the brief\'s style)')
    p.add_argument('--film', required=True, help='the film folder')
    p.add_argument('--replace', action='store_true', help='change a film\'s style, keeping the one before as blender/style-v<n>.json')
    A = ap.parse_args()

    if A.command == 'list':
        _list(A.json)
    elif A.command == 'check':
        sys.exit(_check(A.ref))
    else:
        status, message = copy(A.film, A.id, A.replace)
        print(message, file=sys.stdout if EXIT[status] == 0 else sys.stderr)
        sys.exit(EXIT[status])


if __name__ == '__main__':
    main()
