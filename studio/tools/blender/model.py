"""A Blender model's record, as data: what it is, where it came from, how it is rigged and how its mouth works.

Each version of a character (or prop) has one model.json beside its .blend: $FILM/cast/<CID>-<name>/model/v<N>/ in a film,
<library>/models/<id>/v<N>/ in the library; model/source/ (or models/<id>/source/) keeps the files as received, for
every version. A film's blender/cast.json pins each previz tag to a character and one model version. The schema:
tools/blender/README.md, Models.

    python tools/blender/model.py check <model.json | v<N> folder | cast.json | models/<id> folder | <id>>
    python tools/blender/model.py check --film <film>
    python tools/blender/model.py credits --film <film> [--json]
    python tools/blender/model.py new <id> --name <name> --type character|prop --style <id> --asked "<brief>" [--start build|generate|refine] [--by owner|alma]
    python tools/blender/model.py next <id | models/<id> folder> [--asked "<what changes>"]
    python tools/blender/model.py hand-in <id | models/<id> folder> [--no-sheet "<why>"]
    python tools/blender/model.py look <id> [--v <n>]
    python tools/blender/model.py approve <id> --v <n> --files <sum> --looked "<what was looked at>" [--despite "<what a check found>: <why it may stay>" …]   (the user's own assistant's, never Alma's)
    python tools/blender/model.py bench <id | models/<id> folder> [--height <m>]
    python tools/blender/model.py base <id | models/<id> folder> --from <a model file | library:<id>@v<n>> [--provenance <json>]
    python tools/blender/model.py publish <id | models/<id> folder> --bench-version <k>
    python tools/blender/model.py pick <film> <CID> <N>
    python tools/blender/model.py cast <film> <CID> --from library:<id>@v<n> [...]   (the app's alone: cast_model.py)
    python tools/blender/model.py clips <film> <CID> <N> [--set <verb>=<action> ...] [--drop <verb> ...] [--stride <verb>=<m> ...]
        [--loop <verb>=yes|no ...]

check prints "ok: <id> <name> v<n> (<file>)" (a cast list: "ok: cast list, <n> tags (<file>)"), or every problem, one
"<file>: <key>: <problem>" line each. A file named cast.json is checked as a cast list. A model.json in a model folder
must match it: its id, its version, the .blend beside it and its files in source/.
check --film checks every cast/*/model/v*/model.json and blender/cast.json, one line per file, and that each pin finds
its model, in the film's style and under a tag of previz/film.json (a broken blender/style.json is a problem).
credits --film prints the credit lines the models pinned in blender/cast.json owe (any CC-BY licence, through a built
model's base too), sorted, each once; --json prints [{tag, cid, version, title, author, licence, url, line}].
A library model, <library>/models/<id>/ with its meta.json, is made in rounds, one version folder v<N>/ each. A version
is open until it is handed in; from then on it is locked and every change goes into v<N+1>. An approved version is a
locked one the owner approved, by a click in the app, or an assistant of theirs for them while they let it (approve); films pin it. (The rule's one home:
tools/blender/README.md, Library models.)
new makes the model's folder, source/ and meta.json, with round 1 open. next prints the folder to write into (the open
version, made when it is not there yet) and, on a second line, why; it never gives a locked one. It is refused while the
latest version waits for the owner's review; on an approved model it needs --asked to open a new round, Alma's.
hand-in locks the open version, once its model.json passes the check, it holds no symbolic link and it has a review sheet
of itself as it is (review_sheet.py; --no-sheet "<why>" lets it through without one, and the round keeps the reason),
records the sums of its files and asks for the owner's review. meta.json is written under meta.json.lock, which the app takes too.
look prints a handed-in version for whoever is to judge it: its files' sum, the pictures of its review sheet, what stands
against approving it (the page's own words) and whose turn it is.
approve is for an assistant the owner has outside this app, and works only while they let it: the switch "Let my assistant
approve for me" on the Workshop page, which only their click turns on. It is no command of Alma's, her Modeler's or any agent
of the app's (scripts/workshop-approve-hook.py refuses it). It approves a character's newest version, handed in and waiting,
whose files are still those of --files (look prints the sum), with its review sheet there and no check left out, once --looked
says what was looked at and each warning and failure is named with a reason, --despite "not a T-pose: its arms hang a little,
and the rig check passed" (its first words are enough); never a version the owner took back. The approval is named for what it is: by "assistant", with
its name and those words, in meta.json and in the app's log of approvals, where it counts only after the owner's own click
on the switch. It spends nothing, chooses no voice, deletes nothing and casts nobody. The bell says it, once.
bench prints the model's bench, <model>/bench/, and on a second line whether it was made: its working film, a Blender
film with one character, C01, in the model's style, where every Blender tool and fal_tts.py run as in a film (a new
one needs --height; an existing one is kept as it is, given only the cards file one from before #115 lacks). It is never
a version, never cast and never listed, and check leaves it out.
base makes ready a model that starts from another one (refine, #115): it copies a file of the user's, or the original a
handed-in version of a library model was made from, into the bench's source/ and writes <id>-base.json beside it, the
`built` provenance with that base, for import_model.py --provenance. The file given is only read. It prints the copy, then
what the model is built on. Refused, with nothing written, when the round is not open, the file is no model file in one
piece (FILES), a licence needs the owner's yes, the chain of bases is too deep, the library version is not as it was handed in
or its original is gone, or the bench has another file of that name. Of the model's own version (a later round), the base
is what that version was started from, never the version.
publish copies bench C01 v<k> into the open version v<n> (the .blend renamed <id>-model-v<n>.blend,
model.json's id and version rewritten, check/bench.json naming the bench version), and into source/ the file it was made
from (check/import.json's, by its sum) with its fal receipt, the parts a fused file was made of, and the pictures its
provenance names; it prints "published: <id> v<n> from bench C01 v<k>"; refused, nothing written, unless the round is open, v<n>/ is empty, the bench is the model's own,
and bench v<k> passes the check with its proportions, weights and mouth checks passed and holds no symbolic link.
check of a library model prints "ok: <id> <name>, <k> versions, <status>[, approved v<n>]", or every problem: meta.json,
each version's model.json (the open one's are listed and do not fail), every file of a locked version added,
missing or changed since it was handed in (by its sums), and the files its default voice needs. The default voice is
chosen in the app only, by the owner; there is no command for it.
pick copies a film model's v<N>/turntable.png (import_model.py renders it) to its cast folder as pick-model.png, or as the
next pick-model-v<k>.png when there is one (the newest is the pick; one is never overwritten), and prints the file. The 2D
sheet's pick.png and pick-v<k>.png are never touched.
cast copies the approved version of a library model into a film as its character, with its pin, picture, height and default
voice, all of it or nothing (cast_model.py says how). It is the owner's press on the film's Characters page and no step of
Alma's: the approval's own click is the app's to look at, before it runs this.
clips prints an own rig's clip table (rig.kind own, #76: import_model.py --own writes a first guess), one "<verb>
<action> (loop, stride 0.5 m, ...)" line each, and with --set (the clip made afresh from its action's import facts),
--drop, --stride or --loop (a clip the import's seam called a one-shot played as a loop, or back: clip_check.py then
measures its seam) edits it in place (a changed table sets checks.weights back to not_run: clip_check.py again), the record checked whole before it is written; refused once blender/cast.json
pins the version (a change is then a new version: import again). Only the table changes, never the mesh or the rig.
Exit 0 ok, 1 problems or refused, 2 no such file, film or model (credits: no cast list; pick: no turntable; clips: no
such version; base: no such model, version or file; publish: no bench, or no such bench version).

    SCHEMA, PROVENANCE, CAST                   model.json's keys, each provenance kind's, the cast list's
    problems(data, where=None) -> [str]        every problem, "<dotted.key>: <problem>"; where enables the folder check
    cast_problems(data, _where=None) -> [str]  a cast list's problems (_where: as problems', unused)
    read(path) -> (data, [problems])           a model.json or cast.json, read and checked (bad JSON is one problem)
    load(path) -> dict                         a model.json with no problems; ModelError
    rig_refusal(data) -> str | None            why a version cannot be rigged (rig.py, rig_meshy.py): rigged already, or
                                               its proportions not measured (the caller adds its own way on)
    model_dir(film, cid) -> path | None        cast/<cid>-<name>/model, when the film has exactly one folder for cid
    cast_name(folder) -> str                   a cast folder's character name ("Grumpy Baker")
    version_file(film, cid, n) -> path | None  that folder's v<n>/model.json
    EXTENTS                                    v<n>/check/extents.json, written once by rig.py --extents
    reserve_version(film, cid) -> n            the version an import builds next; stale part folders removed
    sources(data) -> [(key, name)]             the files a record says are in source/
    missing_sources(data, folder) -> [(key, name)]   those not in <folder>/source/
    part_folder(film, cid, n) -> path          model/.v<n>.part-<pid>: where an import builds v<n>
    publish(part, cid, n) -> n                 the part folder moved into place as v<n>, or the next free version
    provenance_from_receipt(path) -> dict      a generated provenance from a fal receipt (<stem>.fal.json)
    rigged_from_receipt(path, cid) -> (n, provenance) | None   a rigging job's receipt: the version it rigged, and its
                                               provenance (import_model.py; ModelError when it names none, or another's)
    paid_from_receipt(path) -> paid | None     rig.paid from a rigging job's receipt (Meshy's, Hyper3D's); None for
                                               another job's (rig.py --path C, import_model.py --own; ModelError)
    pick(film, cid, n) -> path                 v<n>/turntable.png copied as the cast folder's next pick-model.png
    next_pick(folder) -> name                  the name that next one gets
    VERB, KIT_VERBS, STRIDED, CLIP, LOOK       an own rig's clip keys, the kit's verbs, those with a stride, a clip's and
                                               a look's keys (#76)
    action_words(name) -> [str]                an action's (or a bone's) name as lower-case words, FBX's prefix dropped
    clip_entry(action, verb, facts) -> clip    one clip of the table from its action's import facts
    draft_clips(actions, given, strides) -> {verb: clip}   the import's first clip table (import_model.py --own)
    pairs(given, what, value) -> {verb: x}     ["verb=x", ...] parsed (--clip, --set, --stride)
    clip_line(verb, clip) -> str               "walk Walk (loop, stride 0.5 m)"
    edit_clips(film, cid, n, put, drop, strides, loops) -> record   clips' edit; ModelError once the version is pinned
    file_sum(path) -> "sha256:<hex>"           a file's sum (hand-in's, import_model.py's)
    cast_list(film) -> dict                    blender/cast.json's cast, when it has no problems; NoModel, ModelError
    film_problems(film) -> [(file, [problems])]   every model and the cast list of a film, with the film's own checks
    credits(film) -> [{tag, cid, version, title, author, licence, url, line}]   the credits the pinned models owe
    META, ROUND, APPROVAL                      a library model's meta.json, its rounds and approvals
    models_root(), model_folder(ref)           <library>/models; a model's folder from its id (or the folder itself)
    meta_problems(data, where=None) -> [str]   meta.json's problems; where enables the folder check
    versions(folder) -> [int]                  the v<N> folders there are
    VOICE, VOICE_FAL, voice_files(meta)        its default voice's keys, and the files its voices need (#116)
    preset_of(meta, state, record) -> dict | None   what a film gets: {v, style, height, rig, face, voice, castable}
    model_state(meta, versions) -> {status, lockedThrough, open, approved, approvedVersions, castable}   derived, never stored
    library_problems(folder) -> (meta, state, [problems], [open lines])   a library model's check
    new_model(id, name, type, style, asked, start=None, by='owner') -> folder
    next_version(folder, asked=None) -> (folder, why)            the folder to write into; ModelError when refused
    hand_in(folder, no_sheet=None) -> n        locks the open version; ModelError when refused
    open_version(folder) -> (n, path, made_from)   the open version a review sheet may be written into; refused as hand_in is
    made_from(id, n, sums) -> {file: sum}      the files a sheet is of, as its index.json keeps them
    sheet_problem(review, made_from) -> str | None   why review/ is no sheet of those files
    review_part(folder) -> path                an empty part folder beside the versions, where a sheet is built (#37)
    put_review(folder, n, part) -> path        it moved into place as v<n>/review/, while v<n> is still open
    BENCH, BENCH_CID, BENCH_JSON               bench/, its one character C01, a version's check/bench.json (#114)
    bench_folder(folder) -> path               the model's bench; NoModel when there is none, ModelError when not its own
    bench_tag(name) -> tag                     the bench's previz tag, the name in capitals (GRUMPY_BAKER)
    make_bench(folder, height=None) -> (path, made)   the bench, made or as it is
    FILES                                      the model files that are whole in one file: what a base may be
    base_from(folder, ref, provenance=None) -> (path, block)   base: the copy in the bench's source/, its built provenance
    publish_bench(folder, k) -> (n, k)         bench C01 v<k> copied into the open v<n>; ModelError when refused
The schema is built with tools/blender/schema.py, its style words from style.py.
Standard library only. Tested by tools/blender/test_model.py (and test_review_sheet.py) and the app's scripts/blender-model-test.ts and
scripts/library-model-test.ts (with src/server/library/models.ts, the app's side of library models)."""
import argparse, datetime, glob, hashlib, json, math, os, re, shutil, sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _d in ('previz', 'lib'):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), _d))
import style as styles
from schema import CID, TAG, RIG_KINDS, day, character_id, Leaf, REQUIRED, number, integer, text, one_of, flag, or_null, walk, valid, got, n, is_num, is_whole, rel, read as read_json, parse, replace_whole, replace_held, write_whole, locked, Changed
import person
from person import LATIN, latin                                 # (latin() and its table, as src/lib/latin.ts has them)
from kit.film import Film                                       # plain Python outside Blender
from kit import body as bodies                                  # the proportions record's check (plain Python)

CAST_DIR = re.compile(r'^(C\d+[a-z]?(?:-C\d+[a-z]?)*)-(.+)$')    # the app's (src/server/films/read/cast.ts)
SLUG = styles.STYLE_ID                                          # a library id and a bone-map id: a style id's rule
VERSION_DIR = re.compile(r'^v([1-9]\d*)$')
IMPORT = os.path.join('check', 'import.json')                   # an import's facts (import_model.py); an own rig's bones and actions
EXTENTS = os.path.join('check', 'extents.json')                 # a rigged version's bone extents (rig.py --extents; kit/cast.py reads them)
PART_DIR = re.compile(r'^\.(?:v[1-9]\d*|bench|source|review|review-v[1-9]\d*)\.part-(\d+)$')   # what a run (its process) is still building: v<N>, a bench, a source file's copy, a review sheet
OLD_REVIEW = re.compile(r'^\.review-v([1-9]\d*)\.part-(\d+)$')   # v<N>'s review sheet, set aside while the new one moves in (put_review)
PICK = re.compile(r'^pick-model(?:-v([1-9]\d*))?\.png$')        # a model's turntable picked; never the sheet's pick.png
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
                                 _is(str, lambda v: OWNER_YES.match(v) and day(OWNER_YES.match(v).group(1))), None)},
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
_BONE = lambda v: isinstance(v, str) and 1 <= len(v) <= NAME         # a bone's name
VERB = re.compile(r'^[a-z0-9_]{1,32}$')                         # a clip's key: the verb a scene asks for
KIT_VERBS = ('idle', 'walk', 'run', 'turn', 'sit', 'lie', 'talk', 'look')   # the verbs the kit's helpers play; any other is act()'s
STRIDED = ('walk', 'run')                                       # the clips speed matching needs a stride for
STRIP = 0.05                                                    # a walk or run moving more than this share of the height is made in place (import_model.py --own)
RIG = {
    'kind': one_of(REQUIRED, *RIG_KINDS),
    'map': or_null(Leaf(None, 'a bone-map id (lower case, digits and hyphens)', _is(str, SLUG.fullmatch), None), True),
    'paid': or_null(_block(None, ', '.join(SPEND)), True),
    'skinning': one_of('lbs', 'lbs', 'dqs'),
    'armature': text(None, NAME),
    'root': text(None, NAME),                                   # own (#76): the body's bone
    'feet': Leaf(None, f'a list of different bone names, each a string of 1 to {NAME} characters',
                 _is(list, lambda v: v and all(map(_BONE, v)) and len(set(v)) == len(v)), None),
    'look': or_null(_block(None, 'bone, neck, eyes, max_yaw and max_pitch'), True),
    'hold': or_null(text(None, NAME), True),
    'clips': _block(None, 'a clip for each verb, idle\'s at least'),
    'trails': or_null(_block(None, 'an ear or a tail by name'), True),             # external: what moves along by itself (kit/trails.py)
}
OWN = ('root', 'feet', 'look', 'hold', 'clips')                 # rig keys only an own rig has
TRAIL = {
    'kind': one_of(REQUIRED, 'ear', 'tail', 'hair'),
    'bones': Leaf(REQUIRED, f'a list of different bone names from its root to its tip, each a string of 1 to {NAME} characters',
                  _is(list, lambda v: v and all(map(_BONE, v)) and len(set(v)) == len(v)), None),
    'rest': or_null(Leaf(None, 'a [turn, lift] in degrees, -180 to 180, for each of its bones',
                         _is(list, lambda v: all(isinstance(p, list) and len(p) == 2 and all(is_num(x) and -180 <= x <= 180 for x in p) for p in v)), None), True),
}
TRAIL_NAME = re.compile(r'[a-z]{1,16}(\.[LR])?[0-9]{0,2}')
CLIP = {
    'action': text(REQUIRED, NAME),
    'loop': flag(REQUIRED),
    'stride': number(None, 0.001, 100),
    'layer': one_of('base', 'base', 'over'),
    'hold_last': flag(False),
    'grounded': flag(True),
    'rate': number(1, 0.05, 20),
}
LOOK = {
    'bone': text(REQUIRED, NAME),
    'neck': or_null(text(None, NAME), True),
    'eyes': Leaf(None, 'a point [x, y, z] in metres', _is(list, lambda v: len(v) == 3 and all(map(is_num, v))), None),
    'max_yaw': number(60, 0, 180),
    'max_pitch': number(35, 0, 90),
}
SIZE = {'length': number(REQUIRED, 0.01, 50), 'width': number(REQUIRED, 0.01, 50)}
_KEY = lambda v: isinstance(v, str) and 1 <= len(v) <= NAME          # a shape key's name
IMAGES = 48                         # the most images a mouth card holds: the cues' and the moods'
FACE = {
    'mouth': one_of(REQUIRED, 'texture', 'shape_keys', 'bone', 'none'),
    'shapes': _block(None, 'the letters ' + ' '.join(styles.LETTERS)),
    'images': Leaf(None, f'a list of 1 to {IMAGES} different mouth image names, the X cue\'s first',
                   _is(list, lambda v: 1 <= len(v) <= IMAGES and len(set(map(str, v))) == len(v)
                       and all(isinstance(s, str) and styles.MOUTH_IMAGE.fullmatch(s) for s in v)), None),
    'preset': Leaf(None, 'a face-map id (lower case, digits and hyphens)', _is(str, SLUG.fullmatch), None),
    'jaw': text(None, NAME),
    'blink': one_of('none', 'none', 'texture', 'shape_keys'),
    'brows': one_of('none', 'none', 'texture'),
    'moods': _block(None, 'an object of moods, ' + ', '.join(styles.MOODS) + ', each {mouth, open, eyes, shapes}, or with mouth shape_keys the mixes {brows, lids, mouth, talk} and eyes'),
    'blink_key': Leaf(None, f'a shape-key name, or a list of them, each a string of 1 to {NAME} characters',
                      lambda v: _KEY(v) or (isinstance(v, list) and bool(v) and all(_KEY(k) for k in v)), None),
}
CHECKS = ('not_run', 'pass', 'fail', 'n/a')
# "preview" is never a key here: rig.py --preview's preview.json is a model record marked "preview", and this schema
# refusing that key is one of the three things that keep a preview out of a film (kit/cast.py, rig.py's preview())
SCHEMA = {
    'id': Leaf(REQUIRED, 'a character id (C01, C01a) or a library id (lower case, digits and hyphens)',
               _is(str, lambda v: CID.fullmatch(v) or SLUG.fullmatch(v)), None),
    'name': text(REQUIRED, 40),
    'kind': one_of('character', 'character', 'prop'),
    'version': integer(REQUIRED, 1),
    'made': Leaf(REQUIRED, 'a date, YYYY-MM-DD', lambda v: day(v) is not None, None),
    'height': number(None, 0.05, 20),
    'style': _block(REQUIRED, 'id and version'),
    'provenance': _block(REQUIRED, 'kind and its keys'),
    'rig': or_null(_block(None, ', '.join(RIG)), True),
    'face': or_null(_block(None, ', '.join(FACE)), True),
    'proportions': or_null(_block(None, ', '.join(bodies.KEYS)), True),
    'size': or_null(_block(None, 'length and width'), True),
    'checks': {k: one_of('not_run', *CHECKS) for k in ('proportions', 'weights', 'mouth')},
    'notes': text(''),
}
STYLE = {'id': styles.SCHEMA['id'], 'version': styles.SCHEMA['version']}
CAST = {'cast': _block(REQUIRED, 'a pin for each tag')}
PIN = {
    'cid': character_id(REQUIRED),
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
    elif kind == 'rigid_parts' and _given(rig, RIG, 'map'):
        out.append(f'rig.map: not with kind {kind} (it is rigged to the kit skeleton)')
    elif kind == 'own' and _given(rig, RIG, 'map'):
        out.append('rig.map: not with kind own (an own rig keeps its skeleton and clips: nothing is mapped onto the kit)')
    if kind == 'external' and _absent(rig, RIG, 'armature'):
        out.append('rig.armature: missing (an external rig names its armature in the .blend: rig.py --path C writes it)')
    elif kind == 'own' and _absent(rig, RIG, 'armature'):
        out.append('rig.armature: missing (an own rig names its armature in the .blend: import_model.py --own writes it)')
    elif kind in ('rigid_parts', 'auto_weights') and _given(rig, RIG, 'armature'):
        out.append(f'rig.armature: not with kind {kind} (it is rigged to the kit skeleton)')
    if kind == 'own':
        _own(rig, out)
    elif kind is not None:
        out.extend(f'rig.{k}: not with kind {kind} (only an own rig has its {k})' for k in OWN if _given(rig, RIG, k))
    if kind == 'rigid_parts' and _given(rig, RIG, 'skinning'):
        out.append(f'rig.skinning: not with kind {kind} (a rigid part rides one bone)')
    if isinstance(rig.get('trails'), dict):
        _trails(rig['trails'], kind, out)
    if isinstance(rig.get('paid'), dict):
        walk(rig['paid'], SPEND, 'rig.paid.', 'paid', out, 'key of a paid rig', NEEDS['paid'])
        _spend(rig['paid'], 'rig.paid.', out)
        if kind == 'rigid_parts':
            out.append(f'rig.paid: not with kind {kind} (a paid rig is external, or automatic weights through its map)')
        elif kind == 'auto_weights' and _absent(rig, RIG, 'map'):
            out.append('rig.paid: not with kind auto_weights without its map (path D\'s weights come through a bone map)')


def _trails(trails, kind, out):
    """A path C rig's ears and tails (rig.py finds them): each its kind, its bones, and how it is held"""
    if kind != 'external':
        out.append(f'rig.trails: not with kind {kind} (they are bones of a rig of the model\'s own that follows the kit)')
    for name, t in trails.items():
        key = f'rig.trails.{name}'
        if not TRAIL_NAME.fullmatch(name):
            out.append(f'{key}: not a name (ear.L, ear.R, tail, tail2)')
        if not isinstance(t, dict):
            out.append(f'{key}: an object with {", ".join(TRAIL)} (got {got(t)})')
            continue
        walk(t, TRAIL, key + '.', 'a trail', out, 'trail key', 'an ear or a tail names its bones')
        if isinstance(t.get('rest'), list) and isinstance(t.get('bones'), list) and len(t['rest']) != len(t['bones']):
            out.append(f'{key}.rest: {len(t["rest"])} for {len(t["bones"])} bones')


def _own(rig, out):
    """An own rig's keys (#76): its root bone, its clips (idle's at least; walk and run with their stride), its look"""
    if _absent(rig, RIG, 'root'):
        out.append('rig.root: missing (an own rig names the bone that carries its body)')
    if isinstance(rig.get('look'), dict):
        walk(rig['look'], LOOK, 'rig.look.', 'look', out, 'look key', 'a look names the bone that aims the eyes')
    clips = rig.get('clips')
    if not isinstance(clips, dict):
        if 'clips' not in rig:
            out.append('rig.clips: missing (an own rig plays its own clips: idle at least)')
        return
    for verb, clip in clips.items():
        key = f'rig.clips.{verb}'
        if not VERB.fullmatch(verb):
            out.append(f'{key}: not a verb (lower case, digits and _, 1 to 32 characters)')
        if not isinstance(clip, dict):
            out.append(f'{key}: an object with {", ".join(CLIP)} (got {got(clip)})')
            continue
        walk(clip, CLIP, key + '.', 'a clip', out, 'clip key', 'a clip names its action and whether it loops')
        if verb in STRIDED and _absent(clip, CLIP, 'stride'):
            out.append(f'{key}.stride: missing ({verb} records its metres per cycle at the model\'s height, for speed matching)')
        if clip.get('hold_last') is True and clip.get('loop') is True:
            out.append(f'{key}.hold_last: not with loop (a looping clip has no last frame to hold)')
    if 'idle' not in clips:
        out.append('rig.clips.idle: missing (every character can stand: an own rig needs an idle clip)')


def _mix(v):
    """A shape-key mix, {key: weight 0 to 1}; {} is the rest"""
    return isinstance(v, dict) and all(_KEY(k) and is_num(w) and 0 <= w <= 1 for k, w in v.items())


def _moods(face, mouth, out):
    """A texture face's moods (#158): each mood its two mouth images, at rest and open, its eyes, and (when made since story 4) the image for
    each letter but X; tears: it has them (the tears' meshes)"""
    moods = face.get('moods')
    if not isinstance(moods, dict):
        return
    if mouth not in ('texture', 'shape_keys'):
        out.append(f'face.moods: not with mouth {mouth} (only a texture or a shape-key face has them)')
        return
    for mood, m in moods.items():
        if mood not in styles.MOODS:
            out.append(f'face.moods.{mood}: not a mood ({", ".join(styles.MOODS)})')
        elif mouth == 'shape_keys':
            parts = ('brows', 'lids', 'mouth', 'talk')
            if not isinstance(m, dict) or set(m) - {'tears'} != {*parts, 'eyes'} or m.get('tears', True) is not True or m['eyes'] not in ('open', 'up') or not all(_mix(m[p]) for p in parts):
                out.append(f'face.moods.{mood}: {{{", ".join(parts)}: each a mix {{key: weight 0 to 1}}, eyes: open or up, tears: true or not there}} (got {got(m)})')
        elif not isinstance(m, dict) or set(m) - {'shapes', 'tears'} != {'mouth', 'open', 'eyes'} or m.get('tears', True) is not True or m['eyes'] not in ('open', 'up') \
                or 'shapes' in m and (not isinstance(m['shapes'], dict) or set(m['shapes']) != set(styles.LETTERS) - {'X'}):
            out.append(f'face.moods.{mood}: {{mouth, open: two of face.images, eyes: open or up, shapes: an image for each letter but X, tears: true or not there}} (got {got(m)})')
        else:
            given = {k: m[k] for k in ('mouth', 'open')} | {f'shapes.{c}': n for c, n in m.get('shapes', {}).items()}
            out.extend(f'face.moods.{mood}.{k}: not in face.images (got {got(n)})' for k, n in given.items() if n not in (face.get('images') or []))


def _face(face, out):
    walk(face, FACE, 'face.', 'face', out, 'face key', 'a face has its mouth')
    mouth, blink = valid(face, FACE, 'mouth'), valid(face, FACE, 'blink')
    shapes, wrong = face.get('shapes'), True
    if mouth in ('bone', 'none') and _given(face, FACE, 'shapes'):
        out.append(f'face.shapes: not with mouth {mouth} (only texture and shape_keys map the cues)')
    elif mouth == 'shape_keys' and _absent(face, FACE, 'shapes'):
        out.append('face.shapes: missing (mouth shape_keys maps each cue to one of the model\'s shape keys)')
    elif mouth in ('texture', 'shape_keys') and isinstance(shapes, dict):
        wrong = styles.cue_letters(shapes)
        if wrong:
            out.append(f'face.shapes: {wrong}')
        else:
            was = len(out)
            for c in styles.LETTERS:
                v = shapes[c]
                if mouth == 'texture' and not (isinstance(v, str) and styles.MOUTH_IMAGE.fullmatch(v)):
                    out.append(f'face.shapes.{c}: {styles.MOUTH_IMAGE_RULE} (got {got(v)})')
                elif mouth == 'shape_keys' and not (_KEY(v) or _mix(v)):
                    out.append(f'face.shapes.{c}: a shape-key name (a string of 1 to {NAME} characters), or a mix '
                               f'{{key: weight 0 to 1}} ({{}}: the rest) (got {got(v)})')
            wrong = len(out) > was
        images = valid(face, FACE, 'images')
        if mouth == 'texture' and images and not wrong:
            lost = sorted({v for v in shapes.values() if v not in images})
            if lost:
                out.append(f'face.images: {", ".join(lost)} not in it (every image face.shapes names is)')
            elif images[0] != shapes['X']:
                out.append(f'face.images: the first is the X cue\'s, {shapes["X"]} (got {got(images[0])})')
    _moods(face, mouth, out)
    if mouth not in (None, 'texture') and _given(face, FACE, 'images'):
        out.append(f'face.images: not with mouth {mouth} (only a texture mouth has images)')
    if mouth not in (None, 'shape_keys') and _given(face, FACE, 'preset'):
        out.append(f'face.preset: not with mouth {mouth} (a preset maps shape keys)')
    if mouth == 'bone' and _absent(face, FACE, 'jaw'):
        out.append('face.jaw: missing (mouth bone needs its jaw bone\'s name)')
    elif mouth not in (None, 'bone') and _given(face, FACE, 'jaw'):
        out.append(f'face.jaw: not with mouth {mouth} (only a bone mouth has a jaw)')
    if blink == 'shape_keys' and _absent(face, FACE, 'blink_key'):
        out.append('face.blink_key: missing (blink shape_keys needs the blink\'s shape key)')
    elif blink not in (None, 'shape_keys') and _given(face, FACE, 'blink_key'):
        out.append(f'face.blink_key: not with blink {blink}')


def _proportions(data, kind, out):
    """The proportions record (kit/body.py's check: its home), and checks.proportions: pass only with a good record."""
    block = data.get('proportions')
    if kind == 'prop' and _given(data, SCHEMA, 'proportions'):
        out.append('proportions: a prop has none (null)')
        return
    if isinstance(block, dict):
        out.extend('proportions.' + p for p in bodies.check(block, data['height'] if is_num(data.get('height')) else None))
    checks = data.get('checks') if isinstance(data.get('checks'), dict) else {}
    if checks.get('proportions') == 'pass' and not isinstance(block, dict):
        out.append('checks.proportions: pass, but there is no proportions record (the fit writes it)')


def sources(data):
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
    for key, name in missing_sources(data, parent):
        out.append(f'{key}: no source/{name} (the files as received are kept in source/)')
    if isinstance(data.get('rig'), dict) and data['rig'].get('kind') == 'own':
        _own_folder(data['rig'], version_dir, out)


def _own_folder(rig, version_dir, out):
    """An own rig against the .blend beside it, as check/import.json lists it (the armature, its bones and actions):
    every bone the record names is the armature's, every clip's action is in the .blend"""
    try:
        with open(os.path.join(version_dir, IMPORT), encoding='utf-8') as fh:
            kept = json.load(fh).get('rig') or {}
    except (OSError, ValueError):
        kept = {}
    if not isinstance(kept.get('bones'), dict) or not isinstance(kept.get('actions'), dict):
        out.append(f'rig: no rig in {IMPORT} to check the bones and actions against (import_model.py --own writes it)')
        return
    if isinstance(rig.get('armature'), str) and rig['armature'] != kept.get('armature'):
        out.append(f'rig.armature: {got(rig["armature"])} is not the .blend\'s armature ({got(kept.get("armature"))})')
    look = rig.get('look') if isinstance(rig.get('look'), dict) else {}
    named = [('rig.root', rig.get('root')), ('rig.hold', rig.get('hold')), ('rig.look.bone', look.get('bone')),
             ('rig.look.neck', look.get('neck'))] + [('rig.feet', b) for b in (rig.get('feet') if isinstance(rig.get('feet'), list) else [])]
    for key, bone in named:
        if isinstance(bone, str) and bone not in kept['bones']:
            out.append(f'{key}: {got(bone)} is not a bone of {kept.get("armature")}')
    for verb, clip in (rig.get('clips') or {}).items() if isinstance(rig.get('clips'), dict) else ():
        action = clip.get('action') if isinstance(clip, dict) else None
        if isinstance(action, str) and action not in kept['actions']:
            out.append(f'rig.clips.{verb}.action: {got(action)} is not an action in the .blend (its actions: '
                       f'{", ".join(sorted(kept["actions"]))})')


def missing_sources(data, folder):
    """sources(data) that are not in <folder>/source/ (folder: the model folder), as (key, name)"""
    return [(k, name) for k, name in sources(data) if not os.path.isfile(os.path.join(folder, 'source', name))]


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
    _proportions(data, kind, out)
    rig = data.get('rig') if isinstance(data.get('rig'), dict) else {}
    if rig.get('kind') == 'own' and _given(data, SCHEMA, 'proportions'):
        out.append('proportions: not with rig kind own (an own rig is not fitted to the kit\'s bones: null)')
    if isinstance(data.get('size'), dict):
        walk(data['size'], SIZE, 'size.', 'size', out, 'size key', 'a size is the rest box\'s length and width')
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


def rig_refusal(data):
    """Why this version cannot be rigged (every rig path, and path D's quote), or None: a rig already (the T-pose mesh is
    gone once a version is rigged), or checks.proportions not pass ("checks.proportions is <v>": the caller says why and
    what to do instead)."""
    if data.get('rig') is not None:
        return (f'v{data["version"]} is rigged already ({data["rig"].get("kind")}): re-import for a new version (the T-pose '
                'mesh is gone once a version is rigged)')
    if (data.get('checks') or {}).get('proportions') != 'pass':
        return f'checks.proportions is {(data.get("checks") or {}).get("proportions")}'
    return None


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


def cast_name(folder):
    """A cast folder's character name: "Grumpy Baker" for cast/C01-grumpy-baker"""
    return os.path.basename(os.path.normpath(folder)).split('-', 1)[1].replace('-', ' ').title()


def _cast_dir(film, cid):
    """model_dir(film, cid), or NoModel naming the one cast folder a CID needs"""
    d = model_dir(film, cid)
    if not d:
        raise NoModel(f'no single cast folder for {cid} (cast/{cid}-<name>/) in the film')
    return d


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _clear_dead(d):
    """d's part folders whose process is gone (a failed run's) removed; one still building is left alone."""
    for name in os.listdir(d) if os.path.isdir(d) else ():
        m = PART_DIR.fullmatch(name)
        if m and int(m.group(1)) != os.getpid() and not _alive(int(m.group(1))):
            shutil.rmtree(os.path.join(d, name), ignore_errors=True)


def reserve_version(film, cid):
    """The version an import builds next: the one after the highest v<N> in cast/<cid>-<name>/model/ (1 when there is
    none). A part folder (.v<N>.part-<pid>, an import still building) is not a version; one whose process is gone is
    removed (a failed run's). NoModel when the film has no one cast folder of cid."""
    d = _cast_dir(film, cid)
    _clear_dead(d)
    return max(versions(d), default=0) + 1


def part_folder(film, cid, n):
    """model/.v<n>.part-<this process>: where an import builds v<n> before publish() moves it into place"""
    return os.path.join(_cast_dir(film, cid), f'.v{n}.part-{os.getpid()}')


def _renumber(part, cid, old, new):
    """A part folder's files moved from version old to new: the .blend's name and the version in model.json and in
    check/import.json"""
    blend = os.path.join(part, f'{cid}-model-v{old}.blend')
    if os.path.isfile(blend):
        os.rename(blend, os.path.join(part, f'{cid}-model-v{new}.blend'))
    for path in (os.path.join(part, 'model.json'), os.path.join(part, 'check', 'import.json')):
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as fh:
                data = json.load(fh)
            data['version'] = new
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write(json.dumps(data, indent=1, ensure_ascii=False) + '\n')


def publish(part, cid, n):
    """The part folder moved into place as v<n> beside it; when v<n> is taken (another import got there first), as the
    next free version, its files renumbered. A version folder is claimed with mkdir, so two imports never share one, and
    nothing is overwritten; a failure after the claim removes the empty folder. Returns the version."""
    d = os.path.dirname(os.path.abspath(part))
    k = n
    while True:
        target = os.path.join(d, f'v{k}')
        try:
            os.mkdir(target)
        except FileExistsError:
            k += 1
            continue
        try:
            if k != n:
                _renumber(part, cid, n, k)
            os.rename(part, target)                             # onto the empty folder just made
        except BaseException:
            os.rmdir(target)                                    # never an empty version left behind
            raise
        return k


_FAL = []


def _fallib():
    """tools/fal/fallib.py, imported once and only when a receipt is read (model.py is plain Python the kit imports)"""
    if not _FAL:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'fal'))
        import fallib
        _FAL.append(fallib)
    return _FAL[0]


def _sent_prompt(film, receipt):
    """The prompt a fal job sent: its quote's input (the item of its job id) under the endpoint's prompt field; None
    when the film no longer has the quote, the endpoint takes no prompt or the quote is not as written"""
    fallib = _fallib()
    try:
        q = fallib.load_quote(film, receipt['quote'])
        key = (fallib.catalogue()['endpoints'].get(receipt['endpoint']) or {}).get('fields', {}).get('prompt')
        item = next((j['item'] for j in q.get('jobs', []) if j.get('job_id') == receipt['job_id']), 1)
        return q['items'][item - 1]['input'].get(key) if key else None
    except (fallib.FalError, KeyError, IndexError, TypeError, AttributeError, OSError, ValueError):
        return None


def provenance_from_receipt(path):
    """A model's generated provenance from its fal receipt (<stem>.fal.json beside the file, in
    cast/<CID>-<name>/model/source/): its service, endpoint, job id and cost, the prompt the job sent (while the film keeps
    its quote) and the film files it sent, from the model folder. ModelError when the file is not a receipt."""
    model_folder = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    film = os.path.dirname(os.path.dirname(os.path.dirname(model_folder)))
    try:
        with open(path, encoding='utf-8') as fh:
            r = json.load(fh)
        block = {'kind': 'generated', **{k: r[k] for k in ('service', 'endpoint', 'job_id', 'cost')}}
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ModelError(f'{os.path.basename(path)}: not a fal receipt ({e})') from None
    prompt = _sent_prompt(film, r)
    if isinstance(prompt, str):
        block['prompt'] = prompt
    if r.get('inputs'):
        block['images'] = [os.path.relpath(os.path.join(film, f), model_folder) for f in r['inputs']]
    return block


RIG_IN = re.compile(r'^(C\d+[a-z]?)-v([1-9]\d*)-rig-in\.glb$')   # the file a rigging job rigged (rig.py --path D --export)


def rigged_from_receipt(path, cid):
    """For a rigging job's receipt (its endpoint's catalogue kind is rig: Meshy's, path D's): (the version whose rig-in
    file it rigged, that version's provenance); None for any other receipt (or one that cannot be read:
    provenance_from_receipt says why). ModelError, one line, when it names no rig-in file or more than one, one of
    another character's, or a version with no good record here"""
    try:
        with open(path, encoding='utf-8') as fh:
            r = json.load(fh)
        kind = (_fallib().catalogue()['endpoints'].get(r.get('endpoint')) or {}).get('kind')
    except (OSError, ValueError, AttributeError):
        return None
    if kind != 'rig':
        return None
    name = os.path.basename(path)
    got = [m for m in (RIG_IN.match(os.path.basename(f)) for f in r.get('inputs') or [] if isinstance(f, str)) if m]
    if len(got) != 1:
        raise ModelError(f'{name} is a rigging job\'s receipt, but names {len(got) or "no"} rig-in files '
                         '(<CID>-v<N>-rig-in.glb): the version it rigged gives the provenance')
    if got[0][1] != cid:
        raise ModelError(f'{name} rigged {got[0][1]}\'s v{got[0][2]}, not {cid}\'s: import it into {got[0][1]}')
    n = int(got[0][2])
    rec = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(path))), f'v{n}', 'model.json')
    try:
        return n, load(rec)['provenance']
    except ModelError as e:
        raise ModelError(f'{name} rigged v{n}, whose record gives the provenance: {e}') from None


def paid_from_receipt(path):
    """rig.paid, {service, endpoint, job_id, cost}, from a rigging job's receipt (<stem>.fal.json beside the rigged file;
    its endpoint's catalogue kind is rig: Meshy's, Hyper3D's); None for another job's receipt. ModelError, one line,
    when the file is not a receipt"""
    try:
        with open(path, encoding='utf-8') as fh:
            r = json.load(fh)
        if (_fallib().catalogue()['endpoints'].get(r.get('endpoint')) or {}).get('kind') != 'rig':
            return None
        return {k: r[k] for k in ('service', 'endpoint', 'job_id', 'cost')}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise ModelError(f'{os.path.basename(path)}: not a fal receipt ({e})') from None


def pick(film, cid, n):
    """v<n>/turntable.png byte-copied into the cast folder as pick-model.png, or as the pick after the newest there
    (pick-model-v2.png, pick-model-v3.png ...): never over one, and never the 2D sheet's pick.png. Returns the file.
    NoModel when there is no such folder or turntable."""
    d = _cast_dir(film, cid)
    src = os.path.join(d, f'v{n}', 'turntable.png')
    if not os.path.isfile(src):
        raise NoModel(f'no turntable for {cid} v{n} ({rel(src, film)})')
    while True:
        dest = os.path.join(os.path.dirname(d), next_pick(os.path.dirname(d)))
        try:
            with open(src, 'rb') as a, open(dest, 'xb') as b:
                shutil.copyfileobj(a, b)
            return dest
        except FileExistsError:                                   # another pick got there first: the one after it
            pass


def next_pick(folder):
    """The name a cast folder's next picked turntable gets: pick-model.png, or the one after the newest there"""
    k = max((int(m.group(1) or 1) for m in map(PICK.fullmatch, os.listdir(folder) if os.path.isdir(folder) else ()) if m), default=0) + 1
    return 'pick-model.png' if k == 1 else f'pick-model-v{k}.png'


# ---------------------------------------------------------------- an own rig's clip table (#76)
ALIASES = {'idle': ('idle', 'survey', 'breath', 'breathe', 'breathing', 'stand', 'rest', 'wait'), 'walk': ('walk', 'walking'),
           'run': ('run', 'running', 'gallop', 'trot', 'sprint'), 'sit': ('sit', 'sitting'), 'lie': ('lie', 'lay', 'sleep'),
           'turn': ('turn',), 'talk': ('talk', 'bark', 'speak')}       # an action's words that name a kit verb
AIRBORNE = ('fly', 'flying', 'swim', 'swimming', 'jump', 'hop', 'hover', 'fall', 'glide')   # grounded false
HELD_VERBS = ('sit', 'lie')                                         # a one-shot of these ends held (hold_last)


def action_words(name):
    """An action's name as lower-case words, an exporter's prefix up to the last | dropped (FBX's Armature|Walk), camel
    case split: "Armature|WagTail" -> ["wag", "tail"]"""
    return [w.lower() for w in re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+', name.rsplit('|', 1)[-1])]


def clip_entry(action, verb, facts):
    """One clip of the table, from the import's facts of its action (check/import.json rig.actions: loops, stride,
    over): loop as the seam says, walk's and run's stride, layer over for a clip that moves neither the root nor its
    children, hold_last for a one-shot sit or lie, grounded false for a fly, swim, jump or hop"""
    words = action_words(action)
    c = {'action': action, 'loop': bool(facts.get('loops'))}
    if verb in STRIDED and is_num(facts.get('stride')) and facts['stride'] > 0:
        c['stride'] = round(float(facts['stride']), 4)
    if facts.get('over'):
        c['layer'] = 'over'
    if verb in HELD_VERBS and not c['loop']:
        c['hold_last'] = True
    if any(w in AIRBORNE for w in words):
        c['grounded'] = False
    return c


def draft_clips(actions, given=None, strides=None):
    """The first clip table an import writes (a draft until it is checked: clips edits it): each action under the kit
    verb its words name (Survey idle, Gallop run), else under its own words joined by _ (WagTail wag_tail), a second
    action for a verb under its own words too. actions: {name: its facts}; given: {verb: action} first (--clip);
    strides: {verb: metres} over the measured ones. ModelError, one line, for a given action that is not there"""
    given, strides = dict(given or {}), dict(strides or {})
    for verb, action in given.items():
        if action not in actions:
            raise ModelError(f'--clip {verb}={action}: no action {action} (its actions: {", ".join(sorted(actions))})')
        if not VERB.fullmatch(verb):
            raise ModelError(f'--clip {verb}={action}: {verb} is not a verb (lower case, digits and _, 1 to 32 characters)')
    verbs = {a: v for v, a in given.items()}
    for action in sorted(a for a in actions if a not in verbs):
        words = action_words(action)
        verb = next((v for w in words for v, names in ALIASES.items() if w in names), None)
        own = '_'.join(words)[:32].strip('_') or 'clip'
        for v in [verb, own] + [f'{own[:29]}_{k}' for k in range(2, 100)]:
            if v and v not in verbs.values():
                verbs[action] = v
                break
    clips = {v: clip_entry(a, v, actions[a]) for a, v in sorted(verbs.items(), key=lambda av: (av[1] not in KIT_VERBS, av[1]))}
    for verb, m in strides.items():
        if verb not in clips:
            raise ModelError(f'--stride {verb}={n(m)}: no {verb} clip (its clips: {", ".join(clips)})')
        clips[verb]['stride'] = m
    return clips


def pairs(given, what, value=str):
    """["verb=x", ...] as {verb: value(x)}; ModelError, one line, for one that is not verb=x"""
    out = {}
    for g in given or []:
        verb, eq, x = g.partition('=')
        try:
            if not (verb and eq and x):
                raise ValueError
            out[verb] = value(x)
        except ValueError:
            raise ModelError(f'{what} {g}: verb=<{"metres" if value is float else "yes|no" if value is yes_no else "action"}> is wanted')
    return out


def yes_no(x):
    """--loop's value: yes or no as True or False (ValueError for anything else)"""
    if x not in ('yes', 'no'):
        raise ValueError(x)
    return x == 'yes'


def clip_line(verb, c):
    """"walk Walk (loop, stride 0.5 m)": one clip as clips prints it"""
    said = [('loop' if c.get('loop') else 'one-shot'), 'stride' in c and f'stride {n(c["stride"])} m',
            'layer' in c and f'layer {c["layer"]}', c.get('hold_last') and 'held at the end',
            c.get('grounded') is False and 'not grounded', 'rate' in c and f'rate {n(c["rate"])}']
    return f'{verb} {c.get("action")} ({", ".join(x for x in said if x)})'


def edit_clips(film, cid, k, put=None, drop=None, strides=None, loops=None):
    """An own rig's clip table edited in place (put: {verb: action}, each clip made afresh from its action's import
    facts; drop: [verb]; strides: {verb: metres}; loops: {verb: True | False}: a loop drops hold_last, a one-shot sit or
    lie gets it back, a walk or run always loops); a changed table sets checks.weights back to not_run (clip_check.py
    judged the table before); the record checked whole before it is written. Refused (ModelError)
    once the version is pinned in blender/cast.json (from then on a change is a new version), for a walk or run set to an
    action that travels and was not stripped (the import makes walks and runs in place: import again), when the cast list has
    problems (a pin cannot be told), and without its import facts. A film version has no approval of its own (a
    library model's is in its meta.json, and a film pins it with blender/cast.json's from: refused as pinned).
    Returns the record"""
    path = version_file(film, cid, k)
    if path is None or not os.path.isfile(path):
        raise NoModel(f'{cid} has no v{k}')
    data = load(path)
    rig = data.get('rig') or {}
    if rig.get('kind') != 'own':
        raise ModelError(f'{cid} v{k} is not an own rig (rig {rig.get("kind") or "null"}): only an own rig has a clip table')
    if not (put or drop or strides or loops):
        return data
    pins = {}
    if os.path.isfile(cast_file(film)):
        cast, probs = read(cast_file(film))
        if probs:
            raise ModelError(f'blender/cast.json has problems, so it cannot tell whether {cid} v{k} is pinned (fix it '
                             f'first): {probs[0]}')
        pins = cast['cast']
    tags = sorted(t for t, p in pins.items() if p['cid'] == cid and int(p['version']) == k)
    if tags:
        raise ModelError(f'{cid} v{k} is pinned in blender/cast.json ({", ".join(tags)}): its clip table is fixed now; '
                         'import the file again with --own (and --clip) for a new version')
    try:
        with open(os.path.join(os.path.dirname(path), IMPORT), encoding='utf-8') as fh:
            facts = (json.load(fh).get('rig') or {}).get('actions')
    except (OSError, ValueError, AttributeError) as e:
        raise ModelError(f'{cid} v{k}\'s {IMPORT} cannot be read ({e}): it holds the actions the clips are made from')
    if not isinstance(facts, dict) or not isinstance(rig.get('clips'), dict):
        raise ModelError(f'{cid} v{k} has no clip table or no actions in {IMPORT}: import the file again with --own')
    clips = dict(rig['clips'])
    for verb, action in (put or {}).items():
        if action not in facts:
            raise ModelError(f'--set {verb}={action}: no action {action} in the .blend (its actions: {", ".join(sorted(facts))})')
        moved = facts[action].get('root_motion') or {}
        travel = math.hypot(moved.get('forward') or 0, moved.get('side') or 0)
        if verb in STRIDED and not facts[action].get('stripped') and is_num(data.get('height')) and travel > STRIP * data['height']:
            raise ModelError(f'--set {verb}={action}: {action} travels {travel:.3f} m and was not made in place at the import '
                             f'(it was not a {verb} then): import the file again with --own --clip {verb}={action}')
        clips[verb] = clip_entry(action, verb, facts[action])
    for verb in drop or []:
        if verb not in clips:
            raise ModelError(f'--drop {verb}: no {verb} clip (its clips: {", ".join(clips)})')
        del clips[verb]
    for verb, m in (strides or {}).items():
        if verb not in clips:
            raise ModelError(f'--stride {verb}={n(m)}: no {verb} clip (its clips: {", ".join(clips)})')
        clips[verb] = dict(clips[verb], stride=m)
    for verb, on in (loops or {}).items():
        said = f'--loop {verb}={"yes" if on else "no"}'
        if verb not in clips:
            raise ModelError(f'{said}: no {verb} clip (its clips: {", ".join(clips)})')
        if not on and verb in STRIDED:
            raise ModelError(f'{said}: a {verb} is a cycle (its stride is per cycle, the kit repeats it along a path): it loops')
        c = {k_: v for k_, v in dict(clips[verb], loop=on).items() if k_ != 'hold_last'}
        clips[verb] = dict(c, hold_last=True) if not on and verb in HELD_VERBS else c       # a one-shot sit or lie ends held
    out = dict(data, rig=dict(rig, clips=clips))
    if out['rig']['clips'] != rig['clips'] and isinstance(data.get('checks'), dict) and data['checks'].get('weights') != 'not_run':
        out['checks'] = dict(data['checks'], weights='not_run')     # clip_check.py judged the old table: check it again
    probs = problems(out, path)
    if probs:
        raise ModelError('the clip table would have problems: ' + '; '.join(probs))
    with open(path, encoding='utf-8') as fh:
        before = fh.read()
    replace_whole(path, before, json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    return out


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


def _cast_from(version_dir):
    """The library version a film's version was cast from, as the cast wrote it down (check/library.json); None without it. A
    pin's own `from` alone can be written by hand"""
    try:
        with open(os.path.join(version_dir, 'check', 'library.json'), encoding='utf-8') as fh:
            return json.load(fh).get('from')
    except (OSError, ValueError, AttributeError):
        return None


def _pins(film, cast, frozen, notes):
    """The film's own checks of a valid cast list: each pin finds a good model, in the film's style (frozen, when it
    has one: styles.fit()), under a tag of previz/film.json. notes: a list that takes what is only to be said."""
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
        elif frozen:
            f = styles.fit(data['style'], frozen)
            if f and (f['why'] == 'style' or not pin.get('from') or _cast_from(os.path.dirname(path)) != pin['from']):
                out.append(f'cast.{tag}: {cid} v{v} was {f["words"]}')
            elif f:                                               # allowed when it was cast (cast_model.py asked), so said and no problem
                notes.append(f'cast.{tag}: {cid} v{v} was {f["words"]}; it was cast from the library so')
    return out


def _film_files(film, notes=None):
    """film_problems, each file's data with it: (path, data, problems). notes: a list that takes what is no problem."""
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
        out.append((path, data, probs or _pins(film, data['cast'], frozen, [] if notes is None else notes)))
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


# A library model: <library>/models/<id>/ with meta.json, source/ and one folder per version (tools/blender/README.md,
# Library models).
META_FILE = 'meta.json'
BY = ('owner', 'alma')
STARTS = ('build', 'generate', 'refine')
SLACK = 2                                                       # seconds a locked file's time may pass its hand-in
SUM = re.compile(r'^sha256:[0-9a-f]{64}$')
JUNK = re.compile(r'^(\.DS_Store|\._.*)$')                       # the Mac's own files (Finder's, AppleDouble): not a
                                                                # version's; keep in sync with IGNORED in src/server/films/watcher.ts
HANDED = ('v', 'handed', 'sums')                                # set together by hand-in


def stamp(v):
    """A UTC time written YYYY-MM-DDTHH:MM:SSZ (seconds may have a fraction), as a datetime; None for anything else."""
    if not (isinstance(v, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z', v)):
        return None
    try:
        return datetime.datetime.fromisoformat(v[:-1] + '+00:00')
    except ValueError:
        return None


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _stamp(default):
    return Leaf(default, 'a UTC time, YYYY-MM-DDTHH:MM:SSZ', lambda v: stamp(v) is not None, None)


META = {
    'id': Leaf(REQUIRED, 'a library id (lower case, digits and hyphens)', _is(str, SLUG.fullmatch), None),
    'kind': one_of(REQUIRED, 'model'),
    'name': text(REQUIRED, 40),
    'type': one_of(REQUIRED, 'character', 'prop'),
    'style': Leaf(REQUIRED, 'a style id (lower case, digits and hyphens)', _is(str, SLUG.fullmatch), None),
    'made': SCHEMA['made'],
    'rounds': Leaf(REQUIRED, 'a list of one or more rounds', _is(list, len), None),
    'approvals': Leaf(REQUIRED, 'a list of approvals (empty when there is none)', _is(list), None),
    'taken_back': Leaf(None, 'a list of the approvals the owner took back', _is(list), None),
    'tags': Leaf(None, 'a list of strings', _is(list, lambda v: all(isinstance(t, str) for t in v)), None),
    'note': text(None, 400),
    'voice': _block(None, 'voice_id, voice_type, model, fal, preview, source, at and by'),
    'voices': Leaf(None, 'a list of the default voices before this one', _is(list), None),
}
VOICE_FILE = re.compile(r'^voice/[A-Za-z0-9][A-Za-z0-9._-]*$')    # a file of the model's voice/ folder, from the model's
_voice_file = lambda default: Leaf(default, 'a file of the model\'s own voice folder, "voice/<name>"', _is(str, VOICE_FILE.fullmatch), None)
VOICE = {                                                       # the default voice, and each one before it (#116); written by the app
    'voice_id': text(REQUIRED, 400),
    'voice_type': one_of(REQUIRED, 'fal'),
    'model': text(REQUIRED, 80),
    'fal': _block(REQUIRED, 'endpoint, voice and settings'),
    'preview': _voice_file(REQUIRED),
    'f0': or_null(number(None, 0, 2000)),
    'seconds': or_null(number(None, 0, 3600)),
    'source': text(REQUIRED, 400),
    'at': _stamp(REQUIRED),
    'by': one_of(REQUIRED, 'owner'),
    'note': text(None, 400),
}
VOICE_FAL = {
    'endpoint': SPEND['endpoint'],
    'voice': text(REQUIRED, 200),
    'settings': Leaf(REQUIRED, 'an object of plain values (text, numbers, true, false or null)',
                     _is(dict, lambda v: all(x is None or isinstance(x, (str, int, float, bool)) for x in v.values())), None),
    'clone_of': _voice_file(None),
}
ROUND = {
    'n': integer(REQUIRED, 1),
    'at': _stamp(REQUIRED),
    'by': one_of(REQUIRED, *BY),
    'asked': text(REQUIRED, 4000),
    'start': one_of(None, *STARTS),
    'v': integer(None, 1),
    'handed': _stamp(None),
    'sums': Leaf(None, 'an object of the version\'s files, each "sha256:<hex>"',
                 _is(dict, lambda v: all(k and isinstance(x, str) and SUM.fullmatch(x) for k, x in v.items())), None),
    'no_sheet': text(None, 4000),
}
# what the checks found that an assistant approved a version despite, each with its reason
_DESPITE = {'said': 1100, 'reason': 400}
DESPITE = Leaf(None, 'a list of one or more {result: warn or fail, said, reason}, in words', _is(list, lambda v: v and all(
    isinstance(d, dict) and set(d) == {'result', *_DESPITE} and d['result'] in ('warn', 'fail') and all(isinstance(d[k], str) and d[k].strip() and len(d[k]) <= n for k, n in _DESPITE.items()) for d in v)), None)
APPROVAL = {'v': integer(REQUIRED, 1), 'at': _stamp(REQUIRED), 'by': one_of(REQUIRED, 'owner', 'assistant'), 'name': text(None, 40), 'looked': text(None, 1000), 'despite': DESPITE}
TAKEN = {'v': integer(REQUIRED, 1), 'at': _stamp(REQUIRED), 'name': text(REQUIRED, 40), 'looked': text(REQUIRED, 1000), 'despite': DESPITE, 'back': _stamp(REQUIRED)}   # an assistant's approval the owner took back, in the app


def _later(times, key, value, out):
    """A time that never goes back: value (when valid) not before the last of times; appended to times."""
    t = stamp(value)
    if t is None:
        return
    if times and t < times[-1][1]:
        out.append(f'{key}: {value} is before {times[-1][0]} ({times[-1][2]}); times never go backwards')
    times.append((key, t, value))


def _rounds(data, out):
    """meta.json's rounds: in order, only the last one open, round n handing in v<n>, times never going backwards.
    Returns {version: its hand-in time} for the versions handed in."""
    rounds = data['rounds'] if META['rounds'].ok(data.get('rounds')) else []
    handed, times = {}, []
    for i, r in enumerate(rounds):
        path, k = f'rounds.{i}.', i + 1
        if not isinstance(r, dict):
            out.append(f'rounds.{i}: an object with {", ".join(ROUND)} (got {got(r)})')
            continue
        walk(r, ROUND, path, 'a round', out, 'round key', 'a round has n, at, by and asked')
        if valid(r, ROUND, 'n') is not None and int(r['n']) != k:
            out.append(f'{path}n: {n(r["n"])} but it is round {k} (rounds run 1, 2, 3 ... in order)')
        if i and 'start' in r:
            out.append(f'{path}start: only round 1 says how the model was started')
        _later(times, f'{path}at', r.get('at'), out)
        given = [key for key in HANDED if key in r]
        if 'no_sheet' in r and not given:
            out.append(f'{path}no_sheet: only a round that is handed in says why it has no review sheet')
        if given and len(given) < len(HANDED):
            out += [f'{path}{key}: missing (hand-in sets v, handed and sums together)' for key in HANDED if key not in r]
        elif given:
            if valid(r, ROUND, 'v') is not None and int(r['v']) != k:
                out.append(f'{path}v: {n(r["v"])} but round {k} makes v{k} (each round makes one version)')
            _later(times, f'{path}handed', r['handed'], out)
            handed[k] = r['handed']
        elif k < len(rounds):
            out.append(f'rounds.{i}: open, but only the last round may be (a round is handed in before the next starts)')
    return handed


def _voice(v, path, out):
    """One voice's problems: its keys, and that its id is its fal block's, a copied voice (ref:) naming a file of voice/."""
    walk(v, VOICE, path, 'a voice', out, 'voice key', 'a voice has voice_id, voice_type, model, fal, preview, source, at and by')
    fal = valid(v, VOICE, 'fal')
    if fal is None:
        return
    walk(fal, VOICE_FAL, f'{path}fal.', 'fal', out, 'fal key', 'a voice\'s fal block has endpoint, voice and settings')
    endpoint, name = valid(fal, VOICE_FAL, 'endpoint'), valid(fal, VOICE_FAL, 'voice')
    if name and name.startswith('ref:') and not VOICE_FILE.fullmatch(name[4:]):
        out.append(f'{path}fal.voice: a copied voice names the recording it copies, "ref:voice/<name>" (got {got(name)})')
    if endpoint and name and valid(v, VOICE, 'voice_id') not in (None, f'fal:{endpoint}#{name}'):
        out.append(f'{path}voice_id: {got(v["voice_id"])} but its fal block says {got(f"fal:{endpoint}#{name}")}')


def _voices(data, out):
    """The default voice's problems and those of the ones before it. Only a character speaks."""
    if data.get('type') == 'prop':
        out += [f'{key}: a prop has no voice' for key in ('voice', 'voices') if key in data]
        return
    voice = valid(data, META, 'voice')
    if voice is not None:
        _voice(voice, 'voice.', out)
    for i, v in enumerate(valid(data, META, 'voices') or []):
        if isinstance(v, dict):
            _voice(v, f'voices.{i}.', out)
        else:
            out.append(f'voices.{i}: an object with {", ".join(VOICE)} (got {got(v)})')


def voice_files(meta):
    """The files the default voice and the ones before it need, from the model's folder: each one's recording, the one a
    copied voice copies (ref:), the clip a clone was made from (clone_of)."""
    out = []
    for v in [meta.get('voice'), *(meta.get('voices') or [])]:
        if v:
            name = v['fal']['voice']
            out += [v['preview'], *([name[4:]] if name.startswith('ref:') else []), *([v['fal']['clone_of']] if v['fal'].get('clone_of') else [])]
    return sorted(set(out))


def meta_problems(data, where=None):
    """Every problem of a library model's meta.json, one per line as "<dotted.key>: <problem>"; [] for a good one. where
    is the file: its folder's name is the id."""
    if not isinstance(data, dict):
        return [f'not a model\'s meta.json: a JSON object is wanted (got {type(data).__name__ if data is not None else "null"})']
    out = []
    walk(data, META, '', 'a model', out, 'meta key', 'a model\'s meta.json has id, kind, name, type, style, made, rounds and approvals')
    style_id = valid(data, META, 'style')
    if style_id and not styles.find(style_id):
        out.append(f'style: no such style {got(style_id)} (the styles are: {styles.known()})')
    handed, before, times = _rounds(data, out), None, []
    for i, a in enumerate(data['approvals'] if META['approvals'].ok(data.get('approvals')) else []):
        if not isinstance(a, dict):
            out.append(f'approvals.{i}: an object with {", ".join(APPROVAL)} (got {got(a)})')
            continue
        walk(a, APPROVAL, f'approvals.{i}.', 'an approval', out, 'approval key', 'an approval has v, at and by')
        own = a.get('by') == 'owner'
        out += [f'approvals.{i}.{key}: ' + ('only an assistant\'s approval has it' if own else 'missing (an assistant\'s approval says its name and what it looked at)')
                for key in ('name', 'looked') if a.get('by') in ('owner', 'assistant') and (key in a) == own]
        out += [f'approvals.{i}.despite: only an assistant\'s approval has it'] if own and 'despite' in a else []
        _later(times, f'approvals.{i}.at', a.get('at'), out)
        v = valid(a, APPROVAL, 'v')
        if v is None:
            continue
        v = int(v)
        if v not in handed:
            out.append(f'approvals.{i}.v: v{v} was not handed in (only a handed-in version can be approved)')
        elif v == before:
            out.append(f'approvals.{i}.v: v{v} is the approved version already (the approval before it)')
        elif stamp(a.get('at')) and stamp(a['at']) < stamp(handed[v]):
            out.append(f'approvals.{i}.at: {a["at"]} is before v{v} was handed in ({handed[v]}); times never go backwards')
        before = v
    for i, a in enumerate(valid(data, META, 'taken_back') or []):
        if not isinstance(a, dict):
            out.append(f'taken_back.{i}: an object with {", ".join(TAKEN)} (got {got(a)})')
            continue
        walk(a, TAKEN, f'taken_back.{i}.', 'an approval taken back', out, 'key', 'one has v, at, name, looked and back')
        if valid(a, TAKEN, 'v') is not None and int(a['v']) not in handed:
            out.append(f'taken_back.{i}.v: v{int(a["v"])} was not handed in')
    _voices(data, out)
    folder = os.path.basename(os.path.dirname(os.path.abspath(where))) if where else None
    if folder and isinstance(data.get('id'), str) and data['id'] != folder:
        out.append(f'id: {got(data["id"])} but the folder is {got(folder)}')
    return out


def model_state(meta, versions):
    """What a valid meta.json's rounds and approvals, and the version folders there are, make the model: never stored.
    lockedThrough: the latest version handed in (0: none), every version up to it is locked; open: the version after it,
    when its folder is there and the last round is open; approved: the latest approval made; status: draft (the last
    round is open), in review (its version is not approved) or approved."""
    rounds, approvals = meta['rounds'], meta['approvals']
    locked = max((int(r['v']) for r in rounds if 'v' in r), default=0)
    approved = sorted({int(a['v']) for a in approvals})
    last = rounds[-1]
    status = 'draft' if 'v' not in last else 'approved' if int(last['v']) in approved else 'in review'
    return {'status': status, 'lockedThrough': locked,
            'open': locked + 1 if status == 'draft' and locked + 1 in versions else None,
            'approved': int(approvals[-1]['v']) if approvals else None, 'approvedVersions': approved,
            'castable': bool(approvals)}


def preset_of(meta, state, record):
    """The character preset an approved model is, never stored: its approved version (record: that version's model.json)
    and the default voice in meta.json. None until a version is approved. As the app's presetOf(); like castable, it says
    what the files say: whether a film may use the version, or the voice, is the app's word (castReady)."""
    if state['approved'] is None:
        return None
    pick = lambda block, *keys: {k: block.get(k) for k in keys} if isinstance(block, dict) and block.get(keys[0]) else None
    style = record.get('style') if isinstance(record.get('style'), dict) else {}
    return {'v': state['approved'], 'style': {'id': style.get('id') or meta['style'], 'version': style.get('version')},
            'height': record.get('height'), 'rig': pick(record.get('rig'), 'kind', 'map'), 'face': pick(record.get('face'), 'mouth', 'blink'),
            'voice': meta.get('voice'), 'castable': state['castable']}


def models_root():
    """<library>/models: the library's models, beside its styles."""
    return os.path.join(styles.library_root(), 'models')


def model_folder(ref):
    """A model's folder: <library>/models/<ref> when ref is a library id with a model there; else ref itself when it is
    a path (it has a /), else that library folder all the same (studio/flow is never the model "flow")."""
    library = os.path.join(models_root(), ref) if SLUG.fullmatch(ref) else None
    if library and os.path.isfile(os.path.join(library, META_FILE)):
        return library
    return ref if os.sep in ref or '/' in ref or not library else library


def versions(folder):
    """The version folders there are, v1, v2 ..., as numbers."""
    names = os.listdir(folder) if os.path.isdir(folder) else ()
    return sorted(int(m.group(1)) for m in map(VERSION_DIR.fullmatch, names) if m and os.path.isdir(os.path.join(folder, m.group(0))))


def _matches(meta, data):
    """A version's model.json against meta.json: the same type (its kind) and style id."""
    out = []
    if not isinstance(data, dict):
        return out
    kind = valid(data, SCHEMA, 'kind')
    if kind and kind != meta['type']:
        out.append(f'kind: {got(kind)} but meta.json says type {meta["type"]}')
    sid = data['style'].get('id') if isinstance(data.get('style'), dict) else None
    if isinstance(sid, str) and sid != meta['style']:
        out.append(f'style.id: {got(sid)} but meta.json says style {meta["style"]}')
    return out


def _version(folder, meta, k):
    """v<k>/model.json's problems, the folder check and meta.json's type and style with them, each "<file>: <problem>"."""
    path, shown = os.path.join(folder, f'v{k}', 'model.json'), f'v{k}/model.json'
    if not os.path.isfile(path):
        return [f'{shown}: missing (a version is handed in with its record)']
    data, probs = read(path)
    return [f'{shown}: {p}' for p in probs + _matches(meta, data)]


def file_sum(path):
    """A file's sum, as sha256:<hex>"""
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return 'sha256:' + h.hexdigest()


def _files(top):
    """A version's files as {name from the folder: "sha256:<hex>"}, and its symbolic links (to a file or a folder); the
    Mac's own files (JUNK) are left out."""
    sums, links = {}, []
    for d, dirs, files in os.walk(top):
        dirs[:] = [n for n in dirs if not JUNK.match(n)]
        for name in dirs + [n for n in files if not JUNK.match(n)]:
            p = os.path.join(d, name)
            shown = os.path.relpath(p, top).replace(os.sep, '/')
            if os.path.islink(p):
                links.append(shown)
            elif name in files:
                sums[shown] = file_sum(p)
    return sums, sorted(links)


def _changed(folder, k, r):
    """A locked v<k> against what it was handed in with (r's sums): every file added (a link too), missing or changed,
    as (problems, notes); a note names a file written after the hand-in (SLACK seconds allowed) with the same content."""
    top, handed = os.path.join(folder, f'v{k}'), r['handed']
    sums, links = _files(top)
    was, after, out, notes = r['sums'], stamp(handed).timestamp() + SLACK, [], []
    then, again = f'v{k} was handed in ({handed})', 'a change goes into a new version (model.py next)'
    for name in sorted(set(sums) | set(was) | set(links)):
        shown = f'v{k}/{name}'
        if name in links:
            out.append(f'{shown}: a symbolic link, added after {then}; {again}')
        elif name not in sums:
            out.append(f'{shown}: missing, {then} with it; {again}')
        elif name not in was:
            out.append(f'{shown}: added after {then}; {again}')
        elif sums[name] != was[name]:
            out.append(f'{shown}: changed after {then}; {again}')
        elif os.path.getmtime(os.path.join(top, name)) > after:
            notes.append(f'{shown}: written after {then}, with the same content')
    return out, notes


def library_problems(folder):
    """A library model's check as (meta, state, problems, open): meta.json's problems (then nothing else is checked);
    else every locked version there with a good model.json and no file changed after its hand-in, no version folder past
    the open one, and the open version's problems apart (they do not count until it is handed in)."""
    path = os.path.join(folder, META_FILE)
    meta, probs = read_json(path, meta_problems)
    if probs:
        return meta, None, [f'{META_FILE}: {p}' for p in probs], []
    have = versions(folder)
    state = model_state(meta, have)
    locked, out, notes = state['lockedThrough'], [], []
    last = locked + (state['status'] == 'draft')
    handed = {int(r['v']): r for r in meta['rounds'] if 'v' in r}
    out += [f'v{k}: missing (v{k} was handed in)' for k in range(1, locked + 1) if k not in have]
    out += [f'v{k}: no round makes it (the latest is v{last}); a version folder is made by model.py next' for k in have if k > last]
    for k in (k for k in have if k <= last):
        if k > locked:
            notes += [f'{p} (open, not handed in)' for p in _version(folder, meta, k)]
        else:
            changed, written = _changed(folder, k, handed[k])
            out += _version(folder, meta, k) + changed
            notes += written
    for name in voice_files(meta):
        path = os.path.join(folder, name)
        if not os.path.isfile(path) or not _unlinked(folder, path):
            out.append(f'{name}: missing, or a symbolic link (a voice in {META_FILE} needs it)')
    return meta, state, out, notes


def _blocking(data, where=None):
    """meta.json's problems that stop work on the model: all but its default voice's. The voice is no part of a version, and
    only the owner's next choice in the app mends it, so a voice that cannot be read holds up no round (check names it)."""
    return [p for p in meta_problems(data, where) if not re.match(r'voices?[.:]', p)]


def _library(folder):
    """A library model's meta.json as (meta, state, text), when it has no problems. NoModel, ModelError."""
    path = os.path.join(folder, META_FILE)
    if not os.path.isfile(path):
        raise NoModel(f'no library model at {folder} (no {META_FILE})')
    with open(path, encoding='utf-8', newline='') as fh:
        text = fh.read()                                        # as read: _save refuses a file changed since
    meta, probs = parse(text, _blocking, path)
    if probs:
        raise ModelError('\n'.join(f'{META_FILE}: {p}' for p in probs))
    return meta, model_state(meta, versions(folder)), text


def _dump(meta):
    return json.dumps(meta, indent=1, ensure_ascii=False) + '\n'


def _checked(meta):
    """ModelError naming a meta.json's problems, before it is written (its voice's aside: _blocking)"""
    probs = _blocking(meta)
    if probs:
        raise ModelError('\n'.join(f'{META_FILE}: {p}' for p in probs))


def _save(folder, before, meta):
    """meta.json written whole, once it is checked and still holds before (None: a new one), under the lock the app
    takes too (schema.replace_whole)."""
    _checked(meta)
    try:
        replace_whole(os.path.join(folder, META_FILE), before, _dump(meta))
    except Changed as e:
        raise ModelError(f'refused: {e}') from None


def new_model(model_id, name, type_, style_id, asked, start=None, by='owner'):
    """Make <library>/models/<id>/ with source/ and meta.json, round 1 open. ModelError when the id is taken or a value
    is not valid (the problems of the meta.json it would write)."""
    if not (isinstance(model_id, str) and SLUG.fullmatch(model_id)):
        raise ModelError(f'refused: {got(model_id)} is not a library id (lower case, digits and hyphens)')
    folder = os.path.join(models_root(), model_id)
    taken = f'refused: {model_id} is taken ({folder}); pick another id, or work on it with model.py next {model_id}'
    if os.path.exists(os.path.join(folder, META_FILE)):
        raise ModelError(taken)
    if versions(folder):
        raise ModelError(f'refused: {folder} holds version folders but no {META_FILE}; pick another id, or move them away')
    meta = {'id': model_id, 'kind': 'model', 'name': name, 'type': type_, 'style': style_id,
            'made': datetime.date.today().isoformat(),
            'rounds': [{'n': 1, 'at': now(), 'by': by, 'asked': asked, **({'start': start} if start else {})}],
            'approvals': [], 'tags': []}
    probs = meta_problems(meta)
    if probs:
        raise ModelError('\n'.join(f'refused: {p}' for p in probs))
    os.makedirs(os.path.join(folder, 'source'), exist_ok=True)
    try:
        replace_whole(os.path.join(folder, META_FILE), None, _dump(meta))
    except Changed:
        raise ModelError(taken) from None
    return folder


def next_version(folder, asked=None):
    """The folder to write into, as (path, why): the open version (made when it is not there yet). Never a locked one:
    refused while the latest version waits for the owner's review; on an approved model, asked opens a new round (a
    later change without the owner's notes, Alma's) and its version. NoModel, ModelError."""
    meta, state, before = _library(folder)
    k, status, rounds = state['lockedThrough'], state['status'], meta['rounds']
    if status == 'in review':
        raise ModelError(f'refused: v{k} waits for the owner\'s review; notes from the Workshop start the next round')
    if status == 'draft' and asked is not None:
        raise ModelError(f'refused: round {len(rounds)} is open (v{k + 1}); write there and hand it in, without --asked')
    if status == 'approved':
        if asked is None:
            raise ModelError(f'refused: v{k} is approved and locked; a later change starts a new round: model.py next '
                             f'{meta["id"]} --asked "<what changes>", or the owner\'s notes from the Workshop')
        meta['rounds'].append({'n': len(rounds) + 1, 'at': now(), 'by': 'alma', 'asked': asked})
        _save(folder, before, meta)
    target = os.path.join(os.path.abspath(folder), f'v{k + 1}')
    why = (f'v{k + 1}, open: round {len(rounds)} is not handed in yet' if os.path.isdir(target)
           else f'v{k + 1}, new: v{k} is handed in and locked' if k else 'v1, new: the first version')
    os.makedirs(target, exist_ok=True)
    return target, why


def _open_version(folder):
    """The open version, whole, as (meta, k, sums, before): hand-in's and the review sheet's rule. Refused unless the last
    round is open and v<k>/, a folder of the model's own, holds a model.json with no problems and no symbolic link.
    NoModel, ModelError."""
    meta, state, before = _library(folder)
    _refuse_unless_open(state)
    k = state['lockedThrough'] + 1
    if state['open'] is None:
        raise ModelError(f'refused: there is no v{k}/ yet; model.py next {meta["id"]} makes it')
    v = os.path.join(folder, f'v{k}')
    if not _unlinked(folder, v):
        raise ModelError(f'refused: v{k} is a symbolic link; a model holds its own versions')
    sums, links = _files(v)
    probs = _version(folder, meta, k) + [f'v{k}/{name}: a symbolic link; a version holds its own files (copy it in)' for name in links]
    if probs:
        raise ModelError('\n'.join(probs))
    return meta, k, sums, before


def hand_in(folder, no_sheet=None):
    """Lock the open version and ask for the owner's review: the last round gets its v, handed and the sums of the
    version's files (check names any file added, missing or changed after). Refused as _open_version() says, and without a
    review sheet of the version as it is, since a locked one can never get it: no_sheet, why there is none, lets it
    through, and the round keeps it. All of it under meta.json's lock, so no sheet moves in between the sums and the
    write. Returns the version. NoModel, ModelError."""
    if no_sheet is not None and not no_sheet.strip():
        raise ModelError('refused: --no-sheet needs the reason, in words')
    _library(folder)                                              # no such model: before there is a lock to take
    path = os.path.join(folder, META_FILE)
    try:
        with locked(path):
            meta, k, sums, before = _open_version(folder)
            why = sheet_problem(os.path.join(folder, f'v{k}', REVIEW), made_from(meta['id'], k, sums))
            if why and no_sheet is None:
                raise ModelError(f'refused: v{k} {why}, and none can be made once it is handed in; make it with {_sheet_command(folder, meta["id"])}, '
                                 'or hand it in with --no-sheet "<why>"')
            if no_sheet is not None and not why:
                raise ModelError(f'refused: v{k} has its review sheet; hand it in without --no-sheet')
            meta['rounds'][-1].update(v=k, handed=now(), sums=sums, **({'no_sheet': no_sheet.strip()} if why else {}))
            _checked(meta)
            replace_held(path, before, _dump(meta))
    except Changed as e:
        raise ModelError(f'refused: {e}') from None
    return k


def handed_in_as(sums):
    """One sum over a version's sums, as the app's handedInAs (src/server/library/models.ts) makes it"""
    pairs = [[k, sums[k]] for k in sorted(sums, key=lambda s: s.encode('utf-16-be'))]     # JavaScript's order
    return 'sha256:' + hashlib.sha256(json.dumps(pairs, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


# ---- what stands against approving a version: the page's rule (src/lib/workshop.ts againstApproving, over what
# src/server/workshop/view.ts reads), once more here. One list of cases holds both to it: fixtures/against-approving.json
_RESULTS = ('pass', 'warn', 'fail', 'not_run', 'n/a')
_RANK = ('n/a', 'pass', 'not_run', 'unknown', 'warn', 'fail')
_TITLES = {'import': 'Import', 'rig': 'Rig', 'face': 'Face', 'scene': 'Figure check'}
_obj = lambda v: v if isinstance(v, dict) else {}
_result = lambda v: v if isinstance(v, str) and v in _RESULTS else 'unknown'
_said = lambda v: v if isinstance(v, str) and v.strip() else None


def _json(path):
    """A file's JSON object, or None"""
    try:
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _sheet(folder, k):
    """v<k>'s review sheet as (index, stats); None when there is none, or none this reader knows"""
    top = os.path.join(folder, f'v{k}', REVIEW)
    index = _json(os.path.join(top, 'index.json'))
    schema = index and index.get('schema')
    if index is None or (isinstance(schema, (int, float)) and not isinstance(schema, bool) and schema > 1):
        return None
    return index, _json(os.path.join(top, 'stats.json')) or {}


def _wrong(g):
    """What a check of the sheet says is wrong, in its own words, and its numbers past a limit"""
    of = lambda key: g[key] if isinstance(g.get(key), list) else []
    return ([_one_line(w) for w in of('failed') if _said(w)],
            [_one_line(f'{m["name"]} {m.get("value")} (wanted {m.get("limit")})') for m in map(_obj, of('measures')) if m.get('state') == 'fail' and _said(m.get('name'))])


def _gates(sheet, record):
    """A version's checks as [(title, result, what it says is wrong, its numbers past a limit)]: its sheet's, the worse word of
    the two files; without one, its record's"""
    index, stats = sheet or ({}, {})
    words, out = _obj(index.get('gates')), {}
    for g in map(_obj, stats['gates'] if isinstance(stats.get('gates'), list) else ()):
        key = _said(g.get('key'))
        if key:
            r = _result(g.get('result'))
            other = _result(words[key]) if key in words else r
            out.setdefault(key, []).append((_said(g.get('title')) or _TITLES.get(key, key), max(r, other, key=_RANK.index), *_wrong(g)))
    for key, r in words.items():
        out.setdefault(key, [(_TITLES.get(key, key), _result(r), [], [])])
    if out:
        return [x for xs in out.values() for x in xs]
    c, own = _obj(record.get('checks')), _obj(record.get('rig')).get('kind') == 'own'
    run = lambda key: _result('not_run' if c.get(key) is None else c[key])
    return [(title, result, [], []) for title, result in (
        (_TITLES['import'], run('proportions')), (_TITLES['rig'], 'n/a' if own else run('weights')), (_TITLES['face'], run('mouth')),
        ('Clip check', run('weights')) if own else (_TITLES['scene'], 'n/a' if record.get('kind') == 'prop' else 'unknown'))]


def _checks(folder, r):
    """The review sheet of the handed-in version of round r, or None, and its checks"""
    k = int(r['v'])
    sheet = _sheet(folder, k)
    return sheet, _gates(None if r.get('no_sheet') else sheet, _json(os.path.join(folder, f'v{k}', 'model.json')) or {})


def against_approving(folder, r, found=True):
    """What stands against approving the handed-in version of round r, in the page's words; None when nothing does.
    found=False: without what the checks found (findings), which a reason can answer"""
    bare, (sheet, gates) = r.get('no_sheet'), _checks(folder, r)
    of = lambda *want: ', '.join(title for title, result, *_ in gates if result in want)
    lines = [f'{word}: {titles}' for word, titles in (('Failed', found and of('fail')), ('A warning', found and of('warn')), ('Not checked', of('not_run')), ('Not known', of('unknown'))) if titles]
    if not lines and not of('pass', 'warn', 'fail'):
        lines = ['Nothing here needed a check']
    return ' '.join(([' · '.join(lines) + '.'] if lines else [])
                    + (['It has no review sheet of its own.'] if bare else ['It has no review sheet.'] if sheet is None else [])) or None


def findings(folder, r):
    """What the checks of a version found as (check, its words, numbers past a limit that it does not name, warn or fail): what
    the check says is wrong, with its number when it names one, else its numbers, else '' for a check that says no more"""
    out = []
    for title, result, said, numbers in _checks(folder, r)[1]:
        if result in ('warn', 'fail'):
            number = {n.split(' ')[0]: n for n in numbers}
            rest = [n for key, n in number.items() if key not in said] if said else []
            out += [(title, w, rest, result) for w in dict.fromkeys([number.get(w, w) for w in said] or numbers or [''])]
    return out


_full = lambda w: f'{w[0]}: {w[1]}' if w[1] else w[0]


def _found_lines(found):
    return [f'- {"FAILED " if w[3] == "fail" else ""}{_full(w)}' + (f' [{", ".join(w[2])}]' if w[2] else '') for w in found]


def _starts(text, name):
    """Whether text begins with name, whole words of it, large or small"""
    return bool(name) and text.lower().startswith(name.lower()) and not re.match(r'\w', text[len(name):])


def _names(w, name):
    """Whether name is finding w's: its own first words, with or without its check before them; the check alone only for one without words"""
    check, _, words = name.partition(':')
    return _starts(w[1], name) or (check.strip().lower() == w[0].lower() and _starts(w[1], words.strip())) or (not w[1] and name.lower() == w[0].lower())


def _named(found, name):
    """The findings name may mean: the one it is in full (or whose measure it is), else every one it begins"""
    mine = [w for w in found if _names(w, name)]
    words = {name.lower(), name.partition(':')[2].strip().lower()}
    whole = [w for w in mine if {w[1].lower(), w[1].split(' ')[0].lower()} & words]
    return whole if len(whole) == 1 else mine


def _reasons(found, despite):
    """The findings as [{result, said, reason}], each named once with a reason by one of despite ("<its words>: <reason>");
    ModelError says which one is not, and prints them all"""
    no = lambda why: ModelError('\n'.join([f'refused: {why}', *_found_lines(found)]))
    out = {}
    for said in map(_one_line, despite):
        # a finding has colons of its own: the longest beginning of what was said that names one
        cuts = [(said[:m.start()].strip(), said[m.end():].strip()) for m in re.finditer(':', said)] + [(said, '')]
        name, reason, mine = next(((n, why, got) for n, why in reversed(cuts) if (got := _named(found, n))), ('', '', []))
        if not mine:
            raise no(f'--despite "{said[:120]}" names nothing the checks of this version found' + ('; they found, word for word:' if found else ': they found nothing'))
        if len(mine) > 1:
            raise no(f'--despite "{name[:120]}" is the beginning of more than one of these; say more of its words, with its check before them:')
        if not re.search(r'[^\W_]', reason) or len(reason) > _DESPITE['reason']:
            raise no(f'--despite "{name[:120]}" needs a reason after it, in 1 to {_DESPITE["reason"]} characters: "<its first words>: <why it may stay>"')
        if _full(mine[0]) in out:
            raise no(f'--despite names "{name[:120]}" twice')
        out[_full(mine[0])] = reason
    left = [w for w in found if _full(w) not in out]
    if left:
        raise ModelError('\n'.join([f'refused: {"one thing the checks found is" if len(left) == 1 else f"{len(left)} things the checks found are"} not answered. Look at each, and say why it may stay: --despite "<its first words>: <why>"', *_found_lines(left)]))
    cut = lambda s: s if len(s) <= _DESPITE['said'] else s[:_DESPITE['said'] - 1] + '…'
    return [{'result': w[3], 'said': cut(_full(w)), 'reason': out[_full(w)]} for w in found]


# ---- the user's own assistant, who may approve for them while they let it (approve; src/server/workshop/assistant.ts)
APPROVALS_LOG, ASSISTANT_FILE = 'workshop-approvals.jsonl', 'workshop-assistant.json'
NOT_LET = ('refused: nobody lets an assistant approve here. The user turns that on with their own click, "Let my assistant approve for me" on the '
           'Workshop page; until then a version waits for their own yes')


def assistant_let():
    """The name of the assistant the user lets approve for them: the switch's file and their last click on it in the app's
    log say so, both, for one name. ModelError when they do not, or when this runs for an agent of the app's own."""
    if os.environ.get('HARNESS_AGENT'):
        raise ModelError('refused: this is not for the app\'s own agents. Whoever builds a model, or sends who does, never approves it')
    harness, clicks = _fallib()._harness_dir(), []
    try:
        with open(os.path.join(harness, APPROVALS_LOG), encoding='utf-8') as fh:
            lines = fh.read().split('\n')
    except (OSError, ValueError):
        lines = []
    for line in lines:
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict) and x.get('what') == 'assistant':
            if x.get('decision') == 'clicked':
                clicks.append(x)
            elif x.get('decision') == 'not made' and clicks:
                clicks.pop()
    file, click = _json(os.path.join(harness, ASSISTANT_FILE)) or {}, clicks[-1] if clicks else {}
    name = _said(file.get('name'))
    if not (file.get('on') is True and click.get('on') is True and name and click.get('name') == name):
        raise ModelError(NOT_LET)
    return name


def _log_approval(line):
    """One line in the app's log of approvals, on the disk when this returns"""
    harness = _fallib()._harness_dir()
    at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    with open(os.path.join(harness, APPROVALS_LOG), 'a', encoding='utf-8') as fh:
        fh.write(json.dumps({'at': at, **line, 'origin': {'command': 'model.py approve'}}, ensure_ascii=False) + '\n')
        fh.flush()
        os.fsync(fh.fileno())


def _waits(meta, state):
    """Whether the newest version is the user's to decide on: handed in, and nothing approved since (view.ts waitsFor)"""
    last = meta['approvals'][-1] if meta['approvals'] else None
    return state['status'] == 'in review' and not (last and stamp(last['at']) >= stamp(meta['rounds'][-1]['handed']))


def _may_approve(folder, v, files, despite):
    """The model as (meta, before) and what its checks found with the reasons, when an assistant may approve its v<v> with these
    files; ModelError says why not"""
    meta, state, before = _library(folder)
    locked_, r = state['lockedThrough'], next((r for r in meta['rounds'] if r.get('v') == v), None)
    if r is None:
        raise ModelError(f'refused: v{v} is not handed in' + (f'; the newest that is, is v{locked_}' if locked_ else ''))
    if meta['type'] != 'character':
        raise ModelError('refused: only a character\'s version is approved this way; a prop waits for the user\'s own yes')
    if 'discarded' in (meta.get('tags') or []):
        raise ModelError(f'refused: {meta["id"]} is discarded')
    if any(int(t['v']) == v for t in meta.get('taken_back') or []):
        raise ModelError(f'refused: the user took the approval of v{v} back; it waits for their own yes')
    if v in state['approvedVersions']:
        raise ModelError(f'refused: v{v} is approved already' + ('' if state['approved'] == v else '; going back to it is the user\'s own click'))
    if v != locked_ or not _waits(meta, state):
        raise ModelError(f'refused: v{v} does not wait for a yes: ' + (f'v{locked_} is the newest' if v != locked_ else f'round {len(meta["rounds"])} is open' if state['status'] == 'draft' else 'another version was approved since it was handed in'))
    if files != handed_in_as(r['sums']):
        raise ModelError(f'refused: v{v} is not the version of that sum; look at it again (model.py look {meta["id"]})')
    probs = _version(folder, meta, v) + _changed(folder, v, r)[0]
    if probs:
        raise ModelError(f'refused: v{v} is not what was handed in: {"; ".join(probs[:3])}')
    against = against_approving(folder, r, found=False)
    if against:
        raise ModelError(f'refused: v{v} waits for the user\'s own yes. {against}' + (' No reason answers that' if despite else ''))
    return meta, before, _reasons(findings(folder, r), despite)


def approve_for_owner(ref, v, files, looked, despite=()):
    """The user's own assistant approves the newest version for them, as the docstring at the top says: logged first, then
    written, both under meta.json's lock. Returns (the assistant's name, a note when the bell could not be told). NoModel,
    ModelError."""
    assistant_let()                                               # before a word about the model
    folder = os.path.join(models_root(), ref) if SLUG.fullmatch(ref) else None
    if not folder or not os.path.isfile(os.path.join(folder, META_FILE)):
        raise NoModel(f'no such model in the library: {ref}')
    if not _unlinked(models_root(), folder):
        raise ModelError(f'refused: {ref} is a link to another place')
    looked = _one_line(looked or '')
    if not looked or not APPROVAL['looked'].ok(looked):
        raise ModelError('refused: --looked says what you looked at, in 1 to 1000 characters')
    try:
        with locked(os.path.join(folder, META_FILE)):
            name = assistant_let()                                # as it is now: the switch may have been turned off meanwhile
            meta, before, reasons = _may_approve(folder, v, files, despite)
            how = {'by': 'assistant', 'name': name, 'looked': looked, **({'despite': reasons} if reasons else {})}
            meta['approvals'].append({'v': v, 'at': now(), **how})
            _checked(meta)
            line = {'model': meta['id'], 'v': v, 'files': files, **how}
            try:
                _log_approval({**line, 'decision': 'approved'})
            except OSError as e:
                raise ModelError(f'refused: it could not be written into the app\'s log of approvals ({e}); nothing approved') from None
            try:
                replace_held(os.path.join(folder, META_FILE), before, _dump(meta))
            except BaseException as e:
                _log_approval({**line, 'decision': 'not made', 'why': str(e)})
                raise
    except Changed as e:
        raise ModelError(f'refused: {e}') from None
    return name, _tell_bell(meta, v, name)


def _tell_bell(meta, v, name):
    """One quiet line in the app's bell (scripts/notify-add.ts); why not, when it cannot be written: the approval stands"""
    box = os.path.join(_fallib()._harness_dir(), 'bell-inbox')
    file = f'{datetime.datetime.now(datetime.timezone.utc):%Y%m%dT%H%M%S}-{os.getpid()}-approved.json'
    failed = any(d['result'] == 'fail' for d in meta['approvals'][-1].get('despite', ()))
    title = f'{name} approved {_one_line(meta["name"])} v{v} for you' + (', with a failed check' if failed else '')
    try:
        os.makedirs(box, exist_ok=True)
        with open(os.path.join(box, f'.{file}.tmp'), 'w', encoding='utf-8') as fh:
            json.dump({'film': 'library', 'kind': 'info', 'title': title, 'link': f'/workshop/{meta["id"]}', 'at': now()}, fh, ensure_ascii=False)
        os.rename(os.path.join(box, f'.{file}.tmp'), os.path.join(box, file))
    except OSError as e:
        return f'the bell could not be told ({e})'
    return None


def look(ref, v=None):
    """A handed-in version (default the newest) for whoever is to judge it, as lines. NoModel, ModelError."""
    folder = model_folder(ref)
    meta, state, _ = _library(folder)
    k = v or state['lockedThrough']
    r = next((r for r in meta['rounds'] if r.get('v') == k and k), None)
    if r is None:
        raise ModelError(f'refused: v{v} is not handed in' if v else 'refused: no version is handed in yet')
    sheet, top = _sheet(folder, k), os.path.join(folder, f'v{k}', REVIEW)
    files = [_said(_obj(f).get('file')) for i in (sheet or ({}, {}))[0].get('items') or [] for f in _obj(i).get('files') or []]
    changed = _changed(folder, k, r)[0]
    waits = k == state['lockedThrough'] and _waits(meta, state)
    return [f'{meta["id"]} v{k} · {meta["name"]}, a {meta["type"]} in the style {meta["style"]}', f'files: {handed_in_as(r["sums"])}',
            f'asked: {_one_line(r["asked"])}', *(f'look at: {os.path.join(top, f)}' for f in dict.fromkeys(files) if f and _PLAIN(f)),
            f'against it: {" ".join([*changed, against_approving(folder, r) or ""]).strip() or "nothing"}', *_found_lines(findings(folder, r)),
            'only the user can approve it: they took its approval back' if any(int(t['v']) == k for t in meta.get('taken_back') or []) and k not in state['approvedVersions'] else 'it waits for a yes' if waits else f'it waits for no yes ({"approved" if k in state["approvedVersions"] else state["status"]})']


def _sheet_command(folder, model_id):
    """What makes a review sheet, run in the studio folder"""
    ref = model_id if os.path.realpath(model_folder(model_id)) == os.path.realpath(folder) else os.path.abspath(folder)
    return f'.venv/bin/python tools/previz/blender_run.py tools/blender/review_sheet.py -- {ref} --beauty draft'


def made_from(model_id, k, sums):
    """The files a review sheet is of, and their sums (from the version's): its index.json's made_from"""
    return {name: sums.get(name) for name in (f'{model_id}-model-v{k}.blend', 'model.json')}


def sheet_problem(review, want):
    """Why review/ is no sheet of the version whose files are want (made_from()), as words after "v<k> "; None when it is"""
    path = os.path.join(review, 'index.json')
    if not os.path.isfile(path):
        return 'has no review sheet'
    try:
        with open(path, encoding='utf-8') as fh:
            got_ = json.load(fh).get('made_from')
    except (OSError, ValueError, AttributeError):
        return 'has a review sheet that cannot be read'
    return None if got_ == want else 'changed after its review sheet was made'


def open_version(folder):
    """The open version as (its number, its folder, made_from()), which review_sheet.py may write a review/ into: refused
    for one handed in, as hand-in refuses it. NoModel, ModelError."""
    folder = os.path.abspath(folder)
    meta, k, sums, _ = _open_version(folder)
    return k, os.path.join(folder, f'v{k}'), made_from(meta['id'], k, sums)


def review_part(folder):
    """<model>/.review.part-<this process>, empty: where a review sheet is built, beside the versions, before put_review()
    moves it into place. A dead run's are cleared; the sheet it had set aside goes back first. ModelError."""
    folder = os.path.abspath(folder)
    try:
        with locked(os.path.join(folder, META_FILE)):
            k = _library(folder)[1]['open']
            target = os.path.join(folder, f'v{k}', REVIEW)
            for name in os.listdir(folder):
                m = OLD_REVIEW.fullmatch(name)
                if m and int(m.group(1)) == k and not _alive(int(m.group(2))) and not os.path.lexists(target):
                    os.rename(os.path.join(folder, name), target)
    except Changed as e:
        raise ModelError(f'refused: {e}') from None
    _clear_dead(folder)
    part = os.path.join(folder, f'.{REVIEW}.part-{os.getpid()}')
    shutil.rmtree(part, ignore_errors=True)
    os.mkdir(part)
    return part


def put_review(folder, k, part):
    """part/ moved into place as v<k>/review/, the one there replaced whole and nothing else touched. Under meta.json's
    lock, and only while v<k> is still open and its files are the ones the sheet was made from (its index.json): a version
    handed in, or changed, while its sheet rendered gets none. A failed move puts the old one back. Returns its folder.
    NoModel, ModelError."""
    folder = os.path.abspath(folder)
    v = os.path.join(folder, f'v{k}')
    target, old = os.path.join(v, REVIEW), os.path.join(folder, f'.{REVIEW}-v{k}.part-{os.getpid()}')
    try:
        with locked(os.path.join(folder, META_FILE)):
            meta, state, _ = _library(folder)
            if state['open'] != k:
                raise ModelError(f'refused: v{k} was handed in while its review sheet was being made; nothing written')
            here = {name: file_sum(os.path.join(v, name)) for name in made_from(meta['id'], k, {})}
            if sheet_problem(part, here):
                raise ModelError(f'refused: v{k} changed while its review sheet was being made; nothing written, make it again')
            if os.path.lexists(target):
                os.rename(target, old)
            try:
                os.rename(part, target)
            except OSError:
                if os.path.lexists(old):
                    os.rename(old, target)
                raise
    except OSError as e:
        raise ModelError(f'refused: v{k}/{REVIEW}/ could not be written ({e}); nothing written') from None
    except Changed as e:
        raise ModelError(f'refused: {e}') from None
    shutil.rmtree(old, ignore_errors=True)
    return target


def _refuse_unless_open(state):
    """ModelError unless the last round is open: hand-in's and publish's rule."""
    if state['status'] != 'draft':
        raise ModelError(f'refused: v{state["lockedThrough"]} is handed in already' + (
            ' and waits for the owner\'s review' if state['status'] == 'in review'
            else ' and approved; a later change starts with model.py next --asked'))


# A library model's bench (#114): <model>/bench/, a small Blender film with one character, C01, in the model's style, in
# which every M2 tool (import_model.py, rig.py, face.py, figure_check.py, clip_check.py, generate.py) and fal_tts.py run
# unchanged. It is never a version, never cast and never listed; publish copies a finished bench version into the
# model's open version.
BENCH, BENCH_CID = 'bench', 'C01'
FILES = ('.glb', '.vrm', '.fbx', '.blend')                      # a model whole in one file; import_model.py reads .gltf and .obj too
BENCH_JSON = os.path.join('check', 'bench.json')               # the bench version a library version was published from
CARDS = os.path.join('review', 'cards.json')                    # the bench's quote cards (tools/fal/fallib.py)
REVIEW = 'review'                                              # a library version's review sheet (review_sheet.py), v<n>/review/
WORK = os.path.join(styles.STUDIO, 'templates', 'blender', 'work.blend')   # an empty .blend (fixtures/empty_blend.py)
SPEND_TABLE = ('| date | stage | service | job id | units | rate | cost | version or take | purpose | the user\'s go |\n'
               '|---|---|---|---|---|---|---|---|---|---|\n')   # tools/film/new_film.py's
WANTED = ('proportions', 'weights', 'mouth')                    # the checks publish needs passed


_PLAIN = lambda name: name not in ('', '.', '..') and '/' not in name and '\0' not in name   # a file name in a folder


def _unlinked(folder, path):
    """path is inside folder with no symbolic link on the way from it (folder itself may be one)."""
    inner = os.path.relpath(os.path.abspath(path), os.path.abspath(folder))
    return not inner.startswith('..') and os.path.realpath(path) == os.path.join(os.path.realpath(folder), inner)


def bench_folder(folder):
    """<model>/bench, the model's bench. NoModel when there is none; ModelError when it is not a folder of the model's
    own (a symbolic link, or a file)."""
    bench = os.path.join(os.path.abspath(folder), BENCH)
    if not os.path.lexists(bench):
        raise NoModel(f'{os.path.basename(os.path.abspath(folder))} has no bench yet; model.py bench makes it')
    if not os.path.isdir(bench) or not _unlinked(folder, bench):
        raise ModelError(f'refused: {BENCH}/ is not a folder of the model\'s own (a symbolic link on the way, or a file); a '
                         'bench lives inside the model\'s folder')
    return bench


def bench_tag(name):
    """The bench's previz tag: the model's name in capitals ("Grumpy baker": GRUMPY_BAKER); MODEL when that is no tag."""
    return person.tag(name) or 'MODEL'


def _one_line(s):
    """s with every run of spaces and line breaks as one space: words that cannot start a line of their own in a brief."""
    return ' '.join(s.split())


def _bench_cards(meta):
    """The bench's cards file, empty: tools/fal/fallib.py writes the quote of a paid job there, and refuses a film without one."""
    return json.dumps({'title': f'Workshop · {_one_line(meta["name"])}', 'sections': []}, indent=1, ensure_ascii=False) + '\n'


def _bench_files(meta, height, fal_cap):
    """The bench's files but its frozen style and work file, as {path in the bench: text}. The name and the brief are the
    owner's words: on one line in the markdown (a "fal budget" line in them would set the cap), a literal in spec.py."""
    name, asked = _one_line(meta['name']), meta['rounds'][0]['asked']
    tag, title = bench_tag(name), f'Workshop · {name}'
    spec = {BENCH_CID: {'name': name, 'desc': asked, 'instruction': '',
                        'text': (f'This is how I look and this is how I sound. My name is {name}, and this is my voice, '
                                 'calm and clear. I say it once, slowly, so that you can hear every word I say.')}}
    js = lambda data: json.dumps(data, indent=1, ensure_ascii=False) + '\n'
    return {
        'brief.md': f"""# {title}

The bench of the library model {meta['id']}: its working film, made by tools/blender/model.py bench. Every Blender tool
runs here as in a film, on its one character, {BENCH_CID}; model.py publish copies a finished version into the library.
It is never in films.txt, never cast and never released.

- Title: {title}
- Video: Blender, style {meta['style']}
- Voices: fal
- fal budget: €{fal_cap} (the setup default)

## Cast
- **{BENCH_CID} {name}** (tag {tag}, {n(height)} m): {_one_line(asked)}
""",
        os.path.join('previz', 'film.json'): js({'title': title, 'ratio': '16:9', 'fps': 24, 'res': 540,
                                                 'cast': {tag: {'height': height, 'name': name}}}),
        os.path.join('blender', 'cast.json'): js({'cast': {tag: {'cid': BENCH_CID, 'version': 1}}}),
        CARDS: _bench_cards(meta),
        'spend.md': f'# Spend · {title}\n\nfal budget: €{fal_cap}. One line per paid job, written when it is submitted; '
                    f'a blocked job at 0.\n\n{SPEND_TABLE}',
        os.path.join('voices', 'spec.py'): ('"""The bench\'s tables for the voice scripts (tools/voices/spec_template.py), '
                                            f'written by model.py bench."""\n\nTITLE = {title!r}\n\n'
                                            f'SPEC = {spec!r}\n\nLINES = []\n'),
    }


def make_bench(folder, height=None):
    """The model's bench, as (folder, made): an existing one is returned as it is; a new one is built whole beside it
    and moved into place, so a failure leaves nothing. It holds brief.md (on Blender in the model's style, voices on
    fal, the fal budget), blender/style.json (frozen), previz/film.json (one tag, the model's name in capitals, at
    height), blender/cast.json (the tag pinned to C01 v1, for import_model.py's height), review/cards.json (the quote
    cards; a bench made before #115 is given one, and nothing else), spend.md, voices/spec.py (C01's candidate text) and the empty work file cast/C01-<id>/model/source/<id>-work.blend. When another run made the
    bench meanwhile, that one is returned. NoModel, ModelError."""
    meta, _, _ = _library(folder)
    folder = os.path.abspath(folder)
    bench = os.path.join(folder, BENCH)
    if os.path.lexists(bench):
        bench = bench_folder(folder)
        if not os.path.lexists(os.path.join(bench, CARDS)):
            os.makedirs(os.path.join(bench, os.path.dirname(CARDS)), exist_ok=True)
            write_whole(os.path.join(bench, CARDS), _bench_cards(meta))
        return bench, False
    if height is None or not SCHEMA['height'].ok(height):
        raise ModelError(f'refused: a new bench needs --height <m>, {SCHEMA["height"].want} (got {got(height)}): the '
                         'model\'s standing height, which import_model.py scales it to')
    usable = styles.usable(meta['style'])
    if isinstance(usable, tuple):
        raise ModelError(f'refused: style {meta["style"]}: {usable[1]}')
    fallib = _fallib()
    try:
        fal_cap = fallib.money(fallib.settings()['budget_eur'])
    except fallib.FalError as e:
        raise ModelError(f'refused: the fal settings cannot be read: {e}') from None
    part = os.path.join(folder, f'.{BENCH}.part-{os.getpid()}')
    try:
        _clear_dead(folder)
        for name, text in _bench_files(meta, height, fal_cap).items():
            path = os.path.join(part, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'x', encoding='utf-8') as fh:
                fh.write(text)
        status, message = styles.copy(part, meta['style'])
        if status != 'written':
            raise ModelError(f'refused: {message}')
        source = os.path.join(part, 'cast', f'{BENCH_CID}-{meta["id"]}', 'model', 'source')
        os.makedirs(source)
        shutil.copyfile(WORK, os.path.join(source, f'{meta["id"]}-work.blend'))
        os.rename(part, bench)
    except OSError as e:
        shutil.rmtree(part, ignore_errors=True)
        if os.path.lexists(bench):                                # another run made it meanwhile
            return bench_folder(folder), False
        raise ModelError(f'refused: {BENCH}/ could not be made ({e}); nothing written') from None
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise
    return bench, True


def _from_version(ref, own):
    """The file a handed-in library version was made from and what it says of itself, as (path, provenance): its separate
    parts when it was built by hand and they are kept, else the original. own: the folder of the model that starts, whose
    own version hands on the base it had itself. NoModel, ModelError."""
    other, n_ = ref[len('library:'):].rsplit('@v', 1)
    folder, k = os.path.join(models_root(), other), int(n_)
    meta, state, _ = _library(folder)
    if k > state['lockedThrough']:
        raise ModelError(f'refused: {ref} is not handed in; a model starts from a version that no longer changes')
    changed = _changed(folder, k, next(r for r in meta['rounds'] if r.get('v') == k))[0]
    record, probs = read(os.path.join(folder, f'v{k}', 'model.json'))
    if changed or probs:
        raise ModelError('\n'.join(f'refused: {ref}: {p}' for p in changed or probs))
    made_from_ = _original(os.path.join(folder, f'v{k}'))
    if not made_from_:
        raise ModelError(f'refused: {ref} has no {IMPORT}, so the file it was made from is not known')
    name, was = made_from_
    kept = [os.path.join(folder, 'source'), os.path.join(folder, BENCH, 'cast', f'{BENCH_CID}-{other}', 'model', 'source')]
    path = next((p for p in (os.path.join(x, name) for x in kept) if os.path.isfile(p) and _unlinked(folder, p) and file_sum(p) == was), None)
    if not path:                                                  # published before #115, and its bench is gone or changed
        raise ModelError(f'refused: the file {ref} was made from, {name}, is not kept as it was, in its source/ or its bench')
    parts = _parts_of(name) and os.path.join(os.path.dirname(path), _parts_of(name))
    found, p = parts if parts and os.path.isfile(parts) and _unlinked(folder, parts) else path, record['provenance']
    if os.path.realpath(folder) != os.path.realpath(own):
        return found, {'kind': 'built', 'by': 'modeler', 'base': {'ref': ref, 'provenance': p}}
    return found, p if p['kind'] == 'built' else {'kind': 'built', 'by': 'modeler', 'base': {'ref': f'source/{name}', 'provenance': p}}


def _copy_same(have, to, was):
    """have copied to a new file, whole and still what it was: its sum before (was), the copy's and its own after are one, or
    there is no copy and ModelError says so (another program was writing it)"""
    shutil.copyfile(have, to)
    if file_sum(to) != was or file_sum(have) != was:
        os.remove(to)
        raise ModelError(f'refused: {os.path.basename(have)} changed while it was being copied; wait until it is saved, and try again')


def _said_from(folder, path):
    """Where the user said a model file is from, when they started the model with it in the app: start.json's words
    (src/server/workshop/actions.ts), for the very file it names: source/<name> in the
    model, or the full path of one that could not be put there"""
    try:
        with open(os.path.join(folder, 'start.json'), encoding='utf-8') as fh:
            said = json.load(fh)
        file, words = said.get('file'), said.get('from')
    except (OSError, ValueError, AttributeError):
        return None
    ours = isinstance(file, str) and os.path.realpath(os.path.join(folder, file)) == os.path.realpath(path)
    return words if ours and isinstance(words, str) and words.strip() else None


def base_from(folder, ref, provenance=None):
    """A model that starts from another one (refine, #115): the file copied into the bench's source/ and <id>-base.json written
    beside it, the built provenance import_model.py takes, as (the copy, the provenance). ref: library:<id>@v<n> (the
    original that version was made from, as <id>-v<n>-<name>; the model's own version: its name as it is) or a model file
    anywhere, only read; provenance: a file's own, an asset's say (default: its fal receipt's when it has one beside it, with
    the pictures it was made from copied too; else the user's). The copy has no fal receipt beside
    it, since a receipt would make the import call the result generated. Refused, with nothing written, as the
    docstring at the top says. NoModel, ModelError."""
    meta, state, _ = _library(folder)
    _refuse_unless_open(state)
    folder = os.path.abspath(folder)
    d = model_dir(bench_folder(folder), BENCH_CID)
    if not d:
        raise ModelError(f'refused: the bench has no cast/{BENCH_CID}-<id>/; it is not one model.py bench made')
    source = os.path.join(d, 'source')
    if FROM.fullmatch(ref):
        if provenance is not None:
            raise ModelError('refused: a library version says itself where it came from; --provenance is for a file')
        path, block = _from_version(ref, folder)
        own = ref[len('library:'):].rsplit('@', 1)[0] == meta['id']
        name = os.path.basename(path) if own else f'{ref[len("library:"):].replace("@", "-")}-{os.path.basename(path)}'
    else:
        path = os.path.abspath(os.path.expanduser(ref))
        if not os.path.isfile(path):
            raise NoModel(f'no such file: {ref} (give a model file, or library:<id>@v<n>)')
        stem, ext = os.path.splitext(os.path.basename(path))
        if ext.lower() not in FILES:
            raise ModelError(f'refused: {os.path.basename(path)}: a model starts from one whole file ({", ".join(FILES)}); a .gltf or an '
                             '.obj keeps its colours in other files: export it as .glb')
        if not os.path.getsize(path):
            raise ModelError(f'refused: {os.path.basename(path)} is empty')
        name = (re.sub(r'[^A-Za-z0-9._-]+', '-', latin(stem)).strip('-.') or 'model') + ext.lower()
        if os.path.dirname(path) != source and re.match(re.escape(meta['id']) + r'-(?:work|built|fused)\b', name, re.I):
            name = f'start-{name}'                               # never taken for the Modeler's own files (recipes/model.md)
        receipt = os.path.splitext(path)[0] + '.fal.json'          # beside a generated file, in the bench that made it
        p = provenance if provenance is not None else provenance_from_receipt(receipt) if os.path.isfile(receipt) else {'kind': 'user'}
        if isinstance(p, dict) and p.get('kind') == 'user':
            said = _said_from(folder, path)
            if said and p.get('from') not in (None, said):
                raise ModelError(f'refused: the user said where {os.path.basename(path)} is from when they started the model: "{said}" '
                                 '(start.json). Leave "from" out, and their words are kept; what they told you since goes into the notes')
            p = {**({'from': said} if said else {}), **p, 'file': name}
        block = {'kind': 'built', 'by': 'modeler', 'base': {'ref': f'source/{name}', 'provenance': p}}
    probs = [x for x in problems({'id': meta['id'], 'name': meta['name'], 'version': 1, 'made': meta['made'], 'height': 1, 'provenance': block,
                                  'style': {'id': meta['style'], 'version': 1}}) if x.startswith('provenance')]
    if probs:
        raise ModelError('\n'.join(f'refused: {x}' for x in probs))
    pictures = [] if os.path.dirname(path) == source or FROM.fullmatch(ref) else _pictures(os.path.dirname(os.path.dirname(path)), {'provenance': block})
    copies = [(path, name)]
    for _, given, p in pictures:                                  # another bench's: they come along, by their names here
        have = os.path.normpath(os.path.join(os.path.dirname(os.path.dirname(path)), given))
        if not os.path.isfile(have):
            raise ModelError(f'refused: {given}, the picture {os.path.basename(path)} was generated from, is not there any more')
        copies.append((have, _picture_name(have, [os.path.join(x, 'source', os.path.basename(have)) for x in (d, folder)])))
        p['images'] = [f'source/{copies[-1][1]}' if x == given else x for x in p['images']]
    dest = os.path.join(source, name)
    if not _unlinked(folder, dest):
        raise ModelError(f'refused: {rel(dest, folder)} is reached through a symbolic link; a bench holds its own files')
    sums = {have: file_sum(have) for have, _ in copies}
    for have in [dest] + ([os.path.join(folder, 'source', name)] if block['base'] and block['base']['ref'] == f'source/{name}' else []):
        if os.path.lexists(have) and not (os.path.isfile(have) and file_sum(have) == sums[path]):
            raise ModelError(f'refused: {rel(have, folder)} is there already, with other content; copy the file under another name and give that')
    made = []
    try:
        for have, to in ((have, os.path.join(source, n_)) for have, n_ in copies):
            if os.path.lexists(to):
                continue
            part = f'{to}.part-{os.getpid()}'
            try:
                _copy_same(have, part, sums[have])
                os.rename(part, to)
                made.append(to)
            finally:
                if os.path.lexists(part):
                    os.remove(part)
        write_whole(os.path.join(source, f'{meta["id"]}-base.json'), json.dumps(block, indent=1, ensure_ascii=False) + '\n')
    except (OSError, ModelError) as e:
        for to in made:                                           # all of it, or nothing
            os.remove(to)
        if isinstance(e, ModelError):
            raise
        raise ModelError(f'refused: {name} could not be copied into the bench ({e})') from None
    return dest, block


def _published_from(target):
    """" (published from bench C01 v<k>)" when target holds check/bench.json, else ''."""
    try:
        with open(os.path.join(target, BENCH_JSON), encoding='utf-8') as fh:
            return f' (published from bench {BENCH_CID} v{json.load(fh)["bench_version"]})'
    except (OSError, ValueError, KeyError, TypeError):
        return ''


def _unchecked(data):
    """The checks a bench version has not passed, as "checks.<c> is <value>": proportions, weights and mouth pass (n/a
    for a prop, and an own rig's proportions, which it is never fitted to)."""
    checks = data.get('checks') if isinstance(data.get('checks'), dict) else {}
    prop, own = data.get('kind') == 'prop', (data.get('rig') or {}).get('kind') == 'own'
    said = {c: checks.get(c, 'not_run') for c in WANTED}
    return [f'checks.{c} is {v}' for c, v in said.items()
            if not (v == 'pass' or (v == 'n/a' and (prop or (own and c == 'proportions'))))]


def _original(version_dir):
    """The file a version was made from, as its import kept it (check/import.json): (name, sum); None when it has no such
    record (nothing imported it). ModelError when the record does not name a file in source/."""
    path = os.path.join(version_dir, IMPORT)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding='utf-8') as fh:
            source = json.load(fh)['source']
        name, was = source['name'], source['sha256_before']
    except (OSError, ValueError, KeyError, TypeError):
        name = was = None
    if not (isinstance(name, str) and _PLAIN(name) and isinstance(was, str) and SUM.fullmatch(was)):
        raise ModelError(f'refused: {IMPORT} does not say which file in source/ it was made from; import it again')
    return name, was


def _parts_of(name):
    """The file with the separate parts a fused file was made of, by recipes/model.md's names (<id>-built-r<n>.blend for
    <id>-fused-r<n>.blend); None for any other file"""
    m = re.fullmatch(r'(.+)-fused-(r\d+[a-z]*\.blend)', name)
    return f'{m.group(1)}-built-{m.group(2)}' if m else None


def _pictures(d, record):
    """The pictures a generated provenance names (the version's, or its source/ base's), as [(key, path from d, block)]: d is
    the bench's model/, which the paths are from"""
    p = record['provenance']
    at, base = 'provenance', p.get('base') if p.get('kind') == 'built' else None
    if isinstance(base, dict) and base['ref'].startswith('source/'):
        at, p = 'provenance.base.provenance', base['provenance']
    return [(f'{at}.images', x, p) for x in p.get('images') or []] if p.get('kind') == 'generated' else []


def _picture_name(path, others):
    """A picture's name in a source/ where others are, or would be: its own, or with its sum when one of them has that name and
    other content"""
    name = os.path.basename(path)
    if all(not os.path.isfile(o) or file_sum(o) == file_sum(path) for o in others if os.path.basename(o) == name):
        return name
    stem, ext = os.path.splitext(name)
    return f'{stem}-{file_sum(path)[7:15]}{ext}'


def _to_keep(folder, d, src, data):
    """What publish copies from the bench into the model's source/ so that the version can be made again without its bench,
    as [(key, the bench's file, its name in source/, its sum)], and the record with its pictures' paths as they are there
    (source/<name>, from the model's folder): the files the record names (sources()), the file the version was imported from,
    with the sum it had then, its fal receipt and its parts, and the pictures. sources() stays as it is: the check asks for
    its files in versions published before, which have only those. ModelError when one is not there or is not the same file."""
    source, record = os.path.join(d, 'source'), json.loads(json.dumps(data))
    entry = lambda key, have, name: (key, have, name, file_sum(have) if os.path.isfile(have) else None)   # None: refused after, a broken link
    keep = [entry(key, os.path.join(source, name), name) for key, name in sources(data)]
    made_from_ = _original(src)
    if made_from_:
        name, was = made_from_
        path = os.path.join(source, name)
        if not os.path.isfile(path):
            raise ModelError(f'refused: source/{name} ({IMPORT}) is not in the bench any more; the version was made from it: put it back')
        if file_sum(path) != was:
            raise ModelError(f'refused: source/{name} ({IMPORT}) changed since the version was made from it; import it again')
        keep.append((IMPORT, path, name, was))
        for more in (os.path.splitext(name)[0] + '.fal.json', _parts_of(name)):
            if more and os.path.lexists(os.path.join(source, more)):
                keep.append(entry(IMPORT, os.path.join(source, more), more))
    bench = os.path.dirname(os.path.dirname(os.path.dirname(d)))
    for key, given, block in _pictures(d, record):
        path = os.path.normpath(os.path.join(d, given))
        if not os.path.exists(path) and _PLAIN(given.removeprefix('source/')) and os.path.isfile(os.path.join(folder, given)):
            continue                                              # an earlier version's, as its own publish left it
        if os.path.isabs(given) or not path.startswith(bench + os.sep) or not os.path.isfile(path):
            raise ModelError(f'refused: {given} ({key}) is not a file of the bench; the model was made from that picture: put it back')
        name = _picture_name(path, [k[1] for k in keep] + [os.path.join(folder, 'source', os.path.basename(path))])
        keep.append(entry(key, path, name))
        block['images'] = [f'source/{name}' if x == given else x for x in block['images']]
    seen = {k[2]: k for k in reversed(keep)}                      # each once, by its first key
    return list(seen.values())[::-1], record


def _missing_from_library(folder, keep):
    """The files of keep (_to_keep) that are not in the model's source/ yet, as [(the bench's, the library's)]. ModelError
    when either is reached through a symbolic link, or the library's has other content."""
    out = []
    for key, have, name, was in keep:
        dest = os.path.join(folder, 'source', name)
        for path in (have, dest):
            if not _unlinked(folder, path):
                raise ModelError(f'refused: {rel(path, folder)} ({key}) is reached through a symbolic link; a model holds its '
                                 'own files (copy it in)')
        if not os.path.lexists(dest):
            out.append((have, dest))
        elif not os.path.isfile(dest) or file_sum(dest) != was:
            raise ModelError(f'refused: source/{name} ({key}) is in the library model already, with other content; '
                             'rename the file in the bench and import it again')
    return out


def _move_in(folder, keep, part, staged, target):
    """The staged source files the library has not got linked into source/, never over another file, and the part folder
    moved into place as target: onto nothing or an empty folder (the Mac's own files are taken out), so os.rename fails
    when anything else is there. A failure takes out what was added. Under meta.json's lock, so that no other publish
    counts on a source file this one takes out again. OSError, Changed, ModelError."""
    source, added = os.path.join(folder, 'source'), []
    with locked(os.path.join(folder, META_FILE)):
        made = not os.path.isdir(source)
        try:
            for _, dest in _missing_from_library(folder, keep):       # again: another publish may have run meanwhile
                os.makedirs(source, exist_ok=True)
                os.link(os.path.join(staged, os.path.basename(dest)), dest)
                added.append(dest)
            for x in os.listdir(target) if os.path.isdir(target) else ():
                if JUNK.match(x):
                    os.remove(os.path.join(target, x))
            os.rename(part, target)
        except BaseException:
            for dest in added:
                os.remove(dest)
            if made and os.path.isdir(source):
                os.rmdir(source)
            raise


def publish_bench(folder, k):
    """Bench C01 v<k> copied into the model's open version v<n> (made when it is not there yet), as (n, k): its files as
    they are, the .blend named <id>-model-v<n>.blend, model.json's id and version rewritten (every other key as it
    was, but the paths of its pictures), check/bench.json written {bench_version, from, at, sha256 of the .blend}, and what
    the version was made from copied into the model's source/ (_to_keep). Built whole beside v<n> and moved into place (_move_in). Refused, with
    nothing written, unless the last round is open, v<n>/ is empty, the bench is the model's own, bench v<k> holds no
    symbolic link, its model.json passes the check (the folder check, and meta.json's type and style) and its
    proportions, weights and mouth checks pass, and each source file is reached through no symbolic link and is not in
    source/ with other content. A failure on the way, or a file that appears in v<n>/ meanwhile, is refused too and
    leaves the model as it was. NoModel, ModelError."""
    meta, state, _ = _library(folder)
    _refuse_unless_open(state)
    folder, n = os.path.abspath(folder), state['lockedThrough'] + 1
    bench = bench_folder(folder)
    said = f'bench {BENCH_CID} v{k}'
    d = model_dir(bench, BENCH_CID)
    src = os.path.join(d, f'v{k}') if d else None
    if not src or not os.path.isdir(src):
        raise NoModel(f'the bench has no {BENCH_CID} v{k} ({rel(src or os.path.join(bench, "cast"), folder)})')
    if not _unlinked(folder, src):
        raise ModelError(f'refused: {said} is reached through a symbolic link ({rel(src, folder)}); a bench holds its own files')
    _, links = _files(src)
    if links:
        raise ModelError('\n'.join(f'refused: {said}/{x}: a symbolic link; a version holds its own files (copy it in)' for x in links))
    path = os.path.join(src, 'model.json')
    if not os.path.isfile(path):
        raise ModelError(f'refused: {said} has no model.json')
    data, probs = read(path)
    probs += _matches(meta, data)
    if probs:
        raise ModelError('\n'.join(f'refused: {said}/model.json: {p}' for p in probs))
    unchecked = _unchecked(data)
    if unchecked:
        raise ModelError(f'refused: {said} is not checked: {", ".join(unchecked)}; publish takes a version whose '
                         f'{", ".join(WANTED[:-1])} and {WANTED[-1]} checks pass (rig.py, face.py, figure_check.py)')
    target = os.path.join(folder, f'v{n}')
    if os.path.lexists(target) and (os.path.islink(target) or not os.path.isdir(target)
                                    or any(not JUNK.match(x) for x in os.listdir(target))):
        raise ModelError(f'refused: v{n}/ holds files already{_published_from(target)}; publish never writes over a '
                         f'version: hand it in, or take its files out first')
    keep, record = _to_keep(folder, d, src, data)
    _missing_from_library(folder, keep)                           # refused before anything is written
    record.update(id=meta['id'], version=n)                       # the keys in their places
    part, staged = (os.path.join(folder, f'.{x}.part-{os.getpid()}') for x in (f'v{n}', 'source'))
    try:
        _clear_dead(folder)
        shutil.copytree(src, part, ignore=lambda _, names: [x for x in names if JUNK.match(x)])
        blend = os.path.join(part, f'{meta["id"]}-model-v{n}.blend')
        os.rename(os.path.join(part, f'{BENCH_CID}-model-v{k}.blend'), blend)
        stamp_ = {'bench_version': k, 'from': rel(src, folder), 'at': now(), 'sha256': file_sum(blend)}   # the copy's
        for name, out in (('model.json', record), (BENCH_JSON, stamp_)):
            os.makedirs(os.path.dirname(os.path.join(part, name)), exist_ok=True)
            with open(os.path.join(part, name), 'w', encoding='utf-8') as fh:
                fh.write(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
        os.mkdir(staged)
        for _, have, name, was in keep:
            _copy_same(have, os.path.join(staged, name), was)
        _move_in(folder, keep, part, staged, target)
    except OSError as e:
        raise ModelError(f'refused: v{n}/ could not be written ({e}); nothing published') from None
    except Changed as e:
        raise ModelError(f'refused: {e}') from None
    finally:
        for x in (part, staged):                                  # part is v<n>/ by now, unless it failed
            shutil.rmtree(x, ignore_errors=True)
    return n, k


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


def _check_library(folder):
    meta, state, probs, notes = library_problems(folder)
    for line in probs + notes:
        print(line)
    if probs:
        return 1
    k = len(versions(folder))
    said = (f'approved v{state["approved"]}' if state['status'] == 'approved'
            else state['status'] + (f', approved v{state["approved"]}' if state['approved'] else ''))
    print(f'ok: {meta["id"]} {meta["name"]}, {k} version{"" if k == 1 else "s"}, {said}')
    return 0


def _check(ref):
    folder = model_folder(ref)
    if os.path.isfile(os.path.join(folder, META_FILE)):
        return _check_library(folder)
    path = os.path.join(ref, 'model.json') if os.path.isdir(ref) else ref
    if not os.path.isfile(path):
        print(f'no model file at {ref}', file=sys.stderr)
        return 2
    return 0 if _report(path, *read(path), rel(path, styles.STUDIO)) else 1


def _check_film(film):
    if not os.path.isdir(film):
        print(f'no such film: {film}', file=sys.stderr)
        return 2
    notes = []
    files = _film_files(film, notes)
    for part in glob.glob(os.path.join(glob.escape(film), '.cast-*.nosync', 'journal.json')):
        print(f'{rel(os.path.dirname(part), film)}: a character is being cast into the film, or that was cut off; the Characters page '
              'of the app settles it')
    if not files:
        print(f'no models in {film} yet')
    results = [_report(path, data, probs, rel(path, film)) for path, data, probs in files]
    for note in notes:
        print(f'blender/cast.json: {note}')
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


def _library_command(A):
    """new, next, hand-in, look, approve, bench, base or publish: their lines, or why not (exit 1 refused, 2 no such model)."""
    try:
        if A.command == 'new':
            print(new_model(A.id, A.name, A.type, A.style, A.asked, A.start, A.by))
        elif A.command == 'next':
            print('\n'.join(next_version(model_folder(A.ref), A.asked)))
        elif A.command == 'bench':
            bench, made = make_bench(model_folder(A.ref), A.height)
            print(f'{bench}\n' + ('made: the bench, C01 in the model\'s style' if made else 'there already, kept as it is'))
        elif A.command == 'base':
            try:
                given = None if A.provenance is None else json.loads(open(A.provenance, encoding='utf-8').read() if os.path.isfile(A.provenance) else A.provenance)
            except (OSError, ValueError) as e:
                raise ModelError(f'refused: --provenance: not JSON, or a file holding it ({e})') from None
            path, block = base_from(model_folder(A.ref), A.source, given)
            b = block['base']
            print(f'{path}\n' + (f'base: {b["ref"]} ({b["provenance"]["kind"]})' if b else 'base: none, it was built by hand'))
        elif A.command == 'publish':
            folder = model_folder(A.ref)
            n_, k = publish_bench(folder, A.bench_version)
            print(f'published: {os.path.basename(os.path.abspath(folder))} v{n_} from bench {BENCH_CID} v{k}')
        elif A.command == 'look':
            print('\n'.join(look(A.ref, A.v)))
        elif A.command == 'approve':
            name, note = approve_for_owner(A.ref, A.v, A.files, A.looked, A.despite)
            print(f'approved: {A.ref} v{A.v}, by {name} for the user' + (f'\n{note}' if note else ''))
        else:
            folder = model_folder(A.ref)
            k = hand_in(folder, A.no_sheet)
            print(f'handed in: {os.path.basename(os.path.abspath(folder))} v{k}' + (f', without a review sheet: {A.no_sheet.strip()}' if A.no_sheet else ''))
    except NoModel as e:
        print(e, file=sys.stderr)
        return 2
    except ModelError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


def _clips(A):
    if not os.path.isdir(A.film):
        print(f'no such film: {A.film}', file=sys.stderr)
        return 2
    try:
        data = edit_clips(A.film, A.cid, A.n, pairs(A.set, '--set'), A.drop, pairs(A.stride, '--stride', float),
                          pairs(A.loop, '--loop', yes_no))
    except NoModel as e:
        print(e, file=sys.stderr)
        return 2
    except (ModelError, Changed) as e:
        print(f'clips {A.cid} v{A.n} refused: {e}', file=sys.stderr)
        return 1
    for verb, c in data['rig']['clips'].items():
        print(clip_line(verb, c))
    print(f'clips {A.cid} v{A.n} ' + ('written' if A.set or A.drop or A.stride or A.loop else 'ok'))
    return 0


def _pick(film, cid, n):
    if not os.path.isdir(film):
        print(f'no such film: {film}', file=sys.stderr)
        return 2
    try:
        print(rel(pick(film, cid, n), film))
    except NoModel as e:
        print(e, file=sys.stderr)
        return 2
    return 0


def _cast(A):
    """cast: its line (or the facts as JSON), or why not; a stop signal takes back what it had done"""
    import signal
    import cast_model                                             # (it imports this file as `model`: its errors are that one's)
    said = cast_model.models
    if not os.path.isdir(A.film):
        print(f'no such film: {A.film}', file=sys.stderr)
        return 2
    late = 'it took too long, most likely because other Blender work was in the way'
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP, signal.SIGALRM):
        why = late if s == signal.SIGALRM else 'it was stopped'
        signal.signal(s, lambda *_, why=why: sys.exit(f'refused: {why}. The film is as it was; try again'))   # (exit 1, the words on stderr)
    try:
        if A.undo:
            with cast_model.only_cast(A.film):
                print('\n'.join(cast_model.undo(A.film)) or 'nothing to take back')
            return 0
        if not (A.cid and A.source):
            print('cast needs <CID> and --from library:<id>@v<n>', file=sys.stderr)
            return 2
        got_ = cast_model.cast(A.film, A.cid, A.source, A.name, A.files, A.over, A.height_was, A.voice, A.made_in)
    except said.NoModel as e:
        print(e, file=sys.stderr)
        return 2
    except said.ModelError as e:
        if A.json and isinstance(e, cast_model.Ask):
            print(json.dumps(e.asks))
        print(e, file=sys.stderr)
        return 1
    print(json.dumps(got_, ensure_ascii=False) if A.json else
          f'cast: {got_["name"]} ({got_["cid"]}) v{got_["version"]} from {got_["from"]}, tag {", ".join(got_["tags"])}, {n(got_["height"])} m'
          + (', with its default voice' if got_['voice'] else ''))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('check', help='every problem of a model record or cast list, or of a film\'s; or ok')
    p.add_argument('path', nargs='?', help='a model.json, its v<N> folder, a cast.json, or a library model (its folder or id)')
    p.add_argument('--film', help='the film folder: every model and the cast list')
    p = sub.add_parser('credits', help='the credit lines a film\'s pinned models owe')
    p.add_argument('--film', required=True, help='the film folder')
    p.add_argument('--json', action='store_true', help='print the credits as JSON, one per tag and asset')
    p = sub.add_parser('new', help='make a library model, round 1 open')
    p.add_argument('id', help='the library id (lower case, digits and hyphens)')
    p.add_argument('--name', required=True, help='its name, 1 to 40 characters')
    p.add_argument('--type', required=True, choices=('character', 'prop'))
    p.add_argument('--style', required=True, help='a style id, shipped or the library\'s')
    p.add_argument('--asked', required=True, help='the brief, as asked')
    p.add_argument('--start', choices=STARTS, help='how round 1 starts')
    p.add_argument('--by', choices=BY, default='owner', help='who asked (default owner)')
    p = sub.add_parser('next', help='the folder to write into: the open version, never a locked one')
    p.add_argument('ref', help='the library id, or the model\'s folder')
    p.add_argument('--asked', help='open a new round on an approved model, Alma\'s: what changes')
    p = sub.add_parser('hand-in', help='lock the open version and ask for the owner\'s review')
    p.add_argument('ref', help='the library id, or the model\'s folder')
    p.add_argument('--no-sheet', metavar='WHY', help='hand it in without a review sheet, which it can never get after: why')
    p = sub.add_parser('look', help='a handed-in version, for whoever is to judge it: its sum, its pictures, what stands against it')
    p.add_argument('ref', help='the library id, or the model\'s folder')
    p.add_argument('--v', type=int, metavar='N', help='the version (default the newest handed in)')
    p = sub.add_parser('approve', help='the user\'s own assistant approves the newest version for them, while they let it in the app')
    p.add_argument('ref', help='the library id')
    p.add_argument('--v', type=int, required=True, metavar='N', help='the version')
    p.add_argument('--files', required=True, metavar='SUM', help='the sum of the files that were looked at (model.py look)')
    p.add_argument('--looked', required=True, metavar='WHAT', help='what was looked at, in words: the user reads it')
    p.add_argument('--despite', action='append', default=[], metavar='FOUND: WHY', help='a warning or failure by its first words, and why it may stay; once for each')
    p = sub.add_parser('bench', help='the model\'s bench, its working film: made, or returned as it is')
    p.add_argument('ref', help='the library id, or the model\'s folder')
    p.add_argument('--height', type=float, help='metres: the model\'s standing height (a new bench needs it)')
    p = sub.add_parser('base', help='a model file, or a library version\'s original, copied into the bench to start from')
    p.add_argument('ref', help='the library id, or the model\'s folder')
    p.add_argument('--from', dest='source', required=True, metavar='FILE|library:<id>@v<n>', help='the model file (only read), or a handed-in library version')
    p.add_argument('--provenance', help='the file\'s own provenance as JSON, or a file holding it: an asset\'s licence (default: the user\'s own file)')
    p = sub.add_parser('publish', help='a finished bench version copied into the model\'s open version')
    p.add_argument('ref', help='the library id, or the model\'s folder')
    p.add_argument('--bench-version', type=int, required=True, help='the bench\'s C01 version to publish')
    p = sub.add_parser('pick', help='a film model version\'s turntable copied as the character\'s next pick')
    p.add_argument('film', help='the film folder')
    p.add_argument('cid', help='the character id (C01)')
    p.add_argument('n', type=int, help='the version')
    p = sub.add_parser('cast', help='a library character copied into a film, by the app on the owner\'s press (cast_model.py)')
    p.add_argument('film', help='the film folder')
    p.add_argument('cid', nargs='?', help='the character id it becomes in the film (C01)')
    p.add_argument('--from', dest='source', metavar='library:<id>@v<n>', help='the approved version')
    p.add_argument('--name', help='who it is in the film')
    p.add_argument('--files', metavar='SUM', help='the sum of the files that were approved')
    p.add_argument('--over', type=int, metavar='V', help='the version of the character\'s model it takes the place of')
    p.add_argument('--made-in', type=int, metavar='V', help='the version of the film\'s style it was made in, when that one\'s models differ')
    p.add_argument('--height-was', type=float, metavar='M', help='the height previz/film.json has now, when it is another')
    p.add_argument('--voice', metavar='DIR', help='the folder with its default voice, as the app made it')
    p.add_argument('--json', action='store_true', help='print what was done as JSON')
    p.add_argument('--undo', action='store_true', help='only finish or take back casts that were cut off')
    p = sub.add_parser('clips', help='an own rig\'s clip table, printed or edited (until the version is pinned)')
    p.add_argument('film', help='the film folder')
    p.add_argument('cid', help='the character id (C02)')
    p.add_argument('n', type=int, help='the version')
    p.add_argument('--set', action='append', metavar='VERB=ACTION', help='the verb plays this action (made afresh from its import facts)')
    p.add_argument('--drop', action='append', metavar='VERB', help='the verb\'s clip removed (idle stays)')
    p.add_argument('--stride', action='append', metavar='VERB=M', help='the clip\'s metres per cycle at the model\'s height')
    p.add_argument('--loop', action='append', metavar='VERB=yes|no', help='the clip plays as a loop, or as a one-shot')
    A = ap.parse_args()

    if A.command == 'clips':
        sys.exit(_clips(A))
    if A.command == 'cast':
        sys.exit(_cast(A))
    if A.command == 'pick':
        sys.exit(_pick(A.film, A.cid, A.n))
    if A.command in ('new', 'next', 'hand-in', 'look', 'approve', 'bench', 'base', 'publish'):
        sys.exit(_library_command(A))
    if A.command == 'credits':
        sys.exit(_credits(A.film, A.json))
    if (A.path is None) == (A.film is None):
        ap.error('check takes a path or --film, one of them')
    sys.exit(_check_film(A.film) if A.film else _check(A.path))


if __name__ == '__main__':
    main()
