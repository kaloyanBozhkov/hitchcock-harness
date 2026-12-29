"""A thought bubble over a character's head (kit/nametag.py's sibling): it pops up, follows the head, and two dots lead down to it. In a scene
script, after figure() and before its shots:

    bubble(anna, apple, t=1.2)                 pops up at 1.2 s and holds the scene's own thing: an object, or the empty its parts hang on, its
                                               front to -Y and its foot down, of any size. It turns a little by itself
    bubble(anna, 'pictures/beach.png', t=3)    holds something else from then on: a picture of the film's
    bubble(anna, 'empty', t=4)                 is there and holds nothing
    bubble(anna, None, t=5)                    pops away
    thinking_shot(anna, 1, 5)                  a shot with room for it: her face in the lower two thirds (after the bubbles)
        blur      how far out of focus what it holds is: 0 sharp, 0.5 one can guess, 1 hardly
        size      'small', 'normal' (left out), 'large', or a number: that many times the normal one
        lean      which side of the head it goes to: 'left' or 'right' in the picture; left out, to the picture's middle

It is as large in every picture (WIDE of its short side), turned to the lens, and gives off its own paper white, so it reads on a phone before any wall. What it
holds is the film's own look: lit, shaded and with a line round it as the characters are. In each cut fits() finds one place for it: clear
over the head (and its name tag), over nobody's face and no other bubble (several in a cut are all of one size, one higher than its neighbour), inside the safe part of the picture (SAFE); it gets smaller for that,
down to LEAST. Where nothing fits it is left out of the whole shot, and run() says so. The take JSON has it as `bubbles`.

fits(), dots(), cloud() and the timing are plain Python: tools/previz/test_bubble.py."""
import json, math, os, sys

from .nametag import soft, spans

__all__ = ['bubble', 'thinking_shot']
KEY = 'hh_bubbles'
WIDE = 0.46                     # its width, of the picture's short side
HIGH = 0.80                     # its height, of its width
SIZES = {'small': 0.75, 'normal': 1.0, 'large': 1.25}
LEAST = 0.55                    # with little room it gets this small at most, of WIDE
SAFE = 0.08, 0.05, 0.15         # what the apps lay over a picture: of its height at the top, of its width at the sides, of its height at the foot
GAP = 0.21                      # from the head up to the bubble, of its width: the dots' way
RISES = 1.0, 2.2, 3.4, 4.9, 6.0         # how far up it stands, times GAP: higher where a neighbour's bubble is in the way
LEANS = 0.30, 0.42, 0.18, 0.55, 0.06, 0.0     # how far beside the head's middle it stands, of its width: the first that has room
SOLID = 'MESH', 'CURVE', 'FONT', 'SURFACE', 'META'      # what can be seen of a thing
FOOT = 0.80                     # thinking_shot(): the chin is not lower than this
DOTS = (0.055, 0.26), (0.088, 0.70)      # the two dots: how large, of its width; how far up from the head to the bubble
HELD = 0.66, 0.60               # what it holds is at most so wide and so high, of its width
TIP = 14                        # deg: it is tipped to the lens by so much, so its top shows
PHOTO = 1.1                     # how much of it the picture of a blurry one covers, of its width
ROOMY = 0.3                     # m: it keeps so far from the room's walls and ceiling, nearer to the lens where it has to
FLAT = 0.6                      # what it holds is so deep, of its own depth: the bubble is large out there, and its front would come at the lens
RIM = 1.5                       # its line, times the look's round the characters
PAPER, SHADE = '#fffaf0', '#ddd3ea'
POP = 5                         # frames in which a part of it springs up
LATER = 0, 2, 4, 6              # when: the small dot, the large one, the bubble, what it holds
GOES = 3                        # frames in which it bursts
BUMPS = (-0.335, 0.045, 0.150), (-0.175, 0.205, 0.165), (0.045, 0.235, 0.165), (0.250, 0.150, 0.165), (0.345, -0.035, 0.150), (0.200, -0.200, 0.160), (-0.030, -0.235, 0.165), (-0.245, -0.170, 0.160)


# ---------------------------------------------------------------- where and when (plain Python)
def refused(head):
    """why a head can have no bubble in a cut, whatever its size, or None. head: a figure's on every frame, (left, right, top), as shares of the picture"""
    top, x = way(head)
    if any(not 0 < v < 1 for v in x): return 'its head is not in the picture all the time'
    return 'its head is under the safe part of the picture' if max(top) > 1 - SAFE[2] else None


def places(want, heads, k):
    """[(how far beside the head's middle, of its width; how far up, times its gap; its boxes() on some frames)]: where one of k of its size has room, the
    best first. want: dict(who, wide, high, gap, lean): its size as shares of the picture, -1 or 1 for a side; heads: {who: (left, right, top) on every
    frame} of all in the picture, whose faces go on below that"""
    top, x = way(heads[want['who']]); w, h, g = (k * want[q] for q in ('wide', 'high', 'gap')); side = want['lean'] or (1 if sum(x) / len(x) <= 0.52 else -1); n = range(len(x)); out = []
    others = [[(*o[i][:2], o[i][2], 9.0) for i in n] for who, o in heads.items() if who != want['who']]
    for rise, off in [(r, s * q) for r in RISES for q in LEANS for s in ((side,) if want['lean'] else (side, -side))]:
        at = [boxes(x[i] + off * w, top[i] - rise * g - h / 2, x[i], top[i], w, h) for i in n]; b = [q[0] for q in at]
        if min(q[0] for q in b) < SAFE[1] or max(q[1] for q in b) > 1 - SAFE[1] or min(q[2] for q in b) < SAFE[0]: continue
        if not any(crossed(m, o[i]) for o in others for i, q in enumerate(at) for m in q): out.append((off, rise, at[::4] + at[-1:]))
    return out


def crossed(a, b): return a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]


def fits(wants, heads):
    """({who: (how much of its size it has in a cut, how far beside the head's middle, how far up)}, {who: why it has no place}): all of them as large as they
    can all be, none and none of its dots over another; when that can't be, without the one that has the least room. (places()'s words)"""
    no = {w['who']: why for w in wants for why in [refused(heads[w['who']])] if why}; left = [w for w in wants if w['who'] not in no]
    while left:
        for k in [1 - i / 20 for i in range(20)]:
            if any(k * w['size'] < LEAST - 1e-9 for w in left): break
            may = [places(w, heads, k) for w in left]; got = _choose(may, [], [4000]) if all(may) else None
            if got: return {w['who']: (k, *q[:2]) for w, q in zip(left, got)}, no
        room = [len(places(w, heads, LEAST / w['size'])) for w in left]; no[left.pop(room.index(min(room)))['who']] = 'no room over its head'
    return {}, no


def _choose(may, got, tries):
    """one place of each list so that no two are in each other's way, or None (or after so many tries)"""
    if len(got) == len(may): return got
    for q in may[len(got)]:
        tries[0] -= 1
        if tries[0] < 0: return None
        if any(crossed(a, b) for o in got for m, n in zip(q[2], o[2]) for a in m for b in n): continue
        out = _choose(may, got + [q], tries)
        if out: return out
    return None


def dots(x, y, hx, hy, w, h):
    """[(x, y, how far across)] of the two dots between a head, its middle and top hx and hy, and its bubble, w by h, its middle at x, y"""
    u, v = x + (hx - x) * 0.45, y + h * 0.42; return [(hx + (u - hx) * k, hy + (v - hy) * k, 2 * r * w) for r, k in DOTS]


def boxes(x, y, hx, hy, w, h):
    """(left, right, top, foot) of a bubble and of its two dots"""
    return [(x - w / 2, x + w / 2, y - h / 2, y + h / 2)] + [(a - d / 2, a + d / 2, b - d / 2 * h / w / HIGH, b + d / 2 * h / w / HIGH) for a, b, d in dots(x, y, hx, hy, w, h)]


def way(head):
    """(the head's top on every frame, evened out and never under the head's own; its middle)"""
    n = 8; return soft([min(h[2] for h in head[max(0, i - n):i + n + 1]) for i in range(len(head))]), soft([(l + r) / 2 for l, r, _ in head])


def lay(head, wide, high, gap, k, off, rise=1.0):
    """[(its middle's x and y, the head's x and top)] of the bubble on every frame of a cut (fits()'s words)"""
    return [(x + off * k * wide, t - rise * k * gap - k * high / 2, x, t) for t, x in zip(*way(head))]


def sprung(f, first):
    """how large a part is on frame f that springs up from first on: nothing, a little too much, itself"""
    u = (f - first + 1) / POP; return 0.0 if u <= 0 else 1.0 if u >= 1.6 else math.sin(min(u, 1.6) * math.pi / 1.6 * 0.5) * (1 + 0.18 * math.sin(math.pi * u / 1.6))


def burst(f, last):
    """how large it is on frame f when it is gone after last: it swells, then it isn't there"""
    k = GOES - (last - f); return 1.0 if k <= 0 else 1 + 0.07 * k


def cloud(grow=0.0, n=240):
    """the bubble's outline, [(x, y)] round its middle, 1 wide: as far as its bumps go, each grown by so much"""
    out = []
    for i in range(n):
        a = math.tau * i / n; c, s = math.cos(a), math.sin(a); far = 0.0
        for x, y, r in BUMPS:
            along, r = x * c + y * s, r + grow; q = r * r - (x * x + y * y - along * along)
            if q > 0: far = max(far, along + math.sqrt(q))
        out.append((far * c, far * s))
    return out


# ---------------------------------------------------------------- in the scene
def _reset(): pass
def _all():
    from .core import S
    return json.loads(S.sc.get(KEY) or '[]')


def bubble(fig, holds='empty', t=0.0, blur=0.0, size='normal', lean=None):
    """what fig thinks from t on (the module's doc)"""
    from .core import S, empty
    from .figures import FIGS
    arm = fig[0] if isinstance(fig, (tuple, list)) else fig; who = getattr(arm, 'name', None) or str(arm).strip().upper().replace(' ', '_'); stop = lambda why: sys.exit('previz kit: bubble(%s): %s' % (who, why))
    if who not in FIGS: sys.exit('previz kit: bubble(): no figure %s here (%s)' % (who, ', '.join(FIGS) or 'none yet'))
    number = lambda v, a, b: not isinstance(v, bool) and isinstance(v, (int, float)) and a <= v <= b
    if not number(t, 0, S.dur - 1e-9): stop('t is a second of the scene, 0 to %.2f (got %r)' % (S.dur, t))
    if not number(blur, 0, 1): stop('blur is a number from 0 to 1 (got %r)' % (blur,))
    big = SIZES.get(size, size)
    if not number(big, 0.5, 2): stop('size is %s, or a number from 0.5 to 2 (got %r)' % (', '.join(map(repr, SIZES)), size))
    if lean not in (None, 'left', 'right'): stop('lean is left or right (got %r)' % (lean,))
    rec = dict(who=who, t=float(t), size=float(big), blur=float(blur), lean={'left': -1, 'right': 1}.get(lean), kind=None, thing=None)
    if holds == 'empty': rec['kind'] = 'empty'
    elif isinstance(holds, str):
        path = os.path.realpath(os.path.join(S.film_dir, holds))
        if not path.startswith(os.path.realpath(S.film_dir) + os.sep) or not os.path.isfile(path): stop('no picture %s in the film folder' % holds)
        rec.update(kind='picture', thing=holds)
    elif holds is not None:
        if not hasattr(holds, 'matrix_world'): stop('it holds an object of the scene, a picture\'s path, \'empty\' or None (got %r)' % (holds,))
        rec.update(kind='thing', thing=_ready(holds, empty('bubble-held-%s-%d' % (who, len(_all())))).name)
    S.sc[KEY] = json.dumps([q for q in _all() if (q['who'], q['t']) != (who, rec['t'])] + [rec])


def thinking_shot(fig, t0=0.0, t1=None, id=None, side=0.0, push=0.05, up=0.0, lens=47, **more):
    """a shot() of one figure and what it thinks: its face in the lower two thirds of the picture, a bubble of full size over it (close_up() has the face alone).
    side, up: the camera so many degrees to the figure's left and above its eyes; push: how much nearer it comes; everything else as shot()'s. Returns its id"""
    from .cameras import SHOTS, shot, vfov
    from .core import F, S, ring
    from .figures import FIGS, _body, _clips, _fig, _rig, facing_now
    from . import body as body_
    from mathutils import Vector
    arm = _fig(fig)[0]; who = arm.name; t1 = S.dur if t1 is None else t1
    if _clips.is_own(fig): return _clips.refuse(fig, 'thinking_shot')
    K = sys.modules['kit.talk']; P = _body(arm); x, y, lo, hi = K.head_box(P); e = _rig(arm, F(t0)); M = e.matrix_world @ e.pose.bones['head'].matrix @ arm.data.bones['head'].matrix_local.inverted()
    mid = M @ Vector(((x[0] + x[1]) / 2, body_.bones(P)['head'][0][1], (lo + hi) / 2)); ratio = S.aspect[0] / S.aspect[1]; k = arm.scale[0]; tall, wide = (hi - lo) * k, (x[1] - x[0]) * k
    size = max([r['size'] for r in _all() if r['who'] == who], default=1.0); N = sys.modules['kit.nametag']; tag = N.tag_of(who); top = SAFE[0] + size * WIDE * min(1.0, ratio) * (HIGH + GAP) + 0.02 + (N.tall(tag) + N.clear(tag) if tag else 0.0)
    high = max(tall / (FOOT - top), wide / (0.84 * ratio)); ang = facing_now(arm, t0) + side; at = lambda d: ring(mid, ang, d * math.cos(math.radians(up)), d * math.sin(math.radians(up))); d = high / (2 * math.tan(math.radians(vfov(lens) / 2))); own = more.pop('move', None)
    sid = shot(id if id is not None else str(len(SHOTS) + 1), t0, t1, lens, at(d * (1 + push)), mid, in_frame=more.pop('in_frame', [who]), fy=1 - 2 * (top + tall / high / 2), focus=who, move=own or (dict(pos=at(d)) if push else None), **more)
    SHOTS[-1]['thinks'] = who; return sid


def _parts(o, more=()): return [q for q in [o, *o.children_recursive] if q.type in SOLID or q.type in more]


def _ready(o, held):
    """a thing of any size hung on an empty, its middle there and 1 wide or high at most (HELD), marked for the look's line (kit/style.py)"""
    import bpy
    from mathutils import Matrix
    from .style import LINED
    if o.parent and o.parent.name.startswith('bubble-held-'): bpy.data.objects.remove(held); return o.parent          # (it is in a bubble already: the same one again, as large)
    bpy.context.view_layer.update(); ps = _parts(o); dg = bpy.context.evaluated_depsgraph_get(); c = [q.matrix_world @ v.co for q in ps for v in q.evaluated_get(dg).to_mesh().vertices]; lo, hi = ([f(p[i] for p in c) for i in range(3)] for f in (min, max))
    if not ps: sys.exit('previz kit: bubble(): %s has nothing to see on it' % o.name)
    k = min(HELD[0] / max(1e-6, hi[0] - lo[0]), HELD[1] / max(1e-6, (hi[2] - lo[2]) * math.cos(math.radians(TIP)) + (hi[1] - lo[1]) * FLAT * math.sin(math.radians(TIP)))); o.parent = held; o.matrix_parent_inverse = Matrix.Scale(k, 4) @ Matrix.Translation([-(a + b) / 2 for a, b in zip(lo, hi)])
    for q in ps: q[LINED] = 1.0; q.visible_shadow = False
    for q in _parts(o, ('LIGHT',)): q.hide_render = True          # (till build() shows it: a plate, or a shot it has no room in, has none)
    return held


def _colour():
    """(the line's colour, linear; how wide the look's line is, of the picture's height): the film's own, else a dark one"""
    from .beauty import Refused, film_style
    from .core import S
    from .nametag import _ink
    try: return list(film_style(S.film_dir)['materials']['outline']['color']), _ink() or 0.0026
    except (Refused, KeyError): return [0.05, 0.02, 0.015], 0.0026


def _deep(px, wide=1.0):
    """a function of (dx, dy): how far inside the bubble, moved by so much, each pixel of a picture `wide` of its widths across is"""
    import numpy as np
    a = ((np.arange(px) + 0.5) / px - 0.5) * wide; X, Y = np.meshgrid(a, a); return lambda dx, dy: np.max([r - np.hypot(X - dx - x, Y - dy - y) for x, y, r in BUMPS] + [0.30 - np.hypot((X - dx) * 0.9, (Y - dy) * 1.35)], axis=0)


def _painting(px=512):
    """the bubble's paper: white, a soft fold of shade along its lower right side"""
    import numpy as np
    from .picture import rgb
    deep = _deep(px); k = np.clip((deep(-0.022, 0.036) + 0.008) / 0.022, 0, 1); k = (k * k * (3 - 2 * k))[..., None]; return np.array(rgb(PAPER)) * k + np.array(rgb(SHADE)) * (1 - k)


def _flat(name, ring, line, material, ink):
    """a flat shape of a ring of points, painted by where they are (-0.5 to 0.5), and the line behind it, a wider ring"""
    import bpy
    n = len(ring); me = bpy.data.meshes.new(name); me.from_pydata([(x, y, 0) for x, y in ring] + [(x, y, -0.004) for x, y in line], [], [tuple(range(n)), tuple(range(n, 2 * n))])
    me.materials.append(material); me.materials.append(ink); me.polygons[1].material_index = 1; uv = me.uv_layers.new(name='uv')
    for l in me.loops: x, y, _ = me.vertices[l.vertex_index].co; uv.data[l.index].uv = (x + 0.5, y + 0.5)
    me.update(); return me


def _card(path, view):
    """a picture on a card, its middle at 0, as large as what a bubble holds"""
    import bpy
    from .backdrop import _painted, _read
    from .core import S
    img = _read(os.path.join(S.film_dir, path), 512); a = img.shape[1] / img.shape[0]; w = min(HELD[0], HELD[1] * a) / 2; h = w / a
    me = bpy.data.meshes.new('bubble-picture'); me.from_pydata([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(name='uv')
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = c
    me.materials.append(_painted(img, view)); return me


def _photo(objects, held, size, blur, d):
    """what hangs on `held` as the lens d metres before it sees it, out of focus: a mesh with that picture on it, cut along the bubble"""
    import bpy
    import numpy as np
    from mathutils import Matrix
    from .beauty import out_dir
    from .core import S
    px = 320; sc = bpy.data.scenes.new('bubble-photo'); cd = bpy.data.cameras.new('bubble-photo'); cd.type = 'ORTHO'; cd.ortho_scale = PHOTO * size; c = bpy.data.objects.new('bubble-photo', cd); path = os.path.join(out_dir(), 'bubble-photo.png'); r = sc.render
    lamps = [o.copy() for o in S.sc.objects if o.type == 'LIGHT' and not o.hide_render and not o.get('hh_place') and o not in objects]
    for o in lamps: o.light_linking.receiver_collection = o.light_linking.blocker_collection = None        # (they name every character, which would all be worked out a second time)
    for o in dict.fromkeys([c, *objects, *held, *lamps]): sc.collection.objects.link(o)          # (a picture's card is what hangs there, and it hangs on nothing)
    c.location = (0, 0, d); sc.camera = c; sc.world = S.sc.world; r.engine = S.sc.render.engine; r.resolution_x = r.resolution_y = px; r.film_transparent = True; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'; r.filepath = path
    sc.view_settings.view_transform = S.sc.view_settings.view_transform; sc.eevee.taa_render_samples = 16; sc.frame_set(1); bpy.ops.render.render(write_still=True, scene=sc.name)
    im = bpy.data.images.load(path); a = np.empty(px * px * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(px, px, 4); bpy.data.images.remove(im); os.remove(path); bpy.data.scenes.remove(sc); [bpy.data.objects.remove(o) for o in [c, *lamps]]
    from .picture import lin
    a = np.dstack([lin(a[..., :3]) * a[..., 3:], a[..., 3]]); s = px / PHOTO * (0.008 + 0.06 * blur); n = int(3 * s); g = np.exp(-0.5 * (np.arange(-n, n + 1) / s) ** 2); g /= g.sum()
    for axis in (0, 1): a = np.apply_along_axis(np.convolve, axis, a, g, 'same')
    a = (a * np.clip(_deep(px, PHOTO)(0, 0) / 0.02, 0, 1)[..., None]).astype(np.float32); im = bpy.data.images.new('bubble-photo', px, px, alpha=True, float_buffer=True); im.alpha_mode = 'PREMUL'; im.pixels.foreach_set(a.ravel()); im.update(); im.pack()
    m = bpy.data.materials.new('bubble-photo'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); t, em, no, mx, out = (nt.nodes.new('ShaderNode' + k) for k in ('TexImage', 'Emission', 'BsdfTransparent', 'MixShader', 'OutputMaterial')); t.image = im
    for p, q in ((t.outputs['Color'], em.inputs['Color']), (t.outputs['Alpha'], mx.inputs[0]), (no.outputs[0], mx.inputs[1]), (em.outputs[0], mx.inputs[2]), (mx.outputs[0], out.inputs['Surface'])): nt.links.new(p, q)
    m.surface_render_method = 'BLENDED'; me = bpy.data.meshes.new('bubble-photo'); me.from_pydata([(x * PHOTO / 2, y * PHOTO / 2, 0) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(name='uv')
    for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = q
    me.materials.append(m); return me


def _far(s_, t, box):
    """how far from the lens a box of the picture is still well inside the scene's room (its walls and its ceiling), or no matter how far"""
    from .cameras import cam_state, hfov, vfov
    from .core import S
    room = getattr(S.room, 'bounds', None)
    if not room: return math.inf
    pos, yaw, pitch, _, diag = cam_state(s_, t); y, p = math.radians(yaw), math.radians(pitch); f = math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p); r = math.sin(y), -math.cos(y), 0.0; u = -math.sin(p) * math.cos(y), -math.sin(p) * math.sin(y), math.cos(p); tx, ty = (math.tan(math.radians(q(diag) / 2)) for q in (hfov, vfov)); out = math.inf
    for a in box[:2]:
        for b in box[2:]:
            way_ = [f[i] + r[i] * tx * (2 * a - 1) + u[i] * ty * (1 - 2 * b) for i in range(3)]
            out = min([out] + [(room[w > 0][i] - math.copysign(ROOMY, w) - pos[i]) / w for i, w in enumerate(way_) if abs(w) > 1e-6 and (room[w > 0][i] - math.copysign(ROOMY, w) - pos[i]) / w > 0])
    return max(0.5, out)


def _lens(s_, f):
    """the shot's camera on frame f, as its keys have it (its hand's shake too): (place, turn)"""
    from mathutils import Euler, Vector
    from .core import fcurve
    c = s_['obj']; at = lambda p: [fc.evaluate(f) if (fc := fcurve(c, p, i)) else getattr(c, p)[i] for i in range(3)]; return Vector(at('location')), Euler(at('rotation_euler')).to_quaternion()


def build():
    """run()'s, after the name tags: every bubble in every cut it fits in, keyed on each frame. Returns the take JSON's `bubbles`"""
    import bpy
    from mathutils import Quaternion
    from .cameras import PLAN, SHOTS, cam_state, hfov, vfov
    from .core import S, F, sec, set_interp
    from .beauty import is_grey
    from .cast import beauty
    from .figures import FIGS, clear_probes
    N = sys.modules['kit.nametag']; recs = sorted((r for r in _all() if r['who'] in FIGS), key=lambda r: r['t']); out = []
    if not recs: return out
    ink, line = _colour(); ratio = S.aspect[0] / S.aspect[1]; short = min(1.0, ratio); view = S.sc.view_settings.view_transform; rim = RIM * line / (WIDE * short); from .backdrop import _painted
    paper, dark = _painted(_painting(), view), N._paint('bubble-line', ink); paper.name = 'bubble-paper'; shape = _flat('bubble', cloud(), cloud(rim), paper, dark); done = set()
    ball = lambda r: [(r * math.cos(math.tau * i / 40), 0.86 * r * math.sin(math.tau * i / 40)) for i in range(40)]; rounds = [_flat('bubble-dot', ball(r), ball(r + rim), paper, dark) for r, _ in DOTS]
    def new(name, me=None, parent=None):
        o = bpy.data.objects.new(name, me); S.sc.collection.objects.link(o); o.parent = parent; o.visible_shadow = False; o['hh_bubble'] = True; return o
    def key(o, f, at, k, turn=None):
        o.location = at; o.scale = (k,) * 3 if not hasattr(k, '__len__') else k; o.keyframe_insert('location', frame=f); o.keyframe_insert('scale', frame=f)
        if turn is not None: o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = turn; o.keyframe_insert('rotation_quaternion', frame=f)
    def seen(objs, frames):
        for o in objs:
            for f, hidden in ((0, True), (frames[0], False), (frames[-1] + 1, True)): o.hide_render = hidden; o.keyframe_insert('hide_render', frame=f)
            set_interp(o, 'CONSTANT', 'hide_render')
    for lab, i, t0, t1 in PLAN:
        s_ = SHOTS[i]; a, b = F(t0), max(F(t0) + 1, F(t1)); frames = range(a, b); heads = {}; want = []
        for n in s_['in_frame']:
            if n not in FIGS: continue
            tag = N.tag_of(n); lift = N.tall(tag) + N.clear(tag) if tag else 0.0; heads[n] = [(l, r, top - lift) for l, r, top, z in N._heads(s_, n, frames)]
        for who in dict.fromkeys(r['who'] for r in recs):
            mine = [(r, max(a, F(since)), min(b, F(till) if till < math.inf else b)) for r, since, till in spans([r for r in recs if r['who'] == who])]; mine = [m for m in mine if m[1] < m[2] and m[0]['kind']]
            if not mine or who not in heads: continue
            size = max(m[0]['size'] for m in mine); want.append(dict(who=who, mine=mine, size=size, wide=size * WIDE * short / ratio, high=size * WIDE * HIGH * short, gap=size * WIDE * GAP * short, lean=mine[0][0]['lean']))
        want.sort(key=lambda w: sum(h[0] + h[1] for h in heads[w['who']])); got, no = fits(want, heads) if want else ({}, {})
        for who, why in no.items(): out.append(dict(who=who, shot=lab, why=why)); print('previz kit: bubble of %s: left out of shot %s (%s)' % (who, lab, why))
        for w in want:
            if w['who'] not in got: continue
            who, mine, size, wide, high, gap = (w[q] for q in ('who', 'mine', 'size', 'wide', 'high', 'gap')); k, off, rise = got[who]; first, last = mine[0][1], mine[-1][2]; part = slice(first - a, last - a)
            spot = lay(heads[who][part], wide, high, gap, k, off, rise)
            root = new('bubble-%s-%s' % (who, lab)); body = new(root.name + '-paper', shape, root); two = [new(root.name + '-dot', me, root) for me in rounds]; comes, goes = first > a, last < b; geo = {}
            far = min(_far(s_, sec(f), boxes(*p, k * wide, k * high)[0]) for f, p in zip(range(first, last), spot))
            for f, (x, y, hx, hy) in zip(range(first, last), spot):
                diag = cam_state(s_, sec(f))[4]; d = min(far, N._sharp(s_, sec(f))); h_ = 2 * d * math.tan(math.radians(vfov(diag) / 2)); w_ = 2 * d * math.tan(math.radians(hfov(diag) / 2)); W = k * size * WIDE * min(w_, h_); at, turn = _lens(s_, f); key(root, f, at, 1.0, turn)
                lx = lambda u, v, z=0.0, w_=w_, h_=h_, d=d: ((u - 0.5) * w_, (0.5 - v) * h_, -d + z); up = lambda j: (sprung(f, first + LATER[j]) if comes else 1.0) * (burst(f, last - 1) if goes else 1.0); breath = 1 + 0.012 * math.sin(math.tau * 0.45 * sec(f))
                key(body, f, lx(x, y), max(1e-4, W * up(2) * breath))
                for j, (o, (u, v, _)) in enumerate(zip(two, dots(x, y, hx, hy, k * wide, k * high))): key(o, f, lx(u, v + 0.004 * math.sin(2.2 * sec(f) + j), 0.01), max(1e-4, W * up(j)))
                geo[f] = lx, x, y, W, d
            seen([body, *two], range(first, last))
            for r, c, e in mine:
                if r['kind'] == 'empty': continue
                fs = range(c, e); held = bpy.data.objects[r['thing']] if r['kind'] == 'thing' else new(root.name + '-held', _card(r['thing'], view)); parts = _parts(held, ('LIGHT',)); parts += [q for o in parts for q in [bpy.data.objects.get(o.name + '-ink')] if q]; W, d = geo[c][3:]
                for q in parts: q.hide_render = False
                if beauty() and any(is_grey(q.active_material) for q in parts if q.type != 'LIGHT' and q.active_material): sys.exit('previz kit: bubble(%s): %s is one of the kit\'s greys, and a finished shot shows none: give it a material of its own (setmat())' % (who, r['thing']))
                if r['kind'] == 'thing' and held.name in done:              # (a second time, in another cut, another bubble or this one: its own copy, or one would have the keys of two)
                    held, parts = _again(held, parts, new)
                done.add(held.name); lean_ = Quaternion((1, 0, 0), math.radians(-90 + TIP)) if r['kind'] == 'thing' else Quaternion()
                if r['blur']:
                    held.parent = None; held.rotation_mode = 'QUATERNION'; held.rotation_quaternion = lean_; held.location = (0, 0, 0); held.scale = (W, W * FLAT if r['kind'] == 'thing' else W, W); me = _photo(parts, [held], W, r['blur'], d); seen(parts, [-2, -1]); held = new(root.name + '-photo', me); parts = [held]; lean_ = Quaternion()
                held.parent = root
                for f in fs:
                    lx, x, y, W, d = geo[f]; q = (sprung(f, c + (LATER[3] if c == first else 0)) if c > a else 1.0) * (burst(f, last - 1) if goes and e == last else 1.0); z = 0.24 * W; q = min(q, 1.0) if r['blur'] else q; k_ = max(1e-4, W * q * (d - 1.5 * z) / d); turn = Quaternion((0, 1, 0), math.radians(16) * math.sin(math.tau * 0.22 * (sec(f) - sec(c)) + 0.6)) if r['kind'] == 'thing' and not r['blur'] else Quaternion()
                    key(held, f, lx(0.5 + (x - 0.5) * (d - z) / d, 0.5 + (y - 0.5) * (d - z) / d, z), (k_, k_ * FLAT, k_) if r['kind'] == 'thing' and not r['blur'] else k_, turn @ lean_)
                seen(parts, [f for f in fs if f >= c + LATER[3] or not (c == first and c > a)] or fs[-1:])          # (its line is as wide however small it is: a speck, before it springs up)
            out.append(dict(who=who, shot=lab, first=first, last=last - 1, size=round(k * size, 2), holds=[r['thing'] or r['kind'] for r, _, _ in mine])); print('previz kit: bubble of %s in shot %s, %.2f of its size' % (who, lab, k * size))
    for o in S.sc.objects:
        if o.get('hh_bubble') and not o.animation_data: o.hide_render = True
    clear_probes(); return out


def _again(held, parts, new):
    """a second one of what a bubble holds, its line too"""
    twin = {held: new(held.name)}
    for o in [q for q in held.children_recursive if q in parts or q.type == 'EMPTY'] + [q for q in parts if q.get('hh_ink')]:
        c = o.copy(); from .core import S
        S.sc.collection.objects.link(c); c.animation_data_clear(); twin[o] = c
    for o, c in twin.items():
        if o.parent in twin: c.parent = twin[o.parent]; c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        for md in c.modifiers:
            for q in (md.node_group.interface.items_tree if md.type == 'NODES' else ()):          # (the line's shell: round the second one)
                if q.item_type != 'SOCKET' or q.in_out != 'INPUT' or q.socket_type != 'NodeSocketObject': continue
                given = getattr(md.properties.inputs, q.identifier)
                if given.value in twin: given.value = twin[given.value]
    return twin[held], [twin[o] for o in parts]
