"""A library character cast into a Blender film (#39): its approved version copied in as the film's own character, every name
of the library's C01 made the film's CID, pinned, with its picture, its height and its default voice.

The app runs it, behind the owner's press of "Cast" on the film's Characters page (src/server/workshop/cast.ts), once
castReady() has said yes; nobody else does, and Alma's shell may not (scripts/workshop-approve-hook.py). The command is
model.py's:

    .venv/bin/python tools/blender/model.py cast <film> <CID> --from library:<id>@v<n> [--name "<who, in the film>"]
        [--files <sum>] [--over <v>] [--made-in <v>] [--height-was <m>] [--voice <folder>] [--json]
    .venv/bin/python tools/blender/model.py cast <film> --undo

In this order (cast()):
  1. a cast into this film that was cut off is settled first (undo());
  2. the library version: model.py's check with no problem (its files are as they were handed in, by their sums), approved,
     and the approved one; a character, not discarded; made in the film's own style. A version of that style whose proportions, rig or face differ
     from the film's needs --made-in, that version (style.py fit(): a new look alone changes no model). --files: the sum of
     what the owner approved (the app's handedInAs), so that it is the very version castReady() spoke of;
  3. the film: on Blender, its cast list and previz/film.json read without problems. A character who has a model already
     is given another only with --over, the version it has now; a height film.json has already is changed only with
     --height-was, what it says now (--json says which: {"ask": "height", "was", "is"}). So the owner says yes to what is there, and not to what was there before;
  4. built whole in <film>/.cast-<name>.nosync/, which nothing reads: the version's files, each checked by its sum as it is
     copied, without its review sheet (review/, but its picture from the front, kept as front.png; the rig, mouth and clip
     sheets are in check/ too), rig previews and check/bench.json; the .blend's names made the film's, in Blender (this script, below; a C01 needs none and is copied
     byte for byte); model.json's id, version and rig names, and the same names in check/*.json; check/library.json, where
     it came from; the source files the record names;
  5. the library looked at once more, then everything moved into place at once (_commit()): the version folder, source
     files, pick-model.png and the voice's recordings; then voices/cast.json, previz/film.json and blender/cast.json.
All or nothing: what is about to be moved is written down first (journal.json in that folder), and a failure, a stop
signal or a broken result takes every step back. Killed on the way, the next cast, or --undo, which the app runs when it finds
such a folder, finishes one that had done everything but its tidying up, and takes any other back; what somebody changed or
used since then stays in the film, and the line says so. One cast at a time in a film (a lock on the film's folder, let go of by the
system when its process ends). The library is only ever read.

--voice is a folder the app made (giveVoice, src/server/workshop/voice.ts): voices/was.json, the film's voices/cast.json as
it was read ("" for none), voices/cast.json with the new row, and the recordings in voices/options/.

In Blender it only makes the names (rename()): tools/previz/blender_run.py tools/blender/cast_model.py -- --from <.blend>
--to <new .blend> --cid <CID> [--names <out.json>] [--build]. Every datablock called C01-... is called <CID>-..., of any
kind; what points at one (a parent, a modifier, a driver, a constraint, an animation) follows it, since Blender points at
the block and not at its name. Bones, vertex groups, shape keys' own names and action slots are the model's, not the
character's, and its records name them: they stay. The written file is opened again and must hold the same things under the
new names (facts()), else nothing is kept. --build puts it in the fast lane: it renders nothing.
Tested by tools/blender/test_cast_model.py (plain Python, Blender stood in for) and scripts/workshop-cast-test.ts."""
import contextlib, fcntl, glob, hashlib, json, os, re, secrets, shutil, signal, subprocess, sys, time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film_video
import model as models
from model import ModelError, NoModel

OLD = models.BENCH_CID + '-'
JOURNAL = 'journal.json'
DONE = 'done.json'                                              # the journal's name once all of it is in the film
WHO = 'who.txt'                                                 # the character in words, from the start
LEFT_OUT = re.compile(r'^(?:review|preview)/|^check/bench\.json$')      # the Workshop's, not a film's
FRONT = 'review/front.png'                                      # but the picture from the front, kept as front.png
FROM_LIBRARY = os.path.join('check', 'library.json')
FILM_JSON, CAST_JSON, VOICES_JSON = (os.path.join(*p) for p in (('previz', 'film.json'), ('blender', 'cast.json'), ('voices', 'cast.json')))
SAME_HEIGHT = 0.005                                             # m: a height that differs by less is the same


class Ask(ModelError):
    """Refused until the owner says yes to one thing; asks: what it is, as data (--json prints it)"""
    def __init__(self, words, **asks):
        super().__init__(words)
        self.asks = asks


def _json(data):
    return json.dumps(data, indent=1, ensure_ascii=False) + '\n'


def _text(path):
    """A file as it is, None when it is not there"""
    try:
        with open(path, encoding='utf-8', newline='') as fh:
            return fh.read()
    except FileNotFoundError:
        return None


# ---------------------------------------------------------------- one cast at a time, and taking one back
@contextlib.contextmanager
def only_cast(film):
    """The film's folder locked for as long as this process lives; ModelError when another cast is at work in it"""
    fd = os.open(film, os.O_RDONLY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ModelError('refused: another character is being cast into this film right now; wait until it is done') from None
        yield
    finally:
        os.close(fd)


def left_over(film):
    """The folders of casts that did not end (or of one at work: only_cast() tells)"""
    return sorted(glob.glob(os.path.join(glob.escape(film), '.cast-*.nosync')))


def _at(data, keys):
    """(the object that holds the last of keys, whether it has it)"""
    for k in keys[:-1]:
        data = data.get(k) if isinstance(data, dict) else None
    return data, isinstance(data, dict) and keys[-1] in data


def _clear_writer(path):
    """What a writer killed in the middle of path left there: its lock, and the new file beside it that was not moved in yet.
    A lock at work is let go of in milliseconds; one still the same after a second is nobody's"""
    lock = path + '.lock'
    same = lambda: (lambda st: (st.st_ino, st.st_mtime_ns))(os.stat(lock))
    try:
        was, since, end = same(), time.monotonic(), time.monotonic() + 3
        while time.monotonic() - since < 1:
            time.sleep(0.05)
            if same() != was:                                     # another writer's by now (or a shared disk that settles its times)
                was, since = same(), time.monotonic()
            if time.monotonic() > end:
                return
        for tmp in glob.glob(os.path.join(glob.escape(os.path.dirname(path)), f'.{glob.escape(os.path.basename(path))}.*')):
            os.remove(tmp)
        os.remove(lock)
    except FileNotFoundError:
        pass


def _put_back(path, change):
    """A JSON file this cast wrote, as it was before: whole when nobody wrote it since, else only this cast's own keys, those
    that still say what it wrote"""
    if _text(path) in (None, change['before']):
        return
    with models.locked(path):
        now, before, after = _text(path), change['before'], change['after']
        if now is None or now == before:
            return
        if now != after:
            try:
                data, was, ours = json.loads(now), json.loads(before or '{}'), json.loads(after)
            except ValueError:
                return
            for keys in change['keys']:
                (here, has), (old, had), (new, _) = _at(data, keys), _at(was, keys), _at(ours, keys)
                if has and here[keys[-1]] == new[keys[-1]]:
                    if had:
                        here[keys[-1]] = old[keys[-1]]
                    else:
                        del here[keys[-1]]
            before = _json(data)
        if before is None:
            os.remove(path)
        else:
            models.write_whole(path, before, path)


def _sums(path):
    """The sums of a file, or of a folder's files and links, by name"""
    if os.path.isdir(path) and not os.path.islink(path):
        sums, links = models._files(path)
        return {**sums, **{x: 'a link' for x in links}}
    return {'': 'a link' if os.path.islink(path) else models.file_sum(path)}


def _whole(film, part, j):
    """Whether a cast that was cut off had done all of it, and only the tidying up was left: every move, and every JSON file
    written (the journal says so, or, in the moment before it does, each file holds what the cast wrote). Never one that was
    being taken back already: its lists may be as they were, with every file still in the film"""
    if j.get('undoing'):
        return False
    if any(os.path.lexists(os.path.join(part, name)) for name in j['new']):
        return False
    def written(name, change):
        try:
            data, ours = json.loads(_text(os.path.join(film, name)) or 'null'), json.loads(change['after'])
        except ValueError:
            return False
        return all(has and here[keys[-1]] == new[keys[-1]] for keys in change['keys'] for (here, has), (new, _) in [(_at(data, keys), _at(ours, keys))])
    return bool(j.get('written')) or all(written(*x) for x in j['files'].items())


def _still_named(film, j):
    """Which of a cast's moved files the film's own lists still name after its rows were put back: a recording in voices/,
    and the version with its sources and picture when a pin shows it"""
    voices = ''.join(_text(os.path.join(film, 'voices', n)) or '' for n in ('cast.json', 'options.json'))
    try:
        pins = [p for p in json.loads(_text(os.path.join(film, CAST_JSON)) or '{}')['cast'].values() if isinstance(p, dict)]
    except (ValueError, KeyError, TypeError, AttributeError):
        pins = []
    shown = any([p.get('cid'), p.get('version')] == j['pin'] for p in pins)
    return {name for name in j['new'] if (name in voices if name.startswith('voices' + os.sep) else shown)}


def _take_back(film, part):
    """What a cast moved into the film, by its journal, out again; safe to run twice, and after a kill at any point. What was
    changed since, or is still named by a row somebody wrote since, stays in the film: those names. None: it had moved nothing"""
    path = os.path.join(part, JOURNAL)
    if not os.path.isfile(path):
        return None                                               # it moved nothing yet, or it was done
    with open(path, encoding='utf-8') as fh:
        j = json.load(fh)
    # from here on it is never to be finished, wherever this stops
    models.write_whole(path, _json({**{k: v for k, v in j.items() if k != 'written'}, 'undoing': True}))
    for name, change in reversed(list(j['files'].items())):
        _put_back(os.path.join(film, name), change)
    # a move is one step: still in the part folder, or in the film
    moved = [n for n in j['new'] if not os.path.lexists(os.path.join(part, n)) and os.path.lexists(os.path.join(film, n))]
    stay = {n for n in moved if _sums(os.path.join(film, n)) != j['new'][n]} | (_still_named(film, j) & set(moved))
    if any(not n.startswith('voices' + os.sep) for n in stay):    # a version that stays needs its sources, and has its picture
        stay |= {n for n in moved if not n.startswith('voices' + os.sep)}
    for name in reversed(moved):
        if name not in stay:
            os.makedirs(os.path.dirname(os.path.join(part, name)), exist_ok=True)
            os.rename(os.path.join(film, name), os.path.join(part, name))
    for name in reversed(j['made']):
        with contextlib.suppress(OSError):                        # not empty: somebody else's file is in it
            os.rmdir(os.path.join(film, name))
    os.remove(path)
    return sorted(stay)


def _tidy(part):
    """The part folder away, its WHO first: cut off in the middle of it, nothing is left that speaks of a cast that was undone"""
    with contextlib.suppress(OSError):
        os.remove(os.path.join(part, WHO))
    shutil.rmtree(part, ignore_errors=True)


UNDONE = 'The cast of {} was cut off, so it was undone. Cast the character again.'


def undo(film):
    """Every cast into the film that was cut off, settled: finished when only its tidying up was left (work done since then is
    never lost), else taken back. A line for each in plain words, for the owner. Under only_cast(). ModelError"""
    said = []
    for part in left_over(film):
        path = os.path.join(part, JOURNAL)
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as fh:
                j = json.load(fh)
            for name in j['files']:
                _clear_writer(os.path.join(film, name))
            try:
                if _whole(film, part, j) and not _problems(film, j['version'], j['tags']):
                    os.rename(path, os.path.join(part, DONE))
                    said.append(f'The cast of {j["who"]} was cut off at its very end. Everything was there, so it is finished now.')
                else:
                    stay = _take_back(film, part)
                    said.append(UNDONE.format(j['who']) + (f' These stayed in the film, since they were changed or used meanwhile: {", ".join(stay)}.' if stay else ''))
            except models.Changed as e:
                raise ModelError(f'refused: a cast that was cut off could not be settled yet: {e}') from None
        elif os.path.isfile(os.path.join(part, WHO)) and not os.path.isfile(os.path.join(part, DONE)):
            said.append(UNDONE.format(_text(os.path.join(part, WHO))))   # it had moved nothing yet: Blender was at work, most likely
        _tidy(part)
    return said


def _commit(film, part, new, files, check, who, pin, version, tags):
    """new (paths in part, as they are to be in the film) moved in, then files ({path: {before, after, keys}}) written, then
    check(), whose problems refuse it. All of it or, on any failure, nothing. Done when the journal is renamed DONE. who: the character
    in words, pin: [cid, version], version: its folder, tags: its previz tags, for undo()"""
    made = []
    for name in [*new, *files]:
        d = os.path.dirname(name)
        up = []
        while d and d not in made and not os.path.isdir(os.path.join(film, d)):
            up.append(d)
            d = os.path.dirname(d)
        made += reversed(up)
    journal = os.path.join(part, JOURNAL)
    with open(journal + '.part', 'w', encoding='utf-8') as fh:
        j = {'who': who, 'pin': pin, 'version': version, 'tags': tags, 'made': made, 'new': {name: _sums(os.path.join(part, name)) for name in new}, 'files': files}
        fh.write(_json(j))
        fh.flush()
        os.fsync(fh.fileno())
    os.rename(journal + '.part', journal)
    try:
        for d in made:
            os.mkdir(os.path.join(film, d))
        for name in new:
            if os.path.lexists(os.path.join(film, name)):
                raise ModelError(f'refused: {name} came into the film while the character was being cast; nothing was changed, try again')
            os.rename(os.path.join(part, name), os.path.join(film, name))
        for name, change in files.items():
            models.replace_whole(os.path.join(film, name), change['before'], change['after'])
        models.write_whole(journal, _json({**j, 'written': True}))
        probs = check()
        if probs:
            raise ModelError('\n'.join(f'refused: the film would have a problem: {p}' for p in probs))
        os.rename(journal, os.path.join(part, DONE))
    except BaseException as e:
        try:
            _take_back(film, part)
        except (models.Changed, OSError) as x:                    # the journal stays, and undo() goes on from there
            raise ModelError(f'refused: the character could not be cast, and the film could not be put back yet ({x}). Look at the Characters page again: it finishes that') from None
        if isinstance(e, models.Changed):
            raise ModelError(f'refused: {e}. The film was put back as it was; try again') from None
        if isinstance(e, OSError):
            raise ModelError(f'refused: the film could not be written ({e}); it was put back as it was') from None
        raise


# ---------------------------------------------------------------- what is asked, checked
def approved(ref, files=None):
    """The library version a cast may take, as (folder, meta, v, record), looked at now: model.py's check has no problem,
    v is the approved version, of a character that is not discarded, handed in with the sums whose sum is files (when
    given). ModelError, NoModel"""
    if not models.FROM.fullmatch(ref):
        raise ModelError(f'refused: {ref} is not library:<id>@v<n>')
    model_id, v = ref[len('library:'):].rsplit('@v', 1)
    folder, v = os.path.join(models.models_root(), model_id), int(v)
    if not os.path.isfile(os.path.join(folder, models.META_FILE)):
        raise NoModel(f'no such model in the library: {model_id}')
    meta, state, probs, _ = models.library_problems(folder)
    if probs:
        raise ModelError(f'refused: {model_id} does not pass its check: ' + '; '.join(probs[:3]) + (f' and {len(probs) - 3} more' if len(probs) > 3 else ''))
    if state['approved'] is None:
        raise ModelError(f'refused: no version of {model_id} is approved')
    if state['approved'] != v:
        raise ModelError(f'refused: v{v} is not the approved version of {model_id}, v{state["approved"]} is')
    if 'discarded' in (meta.get('tags') or []):
        raise ModelError(f'refused: {model_id} is discarded')
    if meta['type'] != 'character':
        raise ModelError(f'refused: {model_id} is a prop; only a character is cast')
    if files is not None and handed_in_as(_round(meta, v)['sums']) != files:
        raise ModelError(f'refused: v{v} of {model_id} is not the version that was approved: its files are others')
    with open(os.path.join(folder, f'v{v}', 'model.json'), encoding='utf-8') as fh:
        return folder, meta, v, json.load(fh)


def _round(meta, v):
    return next(r for r in meta['rounds'] if r.get('v') == v)


def handed_in_as(sums):
    """One sum over a version's sums, as the app's handedInAs (src/server/library/models.ts) makes it"""
    pairs = [[k, sums[k]] for k in sorted(sums, key=lambda s: s.encode('utf-16-be'))]     # JavaScript's order
    return 'sha256:' + hashlib.sha256(json.dumps(pairs, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def film_style(film):
    """The style a film is made in (style.py of_film()). ModelError when the film is not on Blender, or it cannot be told"""
    found = film_video.read_film(film)
    video = film_video.brief_video(found[1])[0] if found else None
    if (video or {}).get('backend') != 'blender':
        raise ModelError('refused: this film is not made in Blender, and only a Blender film casts a character from the Workshop')
    try:
        return models.styles.of_film(film)
    except models.styles.NoStyle:
        raise ModelError('refused: the film names no style yet (its brief, or its frozen copy), so it cannot be told whether the character fits') from None
    except models.styles.StyleError as e:
        raise ModelError(f'refused: the film\'s style has problems, so nothing can be compared with it: {e}') from None


def same_style(record, style, made_in=None):
    """Refused when a character was made in another style than the film's, or in a version of it whose models differ (style.py
    fit()) and made_in, the owner's yes, does not name that version"""
    f, v = models.styles.fit(record['style'], style), record['style']['version']
    if f and f['why'] == 'style':
        raise ModelError(f'refused: it was {f["words"]}; a character goes into films of its own style only')
    if f and made_in != v:
        raise Ask(f'refused: it was {f["words"]}; --made-in {models.n(v)} casts it all the same', ask='style', was=v, **{'is': style['version']}, parts=f['parts'])


def _words(s):
    return ' '.join(re.findall(r'[a-z0-9]+', models.latin(s).lower()))


def _same_name(a, b):
    """Whether two names are one: by their Latin letters when both have some, else as they are written"""
    wa, wb = _words(a), _words(b)
    return wa == wb if wa and wb else ' '.join(a.split()).casefold() == ' '.join(b.split()).casefold()


def _tags(planned, pins, cid, name):
    """The previz tags that show cid: those pinned to it, else the one of film.json's cast that has the character's name, else
    the nameless one whose tag is made from it, else a new one (BAKER, BAKER_2). planned: {TAG: its entry}"""
    ours = sorted(t for t, p in pins.items() if p['cid'] == cid)
    if ours:
        return ours
    mine = models.bench_tag(name)
    own = mine != 'MODEL' or _words(name) == 'model'              # MODEL is every name's that makes no tag: nobody's own
    called = {t: str((e or {}).get('name') or '').strip() for t, e in planned.items() if t not in pins}
    free = [t for t, n_ in called.items() if n_ and _same_name(n_, name)] or [t for t, n_ in called.items() if not n_ and own and t == mine]
    if free:
        if not models.TAG.fullmatch(free[0]):
            raise ModelError(f'refused: the film\'s plan calls {name} "{free[0]}", and such a name may hold only capitals, digits and _, with a letter first. '
                             'Ask Alma to rename it in the plan (previz/film.json) and in the scenes, then cast again')
        return free[:1]
    k = 1
    while (mine if k == 1 else f'{mine}_{k}') in {*planned, *pins}:
        k += 1
    return [mine if k == 1 else f'{mine}_{k}']


def _voices(film, folder, cid):
    """What --voice brings, as (new files as {path in the film: the file}, the change of voices/cast.json)"""
    was, after = (_text(os.path.join(folder, 'voices', n)) for n in ('was.json', 'cast.json'))
    try:
        row = json.loads(after or '')[cid]
        named = {row['preview'], *(x for x in (row['fal'].get('clone_of'), row['fal']['voice'].removeprefix('ref:')) if isinstance(x, str) and x.startswith('voices/options/'))}
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ModelError('refused: the voice that should come along cannot be read') from None
    before = _text(os.path.join(film, VOICES_JSON))
    if (before or '') != (was or ''):
        raise ModelError('refused: the film\'s voices changed while the character was being cast; nothing was changed, try again')
    new = {}
    for name in sorted(named):
        have, there = os.path.join(folder, name), os.path.join(film, name)
        if not re.fullmatch(r'voices/options/[^/\\]+', name) or not os.path.isfile(have) or os.path.islink(have):
            raise ModelError(f'refused: {name}, a recording of its voice, is not there')
        if not os.path.lexists(there):
            new[name] = have
        elif not os.path.isfile(there) or models.file_sum(there) != models.file_sum(have):
            raise ModelError(f'refused: {name} is in the film already, and is another recording')
    return new, {'before': before, 'after': after, 'keys': [[cid]]}


# ---------------------------------------------------------------- the copy
def _names_in(data, renamed):
    """A check file's data with every name Blender changed changed with it, wherever it stands on its own in a text"""
    if not renamed:
        return data
    rx = re.compile(r'(?<![\w-])(?:%s)(?![\w-])' % '|'.join(re.escape(n) for n in sorted(renamed, key=len, reverse=True)))
    say = lambda s: rx.sub(lambda m: renamed[m.group(0)], s)
    def walk(x):
        if isinstance(x, dict):
            return {say(k): walk(v) for k, v in x.items()}
        return [walk(v) for v in x] if isinstance(x, list) else say(x) if isinstance(x, str) else x
    return walk(data)


def _record(data, cid, k, renamed):
    """model.json for the film: its id, version and the rig's names (the armature, an own rig's actions); the rest as it was"""
    out = dict(data, id=cid, version=k)
    rig = data.get('rig')
    if isinstance(rig, dict):
        new = lambda x: renamed.get(x, x) if isinstance(x, str) else x
        rig = {key: new(v) if key == 'armature' else v for key, v in rig.items()}
        if isinstance(rig.get('clips'), dict):
            rig['clips'] = {verb: dict(c, action=new(c['action'])) for verb, c in rig['clips'].items()}
        out['rig'] = rig
    return out


def _copy_version(folder, v, sums, to, blend):
    """v<v>'s files copied to the folder to, its .blend to blend, each still what it was handed in as"""
    top = os.path.join(folder, f'v{v}')
    for name, was in sums.items():
        if LEFT_OUT.search(name) and name != FRONT:
            continue
        have = os.path.join(top, name)
        if not models._unlinked(top, have):
            raise ModelError(f'refused: {name} is reached through a symbolic link')
        dest = blend if name == f'{os.path.basename(folder)}-model-v{v}.blend' else os.path.join(to, 'front.png' if name == FRONT else name)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        models._copy_same(have, dest, was)


def _sources(folder, record, there, to):
    """The source files the record names copied to to, those the film has not got; the record with the names they have there"""
    record, copied = json.loads(json.dumps(record)), []
    for key, name in models.sources(record):
        have = os.path.join(folder, 'source', name)
        if not models._unlinked(folder, have):
            raise ModelError(f'refused: source/{name} is reached through a symbolic link')
        called = models._picture_name(have, [os.path.join(there, name)])
        if called != name:
            p = record['provenance']
            if key == 'provenance.file':
                p['file'] = called
            else:
                p['base']['ref'] = f'source/{called}'
        if not os.path.lexists(os.path.join(there, called)):
            os.makedirs(to, exist_ok=True)
            models._copy_same(have, os.path.join(to, called), models.file_sum(have))
            copied.append(called)
    return record, copied


def in_blender(blend, to, cid):
    """rename() run in Blender, through the slot wrapper: {old name: new name}. Blender goes when this process is stopped"""
    names = to + '.names.json'
    run = [sys.executable, os.path.join(models.styles.STUDIO, 'tools', 'previz', 'blender_run.py'), os.path.abspath(__file__), '--', '--build',
           '--from', blend, '--to', to, '--cid', cid, '--names', names]
    p = subprocess.Popen(run, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', start_new_session=True)
    try:
        said, _ = p.communicate()
    except BaseException:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        raise
    if p.returncode or not os.path.isfile(to) or not os.path.isfile(names):
        why = [l for l in said.splitlines() if l.startswith('cast_model: ')] or [l for l in said.splitlines() if 'Error' in l] or ['it stopped without a word']
        raise ModelError(f'refused: Blender could not make the film\'s copy of the character: {why[-1].removeprefix("cast_model: ")}')
    with open(names, encoding='utf-8') as fh:
        renamed = json.load(fh)
    os.remove(names)
    return renamed


def cast(film, cid, ref, name=None, files=None, over=None, height_was=None, voice=None, made_in=None, renamer=in_blender):
    """The library version ref (library:<id>@v<n>) cast into film as cid, as the docstring at the top says. name: who the
    character is in the film (default: as the film has them, else the model's own name); files: the sum of the approved
    version's files; over: the version of cid's model it takes the place of; height_was: the height film.json has now, when
    it is another; made_in: the style version it was made in, when that differs; voice: the folder of its default voice; renamer: what makes the names (in_blender()). Returns {cid, name,
    folder, version, tags, height, from, over, picture, voice}. NoModel, ModelError: the film is as it was"""
    film = os.path.abspath(film)
    if not os.path.isdir(film):
        raise NoModel(f'no such film: {film}')
    if not models.CID.fullmatch(cid):
        raise ModelError(f'refused: {cid} is not a character id (C01, C02 ...)')
    with only_cast(film):
        undo(film)
        folder, meta, v, record = approved(ref, files)
        same_style(record, film_style(film), made_in)
        return _cast(film, cid, ref, name, over, height_was, voice, renamer, folder, meta, v, record, files)


def _cast(film, cid, ref, name, over, height_was, voice, renamer, folder, meta, v, record, files):
    # the film as it is
    cast_text, plan_text = (_text(os.path.join(film, n)) for n in (CAST_JSON, FILM_JSON))
    cast_list = {'cast': {}}
    if cast_text is not None:
        cast_list, probs = models.parse(cast_text, models.cast_problems, os.path.join(film, CAST_JSON))
        if probs:
            raise ModelError('\n'.join(f'refused: the film\'s cast list (blender/cast.json) has a problem: {p}' for p in probs))
    try:
        plan = json.loads(plan_text) if plan_text is not None else {}
        planned = {t.upper(): (t, dict(e or {})) for t, e in (plan.get('cast') or {}).items()}
    except (ValueError, TypeError, AttributeError):
        raise ModelError('refused: the film\'s previz plan (previz/film.json) cannot be read') from None
    single = models._single(models._cast_folders(film).get(cid, []))
    if len(single) > 1:
        raise ModelError(f'refused: {cid} has {len(single)} cast folders ({", ".join(single)}); a character has one')
    name = models._one_line(name or (models.cast_name(single[0]) if single else meta['name']))
    who = single[0] if single else f'{cid}-{_words(name).replace(" ", "-") or meta["id"]}'
    here = os.path.join('cast', who, 'model')
    pins = cast_list['cast']
    tags = _tags({t: e for t, (_, e) in planned.items()}, pins, cid, name)

    # what the owner has to say yes to
    has = pins[tags[0]] if tags[0] in pins else None
    if has and has.get('from') == ref and os.path.isfile(models.version_file(film, cid, int(has['version'])) or ''):
        raise ModelError(f'refused: {meta["name"]} v{v} is {name} ({cid}) in this film already')
    if has and int(has['version']) != over:
        raise ModelError(f'refused: {name} ({cid}) has a model already, v{int(has["version"])}{" from " + has["from"] if has.get("from") else ""}; '
                         f'--over {int(has["version"])} puts the new one in its place')
    if not has and over is not None:
        raise ModelError(f'refused: {name} ({cid}) has no model that v{over} could be; look at the film again')
    height = record['height']
    for t in tags:
        at = planned.get(t, (t, {}))[1].get('height')
        if models.is_num(at) and abs(at - height) > SAME_HEIGHT and not (height_was is not None and abs(at - height_was) <= SAME_HEIGHT):
            raise Ask(f'refused: the film has {name} at {models.n(at)} m and the character is {models.n(height)} m tall; --height-was {models.n(at)} takes the character\'s', **{'ask': 'height', 'was': at, 'is': height})

    part = os.path.join(film, f'.cast-{secrets.token_hex(4)}.nosync')
    try:
        os.mkdir(part)
        models.write_whole(os.path.join(part, WHO), f'{name} ({cid})')
        k = max(models.versions(os.path.join(film, here)), default=0) + 1
        version = os.path.join(here, f'v{k}')
        built = os.path.join(part, version)
        blend = os.path.join(built, f'{cid}-model-v{k}.blend')
        same = cid + '-' == OLD                                  # the library's own name: there is nothing to change
        given = blend if same else os.path.join(part, 'library.blend')
        sums = _round(meta, v)['sums']
        os.makedirs(built)
        _copy_version(folder, v, sums, built, given)
        renamed = {} if same else renamer(given, blend, cid)
        record, copied = _sources(folder, _record(record, cid, k, renamed), os.path.join(film, here, 'source'), os.path.join(part, here, 'source'))
        for path in sorted(glob.glob(os.path.join(glob.escape(built), 'check', '*.json'))):
            with open(path, encoding='utf-8') as fh:
                data = _names_in(json.load(fh), renamed)
            if isinstance(data, dict) and data.get('cid') == models.BENCH_CID:
                data.update(cid=cid, version=k)
            models.write_whole(path, _json(data))
        os.makedirs(os.path.join(built, 'check'), exist_ok=True)
        for file, data in ((os.path.join(built, 'model.json'), record),
                           (os.path.join(built, FROM_LIBRARY), {'from': ref, 'at': models.now(), 'sha256': sums[f'{meta["id"]}-model-v{v}.blend'], 'names': len(renamed)})):
            models.write_whole(file, _json(data))
        new = [version] + [os.path.join(here, 'source', x) for x in copied]

        picture = None
        if os.path.isfile(os.path.join(built, 'turntable.png')):
            picture = os.path.join('cast', who, models.next_pick(os.path.join(film, 'cast', who)))
            shutil.copyfile(os.path.join(built, 'turntable.png'), os.path.join(part, picture))
            new.append(picture)

        changes = {}
        if voice:
            sound, changes[VOICES_JSON] = _voices(film, os.path.abspath(voice), cid)
            for to, have in sound.items():
                os.makedirs(os.path.dirname(os.path.join(part, to)), exist_ok=True)
                shutil.copyfile(have, os.path.join(part, to))
                new.append(to)
        # the plan's entry keeps whatever else it says; a new one is the height and the name
        entries = {planned.get(t, (t,))[0]: {**({} if t in planned else {'name': name}), **planned.get(t, (t, {}))[1], 'height': height} for t in tags}
        if any((plan.get('cast') or {}).get(t) != e for t, e in entries.items()):
            after = {**plan, 'cast': {**(plan.get('cast') or {}), **entries}}
            changes[FILM_JSON] = {'before': plan_text, 'after': _json(after), 'keys': [['cast', t] for t in entries]}
        pin = {'cid': cid, 'version': k, 'from': ref}
        changes[CAST_JSON] = {'before': cast_text, 'after': _json({**cast_list, 'cast': {**pins, **{t: pin for t in tags}}}), 'keys': [['cast', t] for t in tags]}

        if approved(ref, files)[1] != meta:                       # the library again, after Blender's seconds
            raise ModelError(f'refused: {meta["id"]} changed in the library while it was being cast; nothing was changed, try again')
        _commit(film, part, new, changes, lambda: _problems(film, version, tags), f'{name} ({cid})', [cid, k], version, tags)
        return {'cid': cid, 'name': name, 'folder': os.path.join('cast', who), 'version': k, 'tags': tags, 'height': height, 'from': ref,
                'over': over, 'picture': picture, 'voice': bool(voice)}
    except OSError as e:
        raise ModelError(f'refused: the character could not be copied into the film ({e}); nothing was changed') from None
    finally:
        if not os.path.isfile(os.path.join(part, JOURNAL)):       # one that could not be taken back waits for undo()
            _tidy(part)


def _problems(film, version, tags):
    """What model.py check --film says of the new version and its pins"""
    mine = os.path.join(film, version, 'model.json')
    out = []
    for path, _, probs in models._film_files(film):
        if path == mine:
            out += probs
        elif path == models.cast_file(film):
            out += [p for p in probs if any(p.startswith(f'cast.{t}') for t in tags)]
    return out


# ---------------------------------------------------------------- in Blender
def rename(blend, to, cid):
    """blend written to `to` with every datablock C01-... called <cid>-..., {old: new}. The file holds what blend's did, no
    more: what a scene needs came with the names in it. ValueError when it would not be the same character"""
    import bpy
    with bpy.data.libraries.load(blend) as (src, _):
        held = {kind: list(getattr(src, kind)) for kind in dir(src) if not kind.startswith('_') and isinstance(getattr(src, kind), list)}
    held = {kind: names for kind, names in held.items() if names and kind not in ('scenes', 'screens', 'workspaces', 'window_managers')}
    bpy.ops.wm.open_mainfile(filepath=blend, load_ui=False, use_scripts=False)
    blocks = {kind: [getattr(bpy.data, kind)[n] for n in names] for kind, names in held.items()}
    new = lambda n: cid + '-' + n[len(OLD):] if n.startswith(OLD) else n
    want, renamed = facts(blocks, new), {}
    for kind, xs in blocks.items():
        taken = {x.name for x in xs}
        for x in xs:
            n = x.name
            if new(n) == n:
                continue
            if new(n) in taken:
                raise ValueError(f'the model has {n} and {new(n)} already, so one name would stand for two things')
            x.name = renamed[n] = new(n)
            if x.name != new(n):
                raise ValueError(f'{n} could not be called {new(n)}')
    bpy.data.libraries.write(to, {x for xs in blocks.values() for x in xs}, fake_user=True)
    bpy.ops.wm.open_mainfile(filepath=to, load_ui=False, use_scripts=False)
    got = facts({kind: list(getattr(bpy.data, kind)) for kind in held})
    lost = sorted(k for k in {*want, *got} if want.get(k) != got.get(k))
    if lost:
        raise ValueError(f'the copy is not the same as the library\'s: {", ".join(lost[:5])}')
    return renamed


def facts(blocks, called=lambda n: n):
    """What the datablocks are and point at, as {"<kind>/<name>": [...]}: enough to see that a copy is the same character.
    called: the name a block goes by"""
    out = {}
    name = lambda x: called(x.name) if x is not None else None
    numbers = lambda m: [round(v, 6) for row in m for v in row]
    def drivers(x):
        ad = getattr(x, 'animation_data', None)
        return [] if ad is None else [name(ad.action), [[t.name, [[s.name, name(s.action)] for s in t.strips]] for t in ad.nla_tracks],
                                      [[d.data_path, d.array_index, d.driver.type, d.driver.expression, [[v.name, v.type, [[name(t.id), t.data_path, t.bone_target] for t in v.targets]] for v in d.driver.variables]] for d in ad.drivers]]
    for kind, xs in blocks.items():
        for x in xs:
            f = [drivers(x)]
            if kind == 'objects':
                f += [x.type, name(x.parent), x.parent_type, x.parent_bone, name(x.data), numbers(x.matrix_basis), [g.name for g in x.vertex_groups], [name(s.material) for s in x.material_slots],
                      [[m.name, m.type, name(getattr(m, 'object', None))] for m in x.modifiers], sorted(x.keys()),
                      [[b.name, [[c.name, c.type, name(getattr(c, 'target', None)), getattr(c, 'subtarget', None)] for c in b.constraints]] for b in x.pose.bones] if x.pose else []]
            elif kind == 'meshes':
                f += [len(x.vertices), len(x.polygons), [round(v, 5) for c in ((min, max) if len(x.vertices) else ()) for i in range(3) for v in [c(p.co[i] for p in x.vertices)]], [a.name for a in x.attributes], [u.name for u in x.uv_layers],
                      name(x.shape_keys), [k.name for k in x.shape_keys.key_blocks] if x.shape_keys else [], drivers(x.shape_keys) if x.shape_keys else []]
            elif kind == 'armatures':
                f += [[[b.name, name(b.parent), [round(v, 6) for v in (*b.head_local, *b.tail_local)]] for b in x.bones]]
            elif kind == 'images':
                f += [list(x.size), x.source, x.packed_file.size if x.packed_file else None]
            elif kind == 'materials' and x.node_tree:
                f += [[[n.name, n.type, name(getattr(n, 'image', None))] for n in x.node_tree.nodes], len(x.node_tree.links), drivers(x.node_tree)]
            elif kind == 'actions':
                f += [[round(v, 4) for v in x.frame_range], [s.identifier for s in getattr(x, 'slots', [])]]
            out[f'{kind}/{name(x)}'] = f
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser(description='The names of a library character\'s .blend made a film\'s (in Blender)')
    ap.add_argument('--from', dest='blend', required=True)
    ap.add_argument('--to', required=True)
    ap.add_argument('--cid', required=True)
    ap.add_argument('--names')
    ap.add_argument('--build', action='store_true', help='blender_run.py\'s fast lane: this renders nothing')
    A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    try:
        if not models.CID.fullmatch(A.cid):
            raise ValueError(f'{A.cid} is not a character id')
        if os.path.lexists(A.to):
            raise ValueError(f'{A.to} is there already')
        renamed = rename(os.path.abspath(A.blend), os.path.abspath(A.to), A.cid)
    except Exception as e:
        print(f'cast_model: {" ".join(str(e).split())}', flush=True)
        raise
    if A.names:
        with open(A.names, 'w', encoding='utf-8') as fh:
            fh.write(_json(renamed))
    print(f'cast_model: {len(renamed)} names of {models.BENCH_CID} are {A.cid}\'s in {os.path.basename(A.to)}')


if __name__ == '__main__':
    main()
