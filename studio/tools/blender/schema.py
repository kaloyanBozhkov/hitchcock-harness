"""The rules of the Blender tools' JSON files, as data: a key's rule is a Leaf, a block is a dict of them, and walk names
every problem of a block. style.py (the styles) and model.py (the model records) build their schemas from these.

    Leaf(default, want, ok, cast)              a key: its default (REQUIRED: none, the key must be there), its rule in
                                               words, its test, and what a valid value is made into (or None)
    number, integer, positive, text, one_of, flag, colour, or_null    the Leafs the schemas use
    CID, TAG, RIG_KINDS, character_id          a character id (C01, C01a), a cast tag (ANNA), the rig kinds, and the
                                               Leaf of a character id: model.py's and record_sent.py's
    is_num(v), is_whole(v), n(x), got(v)       a number (not a bool); a whole one; a number as the README writes it; a
                                               value as JSON, for "(got ...)"
    day(v) -> date | None                      a real date written YYYY-MM-DD (model.py's dates, the fal catalogue's)
    walk(data, schema, path, block, out, noun, required_note)   a block's problems into out, "<dotted.key>: <problem>"
    valid(block, schema, key)                  a block's key (its default when left out), None when it is not valid
    cast(block, schema)                        a valid block with each Leaf's cast made (16.0 -> 16), nested blocks too
    read(path, check) -> (data, [problems])    a JSON file, read and checked by check(data, path)
    parse(text, check, where=None)             the same for JSON text already read
    write_whole(path, text, like=None)         a file written whole or not at all (style.py's copies, model.py's meta.json)
    locked(path)                               <path>.lock held for a with block: one writer at a time; Changed
    replace_whole(path, before, text)          write_whole, holding <path>.lock, once the file still holds before (None:
                                               there is no file yet); Changed when it does not, or the lock stays held.
                                               The app's Writer.replaceWhole takes the same lock (src/server/actions/writes.ts)
    rel(path, root)                            a path from root when it is in it (the studio, a film), else as given
Standard library only. Tested through tools/blender/test_style.py, test_model.py and tools/takes/test_blender_sent.py."""
import collections, contextlib, datetime, json, math, os, re, shutil, tempfile, time

Leaf = collections.namedtuple('Leaf', 'default want ok cast')
REQUIRED = object()                                     # a default that is no value: the key must be there
CID = re.compile(r'^C\d+[a-z]?$')
TAG = re.compile(r'^[A-Z][A-Z0-9_]*$')
RIG_KINDS = ('rigid_parts', 'auto_weights', 'external', 'own')


def n(x):
    """A number as the README writes it: 10, 0.1."""
    return str(int(x)) if float(x).is_integer() else str(x)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_whole(v):
    return is_num(v) and float(v).is_integer()


def day(v):
    """A real date written YYYY-MM-DD, as a datetime.date; None for anything else (2026-02-30, 2026-1-5, a number)."""
    if not (isinstance(v, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', v)):
        return None
    try:
        return datetime.date.fromisoformat(v)
    except ValueError:
        return None


def got(v):
    return json.dumps(v, ensure_ascii=False)


def number(default, lo, hi):
    return Leaf(default, f'a number from {n(lo)} to {n(hi)}', lambda v: is_num(v) and lo <= v <= hi, None)


def integer(default, lo, hi=None):
    want = f'an integer from {lo} to {hi}' if hi is not None else f'an integer of {lo} or more'
    return Leaf(default, want, lambda v: is_whole(v) and lo <= v and (hi is None or v <= hi), int)


def positive(default):
    """A number above 0 and finite: JSON has no Infinity, so the app could not read a file holding one."""
    return Leaf(default, 'a number above 0', lambda v: is_num(v) and math.isfinite(v) and v > 0, None)


def character_id(default):
    return Leaf(default, 'a character id (C01, C01a)', lambda v: isinstance(v, str) and bool(CID.fullmatch(v)), None)


def text(default, most=None):
    want = f'a string of 1 to {most} characters' if most else 'a string'
    return Leaf(default, want, lambda v: isinstance(v, str) and (not most or 1 <= len(v) <= most), None)


def one_of(default, *values):
    return Leaf(default, 'one of ' + ', '.join(values), lambda v: isinstance(v, str) and v in values, None)


def flag(default):
    return Leaf(default, 'true or false', lambda v: isinstance(v, bool), None)


def colour(default):
    return Leaf(default, 'a colour, [r, g, b] with three numbers from 0 to 1',
                lambda v: isinstance(v, list) and len(v) == 3 and all(is_num(c) and 0 <= c <= 1 for c in v), None)


def or_null(leaf, null_first=False):
    """leaf, or null: "<want>, or null" (null_first: "null, or <want>")."""
    want = 'null, or ' + leaf.want if null_first else leaf.want + ', or null'
    return Leaf(leaf.default, want, lambda v: v is None or leaf.ok(v), leaf.cast)


def walk(data, schema, path, block, out, noun, required_note):
    """The problems of one block: unknown keys ("not a <noun>"), keys of the wrong type or range, required keys left
    out ("missing (<required_note>)"). A top-level _about (path '') is a string or a list of strings."""
    for k, v in data.items():
        key = path + k
        if path == '' and k == '_about':
            if not (isinstance(v, str) or (isinstance(v, list) and all(isinstance(s, str) for s in v))):
                out.append(f'_about: a string or a list of strings (got {got(v)})')
        elif k not in schema:
            out.append(f'{key}: not a {noun} ({block} has {", ".join(schema)})')
        elif isinstance(schema[k], dict):
            if isinstance(v, dict):
                walk(v, schema[k], key + '.', k, out, noun, required_note)
            else:
                out.append(f'{key}: an object with {", ".join(schema[k])} (got {got(v)})')
        elif not schema[k].ok(v):
            out.append(f'{key}: {schema[k].want} (got {got(v)})')
    for k, s in schema.items():
        if not isinstance(s, dict) and s.default is REQUIRED and k not in data:
            out.append(f'{path}{k}: missing ({required_note})')


def valid(block, schema, key):
    """A block's key, its default when it is left out; None when the block or the value is not valid."""
    if not isinstance(block, dict):
        return None
    v = block.get(key, schema[key].default)
    return v if schema[key].ok(v) else None


def cast(block, schema):
    """A valid block with each Leaf's cast made (an integer given as 16.0 is 16), nested blocks too; a null, and a key
    the schema does not have, as they are."""
    def one(s, v):
        if isinstance(s, dict): return cast(v, s) if isinstance(v, dict) else v
        return s.cast(v) if s.cast and v is not None else v
    return {k: one(schema[k], v) if k in schema else v for k, v in block.items()}


def rel(path, root):
    """A path as the tools print it: from root when it is in it, else as given."""
    p, root = os.path.abspath(path), os.path.abspath(root)
    return os.path.relpath(p, root) if p.startswith(root + os.sep) else path


def parse(text, check, where=None):
    """JSON text as (data, problems), the problems check(data, where) names; data is None when the text is not JSON."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        return None, [f'not JSON: {e.msg} at line {e.lineno}, column {e.colno}']
    return data, check(data, where)


def read(path, check):
    """A JSON file as (data, problems), the problems check(data, path) names; data is None when the file is not JSON."""
    try:
        with open(path, encoding='utf-8') as fh:
            text = fh.read()
    except (OSError, ValueError) as e:
        return None, [f'cannot be read: {e}']
    return parse(text, check, path)


def write_whole(path, text, like=None):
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


LOCK_TRIES, LOCK_WAIT, LOCK_STALE = 20, 0.05, 30          # as the app's (src/server/actions/writes.ts): tries, seconds


class Changed(Exception):
    """A file that changed, or stayed locked, while a writer was about to replace it: nothing was written."""


def _age(path):
    """Seconds since path was written; None when it is not there."""
    try:
        return time.time() - os.path.getmtime(path)
    except FileNotFoundError:
        return None


def _stale(lock):
    """Take a lock older than LOCK_STALE seconds (a writer that died) out of the way; True when the lock may be tried
    again at once. Only the waiter that makes <lock>.takeover, exclusively, may remove it, and only after looking at it
    again: so of two waiters only one takes a stale lock, and none removes a fresh one made meanwhile. (A lock renamed
    aside could be the fresh one.) Two waiters can still overlap here only when a takeover holder died and several
    arrive at once; a writer holds the lock for milliseconds, so this is accepted. As the app's takeStale
    (src/server/actions/writes.ts)."""
    age = _age(lock)
    if age is None:
        return True                                     # let go of meanwhile
    if age <= LOCK_STALE:
        return False
    take = lock + '.takeover'
    try:
        os.close(os.open(take, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        if (_age(take) or 0) > LOCK_STALE:              # a waiter that died taking over
            with contextlib.suppress(FileNotFoundError):
                os.unlink(take)
        return False
    try:
        if (_age(lock) or 0) > LOCK_STALE:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(lock)
    finally:
        with contextlib.suppress(FileNotFoundError):     # another waiter may have cleared an old takeover meanwhile
            os.unlink(take)
    return True


@contextlib.contextmanager
def locked(path):
    """<path>.lock, made exclusively and removed after: one writer at a time, this tool's or the app's. A lock older
    than LOCK_STALE seconds is a writer that died, and is taken over (_stale)."""
    lock = path + '.lock'
    for i in range(LOCK_TRIES):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            if i == LOCK_TRIES - 1 or not _stale(lock):   # no takeover on the last try, as the app's
                time.sleep(LOCK_WAIT)
    else:
        raise Changed(f'{os.path.basename(path)} is being written by another writer ({os.path.basename(lock)}); nothing written, try again')
    try:
        yield
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(lock)


def replace_whole(path, before, text):
    """Write path whole (write_whole) while holding its lock, once it still holds before; before None: there must be no
    file yet. Changed when it does not, or when another writer keeps the lock."""
    with locked(path):
        replace_held(path, before, text)


def replace_held(path, before, text):
    """replace_whole() for a writer that holds the lock already, as it had more to do under it"""
    try:
        with open(path, encoding='utf-8', newline='') as fh:
            now = fh.read()
    except FileNotFoundError:
        now = None
    if now != before:
        raise Changed(f'{os.path.basename(path)} ' + ('is there already' if before is None else 'changed while it was being written')
                      + '; nothing written')
    write_whole(path, text, path if now is not None else None)
