"""Plain grey mannequins: one neutral body (a nose, a brow and two dark eyes so the face direction reads, no hair, costume or
colour; the limbs are capsules, round at both ends, so no flat cap shows at a joint in a close shot), scaled
to each character's height from the cast, rigged and posed as before: stand, sit, kneel, lie, walk, turn, hands, head.
Local body coords (for tgt): rest pose faces -Y, the figure's left = +X, feet on z 0, in 1.70 m body units (a taller figure
is the same rig scaled). The hand target is where the FINGERTIPS go, the foot target the ANKLE (z 0.09 standing). Poles:
elbow.L/R (default behind, (+-0.45, 0.35, 1.05)), knee.L/R (in front). Root rotation z = facing + 90.
Spine/neck/head: rx + bends forward / nods down, ry + turns to the figure's left.
A figure with proportions (a character's fitted joints, kit/body.py) is built on its own skeleton, and every helper takes
its lengths from them (body.map() moves the mannequin's numbers onto it); the mannequin's numbers above are then its own.
An own rig (#76: model.json rig.kind own, an animal or a creature with its own skeleton and clips) or its stand-in is no
mannequin: figure() builds it through kit/clips.py, and each helper below hands it to clips.py at its top, which plays its
clips (a humanoid's moves are refused there with one line); the humanoid code is untouched."""
import bpy, itertools, json, math, os, random, sys
import numpy as np
from mathutils import Vector, Matrix, Euler
from .core import S, F, sec, mat, grey, box, cyl, ell, seg, empty, fcurve, fcurves, k
from . import body
from .film import person
from .body import BONES, LEG, THIGH_R, HANDS, BODY   # the mannequin's (rig_fit.py reads kf.BONES); HANDS: the hand presets

FIGS = {}
def _reset(): FIGS.clear(); PROBES.clear()


def _hand(n, s, m):
    h, t = Vector(BONES['hand.' + s][0]), Vector(BONES['hand.' + s][1]); d = (t - h).normalized(); sx = 1 if s == 'L' else -1
    P = [ell(n + '-palm' + s, h + d * 0.05, (0.014, 0.042, 0.05), m)]
    for k_, oy in enumerate((-0.026, -0.009, 0.008, 0.024)):
        ln = 0.075 - 0.012 * abs(k_ - 1.4)
        P.append(seg('%s-finger%s%d' % (n, s, k_), h + d * 0.085 + Vector((0, oy, 0)), h + d * (0.085 + ln) + Vector((0, oy, 0)), 0.0085, m))
    P.append(seg(n + '-thumb' + s, h + d * 0.03 + Vector((0, -0.035, 0)), h + d * 0.08 + Vector((-sx * 0.012, -0.065, 0)), 0.0095, m))
    return [('hand.' + s, o) for o in P]


def figure(name, height=None, build=None, proportions=None, own=False, size=None):
    """A rigged plain grey mannequin for cast member `name` (its key in film.json's cast; height from there, else `height`,
    else 1.70 m). Returns (arm, T): T holds the IK targets 'hand.L/R' (fingertips), 'foot.L/R' (ankles) and the poles
    'elbow.L/R', 'knee.L/R', in local body coords. Every helper takes the figure as its name, the armature or the tuple.
    build = (wide, deep): a broader or slighter body (1 = the plain one): the torso and limbs thicker or thinner, the skeleton
    and the head as they are. Never scale the armature in x or y for this: the limbs shear and tear at the shoulders and
    elbows in close shots (run() turns such a scale into a build and says so).
    proportions: the character's own body (model.json's "proportions" record, metres, or body.from_record()'s): the
    skeleton and the grey parts take its shape and every helper its lengths. Else the film's pinned model's (blender/cast.json),
    else the mannequin's; kit/cast.py has the order. With proportions, `height` scales the whole fitted body evenly.
    A pinned own rig (rig.kind own) is built by kit/clips.py: its own armature and mesh, playing its clips, (root, {}).
    own=True, size=(length, width, height) m: a stand-in from those bounds while no model is pinned (clips.stand_in)."""
    key = _tag(name, 'figure()'); key = key if key in S.film.cast or key in S.film.pins else str(name).strip().upper(); cast = S.film.character(key)
    if key in FIGS:            # already there: loaded from the location's shared file (location()), never built twice
        f = FIGS[key]
        if height is not None and abs(float(height) - f['height']) > 0.005:
            print('previz kit: %s comes from the shared file at %.2f m; the %.2f m asked here is ignored (change it in the '
                  'location\'s people file)' % (key, f['height'], float(height)))
        return f['arm'], f['T']
    from . import cast as _cast
    try: fit = _cast.resolve(S.film, key, height, proportions)
    except _cast.CastError as e: sys.exit('previz kit: %s' % e)
    if own or fit.get('own'): return _clips.figure(key, fit, height, own, size)
    P = fit['P']
    h = float(height or fit['height'] or cast.get('height') or 1.70)
    if not cast and height is None and fit['height'] is None: print('previz kit: %s is not in the film cast; %.2f m' % (key, h))
    m = grey('figure'); B = BONES; R_ = BODY; FB = body.bones(P); mq = body.is_mannequin(P)
    ad = bpy.data.armatures.new(key); arm = bpy.data.objects.new(key, ad); bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
    for b_, (hd, tl, p) in FB.items():
        e = ad.edit_bones.new(b_); e.head = hd; e.tail = tl; e.roll = 0
        if p: e.parent = ad.edit_bones[p]; e.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT'); bpy.context.view_layer.update()
    def att(o, bone):
        M_ = arm.matrix_world @ arm.pose.bones[bone].matrix @ Matrix.Translation((0, arm.pose.bones[bone].bone.length, 0))
        o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = bone; o.matrix_parent_inverse = M_.inverted()
    n = key
    parts = [('head', ell(n + '-skull', (0, 0.01, 1.59), (0.08, 0.095, 0.105), m)), ('head', ell(n + '-face', (0, -0.04, 1.555), (0.068, 0.06, 0.085), m)),
             ('head', ell(n + '-jaw', (0, -0.035, 1.51), (0.058, 0.062, 0.05), m)), ('head', ell(n + '-chin', (0, -0.08, 1.478), (0.022, 0.016, 0.016), m)),
             ('head', ell(n + '-nose', (0, -0.096, 1.558), (0.011, 0.02, 0.024), m)), ('head', ell(n + '-brow', (0, -0.078, 1.603), (0.056, 0.018, 0.012), m)),
             # two dark eyes: where a figure looks is plain in every panel; they keep their dark
             # grey in --grey
             ('head', ell(n + '-eyeL', (0.029, -0.089, 1.577), (0.011, 0.008, 0.009), grey('eye'), seg_=12)),
             ('head', ell(n + '-eyeR', (-0.029, -0.089, 1.577), (0.011, 0.008, 0.009), grey('eye'), seg_=12)),
             ('neck', seg(n + '-neck', (0, 0.005, 1.37), (0, 0.005, 1.49), R_['neck'], m)),
             ('spine', ell(n + '-chest', (0, 0, 1.26), R_['chest'], m)), ('spine', ell(n + '-belly', (0, 0, 1.1), R_['belly'], m)),
             ('hips', ell(n + '-pelvis', (0, 0, 0.95), R_['pelvis'], m))]
    for s in ('L', 'R'):
        x = 1 if s == 'L' else -1
        parts += [('head', ell(n + '-ear' + s, (x * 0.08, 0.01, 1.565), (0.01, 0.02, 0.028), m)),
                  ('spine', ell(n + '-shoulder' + s, (x * 0.165, 0, 1.335), (0.065, 0.06, 0.06), m)),
                  ('uarm.' + s, seg(n + '-uarm' + s, B['uarm.' + s][0], B['uarm.' + s][1], R_['uarm'], m, ends=True)),
                  ('uarm.' + s, ell(n + '-elbow' + s, B['uarm.' + s][1], (R_['uarm'],) * 3, m)),
                  ('farm.' + s, seg(n + '-farm' + s, B['farm.' + s][0], B['farm.' + s][1], R_['farm'], m, ends=True))]
        parts += _hand(n, s, m)
        fx = B['foot.' + s][0][0]
        parts += [('thigh.' + s, _thigh(n + '-thigh' + s, B['thigh.' + s], P, m) if not mq else seg(n + '-thigh' + s, B['thigh.' + s][0], B['thigh.' + s][1], R_['thigh'], m, ends=True)),
                  ('shin.' + s, ell(n + '-knee' + s, B['shin.' + s][0], (R_['knee'],) * 3, m)),
                  ('shin.' + s, seg(n + '-shin' + s, B['shin.' + s][0], B['shin.' + s][1], R_['shin'], m, ends=True)),
                  ('shin.' + s, ell(n + '-ankle' + s, (fx, 0.005, 0.075), (0.036, 0.04, 0.04), m)),
                  ('foot.' + s, ell(n + '-foot' + s, (fx, -0.05, 0.04), (0.045, 0.12, 0.04), m)),
                  ('foot.' + s, ell(n + '-toes' + s, (fx - x * 0.004, -0.145, 0.025), (0.042, 0.032, 0.022), m))]
    if not mq: _refit(parts, FB, n); _fill(parts, P, n)
    for bone, o in parts: att(o, bone)
    T = {}
    for s, x in (('L', 1), ('R', -1)):
        T['hand.' + s] = empty('%s-ik-hand.%s' % (n, s), FB['hand.' + s][1], arm); T['elbow.' + s] = empty('%s-pole-elbow.%s' % (n, s), body.map(P, (x * 0.45, 0.35, 1.05)), arm)
        T['foot.' + s] = empty('%s-ik-foot.%s' % (n, s), FB['shin.' + s][1], arm); T['knee.' + s] = empty('%s-pole-knee.%s' % (n, s), body.map(P, (x * 0.1, -0.6, 0.5)), arm)
        c = arm.pose.bones['hand.' + s].constraints.new('IK'); c.target = T['hand.' + s]; c.pole_target = T['elbow.' + s]; c.chain_count = 3; c.pole_angle = math.radians(90)
        c = arm.pose.bones['shin.' + s].constraints.new('IK'); c.target = T['foot.' + s]; c.pole_target = T['knee.' + s]; c.chain_count = 2; c.pole_angle = math.radians(-90)
    for pb in arm.pose.bones: pb.rotation_mode = 'XYZ'
    arm.hide_render = True
    sc_ = h / 1.70; arm.scale = (sc_, sc_, sc_)
    FIGS[key] = dict(arm=arm, T=T, scale=sc_, height=h, props={}, body=None if mq else P)
    if not mq: arm['body'] = json.dumps(dict(P, height=h))      # for whoever opens the .blend
    if build and (abs(float(build[0]) - 1) > 1e-3 or abs(float(build[1]) - 1) > 1e-3): girth(arm, float(build[0]), float(build[1]))
    if fit['model'] is not None and _cast.beauty():
        try: _cast.bind(arm, key, fit['model'])
        except _cast.CastError as e: sys.exit('previz kit: %s' % e)
    bpy.context.view_layer.update()
    return arm, T
def _thigh(name, bone, P, m):
    """a fitted figure's grey thigh (on the mannequin's bone, before _refit): as thick as the body's, its back P.thigh_r
    behind the bone's line and its front P.thigh_top before it (the capsule moved back by half their difference), so
    seated it rests on the cushion and its top is where the lap's hands go"""
    off = Vector((0, (P['thigh_r'] - P['thigh_top']) / 2, 0))
    return seg(name, Vector(bone[0]) + off, Vector(bone[1]) + off, (P['thigh_r'] + P['thigh_top']) / 2, m, ends=True)
def _refit(parts, FB, n):
    """a proportioned figure's parts moved from the mannequin's bones onto its own: each part's mesh carried from its bone's
    mannequin frame to the fitted one (moved and turned, stretched along the bone by the length ratio, its radius kept).
    A shoulder ball rides the spine but sits at the arm's root, so it goes with the upper arm."""
    M = {}
    for bone, o in parts:
        fb = 'uarm.' + o.name[-1] if o.name.startswith(n + '-shoulder') else bone
        if fb not in M:
            h0, t0, h1, t1 = Vector(BONES[fb][0]), Vector(BONES[fb][1]), Vector(FB[fb][0]), Vector(FB[fb][1])
            d0, d1 = (t0 - h0).normalized(), (t1 - h1).normalized(); r = (t1 - h1).length / (t0 - h0).length
            st = Matrix.Identity(3) + Matrix([[a * b * (r - 1) for b in d0] for a in d0])
            M[fb] = Matrix.Translation(h1) @ (d0.rotation_difference(d1).to_matrix() @ st).to_4x4() @ Matrix.Translation(-h0)
        o.data.transform(o.matrix_basis.inverted() @ M[fb] @ o.matrix_basis); o.data.update()   # (not parented yet: basis is world)
_LONG = ('uarm', 'farm', 'shin')     # the limbs whose grey parts _fill makes as thick as the extents (the thighs: _thigh)
def _fill(parts, P, n):
    """a figure with extents: each bone's grey parts stretched to fill its extents' box (body.extent_box), so the grey
    figure is as thick as the character. They stay ellipsoids and round limbs: most bodies are round, and a box lies on a
    corner they do not have. The one box is the skull of a rigid-parts version (P.rigid: path A, the blocky bodies).
    The torso, the head, a hand and a foot fill their box as one shape; an arm's or a shin's parts each fill its width and
    depth and keep their lengths, so the joints stay round. The ears and the nose end at the head's box, the face as far
    behind the nose's tip as it was; the head goes no lower than it did (long hair hangs below it, and its eyes would sink
    with the box). A bone with no vertex keeps its parts, and so does a thigh (_thigh() made it as thick as the body);
    the pelvis and the neck never get narrower than they were (extent_box).
    The moves never read these shapes: each part keeps the mesh it had as o['plan'], and _lowest() measures that, so how
    a figure is drawn never changes its keys"""
    of = {}
    for b, o in parts: of.setdefault('uarm.' + o.name[-1] if o.name.startswith(n + '-shoulder') else b, []).append(o)   # (as _refit)
    is_ = lambda o, *names: o.name[len(n) + 1:].startswith(names)
    for b, objs in of.items():
        box_ = body.extent_box(P, b)
        if box_ is None or b.startswith('thigh'): continue
        mid, ax, half = (np.array(v) for v in box_); a, z = ax @ mid - half, ax @ mid + half     # the box, along its own axes
        for group in [[o] for o in objs] if b[:-2] in _LONG else [objs]:
            co = [(o, _co(o) @ ax.T) for o in group]
            main = np.concatenate([c for o, c in co if not is_(o, 'ear', 'nose')]); lo, hi = main.min(0), main.max(0)
            to, end = a.copy(), z.copy()
            if b == 'head': to[1:] = a[1] + lo[1] - min(c[:, 1].min() for o, c in co if is_(o, 'nose')), lo[2]
            if b[:-2] in _LONG: to[2], end[2] = lo[2], hi[2]
            for o, c in co:
                c = to + (c - lo) * (end - to) / (hi - lo)
                if is_(o, 'nose'): c[:, 1] += a[1] - c[:, 1].min()
                if is_(o, 'earL'): c[:, 0] += z[0] - c[:, 0].max()
                if is_(o, 'earR'): c[:, 0] += a[0] - c[:, 0].min()
                o['plan'] = o.data; o.data = o.data.copy()
                if P.get('rigid') and is_(o, 'skull'):
                    c = np.array(list(itertools.product(*zip(c.min(0), c.max(0)))))
                    o.data.clear_geometry(); o.data.from_pydata(c.tolist(), [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
                o.data.vertices.foreach_set('co', (c @ ax).astype(np.float32).ravel())
                o.data.transform(o.matrix_basis.inverted()); o.data.update()
def _co(o):
    """a grey part's vertices in body coords, before it rides its bone: (n, 3)"""
    co = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', co)
    m = np.array(o.matrix_basis); return co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
def _body(x):
    """the figure's proportions (body units, kit/body.py): its own, else the mannequin's"""
    return FIGS.get(_fig(x)[0].name, {}).get('body') or body.MANNEQUIN
# the parts a build makes broader: the torso about the body's axis, the limbs and joints about their own bone (feet, hands and
# the head stay as they are)
_TORSO = ('-chest', '-belly', '-pelvis')
_LIMBS = ('-shoulder', '-uarm', '-elbow', '-farm', '-thigh', '-knee', '-shin', '-neck')
def girth(fig, wide, deep):
    """make a built figure broader (wide, along its left-right) and deeper (front-back): each torso and limb part's mesh is
    scaled about its own bone in the rest pose, so nothing shears when the limbs turn (a scaled armature tears them)"""
    arm = _fig(fig)[0]
    for o in arm.children:
        if o.type != 'MESH' or o.parent_type != 'BONE': continue
        nm = o.name[len(arm.name):] if o.name.startswith(arm.name) else o.name
        if nm.startswith(_TORSO): ax = None
        elif nm.startswith(_LIMBS): ax = body.bones(_body(arm)).get(o.parent_bone)
        else: continue
        for me in filter(None, (o.data, o.get('plan'))):             # a filled part's mesh for the moves too (_fill)
            if nm.startswith(('-shoulder', '-elbow', '-knee')):      # a joint ball: about its own centre
                c_ = sum((v.co for v in me.vertices), Vector()) / max(1, len(me.vertices)); ax = ((c_.x, c_.y, c_.z), (c_.x, c_.y, c_.z + 1))
            h_, t_ = (Vector((0, 0, 0)), Vector((0, 0, 1))) if ax is None else (Vector(ax[0]), Vector(ax[1]))
            d_ = (t_ - h_); d_ = d_.normalized() if d_.length > 1e-6 else Vector((0, 0, 1))
            for v in me.vertices:
                p_ = h_ + d_ * (v.co - h_).dot(d_); r_ = v.co - p_     # the point on the bone's line, and the offset from it
                v.co = p_ + Vector((r_.x * wide, r_.y * deep, r_.z))
            me.update()
    arm['build'] = [round(wide, 3), round(deep, 3)]
def fix_scaled_builds():
    """a figure whose armature was scaled unevenly (x or y unlike z) to make it broader: the scale made even again and the
    breadth moved into the parts (girth), the IK targets and poles kept where they were in the world. run() calls it."""
    fixed = []
    for n in list(FIGS):
        arm = FIGS[n]['arm']; sx, sy, sz = arm.scale
        if abs(sx - sz) < 1e-4 and abs(sy - sz) < 1e-4: continue
        wx, wy = sx / sz, sy / sz
        for o in arm.children:
            if o.type != 'EMPTY' or o.parent_type == 'BONE': continue
            o.location = (o.location.x * wx, o.location.y * wy, o.location.z)
            for fc in fcurves(o):
                if fc.data_path != 'location' or fc.array_index > 1: continue
                f_ = wx if fc.array_index == 0 else wy
                for kp in fc.keyframe_points:
                    kp.co.y *= f_; kp.handle_left.y *= f_; kp.handle_right.y *= f_
        arm.scale = (sz, sz, sz); girth(arm, wx, wy); fixed.append('%s (%.2f x %.2f)' % (n, wx, wy))
    if fixed:
        print('previz kit: figures scaled unevenly made broader without shearing (a scaled armature tears shoulders and elbows in '
              'close shots; use figure(..., build=(w, d)) or a people file\'s "build"): %s' % ', '.join(fixed))
    return fixed
def focus_target(fig):
    """an empty between the figure's eyes, riding its head: a camera focuses on it (the kit's default focus for a face)"""
    if _clips.is_own(fig): return _clips.focus_target(fig)
    arm = _fig(fig)[0]; nm = arm.name + '-focus'
    o = bpy.data.objects.get(nm)
    if o is None:
        o = bpy.data.objects.new(nm, None); bpy.context.collection.objects.link(o); o.empty_display_size = 0.02
        o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = 'head'
        e_ = _body(arm)['eyes']; o.location = (0.0, e_[0] - arm.data.bones['head'].length, e_[1])   # from the head bone's tail: between the eyes
    return o
def _fig(x):
    """(arm, T) from a figure name, an armature, or the (arm, T) tuple figure() returned"""
    if isinstance(x, str): f = FIGS[fig_key(x)]; return f['arm'], f['T']
    if isinstance(x, tuple): return x
    return x, FIGS[x.name]['T']
def fig_name(x): return _fig(x)[0].name
def fig_key(x):
    """the name FIGS, in_frame and focus know something by: a figure's tag, however its name is spelt; a prop's in capitals, _ for a space.
    The tag of a figure in the scene is that figure's, also when it is another's name (the kit hands its own tags back in here)"""
    if str(x) in FIGS: return str(x)
    k = str(x).strip().upper(); t = _tag(x, 'the scene')
    if t in FIGS or t in S.film.cast: return t
    near = [k] if k in FIGS else person.whose(x, {n: None for n in FIGS}); return near[0] if len(near) == 1 else t
def _tag(x, what, character=None):
    try: return S.film.tag(x, character)
    except ValueError as e: sys.exit('previz kit: %s: %s' % (what, e))
def speaker(line):
    """the figure a line's `who` names, its `character` (C01) deciding where the word alone can be two"""
    t = _tag(line.get('who', ''), 'the line "%s"' % line.get('text', ''), line.get('character')); return t if t in FIGS else fig_key(line.get('who', ''))
def hide_figure(fig, hidden=True):
    """hide/show a whole figure and the props it holds in every render (not keyed: checks and stills); what the beauty pass
    keeps hidden (beauty_hidden) stays hidden"""
    arm = _fig(fig)[0]; pr = [o for o in bpy.data.objects if o.get('fig') == arm.name]
    for o in list(arm.children_recursive) + pr + [c for p_ in pr for c in p_.children_recursive]:
        if o.get('beauty_hidden'): continue
        fc = fcurve(o, 'hide_render') if o.get('hh_off') else None; o.hide_render = hidden or bool(o.get('hh_off') and (fc is None or fc.evaluate(S.sc.frame_current) > 0.5))
def part(fig, name):
    """something a pinned character wears that is a mesh of its own in its model, by the name of its material: its sunglasses, a hat, a drop of sweat.
    For show(): show(part(who, 'glasses'), 3.0, False) takes them off at 3 s; before that they are on (one that is to come: show(..., 0.0, False)
    first), but for what the model has off (hh_off), which is off until it is shown. Empty in the grey previz, where nobody wears anything: a wrong name is only said in the take"""
    from . import cast as _cast
    from .core import show
    arm = _fig(fig)[0]
    if not _cast.beauty(): return []
    try:
        pin = _cast.pinned(S.film, arm.name); objs, along = _cast.worn([o for o in arm.children_recursive if o.type == 'MESH' and not o.get('beauty_hidden')], name, arm.name, _cast.face_keys(pin['data']) if pin else ())
    except _cast.CastError as e: sys.exit('previz kit: part: %s' % e)
    if along: print('previz kit: part: %s of %s goes with %s: one mesh' % (name, arm.name, ', '.join(along)))
    return _cast.there_first(objs, lambda o: fcurve(o, 'hide_render') is not None, show)
def morph(fig, key, t, value=1.0, over=0.2):
    """a shape of a pinned character's own, a shape key of its model by name (a hand that points, glasses pushed up), at value at t s; it leaves what it was `over` s
    before. Not for the face's keys: talk(), feel() and the blinks play those. Nothing in the grey previz"""
    from . import cast as _cast
    arm = _fig(fig)[0]
    if not _cast.beauty(): return
    for b in _own_shape(arm, key):
        k = b.key_blocks[key]; fc = fcurve(b, k.path_from_id('value')); was = fc.evaluate(F(t - over)) if fc else k.value
        if t - over > 0: k.value = was; k.keyframe_insert('value', frame=F(t - over))
        k.value = value; k.keyframe_insert('value', frame=max(1, F(t)))
def _own_shape(arm, key):
    """the shape-key blocks of a pinned character's meshes that have this shape of its own; stops with the names there are when none has"""
    from . import cast as _cast
    pin = _cast.pinned(S.film, arm.name); blocks = [o.data.shape_keys for o in arm.children_recursive if o.type == 'MESH' and o.data.shape_keys]; mine = sorted({k.name for b in blocks for k in b.key_blocks if k != b.reference_key} - (_cast.face_keys(pin['data']) if pin else set()))
    if key not in mine: sys.exit('previz kit: morph: %s has no shape %s of its own: %s' % (arm.name, key, ', '.join(m for m in mine if not m.startswith(('viseme_', 'mood_', 'eyeBlink'))) or 'none'))
    return [b for b in blocks if b.key_blocks.get(key) is not None]
def hand_shape(fig, side, shape, t0, t1, over=0.15):
    """hand side ('L'/'R') of a model that has the shapes (its keys hand_<shape>_<side>: point, two, fist) in one of them from t0 to t1, at rest outside. Again from t1 on
    it stays; another shape from t1 on comes as this one goes; where two overlap the later call wins"""
    from . import cast as _cast
    arm = _fig(fig)[0]
    if not _cast.beauty(): return
    if not 0 <= t0 < t1: sys.exit('previz kit: hand_shape: %s: from %s to %s s is no time' % (arm.name, t0, t1))
    named = lambda s: 'hand_%s_%s' % (s, side); _own_shape(arm, named(shape)); at = 'hand_shapes_' + side; holds = json.loads(arm.get(at) or '[]') + [[shape, t0, t1, over]]; arm[at] = json.dumps(holds)
    for s, keys in _cast.hand_keys(holds).items():
        for b in _own_shape(arm, named(s)):
            k = b.key_blocks[named(s)]; fc = fcurve(b, k.path_from_id('value'))
            for kp in reversed(list(fc.keyframe_points) if fc else []): fc.keyframe_points.remove(kp)
            for t, v in keys: k.value = v; k.keyframe_insert('value', frame=max(1, F(t)))
def remove_figure(fig):
    """take a figure (and the props it holds) out of the scene altogether: for someone of the location's shared file who is not
    in this scene. Cheaper than hiding: a hidden rig is still evaluated on every frame change."""
    arm = _fig(fig)[0]; nm = arm.name; pr = [o for o in bpy.data.objects if o.get('fig') == nm]
    seen = set()
    for o in list(arm.children_recursive) + [c for p_ in pr for c in p_.children_recursive] + pr + [arm]:
        try:
            k_ = o.as_pointer()
            if k_ in seen or o.name not in bpy.data.objects: continue
            seen.add(k_); bpy.data.objects.remove(o, do_unlink=True)
        except ReferenceError:          # already removed with an earlier entry (a prop that is also a child of the rig)
            pass
    FIGS.pop(nm, None)
    from . import cast as _cast
    _cast.RIGGED.pop(nm, None)
def group(tag):
    """the figures of a group of the location's shared file ('CROWD', 'QUEUE'), as (arm, T) tuples, in their file order"""
    tag = str(tag).upper()
    return [(FIGS[n]['arm'], FIGS[n]['T']) for n in FIGS if FIGS[n]['arm'].get('group') == tag]
def fig_tag(arm):
    """what a shot's in_frame list calls this figure: its group's tag for a crowd figure, else its own name"""
    return arm.get('group') or arm.name
def fig_objects():
    """every object that belongs to a figure (its body, IK targets, the props it holds)"""
    figs = [FIGS[n]['arm'] for n in FIGS]; out = []
    for o in bpy.data.objects:
        top = o
        while top.parent is not None: top = top.parent
        if top in figs or o.get('fig') or top.get('fig'): out.append(o)
    return out

# ---------------------------------------------------------------- keyers (FRAMES)
def pose_bone(fig, b, f, rx=0, ry=0, rz=0):
    """key a bone's rotation (deg) at FRAME f. spine/neck/head: rx + = bend forward (nod down), ry + = turn to the figure's left"""
    _clips.own_note(fig, "pose_bone() keys a kit bone; an own rig plays its clips (act())")
    arm = _fig(fig)[0]; pb = arm.pose.bones[b]; _talked(arm, b, f); pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz)); pb.keyframe_insert('rotation_euler', frame=f)
def _talked(arm, what, f):
    """a WARN, once a figure and time, for a pose keyed into a stretch talk() or play() has keyed on every frame: it shows for one frame"""
    from .talk import TALKS, KEYED, WARNED
    from .movements import at_frame
    if arm is None or what.split('.')[0] not in KEYED or (arm.name, f) in WARNED: return
    p = at_frame(arm.name, f)
    if p: WARNED.add((arm.name, f)); print('previz kit: WARN %s is posed at %.2fs, while it plays %s: the pose shows for one frame (pose before play(), or half a second after it ends)' % (arm.name, sec(f), p['name'])); return
    if any(F(a) <= f < F(b) for a, b in TALKS.get(arm.name, ())):
        WARNED.add((arm.name, f)); print('previz kit: WARN %s is posed at %.2fs, inside its talk(): the pose shows for one frame (pose it before the talk, or end the talk there)' % (arm.name, sec(f)))
def tgt(T, key, f, loc):
    """key an IK target / pole (local body coords) at FRAME f. T: the targets dict, or the figure"""
    if not isinstance(T, dict): _clips.own_note(T, "tgt() keys a kit IK target; an own rig has none (it plays its clips: act())"); T = _fig(T)[1]
    _talked(T[key].parent, key, f)
    T[key].location = loc; T[key].keyframe_insert('location', frame=f)
def place(fig, f, loc, rot_deg, unwrap=True):
    """key the figure's root (between the feet on the floor at rest) at FRAME f: world loc, rotation (deg; z = facing + 90).
    unwrap: z moves by whole turns to the nearest of its current value (no accidental spins)"""
    arm = _fig(fig)[0]; rz = rot_deg[2]
    fc = fcurve(arm, 'rotation_euler', 2) if unwrap else None
    if fc: cur = math.degrees(fc.evaluate(f)); rz += 360 * round((cur - rz) / 360)
    arm.location = loc; arm.keyframe_insert('location', frame=f)
    arm.rotation_euler = (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rz)); arm.keyframe_insert('rotation_euler', frame=f)
def facing_rot(facing): return facing + 90.0
def facing_now(fig, t):
    """the figure's compass facing at t s"""
    arm = _fig(fig)[0]; fc = fcurve(arm, 'rotation_euler', 2); f = F(t)
    return (math.degrees(fc.evaluate(f)) if fc else math.degrees(arm.rotation_euler[2])) - 90.0
def _facing_f(arm, f):
    fc = fcurve(arm, 'rotation_euler', 2); return (math.degrees(fc.evaluate(f)) if fc else math.degrees(arm.rotation_euler[2])) - 90.0

# ---------------------------------------------------------------- where things are (SECONDS)
# A pose question used to set the scene's frame, so Blender evaluated every rig and every object of the scene to answer about
# one figure (a crowd scene: 66 rigs, 3,689 objects; about 16 s of a build). Now each figure asked about gets a small side
# scene ("probe-<NAME>") holding only its armature and its IK targets and poles; the question sets THAT scene's frame and reads
# the figure as Blender evaluated it there (the same keys, constraints and IK solver, on 9 objects). The scene's own frame and
# its objects are not touched. The side scenes are removed before anything is saved, checked or rendered (clear_probes(), called
# by run() and by the shared file's build). PREVIZ_FRAME_SET=1 goes back to setting the scene's frame for every question.
FAST_POSE = os.environ.get('PREVIZ_FRAME_SET') != '1'
PROBES = {}
def clear_probes():
    """remove the side scenes of the pose questions (nothing they hold is lost: the objects stay in the real scene)"""
    for n, (sc, dg) in list(PROBES.items()):
        try:
            if sc.name in bpy.data.scenes: bpy.data.scenes.remove(sc)
        except ReferenceError:
            pass
    PROBES.clear()
def _rig(arm, f):
    """the figure evaluated at FRAME f in its side scene (an evaluated copy: .matrix_world, .pose), or None when it cannot be
    asked alone (a parent, or a constraint that reaches outside its own targets): then the caller sets the scene's frame"""
    if not FAST_POSE or arm.parent is not None or arm.constraints or arm.type != 'ARMATURE': return None   # (an own rig's root)
    p = PROBES.get(arm.name)
    try:
        ok = p is not None and p[0].name in bpy.data.scenes
    except ReferenceError:
        ok = False
    if not ok:
        mine = set([arm] + list(arm.children))
        for pb in arm.pose.bones:
            for c in pb.constraints:
                for t_ in (getattr(c, 'target', None), getattr(c, 'pole_target', None)):
                    if t_ is not None and t_ not in mine: return None
        sc = bpy.data.scenes.new('probe-' + arm.name)
        for o in [arm] + [o for o in arm.children if o.type == 'EMPTY']: sc.collection.objects.link(o)
        p = PROBES[arm.name] = (sc, sc.view_layers[0].depsgraph)
    sc, dg = p
    sc.frame_set(f)
    return arm.evaluated_get(sc.view_layers[0].depsgraph)
def _world_at(arm, f):
    """the figure's matrix_world at FRAME f"""
    e = _rig(arm, f)
    if e is not None: return e.matrix_world.copy()
    S.sc.frame_set(f); return arm.matrix_world.copy()
def head_world(fig, t, up=None, fwd=None):
    """world point on the head at t: up from the top of the neck along the head, fwd toward the face (body units; default
    the head's centre, 0.11 up on the mannequin, from the figure's proportions). An own rig: its look bone's head (points())"""
    if _clips.is_own(fig): return _clips.points(fig, t)['head']
    arm = _fig(fig)[0]; c_ = _body(arm)['head_c']; e = _rig(arm, F(t))
    if e is None: S.sc.frame_set(F(t)); e = arm
    return e.matrix_world @ e.pose.bones['head'].matrix @ Vector((0, c_[0] if up is None else up, c_[1] if fwd is None else fwd))
def eyes_world(fig, t):
    """the point between the eyes at t (focus and look targets); an own rig's look.eyes, carried by its look bone (points())"""
    if _clips.is_own(fig): return _clips.points(fig, t)['eyes']
    e_ = _body(fig)['eyes']; return head_world(fig, t, up=e_[0], fwd=e_[1])
def bone_world(fig, bone, t, tail=False):
    """a bone's head (or tail) in the world at t; an own rig's bones are its own armature's (rig.armature's names)"""
    if _clips.is_own(fig):
        r = FIGS[_fig(fig)[0].name].get('rig')
        if r is None: _clips.own_note(fig, 'a stand-in has no bones (bone_world)')
        if bone not in r.pose.bones: sys.exit('previz kit: %s (own rig) has no bone %s (its bones: check/import.json rig.bones)' % (fig_name(fig), bone))
        S.sc.frame_set(F(t)); pb = r.pose.bones[bone]; return r.matrix_world @ (pb.tail if tail else pb.head)
    arm = _fig(fig)[0]; e = _rig(arm, F(t))
    if e is None: S.sc.frame_set(F(t)); e = arm
    pb = e.pose.bones[bone]; return e.matrix_world @ (pb.tail if tail else pb.head)
def _loc_at(o, f):
    """an object's keyed location at FRAME f (its location on a channel without keys)"""
    fcs = [fcurve(o, 'location', i) for i in range(3)]
    return Vector([fc.evaluate(f) if fc else o.location[i] for i, fc in enumerate(fcs)])
def to_local(fig, t, p):
    """a world point in the figure's local body coords at t (for tgt)"""
    arm = _fig(fig)[0]; return _world_at(arm, F(t)).inverted() @ Vector(p)

# ---------------------------------------------------------------- poses (SECONDS)
def _keys(o, path):
    """the frames of an object's keys on a channel (its first component)"""
    fc = fcurve(o, path); return [int(round(k.co[0])) for k in fc.keyframe_points] if fc else []
def _feet_rest(arm, f):
    """foot.L/R keyed back to their rest turn (turning with the shin) at FRAME f once a walk has keyed them level, so the pose
    keyed at f blends the feet back over the same frames as the legs. A figure that never walked has no foot keys; a frame
    the walk keyed (a pose on its last frame) keeps the walk's"""
    keys = _keys(arm, 'pose.bones["foot.L"].rotation_euler')
    if not keys or f in keys: return
    for sd in ('L', 'R'): pose_bone(arm, 'foot.' + sd, f)
def hands(fig, t, preset):
    """key both hands to a HANDS preset at t ('side' 'front' 'behind' 'hips' 'lap' 'crossed' 'pockets' 'wrists_front').
    'lap' on a fitted figure whose arms cannot reach its thighs' top keys the hands as low as the arms go, with a WARN line"""
    if _clips.is_own(fig): return _clips.refuse(fig, 'hands')
    arm, T = _fig(fig); P = _body(arm); f = F(t)
    for s, x in (('L', 1), ('R', -1)):
        hp, ep = HANDS[preset](x); tgt(T, 'hand.' + s, f, body.hand(P, preset, x, hp)); tgt(T, 'elbow.' + s, f, body.elbow(P, preset, x, ep))
        short = body.lap(P, x)[1] if preset == 'lap' and not body.is_mannequin(P) else 0.0
        if short > 0: print('previz kit: WARN %s lap at %.2fs is %.2f m past %s arm\'s reach' % (arm.name, t, short * arm.scale[0], 'its left' if s == 'L' else 'its right'))
def stand(fig, t, loc=None, facing=None, width=0.11, hands='side', spine=0.0, head=(0, 0)):
    """standing at t (feet under the hips, legs straight); loc (x, y[, floor z]) and facing (compass deg) also place the root.
    hands: a HANDS preset or None (leave them)"""
    if _clips.is_own(fig): return _clips.stand(fig, t, loc, facing, hands, spine, head)
    arm, T = _fig(fig); P = _body(arm); f = F(t)
    if loc is not None:
        place(arm, f, (loc[0], loc[1], loc[2] if len(loc) > 2 else 0.0), (0, 0, facing_rot(facing if facing is not None else _facing_f(arm, f))))
    for s, x in (('L', 1), ('R', -1)):
        tgt(T, 'foot.' + s, f, (x * body.foot_x(P, width), body.fy(P, 0.01), P['ankle_h'])); tgt(T, 'knee.' + s, f, body.map(P, (x * 0.1, -0.6, 0.5)))
    _feet_rest(arm, f)
    if hands: globals()['hands'](arm, t, hands)
    pose_bone(arm, 'spine', f, spine); pose_bone(arm, 'neck', f, 0); pose_bone(arm, 'head', f, head[0], head[1], 0)
def idle(fig, t0, t1, amount=1.0, head=True, seed=1):
    """breathing (spine) and small head drift between t0 and t1, around the spine/head angles keyed at t0"""
    if _clips.is_own(fig): return _clips.idle(fig, t0, t1, amount)
    arm = _fig(fig)[0]; R = random.Random(seed); f0 = F(t0)
    def cur(b):
        return [math.degrees(fcurve(arm, 'pose.bones["%s"].rotation_euler' % b, i).evaluate(f0)) if fcurve(arm, 'pose.bones["%s"].rotation_euler' % b, i) else 0 for i in range(3)]
    sp, hd = cur('spine'), cur('head'); t = t0; ph = R.uniform(0, 6)
    while t <= t1 + 1e-6:
        pose_bone(arm, 'spine', F(t), sp[0] + amount * 1.2 * math.sin(t * math.tau / 4.2 + ph), sp[1], sp[2])
        if head: pose_bone(arm, 'head', F(t), hd[0] + amount * R.uniform(-2, 2), hd[1] + amount * R.uniform(-3, 3), hd[2] + amount * R.uniform(-1.5, 1.5))
        t += 0.7
def sit(fig, t, seat, facing=None, lean=0.0, feet_fwd=0.42, width=0.11, hands='lap', floor=0.0):
    """seated at t: seat = (x, y, cushion top[, facing]) under the pelvis (R.seat('chair') gives all four); facing = compass deg
    (default the seat's); lean = spine deg (+ forward). The thighs rest on the cushion. A figure with proportions whose legs
    cannot reach the floor lets its feet hang."""
    if _clips.is_own(fig):
        given = [n_ for n_, v, d in (('hands', hands, 'lap'), ('lean', lean, 0.0), ('feet_fwd', feet_fwd, 0.42), ('width', width, 0.11)) if v != d]
        return _clips.sit(fig, t, seat, facing, floor, given)
    arm, T = _fig(fig); s = arm.scale[0]; f = F(t); P = _body(arm)
    if facing is None:
        if len(seat) < 4: raise ValueError('sit(): give facing, or a seat from R.seat(name)')
        facing = seat[3]
    a = math.radians(facing); rz = body.sit_root_z(P, seat[2], s); fw = 0.05 * P['lk'] + P['hip_y']   # the hip joint 0.05 forward of the seat point
    place(arm, f, (seat[0] + math.cos(a) * fw * s, seat[1] + math.sin(a) * fw * s, rz), (0, 0, facing_rot(facing)))
    fz = (floor - rz) / s + P['ankle_h']
    for sd, x in (('L', 1), ('R', -1)):
        tgt(T, 'foot.' + sd, f, body.sit_feet(P, x, width, feet_fwd, fz)[0]); tgt(T, 'knee.' + sd, f, body.map(P, (x * 0.12, -0.9, 1.1)))
    _feet_rest(arm, f)
    if hands: globals()['hands'](arm, t, hands)
    pose_bone(arm, 'spine', f, lean)
def kneel(fig, t, loc, facing, style='both', hands='side', lean=0.0, floor=0.0):
    """kneeling at t at loc (x, y): style 'both' (upright on both knees), 'left' / 'right' (that knee down, the other foot planted)"""
    if _clips.is_own(fig): return _clips.refuse(fig, 'kneel')
    arm, T = _fig(fig); s = arm.scale[0]; f = F(t); P = _body(arm); drop = P['kneel_drop']
    place(arm, f, (loc[0], loc[1], floor - drop * s), (0, 0, facing_rot(facing)))
    fz = drop + P['ankle_h']
    for sd, x in (('L', 1), ('R', -1)):
        down = style == 'both' or (style == 'left') == (sd == 'L')
        tgt(T, 'foot.' + sd, f, body.kneel_foot(P, x, down, fz))
        tgt(T, 'knee.' + sd, f, body.map(P, (x * 0.1, -0.6, 0.6) if down else (x * 0.12, -0.9, 1.3)))
    _feet_rest(arm, f)
    if hands: globals()['hands'](arm, t, hands)
    pose_bone(arm, 'spine', f, lean)
def _lowest(arm, f):
    """the body's lowest world z at FRAME f: its grey parts' vertices (hidden in the beauty pass, still there; a part
    _fill() stretched, its mesh before that) and, for a pinned model with extents, each bone's box (body.extent_corners),
    so the grey previz and the bound character key alike"""
    e = _rig(arm, f)
    if e is None: S.sc.frame_set(f); e = arm
    P = _body(arm); mw = e.matrix_world; low = math.inf
    for b in arm.data.bones:
        M = mw @ e.pose.bones[b.name].matrix @ b.matrix_local.inverted()
        for c in body.extent_corners(P, b.name): low = min(low, (M @ Vector(c)).z)
    for o in arm.children:
        if o.type != 'MESH' or o.parent_type != 'BONE': continue
        pb = e.pose.bones[o.parent_bone]
        M = mw @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0)) @ o.matrix_parent_inverse @ o.matrix_basis
        low = min(low, min((M @ v.co).z for v in (o.get('plan') or o.data).vertices))
    return low
def lie(fig, t, loc, heading, side='back', floor=0.0):
    """lying at t: loc = (x, y) of the pelvis, heading = compass deg the head points, side 'back'|'front'|'left'|'right' (the side DOWN).
    Posed, then lifted so the body's lowest point (_lowest: a big head, a thick arm) rests on the floor"""
    if _clips.is_own(fig): return _clips.lie(fig, t, loc, heading, floor)
    arm, T = _fig(fig); s = arm.scale[0]; f = F(t); P = _body(arm); a = math.radians(heading); hd = Vector((math.cos(a), math.sin(a), 0))
    mp = lambda p_: body.map(P, p_)
    rot = {'back': (-90, 0, heading - 90), 'front': (90, 0, heading + 90), 'left': (0, 90, heading), 'right': (0, -90, heading + 180)}[side]
    root = Vector((loc[0], loc[1], floor)) - hd * P['lie_pelvis'] * s
    if P['hip_y']:                  # a fitted figure's hip joint, not its root, on loc (along the floor)
        off = Euler([math.radians(v) for v in rot]).to_matrix() @ Vector((0, P['hip_y'] * s, 0)); root -= Vector((off.x, off.y, 0))
    place(arm, f, tuple(root), rot)
    for sd, x in (('L', 1), ('R', -1)):
        if side in ('back', 'front'): tgt(T, 'foot.' + sd, f, mp((x * 0.12, 0.01, 0.09))); tgt(T, 'hand.' + sd, f, body.hand(P, None, x, (x * 0.27, -0.02, 0.7))); tgt(T, 'elbow.' + sd, f, mp((x * 0.5, 0.0, 1.05)))
        else:
            tgt(T, 'foot.' + sd, f, mp((x * 0.09, -0.12 if (side == 'left') == (sd == 'L') else -0.02, 0.16)))
            low = (side == 'left') == (sd == 'L')
            tgt(T, 'hand.' + sd, f, body.hand(P, None, x, (x * 0.12, -0.35, 1.25) if low else (x * 0.2, -0.15, 0.85))); tgt(T, 'elbow.' + sd, f, mp((x * 0.4, 0.2, 1.0)))
        tgt(T, 'knee.' + sd, f, mp((x * 0.1, -0.6, 0.5)))
    _feet_rest(arm, f)
    pose_bone(arm, 'spine', f, 0); pose_bone(arm, 'neck', f, 0); pose_bone(arm, 'head', f, 0, 70 if side == 'front' else 0, 0)
    root.z += floor - _lowest(arm, f); place(arm, f, tuple(root), rot)
def head_turn(fig, t, nod=0.0, turn=0.0, tilt=0.0, neck=0.4):
    """key the head at t: nod (+ down), turn (+ to the figure's left), tilt, shared between neck and head"""
    if _clips.is_own(fig): return _clips.refuse(fig, 'head_turn')
    arm = _fig(fig)[0]; f = F(t)
    pose_bone(arm, 'neck', f, nod * neck, turn * neck, 0); pose_bone(arm, 'head', f, nod * (1 - neck), turn * (1 - neck), tilt)
def _gaze(arm, f):
    """at FRAME f: the eyes and the gaze (the head's centre to the eyes, as the facts and figure_check measure it)"""
    e = _rig(arm, f)
    if e is None: S.sc.frame_set(f); e = arm
    P = _body(arm); mw = e.matrix_world; hm = mw @ e.pose.bones['head'].matrix
    ey = hm @ Vector((0,) + tuple(P['eyes'])); c_ = hm @ Vector((0,) + tuple(P['head_c']))
    return ey, ey - c_
def look_at(fig, t, point, neck=None, max_yaw=None, max_pitch=None, hold=None):
    """turn neck + head at t so the eyes look at a world point (the spine's lean/twist is respected): aimed from the top of
    the neck, then corrected on the posed figure until the gaze is within 0.5 deg (at most 6 passes, 12 for a point near a long snout). A point past the
    neck's turn (max_yaw, max_pitch; default 80 and 50) is looked at as far as it goes, with a WARN line (one too if 6
    passes leave it off by more). neck: its share of the turn (default 0.4). hold = key the same then. An own rig or a
    stand-in: kit/clips.py's look_at (neck, max_yaw and max_pitch, when given, over its record's)"""
    if _clips.is_own(fig): return _clips.look_at(fig, t, point, hold, neck, max_yaw, max_pitch)
    neck = 0.4 if neck is None else neck; max_yaw = 80 if max_yaw is None else max_yaw; max_pitch = 50 if max_pitch is None else max_pitch
    arm = _fig(fig)[0]; f = F(t); e = _rig(arm, f)
    if e is None: S.sc.frame_set(f); e = arm
    piv = e.matrix_world @ e.pose.bones['head'].head; tg = Vector(point)
    Ri = (e.matrix_world.to_3x3().normalized() @ e.pose.bones['spine'].matrix.to_3x3()).inverted()
    ang = lambda v: (math.degrees(math.atan2(v.x, v.z)), math.degrees(math.atan2(-v.y, math.hypot(v.x, v.z))))
    clamp = lambda y, p: (max(-max_yaw, min(max_yaw, y)), max(-max_pitch, min(max_pitch, p)))
    key = lambda ff, y, p: (pose_bone(arm, 'neck', ff, p * neck, y * neck, 0), pose_bone(arm, 'head', ff, p * (1 - neck), y * (1 - neck), 0))
    want = ang(Ri @ (tg - piv)); yaw, pitch = clamp(*want)
    for i in range(12):
        key(f, yaw, pitch); ey, g = _gaze(arm, f); off = math.degrees(g.angle(tg - ey, 0.0)); swing = (ey - piv).length / max(1e-6, (tg - ey).length)
        if off < 0.5 or i == (11 if swing > 0.8 else 5): break
        # (eyes far out on a long snout swing past a near point: a degree of turn is worth more there, and the whole step would overshoot, for ever)
        k = 1 / (1 + swing) if swing > 0.8 else 1.0; (wy, wp), (gy, gp) = ang(Ri @ (tg - ey)), ang(Ri @ g); want = (yaw + k * (wy - gy), pitch + k * (wp - gp))
        if clamp(*want) == (yaw, pitch): break
        yaw, pitch = clamp(*want)
    if off >= 0.5:
        print('previz kit: WARN %s look at %.2fs is %.1f deg %s' % (arm.name, t, off, 'past its neck\'s turn' if clamp(*want) != want else 'off after %d passes' % (i + 1)))
    if hold is not None: key(F(hold), yaw, pitch)
    return yaw, pitch
def reach(fig, t, side, point, elbow=None):
    """the fingertips of hand side ('L'/'R') to a world point at t (key the start pose before it); elbow = local pole.
    A point past the arm's reach is still keyed (the take shows the shortfall), with a WARN line"""
    if _clips.is_own(fig): return _clips.refuse(fig, 'reach')
    arm, T = _fig(fig); f = F(t); p = _world_at(arm, f).inverted() @ Vector(point)
    e = _rig(arm, f)
    if e is None: S.sc.frame_set(f); e = arm
    past = body.reach_past(_body(arm), tuple(e.pose.bones['uarm.' + side].head), tuple(p))
    if past > 0: print('previz kit: WARN %s reach at %.2fs is %.2f m past %s arm\'s reach' % (arm.name, t, past * arm.scale[0], 'its left' if side == 'L' else 'its right'))
    tgt(T, 'hand.' + side, f, tuple(p))
    if elbow is not None: tgt(T, 'elbow.' + side, f, elbow)
    return p
def walk(fig, path, t0, t1, step=None, lift=None, arms=True, start='L', settle=True, floor=0.0, lean=4.0, gait='walk'):
    """Walk along path [(x, y), ...] (world, on floor z) from t0 to t1: the root follows the path facing along it, the feet plant
    and swing, the hips dip as the legs need, the arms counter-swing (arms=False leaves the hands alone). The feet are keyed
    level, not turned with the shins: planted, flat on the floor; the leg behind, the heel lifts about the toes, which stay
    on the floor; swinging, the foot eases back to level from where its toes left the floor. The feet blend in from the pose
    before the walk (its legs' last key) and back out to the pose after it (stand, sit, kneel, lie, or a turn's end), over
    the same frames as the legs; with no pose after, the walk's last keys hold.
    settle=True: arrives at the end at t1 with the feet together; False: still mid-stride at t1 (walking on or out).
    step (m) and lift (body units): default 0.6 and 0.1, scaled by a proportioned figure's leg.
    gait: an own rig's ('walk' or 'run': the clip it plays, at the rate the path needs); a humanoid walks"""
    if _clips.is_own(fig): return _clips.walk(fig, path, t0, t1, gait, settle, floor)
    arm, T = _fig(fig); s = arm.scale[0]; P = _body(arm); step, lift = body.walk_defaults(P, step, lift)
    at, tan, Lt = _path(path, floor)
    N = max(1, round(Lt / step)); st = Lt / N; dt = (t1 - t0) / (N + (0.6 if settle else 0)); other = {'L': 'R', 'R': 'L'}
    sched = {'L': [], 'R': []}; pos = {'L': 0.0, 'R': 0.0}; strides = [(t0, 0.0)]; last = start
    for kk in range(1, N + 1):
        ft = start if kk % 2 else other[start]; ta = t0 + (kk - 1) * dt; tb = ta + dt
        sched[ft].append((ta, tb, pos[ft], kk * st)); pos[ft] = kk * st; strides.append((tb, (kk - 0.5) * st)); last = ft
    if settle:
        ft = other[last]; sched[ft].append((t0 + N * dt, t1, pos[ft], Lt)); strides.append((t1, Lt))
    def bdist(t):
        if t <= strides[0][0]: return 0.0
        for (ta, da), (tb, db) in zip(strides, strides[1:]):
            if t <= tb: return da + (db - da) * (t - ta) / (tb - ta)
        return strides[-1][1]
    def foot(sd, t):
        d = 0.0
        for (ta, tb, da, db) in sched[sd]:
            if t >= tb: d = db
            elif t > ta:
                u = (t - ta) / (tb - ta); u2 = u * u * (3 - 2 * u); return da + (db - da) * u2, lift * math.sin(math.pi * u), u
        return d, 0.0, None
    f0 = F(t0); prev = _facing_f(arm, f0) + 90.0; Lr = P['leg'] * 0.985; lk = P['lk']
    hip = {'L': Vector((P['hip_x'], P['hip_y'], P['hip_h'])), 'R': Vector((-P['hip_x'], P['hip_y'], P['hip_h']))}
    rise = {'L': 0.0, 'R': 0.0}; feet = {}     # the heel's rise when the foot last stood; each frame's (rise, swing u) a foot
    for fr in range(f0, F(t1) + 1):
        t = sec(fr); db = bdist(t)
        c = at(db); tv = tan(db); yaw = math.degrees(math.atan2(tv.y, tv.x)) + 90.0; yaw += 360 * round((prev - yaw) / 360); prev = yaw
        Rinv = Matrix.Rotation(math.radians(-yaw), 3, 'Z'); loc = {}
        for sd in ('L', 'R'):
            d, z, u = foot(sd, t); fc = at(d); ft_ = tan(d); left = Vector((-ft_.y, ft_.x, 0)); x = 1 if sd == 'L' else -1
            w = fc + left * (x * P['foot_x'] * s) + Vector((0, 0, (P['ankle_h'] + z) * s))
            l_ = (Rinv @ (w - c)) / s
            if P['hip_y']: l_.y += P['hip_y']           # a fitted figure's feet under its hip joints, not its root
            if u is None: rise[sd] = 0.05 * lk * min(1.0, max(0.0, (l_.y - 0.05 * lk) / (0.25 * lk)))   # planted: the heel lifts behind
            up = rise[sd] * (1.0 if u is None else 1 - u * u * (3 - 2 * u))   # swinging, from the height it left at
            l_.z += up; loc[sd] = l_; feet.setdefault(fr, {})[sd] = (up + z, u)
        drop = body.walk_drop(P, Lr, [(loc[sd].x - hip[sd].x, loc[sd].y - hip[sd].y, loc[sd].z) for sd in ('L', 'R')])
        arm.location = (c.x, c.y, floor - drop * s); arm.keyframe_insert('location', frame=fr)
        arm.rotation_euler = (0, 0, math.radians(yaw)); arm.keyframe_insert('rotation_euler', frame=fr)
        for sd in ('L', 'R'):
            l_ = loc[sd]; tgt(T, 'foot.' + sd, fr, (l_.x, l_.y, l_.z + drop)); tgt(T, 'knee.' + sd, fr, body.map(P, ((1 if sd == 'L' else -1) * 0.1, -0.6, 0.5)))
        if arms:
            for sd, x in (('L', 1), ('R', -1)):
                oy = loc[other[sd]].y; hy = max(-0.24, min(0.2, -0.03 + 0.55 * oy))
                tgt(T, 'hand.' + sd, fr, body.hand(P, None, x, (x * 0.245, hy, 0.69 + 0.5 * (hy + 0.03) ** 2))); tgt(T, 'elbow.' + sd, fr, body.map(P, (x * 0.45, 0.35, 1.05)))
    off = {'L': 0.0, 'R': 0.0}                  # the pitch a foot left the floor at
    fb = {sd: body.bones(P)['foot.' + sd] for sd in ('L', 'R')}; f1 = F(t1)
    legs, level = _keys(T['foot.L'], 'location'), _keys(arm, 'pose.bones["foot.L"].rotation_euler')
    before, after = [k for k in legs if k < f0], [k for k in legs if k > f1]
    for fr in ([max(before)] if before else []) + ([min(after)] if after else []):
        if fr not in level:                     # the poses before and after: the feet blend in and out with the legs
            for sd in ('L', 'R'): pose_bone(arm, 'foot.' + sd, fr)
    for fr in range(f0, f1 + 1):
        pitch = {}
        for sd, (h, u) in feet[fr].items():
            p_ = body.toe_pitch(fb[sd], h)
            if u is None: off[sd] = pitch[sd] = p_
            else: v = min(1.0, 2 * u); pitch[sd] = min(p_, off[sd] * (1 - v * v * (3 - 2 * v)))   # never the toes below the floor
        _feet_level(arm, fr, pitch)
    pose_bone(arm, 'spine', f0, lean)
    if settle: pose_bone(arm, 'spine', F(t0 + N * dt), lean); pose_bone(arm, 'spine', F(t1), 0)
    else: pose_bone(arm, 'spine', F(t1), lean)
    return t1
def _path(path, floor=0.0):
    """a path [(x, y), ...] on floor z: (at(d), the point d m along it; tan(d), its direction there, over 0.6 m of it; its
    length). walk()'s, and an own rig's root"""
    Q = [Vector((p[0], p[1], floor)) for p in path]; segs = [(Q[i + 1] - Q[i]).length for i in range(len(Q) - 1)]; Lt = sum(segs)
    def at(d):
        d = max(0.0, min(Lt, d))
        for i, l in enumerate(segs):
            if d <= l or i == len(segs) - 1: return Q[i] + (Q[i + 1] - Q[i]) * (d / l if l else 0)
            d -= l
    def tan(d):
        v = at(d + 0.3) - at(d - 0.3); return v.normalized() if v.length > 1e-6 else Vector((0, 1, 0))
    return at, tan, Lt
def _feet_level(arm, fr, pitch):
    """key foot.L/R at FRAME fr level against the root (as it lies in the rest pose), whatever the shin's turn: each turned
    pitch[side] deg about the ankle, + the heel up"""
    e = _rig(arm, fr)
    if e is None: S.sc.frame_set(fr); e = arm
    B = arm.data.bones
    for sd, a in pitch.items():
        fo, sh = B['foot.' + sd].matrix_local.to_3x3(), B['shin.' + sd].matrix_local.to_3x3()
        want = Matrix.Rotation(math.radians(a), 3, 'X') @ fo
        r = (fo.inverted() @ sh @ e.pose.bones['shin.' + sd].matrix.to_3x3().normalized().inverted() @ want).to_euler('XYZ', arm.pose.bones['foot.' + sd].rotation_euler)
        pose_bone(arm, 'foot.' + sd, fr, *(math.degrees(v) for v in r))
def turn(fig, t0, t1, facing, shuffle=True):
    """turn on the spot to a compass facing between t0 and t1 (standing figures; the root keyed every frame, eased): the feet
    stay where they stood, each in its turn stepping (a small lift) to its stance under the hips at the new facing, as wide as
    it stood. shuffle=False: the feet turn with the body. An own rig: its turn clip, else a shuffle of its walk, else idle"""
    if _clips.is_own(fig): return _clips.turn(fig, t0, t1, facing)
    arm, T = _fig(fig); f0, f1 = F(t0), F(t1); e = _rig(arm, f0)
    if e is None: S.sc.frame_set(f0); e = arm
    loc = tuple(e.location); rx, ry, r0 = (math.degrees(a) for a in e.rotation_euler); P = _body(arm)
    r1 = facing_rot(facing); r1 += 360 * round((r0 - r1) / 360)
    was = {sd: (_world_at(arm, f0), _loc_at(T['foot.' + sd], f0)) for sd in ('L', 'R')} if shuffle else {}   # where each foot stands
    for fr in range(f0, f1 + 1):
        u = (fr - f0) / float(f1 - f0) if f1 > f0 else 1.0
        place(arm, fr, loc, (rx, ry, r0 + (r1 - r0) * u * u * (3 - 2 * u)), unwrap=False)
    if shuffle:
        inv = {fr: _world_at(arm, fr).inverted() for fr in range(f0, f1 + 1)}
        for sd, x, u in (('L', 1, 0.33), ('R', -1, 0.66)):
            ta, tb = t0 + (t1 - t0) * (u - 0.16), t0 + (t1 - t0) * (u + 0.16)
            mw0, l0 = was[sd]; start = mw0 @ l0
            end = (x * abs(l0.x), body.fy(P, 0.01), P['ankle_h']); to = inv[f1].inverted() @ Vector(end)
            for fr in range(f0, f1 + 1):
                v = min(1.0, max(0.0, (sec(fr) - ta) / (tb - ta)))
                if fr == f1: tgt(T, 'foot.' + sd, fr, end); continue
                l_ = inv[fr] @ start.lerp(to, v * v * (3 - 2 * v)); l_.z += (P['turn_z'] - P['ankle_h']) * math.sin(math.pi * v)
                tgt(T, 'foot.' + sd, fr, tuple(l_))
    _feet_rest(arm, f1)
def act(fig, t0, verb, t1=None, loop=None, layer=None):
    """an own rig's clip by its verb (any in its clip table, a custom one too: 'wag_tail') from t0: a one-shot its own
    length unless t1 is given, a loop to t1 or to its next play; loop and layer ('base' | 'over', added over the base)
    the clip's unless given. A humanoid has no clips: its moves are the helpers above"""
    if not _clips.is_own(fig): sys.exit('previz kit: act() plays an own rig\'s clips; %s is a humanoid: use stand, walk, sit and the other helpers' % fig_name(fig))
    return _clips.act(fig, t0, verb, t1, loop, layer)
from . import clips as _clips   # (at the end: clips.py reads this module's helpers)
