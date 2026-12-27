"""A rigged model version's face (#15): its mouth, which #22 drives from cues, its blink and its eyes. A Blender script,
run through the slot wrapper (from the sandbox through the Mac's runner: python3 scripts/blender-runner/submit.py
blender --script studio/tools/blender/face.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/face.py -- --film <film> --cid C01 [--version N]
        [--route texture|shape_keys|none] [--mouth X,Z] [--mouth-w W] [--eyes XL,ZL,XR,ZR] [--no-blink]
        [--images <folder of name.png>] [--keys <face map id>] [--again]
The order is import, rig, face: path A cuts every mesh in the file (a card would be cut too), and the card rides the
rig's head bone (head_bone(): paths A, B and D's "head"; path C's own, by its bone map, below). It writes in place, as rig.py does: the
version's .blend (the body and the face meshes, the images packed), model.json (face, checks.mouth and proportions.eyes) and check/:
face.json (the facts), face-front.png (the face map with what was found) and mouth-sheet.png. --version: the newest by
default.
The route (route()): --route; else shape_keys when the body carries shape keys (whatever the style says: #1's Q2),
else the style's face.mouth (the film's frozen style, else the model's). texture needs a face surface in front at the
mouth; none writes face {mouth: none, blink: none} and checks.mouth n/a; bone needs a jaw the kit rig does not have:
refused.
The texture route, in this order:
  1. the face map: a GRID x GRID grid of front rays over the head box (the head bone's span, the mesh's width above the
     head base), each hit's base colour (the image at the hit's UV, else the material's colour); face_find.find() finds
     the skin, the eyes and the mouth on it. Not found, the mouth goes at the art set's head ratio, with a WARN;
     --mouth X,Z (head-local metres: x across, z above the head base, as face-front.png's grid prints them) places it;
     face.json says found_by painted, ratio or given. The eyes: the pair face_find found, or --eyes XL,ZL,XR,ZR
     (head-local, each eye's middle; the found boxes' sizes, else EYE_GIVEN of the head's width), found_by painted,
     given or none;
  2. the images (mouths.py): the names from the shapes in effect (shapes_of(): the model's own face.shapes, else the style's), the X
     cue's first; the art set from the style's materials.texture_filter (Closest pixel, Linear smooth), drawn over a
     backing: the skin around the mouth (pixel), or the face map behind the card, the mouth's cells filled with that
     skin (smooth: face_find.patch(), so the feathered edge meets the face; the card is smooth-shaded); --images
     <folder> takes the owner's <name>.png instead (each over the same backing, all one size). Written to
     v<N>/face/<name>.png (--again removes the ones no longer named); the atlas of them (image k in cell k) is packed;
  3. the card, <CID>-mouth: a COLS x ROWS grid of quads built from data (never bpy.ops: #65), centred on the mouth,
     the painted mouth's box x 1.2 (at least the style's face.mouth_width of the head's width, card_width(); --mouth-w W
     metres), as wide as the images are to their height, its top no higher than the eyes and a moulded nose over it
     (face_find.nose()): the card goes down, then gets smaller (under_eyes()), as it does when it would not lie on the face,
     past the chin say, at rest, looking or nodding (settle(), lies()); --mouth and --mouth-w are kept as given. The face behind it is ray-sampled from the front
     SUB x SUB times a quad and lifted LIFT x (height / 1.70) off it; each vertex at the sample under it, moved forward as far as a sample in a quad it touches stands in
     front of the card (hug(): no relief between vertices, a moulded moustache, pokes through): flat on a flat face,
     curved on a round one.
     Vertex group head at 1.0 on every vertex (kit/cast.py swap() binds it and it rides the head), hh_face "mouth",
     hh_mouth 0 (the index into face.images: the image it shows) and hh_images (the names). Its material shows cell
     hh_mouth of the atlas: an Attribute node (Object, hh_mouth) moves the UV, at the style's texture_filter. It casts
     no shadow;
  4. the measures for checks.mouth: the card not over the eyes, and within GAP of the face over its whole grid at rest
     and at a look to the left and a nod (the record's bones, the rig's skinning), plus the painted mouth's relief when it stands proud of
     the face's own shape (face_find.mouth_depth(): a moulded moustache, measured whatever placed the card), no more
     than hug() pushed the card, GAP_MOST at most (gap_limit(); face.json's checks say the allowance used); the
     painted mouth covered (no feature cell of its box hit before the card, or where the card's backing is not
     opaque); every image showing (the sheet's front tiles differ from one another over the card, each made by keying
     hh_mouth to k, as #22 keys it);
  5. the eyes into the record (eyes found or given): proportions.eyes becomes the face's surface at the eyes' middle
     (a front ray; at the eyes themselves when it misses between them) moved INSET x (height / 1.70) into the head
     (eyes_point()), its fit " + eyes face.py v1"; the bones and head_top as they were. face.json gives the point
     before and after, and the surface point (figure_check.py's eyes.to_painted). The version's grey control is stale
     (rig.py's CONTROL_KEYS hold the eyes): the run prints the figure_check.py line that re-makes it;
  6. the lids, <CID>-lids (eyes found or given, the style's face.blink on, no --no-blink; else blink none, and with no
     eyes a WARN): one patch per eye, the eye's box x LID_GROW, built as the card is (hug(): on the face, over its
     relief), each showing its lid (mouths.lid(): the skin around the eye, pixel art's bar or smooth art's arc, the
     smooth backing the face behind it, feathered) from a 2-cell atlas, the face sampled LID_SUB x LID_SUB a quad. Vertex group head at 1.0, hh_face "lids",
     hh_blink 0. Its basis shape is every vertex at the head bone's base (inside the head: nothing covers the eyes)
     and its "closed" shape key the patches, the key's value driven by hh_blink (a driver of the object's own
     property, no Python expression), so #22 keys hh_blink 0 open, 1 closed, and kit/cast.py swap() (which sets each
     mesh's transform) needs no change. Measured as the card is, closed: within the gap limit of the face at rest,
     looking and nodding (the eyes' relief allowed as the mouth's, to LID_GAP_MOST x height / 1.70), every feature cell of each eye covered by its
     opaque backing; open: every vertex at the basis point;
  7. the moods (#158; put_moods(), moods_of()): the mood's two mouths are images of the card, after the cues'. Beside it
     <CID>-smile, a laugh's eyes, built as the lids; <CID>-cover, a patch of plain skin over each old brow, built as a lid with nothing
     drawn (cover_box()); and <CID>-brows, both brows drawn in their old colours, a shape key a pose: 'own', where the old ones were
     and as they were, then happy, sad, angry and laugh (brows.py, the style's face.moods). <CID>-tear-l and -tear-r (put_tears(), tears.py):
     a crying eye's tears, a card down each cheek that shows picture hh_tear, on a shape-key face too. All hidden inside the head at rest, as the
     lids are. Brows that are not found, or a patch that leaves some of them to see: the character keeps its own (face.brows none, a
     WARN, face.json's moods.brows.why), and a mood shows in its mouth and eyes. moods-sheet.png shows each, at rest and open;
  8. sheet(): mouth-sheet.png, a column per image (its letters, "C D -> open"), then the blink (hh_blink keyed to 1)
     when there are lids, front over three-quarter, TILE px each, the model's own materials under import_model.py's
     neutral light (#17 brings the style's look); #37 renders a version's sheet by the same function.
The shape-key route (#89, run_keys()): the body's own keys (an import joins the file's meshes, keys and all, into one;
rig.py keeps them) mapped by a face map, facemaps/<id>.json (load_maps(): oculus, vrchat, vroid, arkit, tried in that
order; match(): the first whose detect keys are all on the mesh, by name after the map's strip, a regex taken off the
mesh's names first (vroid's: Face_Blendshape.Fcl_MTH_A is Fcl_MTH_A), or --keys <id>): face.shapes each cue's key or mix
{key: weight} from the map, a key a mix names that the mesh lacks left out with a WARN (key_face()); the blink the
map's first list of blink keys all there (blink shape_keys, blink_key the list), else blink none with a WARN
(key_blink()). Measured: each cue's mix keyed against the rest (every mapped key 0), the farthest vertex it moves in
the head box below the eyes (moves_m: the mouth's; key_zone()), and the blink keys' alone, in the head box; a key
above 0 in the version is put back to 0, with a WARN (face.json's keys_at); the sheet (key_sheet()) a column per cue, X (the rest) first, labelled with its keys, then
the blink, each tile keyed as #22 keys them. checks.mouth passes when each cue whose mix names keys moves the mouth
MOVED or more and its front tile differs from X's over what the cues move, and the file drives none of those keys itself
(key_drivers()); a WARN names the keys the map's strip makes one (key_clashes()); a clip of the file's own on its shape
keys is off meanwhile, never keyed into, and saved as it was (rigs.silence(), kit/cast.py quiet_keys()); a blink that moves the eyes less, or looks
like the open eyes, is not kept (blink none, face.json's blink.why). No card and no lids: the .blend is saved with
every key at 0 (the mapped ones and the rest), its old face meshes removed (--again).
A path C version (rig.kind external, #106) keeps its own rig: its rest pose, its bones' axes, its weights and its scale are
the author's, so nothing above reads them. external_version() poses the rig in the kit's rest pose (rig.py kit_pose():
check/rig.json's rest_correction, as the scene binds it) and makes a stand_in() of each mesh there: at an identity
transform, in metres, its weights added up on the kit's bones, its shape keys posed with it. Every step above runs on the
stand-ins, as on the kit's own versions, and the .blend is written with the author's objects, actions, constraints and
drivers as they were, the shape keys at 0. The card and the lids are then put on the rig (mount()): carried from the kit's
rest pose into the head bone's own rest, children of the armature with its modifier, the vertex group named by the rig's
head bone. face.json adds head_bone and the card's corners in the record's frame (figure_check.py's face.follows_head). A
path C version has no grey control (its hidden mannequin is it), so no line names one.
checks.mouth: pass when every mouth measure holds, else fail with the reasons; face.json's checks.lids says the same of
the lids. Lids that fail are not kept: the .blend is saved without them, face.blink is none (face.json's blink.why
gives the reasons) and the run's line says fail. The sheet still shows them (its blink tile), to see why.
Refused, one line each, nothing written (refusal(), route()): a prop; a locked library version; an unrigged version
("rig it first"); a rig of your own (#76); a path C version whose check/rig.json has no head bone, or does not pose its rig
in the kit's rest pose, or (texture) whose head bone deforms nothing; a face already set without --again (--again removes
only <CID>-mouth and <CID>-lids and does it again); mouth bone; shape keys that no face map matches (the line names what
the nearest misses: give --keys or --route texture), --keys whose map's detect keys are not there, --keys with
--route texture or none, the shape-key route with no shape keys, or with --mouth, --mouth-w, --eyes or --images;
nothing above the head base; no face surface in front at the mouth or the eyes given; an image name the art set cannot
draw and no --images PNG gives (the line names them).
Prints the facts, the grey control's line when the eyes moved, then FACE <CID> v<N> ok <route>; blink <mode> (exit 0),
FACE <CID> v<N> ok shape_keys <map>; blink <mode>, FACE <CID> v<N> fail <why>; blink <mode> (exit 0: written, with checks.mouth fail when the mouth's measures fail),
FACE <CID> refused: <why> (exit 1), or no such film, model or version (exit 2).
The rules (head_bone(), refusal(), route(), the face maps, the record, the eyes' point, blink_of(), key_blink(),
eyes_of()) are plain Python,
tested by tools/blender/test_face.py with face_find.py and mouths.py."""
import json, math, os, re, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(TOOLS, 'previz'))
import numpy as np
try:
    import bpy
except ImportError:
    bpy = None                  # outside Blender: the rules only (test_face.py)
import bonemap, brows as strips, face_find, mouths, model as models, tears
from kit import cast as kcast, faces as kfaces

GRID = 160                      # the face map's rays across and down
COLS, ROWS = 12, 6              # the card's quads
SUB = 4                         # the face behind the card sampled this many times a quad, across and down
LID_SUB = 8                     # and behind a lid (a moulded eye's edge is sharp)
GROW = 1.2                      # the card: the painted mouth's box x this, and at least the style's face.mouth_width of the head's width
LEAST_W = models.styles.DEFAULTS['face']['mouth_width']   # a wider style's card that would not lie on the face (the chin) goes down to this
LIFT = 0.0015                   # m off the face, at 1.70 m tall (scaled by the height)
GAP = 0.003                     # the card within this (m) of the face at rest, looking left and nodding,
GAP_MOST = 0.006                # plus the painted mouth's relief when it stands proud of the skin, to this at most
LID_GAP_MOST = 0.015            # the closed lids: plus the painted eyes' relief (a moulded eye), to this at most at
                                # 1.70 m tall (scaled by the height; GAP and GAP_MOST are not: #87's cards hold them)
LID_AT = 0.005                  # figure_check.py: a closed lid's middle within this (m) of its painted eye, posed
OPAQUE = 0.99                   # the backing's alpha that covers
TILE = 384                      # the sheet's tiles, px
DIFFER = 0.08                   # two tiles differ at a pixel by this much (a channel, 0..1)
DISTINCT = 0.005                # and at this share of the card's pixels, or more
PER_ROW = 5                     # the sheet's images a row
LID_GROW = 1.25                 # a lid: the eye's box x this
LID_WIDE = 0.9                  # and at least this share of the eye's height wide, or a slit's shut eye is a sliver (lid_box())
COVER = {'smooth': (1.38, 1.85), 'pixel': (1.14, 1.55)}   # the patch over an old brow: its box x this, across and up; inside the round smooth art fades at
COVER_H = 0.6                   # smooth: and at least this share of the brow's length high (a thin brow stands out like a shelf)
BROW_LIFT = 1.6                 # the drawn brows this many of the card's lifts off what they lie on
EYE_GIVEN = 0.15                # --eyes with none found: each eye's box this share of the head's width, square
INSET = 0.005                   # m: proportions.eyes this far into the head behind the face, at 1.70 m tall
FIT_EYES = ' + eyes face.py v1' # proportions.fit gets this when the eyes are rewritten
POSES = (('rest', {}), ('look', {'neck': (0, 24), 'head': (0, 36)}), ('nod', {'neck': (12, 0), 'head': (18, 0)}))
TEARS = ('tear-l', 'tear-r')     # what a crying eye weeps, a mesh each (tears.py)
TEAR_GRID = (8, 20)             # its quads, across and down
TEAR_CLOSE = 0.7                # where the face turns away, no more than its lift / this out: seen from the side it would stand off the cheek
TEAR_LIFT = 2.2                 # over the lids and the mouth's card: this many of its lifts off the face
TEAR_DOWN = 0.14                # down the cheek to this share of the height the eye's lower lid has over the head's base
TEAR_WIDE = 0.12                # a small eye's tears are this share of the head's width wide
TEAR_DOT = 0.08                 # an eye narrower than this share of the head is a dot: its drops are about as big as it is
TEAR_PEN = 0.2                  # a style drawn by hand: the drops' line is this share of the outline's
TEAR_STEEP = 0.35               # where the face turns away more (its normal's share to the front), the way ends
TEAR_FALL = 0.75                # a drop's way falls back no more than this for each metre it goes down: off a cheek that turns under it hangs
TEAR_STILL = (58, 51)           # the pictures a sheet shows, the left eye's and the right one's
OBJECTS = ('{cid}-mouth', '{cid}-lids', '{cid}-smile', '{cid}-cover', '{cid}-brows', '{cid}-tear-l', '{cid}-tear-r')   # the face meshes this writes (never *-face*: the no-mannequin check, #17)
FWD = (0.0, 1.0, 0.0)           # the rays go from the front (-y) to the back
MAPS = os.path.join(HERE, 'facemaps')   # the shape-key route's face maps (#89)
MAP_ORDER = ('oculus', 'vrchat', 'vroid', 'arkit')   # tried in this order
MOOD_ORDER = ('vroid', 'arkit')         # facemaps/moods/: the expressions a shape-key face's moods are mixed from (#158)
MOVED = 0.001                   # the shape-key route: a cue's mix moves the mouth (a blink the eyes) this far (m), or more
KEY_ORDER = 'XABCDEFGH'         # its sheet's columns: the rest first, as a texture mouth's image 0
LABEL_CHARS = 24                # a label longer than this is drawn smaller, to fit its tile


# ---------------------------------------------------------------- the rules (plain Python)
def head_bone(rec, folder=None):
    """(the bone the face rides, None) or (None, why): paths A, B and D's head; path C's the rig's own bone its bone map
    drives for the kit's head, as rig.py --path C resolved it into the version's check/rig.json and the scene turns it
    (kit/cast.py rest_correction()); a rig of your own (#76) adds its case here"""
    kind = (rec.get('rig') or {}).get('kind')
    if kind in ('rigid_parts', 'auto_weights'):
        return 'head', None
    if kind == 'external':
        try:
            return kcast.rest_correction(rec['id'], {'cid': rec['id'], 'version': rec['version'], 'dir': folder or ''})['head']['bone'], None
        except kcast.CastError as e:
            return None, str(e)
    return None, f'a rig of your own ({kind}) names its head bone with #76; not yet here'


def locked(folder, n):
    """Why the version may not change, or None: a library version handed in (model.py: its meta.json's rounds lock
    it), or a meta.json that cannot be read. A film's versions never are (they have no meta.json; face.py reaches
    versions through --film only, so this guards a library model's folder handed in some other way)"""
    meta = os.path.join(os.path.dirname(folder), models.META_FILE)
    if not os.path.isfile(meta):
        return None
    try:
        with open(meta, encoding='utf-8') as fh:
            state = models.model_state(json.load(fh), models.versions(os.path.dirname(folder)))
    except (OSError, ValueError, KeyError, TypeError, IndexError) as e:
        return f'the model\'s {models.META_FILE} cannot be read ({type(e).__name__}: {e}); check it with model.py check'
    if n <= state['lockedThrough']:
        return f'v{n} is handed in and locked: every change goes into a new version (model.py next)'
    return None


def refusal(rec, n, folder, again=False):
    """Why this version cannot get a face, or None"""
    if rec.get('kind') == 'prop':
        return 'a prop has no face'
    why = locked(folder, n)
    if why:
        return why
    if rec.get('rig') is None:
        return f'v{n} is not rigged: rig it first (tools/blender/rig.py); the card rides the rig\'s head bone'
    why = head_bone(rec, folder)[1]
    if why:
        return why
    if rec.get('face') is not None and not again:
        return f'v{n} has its face already (mouth {rec["face"].get("mouth")}): give --again to do it again'
    return None


def route(style, given=None, keys=(), maps=None, forced=None):
    """(the route, its face map or None, None) or (None, None, why): --route; else shape_keys when the body carries
    shape keys (--keys, or a face map they match, whatever the style says: #1's Q2), else the style's face.mouth"""
    if forced and given in ('texture', 'none'):
        return None, None, f'--keys is the shape-key route\'s, not --route {given}\'s'
    r = given or ('shape_keys' if keys or forced else style['face']['mouth'])
    if r == 'bone':
        return None, None, 'mouth bone needs a jaw bone, and the kit rig has none: give --route texture or shape_keys'
    if r == 'shape_keys':
        if not keys:
            return None, None, ('the model has no shape keys for the shape-key route' + (' (the style\'s face.mouth)' if not given else '')
                                + ': give --route texture')
        m, why = match(keys, maps, forced)
        return (r, m, None) if m else (None, None, why)
    return r, None, None


def load_maps(ids=MAP_ORDER):
    """facemaps/<id>.json for each id, in that order, checked: {id: map}; ValueError naming what is wrong"""
    out = {}
    for i in ids:
        try:
            with open(os.path.join(MAPS, f'{i}.json'), encoding='utf-8') as fh:
                m = json.load(fh)
        except (OSError, ValueError) as e:
            raise ValueError(f'no face map {i} ({e})')
        shapes, blink = m.get('shapes') or {}, m.get('blink') or []
        probs = ([] if m.get('id') == i else [f'its id is not {i}']) + ([] if m.get('detect') else ['no detect keys'])
        probs += [] if sorted(shapes) == sorted(mouths.LETTERS) else [f'shapes has not exactly the cues {" ".join(mouths.LETTERS)}']
        probs += [f'shapes.{c}: a key name or a mix {{key: weight 0 to 1}}' for c, v in shapes.items()
                  if not (isinstance(v, str) or isinstance(v, dict) and all(isinstance(w, (int, float)) and 0 <= w <= 1 for w in v.values()))]
        probs += [] if all(isinstance(b, list) and b for b in blink) else ['blink: a list of lists of key names']
        try:
            re.compile(m.get('strip', ''))
        except (re.error, TypeError) as e:
            probs.append(f'strip: not a regex ({e})')
        if probs:
            raise ValueError(f'facemaps/{i}.json: ' + '; '.join(probs))
        out[i] = m
    return out


def lacking(m, keys):
    """The detect keys of face map m the mesh's keys lack, by the map's names (bonemap.aliases(): its strip taken off the
    mesh's)"""
    on = bonemap.aliases(m, keys)
    return [k for k in m['detect'] if k not in on]


def match(keys, maps, forced=None):
    """(the face map for these shape keys, None) or (None, why): --keys' map (its detect keys there), else the first of
    maps whose detect keys are all there; none, the nearest (the most of its detect keys there) named with what it misses"""
    if forced:
        if forced not in maps:
            return None, f'--keys: no face map {forced} (tools/blender/facemaps/ has {", ".join(maps)})'
        miss = lacking(maps[forced], keys)
        return (None, f'the {forced} face map needs {", ".join(miss)}: not on the mesh') if miss else (maps[forced], None)
    m = next((m for m in maps.values() if not lacking(m, keys)), None)
    if m:
        return m, None
    near = max(maps.values(), key=lambda m: len(m['detect']) - len(lacking(m, keys)))
    return None, (f'shape keys present but no face map matches: the nearest, {near["id"]}, misses '
                  f'{", ".join(lacking(near, keys))} (tools/blender/facemaps/); give --keys <id> or --route texture')


def mix_of(v):
    """A face.shapes value of the shape-key route as a mix: a key name is {name: 1}"""
    return {v: 1.0} if isinstance(v, str) else dict(v)


def key_face(m, keys):
    """(face.shapes from face map m, by the mesh's own key names (the map's strip taken off them to find each), the keys
    its mixes name that the mesh lacks (dropped: a key name lacking is the rest, {}), the blink's keys (the first of the
    map's lists all there) or None)"""
    on = bonemap.aliases(m, keys)
    shapes = {c: on.get(v, {}) if isinstance(v, str) else {on[k]: w for k, w in v.items() if k in on}
              for c, v in ((c, m['shapes'][c]) for c in mouths.LETTERS)}
    lost = sorted({k for v in m['shapes'].values() for k in mix_of(v)} - set(on))
    return shapes, lost, next(([on[k] for k in b] for b in m['blink'] if all(k in on for k in b)), None)


def load_moods(ids=MOOD_ORDER):
    """facemaps/moods/<id>.json for each id, in that order, checked: {id: mood map}; ValueError naming what is wrong"""
    out = {}
    for i in ids:
        try:
            with open(os.path.join(MAPS, 'moods', f'{i}.json'), encoding='utf-8') as fh:
                m = json.load(fh)
        except (OSError, ValueError) as e:
            raise ValueError(f'no mood map {i} ({e})')
        probs = ([] if m.get('id') == i else [f'its id is not {i}']) + ([] if m.get('detect') else ['no detect keys'])
        probs += [f'moods.{k}: not a mood' for k in m['moods'] if k not in models.styles.MOODS]
        probs += [f'moods.{k}.{p}: a mix {{key: weight 0 to 1}}' for k, v in m['moods'].items() for p in kfaces.PARTS
                  if not (isinstance(v.get(p), dict) and all(0 <= w <= 1 for w in v[p].values()))]
        if probs:
            raise ValueError(f'facemaps/moods/{i}.json: ' + '; '.join(probs))
        out[i] = m
    return out


def key_moods(keys, maps):
    """(face.moods of a shape-key face with these keys, by what, [what the owner is to know]): from the first mood map whose detect keys
    are all there, and mood by mood in place of it the model's own, named mood_<mood>_<part> (OWN_MOOD; mouth: over the letters and
    in a pause, rest: a pause's instead of it, eyes, brows). A mood with no key is left out. Said: an own name that isn't one, a
    map that nearly fits (half of its detect keys or more) when a mood is missing, and the keys its mixes name that the mesh lacks"""
    plain = lambda k: re.sub(r'^.*\.(?=mood_)', '', k)               # (Face.mood_happy_mouth, a mesh's name before it)
    mine = {**{plain(k): k for k in reversed(list(keys))}, **{k: k for k in keys if k in OWN_MOOD}}
    own = lambda mood, part: {mine[f'mood_{mood}_{part}']: 1.0} if f'mood_{mood}_{part}' in mine else {}
    named = {mood: {'brows': own(mood, 'brows'), 'lids': own(mood, 'eyes'), 'mouth': own(mood, 'rest') or own(mood, 'mouth'), 'talk': own(mood, 'mouth'),
                    'eyes': 'up' if mood == 'laugh' and own(mood, 'eyes') else 'open'} for mood in models.styles.MOODS}
    named = {mood: m for mood, m in named.items() if any(m[p] for p in kfaces.PARTS)}
    odd = sorted(k for k in keys if re.match(r'(.*\.)?mood[\W_]', k, re.I) and plain(k) not in OWN_MOOD)
    said = [f'its own mood keys {", ".join(odd)} are not understood: a name is mood_<mood>_<part>, the mood one of {", ".join(models.styles.MOODS)}, '
            f'the part one of {", ".join(MOOD_PARTS)}'] if odd else []
    m, out = next((m for m in maps.values() if not lacking(m, keys)), None), {}
    if m:
        on = bonemap.aliases(m, keys)
        for mood, v in m['moods'].items():
            got = {p: {on[k]: float(w) for k, w in v[p].items() if k in on} for p in kfaces.PARTS}
            if any(got.values()):
                out[mood] = dict(got, eyes='up' if v.get('eyes') == 'up' and got['lids'] else 'open')
        lost = sorted({k for mood, v in m['moods'].items() if mood not in named for p in kfaces.PARTS for k in v[p]} - set(on))
        said += [f'its moods go without {", ".join(lost)}, which the {m["id"]} mood map names and the mesh lacks'] if lost else []
    else:
        near = max(maps.values(), key=lambda m: len(m['detect']) - len(unlike(m, keys)))
        if 2 * len(unlike(near, keys)) <= len(near['detect']) and set(named) != set(models.styles.MOODS):
            said.append(f'the {near["id"]} mood map nearly fits, but lacks {", ".join(lacking(near, keys))} by that name' + (', so only its own moods are there' if named else ''))
    by = ' + '.join(([m['id']] if set(out) - set(named) else []) + (['own'] if named else [])) or None
    return {mood: named.get(mood) or out[mood] for mood in models.styles.MOODS if mood in named or mood in out}, by, said


MOOD_PARTS = ('mouth', 'rest', 'eyes', 'brows')
OWN_MOOD = {f'mood_{mood}_{part}' for mood in models.styles.MOODS for part in MOOD_PARTS}


def unlike(m, keys):
    """The detect keys of mood map m the mesh has under no name like them: capitals, signs and Left for L aside (mouthSmile_L)"""
    loose = lambda k: re.sub('left$', 'l', re.sub('right$', 'r', re.sub(r'[\W_]', '', k).lower()))
    have = {loose(k) for k in bonemap.aliases(m, keys)}
    return [k for k in m['detect'] if loose(k) not in have]


def mood_faults(moods, far, driven):
    """{mood: why it is left out, or None}: far, how far each moves the face (m); driven, the keys the file drives itself"""
    named = lambda m: {k for p in kfaces.PARTS for k in m[p]}
    return {mood: 'the file drives its keys itself' if named(m) & set(driven) else f'its keys move the face less than {MOVED * 1000:g} mm' if d < MOVED else None
            for (mood, m), d in zip(moods.items(), far)}


def key_clashes(m, keys):
    """A line for each of the mesh's keys that face map m's strip makes one with another (bonemap.clashes()), of those the
    map names: the one used is the one named so exactly, else the first on the mesh"""
    named = set(m['detect']) | {k for v in m['shapes'].values() for k in mix_of(v)} | {k for b in m['blink'] for k in b}
    return [f'the shape keys {", ".join(ns)} are all {a} to the {m["id"]} face map: {ns[0]} is used'
            for a, ns in bonemap.clashes(m, keys).items() if a in named]


def driven_reason(what, driven):
    """Why keys the file drives itself cannot be a face's (a list of one line, [] without any): a driver sets its key
    whatever is keyed on it"""
    return [f'{what} {", ".join(driven)}: driven by the file itself, so keying them does nothing (remove the drivers in the '
            'file and import again)'] if driven else []


def keys_named(face):
    """Every shape key a shape-key face names (its shapes', its blink_key's and its moods'), sorted"""
    b = face.get('blink_key') or []
    return sorted({k for v in (face.get('shapes') or {}).values() for k in mix_of(v)} | set([b] if isinstance(b, str) else b)
                  | {k for m in (face.get('moods') or {}).values() for p in kfaces.PARTS for k in m[p]})


def key_label(v):
    """A shape-key cue's words on the sheet: its key, or its mix (key weight + ...), or rest"""
    mix = mix_of(v)
    return ' + '.join(k if w == 1 else f'{k} {w:g}' for k, w in mix.items()) or 'rest'


def shapes_of(rec, style, pictures=()):
    """(the shapes in effect, a line to WARN of or None): the model's own texture face.shapes, else the style's. Those that an
    earlier version of its style than the one in hand gave it make way for the style's, so --again brings a newer map; not when
    pictures, the names in --images, has one for each of the old map's and not for each of the new one's (the owner's own set)"""
    face, new = rec.get('face') or {}, dict(style['face'].get('shapes') or models.styles.DEFAULT_SHAPES[style['face']['lipsync']])      # (a style whose mouth is no texture names none)
    own = dict(face['shapes']) if face.get('mouth') == 'texture' and face.get('shapes') else new
    if own == new:
        return new, None
    before = models.styles.shapes_before(style) if rec['style']['id'] == style['id'] else []
    if before is None:
        return own, (f'the model keeps its mouth shapes, which are not those of {style["id"]} v{style["version"]}: the style has no models.json, so '
                     'they may be an earlier version\'s or the model\'s own')
    whole = lambda shapes: set(shapes.values()) <= set(pictures)
    return (own if own not in before or whole(own) and not whole(new) else new), None


def art_of(style):
    return mouths.ART[style['materials']['texture_filter']]


def ink_of(style, skin):
    """The smooth art's line: the style's outline colour when the outline is on, else the skin x mouths.DARK"""
    o = style['materials']['outline']
    return list(o['color']) if o['on'] else [c * mouths.DARK for c in skin[:3]]


def images_refusal(names, art, own):
    """Why the images cannot be made (names the art set cannot draw, no --images PNG), or None"""
    miss = mouths.missing(names, art, own)
    if miss:
        return (f'the {art} art has no image named {", ".join(miss)}: give --images <folder> with '
                + ', '.join(f'{m}.png' for m in miss))
    return None


def face_record(rt, shapes=None, names=None, blink='none', preset=None, blink_key=None, moods=None, brows='none'):
    """model.json's face for the route: texture's shapes, images and blink (texture with lids, else none); shape_keys'
    face map, shapes, blink (shape_keys with its keys, else none) and moods; or none's"""
    if rt == 'none':
        return {'mouth': 'none', 'blink': 'none'}
    if rt == 'shape_keys':
        f = {'mouth': 'shape_keys', 'preset': preset, 'shapes': {c: shapes[c] for c in mouths.LETTERS}, 'blink': blink}
        return {**f, **({'blink_key': list(blink_key)} if blink == 'shape_keys' else {}), **({'moods': moods} if moods else {})}
    return {'mouth': 'texture', 'shapes': {c: shapes[c] for c in mouths.LETTERS}, 'images': list(names), 'blink': blink,
            **({'moods': moods, 'brows': brows} if moods else {})}


def moods_of(style, art, shapes, own=(), lids=True):
    """face.moods for a texture face: each mood of style.py's that the art set (or a picture of the owner's) has both mouths for, with
    those, its eyes, which only a face with lids can shut, and what it shows for each letter as it talks (shapes: the face's own; mouths.said())"""
    out = {}
    for mood in models.styles.MOODS:
        pair = (mood, mood + '-open')
        if not mouths.missing(pair, art, own):
            out[mood] = {'mouth': pair[0], 'open': pair[1], 'eyes': style['face']['moods'][mood]['eyes'] if lids else 'open',
                         'shapes': {c: mouths.said(art, mood, n) for c, n in shapes.items() if c != 'X'}}
    return out


def mood_images(shapes, art, moods=models.styles.MOODS):
    """The images the moods add to those of shapes, each once: every mood's two, then those they talk with"""
    said = [m + o for m in moods for o in ('', '-open')] + [mouths.said(art, m, n) for m in moods for c, n in shapes.items() if c != 'X']
    return [n for n in dict.fromkeys(said) if n not in shapes.values()]


def lid_box(e):
    """The box a lid is made for, an eye's: a tall narrow eye's widened to LID_WIDE of its height, as far as the centre line; eye: the
    share of its width that is the eye's"""
    w = max(e['w'], min(LID_WIDE * e['h'], 1.9 * abs(e['x']) / LID_GROW))
    return dict(e, w=w, x0=e['x'] - w / 2, x1=e['x'] + w / 2, eye=e['w'] / w)


def unlike_cover(art, g, left, misses):
    """Why the patch over the old brows (cover_box()) will not do, or None. (Smooth art: the look sinks a moulded brow and lays the
    patch on the skin anew, so how far it stands off here is not how it will)"""
    if art == 'pixel' and too_far(g):
        return f'the patch over them is {max(g[p] for p, _ in POSES) * 1000:.1f} mm from the face (limit {g["limit"] * 1000:.1f} mm)'
    return f'{left} cells of them show past the patch' if left else f'{misses} of the patch\'s vertices have no face behind them' if misses else None


def with_tears(moods, weep):
    """moods, those that cry marked as a face has tears for them (weep: put_tears()'s meshes)"""
    return {mood: dict(m, tears=True) if weep and mood == 'cry' else m for mood, m in moods.items()}


def no_tears(moods, how):
    """what the owner is told when a face that can cry has no tears (how: put_tears()'s info)"""
    return [f'it cries without tears: {how["why"]}'] if 'cry' in moods and how['mode'] == 'none' else []


def moods_warnings(moods, own, kept, lids):
    """What the owner is told of a face's moods: the pictures of the mouth that are the style's beside the owner's (own: theirs, by name),
    and why the old brows stay (kept)"""
    needs = dict.fromkeys(n for m in moods.values() for n in (m['mouth'], m['open'], *m['shapes'].values()) if n.split('-')[0] in moods)
    lacks = [n for n in needs if n not in own] if own else []
    return ([f'the moods\' mouths are the style\'s beside the owner\'s pictures: --images has no {", ".join(n + ".png" for n in lacks)}'] if lacks else []) + (
        [f'the character keeps its own eyebrows, and a mood shows in its mouth {"and eyes " if lids else ""}only: {kept}'] if kept else [])


def cover_box(b, art):
    """The patch over old brow b, as a box build_lids() makes a patch of (x LID_GROW)"""
    w, h = b['w'] * COVER[art][0], b['h'] * COVER[art][1]
    if art == 'smooth':
        h = max(h, COVER_H * b['w'])
    return dict(b, w=w / LID_GROW, h=h / LID_GROW)


def blink_off(style, no_blink):
    """Why the blink is off whatever the face has (--no-blink, the style's face.blink false), or None"""
    if no_blink:
        return 'off: --no-blink'
    if not style['face'].get('blink', True):
        return f'off: the style {style["id"]} has face.blink false'
    return None


def blink_of(style, no_blink, eyes):
    """(the blink mode, why it is none or None, a WARN or None): texture when there are eyes (found or given), the
    style's face.blink is on and --no-blink is not given; no eyes is #15's Q4, blink off with a WARN"""
    off = blink_off(style, no_blink)
    if off:
        return 'none', off, None
    if not eyes:
        why = 'no painted eyes found: blink none (give --eyes XL,ZL,XR,ZR from face-front.png to have lids)'
        return 'none', why, why
    return 'texture', None, None


def key_blink(style, no_blink, blink, m):
    """blink_of() for the shape-key route: shape_keys when face map m's blink keys are on the mesh (blink), else none
    with a WARN naming the keys looked for"""
    off = blink_off(style, no_blink)
    if off:
        return 'none', off, None
    if not blink:
        why = f'no blink keys on the mesh ({" or ".join(" + ".join(b) for b in m["blink"])}, the {m["id"]} face map\'s): blink none'
        return 'none', why, why
    return 'shape_keys', None, None


def eyes_point(x, surface_y, z, height):
    """proportions.eyes from the face's surface at the eyes' middle (x, z world, surface_y the front ray's hit): INSET x
    (height / 1.70) into the head (+y, the rays' way)"""
    return [round(x, 5), round(surface_y + INSET * height / 1.70, 5), round(z, 5)]


def with_eyes(proportions, point):
    """The proportions with their eyes at point, fit marked FIT_EYES once; the bones and head_top as they were"""
    fit = proportions.get('fit', '')
    return dict(proportions, eyes=point, fit=fit if fit.endswith(FIT_EYES) else fit + FIT_EYES)


def set_eyes(eyes, by, rule, S, head, height, rec, old, info, folder, film, ext):
    """The eyes' point (proportions.eyes) from their boxes (head-local: x, z): the face's surface between them, a little way in; how it
    was found goes into info['eyes']. Returns the proportions with it"""
    ex, ez = sum(e['x'] for e in eyes) / 2, head['base'] + sum(e['z'] for e in eyes) / 2
    hits = [S['bvh'].ray_cast(Vector((x, head['y0'], z)), Vector(FWD))[0]
            for x, z in [(ex, ez)] + [(e['x'], head['base'] + e['z']) for e in eyes]]
    ys = [hits[0].y] if hits[0] is not None else [p.y for p in hits[1:] if p is not None]
    if not ys:
        raise Refused(f'no face surface in front at the eyes (x {ex:.3f}, z {ez - head["base"]:.3f} above the head base): give --eyes XL,ZL,XR,ZR')
    sy = float(np.mean(ys))
    point = eyes_point(ex, sy, ez, height)
    info['eyes'] = {'found_by': by, 'rule': rule, 'boxes': eyes,
                    'mid': [round(ex, 5), round(ez - head['base'], 5)],
                    'surface': [round(ex, 5), round(sy, 5), round(ez, 5)], 'surface_by': 'middle' if hits[0] is not None else 'eyes',
                    'points': [[round(e['x'], 5), round(p.y if p is not None else sy, 5), round(head['base'] + e['z'], 5)]
                               for e, p in zip(eyes, hits[1:])],
                    'inset_m': round(INSET * height / 1.70, 5), 'before': first_eyes(rec, old), 'was': rec['proportions']['eyes'],
                    'after': point, 'moved': point != list(rec['proportions']['eyes']),
                    'control': None if ext else control_line(film, info['folder'], height, os.path.isfile(os.path.join(folder, 'check', 'extents.json')))}
    return with_eyes(rec['proportions'], point)


def blink_boxes(points, moves, base):
    """The eyes of a face that blinks with its own keys: where the blink moves it most, a box on each side of its middle (head-local, the
    figure's left first); None when it moves one side only. points (n, 3), world, halfway between open and shut; moves: how far each goes. The height
    is the points' own, each by the square of its way: the brows and cheeks that go along a little don't pull the eyes to them"""
    far = moves >= 0.3 * moves.max() if len(moves) and moves.max() > 0 else np.zeros(len(points), bool); out = []
    for side in (1, -1):
        on = far & (points[:, 0] * side > 0); p = points[on]
        if not len(p):
            return None
        lo, hi = p.min(0), p.max(0)
        out.append({'x': round(float(lo[0] + hi[0]) / 2, 5), 'z': round(float(np.average(p[:, 2], weights=moves[on] ** 2)) - base, 5), 'w': round(float(hi[0] - lo[0]), 5), 'h': round(float(hi[2] - lo[2]), 5)})
    return out


def first_eyes(rec, old):
    """The eyes before face.py first moved them: the old face.json's eyes.before when the record's fit says face.py
    wrote them (--again), else the record's own"""
    if rec['proportions'].get('fit', '').endswith(FIT_EYES) and (old.get('eyes') or {}).get('before'):
        return old['eyes']['before']
    return rec['proportions']['eyes']


def old_info(folder):
    """The version's check/face.json, {} when there is none or it cannot be read"""
    try:
        with open(os.path.join(folder, 'check', 'face.json'), encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def eyes_of(folder):
    """A version's measured eyes for figure_check.py, from its check/face.json: {found_by, surface (the face's point at
    the eyes' middle, metres in the record's frame), after (proportions.eyes)} when they were found, given or read off its own blink, else
    None"""
    eyes = old_info(folder).get('eyes') or {}
    return eyes if eyes.get('found_by') in ('painted', 'given', 'blink') and eyes.get('surface') else None


def lid_off(d, proud):
    """How far a closed lid's middle is from its painted eye, for LID_AT: d the way from the eye to it (metres, the head at rest:
    -y is out of the face), without what it may stand out over an eye proud of its skin (face.json's gap_m.relief_allowance)"""
    return math.hypot(d[0], d[2], max(0.0, abs(d[1]) - (proud if d[1] < 0 else 0.0)))


def card_width(share, head_w, ratio, painted=None, eyes=None):
    """(the card's width, what set it): the painted mouth's box x GROW, and at least share (the style's face.mouth_width) of
    the head's width, but no wider for that than the eyes with what is between them: a hat, big ears or hair make the head
    box wide, not the face. ratio: a card's width to its height"""
    least = min([share * head_w] + ([max(e['x1'] for e in eyes) - min(e['x0'] for e in eyes)] if eyes else []))
    needs = GROW * max(painted['w'], painted['h'] * ratio) if painted else 0.0
    return (needs, 'painted') if needs > least else (least, 'style')


def widths(share):
    """The shares of the head's width to try the card at, the style's first, then smaller down to LEAST_W"""
    return [share] + ([round(share + (LEAST_W - share) * k / 3, 4) for k in (1, 2, 3)] if share > LEAST_W else [])


def under_eyes(at, w, ratio, eyes, painted=None, move=True, shrink=True):
    """(x, z, w): the card at at (x, z, its middle), w wide, not over the eyes (boxes, a moulded nose's among them): its top
    no higher than the eyes above it. It goes down first (move), as far as its opaque part still covers the painted mouth;
    then it gets smaller (shrink), under the eyes or between them, whichever is wider, never too small for that mouth. One
    that fits, or whose middle is not under the eyes, is left as it is"""
    (x, z), solid = at, 1 - mouths.FEATHER
    over = [e for e in eyes or () if e['x0'] < x + w / 2 and e['x1'] > x - w / 2]
    top = min((e['z0'] for e in over), default=None)
    if top is None or z + w / ratio / 2 <= top or z >= top:
        return x, z, w
    down = lambda w: max(top - w / ratio / 2, painted['z1'] - solid * w / ratio / 2 if painted else -math.inf) if move else z
    if not shrink or down(w) + w / ratio / 2 <= top + 1e-9:
        return x, down(w), w
    needs = GROW * max(painted['w'], painted['h'] * ratio) if painted else 0.0
    under = 2 * ratio * ((top - painted['z1']) / (1 - solid) if move and painted else top - z)
    between = 2 * min(e['x0'] - x if e['x'] > x else x - e['x1'] for e in over)          # below 0 over a nose
    if between > under:
        return x, z, min(w, max(between, needs))
    w = min(w, max(under, needs))
    return x, down(w), w


def places(style, at, head_w, ratio, eyes=None, nose=None, painted=None, given=False, given_w=None):
    """([(x, z, w), ...], what set the width): where to try the card, the widest first. at: the mouth's middle; given: by hand,
    so it stays there, whatever nose is over it; given_w: the width by hand, the only one tried"""
    share = style['face']['mouth_width']
    w, by = (given_w, 'given') if given_w else card_width(share, head_w, ratio, painted, eyes)
    tried = [card_width(s, head_w, ratio, painted, eyes)[0] for s in widths(share)] if by == 'style' else [w]
    over = (eyes or []) + ([nose] if nose and not given else [])
    return [under_eyes(at, t, ratio, over, painted, move=not given, shrink=not given_w) for t in tried], by


def settle(spots, holds):
    """The first of the places where the card holds (holds(spot): the check's own measure of it), else the first: as wide as
    asked, and the check says why. A single place is not measured here"""
    spots = list(dict.fromkeys(spots))
    return next((s for s in spots if len(spots) == 1 or holds(s)), spots[0])


def over_eyes(x, z, w, h, eyes):
    """How far (m) a card of w x h at (x, z) reaches up over the eyes, 0.0 when it does not"""
    return max([0.0] + [round(z + h / 2 - e['z0'], 5) for e in eyes or () if e['x0'] < x + w / 2 - 1e-6 and e['x1'] > x - w / 2 + 1e-6 and e['z1'] > z - h / 2])


def held_eyes(x, z, w, h, eyes):
    """over_eyes() of the eyes whose size is known: those found, and those given by hand where one was found (given_eyes()). None
    when it is clear of them and there is an eye of a guessed size, which nothing can be held against"""
    known = [e for e in eyes or () if e.get('measured', True)]
    return over_eyes(x, z, w, h, known) or (0.0 if len(known) == len(eyes or ()) else None)


def corner_ids(count):
    """A face mesh's four corners, of its count vertices (the lids': the first eye's first two, the last eye's last)"""
    return [0, COLS, count - 1, count - 1 - COLS]


def measured_at(folder):
    """Where a path C version's face meshes were measured on its face, for figure_check.py's face.follows_head: {hh_face:
    its four corners (corner_ids()), metres in the record's frame}, from its check/face.json: the card's corners, and the
    open lids' hidden_at (every vertex at one point)"""
    info = old_info(folder)
    lids = (info.get('blink') or {}).get('lids') or {}
    hid = lids.get('hidden_at') or (info.get('moods') or {}).get('hidden_at')
    return {'mouth': (info.get('card') or {}).get('corners'), **dict.fromkeys(('lids', 'smile', 'cover', 'brows', *TEARS), [hid] * 4 if hid else None)}


def control_line(film, folder, height, extents):
    """The figure_check.py line that re-makes the version's grey control (its proportions.eyes moved)"""
    v = os.path.join(film, folder)
    return ('python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/figure_check.py -- '
            f'--film {film} --proportions {os.path.join(v, "model.json")} --height {height:g}'
            + (f' --extents {os.path.join(v, "check", "extents.json")}' if extents else ''))


def gap_limit(mouth_depth, pushed=None, most=GAP_MOST):
    """(the gap limit, the relief allowance), m: GAP, plus how far a painted mouth (or eye) stands in front of the
    face's own shape (a moulded moustache: the card has to stand that far off the skin beside it), no more than the card
    was pushed forward to clear it (pushed), most at most (GAP_MOST; the lids' LID_GAP_MOST x height / 1.70)"""
    allow = min(max(0.0, -(mouth_depth or 0.0)), max(0.0, pushed or 0.0))
    limit = min(GAP + allow, most)
    return round(limit, 5), round(limit - GAP, 5)


def parse_mouth(s):
    """--mouth X,Z, head-local metres"""
    try:
        x, z = (float(v) for v in s.split(','))
        return x, z
    except (ValueError, AttributeError):
        raise ValueError(f'--mouth is X,Z in head-local metres, such as 0,0.09 (got {s!r})')


def parse_eyes(s):
    """--eyes XL,ZL,XR,ZR, head-local metres: the figure's left eye (+x) and its right"""
    try:
        xl, zl, xr, zr = (float(v) for v in s.split(','))
    except (ValueError, AttributeError):
        raise ValueError(f'--eyes is XL,ZL,XR,ZR in head-local metres, such as 0.05,0.12,-0.05,0.12 (got {s!r})')
    if xl <= xr:
        raise ValueError(f'--eyes: the left eye (XL) is the figure\'s left, +x, so XL is more than XR (got {s!r})')
    return (xl, zl), (xr, zr)


def given_eyes(given, found, head_w):
    """--eyes as boxes ([left, right], face_find's box keys): each the found eye's size when the found eye's middle is
    inside that box at the given point (the same eye, moved), else EYE_GIVEN of the head's width, square"""
    out = []
    for k, (x, z) in enumerate(given):
        f = found[k] if found else None
        same = f and abs(f['x'] - x) <= f['w'] / 2 and abs(f['z'] - z) <= f['h'] / 2
        w, h = (f['w'], f['h']) if same else (EYE_GIVEN * head_w,) * 2
        out.append({'measured': bool(same), 'x0': round(x - w / 2, 5), 'x1': round(x + w / 2, 5), 'z0': round(z - h / 2, 5), 'z1': round(z + h / 2, 5),
                    'x': x, 'z': z, 'w': w, 'h': h})
    return out


def argv():
    import argparse
    ap = argparse.ArgumentParser(prog='face.py', description=__doc__.split('\n')[0])
    ap.add_argument('--film', required=True)
    ap.add_argument('--cid', required=True)
    ap.add_argument('--version', type=int, help='the version (the newest by default)')
    ap.add_argument('--route', choices=('texture', 'shape_keys', 'none'), help='the style\'s face.mouth by default')
    ap.add_argument('--mouth', help='X,Z: the mouth\'s middle, head-local metres (x across, z above the head base)')
    ap.add_argument('--mouth-w', type=float, help='the card\'s width, metres')
    ap.add_argument('--eyes', help='XL,ZL,XR,ZR: each eye\'s middle, head-local metres (the figure\'s left eye first)')
    ap.add_argument('--no-blink', action='store_true', help='no lids: blink none')
    ap.add_argument('--images', help='a folder of <name>.png: the owner\'s own mouth images')
    ap.add_argument('--keys', help='the shape-key route\'s face map (tools/blender/facemaps/<id>.json): found from the keys by default')
    ap.add_argument('--again', action='store_true', help='a version with its face: remove its face meshes and do it again')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


# ---------------------------------------------------------------- Blender: the version, the face map
if bpy is not None:
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
    import rig as rigs
    from import_model import NoSuch, Refused, neutral_scene, write_json


def load_objects(blend):
    """The .blend's objects, linked: (the body meshes, the face meshes)"""
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o is not None]
    for o in objs:
        bpy.context.scene.collection.objects.link(o)
    return ([o for o in objs if o.type == 'MESH' and not is_face(o)], [o for o in objs if is_face(o)])


def stand_in(o, arm, kit_of):
    """A path C mesh in the form the kit's paths keep theirs, for the measures and the sheet: a new object at an identity
    transform, its vertices and each shape key's where the rig poses them now (rigs.posed_world(): the kit's rest pose,
    metres), its vertex groups the kit's bones (rigs.skin_weights()), its materials and UVs the author's; the author's clips
    on its shape keys off"""
    probe, me = o.copy(), o.data.copy()                        # the probe: posed by the rig, one shape at a time
    probe.data = o.data.copy()
    bpy.context.scene.collection.objects.link(probe)
    if probe.data.shape_keys:
        probe.shape_key_clear()

    def posed(data):
        co = np.empty(3 * len(data))
        data.foreach_get('co', co)
        probe.data.vertices.foreach_set('co', co)
        probe.data.update()
        probe.update_tag()
        bpy.context.view_layer.update()
        return rigs.posed_world(probe).ravel()
    keys = o.data.shape_keys
    me.vertices.foreach_set('co', posed(keys.reference_key.data if keys else o.data.vertices))
    for kb in keys.key_blocks if keys else ():
        me.shape_keys.key_blocks[kb.name].data.foreach_set('co', posed(kb.data))
    for i, slot in enumerate(o.material_slots):                # a material on the object, not its mesh
        me.materials[i] = slot.material
    me.update()
    out = bpy.data.objects.new(f'{o.name}-kit', me)
    kcast.quiet_keys([out])                                     # the copy plays the author's own clip: the sheet would be keyed into it
    bpy.context.scene.collection.objects.link(out)
    rigs.set_weights(out, rigs.skin_weights(o, arm, kit_of))
    bpy.data.meshes.remove(probe.data)                          # (the probe with it)
    return out


def external_version(cid, n, folder, rec):
    """A path C version's .blend (rigs.kept_rig()) made ready for the steps the kit's paths take: (its body meshes as
    stand_in()s in the kit's rest pose, its old face meshes, ext). ext: the rig's head bone, its armature, its body meshes,
    everything the .blend is written back with (saved: the author's, as it was), and carry, the matrix from the kit's rest
    pose in the world to the head bone's own rest in the armature (mount()). The author's objects are out of the scene
    meanwhile: neither measured nor rendered"""
    root, arm, meshes, riders, actions = rigs.kept_rig(folder, cid, n)
    old, mine = [o for o in meshes if is_face(o)], [o for o in meshes + riders if not is_face(o)]
    with rigs.still(arm):
        rc, kit_of = rigs.kit_pose(arm, cid, n, folder, rec)
        pb = arm.pose.bones[rc['head']['bone']]
        body = [stand_in(o, arm, kit_of) for o in mine]
        carry = pb.bone.matrix_local @ pb.matrix.inverted() @ arm.matrix_world.inverted()
    arm.data.pose_position = 'POSE'                             # as rig.py --path C writes it (kept_rig() rests it)
    set_keys(mine, set(key_names(mine)), {})                    # at rest, as the import leaves them, not at a frame of a clip's
    for o in [root, arm] + mine:
        for c in list(o.users_collection):
            c.objects.unlink(o)
    return body, old, {'bone': pb.name, 'arm': arm, 'meshes': mine, 'saved': {root, arm, *mine, *actions}, 'carry': carry}


def mount(o, ext, skinning):
    """A face mesh built on the kit's rest pose put on a path C version's rig: its vertices and shape keys carried into the
    head bone's rest, its vertex group named by that bone, the armature its parent at an identity transform, as the
    author's meshes are (rig.py c_contract()), and its modifier; kit/cast.py swap_rig() brings it with the rest"""
    o.data.transform(ext['carry'], shape_keys=True)
    o.data.update()
    o.vertex_groups['head'].name = ext['bone']
    o.parent, o.matrix_parent_inverse, o.matrix_basis = ext['arm'], Matrix.Identity(4), Matrix.Identity(4)
    rigs.deform(o, ext['arm'], skinning)


def is_face(o):
    """One of this tool's face meshes: marked hh_face and named <CID>-mouth or <CID>-lids (after swap(),
    <KEY>.model.<CID>-mouth)"""
    return bool(o.get('hh_face')) and o.name.endswith(tuple(s.format(cid='') for s in OBJECTS))


def to_srgb(c):
    c = np.clip(np.asarray(c, float), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055).tolist()


def _upstream_image(sock):
    """The first image texture behind a node socket (through any nodes), or None"""
    todo, seen = [l.from_node for l in sock.links], set()
    while todo:
        n = todo.pop(0)
        if n.name in seen:
            continue
        seen.add(n.name)
        if n.type == 'TEX_IMAGE' and n.image is not None:
            return n.image
        todo += [l.from_node for i in n.inputs for l in i.links]
    return None


def pixels(img):
    """An image's pixels, (h, w, 4) with rows from the bottom (Blender's), or None when it has none"""
    w, h = img.size
    if not w or not h:
        return None
    a = np.empty(w * h * img.channels, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, img.channels)
    return a if img.channels == 4 else np.concatenate([a[..., :3], np.ones((h, w, 1), np.float32)], axis=2)


def colour_source(mat, cache):
    """A material's base colour: (its image's pixels | None, its colour in sRGB)"""
    tree = getattr(mat, 'node_tree', None) if mat else None
    bsdf = next((n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if tree else None
    if bsdf is None:
        return None, [0.8, 0.8, 0.8]
    sock = bsdf.inputs['Base Color']
    img = _upstream_image(sock)
    if img is not None and img.name not in cache:
        cache[img.name] = pixels(img)
    return (cache[img.name] if img is not None else None), to_srgb(sock.default_value[:3])


def surface(meshes):
    """The body meshes' triangles, for the face map: {V, T, UV (m, 3, 2), src (m,), sources [(pixels, colour)],
    materials (each source's), bvh}"""
    V, T, UV, src, sources, mats, cache, at = [], [], [], [], [], [], {}, 0
    for o in meshes:
        me = o.data
        me.calc_loop_triangles()
        m = len(me.loop_triangles)
        tv, tl, mi = np.empty(m * 3, np.int64), np.empty(m * 3, np.int64), np.empty(m, np.int64)
        me.loop_triangles.foreach_get('vertices', tv)
        me.loop_triangles.foreach_get('loops', tl)
        me.loop_triangles.foreach_get('material_index', mi)
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get('co', co)
        co = np.c_[co.reshape(-1, 3), np.ones(len(me.vertices))] @ np.array(o.matrix_world).T
        uv = np.zeros(len(me.loops) * 2)
        if me.uv_layers.active:
            me.uv_layers.active.data.foreach_get('uv', uv)
        base = len(sources)
        sources += [colour_source(s.material, cache) for s in o.material_slots] or [(None, [0.8, 0.8, 0.8])]
        mats += [s.material for s in o.material_slots] or [None]
        V.append(co[:, :3])
        T.append(tv.reshape(-1, 3) + at)
        UV.append(uv.reshape(-1, 2)[tl.reshape(-1, 3)])
        src.append(base + np.clip(mi, 0, max(len(o.material_slots) - 1, 0)))
        at += len(me.vertices)
    V, T = np.vstack(V), np.vstack(T)
    return {'V': V, 'T': T, 'UV': np.concatenate(UV), 'src': np.concatenate(src), 'sources': sources, 'materials': mats,
            'bvh': BVHTree.FromPolygons(V.tolist(), T.tolist())}


def base_colours(S, idx, P):
    """The base colour at each hit (triangle idx, point P): the image at the hit's UV (nearest), else the colour"""
    a, b, c = (S['V'][S['T'][idx, k]] for k in range(3))
    v0, v1, v2 = b - a, c - a, P - a
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
    den = np.where(np.abs(d00 * d11 - d01 * d01) > 1e-18, d00 * d11 - d01 * d01, 1.0)
    w1, w2 = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
    uv = S['UV'][idx]
    uv = uv[:, 0] * (1 - w1 - w2)[:, None] + uv[:, 1] * w1[:, None] + uv[:, 2] * w2[:, None]
    out = np.empty((len(idx), 3))
    for s in np.unique(S['src'][idx]):
        on = S['src'][idx] == s
        px, colour = S['sources'][s]
        if px is None:
            out[on] = colour
            continue
        h, w = px.shape[:2]
        x = np.clip((np.mod(uv[on, 0], 1.0) * w).astype(int), 0, w - 1)
        y = np.clip((np.mod(uv[on, 1], 1.0) * h).astype(int), 0, h - 1)
        out[on] = px[y, x, :3]
    return out


def face_map(S, head):
    """The face map over the head box: {rgb (GRID, GRID, 3), hit, P (points), xs, zs (head-local), y0}; rows from the
    top"""
    hb, hw, hh, y0 = head['base'], head['w'] / 2, head['h'], head['y0']
    xs = -hw + (np.arange(GRID) + 0.5) * (2 * hw / GRID)
    zs = hh - (np.arange(GRID) + 0.5) * (hh / GRID)
    hit, idx, P = np.zeros((GRID, GRID), bool), np.zeros((GRID, GRID), np.int64), np.zeros((GRID, GRID, 3))
    fwd = Vector(FWD)
    for i, z in enumerate(zs):
        for j, x in enumerate(xs):
            loc, _, k, _ = S['bvh'].ray_cast(Vector((x, y0, hb + z)), fwd)
            if loc is not None:
                hit[i, j], idx[i, j], P[i, j] = True, k, loc[:]
    rgb = np.full((GRID, GRID, 3), 0.5)
    rgb[hit] = base_colours(S, idx[hit], P[hit])
    return {'rgb': rgb, 'hit': hit, 'P': P, 'xs': xs, 'zs': zs}


def head_box(rec, body):
    """The head box: its base (the head bone's head z), height (to head_top), the mesh's width above the base, its
    middle's y, and y0 (in front of everything)"""
    P = rec['proportions']
    base = float(P['bones']['head'][0][2])
    v = np.vstack([rigs.verts(o) for o in body])
    above = v[v[:, 2] > base]
    if len(above) < 3:
        raise Refused(f'the mesh has nothing above the record\'s head base (z {base:.3f}): the proportions are not this mesh\'s')
    return {'base': base, 'h': float(P['head_top']) - base, 'w': 2 * float(np.abs(above[:, 0]).max()),
            'y': float(above[:, 1].mean()), 'y0': float(v[:, 1].min()) - 0.1}


# ---------------------------------------------------------------- Blender: the images and the card
def bl_image(name, px):
    """A Blender image of px ((h, w, 4), rows from the top)"""
    h, w = px.shape[:2]
    if px.shape[2] == 3:
        px = np.concatenate([px, np.ones((h, w, 1))], axis=2)
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(px[::-1], np.float32).ravel())
    return img


def save_png(px, path, name='face-png'):
    img = bl_image(name, px)
    img.filepath_raw, img.file_format = path, 'PNG'
    img.save()
    bpy.data.images.remove(img)


def own_images(folder, names):
    """--images: {name: (h, w, 4) rows from the top} for each name with a <name>.png there; Refused when their sizes
    differ"""
    out = {}
    for n in names:
        p = os.path.join(folder, n + '.png')
        if os.path.isfile(p):
            img = bpy.data.images.load(p)
            out[n] = pixels(img)[::-1].astype(float)
            bpy.data.images.remove(img)
    sizes = {(a.shape[1], a.shape[0]) for a in out.values()}
    if len(sizes) > 1:
        raise Refused(f'--images: the PNGs are not one size ({", ".join(f"{w} x {h}" for w, h in sorted(sizes))})')
    return out


def make_images(names, art, skin, ink, own):
    """Each name's image, (h, w, 4) rows from the top: the owner's over the backing, else drawn (at the owner's size
    when there are some)"""
    size = next(((a.shape[1], a.shape[0]) for a in own.values()), None)
    return [mouths.over(own[n], skin, art) if n in own else mouths.draw(n, art, skin, ink, size) for n in names]


def card_material(name, atlas, n, filt, like, switch=True):
    """A face mesh's material: the atlas at filt, cell hh_mouth of it when switch (an Attribute node, Object hh_mouth,
    moves the UV by k / n; the lids' UVs name their own cells); roughness, metallic and specular from like (the face's
    material) where they are plain values"""
    m = bpy.data.materials.new(name)
    if m.node_tree is None:                     # Blender before 5: a new material has no nodes until asked
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, bsdf = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeBsdfPrincipled')
    uv, tex = nt.nodes.new('ShaderNodeUVMap'), nt.nodes.new('ShaderNodeTexImage')
    tex.image, tex.interpolation, tex.extension = atlas, filt, 'EXTEND'
    if switch:
        at = nt.nodes.new('ShaderNodeAttribute')
        at.attribute_type, at.attribute_name = 'OBJECT', 'hh_mouth'
        mul = nt.nodes.new('ShaderNodeMath')
        mul.operation, mul.inputs[1].default_value = 'MULTIPLY', 1.0 / n
        comb, add = nt.nodes.new('ShaderNodeCombineXYZ'), nt.nodes.new('ShaderNodeVectorMath')
        add.operation = 'ADD'
        nt.links.new(at.outputs['Fac'], mul.inputs[0])
        nt.links.new(mul.outputs['Value'], comb.inputs['X'])
        nt.links.new(uv.outputs['UV'], add.inputs[0])
        nt.links.new(comb.outputs['Vector'], add.inputs[1])
        nt.links.new(add.outputs['Vector'], tex.inputs['Vector'])
    else:
        nt.links.new(uv.outputs['UV'], tex.inputs['Vector'])
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    bsdf.inputs['Roughness'].default_value = 1.0
    theirs = next((x for x in like.node_tree.nodes if x.type == 'BSDF_PRINCIPLED'), None) if like and like.node_tree else None
    for k in ('Roughness', 'Metallic', 'Specular IOR Level'):
        if theirs is not None and k in theirs.inputs and k in bsdf.inputs and not theirs.inputs[k].links:
            bsdf.inputs[k].default_value = theirs.inputs[k].default_value
    if hasattr(m, 'surface_render_method'):
        m.surface_render_method = 'DITHERED'
    elif hasattr(m, 'blend_method'):
        m.blend_method = 'HASHED'
    return m


def grid(S, centre, size, cells, lift, y0, atlas_w, cell=0, sub=SUB, quads=None, steep=0.3):
    """A patch on the face: COLS x ROWS quads (or quads, across and up) centred on centre (x, z world) of size (w, h), each vertex at the
    front-most of the lifted face samples (sub x sub a quad) in the quads it touches; UVs over cell `cell` of the atlas (cells (w, h) px,
    atlas_w px wide, half a pixel in from each edge). Returns {co, quads, uv (a pair per loop), misses: the vertices with
    no face behind them, put on the middle's plane (the samples' median when the middle has none); relief_m: how far the face behind it ranges front to back;
    pushed_m: the most a vertex moved forward}"""
    (cx, cz), (w, h), (cw, ch), (across, up) = centre, size, cells, quads or (COLS, ROWS)
    fwd = Vector(FWD)
    mid = S['bvh'].ray_cast(Vector((cx, y0, cz)), fwd)[0]
    Y = np.full((up * sub + 1, across * sub + 1), np.nan)    # the face sub x sub times a quad, lifted
    for r in range(Y.shape[0]):
        for c in range(Y.shape[1]):
            loc, nor, _, _ = S['bvh'].ray_cast(Vector((cx - w / 2 + w * c / (across * sub), y0, cz - h / 2 + h * r / (up * sub))), fwd)
            if loc is not None:
                Y[r, c] = loc.y - lift / max(abs(nor.y), steep)
    back = mid.y - lift if mid is not None else float(np.nanmedian(Y)) if not np.isnan(Y).all() else y0
    D, misses = hug(Y, back, sub=sub)           # a vertex with no face behind it: on the middle's plane (the samples')
    co = [(cx - w / 2 + w * c / across, float(D[r, c]), cz - h / 2 + h * r / up) for r in range(up + 1) for c in range(across + 1)]
    at = lambda r, c: r * (across + 1) + c
    faces = [(at(r, c), at(r, c + 1), at(r + 1, c + 1), at(r + 1, c)) for r in range(up) for c in range(across)]
    uv = lambda i: ((cell * cw + 0.5 + (cw - 1) * (i % (across + 1)) / across) / atlas_w, (0.5 + (ch - 1) * (i // (across + 1)) / up) / ch)
    pushed = np.nanmax(Y[::sub, ::sub] - D) if not np.isnan(Y[::sub, ::sub]).all() else 0.0
    return {'co': co, 'quads': faces, 'uv': [t for q in faces for i in q for t in uv(i)],
            'misses': misses, 'relief_m': relief(Y), 'pushed_m': round(float(pushed), 5)}


def face_mesh(name, grids, smooth=False):
    """A face mesh of the patches (grid()'s), linked: vertex group head at 1.0 on every vertex, no shadow; smooth: it
    shades as a round face does"""
    co, quads, uvs = [], [], []
    for g in grids:
        quads += [tuple(i + len(co) for i in q) for q in g['quads']]
        co += g['co']
        uvs += g['uv']
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], quads)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', uvs)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.vertex_groups.new(name='head').add(list(range(len(co))), 1.0, 'REPLACE')
    if hasattr(o, 'visible_shadow'):
        o.visible_shadow = False
    return o


def build_card(name, S, centre, size, cells, lift, y0, atlas_w, smooth=False):
    """The card mesh, one grid(): (the object, {misses, relief_m, pushed_m})"""
    g = grid(S, centre, size, cells, lift, y0, atlas_w)
    return face_mesh(name, [g], smooth), {k: g[k] for k in ('misses', 'relief_m', 'pushed_m')}


def build_lids(name, S, eyes, base, cells, lift, y0, hide_at, smooth=False):
    """The lids mesh: a grid() per eye (eyes: [left, right] head-local boxes, base the head base's z), the eye's box x
    LID_GROW, eye k's in atlas cell k. Its basis has every vertex at hide_at (inside the head: open), its "closed" key
    the patches, the key's value driven by the object's hh_blink (AVERAGE of one property: no Python). Returns (the
    object, {misses, relief_m, pushed_m}: the patches' sum, most and most)"""
    gs = [grid(S, (e['x'], base + e['z']), (LID_GROW * e['w'], LID_GROW * e['h']), cells, lift, y0, 2 * cells[0], k, LID_SUB)
          for k, e in enumerate(eyes)]
    o = face_mesh(name, gs, smooth)
    o['hh_face'], o['hh_blink'] = 'lids', 0
    o['hh_eye'] = [round(float(e.get('eye', 1.0)), 4) for e in eyes]                   # (kit/style.py's painted_eyes(): where the eye is under it)
    hide(o, hide_at, np.array([c for g in gs for c in g['co']], float).ravel(), 'hh_blink')
    return o, {'misses': sum(g['misses'] for g in gs), 'relief_m': max((g['relief_m'] or 0.0) for g in gs),
               'pushed_m': max(g['pushed_m'] for g in gs)}


def hide(o, hide_at, closed, by):
    """a face mesh put inside the head, every point at hide_at, and its "closed" key where it shows, at closed (x, y, z, x …): driven by the
    object's own property by, 0 hidden, 1 (or more: a key goes no further) shown"""
    shut = np.tile(np.asarray(hide_at, float), len(o.data.vertices))
    o.shape_key_add(name='Basis', from_mix=False)
    key = o.shape_key_add(name='closed', from_mix=False)
    key.data.foreach_set('co', closed)
    o.data.shape_keys.key_blocks['Basis'].data.foreach_set('co', shut)
    o.data.vertices.foreach_set('co', shut)
    d = key.driver_add('value').driver
    d.type = 'AVERAGE'
    v = d.variables.new()
    v.name, v.type = 'blink', 'SINGLE_PROP'
    v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = 'OBJECT', o, f'["{by}"]'
    o.data.update()


def evaluated(o):
    """o's evaluated vertices in world metres (its shape keys and drivers applied), o and its shape keys tagged (a
    property set from Python tags nothing) and the view layer updated"""
    o.update_tag()
    if o.data.shape_keys:
        o.data.shape_keys.update_tag()
    bpy.context.view_layer.update()
    co = rigs.posed_verts(o)
    return np.c_[co, np.ones(len(co))] @ np.array(o.matrix_world).T[:, :3]


def hug(Y, fallback, passes=40, sub=SUB):
    """The card's vertex depths from the lifted face samples Y ((ROWS * sub + 1, COLS * sub + 1), y, smaller is in
    front; nan: no face): each vertex at the sample under it; then, a pass at a time, each sample that stands in front
    of the card (the quad's corners bilinear) moves its quad's corners forward by its share (the least move that puts it
    on the card), and a last pass moves each quad's corners by the most any of its samples is still in front. So no
    relief between vertices pokes through, and the card stays on a smooth face. Returns (depths (ROWS + 1, COLS + 1),
    misses: the vertices with no face under them, put at fallback)"""
    V = Y[::sub, ::sub].copy()
    up, across = V.shape[0] - 1, V.shape[1] - 1
    misses = int(np.isnan(V).sum())
    V[np.isnan(V)] = fallback
    t = np.arange(sub + 1) / sub
    W = [np.outer(1 - t, 1 - t), np.outer(1 - t, t), np.outer(t, 1 - t), np.outer(t, t)]    # corners a, b, d, e
    S2 = sum(w * w for w in W)
    for k in range(passes + 1):
        push = np.zeros_like(V)
        for r in range(up):
            for c in range(across):
                q = [V[r, c], V[r, c + 1], V[r + 1, c], V[r + 1, c + 1]]
                over = sum(w * v for w, v in zip(W, q)) - Y[r * sub:(r + 1) * sub + 1, c * sub:(c + 1) * sub + 1]
                over = np.where(np.isnan(over), 0.0, over)
                if over.max() <= 1e-9:
                    continue
                for (dr, dc), w in zip(((0, 0), (0, 1), (1, 0), (1, 1)), W):
                    m = over.max() if k == passes else float((over * w / S2).max())
                    push[r + dr, c + dc] = max(push[r + dr, c + dc], m)
        if not push.any():
            break
        V = V - push
    return V, misses


def relief(Y):
    """How far the lifted face behind the card ranges front to back (m): the depth the card spans"""
    return round(float(np.nanmax(Y) - np.nanmin(Y)), 5) if not np.isnan(Y).all() else None


# ---------------------------------------------------------------- Blender: the moods
def nearest_skin(fm, mask, b, size, px):
    """Pixel art's skin behind a brow: each of px (w, h) cells of a patch of size over b the colour of the skin nearest to it, a clear
    step from anything painted. (h, w, 3), rows from the top"""
    free = fm['hit'] & ~mask
    for _ in range(2):
        g = free.copy()
        g[1:] &= free[:-1]; g[:-1] &= free[1:]; g[:, 1:] &= free[:, :-1]; g[:, :-1] &= free[:, 1:]
        free = g
    at = np.argwhere(free)
    x, z = np.asarray(fm['xs'])[at[:, 1]], np.asarray(fm['zs'])[at[:, 0]]
    out = np.empty((px[1], px[0], 3))
    for r in range(px[1]):
        for c in range(px[0]):
            d = (x - b['x'] - ((c + 0.5) / px[0] - 0.5) * size[0]) ** 2 + (1.5 * (z - b['z'] - (0.5 - (r + 0.5) / px[1]) * size[1])) ** 2
            near = np.argsort(d)[:12]
            out[r, c] = np.median(fm['rgb'][at[near, 0], at[near, 1]], axis=0)
    return out


def skin_depth(fm, mask, b):
    """y(x, z): the skin's own surface round brow b, a quadric through the skin beside it, carried on under a hat's brim or hair"""
    X, Z = np.meshgrid(fm['xs'], fm['zs'])
    near = fm['hit'] & ~mask & (np.abs(X - b['x']) < b['w']) & (Z > b['z0'] - 1.6 * b['h']) & (Z < b['z1'] + b['h'])
    if near.sum() < 24:
        return None
    x, z, y, form = X[near], Z[near], fm['P'][..., 1][near], face_find._quadric
    k = np.linalg.lstsq(form(x, z), y, rcond=None)[0]
    for _ in range(3):
        off = np.abs(form(x, z) @ k - y)
        ok = off <= max(np.quantile(off, 0.75), 1e-5)
        k = np.linalg.lstsq(form(x[ok], z[ok]), y[ok], rcond=None)[0]
    return lambda x, z: form(np.asarray(x, float), np.asarray(z, float)) @ k


def lay_brow(points, b, S, fm, mask, eyes, surface_y, covers, base, y0, lift, flat):
    """A brow's points (head-local x, z) laid on the face, world: on the skin and on the patches (over the old brows, and a laugh's over the eyes), in front of a moulded eye under it, and
    behind what is no skin over it, a brim or hair. flat: a pixel brow, one plate as far out as the farthest point of its own and of the patches under it.
    covers: each patch's (tree, points), shut"""
    ys, xs, zs = surface_y(points[:, 0], points[:, 1]), fm['xs'], fm['zs']
    for i, (x, z) in enumerate(points):
        at = Vector((x, y0, base + z))
        ys[i] = min([ys[i]] + [on.y for on in (c.ray_cast(at, Vector(FWD))[0] for c, _ in covers) if on is not None])
        r, c = int(np.argmin(np.abs(zs - z))), int(np.argmin(np.abs(xs - x)))
        eye = any(abs(x - e['x']) < 0.62 * e['w'] and e['z0'] < z < e['z1'] + 0.12 * e['h'] for e in eyes)
        if eye or not mask[r, c]:
            p = S['bvh'].ray_cast(at, Vector(FWD))[0]
            if p is not None and (eye or abs(p.y - ys[i]) < 0.02):
                ys[i] = min(ys[i], p.y)
    if flat:
        (x0, z0), (x1, z1) = points.min(0), points.max(0)
        under = [co[(co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 2] > base + z0) & (co[:, 2] < base + z1), 1] for _, co in covers]
        ys = np.full(len(ys), min(np.concatenate([ys, *under])))
    ys = ys - BROW_LIFT * lift
    return np.c_[points[:, 0], ys, base + points[:, 1]]


def build_brows(name, S, fm, mask, found, eyes, style, art, cell, covers, base, y0, lift, hide_at):
    """The brows' mesh: both brows' strips (brows.py), every point at hide_at (inside the head: no brow is seen), and the shape keys
    'own', where the old brows were and as they were, and a mood each. A key's value is how much of it shows: the values of a face
    with a mood add up to 1. (the object, None) or (None, why)"""
    tops = [strips.strip(art, b, cell) for b in found]
    depth = [skin_depth(fm, mask, b) for b in found]
    if None in depth:
        return None, 'too little bare skin round a brow to lay another on'
    shut = [np.array([p.co[:] for p in c.data.shape_keys.key_blocks['closed'].data]) for c in covers]
    trees = [(BVHTree.FromPolygons([Vector(p) for p in co], [p.vertices[:] for p in c.data.polygons]), co) for c, co in zip(covers, shut)]
    keys = {}
    for key in ('own', *models.styles.MOODS):
        flat = [strips.own(b, fm['xs'], fm['zs'], art, cell) if key == 'own' else strips.posed(b, style['face']['moods'][key], art, cell) for b in found]
        keys[key] = np.vstack([lay_brow(p, b, S, fm, mask, eyes, y, trees, base, y0, lift, art == 'pixel') for p, b, y in zip(flat, found, depth)])
    grids, at = [], 0
    for k, t in enumerate(tops):                                # each brow its half of a picture two pixels wide: its own colour
        grids.append({'co': [tuple(p) for p in keys['own'][at:at + t['n']]], 'quads': t['quads'], 'uv': [v for x, z in t['uv'] for v in ((k + 0.02 + 0.96 * x) / 2, z)]})
        at += t['n']
    o = face_mesh(name, grids, art == 'smooth')
    o['hh_face'] = 'brows'
    hid = np.tile(np.asarray(hide_at, float), at)
    o.shape_key_add(name='Basis', from_mix=False)
    for key, co in keys.items():
        o.shape_key_add(name=key, from_mix=False).data.foreach_set('co', co.ravel())
    o.data.shape_keys.key_blocks['Basis'].data.foreach_set('co', hid)
    o.data.vertices.foreach_set('co', hid)
    o.data.update()
    return o, None


def put_moods(A, S, fm, found, body, eyes, lids, style, art, sk, head, rec, lift, hide_at, like, cell):
    """The meshes of a face's moods beside its mouth: (info, {hh_face: mesh}). <CID>-smile, the laughing eyes, when it has lids;
    <CID>-cover, a patch of plain skin over each old brow, and <CID>-brows, when the old brows are found and the patch passes
    what a closed lid has to. Otherwise the old brows stay, and why is said"""
    base, y0, mask, filt = head['base'], head['y0'], found['mask'], style['materials']['texture_filter']
    out, info = {}, {'brows': {'mode': 'none'}, 'hidden_at': list(hide_at)}

    def patches(kind, boxes, draw):
        px = mouths.lid_size(art, sum(b['w'] for b in boxes), sum(b['h'] for b in boxes))
        images = []
        for b in boxes:
            size = (LID_GROW * b['w'], LID_GROW * b['h'])
            tone = face_find.ring(fm['rgb'], fm['hit'], mask, b, fm['xs'], fm['zs']) or sk
            images.append(draw(b, size, px, tone))
        atlas = bl_image(f'{A.cid}-{kind}-atlas', mouths.atlas(images))
        atlas.pack()
        o, built = build_lids(f'{A.cid}-{kind}', S, boxes, base, px, lift, y0, hide_at, art == 'smooth')
        o['hh_face'] = kind
        o.data.materials.append(card_material(o.name, atlas, 2, filt, like, switch=False))
        return o, built

    behind = lambda b, size, px, tone: face_find.patch(fm['rgb'], fm['hit'], mask, fm['xs'], fm['zs'], (b['x'], b['z']), size, px, tone)
    if lids:
        out['smile'], _ = patches('smile', [lid_box(e) for e in eyes], lambda b, size, px, tone: mouths.lid(art, tone if art == 'pixel' else behind(b, size, px, tone), ink_of(style, tone), px, up=True))
    old, how = face_find.brows(fm['rgb'], fm['hit'], fm['xs'], fm['zs'], dict(found, eyes=eyes), head['w'], head['h'])
    if not old:
        info['brows']['why'] = how
        return info, out
    skin = lambda b, size, px, tone: mouths.backing(px, nearest_skin(fm, mask, b, size, px) if art == 'pixel' else behind(b, size, px, tone), art)
    boxes = [cover_box(b, art) for b in old]
    cover, built = patches('cover', boxes, skin)
    cover['hh_blink'] = 1
    co, g = evaluated(cover), gaps(body, cover, rec)
    deep = [face_find.mouth_depth(fm['P'][..., 1], fm['hit'], mask, fm['xs'], fm['zs'], b) for b in old]
    g['limit'], _ = gap_limit(min((d for d in deep if d is not None), default=None), built['pushed_m'], LID_GAP_MOST * float(rec['height']) / 1.70)
    left = 0
    for b, c in zip(old, boxes):
        cells = np.zeros_like(mask)
        cells[tuple(np.array(b['mask']).T)] = True
        left += uncovered(S, fm, cells, b, co, cover, {'x': b['x'], 'z': base + b['z'], 'base': base}, (LID_GROW * c['w'], LID_GROW * c['h']), art, y0)
    cover['hh_blink'] = 0
    info['brows'].update(found_by=how, boxes=[{k: v for k, v in b.items() if k != 'mask'} for b in old], gap_m=g, uncovered=left, misses=built['misses'])
    why = unlike_cover(art, g, left, built['misses'])
    if not why:
        out['brows'], why = build_brows(f'{A.cid}-brows', S, fm, mask, old, eyes, style, art, cell, [cover] + [out[k] for k in ('smile',) if k in out], base, y0, lift, hide_at)
    if why:
        out.pop('brows', None)
        info['brows']['why'] = why
        return info, out
    out['cover'], info['brows']['mode'] = cover, 'texture'
    tones = bl_image(f'{A.cid}-brows-colours', np.array([[(*b['rgb'], 1.0) for b in old]]))
    tones.pack()
    out['brows'].data.materials.append(card_material(f'{A.cid}-brows', tones, 1, 'Closest', like, switch=False))
    return info, out


def lids_of(eyes, moves):
    """blink_boxes()' eyes with a lower lid (z0, z1) and a height: a lid goes as far down as the eye is high"""
    high = lambda e: max(float(moves.max(initial=0.0)), e['h'])
    return [dict(e, h=high(e), z0=e['z'] - high(e) / 2, z1=e['z'] + high(e) / 2) for e in eyes or ()]


def rims(eyes, rest, shut, cries, base):
    """eyes (lids_of()'s), z0 lowered to the lower edge that a blink brings up, a dot's that shuts to a line, where it is as it cries, and
    edge: which points that is; a lower lid that stays where it is says nothing. rest, shut and cries: the face's points in each, world"""
    way = shut - rest
    up = (way[:, 2] > 0) & (np.linalg.norm(way, axis=1) >= 0.3 * np.linalg.norm(way, axis=1).max(initial=0.0))
    edges = [np.nonzero(up & (np.abs(rest[:, 0] - e['x']) < e['w']))[0] for e in eyes]
    return [dict(e, z0=min(e['z0'], float(cries[on, 2].min()) - base), edge=on) if len(on) else e for e, on in zip(eyes, edges)]


class Skin:
    """the cheek of a face of shape keys, for what lies on it and goes with it: the triangles T of its points in
    one pose, the one it is drawn for: as it cries. front: the whole face's
    tree; hole: how much deeper than the skin round it (m) is no skin of the face"""
    def __init__(self, T, points, front=None, hole=0.0):
        self.T, self.points, self.front, self.hole, self.tree = T, points, front, hole, BVHTree.FromPolygons(points.tolist(), T.tolist())

    def ray_cast(self, at, way):
        """a tree's, on this skin alone: past an eye that stands before it, and over the hole of one behind it, where the skin nearest to it is"""
        hit = self.tree.ray_cast(at, way)
        near = self.tree.find_nearest(self.front.ray_cast(at, way)[0] or hit[0] or at)
        if hit[0] is None or hit[0].y - near[0].y > self.hole:
            return Vector((at[0], near[0].y, at[2])), near[1], near[2], near[0].y - at[1]
        return hit

    def under(self, points):
        """[(the three points of the skin nearest to each point, their shares)]"""
        out = []
        for p in points:
            at, _, k, _ = self.tree.find_nearest(Vector(p))
            tri = self.T[k]
            w = np.linalg.lstsq(np.vstack([self.points[tri].T, np.ones(3)]), np.r_[np.array(at[:]), 1.0], rcond=None)[0]
            out.append((tri, np.clip(w, 0, None) / np.clip(w, 0, None).sum()))
        return out

    def goes(self, under, pose):
        """how far each of under's places goes from there to pose, the face's points in it: (n, 3)"""
        return np.array([w @ (pose[tri] - self.points[tri]) for tri, w in under])


class Front:
    """the face as far out as it comes in several poses: ray_cast() on each one's tree, the nearest hit"""
    def __init__(self, trees):
        self.trees = trees

    def ray_cast(self, at, way):
        return min((t.ray_cast(at, way) for t in self.trees), key=lambda h: math.inf if h[0] is None else h[3])


def tear_card(S, e, base, y0, art, cell, least=0.0, tall=1.25):
    """where eye e's tears run: (the card's middle (x, z world), its size), from the lower lid down the cheek, as far as there is a
    face to run on, as wide as the eye (least, at the least) or, for a way less than tall times that, narrower; None when that is no way at all. Pixel art: whole pixels of the
    face's own, cell"""
    w = max(lid_box(e)['w'], least)
    top = e['z0'] + (cell / 2 if art == 'pixel' else 0.13 * w)
    if art == 'pixel':
        w = cell * max(3, 2 * int(round((w / cell - 1) / 2)) + 1)             # (odd: a drop has a middle to run down)
    low, turned = top, 0
    for z in np.arange(top, TEAR_DOWN * e['z0'], -0.02 * e['z0']):
        hits = [S['bvh'].ray_cast(Vector((e['x'] + k * w, y0, base + z)), Vector(FWD)) for k in (-0.2, 0, 0.2)]
        if any(p is None for p, *_ in hits):
            break
        turned = turned + 1 if any(abs(n.y) < TEAR_STEEP for _, n, *_ in hits) else 0      # (a moulded edge is run over, a chin is not)
        if turned > 4:
            break
        low = low if turned else float(z)
    if art == 'pixel':
        h = cell * int((top - low) / cell)
        return ((e['x'], base + top - h / 2), (w, h)) if h > 3.5 * cell else None
    if top - low < 0.4 * w:
        return None
    w = min(w, (top - low) / tall)
    top = e['z0'] + 0.13 * w
    return (e['x'], base + (top + low) / 2), (w, top - low)


def mouth_under(S, x, wide, top, foot, y0):
    """how far down a tear's way from top to foot (world z, as it cries), 0 to 1, something else than the cheek is first seen as the way goes with the
    skin, in whichever of S's mouths, (its tree, its points): a mouth that opens; 1 for nowhere. By the material: the cheek's is S's"""
    way = [(x + dx, float(z)) for z in np.linspace(top, foot, 40) for dx in (-wide / 2, 0, wide / 2)]
    hits = [S['bvh'].ray_cast(Vector((a, y0, z)), Vector(FWD))[0] for a, z in way]
    under = S['skin'].under([h if h is not None else (a, y0, z) for h, (a, z) in zip(hits, way)])
    first = 1.0
    for tree, points in S['mouths']:
        for i, ((a, z), d) in enumerate(zip(way, S['skin'].goes(under, points))):
            k = tree.ray_cast(Vector((a + d[0], y0 - 1.0, z + d[2])), Vector(FWD))[2]
            if i >= 30 and k is not None and S['src'][k] != S['cheek']:         # (its first quarter is the eye's)
                first = min(first, i // 3 / 39)
                break
    return first


def cheek_of(S, ways, y0):
    """the material (S's src) that most of the ways, ((x, z), (w, h)) each, is made of"""
    hits = [S['bvh'].ray_cast(Vector((x + a * w, y0, z + b * h)), Vector(FWD))[2] for (x, z), (w, h) in ways for a in (-0.3, 0, 0.3) for b in np.linspace(-0.45, 0.45, 9)]
    seen = [int(S['src'][k]) for k in hits if k is not None]
    return max(set(seen), key=seen.count)


def tear_look(style, height, e, w, dot):
    """tears.smooth()'s look for a card w wide under eye e: a dot's water no wider than it needs, its short way used to the end; in a style drawn
    by hand (materials.outline.uneven) the outline's colour and some of its weight"""
    o = style['materials']['outline']
    pen = {'ink': list(o['color']), 'line': float(np.clip(TEAR_PEN * o['of_height'] * height / w * tears.WIDE / 2.8, 1.5, 2.2))} if o['on'] and o['uneven'] else {}
    return {**({'pool_w': min(tears.POOL, 1.1 * e['w'] / w), 'top': 0.12, 'end': 0.2, 'under': True} if dot else {}), **pen}


def hangs(co, across, most):
    """a card's points (rows from the foot up, across in each) as its drops hang: on the skin, but falling back no more than most times as far
    as they go down. Where a cheek turns under, a drop flat on it would be a splinter from the side"""
    rows = np.array(co, float).reshape(-1, across, 3)
    for low, high in zip(rows[-2::-1], rows[::-1]):
        low[:, 1] = np.minimum(low[:, 1], high[:, 1] + most * (high[:, 2] - low[:, 2]))
    return [tuple(p) for p in rows.reshape(-1, 3)]


def follow(o, skin, at, rest, moves, cry, edge=()):
    """the shape keys of the skin on a mesh that lies on it, at its places at (rows from the foot up) in the skin's pose, so that it goes where the
    skin goes: its "closed" key as it is at rest, the others added to that. rest: the face's points at rest; moves: {key: its points with that at 1};
    cry: the skin's pose as {key: value}. edge: the points of an eye's lower edge that moves over the skin, a dot's: the water on it goes with it, on
    the skin, the foot of its way stays. A key that doesn't move the mesh is left out"""
    at, under, keys = np.array(at, float), skin.under(at), o.data.shape_keys.key_blocks
    if len(edge):
        eye, high = skin.points[edge].mean(0), (at[:, 2] - at[:, 2].min()) / np.ptp(at[:, 2])
        below, off = skin.under([eye]), at - [skin.tree.find_nearest(Vector(p))[0][:] for p in at]

    def goes(pose):
        d = skin.goes(under, pose)
        if not len(edge):
            return d
        over = pose[edge].mean(0) - eye - skin.goes(below, pose)[0]
        tree = BVHTree.FromPolygons(pose.tolist(), skin.T.tolist())
        return np.array([tree.find_nearest(Vector(p))[0][:] for p in at + d + high[:, None] * over - off]) + off - at
    was = goes(rest)
    ways = {name: goes(points) - was for name, points in moves.items()}
    at = at - sum((v * ways[name] for name, v in cry.items() if name in ways), np.zeros_like(at))         # (so that it is just there as it cries)
    keys['closed'].data.foreach_set('co', at.ravel())
    for name, d in ways.items():
        if np.abs(d).max() > 1e-5:
            kb = o.shape_key_add(name=name, from_mix=False)
            kb.relative_key = keys['closed']
            kb.data.foreach_set('co', (at + d).ravel())
            kb.value = 0.0


def put_tears(A, S, eyes, style, art, head, rec, lift, hide_at, cell):
    """The tears of a face that cries: ({hh_face: mesh}, info). For each eye a card down the cheek (tear_card()), hidden inside the head
    as the lids are, that shows picture hh_tear of tears.py's, 0 none. Both or neither: without, info says why"""
    dot = art != 'pixel' and any(e['w'] < TEAR_DOT * head['w'] for e in eyes or ())
    ways = [tear_card(S, e, head['base'], head['y0'], art, cell, *((e['w'] / 0.45, 0.7) if dot else (TEAR_WIDE * head['w'],))) for e in eyes or ()]
    if len(ways) != 2 or None in ways:
        return {}, {'mode': 'none', 'why': 'there is too little cheek under an eye for them to run on' if ways else 'its eyes are not found'}
    out, filt = {}, style['materials']['texture_filter']
    S = dict(S, bvh=S.get('rest') or S['bvh'])                    # (on the skin as it cries, no eye or lash: from there a card goes with it)
    for kind, e, (at, (w, h)), still in zip(TEARS, eyes, ways, TEAR_STILL):
        px = (int(round(w / cell)), int(round(h / cell))) if art == 'pixel' else (tears.WIDE, int(np.clip(round(tears.WIDE * h / w), 60 if dot else 100, 480)))
        look = tear_look(style, float(rec['height']), e, w, dot) if art != 'pixel' else {}
        far = mouth_under(S, at[0], 0.2 * w, at[1] + h / 2, at[1] - h / 2, head['y0']) if art != 'pixel' and S.get('skin') else 1.0
        sheet_ = tears.atlas(art, px, **look, **({'trail': max(0.0, far - 0.06)} if far < 1 else {}))
        rows = sheet_.shape[0] // px[1]
        atlas = bl_image(f'{A.cid}-{kind}-atlas', sheet_)
        atlas.pack()
        g = grid(S, at, (w, h), px, TEAR_LIFT * lift, head['y0'], sheet_.shape[1], sub=LID_SUB, quads=TEAR_GRID, steep=TEAR_CLOSE)
        if art == 'pixel' and g['relief_m'] and g['relief_m'] < 0.12 * h:       # (a flat plate, as a pixel brow is: over a moulded edge its rows would bend)
            near = min(y for _, y, _ in g['co'])
            g['co'] = [(x, near, z) for x, _, z in g['co']]
        if S.get('skin'):
            g['co'] = hangs(g['co'], TEAR_GRID[0] + 1, TEAR_FALL)
        side = 1 if e['x'] > 0 else -1                          # (the way bends outward: the right eye's pictures mirrored)
        us, vs = np.array(g['uv'][::2]), (np.array(g['uv'][1::2]) + rows - 1) / rows
        uv = np.c_[us if side > 0 else px[0] / sheet_.shape[1] - us, vs].ravel().tolist()
        o = face_mesh(f'{A.cid}-{kind}', [dict(g, uv=uv)], art == 'smooth')
        o['hh_face'], o['hh_tear'], o['hh_still'], o['hh_steps'] = kind, 0, still, [n for _, n in tears.STEPS]
        hide(o, hide_at, np.array(g['co'], float).ravel(), 'hh_tear')
        if S.get('skin'):
            follow(o, S['skin'], g['co'], S['still'], S['moves'], S['cry'], e.get('edge', ()))
        like = S['cheek'] if 'cheek' in S else S['src'][S['bvh'].ray_cast(Vector((at[0], head['y0'], at[1])), Vector(FWD))[2]]
        o.data.materials.append(tear_material(o.name, atlas, rows, filt, S['materials'][like]))
        out[kind] = o
    return out, {'mode': 'texture', 'size_m': [[round(x, 5) for x in s] for _, s in ways], 'hidden_at': list(hide_at)}


def tear_material(name, atlas, rows, filt, like):
    """card_material() that shows picture hh_tear of an atlas in rows of tears.PER_ROW; on a face drawn without light (black, that glows
    in its own colour) it glows too"""
    m = card_material(name, atlas, 1, filt, like, switch=False)
    nt = m.node_tree
    theirs, mine = (next((n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'), None) for t in (getattr(like, 'node_tree', None) or nt, nt))
    if theirs and theirs.inputs['Emission Strength'].default_value > 0 and not theirs.inputs['Base Color'].links and max(theirs.inputs['Base Color'].default_value[:3]) < 0.02:
        nt.links.new(next(n for n in nt.nodes if n.type == 'TEX_IMAGE').outputs['Color'], mine.inputs['Emission Color'])
        mine.inputs['Emission Strength'].default_value = theirs.inputs['Emission Strength'].default_value
    new, link = nt.nodes.new, nt.links.new
    at, tex, uv = new('ShaderNodeAttribute'), *(next(n for n in nt.nodes if n.type == t) for t in ('TEX_IMAGE', 'UVMAP'))
    at.attribute_type, at.attribute_name = 'OBJECT', 'hh_tear'

    def maths(how, a, b=0.0):
        n = new('ShaderNodeMath')
        n.operation, n.inputs[1].default_value = how, b
        link(a, n.inputs[0])
        return n.outputs['Value']
    comb, add = new('ShaderNodeCombineXYZ'), new('ShaderNodeVectorMath')
    add.operation = 'ADD'
    link(maths('DIVIDE', maths('MODULO', at.outputs['Fac'], tears.PER_ROW), tears.PER_ROW), comb.inputs['X'])
    link(maths('DIVIDE', maths('FLOOR', maths('DIVIDE', at.outputs['Fac'], tears.PER_ROW)), -rows), comb.inputs['Y'])
    link(uv.outputs['UV'], add.inputs[0])
    link(comb.outputs['Vector'], add.inputs[1])
    link(add.outputs['Vector'], tex.inputs['Vector'])
    return m


def moods_sheet(card, lids, extra, moods, head, out):
    """moods-sheet.png at out (tiles()): the face at rest, then each mood shut and open. Returns {mood: the share of the face's
    pixels its front tile differs at from the face's at rest}"""
    faces, face = dict(extra, mouth=card), {'moods': moods}
    looks = [(None, False)] + [(m, o) for m in moods for o in (False, True)]

    def key():
        for k, (mood, open_) in enumerate(looks):
            kfaces.wear(face, faces.values(), mood, open_)
            for kind, path in (('mouth', 'hh_mouth'), ('smile', 'hh_blink'), ('cover', 'hh_blink'), *((t, 'hh_tear') for t in TEARS)):
                if faces.get(kind):
                    faces[kind].keyframe_insert(f'["{path}"]', frame=k + 1)
            for kb in faces['brows'].data.shape_keys.key_blocks[1:] if faces.get('brows') else ():
                kb.keyframe_insert('value', frame=k + 1)
    constant(key)
    b, h, w = head['base'], head['h'], head['w']
    front = [(x, head['y'], z) for x in (-w / 2, w / 2) for z in (b, b + h)]
    got = tiles(head, out, ['rest' if not m else m + (' open' if o else '') for m, o in looks], {'face': (front, range(len(looks)))})['face']
    for o in (card, *(extra.get(k) for k in ('smile', 'cover', *TEARS))):
        if o is not None:
            o.animation_data_clear()
    if extra.get('brows'):
        extra['brows'].data.shape_keys.animation_data_clear()
    kfaces.wear(face, faces.values())
    return {m: round(differ(got[k], got[0]), 4) for k, (m, o) in enumerate(looks) if m and not o}


# ---------------------------------------------------------------- Blender: the measures
def gaps(body, card, rec):
    """The farthest card vertex from the face (m) at rest, looking left and nodding (POSES), and where it is on the
    grid ("worst": the pose, the patch (the lids' eye: 0 left, 1 right; the card's 0), the row from the bottom and the
    column from the figure's right of the farthest of all):
    the body and the card bound to an armature from the record's bones, with the rig's skinning"""
    arm = rigs.armature('face-test', {n: tuple(map(tuple, b)) for n, b in rec['proportions']['bones'].items()})
    skin = (rec.get('rig') or {}).get('skinning', 'lbs')
    mds = [(o, rigs.deform(o, arm, skin)) for o in body + [card]]
    out, far = {}, -1.0
    for pose, turns in POSES:
        for pb in arm.pose.bones:
            pb.rotation_mode, pb.rotation_euler = 'XYZ', (0, 0, 0)
        for b, (rx, ry) in turns.items():
            arm.pose.bones[b].rotation_euler = (math.radians(rx), math.radians(ry), 0)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        trees = [BVHTree.FromObject(o, dg) for o in body]
        d = [min(t.find_nearest(Vector(p))[3] for t in trees) for p in rigs.posed_verts(card).tolist()]
        k = int(np.argmax(d))
        out[pose] = round(d[k], 5)
        if d[k] > far:                                           # the farthest vertex over every pose: (row, column)
            patch, at = divmod(k, (ROWS + 1) * (COLS + 1))
            far, out['worst'] = d[k], [pose, patch] + list(divmod(at, COLS + 1))
    for o, md in mds:
        o.modifiers.remove(md)
    bpy.data.objects.remove(arm)
    return out


def card_gap(body, card, rec, depth, pushed):
    """gaps() of the mouth card, with its limit and the relief allowance in it (gap_limit())"""
    g = gaps(body, card, rec)
    g['limit'], g['relief_allowance'] = gap_limit(depth, pushed)
    return g


def too_far(g):
    """Whether card_gap()'s card is farther from the face than its limit in one of the poses"""
    return max(g[p] for p, _ in POSES) > g['limit']


def lies(body, rec, S, centre, size, lift, y0, depth):
    """Whether a card there lies on the face as checks.mouth asks: a face behind all of it, and within the gap limit at rest,
    looking and nodding. A bare one is built, measured and removed"""
    card, built = build_card('mouth-try', S, centre, size, (2, 2), lift, y0, 2)
    ok = not built['misses'] and not too_far(card_gap(body, card, rec, depth, built['pushed_m']))
    bpy.data.meshes.remove(card.data)                           # (the card with it)
    return ok


def uncovered(S, fm, mask, b, co, o, centre, size, art, y0):
    """The feature cells of box b (head-local) that show: no hit on the face mesh o (its vertices co, world) before the
    face, or the backing of the patch at centre ({x, z world, base}) of size (w, h) not opaque there"""
    tree = BVHTree.FromPolygons([tuple(p) for p in co], [p.vertices[:] for p in o.data.polygons])
    fwd, n = Vector(FWD), 0
    for i, z in enumerate(fm['zs']):
        for j, x in enumerate(fm['xs']):
            if not (mask[i, j] and b['x0'] <= x <= b['x1'] and b['z0'] <= z <= b['z1']):
                continue
            p = Vector((x, y0, z + centre['base']))
            k = tree.ray_cast(p, fwd)
            f = S['bvh'].ray_cast(p, fwd)
            alpha = mouths.backing_alpha((x - centre['x']) / (size[0] / 2), (z + centre['base'] - centre['z']) / (size[1] / 2), art)
            if k[0] is None or (f[0] is not None and f[3] < k[3]) or float(alpha) < OPAQUE:
                n += 1
    return n


# ---------------------------------------------------------------- Blender: the sheet
def _render(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = pixels(img)[::-1].copy()
    bpy.data.images.remove(img)
    return px


def constant(key):
    """key(k) for each tile keyed CONSTANT (as #22 keys a face)"""
    edit = bpy.context.preferences.edit
    was, edit.keyframe_new_interpolation_type = edit.keyframe_new_interpolation_type, 'CONSTANT'
    try:
        key()
    finally:
        edit.keyframe_new_interpolation_type = was


def differ(a, b):
    """The share of two crops' pixels that differ by DIFFER or more (in a channel)"""
    return float(np.mean(np.abs(a - b).max(axis=2) > DIFFER)) if a.size and a.shape == b.shape else 0.0


def tiles(head, out, labels, boxes):
    """The sheet at out: a column per label, tile k at frame k + 1 (keyed by the caller), front over three-quarter,
    TILE px each, under neutral_scene()'s light, the front tile labelled. boxes: {name: (world points, the tiles)}; returns
    {name: {k: the front tile k's pixels over those points' box}}"""
    before = set(bpy.data.objects)
    sc = neutral_scene(TILE)
    size = 1.3 * max(head['w'], head['h'])
    mid = Vector((0.0, head['y'], head['base'] + head['h'] / 2))
    cd = bpy.data.cameras.new('mouth-sheet')
    cd.type, cd.ortho_scale, cd.clip_end = 'ORTHO', size, 100 * size
    cam = bpy.data.objects.new('mouth-sheet', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    font = bpy.data.curves.new('mouth-label', 'FONT')
    font.align_x = 'CENTER'
    label = bpy.data.objects.new('mouth-label', font)
    sc.collection.objects.link(label)
    label.parent, label.location = cam, (0, -0.44 * size, -1.0)
    ink = bpy.data.materials.new('mouth-label')
    if ink.node_tree is None:
        ink.use_nodes = True
    ink.node_tree.nodes.clear()
    em = ink.node_tree.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (0, 0, 0, 1)
    ink.node_tree.links.new(em.outputs['Emission'], ink.node_tree.nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
    font.materials.append(ink)
    tmp = out + '.tiles'
    os.makedirs(tmp, exist_ok=True)
    box = lambda pts, px: (lambda uv: px[max(int((1 - uv[:, 1].max()) * TILE), 0):int(math.ceil((1 - uv[:, 1].min()) * TILE)),
                                         max(int(uv[:, 0].min() * TILE), 0):int(math.ceil(uv[:, 0].max() * TILE)), :3])(
        np.array([world_to_camera_view(sc, cam, Vector(p))[:2] for p in pts]))
    cols, crops = [], {name: {} for name in boxes}
    for k, text in enumerate(labels):
        sc.frame_set(k + 1)
        font.body, font.size = text, 0.06 * size * min(1.0, LABEL_CHARS / max(len(text), 1))
        col = []
        for view, deg in (('front', 0), ('three-quarter', 35)):
            a = math.radians(deg)
            cam.location = mid + Vector((math.sin(a), -math.cos(a), 0)) * (20 * size)
            cam.rotation_euler = (math.radians(90), 0, a)
            label.hide_render = view != 'front'
            bpy.context.view_layer.update()
            px = _render(sc, os.path.join(tmp, f'{k}-{view}.png'))
            for name, (pts, ks) in boxes.items():
                if view == 'front' and k in ks and len(pts):
                    crops[name][k] = box(pts, px)
            col.append(px)
        cols.append(np.concatenate(col, axis=0))
    shutil.rmtree(tmp, ignore_errors=True)
    blank = np.empty_like(cols[0])
    blank[:] = cols[0][0, 0]                                  # the background
    rows = [cols[i:i + PER_ROW] + [blank] * (PER_ROW - len(cols[i:i + PER_ROW]) if len(cols) > PER_ROW else 0)
            for i in range(0, len(cols), PER_ROW)]
    save_png(np.concatenate([np.concatenate(r, axis=1) for r in rows], axis=0), out, 'mouth-sheet')
    for o in set(bpy.data.objects) - before:                  # (its lights: the next sheet would have them twice)
        bpy.data.objects.remove(o)
    return crops


def sheet(body, card, labels, head, out, lids=None):
    """mouth-sheet.png at out (tiles()): for each image k (hh_mouth keyed to k, CONSTANT, as #22 keys it) a column, then
    with lids the blink (hh_mouth 0, hh_blink keyed to 1); the front tile labelled with its letters. Returns {distinct:
    the least share of the card's pixels two front tiles differ at, same: [pairs below DISTINCT], blink: the share of
    the lids' pixels the blink's front tile differs at from image 0's (None without lids)}"""
    names = list(labels) + (['blink'] if lids else [])

    def key():
        for k in range(len(names)):
            card['hh_mouth'] = k if k < len(labels) else 0
            card.keyframe_insert('["hh_mouth"]', frame=k + 1)
            if lids:
                lids['hh_blink'] = int(k == len(labels))
                lids.keyframe_insert('["hh_blink"]', frame=k + 1)
    constant(key)
    corners = [card.matrix_world @ card.data.vertices[i].co for i in (0, COLS, len(card.data.vertices) - 1, ROWS * (COLS + 1))]
    shut = [lids.matrix_world @ v.co for v in lids.data.shape_keys.key_blocks['closed'].data] if lids else []
    got = tiles(head, out, names, {'card': (corners, range(len(labels))), 'eyes': (shut, (0, len(labels)))})
    card.animation_data_clear()
    card['hh_mouth'] = 0
    if lids:
        lids.animation_data_clear()                           # the keys go; the driver is the shape keys'
        lids['hh_blink'] = 0
    crops, eyes = [got['card'][k] for k in sorted(got['card'])], [got['eyes'][k] for k in sorted(got['eyes'])]
    pairs = {(i, j): differ(crops[i], crops[j]) for i in range(len(crops)) for j in range(i + 1, len(crops))}
    return {'distinct': round(min(pairs.values()), 4) if pairs else None,
            'same': [list(p) for p, d in pairs.items() if d < DISTINCT], 'card_px': list(crops[0].shape[:2]) if crops else None,
            'blink': round(differ(*eyes), 4) if len(eyes) == 2 else None}


# ---------------------------------------------------------------- Blender: the shape-key route
def key_names(meshes):
    """The body's shape keys (each mesh's but its reference key), in order, once each"""
    out = []
    for o in meshes:
        ks = o.data.shape_keys
        out += [kb.name for kb in (ks.key_blocks if ks else ()) if kb != ks.reference_key and kb.name not in out]
    return out


def key_drivers(meshes):
    """The meshes' shape keys the file drives itself (a driver on the key's value, not muted)"""
    blocks = [o.data.shape_keys for o in meshes if o.data.shape_keys and o.data.shape_keys.animation_data]
    return {kb.name for ks in blocks for kb in ks.key_blocks
            if any(d.data_path == kb.path_from_id('value') and not d.mute for d in ks.animation_data.drivers)}


def set_keys(meshes, mapped, values):
    """Each mapped shape key on the meshes at its value in values (0 when not there)"""
    for o in meshes:
        for kb in (o.data.shape_keys.key_blocks if o.data.shape_keys else ()):
            if kb.name in mapped:
                kb.value = float(values.get(kb.name, 0.0))


def key_moves(meshes, mapped, poses, zones):
    """For each pose ({key: value}) and its zone ((lo, hi), a world box: only the vertices in it at rest count), the
    farthest a vertex moves from the rest (every mapped key 0), m, and the world points of the vertices it moves by
    MOVED / 10 or more, at rest and posed; the keys left at 0"""
    set_keys(meshes, mapped, {})
    rest = np.vstack([evaluated(o) for o in meshes])
    far, pts = [], []
    for p, (lo, hi) in zip(poses, zones):
        set_keys(meshes, mapped, p)
        co = np.vstack([evaluated(o) for o in meshes])
        d = np.linalg.norm(co - rest, axis=1) * np.all((rest >= lo) & (rest <= hi), axis=1)
        far.append(round(float(d.max()), 5) if len(d) else 0.0)
        pts.append(np.vstack([rest[d >= MOVED / 10], co[d >= MOVED / 10]]))
    set_keys(meshes, mapped, {})
    return far, pts


def key_way(meshes, mapped, pose, zone):
    """(the world points halfway between rest and pose, how far each goes) of the vertices in zone; the keys left at 0"""
    set_keys(meshes, mapped, {})
    rest = np.vstack([evaluated(o) for o in meshes])
    set_keys(meshes, mapped, pose)
    way = np.vstack([evaluated(o) for o in meshes]) - rest
    set_keys(meshes, mapped, {})
    on = np.all((rest >= zone[0]) & (rest <= zone[1]), axis=1)
    return (rest + way / 2)[on], np.linalg.norm(way, axis=1)[on]


def key_zone(head, rec, part):
    """Where a shape-key pose's moves count, a world box (lo, hi): the head box (its base to its top, the mesh's width
    above the base, all its depth) for the blink, and for the mouth that box below the eyes (proportions.eyes)"""
    top = float(rec['proportions']['eyes'][2]) if part == 'mouth' else head['base'] + head['h']
    return np.array([-head['w'] / 2, -np.inf, head['base']]), np.array([head['w'] / 2, np.inf, top])


def corners(pts):
    """The 8 corners of the points' box (none without points)"""
    if not len(pts):
        return []
    lo, hi = pts.min(0), pts.max(0)
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def key_sheet(meshes, mapped, poses, labels, head, out, mouth, eyes):
    """mouth-sheet.png for the shape-key route (key_tiles()). mouth and eyes: the
    world points of what the cues and the blink move. Returns ({k: the mouth's crop}, {k: the eyes' crop})"""
    got = key_tiles(meshes, mapped, poses, labels, head, out, {'mouth': (corners(mouth), range(len(KEY_ORDER))), 'eyes': (corners(eyes), (0, len(KEY_ORDER)))})
    return got['mouth'], got['eyes']


def key_tiles(meshes, mapped, poses, labels, head, out, boxes, weep=None, cries=()):
    """tiles() of a shape-key face: pose k's keys keyed at frame k + 1, CONSTANT (as #22 keys
    them), the keys' animation removed after (their drivers kept) and every mapped key left at 0. The meshes' own clips are
    off (rigs.silence(), stand_in()), so nothing is keyed into the author's action. weep: the tears'
    meshes, shown on the tiles where cries"""
    weep = list((weep or {}).values())                        # (among the meshes too: they have the skin's keys)

    def key():
        for k, p in enumerate(poses):
            set_keys(meshes, mapped, p)
            for o in weep:
                o['hh_tear'] = o['hh_still'] if cries[k] else 0
                o.keyframe_insert('["hh_tear"]', frame=k + 1)
            for o in meshes:
                for kb in (o.data.shape_keys.key_blocks if o.data.shape_keys else ()):
                    if kb.name in mapped:
                        kb.keyframe_insert('value', frame=k + 1)
    keyed = [o.data.shape_keys for o in meshes if o.data.shape_keys]
    had = [ks.animation_data is not None for ks in keyed]
    constant(key)
    got = tiles(head, out, labels, boxes)
    for o in weep:
        o.animation_data_clear()
        o['hh_tear'] = 0
    for ks, own in zip(keyed, had):
        act = ks.animation_data.action if ks.animation_data else None
        if act is not None:
            ks.animation_data.action = None
            bpy.data.actions.remove(act)
        if ks.animation_data and not own:                      # (a clip's place on it, and drivers, stay)
            ks.animation_data_clear()
    set_keys(meshes, mapped, {})
    return got


# ---------------------------------------------------------------- the run
def style_of(film, rec):
    """The film's frozen style, else the model's own"""
    try:
        try:
            return models.styles.load(None, film)
        except models.styles.NoStyle:
            return models.styles.load(rec['style']['id'])
    except (models.styles.NoStyle, models.styles.StyleError) as e:
        raise Refused(f'no style to take face from: {e}')


def run(A):
    t0 = time.time()
    film = os.path.abspath(A.film)
    if not os.path.isdir(film):
        raise NoSuch(f'no such film: {A.film}')
    if not models.CID.fullmatch(A.cid or ''):
        raise Refused(f'--cid is a character id such as C01 (got {A.cid!r})')
    n, path, rec = rigs.version(film, A.cid, A.version)
    folder = os.path.dirname(path)
    why = refusal(rec, n, folder, A.again)
    if why:
        raise Refused(why)
    style = style_of(film, rec)
    maps = load_maps()
    given = parse_mouth(A.mouth) if A.mouth else None
    given_e = parse_eyes(A.eyes) if A.eyes else None
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    blend = os.path.join(folder, f'{A.cid}-model-v{n}.blend')
    body, old, ext = (external_version(A.cid, n, folder, rec) if rec['rig']['kind'] == 'external' else (*load_objects(blend), None))
    saved = ext['saved'] if ext else set(body)                   # what the .blend is written with, besides the face
    clips = [] if ext else rigs.silence([o.data.shape_keys for o in body if o.data.shape_keys])   # the file's own clips, off until save()
    if clips:                                                    # the keys may hold a frame of the clip's (a mouth open): at rest, as the import leaves them
        set_keys(body, set(key_names(body)), {})
    mine = {s.format(cid=A.cid) for s in OBJECTS}
    if any(o.name not in mine for o in old):
        raise Refused(f'{os.path.basename(blend)} holds face meshes that are not this tool\'s: {", ".join(o.name for o in old if o.name not in mine)}')
    removed = sorted(o.name for o in old)
    for o in old:
        bpy.data.objects.remove(o)
    if not body:
        raise Refused(f'{os.path.basename(blend)} has no body mesh')
    keys = key_names(body)
    rt, fmap, why = route(style, A.route, keys, maps, A.keys)
    if why:
        raise Refused(why)
    texture_only = [f for f, v in (('--mouth', A.mouth), ('--mouth-w', A.mouth_w), ('--eyes', A.eyes), ('--images', A.images)) if v]
    if rt == 'shape_keys' and texture_only:
        raise Refused(f'{", ".join(texture_only)}: the texture route\'s, and the route is shape_keys (give --route texture for a card)')
    if ext and rt == 'texture' and not ext['arm'].data.bones[ext['bone']].use_deform:
        raise Refused(f'the rig\'s head bone {ext["bone"]} deforms nothing, so a card on it would stay behind: the bone map '
                      f'({rec["rig"]["map"]}) has to drive the head by a deform bone')
    own = sorted(f[:-4] for f in os.listdir(A.images) if f.endswith('.png')) if A.images and os.path.isdir(A.images) else []
    if A.images and not os.path.isdir(A.images):
        raise Refused(f'--images: no folder {A.images}')
    shapes, kept = shapes_of(rec, style, own)
    names, art = mouths.names(shapes), art_of(style)
    why = images_refusal(names, art, own) if rt == 'texture' else None
    if why:
        raise Refused(why)
    height = float(rec['height'])
    info = {'cid': A.cid, 'version': n, 'route': rt, 'style': {'id': style['id'], 'version': style['version']},
            'folder': os.path.relpath(folder, film), 'height': height, 'again': bool(A.again), 'removed': removed,
            'warnings': [], 'blink': {'mode': 'none', 'why': 'mouth none: no face set up'},
            **({'head_bone': ext['bone']} if ext else {})}
    check = os.path.join(folder, 'check')
    old = old_info(folder)                                      # before this run writes over it (--again)
    if rt == 'none':
        record = dict(rec, face=face_record('none'), checks=dict(rec['checks'], mouth='n/a'))
        save(folder, A.cid, n, record, info, saved, {}, clips)
        print(f'FACE {A.cid} v{n} ok none')
        return 0
    if rt == 'shape_keys':
        return run_keys(A, rec, n, folder, style, body, ext, saved, clips, fmap, keys, info, t0)
    lost = [] if A.images else (old.get('card') or {}).get('own_images') or []
    info['warnings'] += ([kept] if kept else []) + ([f'the mouth had pictures of the owner\'s ({", ".join(lost)}), and this run draws the '
                                                    'style\'s: give --images <folder> to keep them'] if lost else [])
    head = head_box(rec, body)
    S = surface(body)
    fm = face_map(S, head)
    found = face_find.find(fm['rgb'], fm['hit'], fm['xs'], fm['zs'], head['w'], head['h'])
    b = found['mouth']
    if given:
        (mx, mz), by = given, 'given'
    elif b:
        (mx, mz), by = (b['x'], b['z']), 'painted'
    else:
        (mx, mz), by = (0.0, face_find.RATIO[art] * head['h']), 'ratio'
        info['warnings'].append(f'no painted mouth found: the card is at the {art} head ratio ({face_find.RATIO[art]} of the '
                                'head\'s height); check face-front.png, and give --mouth X,Z when it is off')
    imgs_own = own_images(A.images, names + mood_images(shapes, art)) if own else {}
    cell = next(((a.shape[1], a.shape[0]) for a in imgs_own.values()), mouths.SIZE[art])
    eyes, eyes_by = ((given_eyes(given_e, found['eyes'], head['w']), 'given') if given_e else
                     (found['eyes'], 'painted') if found['eyes'] else (None, 'none'))
    ratio, painted, z0 = cell[0] / cell[1], b if by == 'painted' else None, mz
    nose = face_find.nose(fm['P'][..., 1], fm['hit'], fm['xs'], fm['zs'], eyes, mz, head['w']) if eyes else None
    lift = LIFT * height / 1.70
    depth = face_find.mouth_depth(fm['P'][..., 1], fm['hit'], found['mask'], fm['xs'], fm['zs'], b) if b else None
    spots, size_by = places(style, (mx, mz), head['w'], ratio, eyes, nose, painted, bool(given), A.mouth_w)
    w0 = A.mouth_w or card_width(style['face']['mouth_width'], head['w'], ratio, painted, eyes)[0]
    mx, mz, w = settle(spots, lambda s: lies(body, rec, S, (s[0], head['base'] + s[1]), (s[2], s[2] / ratio), lift, head['y0'], depth))
    h = w / ratio
    z_world = head['base'] + mz
    if S['bvh'].ray_cast(Vector((mx, head['y0'], z_world)), Vector(FWD))[0] is None:
        raise Refused(f'no face surface in front at the mouth (x {mx:.3f}, z {mz:.3f} above the head base): give --mouth X,Z')
    zone = {'x0': mx - w / 2, 'x1': mx + w / 2, 'z0': mz - h / 2, 'z1': mz + h / 2, 'w': w, 'h': h}
    sk = face_find.ring(fm['rgb'], fm['hit'], found['mask'], b if by == 'painted' else dict(zone, x=mx, z=mz), fm['xs'], fm['zs']) or found['skin'] or [0.8, 0.7, 0.6]
    ink = ink_of(style, sk)
    back = sk if art == 'pixel' else face_find.patch(fm['rgb'], fm['hit'], face_find.behind(found['mask'], fm['xs'], fm['zs'], (mx, mz), (w, h)),
                                                     fm['xs'], fm['zs'], (mx, mz), (w, h), cell, sk)
    moods = moods_of(style, art, shapes, own)
    every = names + mood_images(shapes, art, moods)                                                      # the cues' images, then the moods'
    images = make_images(every, art, back, ink, imgs_own)
    atlas = bl_image(f'{A.cid}-mouth-atlas', mouths.atlas(images))
    atlas.pack()
    card, built = build_card(f'{A.cid}-mouth', S, (mx, z_world), (w, h), cell, lift, head['y0'], atlas.size[0], art == 'smooth')
    at_mouth = S['bvh'].ray_cast(Vector((mx, head['y0'], z_world)), Vector(FWD))[2]
    hit_mat = S['materials'][S['src'][at_mouth]]                # the face's material where the card sits
    card.data.materials.append(card_material(f'{A.cid}-mouth', atlas, len(every), style['materials']['texture_filter'], hit_mat))
    card['hh_face'], card['hh_mouth'], card['hh_images'] = 'mouth', 0, list(every)
    proportions = rec['proportions']
    if eyes:
        proportions = set_eyes(eyes, eyes_by, found['eyes_rule'] if eyes_by == 'painted' else None, S, head, height, rec, old, info, folder, A.film, ext)
    else:
        info['eyes'] = {'found_by': 'none', 'why': 'no painted eyes found: proportions.eyes keeps its head ratio',
                        'kept': rec['proportions']['eyes']}
    if (info['eyes'].get('rule') or '').startswith('low'):
        info['warnings'].append('the eyes were found only by looking again, lower in the head and for darker things (eyes_rule low): '
                                'check face-front.png, and give --eyes XL,ZL,XR,ZR when it is off')
    if (info['eyes'].get('rule') or '').endswith('under_brows'):
        info['warnings'].append('the eyes are the pair right under a thin pair taken for the brows (eyes_rule under_brows): '
                                'check face-front.png, and give --eyes XL,ZL,XR,ZR when it is off')
    elif (info['eyes'].get('rule') or '').endswith('best_near_brows'):
        info['warnings'].append('a pair right under the chosen eyes looks like eyes (eyes_rule best_near_brows): check '
                                'face-front.png, or give --eyes XL,ZL,XR,ZR')
    mode, why_b, warn = blink_of(style, A.no_blink, eyes)
    if warn:
        info['warnings'].append(warn)
    lids, lid_imgs = None, []
    if mode == 'texture':
        lid_px = mouths.lid_size(art, sum(lid_box(e)['w'] for e in eyes), sum(e['h'] for e in eyes))
        shut = [lid_box(e) for e in eyes]
        for e in shut:
            lsk = face_find.ring(fm['rgb'], fm['hit'], found['mask'], e, fm['xs'], fm['zs']) or sk
            lback = lsk if art == 'pixel' else face_find.patch(fm['rgb'], fm['hit'], found['mask'], fm['xs'], fm['zs'], (e['x'], e['z']),
                                                                (LID_GROW * e['w'], LID_GROW * e['h']), lid_px, lsk)
            lid_imgs.append(mouths.lid(art, lback, ink_of(style, lsk), lid_px))
        latlas = bl_image(f'{A.cid}-lids-atlas', mouths.atlas(lid_imgs))
        latlas.pack()
        hide_at = rec['proportions']['bones']['head'][0]
        lids, lbuilt = build_lids(f'{A.cid}-lids', S, shut, head['base'], lid_px, lift, head['y0'], hide_at, art == 'smooth')
        at_eye = S['bvh'].ray_cast(Vector((eyes[0]['x'], head['y0'], head['base'] + eyes[0]['z'])), Vector(FWD))[2]
        lids.data.materials.append(card_material(f'{A.cid}-lids', latlas, len(eyes), style['materials']['texture_filter'],
                                                 S['materials'][S['src'][at_eye]] if at_eye is not None else hit_mat, switch=False))
        info['blink'] = {'mode': 'texture', 'lids': {'name': lids.name, 'size_m': [[round(LID_GROW * e['w'], 5), round(LID_GROW * e['h'], 5)] for e in shut],
                                                     'grid': [COLS, ROWS], 'lift_m': round(lift, 5), 'px': list(lid_px), **lbuilt,
                                                     'hidden_at': hide_at}}
    else:
        info['blink'] = {'mode': 'none', 'why': why_b}
    info['found'] = {'skin': found['skin'], 'features': found['features'], 'below': found['below'],
                     'mouth': b, 'eyes': found['eyes'], 'eyes_score': found['eyes_score'],
                     'mouth_at': {'x': round(mx, 5), 'z': round(mz, 5)}, 'found_by': by,
                     'mouth_depth_m': depth, 'nose': nose}
    over_e = held_eyes(mx, mz, w, h, eyes)
    if over_e is None:
        info['warnings'].append('the size of an eye given by hand is a guess, so nothing checks that the mouth is clear of it: look at mouth-sheet.png')
    info['card'] = {'name': card.name, 'size_m': [round(w, 5), round(h, 5)], 'size_by': size_by,
                    'lowered_m': round(z0 - mz, 5), 'narrowed_m': round(w0 - w, 5), 'over_eyes_m': over_e,
                    'over_nose_m': over_eyes(mx, mz, w, h, [nose]) if nose else None,
                    'grid': [COLS, ROWS], 'lift_m': round(lift, 5), **built, 'backing': [round(c, 4) for c in sk[:3]],
                    'ink': [round(c, 4) for c in ink[:3]], 'art': 'own' if set(names) <= set(imgs_own) else art,
                    'own_images': sorted(imgs_own), 'images': every}
    tmp = os.path.join(folder, f'.face-{os.getpid()}')
    os.makedirs(tmp, exist_ok=True)
    try:
        info['gap_m'] = card_gap(body, card, rec, depth, info['card']['pushed_m'])
        if info['gap_m']['relief_allowance']:
            info['warnings'].append(f'the painted mouth stands {-info["found"]["mouth_depth_m"] * 1000:.1f} mm proud of the skin: '
                                    f'the gap limit is {info["gap_m"]["limit"] * 1000:.1f} mm (a relief allowance of '
                                    f'{info["gap_m"]["relief_allowance"] * 1000:.1f} mm)')
        centre = {'x': mx, 'z': z_world, 'base': head['base']}
        info['uncovered'] = uncovered(S, fm, found['mask'], b, evaluated(card), card, centre, (w, h), art, head['y0']) if b else None
        if lids:
            measure_lids(info['blink'], S, fm, found, body, lids, eyes, head, art, rec)
            if info['blink']['gap_m']['relief_allowance']:
                info['warnings'].append(f'the painted eyes stand {-info["blink"]["eyes_depth_m"] * 1000:.1f} mm proud of the skin: the '
                                        f'closed lids\' gap limit is {info["blink"]["gap_m"]["limit"] * 1000:.1f} mm')
        lab = mouths.labels(shapes, names)
        info['sheet'] = sheet(body, card, lab, head, os.path.join(tmp, 'mouth-sheet.png'), lids)
        lid_zones = [dict(e, x0=e['x'] - LID_GROW * e['w'] / 2, x1=e['x'] + LID_GROW * e['w'] / 2,
                          z0=e['z'] - LID_GROW * e['h'] / 2, z1=e['z'] + LID_GROW * e['h'] / 2) for e in map(lid_box, eyes or ())] if lids else []
        marks = ([(b, (0.9, 0.1, 0.1))] + [(e, (0.1, 0.3, 0.9)) for e in eyes or ()] + [(zone, (0.1, 0.8, 0.2))]
                 + [(z, (0.7, 0.2, 0.9)) for z in lid_zones] + [(nose, (0.9, 0.6, 0.1))])
        save_png(face_find.front_image(fm['rgb'], fm['hit'], fm['xs'], fm['zs'], marks, step=0.05 if head['w'] > 0.3 else 0.04 if head['w'] > 0.15 else 0.02),
                 os.path.join(tmp, 'face-front.png'), 'face-front')
        failed = reasons(info)
        lid_failed = lid_reasons(info['blink'], info['sheet'])
        if lid_failed:                       # the record never claims a blink that failed: no lids saved, blink none
            mode, lids, lid_imgs = 'none', None, []
            info['blink'].update(mode='none', why='the lids failed: ' + '; '.join(lid_failed), built=True)
        extra = {}
        if moods:
            info['moods'], extra = put_moods(A, S, fm, found, body, eyes, lids, style, art, sk, head, rec, lift, rec['proportions']['bones']['head'][0], hit_mat, w / 16)
            moods = moods_of(style, art, shapes, own, bool(lids))
            weep, info['moods']['tears'] = put_tears(A, S, eyes, style, art, head, rec, lift, rec['proportions']['bones']['head'][0], w / 16) if 'cry' in moods else ({}, {'mode': 'none', 'why': 'it has no mood that cries'})
            extra.update(weep)
            moods = with_tears(moods, weep)
            info['warnings'] += no_tears(moods, info['moods']['tears'])
            info['warnings'] += moods_warnings(moods, imgs_own, info['moods']['brows'].get('why'), lids)
            info['moods']['differs_from_rest'] = moods_sheet(card, lids, extra, moods, head, os.path.join(tmp, 'moods-sheet.png'))
        far = max(info['gap_m'][p] for p, _ in POSES)
        info['checks'] = {'gap_m': {'value': far, 'limit': info['gap_m']['limit'], 'relief_allowance': info['gap_m']['relief_allowance'],
                                    'ok': not too_far(info['gap_m'])},
                          'uncovered': info['uncovered'], 'distinct': info['sheet']['distinct'], 'mouth': 'fail' if failed else 'pass',
                          'lids': 'fail' if lid_failed else 'pass' if lids else None}
        record = dict(rec, proportions=proportions, face=face_record('texture', shapes, every, mode, moods=moods, brows='texture' if 'brows' in extra else 'none'),
                      checks=dict(rec['checks'], mouth='fail' if failed else 'pass'))
        info.update(failed=failed + lid_failed, seconds=round(time.time() - t0, 1))
        pngs = {f'{nm}.png': px for nm, px in zip(every, images)}
        pngs.update({f'lid-{sd}.png': px for sd, px in zip('LR', lid_imgs)})
        faces = [card] + ([lids] if lids else []) + list(extra.values())
        if ext:
            info['card']['corners'] = [[round(c, 6) for c in card.data.vertices[i].co] for i in corner_ids(len(card.data.vertices))]
            for o in faces:
                mount(o, ext, rec['rig'].get('skinning', 'lbs'))
        save(folder, A.cid, n, record, info, saved | set(faces), pngs, clips)
        for f in ('mouth-sheet.png', 'face-front.png') + (('moods-sheet.png',) if moods else ()):
            os.replace(os.path.join(tmp, f), os.path.join(check, f))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for w_ in info['warnings']:
        print(f'FACE {A.cid} v{n} WARN {w_}')
    for k in ('found', 'card', 'gap_m', 'uncovered', 'eyes', 'blink', 'moods', 'sheet', 'checks', 'seconds'):
        if k in info:
            print(f'FACE {k} {json.dumps(info[k], ensure_ascii=False)}')
    print(f'FACE folder {info["folder"]}')
    if ext:
        print(f'FACE {A.cid} v{n} rides {ext["bone"]} (the {rec["rig"]["map"]} bone map\'s head)')
    if eyes and info['eyes']['moved'] and info['eyes']['control']:
        print(f'FACE {A.cid} v{n} control: proportions.eyes moved, so the grey control is stale; re-make it: {info["eyes"]["control"]}')
    allow = info['gap_m']['relief_allowance']
    print(f'FACE {A.cid} v{n} ' + (f'fail {"; ".join(info["failed"])}' if info['failed'] else 'ok texture')
          + f'; blink {mode}' + (f'; moods {" ".join(moods)}, brows {info["moods"]["brows"]["mode"]}' if moods else '') + (f' (relief allowance {allow * 1000:.1f} mm)' if allow else ''))
    return 0


def show_moods(body, mapped, moods, by, said, shapes, head, rec, driven, out, info, weeps=None):
    """a shape-key face's moods measured and shown: moods-sheet.png at out, each in a pause and saying the wide open letter.
    Returns those that hold (a mood that moves nothing, or whose keys the file drives, is left out, and a WARN says so), and
    writes what was found into info. weeps(the poses it cries in, those its mouth takes otherwise): puts the tears on a face that cries (put_tears())"""
    lies = lambda m, talk: kfaces.over(m['brows'], m['lids'], m['talk' if talk else 'mouth'], mix_of(shapes['D' if talk else 'X']))
    far, _ = key_moves(body, mapped, [lies(m, False) for m in moods.values()], [key_zone(head, rec, 'head')] * len(moods)) if moods else ([], [])
    why = mood_faults(moods, far, driven)
    info['moods'] = {'by': by, 'moves_m': dict(zip(moods, far))}
    info['warnings'] += said + [f'no mood "{mood}": {w}' for mood, w in why.items() if w]
    if not moods:
        info['warnings'].append('no moods: none of its shape keys is an expression this knows (mood_happy_mouth and the like, or a mood map\'s: '
                                'tools/blender/facemaps/moods/)')
    held = {mood: m for mood, m in moods.items() if not why[mood]}
    if held:
        weep, info['moods']['tears'] = weeps([lies(held['cry'], talk) for talk in (False, True)], [mix_of(shapes['D']), *(lies(m, True) for mood, m in held.items() if mood != 'cry')]) if weeps and 'cry' in held else ({}, {'mode': 'none', 'why': 'it has no mood that cries'})
        info['warnings'] += no_tears(held, info['moods']['tears'])
        looks = [('rest', {}, None)] + [(mood + (' talking' if talk else ''), lies(m, talk), mood) for mood, m in held.items() for talk in (False, True)]
        key_tiles([*body, *weep.values()], mapped, [p for _, p, _ in looks], [n for n, _, _ in looks], head, out, {}, weep, [m == 'cry' for *_, m in looks])
        return with_tears(held, weep), weep
    return held, {}


def run_keys(A, rec, n, folder, style, body, ext, saved, clips, fmap, keys, info, t0):
    """The shape-key route (#89): the body's own keys mapped by face map fmap (key_face(): a key its mixes name that the
    mesh lacks dropped, with a WARN), the blink its blink keys (key_blink()); measured (key_moves(): each cue's mix and
    the blink against the rest) and shown (key_sheet()); the record's face and checks.mouth written, the .blend saved
    (saved: the body, or on path C, ext, the author's own objects) with every key at 0. Returns the exit code"""
    above = {kb.name: round(kb.value, 4) for o in body for kb in (o.data.shape_keys.key_blocks if o.data.shape_keys else ())
             if kb != o.data.shape_keys.reference_key and kb.value > 0}
    if above:
        info['warnings'].append('shape keys above 0 in the version, put back to 0 (the rest): ' + ', '.join(f'{k} {v:g}' for k, v in above.items()))
    info['keys_at'] = above
    set_keys(body, set(keys), {})                    # every key at 0, the rest (#22 keys the mapped ones)
    shapes, lost, blink = key_face(fmap, keys)
    mode, why_b, warn = key_blink(style, A.no_blink, blink, fmap)
    blink = blink if mode == 'shape_keys' else None
    moods, by, said = key_moods(keys, load_moods())
    mapped = set(keys_named({'shapes': shapes, 'blink_key': blink, 'moods': moods}))
    if lost:
        info['warnings'].append(f'the {fmap["id"]} face map names keys the mesh lacks, left out of its mixes: {", ".join(lost)}')
    if warn:
        info['warnings'].append(warn)
    info['warnings'] += key_clashes(fmap, keys)
    poses = [mix_of(shapes[c]) for c in KEY_ORDER] + ([dict.fromkeys(blink, 1.0)] if blink else [])
    head = head_box(rec, body)
    far, pts = key_moves(body, mapped, poses, [key_zone(head, rec, 'mouth')] * len(KEY_ORDER) + [key_zone(head, rec, 'head')] * bool(blink))
    moves = dict(zip(KEY_ORDER, far))
    blink_at = key_way(body, mapped, poses[-1], key_zone(head, rec, 'head')) if blink else None
    labels = [f'{c} {key_label(shapes[c])}' for c in KEY_ORDER] + (['blink'] if blink else [])
    tmp = os.path.join(folder, f'.face-{os.getpid()}')
    os.makedirs(tmp, exist_ok=True)
    try:
        mouth, eyes = key_sheet(body, mapped, poses, labels, head, os.path.join(tmp, 'mouth-sheet.png'),
                                np.vstack(pts[:len(KEY_ORDER)]), pts[-1] if blink else np.empty((0, 3)))
        shown = {c: round(differ(mouth[k], mouth[0]), 4) if k in mouth and 0 in mouth else None for k, c in enumerate(KEY_ORDER)}
        info.update(preset=fmap['id'], keys={'on_mesh': len(keys), 'mapped': sorted(mapped), 'lost': lost},
                    shapes=shapes, moves_m=moves, sheet={'differs_from_rest': shown, 'mouth_px': list(mouth[0].shape[:2]) if 0 in mouth else None})
        cued, driven = set(keys_named({'shapes': shapes})), key_drivers(body)
        failed = driven_reason('the cues\' keys', sorted(cued & driven)) + key_reasons(shapes, moves, shown)
        if blink:
            info['blink'] = {'mode': 'shape_keys', 'keys': blink, 'moves_m': far[-1],
                             'differs_from_rest': round(differ(eyes[len(KEY_ORDER)], eyes[0]), 4) if len(eyes) == 2 else None}
            lid_failed = driven_reason('the blink\'s keys', sorted(set(blink) & driven)) + key_blink_reasons(info['blink'])
            if lid_failed:                   # the record never claims a blink that failed
                mode, blink = 'none', None
                info['blink'].update(mode='none', why='the blink keys failed: ' + '; '.join(lid_failed))
        else:
            info['blink'], lid_failed = {'mode': 'none', 'why': why_b}, []
        art, hide_at = art_of(style), rec['proportions']['bones']['head'][0]
        boxes = blink_boxes(*blink_at, head['base']) if blink else None

        def weeps(looks, mouths):
            """the tears, on the face as far out as it comes when it cries: its keys at each of looks;
            mouths: the others they may run beside"""
            S = surface(body)

            def posed(p):
                set_keys(body, mapped, p)
                return np.vstack([evaluated(o) for o in body])
            tree = lambda co: BVHTree.FromPolygons(co.tolist(), S['T'].tolist())
            rest, shut, cries = posed({}), posed(dict.fromkeys(blink or (), 1.0)), [posed(p) for p in looks]
            opens = [rest, *cries, *(posed(p) for p in mouths)]
            felt = {k for p in (*looks, *mouths, *map(mix_of, shapes.values()), *(m[part] for m in moods.values() for part in kfaces.PARTS)) for k in p}
            moves = {k: posed({k: 1.0}) for k in sorted(felt)}                  # (a blink's own: the water stays under the lid)
            set_keys(body, mapped, {})
            far, lids = Front([tree(co) for co in (rest, *cries)]), lids_of(boxes, blink_at[1]) if boxes else []
            S.update(still=rest, cry=looks[0], bvh=far, mouths=[(tree(co), co) for co in opens], moves=moves)
            if lids:
                S['cheek'] = cheek_of(S, [((e['x'], head['base'] + 0.7 * e['z0']), (e['w'], 0.5 * e['z0'])) for e in lids], head['y0'])
                S['skin'] = S['rest'] = Skin(S['T'][S['src'] == S['cheek']], cries[0], tree(cries[0]), 0.05 * head['h'])
                lids = rims(lids, rest, shut, cries[0], head['base'])
            return put_tears(A, S, lids, style, art, head, rec, LIFT * float(rec['height']) / 1.70, hide_at, head['w'] * style['face']['mouth_width'] / 16)
        moods, weep = show_moods(body, mapped, moods, by, said, shapes, head, rec, driven, os.path.join(tmp, 'moods-sheet.png'), info, weeps)
        if weep:
            info['moods']['hidden_at'] = list(hide_at)
        for o in weep.values() if ext else ():
            mount(o, ext, rec['rig'].get('skinning', 'lbs'))
        info['checks'] = {'mouth': 'fail' if failed else 'pass', 'blink': 'fail' if lid_failed else 'pass' if blink else None}
        eyes, proportions = boxes if blink else None, rec['proportions']
        info['eyes'] = {'found_by': 'none', 'why': 'no blink of its own on both sides says where the eyes are: proportions.eyes stays', 'kept': proportions['eyes']}
        if eyes:
            try:
                proportions = set_eyes(eyes, 'blink', None, surface(body), head, float(rec['height']), rec, old_info(folder), info, folder, A.film, ext)
            except Refused as e:                     # (a hole where the eyes are: they stay at the head's ratio)
                info['eyes']['why'] = str(e).split(': give')[0]
        record = dict(rec, proportions=proportions, face=face_record('shape_keys', shapes, blink=mode, preset=fmap['id'], blink_key=blink, moods=moods),
                      checks=dict(rec['checks'], mouth='fail' if failed else 'pass'))
        info.update(failed=failed + lid_failed, seconds=round(time.time() - t0, 1))
        save(folder, A.cid, n, record, info, saved | set(weep.values()), {}, clips)
        check = os.path.join(folder, 'check')
        os.replace(os.path.join(tmp, 'mouth-sheet.png'), os.path.join(check, 'mouth-sheet.png'))
        if moods:
            os.replace(os.path.join(tmp, 'moods-sheet.png'), os.path.join(check, 'moods-sheet.png'))
        elif os.path.isfile(os.path.join(check, 'moods-sheet.png')):
            os.remove(os.path.join(check, 'moods-sheet.png'))
        if os.path.isfile(os.path.join(check, 'face-front.png')):   # --again after a texture face: no face map here
            os.remove(os.path.join(check, 'face-front.png'))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for w_ in info['warnings']:
        print(f'FACE {A.cid} v{n} WARN {w_}')
    for k in ('preset', 'keys', 'shapes', 'moves_m', 'blink', 'moods', 'eyes', 'sheet', 'checks', 'seconds'):
        print(f'FACE {k} {json.dumps(info[k], ensure_ascii=False)}')
    print(f'FACE folder {info["folder"]}')
    if info['eyes'].get('moved') and info['eyes']['control']:
        print(f'FACE {A.cid} v{n} control: proportions.eyes moved, so the grey control is stale; re-make it: {info["eyes"]["control"]}')
    print(f'FACE {A.cid} v{n} ' + (f'fail {"; ".join(info["failed"])}' if info['failed'] else f'ok shape_keys {fmap["id"]}') + f'; blink {mode}' + (f'; moods {" ".join(moods)}' if moods else '; no moods'))
    return 0


def measure_lids(blink, S, fm, found, body, lids, eyes, head, art, rec):
    """The lids' measures into blink: closed (hh_blink 1), gap_m as the card's (the eyes' relief allowed: eyes_depth_m)
    and the eyes' feature cells uncovered; open (hh_blink 0), open_m: the farthest vertex from where the basis hides
    them"""
    lids['hh_blink'] = 1
    co = evaluated(lids)
    g = gaps(body, lids, rec)
    depth = [face_find.mouth_depth(fm['P'][..., 1], fm['hit'], found['mask'], fm['xs'], fm['zs'], e) for e in eyes]
    depth = min((d for d in depth if d is not None), default=None)
    g['limit'], g['relief_allowance'] = gap_limit(depth, blink['lids']['pushed_m'], LID_GAP_MOST * float(rec['height']) / 1.70)
    blink['uncovered'] = sum(uncovered(S, fm, found['mask'], e, co, lids, {'x': e['x'], 'z': head['base'] + e['z'], 'base': head['base']},
                                       size, art, head['y0']) for e, size in zip(eyes, blink['lids']['size_m']))
    lids['hh_blink'] = 0
    blink['open_m'] = round(float(np.abs(evaluated(lids) - np.asarray(blink['lids']['hidden_at'], float)).max()), 6)
    blink.update(gap_m=g, eyes_depth_m=depth)


def lid_reasons(blink, sh):
    """Why the lids fail ([] when they pass or there are none): closed, farther from the face than their gap limit,
    vertices with no face behind them, eye cells showing; open, not hidden; the sheet's blink tile like image 0's"""
    if blink['mode'] != 'texture':
        return []
    out, g = [], blink['gap_m']
    far = max(g[p] for p, _ in POSES)
    if far > g['limit']:
        out.append(f'the closed lids are {far * 1000:.1f} mm from the face (limit {g["limit"] * 1000:.1f} mm; at rest, looking and nodding: {g})')
    if blink['lids']['misses']:
        out.append(f'{blink["lids"]["misses"]} of the lids\' vertices have no face behind them (give --eyes)')
    if blink['uncovered']:
        out.append(f'{blink["uncovered"]} cells of the painted eyes show past the closed lids')
    if blink['open_m'] > 1e-5:
        out.append(f'the open lids are not hidden (a vertex {blink["open_m"] * 1000:.1f} mm from the head base): hh_blink does not drive them')
    if sh.get('blink') is not None and sh['blink'] < DISTINCT:
        out.append('the sheet\'s blink looks like the open eyes (hh_blink does not show the lids)')
    return out


def reasons(info):
    """Why checks.mouth fails ([] when it passes): the card farther from the face than gap_m's limit, vertices with no
    face behind them, the card over the eyes, painted-mouth cells uncovered, sheet images that look the same"""
    out = []
    far, limit = max(info['gap_m'][p] for p, _ in POSES), info['gap_m']['limit']
    if too_far(info['gap_m']):
        out.append(f'the card is {far * 1000:.1f} mm from the face (limit {limit * 1000:.1f} mm; at rest, looking and nodding: {info["gap_m"]})')
    if info['card']['misses']:
        out.append(f'{info["card"]["misses"]} of the card\'s vertices have no face behind them (give --mouth-w)')
    if info['card'].get('over_eyes_m'):
        out.append(f'the card covers the lowest {info["card"]["over_eyes_m"] * 1000:.1f} mm of the eyes (give --mouth further down, or a smaller --mouth-w)')
    if info['uncovered']:
        out.append(f'{info["uncovered"]} cells of the painted mouth show past the card')
    if info['sheet']['same']:
        out.append(f'the sheet\'s images {info["sheet"]["same"]} look the same (hh_mouth does not switch the image)')
    return out


def key_reasons(shapes, moves, shown):
    """Why a shape-key checks.mouth fails ([] when it passes): a cue whose mix names keys (not the rest, {}) that move
    the mouth less than MOVED, or whose sheet tile looks like the rest's (X's)"""
    out = []
    still = [c for c in KEY_ORDER[1:] if mix_of(shapes[c]) and moves[c] < MOVED]
    if still:
        out.append(f'the cues {" ".join(still)} move the mouth less than {MOVED * 1000:g} mm (their keys do next to nothing)')
    same = [c for c in KEY_ORDER[1:] if mix_of(shapes[c]) and c not in still and (shown[c] or 0.0) < DISTINCT]
    if same:
        out.append(f'the sheet\'s cues {" ".join(same)} look like the rest (X)')
    return out


def key_blink_reasons(blink):
    """Why the blink keys fail ([] when they pass): they move the eyes less than MOVED, or the sheet's blink looks like
    the rest"""
    if blink['moves_m'] < MOVED:
        return [f'the blink keys move the eyes {blink["moves_m"] * 1000:.2f} mm, under {MOVED * 1000:g} mm']
    if (blink['differs_from_rest'] or 0.0) < DISTINCT:
        return ['the sheet\'s blink looks like the open eyes']
    return []


def save(folder, cid, n, record, info, saved, pngs, clips=()):
    """model.json checked first, then face/<name>.png, the .blend (body and face meshes, images packed), model.json and
    check/face.json; last, any other PNG in face/ removed (the record no longer names it). clips: the file's own on the
    saved meshes' shape keys (rigs.silence()), put back first"""
    path = os.path.join(folder, 'model.json')
    problems = models.problems(record, path)
    if problems:
        raise Refused('the record would have problems: ' + '; '.join(problems))
    faces = os.path.join(folder, 'face')
    if pngs:
        os.makedirs(faces, exist_ok=True)
        for f, px in pngs.items():
            save_png(px, os.path.join(faces, f), 'face-' + f)
    rigs.pack_images(info)
    rigs.replay(clips)
    rigs.write_blend(os.path.join(folder, f'{cid}-model-v{n}.blend'), saved)
    write_json(path + '.part', record)
    os.replace(path + '.part', path)
    for f in (os.listdir(faces) if os.path.isdir(faces) else ()):     # --again: the images no longer named, once
        if f.endswith('.png') and f not in pngs:                       # the record that names them is written
            os.remove(os.path.join(faces, f))
    if os.path.isdir(faces) and not os.listdir(faces):
        os.rmdir(faces)
    write_json(os.path.join(folder, 'check', 'face.json'), info)


def main():
    A = argv()
    try:
        code = run(A)
    except (NoSuch, models.NoModel) as e:
        print(f'FACE {A.cid} {e}', file=sys.stderr); code = 2
    except (Refused, models.ModelError, ValueError) as e:
        print(f'FACE {A.cid} refused: {e}', file=sys.stderr); code = 1
    sys.stdout.flush()
    sys.exit(code)


if __name__ == '__main__':
    main()
