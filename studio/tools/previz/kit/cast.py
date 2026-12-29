"""Which body a figure has, and the beauty pass's swap. figure(name, height, build, proportions) asks resolve(); the first
that has proportions wins:
  1. proportions= in the scene script (a model.json "proportions" record in metres, or body.from_record()'s);
  2. the film's blender/cast.json pins the tag to a model version whose model.json has "proportions". The grey previz
     uses them too: the figure takes the character's shape, so the blocking and the framing are approved on the body that
     is rendered (a film whose pinned version changes gets a new previz);
  3. the mannequin's.
A pinned model's extents (its version's check/extents.json, tools/blender/rig.py --extents: each bone's thickness, measured
once from the rigged .blend's mesh in the kit's rest pose, an external rig's too) go into its proportions, so the grey
previz and the beauty pass key the same moves (the lap's hands on the thighs' top); without the file the moves take the grey parts' radii, and the kit says so once.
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
(dual quaternions) when the model's rig.skinning is "dqs" (paths B's and D's option).
An external rig (path C, #13: rig.kind external, the model's own humanoid rig) keeps its own skeleton: bind() dispatches by
the kind. swap_rig() (shared with #76's own rigs: no bone-map logic) appends the .blend's <CID>-root Empty, its armature
(rig.armature) and its meshes, parents the root to the figure's armature (its basis diag(k) times the import's N, already
on the root), removes every constraint and driver on the foreign pose bones and hides the grey parts. retarget() then
drives it from the hidden mannequin: the rig's own clip (Meshy's one-frame Armature|clip0|baselayer) unassigned, the rig
posed at check/rig.json's rest_correction and the figure at rest, one Empty per kit bone, riding that bone, at the driven
bone's world matrix in that pose (so the Empty takes up the rolls, the rest poses and the rig's own unmirrored joints),
and on each driven bone a Copy Rotation (world to world) from its Empty, on the hips' a Copy Location too (and on each
bone check/rig.json lists as loose, its kit bone's own bones not carrying it: a Rigify DEF bone hung from a control,
VRoid's twist helpers beside the arms). The meshes face.py added (#106: the
card and the lids, hh_face) are in the root's tree, on the rig's own head bone: swap_rig() brings them as it does the body,
the lids' driver with them. The rig is
registered in RIGGED; run() (kit/output.py) calls bake_all() once per take in beauty mode, after the saved build and
before any mode renders or writes facts: each rig is baked to plain keys over the take (a new action: the file's own is
left as it is), its constraints cleared and its Empties deleted, and the follow measured (follow(): every kit bone's
turn from its rest against its driven bone's from its corrected rest, every FOLLOW_EVERY frames, and the hips' heads),
in one line: previz kit: <KEY>: path C baked <n> frames, follow worst <d> deg (<bone> at <f>), hips <mm> mm; ...
The grey mannequin is never seen in beauty mode: bind() refuses a figure whose grey parts render (mannequin()); they and
the rig's own root, armature and Empties are marked beauty_hidden, which show() and hide_figure() leave hidden. The previz (grey) is untouched: a path C figure is the grey figure in the rig's proportions. A rig preview (tools/blender/rig.py --preview: a scratch copy in v<n>/preview/, a record
marked "preview") is never bound: no pin reaches it, model.py refuses its key, and bind() refuses it; only
figure_check.py --preview swaps it in, through swap(). An own rig (#76: rig.kind own, an animal or a creature with its own skeleton and clips) is never bound onto a mannequin:
resolve() says own, and figure() asks own_figure() for it, through swap_rig() (kit/clips.py plays its clips), in the
previz and in beauty alike. The pin, the model folder and the record's rules are tools/blender/model.py's (its README: Models).
Plain Python but for bind() (bpy): tools/previz/test_cast.py runs resolve() outside Blender. blender/cast.json and each
model.json are read with open(), so a saved build (reuse.py) records them; inputs() gives them to the location's stamp."""
import importlib.util, json, os
from . import body

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREVIEW = '%s: model %s v%d is a rig preview (rig.py --preview, %s): never cast or bound into a film'
RIG_AGAIN = 'import its file again (tools/blender/import_model.py --keep-rig) and rig that version with rig.py --path C'   # (a rigged version is not rigged twice)
_M = []
RIGGED = {}         # key -> {rig, bake: f(key, entry) -> its facts, baked: those facts once baked}: bake_all()'s rigs (path C; #76's own)
FOLLOW_EVERY = 12   # the follow is measured every this many frames of the take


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
    pinned model (pinned()) or None, own: True for an own rig (#76: figure() asks own_figure() for it)}. Prints a note when
    a pinned model has no proportions or no extents, and a WARN when its height and film.json's differ by more than 1 cm.
    CastError for an extents file with problems"""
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
    if (d.get('rig') or {}).get('kind') == 'own': return dict(P=body.MANNEQUIN, height=mh, model=pin, own=True)
    if d.get('proportions'):
        ef = os.path.join(pin['dir'], _model().EXTENTS); E = read_extents(ef, mh, key) if os.path.isfile(ef) else None
        if E is None:
            print('previz kit: %s: model %s v%d has no %s: the grey parts\' radii (tools/blender/rig.py --extents measures a '
                  'rigged version)' % (key, pin['cid'], pin['version'], _model().EXTENTS))
        return dict(P=body.from_record(d['proportions'], mh, E, body.rigid_parts(d), body.own_face(d)), height=mh, model=pin)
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
    there or not (for the location's stamp: measuring a version changes its figures), and an own rig's .blend and
    check/import.json (its clips)"""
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
        if f: out += [f, os.path.join(os.path.dirname(f), M.EXTENTS)] + _own_files(f, pin)
    return out


def _own_files(f, pin):
    """an own rig's .blend and check/import.json beside its model.json f ([] for any other)"""
    try:
        with open(f) as fh: own = (json.load(fh).get('rig') or {}).get('kind') == 'own'
    except (OSError, ValueError):
        return []
    d = os.path.dirname(f)
    return [os.path.join(d, '%s-model-v%d.blend' % (pin['cid'], int(pin['version']))), os.path.join(d, 'check', 'import.json')] if own else []


def beauty():
    """the beauty pass's level (--beauty draft|final, or --beauty=...), else None"""
    from .core import ARGV, arg
    for a in ARGV:
        if a.startswith('--beauty='): return a.split('=', 1)[1]
    return arg('--beauty')


def rig_kind(key, model):
    """the model's rig kind, when the kit can use it (rigid_parts, auto_weights, external, own: own_figure()'s); CastError
    for an external rig without its armature's name and for a rig preview (rig.py --preview: a record marked "preview",
    which only figure_check.py --preview binds, by swap())"""
    if model['data'].get('preview'): raise CastError(PREVIEW % (key, model['cid'], model['version'], model['data']['preview']))
    rig = model['data'].get('rig') or {}
    if rig.get('kind') == 'external' and not rig.get('armature'):
        raise CastError('%s: model %s v%d is an external rig with no rig.armature: %s' % (
            key, model['cid'], model['version'], RIG_AGAIN))
    return rig.get('kind')


def bind(arm, key, model):
    """the pinned model swapped in for the grey figure: its meshes appended from <cid>-model-v<n>.blend, parented to the
    figure's armature (scaled from the model's metres into body units) and deformed by it, or for an external rig its own
    armature driven by the figure's (swap_rig(), retarget()); the grey parts hidden, and refused when any still shows"""
    kind = rig_kind(key, model)
    if kind == 'own': raise CastError('%s: model %s v%d is an own rig: figure() builds it (own_figure()), never bound onto a mannequin' % (key, model['cid'], model['version']))
    if not model['data'].get('proportions'):
        raise CastError('%s: model %s v%d has no proportions; the beauty pass cannot bind it' % (key, model['cid'], model['version']))
    blend = os.path.join(model['dir'], '%s-model-v%d.blend' % (model['cid'], model['version']))
    if not os.path.isfile(blend): raise CastError('%s: model %s v%d has no %s' % (key, model['cid'], model['version'], os.path.basename(blend)))
    label = '%s v%d' % (model['cid'], model['version'])
    if kind == 'external':
        rig = swap_rig(arm, key, blend, model['data'], label)
        retarget(arm, key, rig, model)
        meshes = [o for o in rig.children_recursive if o.type == 'MESH']
    else:
        meshes = swap(arm, key, blend, model['data'], label, kind)
    seen = mannequin(arm, key)
    if seen: raise CastError('%s: the grey mannequin would show in the beauty pass (%s)' % (key, ', '.join(seen[:5])))
    return meshes


def mannequin(arm, key):
    """what of the grey mannequin would render: its grey parts (the meshes riding its bones, named <KEY>-...; [] in a
    clean beauty pass)"""
    return [o.name for o in arm.children if not o.hide_render and o.type == 'MESH' and o.parent_type == 'BONE' and o.name.startswith(key + '-')]


def _hide_grey(arm, key):
    """the grey parts hidden (render and viewport) and marked beauty_hidden (show() and hide_figure() leave them so); how many"""
    n = 0
    for o in arm.children:
        if o.type == 'MESH' and o.parent_type == 'BONE' and o.name.startswith(key + '-'):
            o.hide_render = True; o.hide_viewport = True; o['beauty_hidden'] = True; n += 1
    return n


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
    n = _hide_grey(arm, key); _say_quiet(key, quiet_keys(meshes))
    print('previz kit: %s: %s swapped in (%s, %d mesh%s); %d grey parts hidden' % (
        key, label, kind or 'no rig kind', len(meshes), '' if len(meshes) == 1 else 'es', n))
    return meshes


def swap_rig(arm, key, blend, data, label, kind='external'):
    """bind()'s append of a model that keeps its own rig (path C's external; #76's own rigs): the .blend's <CID>-root Empty,
    its armature (data's rig.armature) and meshes (the root's tree; anything else in the file is left out), renamed <KEY>.root, <KEY>.rig and <KEY>.model.<name>; the root parented
    to the figure's armature, its basis diag(k) (metres to body units) times the import's N (on the root already); every
    constraint and driver on the foreign pose bones removed (a Rigify DEF chain stops following its controls); the clips on
    the meshes' own shape keys off (quiet_keys()); the grey parts hidden. Returns the foreign armature. No bone-map logic:
    retarget() is path C's. kind: the record's; an own rig is the exception: it keeps its constraints
    and drivers (its IK plays its clips), the line saying how many, and any clip on its shape keys (no quiet_keys())"""
    import bpy
    from mathutils import Matrix
    name = (data.get('rig') or {}).get('armature')
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        names = list(src.objects); dst.objects = list(names)   # (a list of its own: the load fills it with the objects)
    objs = [o for o in dst.objects if o is not None]
    rig = next((o for n_, o in zip(names, dst.objects) if n_ == name and o is not None and o.type == 'ARMATURE'), None)
    if rig is None or rig.parent is None or rig.parent.type != 'EMPTY' or rig.parent.parent is not None:
        for o in objs: bpy.data.objects.remove(o)
        raise CastError('%s: %s has no armature %s under a root Empty (%s writes it)' % (
            key, os.path.basename(blend), name, 'tools/blender/import_model.py --own' if kind == 'own' else 'tools/blender/rig.py --path C'))
    root = rig.parent; keep = [root] + list(root.children_recursive)
    for o in objs:
        if o not in keep: bpy.data.objects.remove(o)          # what the file holds besides the root's tree, as swap() does
    for o in keep: bpy.context.collection.objects.link(o)
    meshes = [o for o in keep if o.type == 'MESH']
    for o in meshes: o.name = '%s.model.%s' % (key, o.name); o['character'] = key
    for o in meshes:
        if o.get('hh_off'): o.hide_render = o.hide_viewport = True          # (off till a scene shows it, however the file was saved)
    root.name, rig.name = key + '.root', key + '.rig'
    k = body.H / float(data.get('height') or body.H)
    N = root.matrix_basis.copy()
    root.parent = arm; root.parent_type = 'OBJECT'; root.matrix_parent_inverse = Matrix.Identity(4)
    root.matrix_basis = Matrix.Diagonal((k, k, k, 1.0)) @ N
    root.hide_render = rig.hide_render = True; rig.hide_viewport = False; rig.data.pose_position = 'POSE'
    root['beauty_hidden'] = rig['beauty_hidden'] = True
    ad = rig.animation_data
    if kind == 'own':                   # its own IK and drivers play its clips: kept
        n = sum(len(pb.constraints) for pb in rig.pose.bones) + (len([d for d in ad.drivers if d.data_path.startswith('pose.bones')]) if ad else 0)
    else:
        n = loosen(rig); _say_quiet(key, quiet_keys(meshes))
    g = _hide_grey(arm, key)
    print('previz kit: %s: %s swapped in (%s, its own rig %s, %d bones, %d mesh%s); %d grey parts hidden; %d of its own '
          'constraints and drivers %s' % (key, label, kind, name, len(rig.pose.bones), len(meshes), '' if len(meshes) == 1 else 'es', g, n,
                                          'kept' if kind == 'own' else 'removed'))
    return rig


def worn(meshes, name, key, face=()):
    """(those of a character's meshes that are of the material called name (Blender's own .001 aside), the other materials that go along with them).
    CastError when none is, with the names there are, or when one is of the face (face.py's own mesh, or one of the shape keys face moves it): that is no thing to take off"""
    own = lambda o: {m.name.rpartition('.')[0] if m.name[-4:-3] == '.' and m.name[-3:].isdigit() else m.name for m in o.data.materials if m}
    def moved(o):
        ks = o.data.shape_keys
        return bool(ks) and any(k.name in face and k != ks.reference_key and _apart(k, ks.reference_key) for k in ks.key_blocks)
    out = [o for o in meshes if name in own(o)]
    if not out: raise CastError('%s wears nothing called %s: its model has %s' % (key, name, ', '.join(sorted(set().union(*map(own, meshes)))) or 'no materials'))
    if any(o.get('hh_face') or moved(o) for o in out): raise CastError('%s of %s is a part of its face, with %s: that cannot be hidden' % (name, key, ', '.join(sorted(set().union(*map(own, out)) - {name})) or 'the mouth'))
    return out, sorted(set().union(*map(own, out)) - {name})


def _apart(key, rest):
    """whether a shape key moves any point of its mesh by more than a hundredth of a millimetre (a file may give every mesh every key)"""
    import numpy as np
    a, b = (np.empty(3 * len(k.data), np.float32) for k in (key, rest)); key.data.foreach_get('co', a); rest.data.foreach_get('co', b); return bool(np.abs(a - b).max(initial=0) > 1e-5)


def face_keys(data):
    """the names of the shape keys a model's face speaks, blinks and feels with, in its record"""
    def names(x): return {x} if isinstance(x, str) else set().union(*map(names, x)) if isinstance(x, (list, tuple)) else set(x).union(*(names(v) for v in x.values() if isinstance(v, (dict, list)))) if isinstance(x, dict) else set()
    f = data.get('face') or {}; return set().union(*(names(v) for v in (f.get('shapes') or {}).values()), names(f.get('blink_key') or ()), *(names(m.get(k) or {}) for m in (f.get('moods') or {}).values() for k in ('brows', 'lids', 'mouth', 'talk')))


def there_first(objs, keyed, show):
    """what may come off or on later is as the model has it from the first frame, there or off (hh_off): a lone key holds backwards too, and would take it away from the start. keyed(o): has it a key"""
    for o in objs:
        if not keyed(o): show(o, 0.0, not o.get('hh_off'))
    return objs


def seen(own, body):
    """[(frame, there or not)] of a thing a character has on: own, {frame: on} as a scene shows and hides the thing itself (off before the first), and body, {frame: on} as it
    shows and hides who has it (before the first as at it: a lone key holds backwards). It is there when both are, in whatever order the script says so"""
    last = lambda keys, f, before: next((keys[k] for k in sorted(keys, reverse=True) if k <= f), before)
    return [(f, bool(last(own, f, False) and last(body, f, body[min(body)] if body else True))) for f in sorted({1, *own, *body})]


def hand_keys(holds):
    """{shape: [(s, value), ...]} of a hand's shapes: holds [(shape, t0, t1, over)] as the script asks for them, where two overlap the later call's. Each comes over the
    `over` seconds before its t0 and goes over those after its t1; where the next one follows sooner, one goes as the other comes, and the same shape again just stays"""
    line = []
    for h in holds:
        cut = [(s, a, b, o) for s, u, v, o in line for a, b in ((u, min(v, h[1])), (max(u, h[2]), v)) if b - a > 1e-6]; line = sorted(cut + [tuple(h)], key=lambda q: q[1])
    whole = []
    for s, a, b, o in line:
        if whole and whole[-1][0] == s and a - whole[-1][2] <= 2 * o + 1e-6: whole[-1] = (s, whole[-1][1], b, o)
        else: whole.append((s, a, b, o))
    out = {}
    for i, (s, a, b, o) in enumerate(whole):
        n = whole[i + 1] if i + 1 < len(whole) else None; soon = n and n[1] - b < o + n[3]; go = (max(a, n[1] - n[3]), n[1]) if soon else (b, b + o)
        out.setdefault(s, []).extend([(a - o, 0.0), (a, 1.0), (go[0], 1.0), (go[1], 0.0)])
    return out


def quiet_keys(meshes):
    """the author's own clips on these meshes' shape keys off (action, NLA): the scene plays the character, and a clip would
    play over it and over a face's keys (#22). Those keys at 0, the rest (their values may be a frame of the clip's); a driver
    stays (face.py's lids). The names of the clips, or their meshes'"""
    out = []
    for o in meshes:
        ks = o.data.shape_keys; ad = ks.animation_data if ks else None
        if ad is None or (ad.action is None and not len(ad.nla_tracks)): continue
        out.append(ad.action.name if ad.action else o.name)
        ad.action = None; ad.use_nla = False
        for kb in ks.key_blocks:
            if kb != ks.reference_key: kb.value = 0.0
    return out


def _say_quiet(key, clips):
    if clips: print('previz kit: %s: the clips on its own shape keys are not played (%s)' % (key, ', '.join(clips)))


def loosen(rig):
    """every constraint and driver on a foreign rig's pose bones removed (a Rigify DEF chain stops following its controls);
    how many"""
    n = 0; ad = rig.animation_data
    for pb in rig.pose.bones:
        for c in list(pb.constraints): pb.constraints.remove(c); n += 1
    for d in [d for d in ad.drivers if d.data_path.startswith('pose.bones')] if ad else []: ad.drivers.remove(d); n += 1
    return n


def own_facts(key, model):
    """an own rig's clip facts: check/import.json's rig.actions ({action: {frames, fps, slot, cycle_frames, cycle_seconds,
    ...}}, import_model.py --own); CastError without them, or without an action the clip table names"""
    p = os.path.join(model['dir'], 'check', 'import.json'); label = '%s: model %s v%d' % (key, model['cid'], model['version'])
    try:
        with open(p) as fh: acts = (json.load(fh).get('rig') or {}).get('actions') or {}
    except (OSError, ValueError) as e:
        raise CastError('%s: check/import.json cannot be read (%s): import it again with tools/blender/import_model.py --own' % (label, e))
    miss = sorted({c['action'] for c in model['data']['rig']['clips'].values()} - set(acts))
    if miss: raise CastError('%s: check/import.json has no facts for %s: import it again with tools/blender/import_model.py --own' % (label, ', '.join(miss)))
    return acts


def own_figure(key, model, height):
    """an own rig's figure (#76, story 76b): a kit Empty named key, scaled height / 1.70 as a humanoid's armature, with
    the version's <CID>-root, armature and meshes under it (swap_rig(): the root's basis diag(1.70 / model height) times
    the import's N, so the model stands at height); the clip table's actions appended (copies, <KEY>.<action>; a loop
    whose loop point is a frame after its last closed there, close_loop()), the
    armature's NLA on and empty. In the previz (no --beauty) every material of its meshes is the kit's grey('figure'),
    one whose name says eye grey('eye'); in beauty its own. Returns (root, armature, {verb: action}, the clip facts)"""
    import bpy
    rig_kind(key, model)
    blend = os.path.join(model['dir'], '%s-model-v%d.blend' % (model['cid'], model['version']))
    if not os.path.isfile(blend): raise CastError('%s: model %s v%d has no %s' % (key, model['cid'], model['version'], os.path.basename(blend)))
    facts = own_facts(key, model); clips = model['data']['rig']['clips']
    root = bpy.data.objects.new(key, None); bpy.context.collection.objects.link(root); root.empty_display_size = 0.1
    root['character'] = key; s = float(height) / body.H; root.scale = (s, s, s)
    rig = swap_rig(root, key, blend, model['data'], '%s v%d' % (model['cid'], model['version']), kind='own')
    want = sorted({c['action'] for c in clips.values()})
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        miss = sorted(set(want) - set(src.actions)); dst.actions = [a for a in want if a in src.actions]
    if miss: raise CastError('%s: %s has no action %s (its clip table names it)' % (key, os.path.basename(blend), ', '.join(miss)))
    got = dict(zip(want, dst.actions))
    for a, act in got.items():
        act.name = '%s.%s' % (key, a); act.use_fake_user = True    # (a clip the scene never plays is kept in a saved build too)
        f = facts[a]
        if f.get('loop_point') == 'after' and f.get('cycle_frames'): close_loop(act, f['frames'][0], f['frames'][0] + f['cycle_frames'])
    ad = rig.animation_data or rig.animation_data_create(); ad.action = None; ad.use_nla = True
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    if not beauty():
        from .core import grey
        for o in [o for o in root.children_recursive if o.type == 'MESH']:
            for sl in o.material_slots:
                sl.material = grey('eye') if sl.material is not None and 'eye' in sl.material.name.lower() else grey('figure')
            if not o.material_slots: o.data.materials.append(grey('figure'))
    return root, rig, {v: got[c['action']] for v, c in clips.items()}, facts


def action_curves(act):
    """every F-curve of an action: Blender 5's slotted layers' channel bags, else the legacy list"""
    try: return list(act.fcurves)
    except AttributeError: pass
    return [fc for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]


def close_loop(act, a0, at):
    """a loop whose loop point is a frame after its last (check/import.json loop_point after): a key at its loop point
    on every curve, holding the first frame's value, so a strip repeating to there turns back to the first pose instead
    of holding the last frame for one (a stall a cycle). On the appended copy only; the model file is never edited"""
    for fc in action_curves(act):
        if not fc.keyframe_points or fc.keyframe_points[-1].co[0] >= at - 1e-6: continue
        # (the new key takes the default interpolation and auto handles; update() then sorts the keys and recalculates the
        # handles, of the last key before it too, so the curve's shape between the last frame and the loop point changes:
        # only that one frame's span, which the strip never held before)
        fc.keyframe_points.insert(at, fc.evaluate(a0), options={'FAST'})
        fc.update()


def rest_correction(key, model):
    """check/rig.json's rest_correction ({kit bone: {bone, quaternion, deg}}, rig.py --path C), every kit bone's; CastError
    without it"""
    p = os.path.join(model['dir'], 'check', 'rig.json')
    try:
        with open(p) as fh: rc = json.load(fh).get('rest_correction') or {}
    except (OSError, ValueError) as e:
        raise CastError('%s: model %s v%d: check/rig.json cannot be read (%s): %s' % (key, model['cid'], model['version'], e, RIG_AGAIN))
    miss = [b for b in body.BONES if not (rc.get(b) or {}).get('bone') or len((rc.get(b) or {}).get('quaternion') or ()) != 4]
    if miss:
        raise CastError('%s: model %s v%d: check/rig.json\'s rest_correction has no %s: %s' % (
            key, model['cid'], model['version'], ', '.join(miss), RIG_AGAIN))
    bones = [c['bone'] for c in rc.values()]; twice = sorted({b for b in bones if bones.count(b) > 1})
    if twice:
        raise CastError('%s: model %s v%d: check/rig.json\'s rest_correction drives %s from two kit bones: one rig bone takes one '
                        'kit bone\'s turn (fix the bone map\'s drive, then %s)' % (key, model['cid'], model['version'], ', '.join(twice), RIG_AGAIN))
    return rc


def drives(rc):
    """(drive, loose, carry) from rest_correction()'s record: {kit bone: its driven bone}; {kit bone: {each of its loose
    bones: its quaternion}} (rig.py --path C: those its own bones do not carry; a record made before #13 story 13c has
    none, and its hips' driven bone is the one); {rig bone: its kit bone} for every driven and loose bone (the bones the
    rig's others ride). Plain Python (tools/previz/test_cast.py)"""
    drive = {k: rc[k]['bone'] for k in body.BONES}
    loose = {k: rc[k].get('loose', {drive[k]: rc[k]['quaternion']} if k == 'hips' else {}) for k in body.BONES}
    carry = dict({b: k for k, bs in loose.items() for b in bs}, **{d: k for k, d in drive.items()})
    return drive, loose, carry


def kit_of(carry, parents):
    """{each of a foreign rig's bones (parents: {bone: its parent or None}): the kit bone it rides in a scene}: its own when
    it is driven or loose (drives()' carry), else its nearest such parent's (a finger the hand's, a twist bone its limb's,
    hair the head's, a skirt bone the hips'). A bone that rides none stays at rest under the figure's root, as the hips do:
    the hips'. The kit bone its weights count for (rig.py --extents, figure_check.py's measures by bone). Plain Python
    (tools/previz/test_cast.py)"""
    out = {}
    for b in parents:
        a = b
        while a is not None and a not in carry: a = parents.get(a)
        out[b] = 'hips' if a is None else carry[a]
    return out


def pose_corrected(key, rig, rc, model):
    """a foreign rig posed at rc (rest_correction()'s: the kit's rest pose): its own clip unassigned, its NLA off, its pose
    cleared, each driven and loose bone turned. Its own constraints are off already (loosen()). Returns drives()'
    (drive, loose, carry); CastError when the rig lacks one of the bones"""
    from mathutils import Matrix, Quaternion
    drive, loose, carry = drives(rc)
    miss = sorted(({c['bone'] for c in rc.values()} | {b for bs in loose.values() for b in bs}) - set(rig.pose.bones.keys()))
    if miss: raise CastError('%s: model %s v%d\'s rig has no bone %s (check/rig.json\'s rest_correction names it)' % (key, model['cid'], model['version'], ', '.join(miss)))
    if rig.animation_data: rig.animation_data.action = None; rig.animation_data.use_nla = False   # (its clips, as NLA strips too)
    for pb in rig.pose.bones: pb.matrix_basis = Matrix.Identity(4)
    for b, q in [(c['bone'], c['quaternion']) for c in rc.values()] + [(b, q) for bs in loose.values() for b, q in bs.items()]:
        pb = rig.pose.bones[b]; pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Quaternion(q)
    return drive, loose, carry


def _rot(M):
    """a world matrix's rotation, as a 3x3 list (its scale taken out)"""
    return [list(r) for r in M.to_3x3().normalized()]


def retarget(arm, key, rig, model):
    """path C's drive (#13): the foreign rig follows the hidden mannequin. Its own clip unassigned (Meshy's one-frame
    Armature|clip0|baselayer keys every bone and would fight the constraints), its NLA off and its pose cleared; then, with the rig at
    its rest correction and the figure at rest, for each kit bone an Empty riding it at its driven bone's world matrix in
    that pose, a Copy Rotation (world to world) from it on the driven bone, and on the hips' a Copy Location. A bone
    rest_correction lists as loose (rig.py: no other bone of the map carries it, as a Rigify DEF bone hung from an ORG
    bone whose constraints swap_rig() removed; a twist helper beside the arm) is posed at its own rest correction and
    placed from the kit too: a driven one gets the Copy Location as well, another one an Empty of its own on its kit
    bone and both. Registers the rig in RIGGED (bake_all() bakes it per take)"""
    import bpy
    from mathutils import Matrix
    drive, loose, carry = pose_corrected(key, rig, rest_correction(key, model), model)
    pos = arm.data.pose_position; arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    empties = []; K0, F0 = [], []

    def ride(name, k, pb, kinds):
        """an Empty riding kit bone k at pb's world matrix now, and pb's constraints from it (world to world)"""
        b = arm.data.bones[k]; K = arm.matrix_world @ b.matrix_local; W = rig.matrix_world @ pb.matrix
        e = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(e)
        e.empty_display_size = 0.03; e.hide_render = True; e['beauty_hidden'] = True
        e.parent = arm; e.parent_type = 'BONE'; e.parent_bone = k
        e.matrix_parent_inverse = (K @ Matrix.Translation((0, b.length, 0))).inverted(); e.matrix_basis = W
        for kind in kinds:
            c = pb.constraints.new(kind); c.name = 'kit %s' % k; c.target = e; c.owner_space = c.target_space = 'WORLD'
        empties.append(e)
        return K, W
    for k in body.BONES:
        K, W = ride('%s-drive-%s' % (key, k), k, rig.pose.bones[drive[k]],
                    ('COPY_ROTATION',) + (('COPY_LOCATION',) if k == 'hips' or drive[k] in loose[k] else ()))
        K0.append(_rot(K)); F0.append(_rot(W))
        if k == 'head': head0 = arm.matrix_world.inverted() @ W     # where a face stands, in the figure's space (figure_check.py)
        for b in [b for b in loose[k] if b != drive[k]]:    # a bone of the kit bone's its own bones do not carry
            ride('%s-carry-%s' % (key, b), k, rig.pose.bones[b], ('COPY_ROTATION', 'COPY_LOCATION'))
    hips = (arm.matrix_world @ arm.data.bones['hips'].head_local - rig.matrix_world @ rig.pose.bones[drive['hips']].head).length
    arm.data.pose_position = pos
    bpy.context.view_layer.update()
    rides = kit_of(carry, {b.name: b.parent.name if b.parent else None for b in rig.data.bones})
    rig['kit_of'] = json.dumps(rides)        # for whoever opens the .blend (tools/blender/take_check.py)
    RIGGED[key] = dict(rig=rig, arm=arm, bake=_bake_external, drive=drive, empties=empties, K0=K0, F0=F0, kit_of=rides, head0=head0, baked=None,
                       trails=(model['data'].get('rig') or {}).get('trails'))
    print('previz kit: %s: path C drives %s by %d Empties on the kit\'s bones (its hips %.1f mm from the kit\'s at rest)' % (
        key, rig.name, len(empties), hips * 1000))


def follow(K, K0, F, F0):
    """degrees each driven bone's turn is off its kit bone's: K (samples, bones, 3, 3) the kit bones' world rotations, K0
    (bones, 3, 3) theirs at rest; F, F0 the driven bones' and theirs at the rest correction. The angle between K.K0^-1 and
    F.F0^-1, (samples, bones). Plain numpy (tools/previz/test_cast.py)"""
    import numpy as np
    T = lambda a: np.swapaxes(np.asarray(a, float), -1, -2)
    d = (np.asarray(K, float) @ T(K0)) @ T(np.asarray(F, float) @ T(F0))
    return np.degrees(np.arccos(np.clip((np.trace(d, axis1=-2, axis2=-1) - 1) / 2, -1.0, 1.0)))


def _before_bake():
    """the spot for the style's animation feel on the kit's keys (#19), before any rig is baked: nothing yet"""


def bake_all():
    """beauty mode, once per take (run()): each rig in RIGGED baked by its own bake (path C: _bake_external), once. A WARN
    when an armature carries path C's "kit <bone>" constraints but nothing registered it (a scene that came from a saved
    file: its rig would play live, unbaked)"""
    if not RIGGED:
        import bpy
        left = [o.name for o in bpy.data.objects if o.type == 'ARMATURE' and any(c.name.startswith('kit ') for pb in o.pose.bones for c in pb.constraints)]
        if left: print('previz kit: WARN %s carry path C\'s kit constraints, but no bind registered them: not baked' % ', '.join(left))
        return
    _before_bake()
    for key, r in RIGGED.items():
        if r['baked'] is None:
            r['baked'] = r['bake'](key, r)
            if r.get('trails'): _move_along(key, r)


def _move_along(key, r):
    """the ears and the tail of a baked rig, keyed over what the bake left them (kit/trails.py), and one line about them"""
    from . import moods, trails
    from .core import S
    n = S.sc.frame_end - S.sc.frame_start + 1; got = trails.play(key, r, r['trails'], S.gen, S.fps, moods.frames_of(moods.written(S.sc), key, S.fps, n))
    if got:
        r['baked']['trails'] = got
        print('previz kit: %s: %s move along by themselves (%d bones), at most %.1f degrees from one frame to the next, %.1f mm too deep in the body or the floor' % (key, ', '.join(got['chains']), got['bones'], got['fastest_deg'], got['deepest_mm']))


def _bake_external(key, r):
    """path C's bake: the rig's pose keyed every frame of the take from what it shows (pose channels only, the keys digest
    over them; a new action: the file's own is left untouched), its constraints cleared, its Empties deleted, then the follow measured every FOLLOW_EVERY frames and
    printed. Returns {frames, worst_deg, bone, frame, hips_m, hips_frame, constraints_left, keys}"""
    import bpy, hashlib
    from .core import S, fcurves
    rig, arm, drive = r['rig'], r['arm'], r['drive']; sc = S.sc; f0, f1 = sc.frame_start, sc.frame_end
    vl = bpy.context.view_layer; was = vl.objects.active
    for o in list(bpy.context.selected_objects): o.select_set(False)
    vl.objects.active = rig; rig.select_set(True)
    try:
        bpy.ops.object.mode_set(mode='POSE')
        bpy.ops.nla.bake(frame_start=f0, frame_end=f1, step=1, only_selected=False, visual_keying=True, clear_constraints=True,
                         use_current_action=False, bake_types={'POSE'}, channel_types={'LOCATION', 'ROTATION', 'SCALE', 'BBONE'})
        # (no PROPS: the rig object's own custom properties, beauty_hidden, are not the pose's and stay unkeyed)
        bpy.ops.object.mode_set(mode='OBJECT')
    except RuntimeError as e:
        import sys
        sys.exit('previz kit: %s: path C\'s bake of %s failed (%s)' % (key, rig.name, (str(e).strip().splitlines() or ['no reason given'])[-1]))
    rig.select_set(False); vl.objects.active = was
    for e in r['empties']: bpy.data.objects.remove(e)
    r['empties'] = []
    left = sum(len(pb.constraints) for pb in rig.pose.bones)
    h = hashlib.sha1()
    for fc in sorted((fc for fc in fcurves(rig) if fc.data_path.startswith('pose.bones')), key=lambda fc: (fc.data_path, fc.array_index)):
        h.update(('%s%d' % (fc.data_path, fc.array_index)).encode())
        for kp in fc.keyframe_points: h.update(('%.5f %.5f;' % tuple(kp.co)).encode())
    frames = list(range(f0, f1 + 1, FOLLOW_EVERY)); K, F, hips = [], [], []
    for fr in frames:
        sc.frame_set(fr)
        K.append([_rot(arm.matrix_world @ arm.pose.bones[k].matrix) for k in body.BONES])
        F.append([_rot(rig.matrix_world @ rig.pose.bones[drive[k]].matrix) for k in body.BONES])
        hips.append((arm.matrix_world @ arm.pose.bones['hips'].head - rig.matrix_world @ rig.pose.bones[drive['hips']].head).length)
    d = follow(K, r['K0'], F, r['F0']); i, j = divmod(int(d.argmax()), d.shape[1]); hi = max(range(len(hips)), key=hips.__getitem__)
    out = dict(frames=f1 - f0 + 1, every=FOLLOW_EVERY, worst_deg=round(float(d[i, j]), 3), bone=list(body.BONES)[j], frame=frames[i],
               hips_m=round(hips[hi], 5), hips_frame=frames[hi], constraints_left=left, keys=h.hexdigest()[:12])
    print('previz kit: %s: path C baked %d frames, follow worst %.2f deg (%s at %d), hips %.1f mm at most (at %d); %d constraints '
          'left, Empties deleted; keys %s' % (key, out['frames'], out['worst_deg'], out['bone'], out['frame'], out['hips_m'] * 1000,
                                               out['hips_frame'], left, out['keys']))
    return out
