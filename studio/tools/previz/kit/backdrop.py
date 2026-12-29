"""What stands behind the character: a picture or a plain colour, on one upright plane sized for every shot of the scene (#16).

    backdrop(picture='locations/L01-bakery/L01-bakery-pick-r1-1.png')      after the scene's last shot(), before run()
    backdrop(colours='mint')          a name (picture.COLOURS), or one to three '#rrggbb': base, deep, glow
        blur       how soft, as a share of the frame's height: 0 as it is, 0.005 a little, 0.012 soft, 0.03 only shapes.
                   Left out: the style's (BLUR). The camera's own depth of field comes on top
        flip       the picture turned left to right: its light, and so the key light, comes from the other side
        across     which part of a picture wider than the shots need: 0 its left end, 0.5 the middle, 1 its right end
        light      'left' or 'right': the side the light is on in the picture (flip turns it too). A place.py picture says so
                   itself; for a photo or a paid picture it is measured when left out, and a line says when that is a guess
        distance   metres behind the farthest point a shot aims at (NEAR and more)

The grey previz shows a plain grey plane. The beauty run paints it (apply(), kit/beauty.py's first call point): it only gives
off its own colours, so no light changes the picture and it casts nothing on anyone. Both refuse, before anything renders, a shot
whose frame would show past the edge (named, with its time) and a picture too small for the frame (with the size it needs).
It is made for a talker in one place: it stops working when a figure walks or the cameras go round it.

What the look gets from it, 'light': compass, where the key comes FROM (sun()'s way): SIDE degrees off the camera most of
the scene is seen through, toward the picture's bright side (with a colour away from its glow, which then sets off the head's
shadow side), so a shot from far round may see more of the shadow side; rgb, that light's colour; fill, the whole picture's
colour; behind, how bright it is around the head (all linear, picture.look()). The plane is the object with o['hh_backdrop'].
stand() and fault() are plain Python: tools/previz/test_backdrop.py."""
import hashlib, json, math, os, sys
from . import picture as pictures

__all__ = ['backdrop']  # what a scene script gets from here (from kit import *)
NAME = 'backdrop'
FILES = ('.png', '.jpg', '.jpeg', '.webp')
BLUR = {True: 0.012, False: 0.002}      # by whether the style's textures are soft (Linear) or crisp pixels (Closest)
DEEP = {True: 0.5, False: 1.0}          # a picture's mid tones, by the same: a soft style's pale head stands out from darker ones
SIDE = (30, 60)         # deg: the key's least and most turn from the cameras' side
LOPSIDED = 0.3          # picture.look()'s side at which the turn is the most; a side that is given turns it half way
UNCLEAR = 0.1           # under it a picture has no bright side to speak of
NEAR = 0.5              # m: nearer, the plane would stand in the character
ROOM = 2.5              # the plane is at most this many times what the widest framing shows, looking straight at it
SPARE = 1.02            # a little more than the shots see
GRAZE = 0.25            # a frame corner that looks along the plane, not at it (the cosine to its normal)
FULL = 1080             # the final render's short side: a draft is judged as the final, so it never passes what that refuses
MOST = 3840             # px: the picture as painted, at most this high


class Edge(Exception):
    """A frame that would show past the backdrop, or a picture too small: one plain line"""


# ---------------------------------------------------------------- where it stands (plain Python)
def stand(views, aspect=None, distance=1.8, across=0.5):
    """The plane for views, one dict a sampled frame: {shot, t, w: the seconds it stands for, pos, yaw, pitch, half: (across, up)
    half angles in deg, aim: the point it looks at}. aspect: the picture's width / height (None: a colour, which takes the shape
    the shots need). Returns {compass: the way the plane is square to, looks: the way the camera looks for most of the time,
    centre, size: (w, h) in m, boxes: what each view shows of it, (left, right, low, high) as shares of its size}. Edge when a
    shot would show past it: the one farthest from where most of the scene looks."""
    dot = lambda a, b: sum(x * y for x, y in zip(a, b)); ws = [v['w'] for v in views]
    x, y = (sum(w * f(math.radians(v['yaw'])) for w, v in zip(ws, views)) for f in (math.cos, math.sin))
    way = math.degrees(math.atan2(y, x)) if math.hypot(x, y) > 1e-6 else views[0]['yaw']
    off = lambda v: (v['yaw'] - way + 180) % 360 - 180; main = middle([off(v) for v in views], ws)
    n = (math.cos(math.radians(way)), math.sin(math.radians(way)), 0.0); right = (n[1], -n[0], 0.0)
    depth = max(dot(v['aim'], n) for v in views) + distance; where = lambda v: 'shot %s at %.2f s' % (v['shot'], v['t'])
    seen, straight, past = [], [], []       # what each frame shows of the plane (left, right, low, high); its size there, looked at straight; who looks past
    for v in views:
        yw, p = math.radians(v['yaw']), math.radians(v['pitch']); tx, ty = (math.tan(math.radians(a)) for a in v['half']); go = depth - dot(v['pos'], n)
        f = (math.cos(p) * math.cos(yw), math.cos(p) * math.sin(yw), math.sin(p)); r = (math.sin(yw), -math.cos(yw), 0.0)
        u = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])
        rays = [tuple(f[i] + sx * tx * r[i] + sy * ty * u[i] for i in range(3)) for sx in (-1, 1) for sy in (-1, 1)]
        if go <= 0 or any(dot(d, n) < GRAZE * math.sqrt(dot(d, d)) for d in rays): past.append(v); continue
        pts = [(dot(v['pos'], right) + dot(d, right) * go / dot(d, n), v['pos'][2] + d[2] * go / dot(d, n)) for d in rays]
        straight.append((2 * go * tx, 2 * go * ty)); seen.append(tuple(f_(q[i] for q in pts) for i in (0, 1) for f_ in (min, max)))
    if past:
        raise Edge('%s looks past the backdrop: its camera turns too far from the scene\'s other shots. Bring it round, or leave the shot '
                   'out' % where(max(past, key=lambda v: abs(off(v) - main))))
    l, h = min(b[0] for b in seen), max(b[1] for b in seen); lo, hi = min(b[2] for b in seen), max(b[3] for b in seen)
    shape = aspect or (h - l) / (hi - lo); cover = lambda w, t: max(w, shape * t)       # the width that covers w x t in the picture's shape
    most = ROOM * max(cover(*b) for b in straight); W = cover(h - l, hi - lo)
    if W > most:                            # too far apart: the plane where most of the time is spent looking, and who is outside it
        W = most; cx, cz = (middle([(b[i] + b[i + 1]) / 2 for b in seen], ws) for i in (0, 2))
        over = [max(cx - W / 2 - b[0], b[1] - cx - W / 2, cz - W / shape / 2 - b[2], b[3] - cz - W / shape / 2) for b in seen]
        i = max(range(len(over)), key=over.__getitem__)          # (some frame always is, or all would have fitted)
        first = next(j for j, o in enumerate(over) if o > 0 and views[j]['shot'] == views[i]['shot'])
        raise Edge('%s would show past the backdrop\'s edge (%.2f m at the shot\'s worst): bring its camera nearer to the direction of the '
                   'other shots, or use a wider picture (place.py --wide 2.5) or a plain colour' % (where(views[first]), over[i]))
    W *= SPARE; cx, cz = (l + h) / 2 + (0.5 - across) * max(0.0, W - (h - l) * SPARE), (lo + hi) / 2
    H = W / shape; x0, z0 = cx - W / 2, cz - H / 2
    return dict(compass=way % 360, looks=(way + main) % 360, centre=tuple(n[i] * depth + right[i] * cx for i in (0, 1)) + (cz,), size=(W, H),
                boxes=[((b[0] - x0) / W, (b[1] - x0) / W, (b[2] - z0) / H, (b[3] - z0) / H) for b in seen])


def middle(values, weights):
    """the weighted median: half the weight lies on each side of it"""
    run, half = 0.0, sum(weights) / 2
    for v, w in sorted(zip(values, weights)):
        run += w
        if run >= half - 1e-9: return v


def fault(size, place, views, frame, blur):
    """what is wrong with a picture of size (w, h) px behind a frame of (w, h) px, or None. It may be stretched to twice its size,
    and up to four times under a blur that hides it"""
    need = 1 / min(4.0, 2 + blur * frame[1] / 8)                 # picture px for one frame px
    got, i = min((size[0] * (b[1] - b[0]) / frame[0], i) for i, b in enumerate(place['boxes']))
    if got >= need: return None
    k = need / got; b = place['boxes'][i]
    return ('the picture is too small: %dx%d px, and shot %s shows %d%% of its width. It needs at least %dx%d px, %.1f times as large: '
            'render a place so with place.py --size, or use a plain colour' % (size[0], size[1], views[i]['shot'], round(100 * (b[1] - b[0])),
            math.ceil(size[0] * k), math.ceil(size[1] * k), math.ceil(k * 10) / 10))


def key_compass(looks, side):
    """where the key comes from (sun()'s way): the cameras' side of the character, turned toward the picture's bright side; looks is
    the way most of the scene looks, side picture.look()'s"""
    a = SIDE[0] + (SIDE[1] - SIDE[0]) * min(1.0, abs(side) / LOPSIDED)
    return round((looks + 180 + (a if side >= 0 else -a)) % 360, 1)


# ---------------------------------------------------------------- in the scene
def _views():
    """every second frame of the cut, as stand() takes them (a shot that does not move: its first, for all its time)"""
    from .core import S, F, sec
    from .cameras import SHOTS, PLAN, cam_state, hfov, vfov
    out = []
    for lab, i, t0, t1 in PLAN or [(s['id'], i, s['t0'], s['t1']) for i, s in enumerate(SHOTS)]:
        s = SHOTS[i]; a = s['handheld']; shake = (math.degrees(0.0062 * a), math.degrees((0.0055 + (0.008 if s['jolts'] else 0)) * a))
        last = max(F(t0), F(t1) - 1)                             # (the next shot's first frame is not this one's)
        frames = sorted({*range(F(t0), last + 1, 2), last}) if s['move'] else [F(t0)]
        for f in frames:
            pos, yaw, pitch, _, diag = cam_state(s, sec(f)); m = s['move'] or {}
            aim = max((tuple(s['pt']), tuple(m.get('pt', s['pt']))), key=lambda p: p[0] * math.cos(math.radians(yaw)) + p[1] * math.sin(math.radians(yaw)))
            out.append(dict(shot=lab, t=sec(f), w=max(1e-3, t1 - t0) / len(frames), pos=tuple(pos), yaw=yaw, pitch=pitch, half=(hfov(diag) / 2 + shake[0], vfov(diag) / 2 + shake[1]), aim=aim, i=i))
    return out


def _file(rel):
    """the picture's path and size in px; Edge when it is not one the kit can show as it was meant"""
    import bpy
    from .core import S
    p = os.path.realpath(os.path.join(S.film_dir, rel)); tool = 'file it with tools/blender/photo.py'
    if not p.startswith(os.path.realpath(S.film_dir) + os.sep): raise Edge('the picture %s is outside the film folder: %s' % (rel, tool))
    if not os.path.isfile(p): raise Edge('no picture %s in the film folder' % rel)
    if os.path.splitext(p)[1].lower() not in FILES: raise Edge('%s is not a png, jpg or webp: %s' % (rel, tool))
    if pictures.lies(p): raise Edge('%s lies on its side (a phone photo, turned only by a note in the file): %s' % (rel, tool))
    im = bpy.data.images.load(p); size = tuple(im.size); bpy.data.images.remove(im)
    if not min(size): raise Edge('%s cannot be read as a picture' % rel)
    return p, size


def _place(spec):
    """(the plane, the picture's path and px, the views) for a backdrop()'s words, checked"""
    views = _views(); path = px = None
    if spec['picture']: path, px = _file(spec['picture'])
    place = stand(views, px and px[0] / px[1], spec['distance'], spec['across'])
    return place, path, px, views


def _plane(o, place):
    """o, or a new object, as the plane: x its width, z its height, facing the cameras"""
    import bpy
    from .core import S
    a, b = (s / 2 for s in place['size']); me = bpy.data.meshes.new(NAME)
    me.from_pydata([(-a, 0, -b), (a, 0, -b), (a, 0, b), (-a, 0, b)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new()
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = c
    if o is None: o = bpy.data.objects.new(NAME, me); S.sc.collection.objects.link(o)
    else: o.data = me
    o.location = place['centre']; o.rotation_euler = (0, 0, math.radians(place['compass'] - 90))
    o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
    return o


def _there():
    """backdrop()'s plane: its words are on it (a check's own stand-in for a background is only marked True)"""
    from .core import S
    return next((o for o in S.sc.objects if isinstance(o.get('hh_backdrop'), str)), None) if S.sc is not None else None


def late(id):
    """shot()'s check: the plane is sized for the shots there are when backdrop() is called"""
    if _there() is not None: sys.exit('previz kit: shot %s comes after backdrop(), which is sized for the shots before it: call backdrop() after the last shot()' % id)


def backdrop(picture=None, colours=None, blur=None, flip=False, across=0.5, distance=1.8, light=None):
    """The picture or the plain colour behind the character (the module doc has the words). After the scene's last shot()."""
    from .core import S, grey
    from .cameras import SHOTS
    stop = lambda why: sys.exit('previz kit: backdrop: %s' % why)
    if bool(picture) == bool(colours): stop('give a picture or colours')
    if not SHOTS: stop('call it after the scene\'s last shot(): it is sized for the shots')
    if _there(): stop('a scene has one')
    if getattr(S.room, 'place', None): stop('the scene plays in %s, which is behind everyone already' % S.room.name)
    if blur is not None and not 0 <= blur <= 0.1: stop('blur is a share of the frame\'s height, 0 to 0.1 (got %s)' % blur)
    if not 0 <= across <= 1: stop('across goes from 0 (the picture\'s left end) to 1 (its right end), got %s' % across)
    if not NEAR <= distance <= 20: stop('distance is metres behind the character, %g to 20 (got %s)' % (NEAR, distance))
    if light not in (None, 'left', 'right'): stop('light is \'left\' or \'right\' (got %r)' % (light,))
    if light and colours: stop('light goes with a picture; flip turns a colour\'s light')
    spec = dict(picture=picture, colours=colours if isinstance(colours, str) or not colours else list(colours), blur=blur, flip=bool(flip), across=across, distance=distance, light=light)
    try:
        if colours: pictures.colours(colours)
        place, path, px, views = _place(spec)
        wrong = px and fault(px, place, views, S.film.size(FULL), _usual() if blur is None else blur)
        if wrong: raise Edge(wrong)
    except (Edge, ValueError) as e: stop(e)
    o = _plane(None, place); o['hh_backdrop'] = json.dumps(spec); o.data.materials.append(grey('wall'))
    print('previz kit: backdrop %s, %.1f x %.1f m' % (picture or 'colour %s' % (colours if isinstance(colours, str) else ' '.join(colours)), *place['size']))
    return o


def _soft(style): return style['materials']['texture_filter'] != 'Closest'
def _usual():
    """the film's style's blur, for the previz's check; without a style yet, the sharper one"""
    from .core import S
    from .beauty import Refused, film_style
    try: return BLUR[_soft(film_style(S.film_dir))]
    except Refused: return min(BLUR.values())


def _painted(img, view):
    """the plane's material: img (linear) as it is, whatever the lights and the exposure. view: the scene's view transform"""
    import bpy
    import numpy as np
    from .core import S
    h, w = img.shape[:2]; im = bpy.data.images.new(NAME, w, h, float_buffer=view == 'Standard')
    if view != 'Standard':                                       # the picture through the view's inverse, so that it comes out as itself
        im.colorspace_settings.name = 'AgX Base sRGB'; img = pictures.srgb(img)      # (Blender does that for 8 bits only)
    im.pixels.foreach_set(np.dstack([img, np.ones((h, w))]).astype(np.float32).ravel()); im.update(); im.pack()
    m = bpy.data.materials.new(NAME); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    tex, em, out = (nt.nodes.new(n) for n in ('ShaderNodeTexImage', 'ShaderNodeEmission', 'ShaderNodeOutputMaterial'))
    tex.image = im; tex.extension = 'EXTEND'
    nt.links.new(tex.outputs['Color'], em.inputs['Color']); nt.links.new(em.outputs[0], out.inputs['Surface'])
    d = em.inputs['Strength'].driver_add('default_value').driver; v = d.variables.new(); v.name = 'e'; v.type = 'SINGLE_PROP'
    v.targets[0].id_type = 'SCENE'; v.targets[0].id = S.sc; v.targets[0].data_path = 'view_settings.exposure'; d.expression = 'pow(2, -e)'
    return m


def _read(path, least):
    """a picture file as numbers, linear, not much over `least` px high"""
    import bpy
    import numpy as np
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * im.channels, np.float32); im.pixels.foreach_get(a)
    a = a.reshape(h, w, im.channels)[..., :3]; a = np.repeat(a, 3, axis=2) if a.shape[2] < 3 else a; linear = im.is_float
    bpy.data.images.remove(im); a = pictures.shrunk(a if linear else pictures.lin(a), least); return np.maximum(a, 0)


def apply(B):
    """the beauty run's first call point (kit/beauty.py says what B is and what to return): the plane painted, and its light"""
    from .beauty import Refused
    from .core import S
    o = _there()
    if o is None: return None
    spec = json.loads(o['hh_backdrop']); soft = _soft(B.style)
    blur = BLUR[soft] if spec['blur'] is None else spec['blur']
    try:
        place, path, px, views = _place(spec)
        wrong = px and fault(px, place, views, S.film.size(FULL), blur)
        if wrong: raise Edge(wrong)
    except Edge as e: raise Refused('backdrop: %s' % e)
    boxes = place['boxes']; tall = [b[3] - b[2] for b in boxes]; least = min(MOST, math.ceil(B.size[1] / min(tall)))
    share = middle(tall, [v['w'] for v in views])                # the height the frame shows, as a share of the plane's
    if path: img = _read(path, least)
    else:
        w, h = place['size']; H = min(MOST, round(B.size[1] / share)); x, y = _head(place, views)
        img = pictures.sweep(max(8, round(H * w / h)), H, pictures.colours(spec['colours']), (1 - x if spec['flip'] else x, y), soft, share)
    if spec['flip']: img = img[:, ::-1]
    img = pictures.blurred(img, blur * share * img.shape[0])
    said = path and (spec['light'] or pictures.marked(path))
    if not path: said = 'right'                                  # a colour's glow is no lamp, and always left of the head: the key comes from the other
    if said: side = LOPSIDED / 2 * (-1 if (said == 'left') != spec['flip'] else 1)     # side, never measured, and sets off the head's shadow side
    else: side = pictures.look(img)['side']                      # (the whole picture's: the shots' crop must not turn it)
    if path and not said and abs(side) < UNCLEAR:
        print('previz kit: backdrop: %s has no clear bright side; the key light from the %s is a guess. Say light=\'left\' or \'right\'' % (
              spec['picture'], 'left' if side < 0 else 'right'))
    if path: img = pictures.deepened(img, DEEP[soft])
    h, w = img.shape[:2]; l, r, lo, hi = min(b[0] for b in boxes), max(b[1] for b in boxes), min(b[2] for b in boxes), max(b[3] for b in boxes)
    seen = img[max(0, int(lo * h)):math.ceil(hi * h), max(0, int(l * w)):math.ceil(r * w)]        # what the shots show of it
    light = pictures.look(seen, side if path else -side); light.pop('side')          # (a colour's light has the glow's own tint)
    _plane(o, place); o.data.materials.append(_painted(img, B.style['render']['view_transform']))
    out = dict(kind='picture' if path else 'colour', blur=blur, flip=spec['flip'], size=[round(s, 3) for s in place['size']], light=dict(compass=key_compass(place['looks'], side), **light))
    if path:
        with open(path, 'rb') as fh: out.update(picture=spec['picture'], sha1=hashlib.sha1(fh.read()).hexdigest(), px=list(px), across=spec['across'])
    else: out['colours'] = spec['colours']
    print('previz kit: backdrop: %s, the light from %.0f deg' % (spec['picture'] or out['kind'], out['light']['compass']))
    return out


def _head(place, views):
    """where the middle view's subject stands on the plane, (across, up), 0 to 1"""
    from .cameras import SHOTS
    from .figures import head_world
    v = views[middle(range(len(views)), [v['w'] for v in views])]; s = SHOTS[v['i']]; p = head_world(s['subject'], v['t']) if s.get('subject') else v['aim']
    n = math.radians(place['compass']); c = place['centre']; at = v['pos']; ahead = lambda q: q[0] * math.cos(n) + q[1] * math.sin(n)
    k = (ahead(c) - ahead(at)) / max(1e-6, ahead(p) - ahead(at)); q = [at[i] + (p[i] - at[i]) * k for i in range(3)]
    return (0.5 + ((q[0] - c[0]) * math.sin(n) - (q[1] - c[1]) * math.cos(n)) / place['size'][0], 0.5 + (q[2] - c[2]) / place['size'][1])
