"""Which body a figure has, and the beauty pass's swap. figure(name, height, build, proportions) asks resolve(); the first
that has proportions wins:
  1. proportions= in the scene script (a model.json "proportions" record in metres, or body.from_record()'s);
  2. the film's blender/cast.json pins the tag to a model version whose model.json has "proportions". The grey previz
     uses them too: the figure takes the character's shape, so the blocking and the framing are approved on the body that
     is rendered (a film whose pinned version changes gets a new previz);
  3. the mannequin's.
A pinned model's extents (its version's check/extents.json, tools/blender/rig.py --extents: each bone's thickness, measured
once from the rigged .blend's rest mesh) go into its proportions, so the grey previz and the beauty pass key the same moves
(the lap's hands on the thighs' top); without the file the moves take the grey parts' radii, and the kit says so once.
Height: an explicit height= wins (with proportions it scales the whole fitted body evenly); else the model's height (the
record's head_top for a script's record), else film.json's cast height, else 1.70 m. When the model's height and film.json's
differ by more than 1 cm the kit says so and uses the model's. A film without blender/cast.json is untouched.
In beauty mode (--beauty draft|final) a pinned model is swapped in by bind(): its .blend's meshes are appended, parented to
the figure's armature with an Armature modifier on it, and the grey parts are hidden. The model file's contract (rig paths
A rigid_parts and B auto_weights write it, and path D, auto_weights whose weights came from Meshy through the meshy bone
map, bound exactly as B's): <cid>-model-v<n>.blend beside model.json; its meshes at an identity transform,
in metres at the model's height, in the kit's rest pose (facing -Y, feet on z 0, arms hanging as the kit's); each with
vertex groups named by the kit bones; model.json with its proportions. A pinned model without proportions, a missing
.blend or a mesh with no kit-bone vertex group is refused in beauty mode. There is one armature, built from the model's
proportions, so nothing is copied from one skeleton to another. Its Armature modifier blends linearly, or preserves volume
(dual quaternions) when the model's rig.skinning is "dqs" (paths B's and D's option). An external rig (path C) is refused until
#13 brings its runtime retarget. A rig preview (tools/blender/rig.py --preview: a scratch copy in v<n>/preview/, a record
marked "preview") is never bound: no pin reaches it, model.py refuses its key, and bind() refuses it; only
figure_check.py --preview swaps it in, through swap(). The pin, the model folder and the record's rules are tools/blender/model.py's (its README: Models).
Plain Python but for bind() (bpy): tools/previz/test_cast.py runs resolve() outside Blender. blender/cast.json and each
model.json are read with open(), so a saved build (reuse.py) records them; inputs() gives them to the location's stamp."""
import importlib.util, json, os
from . import body

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXTERNAL = '%s: external rigs are bound by #13\'s bone maps (not yet here)'
PREVIEW = '%s: model %s v%d is a rig preview (rig.py --preview, %s): never cast or bound into a film'
_M = []


class CastError(Exception):
    """A pin the kit cannot follow: one plain line"""


def _model():
    """tools/blender/model.py, the cast list's and the model record's one home (imported once, by its path)"""
    if not _M:
        spec = importlib.util.spec_from_file_location('previz_blender_model', os.path.join(TOOLS, 'blender', 'model.py'))
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); _M.append(m)
    return _M[0]


def cast_path(film): return os.path.join(film.folder, 'blender', 'cast.json')


def pinned(film, key):
    """the model blender/cast.json pins tag key to, as {cid, version, file, dir, data}; None when there is no cast list or
    no pin for it. CastError when the pin cannot be followed"""
    if not os.path.isfile(cast_path(film)): return None
    M = _model()
    try:
        pins = M.cast_list(film.folder)
    except M.ModelError as e:
        raise CastError('blender/cast.json cannot be used:\n%s' % e)
    pin = pins.get(key)
    if pin is None: return None
    cid, v = pin['cid'], int(pin['version']); f = M.version_file(film.folder, cid, v)
    if f is None:
        raise CastError('%s: blender/cast.json pins %s v%d, but the film has no one cast/%s-<name>/model/ folder' % (key, cid, v, cid))
    try:
        data = M.load(f)
    except M.NoModel:
        raise CastError('%s: blender/cast.json pins %s v%d, but %s is not there' % (key, cid, v, os.path.relpath(f, film.folder)))
    except M.ModelError as e:
        raise CastError('%s: the pinned model %s v%d has problems:\n%s' % (key, cid, v, e))
    return dict(cid=cid, version=v, file=f, dir=os.path.dirname(f), data=data)


def resolve(film, key, height=None, proportions=None):
    """{P: the figure's proportions (body units), height: the model's (or the script record's) height or None, model: the
    pinned model (pinned()) or None}. Prints a note when a pinned model has no proportions or no extents, and a WARN when
    its height and film.json's differ by more than 1 cm. CastError for an extents file with problems"""
    if proportions is not None:
        own = isinstance(proportions, dict) and proportions.get('units') == 'body'
        if not own:
            probs = body.check(proportions)
            if probs: raise CastError('%s: proportions= has problems:\n%s' % (key, '\n'.join('proportions.' + p for p in probs)))
        return dict(P=body.proportions(proportions), height=None if own else body.record_height(proportions), model=None)
    pin = pinned(film, key)
    if pin is None: return dict(P=body.MANNEQUIN, height=None, model=None)
    d = pin['data']; mh = d.get('height'); ch = film.character(key).get('height')
    if height is None and mh is not None and ch is not None and abs(float(mh) - float(ch)) > 0.01:
        print('previz kit: WARN %s: model %s v%d is %.2f m, film.json\'s cast says %.2f m: the model\'s' % (key, pin['cid'], pin['version'], mh, ch))
    if d.get('proportions'):
        ef = os.path.join(pin['dir'], _model().EXTENTS); E = read_extents(ef, mh, key) if os.path.isfile(ef) else None
        if E is None:
            print('previz kit: %s: model %s v%d has no %s: the grey parts\' radii (tools/blender/rig.py --extents measures a '
                  'rigged version)' % (key, pin['cid'], pin['version'], _model().EXTENTS))
        return dict(P=body.from_record(d['proportions'], mh, E), height=mh, model=pin)
    print('previz kit: %s: model %s v%d has no proportions: the mannequin\'s' % (key, pin['cid'], pin['version']))
    return dict(P=body.MANNEQUIN, height=mh, model=pin)


def read_extents(path, height=None, key=None):
    """an extents file (rig.py --extents), checked against the model's height; CastError for its problems"""
    try:
        with open(path) as fh: E = json.load(fh)
    except (OSError, ValueError) as e:
        raise CastError('%s%s cannot be read: %s' % (key + ': ' if key else '', path, e))
    probs = body.check_extents(E, height)
    if probs: raise CastError('%s%s has problems:\n%s' % (key + ': ' if key else '', path, '\n'.join('extents.' + p for p in probs)))
    return E


def inputs(film):
    """the files the figures' bodies are read from: blender/cast.json, each pinned model.json and its version's extents file,
    there or not (for the location's stamp: measuring a version changes its figures)"""
    p = cast_path(film)
    if not os.path.isfile(p): return []
    M = _model(); out = [p]
    try:
        pins = M.cast_list(film.folder)
    except M.ModelError:
        return out
    for pin in pins.values():
        try: f = M.version_file(film.folder, pin['cid'], int(pin['version']))
        except (TypeError, KeyError, ValueError): f = None
        if f: out += [f, os.path.join(os.path.dirname(f), M.EXTENTS)]
    return out


def beauty():
    """the beauty pass's level (--beauty draft|final, or --beauty=...), else None"""
    from .core import ARGV, arg
    for a in ARGV:
        if a.startswith('--beauty='): return a.split('=', 1)[1]
    return arg('--beauty')


def rig_kind(key, model):
    """the model's rig kind, when the kit can bind it (rigid_parts, auto_weights); CastError for an external rig, and for
    a rig preview (rig.py --preview: a record marked "preview", which only figure_check.py --preview binds, by swap())"""
    if model['data'].get('preview'): raise CastError(PREVIEW % (key, model['cid'], model['version'], model['data']['preview']))
    kind = (model['data'].get('rig') or {}).get('kind')
    if kind == 'external': raise CastError(EXTERNAL % key)
    return kind


def bind(arm, key, model):
    """the pinned model swapped in for the grey figure: its meshes appended from <cid>-model-v<n>.blend, parented to the
    figure's armature (scaled from the model's metres into body units) and deformed by it; the grey parts hidden"""
    kind = rig_kind(key, model)
    if not model['data'].get('proportions'):
        raise CastError('%s: model %s v%d has no proportions; the beauty pass cannot bind it' % (key, model['cid'], model['version']))
    blend = os.path.join(model['dir'], '%s-model-v%d.blend' % (model['cid'], model['version']))
    if not os.path.isfile(blend): raise CastError('%s: model %s v%d has no %s' % (key, model['cid'], model['version'], os.path.basename(blend)))
    return swap(arm, key, blend, model['data'], '%s v%d' % (model['cid'], model['version']), kind)


def swap(arm, key, blend, data, label, kind):
    """bind()'s swap of a .blend's meshes onto the figure's armature (data: its record, for the height and the skinning;
    label names it in the line). bind() is the film's one way in; figure_check.py --preview calls this alone, for a rig
    preview that bind() refuses"""
    import bpy
    from mathutils import Matrix
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = list(src.objects)
    meshes = [o for o in dst.objects if o is not None and o.type == 'MESH']
    bare = [o.name for o in meshes if not any(g.name in body.BONES for g in o.vertex_groups)]
    if not meshes or bare:
        for o in dst.objects:
            if o is not None: bpy.data.objects.remove(o)
        raise CastError('%s: %s has %s' % (key, os.path.basename(blend), 'no mesh' if not meshes else
                                           'a mesh with no vertex group named by a kit bone (%s)' % ', '.join(bare)))
    k = body.H / float(data.get('height') or body.H)
    for o in meshes:
        bpy.context.collection.objects.link(o)
        for md in [md for md in o.modifiers if md.type == 'ARMATURE']: o.modifiers.remove(md)
        o.name = '%s.model.%s' % (key, o.name); o['character'] = key
        o.parent = arm; o.parent_type = 'OBJECT'; o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_basis = Matrix.Diagonal((k, k, k, 1.0))
        md = o.modifiers.new('Armature', 'ARMATURE'); md.object = arm
        md.use_deform_preserve_volume = (data.get('rig') or {}).get('skinning') == 'dqs'
    for o in dst.objects:
        if o is not None and o.type != 'MESH': bpy.data.objects.remove(o)
    n = 0
    for o in arm.children:
        if o.type == 'MESH' and o.parent_type == 'BONE' and o.name.startswith(key + '-'):
            o.hide_render = True; o.hide_viewport = True; n += 1
    print('previz kit: %s: %s swapped in (%s, %d mesh%s); %d grey parts hidden' % (
        key, label, kind or 'no rig kind', len(meshes), '' if len(meshes) == 1 else 'es', n))
    return meshes
