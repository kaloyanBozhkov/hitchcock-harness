"""The look: the film's style on the scene in a beauty run, its second call point (kit/beauty.py). apply(B) puts the frozen
style's materials, outline, lights and render settings on what is there and returns what it did (the record's "look").

The light. One key, a sun, so every place in the scene is lit alike whatever the character's size: from B.background's light
when it gives one ({'compass', 'rgb', 'fill', 'behind'}, all optional: beauty.py), else from the lens's right,
turned by the rig's own angle (RIGS); within MOST degrees of where every face looks (faced()), so a talking face is mostly lit.
One sun cannot do that for two who face each other: then it comes from the cameras' side, both are lit alike, each with a shadow
side, and the run names the shots and faces. The scene script's own lights are for the previz and go out. Nothing is placed for a
shot: the light stays where it is through the cut. The levels are set so that a face turned to the lens shows its texture's own
colours at LIT, a little under white: skin is not blown out by any style.
The shaders, on the characters' and the scene's own materials (their base colour and alpha are kept, the rest is replaced):
    flat        matte: the key, its shadows and the world's light on a plain diffuse surface
    toon        the key's share of the light in `bands` steps, as soft as shadow_edge: the last at the light's colour, the first at shadow_tint and
                fill_ratio, so the shadow is a colour, not a darkness; a rim of light (rim_color) on the edge away from the key. It draws its
                own fill and rim: the rig gives the key's direction and size
    principled  the body's materials stay as they are; the rig lights them
On the way in the base colour is balanced (white_balance: a generated texture has warm light painted into it, so its whites are
cream; balance(), which leaves the face's own skin tone out of the whites) and its saturation scaled.
The face's own meshes (hh_face) are shaded as the skin around them: they take the skin's normals, evened out over the card
(sit()), so a moulded eye under a closed lid does not show; the eye itself sinks with the blink
(shut()); an even skin colour behind the drawing (clean()), or, in pixel art,
no skin at all where nothing painted has to be covered (open_up()). No outline is drawn round them. A painted eye with no light
of its own gets a small one on the key's side (glint(), toon only, and none in pixel art); it is painted on the eye, so a closed lid covers it.
A material whose base colour cannot be read stays as it is, and the run names it.
The outline is the body's shell, pushed out along its normals and seen from inside, as wide as width_px of a 1080 frame at any
distance and lens (outline()). With outline.uneven it is a line drawn by hand (DRAWN): wider here and thinner there, by where it is on
the body, so it stays there as the body moves; with outline.redraw drawn anew every so many frames, the same in every render. A
character's own black parts are then drawn along with it, by their material's name (drawn_parts()).
Left alone: what stands behind (hh_backdrop) or around (hh_place, with its own lamps), glows, volumes; a character's own unlit parts (a black base that gives off its colour or
picture: a drawn eye, the inside of a mouth); the view's exposure; the lens.
The rules (levels(), balance(), unused(), refusals()) are plain Python: tools/previz/test_style_look.py."""
import itertools, math, re, shlex, zlib

__all__ = []
LINED = 'hh_lined'      # on an object of the scene's own that gets the look's line too; its number: how high it is, in m
LIT = 0.92              # a face turned to the lens shows its texture's colour times this, at key_power 1
DIM = 0.26              # before a bright background a character with no ink line is this much darker, or its lit side melts into it
GLOSS = 0.74            # the same with the model's own materials, which shine on top of it
# each rig's key: degrees to the side of the lens and up, and the sun's width with hard and with soft shadows
RIGS = {'sun_sky': dict(side=32, up=36, hard=0.5, soft=8), 'three_point': dict(side=42, up=35, hard=3, soft=18),
        'soft_key': dict(side=34, up=34, hard=5, soft=30)}
MOST = 36               # the key is at most this many degrees to the side of where the faces look
SHADED = 60             # past this from the key a face is mostly in shade
STEP, EDGE = 0.20, {'soft': 0.10, 'hard': 0.012}    # toon: the key's share where the shadow ends, and half its edge
GLINTS = ((0.24, 0.34, 0.27), (-0.28, -0.34, 0.13)) # a painted eye's lights: across (to the key), up, radius, in half eyes
WIDER = 1.25            # shut(): the lid is made this much wider, its drawing as it was, so it covers the whole slope of the eye
LID_GROW = 1.25         # tools/blender/face.py's: a lid is the eye's box times this
PINK = 0.6              # balance(): green goes this share of blue's way: cream turns white by way of pink, not of lemon
FINE = 1024             # an image wider than this is a picture of pixels, not pixels: Linear, or its own texels show as teeth
DRAWN = dict(size=8.0, detail=2.0, swing=6.0, most=0.6, stray=0.45)     # a line by hand: how many unevennesses over the character's height, the finer ones in them, the noise's own swing made -1 to 1; at uneven 1, the most its width changes, and how far a line part strays, in half widths
CLEAR = 0.9             # clear_faces(): a face covered less than this is see-through, and has no ink line
CREAM = 0.45            # balance(): whites are bright texels less saturated than this
SKIN = 0.05             # and at least this far, in OKLab, from the face's own skin
LINE = 0.07             # a drawing's edge: from one pixel of its image to the next, this share of the skin's own brightness, or more
WARM = 0.72             # the share of its warmth the skin keeps


class Texture:
    """a material's base colour as numbers, sRGB: its image (px, rows from the bottom) with the tints on its way multiplied in, or
    one colour (rgb), or neither when it cannot be read (a noise, an attribute): at() is None then, and nobody guesses"""
    def __init__(self, socket):
        import numpy as np
        self.px = self.rgb = None; image, tint = colour_of(socket)
        if image is None: self.rgb = None if tint is None else np.array([srgb(min(1.0, x)) for x in tint])
        else:
            px = pixels(image)[..., :3]; table = np.array([[round(255 * srgb(min(1.0, linear(v / 255) * t))) for t in tint] for v in range(256)], np.uint8)
            self.px = np.stack([table[px[..., i], i] for i in range(3)], -1)
    def at(self, u, v):
        if self.px is None: return self.rgb
        h, w = self.px.shape[:2]; return self.px[int(v % 1 * h) % h, int(u % 1 * w) % w] / 255


def pixels(image):
    """an image's pixels, (h, w, 4) of 0 to 255, rows from the bottom"""
    import numpy as np
    (w, h), n = image.size, image.channels; px = np.empty(w * h * n, np.float32); image.pixels.foreach_get(px); px = (np.clip(px.reshape(h, w, n), 0, 1) * 255 + 0.5).astype(np.uint8)
    return px if n == 4 else np.dstack([px[..., :3] if n == 3 else np.repeat(px[..., :1], 3, 2), np.full((h, w, 1), 255, np.uint8)])


def colour_of(socket):
    """(the image behind a colour socket or None, the linear tint on it; without an image the colour itself, None when unknown).
    A multiply by a plain colour (a glTF's baseColorFactor) is a tint; through any other node it is the first image behind it,
    as tools/blender/face.py finds it"""
    if not socket.links: return None, tuple(socket.default_value[:3])
    n = socket.links[0].from_node; seen, todo = set(), [n]
    if n.type == 'TEX_IMAGE' and n.image is not None and min(n.image.size): return n.image, (1.0, 1.0, 1.0)
    if n.type == 'RGB': return None, tuple(n.outputs[0].default_value[:3])
    if n.type in ('MIX', 'MIX_RGB') and n.blend_type in ('MIX', 'MULTIPLY') and getattr(n, 'data_type', 'RGBA') == 'RGBA':
        f, a, b = (n.inputs[0], n.inputs[6], n.inputs[7]) if n.type == 'MIX' else n.inputs[:3]
        if not f.links:
            f = f.default_value; (ia, ta), (ib, tb) = colour_of(a), colour_of(b)
            if n.blend_type == 'MIX' and f in (0.0, 1.0): return (ib, tb) if f else (ia, ta)
            if n.blend_type == 'MULTIPLY' and (ia is None or ib is None) and None not in (ta, tb):      # (a x (1 - f + f b); a image b does not say what f < 1 leaves)
                if ib is None: return ia, tuple(x * (1 - f + f * y) for x, y in zip(ta, tb))
                if f == 1.0: return ib, tuple(x * y for x, y in zip(ta, tb))
    while todo:
        n = todo.pop(0)
        if n.name in seen: continue
        seen.add(n.name)
        if n.type == 'TEX_IMAGE' and n.image is not None and min(n.image.size): return n.image, (1.0, 1.0, 1.0)
        todo += [l.from_node for i in n.inputs for l in i.links]
    return None, None


# ---------------------------------------------------------------- the rules
def srgb(x): return 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
def linear(x): return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
def oklab(rgb):
    """sRGB (0 to 1; n x 3) as OKLab: lightness 0 to 1 and two of colour, where equal distances look equally far apart"""
    import numpy as np
    c = np.asarray(rgb, float); c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    lms = np.cbrt(c @ np.array([[0.4122214708, 0.2119034982, 0.0883024619], [0.5363325363, 0.6806995451, 0.2817188376], [0.0514459929, 0.1073969566, 0.6299787005]]))
    return lms @ np.array([[0.2104542553, 1.9779984951, 0.0259040371], [0.7936177850, -2.4285922050, 0.7827717662], [-0.0040720468, 0.4505937099, -0.8086757660]])
def full(c):
    """a colour at its largest channel 1"""
    m = max(c); return [x / m for x in c] if m > 0 else [1.0, 1.0, 1.0]


def even_light(c):
    """a colour at luminance 1, no channel past 1.6: the world (half of it) tints the light and does not dim it"""
    y = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; return [min(1.6, x / y) for x in c] if y > 0 else [1.0, 1.0, 1.0]


def refusals(style):
    """what a style asks that this look cannot do, one line each"""
    r = style['render']; out = []
    if r['view_transform'] == 'Standard' and r['look'] != 'None': out.append('render.look: the Standard view has no look "%s": say "None"' % r['look'])
    if r['view_transform'] == 'AgX' and r['look'] != 'None' and not r['look'].startswith('AgX - '): out.append('render.look: "%s" is no look of AgX ("AgX - Medium High Contrast")' % r['look'])
    return out


def unused(style):
    """the style's keys that its own choices leave without effect, for the record: nothing is passed over in silence (texture_filter
    is every shader's)"""
    m, li = style['materials'], style['lighting']; out = []
    if m['shader'] != 'toon': out.append('materials.toon')
    elif not m['toon']['rim'] and m['toon']['rim_color'] != [1.0, 1.0, 1.0]: out.append('materials.toon.rim_color')
    if m['shader'] == 'principled': out += ['materials.saturation', 'materials.white_balance']
    if not m['outline']['on']: out += ['materials.outline.%s' % k for k in ('width_px', 'color', 'uneven', 'redraw', 'of_height') if m['outline'][k]] + ['materials.outline.fold'] * (m['outline']['fold'] != 0.012)
    elif m['outline']['redraw'] and not m['outline']['uneven']: out.append('materials.outline.redraw')
    return out


def newer_style(style, folder=None):
    """what a film frozen in an older version of its style goes without: {version, changed: its keys for the look that differ,
    command: what brings the film up to date}; None when there is nothing. The frozen style itself is never changed here"""
    from . import cast
    styles = cast._model().styles; found = styles.find(style['id'])
    try: now = styles.load(found[0]) if found else None
    except styles.StyleError: return None
    if now is None or now['version'] <= style['version']: return None
    def diff(a, b, at):
        for k in b:
            if isinstance(b[k], dict): yield from diff(a.get(k) or {}, b[k], at + k + '.')
            elif a.get(k) != b[k]: yield '%s%s %s, now %s' % (at, k, a.get(k), b[k])
    changed = [d for block in ('materials', 'lighting', 'render') for d in diff(style[block], now[block], block + '.')]
    return dict(version=now['version'], changed=changed, command='.venv/bin/python tools/blender/style.py copy --film %s --replace' % (shlex.quote(folder) if folder else '<film>')) if changed else None


def levels(style, light=None, turn=None):
    """the numbers of the light: key (the sun's share at a surface square to it), ambient, and the colours lit and dark (toon),
    all linear. light: B.background's, or None; turn: the degrees between the key and the way the faces look (the rig's own side)"""
    li, m = style['lighting'], style['materials']; rig = RIGS[li['rig']]; light = light or {}; take = lambda c: [1 + (x - 1) * li['backdrop_tint'] for x in c]      # (how much of the background's colour)
    tint = take(full(light.get('rgb') or (1, 1, 1))); sky = [(1 + x) / 2 for x in even_light(li['world'])]
    if light.get('fill'): sky = [(a + b) / 2 for a, b in zip(sky, take([(1 + x) / 2 for x in even_light(light['fill'])]))]
    top = (LIT if m['shader'] != 'principled' else GLOSS) * li['key_power']; fill = li['fill_ratio']
    front = math.cos(math.radians(rig['up'])) * math.cos(math.radians(rig['side'] if turn is None else min(50.0, abs(turn))))      # how square the faces are to the key
    behind = light.get('behind'); top *= 1 - DIM * min(1.0, max(0.0, (srgb(behind) - 0.6) / 0.2)) if behind is not None and m['shader'] != 'toon' else 1; rim = m['toon']['rim'] * (1.0 if behind is None else 1.4 - 0.8 * min(1.0, max(0.0, behind)))
    warm = max(1.0, (front * tint[0] + fill * sky[0]) / (front + fill))      # (a warm light adds red, and red is what blows skin out)
    key = top / (front + fill) / warm if m['shader'] != 'toon' else 1.0
    return dict(key=key, ambient=0.0 if m['shader'] == 'toon' else key * fill, tint=tint, sky=sky, lit=[top * c for c in tint],
                rim_tint=[0.95 * a * b for a, b in zip(tint, m['toon']['rim_color'])], dark=[top * math.sqrt(fill) * a * min(1.15, (1 + b) / 2) for a, b in zip(m['toon']['shadow_tint'], sky)], rim=min(1.0, rim))


def balance(texels, amount, tone=None):
    """the gains (linear r, g, b) that take the warm light painted into a texture out of it: its whites (the bright texels that
    are nearly grey or cream; sRGB, n x 3), when there are enough of them, go `amount` of the way to white. tone: the face's own
    skin (sRGB). What is as near to it as light skin is to itself is skin, not cloth, and the gains stop where the skin would lose
    more than a quarter of its warmth. 1, 1, 1 when there is nothing to take out"""
    import numpy as np
    none = [1.0, 1.0, 1.0]; t = np.asarray(texels, float).reshape(-1, 3); hi, lo = t.max(1), t.min(1); white = t[(hi > 0.88) & (hi - lo < CREAM * hi)]
    if amount <= 0 or not len(white): return none
    lab = oklab(white); warm = (np.hypot(lab[:, 1], lab[:, 2]) < 0.02) | ((lab[:, 2] > 0.7 * lab[:, 1]) & (lab[:, 1] > -0.4 * lab[:, 2]))     # (a pink bow is no cream)
    if tone is not None: skin = oklab(tone); warm &= np.linalg.norm((lab - skin) * (0.5, 1, 1), axis=1) > SKIN       # (lightness at half: skin has its lights and shades)
    white = white[warm]
    if len(white) < 0.04 * len(t): return none
    w = [linear(x) for x in np.median(white, axis=0)]
    for part in np.linspace(1, 0, 51):
        gains = [float(round((max(w) / x) ** (amount * part * k), 4)) for x, k in zip(w, (1, PINK, 1))]
        if tone is None or np.hypot(*skin[1:]) < 0.005: break
        now = oklab([srgb(min(1.0, linear(x) * g)) for x, g in zip(tone, gains)])
        if now[1:] @ skin[1:] >= WARM * (skin[1:] @ skin[1:]): break
    return gains


# ---------------------------------------------------------------- nodes
def _math(nt, op, a, b=None):
    n = nt.nodes.new('ShaderNodeMath'); n.operation = op
    for i, v in enumerate((a, b)):
        if hasattr(v, 'node'): nt.links.new(v, n.inputs[i])
        elif v is not None: n.inputs[i].default_value = v
    return n.outputs[0]
def _ramp(nt, x, lo, hi, a=0.0, b=1.0, kind='SMOOTHSTEP'):
    n = nt.nodes.new('ShaderNodeMapRange'); n.interpolation_type = kind; nt.links.new(x, n.inputs['Value'])
    for k, v in (('From Min', lo), ('From Max', hi), ('To Min', a), ('To Max', b)): n.inputs[k].default_value = v
    return n.outputs['Result']
def _mix(nt, f, a, b, blend='MIX'):
    n = nt.nodes.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = blend; n.clamp_result = blend == 'MULTIPLY'
    for s, v in ((n.inputs['Factor'], f), (n.inputs[6], a), (n.inputs[7], b)):
        if hasattr(v, 'node'): nt.links.new(v, s)
        else: s.default_value = v if isinstance(v, (int, float)) else (*v[:3], 1)
    return n.outputs[2]
def _dot(nt, a, v):
    n = nt.nodes.new('ShaderNodeVectorMath'); n.operation = 'DOT_PRODUCT'; nt.links.new(a, n.inputs[0]); n.inputs[1].default_value = v
    return n.outputs['Value']


def base(m):
    """(its base colour's socket, its alphas, its output node) of a material the look can shade; None for the rest. The alphas
    multiply: [(a socket, whether it says how much is clear instead)], the shader's own and those of the mixes with a transparent
    shader on the way out (how Blender brings in a glTF's unlit cutouts). An unlit material that has the look on it holds the look's own
    plain white diffuse too: its colour is still the picture its emission shows"""
    nt = m.node_tree
    if nt is None: return None
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    for kind, colour, alpha in (('BSDF_PRINCIPLED', 'Base Color', 'Alpha'), ('BSDF_DIFFUSE', 'Color', None), ('EMISSION', 'Color', None)):
        n = next((n for n in nt.nodes if n.type == kind), None)
        if n is not None and kind == 'BSDF_DIFFUSE' and not n.inputs[colour].links and any(e.type == 'EMISSION' and colour_of(e.inputs['Color'])[0] is not None for e in nt.nodes): continue
        if n is not None and out is not None: return n.inputs[colour], ([(n.inputs[alpha], False)] if alpha else []) + (_mixed(out.inputs['Surface'], n) or []), out
    return None


def shining(m):
    """the emission colour's socket of a material that gives off its colour and takes no light (a black base: a flat white doodle); else None"""
    p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None); c = p and p.inputs['Base Color']
    return p.inputs['Emission Color'] if p and glows(m) and not c.links and max(c.default_value[:3]) < 0.01 else None


def _mixed(socket, shader):
    """the factors of the mixes with a transparent shader between a surface socket and a shader node, as base()'s alphas; None
    when the shader is not behind the socket. (A mix by the kind of ray is about light, not about alpha)"""
    n = socket.links[0].from_node if socket.links else None
    if n is None: return None
    if n == shader: return []
    if n.type != 'MIX_SHADER': return None
    for i, other in ((2, 1), (1, 2)):
        got = _mixed(n.inputs[i], shader)
        if got is None: continue
        clear = n.inputs[other].links and n.inputs[other].links[0].from_node.type == 'BSDF_TRANSPARENT'; f = n.inputs[0]; ray = f.links and f.links[0].from_node.type == 'LIGHT_PATH'
        return got + ([(f, i == 1)] if clear and not ray else [])
    return None


def empty(m):
    """the name of an image node of a material that has no picture to give (a lost file), where its colour should come from; else None"""
    got = base(m); todo, seen = [l.from_node for l in got[0].links] if got else [], set()
    while todo:
        n = todo.pop(0)
        if n.name in seen: continue
        seen.add(n.name)
        if n.type == 'TEX_IMAGE' and (n.image is None or not min(n.image.size)): return n.image.name if n.image else n.name
        todo += [l.from_node for i in n.inputs for l in i.links]
    return None


def number_at(socket, uv):
    """a number socket's value at each of these places on a texture (n x 2): a value, an image's alpha, or sums and comparisons of
    those (how Blender brings in a glTF's alphaMode MASK); None when something else feeds it"""
    import numpy as np
    if not socket.links: return np.full(len(uv), float(socket.default_value))
    l = socket.links[0]; n = l.from_node
    if n.type == 'TEX_IMAGE' and l.from_socket.name == 'Alpha' and n.image is not None and min(n.image.size):
        px = pixels(n.image)[..., 3]; h, w = px.shape; return px[(uv[:, 1] % 1 * h).astype(int) % h, (uv[:, 0] % 1 * w).astype(int) % w] / 255
    does = dict(ADD=np.add, SUBTRACT=np.subtract, MULTIPLY=np.multiply, LESS_THAN=lambda x, y: (x < y) * 1.0, GREATER_THAN=lambda x, y: (x > y) * 1.0, ROUND=lambda x, y: np.round(x))
    if n.type != 'MATH' or n.operation not in does: return None
    x, y = number_at(n.inputs[0], uv), number_at(n.inputs[1], uv); return None if x is None or y is None else does[n.operation](x, y)


def clear_faces(o):
    """which faces of a mesh are see-through, written on it as look_clear: the ones less than CLEAR covered by their material's
    alpha, over ten places on each triangle; all of a material's when its alpha cannot be read. Returns [(material's name, the
    share of its surface that is clear)], those with some"""
    import numpy as np
    me = o.data; n = len(me.polygons); clear = np.zeros(n, bool); area = np.empty(n); mat = np.empty(n, int); me.polygons.foreach_get('area', area); me.polygons.foreach_get('material_index', mat); out = []
    me.calc_loop_triangles(); tri = np.empty(3 * len(me.loop_triangles), int); me.loop_triangles.foreach_get('loops', tri); tri = tri.reshape(-1, 3); of = np.empty(len(tri), int); me.loop_triangles.foreach_get('polygon_index', of)
    uv = np.zeros((len(me.loops), 2)); flat = np.empty(2 * len(me.loops)); layer = me.uv_layers.active
    if layer: layer.data.foreach_get('uv', flat); uv = flat.reshape(-1, 2)
    on = np.array([(i, j, 3 - i - j) for i in range(4) for j in range(4 - i)]) / 3 * 0.9 + 0.1 / 3
    for i, m in enumerate(s.material for s in o.material_slots):
        got = base(m) if m is not None else None; mine = mat[of] == i
        if not got or not mine.any() or all(not a.links and a.default_value == (0.0 if inv else 1.0) for a, inv in got[1]): continue
        at = np.einsum('kc,tcd->tkd', on, uv[tri[mine]]).reshape(-1, 2); cover = np.ones(len(at))
        for a, inv in got[1]: x = number_at(a, at); cover = cover * 0 if x is None else cover * (1 - x if inv else x)
        sums = np.bincount(of[mine], cover.reshape(-1, len(on)).mean(1), n); count = np.bincount(of[mine], minlength=n); here = (mat == i) & (count > 0) & (sums < CLEAR * count); clear |= here
        if here.any(): out.append((m.name, float(area[here].sum() / max(1e-12, area[mat == i].sum()))))
    if 'look_clear' in me.attributes: me.attributes.remove(me.attributes['look_clear'])
    me.attributes.new('look_clear', 'BOOLEAN', 'FACE').data.foreach_set('value', clear); return out


def glows(m):
    """a material that is a light: a principled one that emits, or an emission shader (of the scene's own: a character's is unlit)"""
    p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.node_tree else None
    if p is not None: return p.inputs['Emission Strength'].default_value > 0 and max(p.inputs['Emission Color'].default_value[:3]) > 0
    return any(n.type in ('EMISSION', 'VOLUME_SCATTER', 'PRINCIPLED_VOLUME') for n in m.node_tree.nodes) if m.node_tree else False


def _card_normal(nt, card):
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'look_normal'; n = nt.nodes.new('ShaderNodeNormalMap'); n.uv_map = card; nt.links.new(at.outputs['Color'], n.inputs['Color'])
    return n.outputs[0]


def sift(m, style, card=None):
    """the style's texture_filter on a material's images, whatever the shader; a face mesh drawn in pixels (face.py makes it Closest)
    keeps them in a soft style too: a blocky character's mouth in a cute film"""
    for n in m.node_tree.nodes if m.node_tree else ():
        if n.type == 'TEX_IMAGE' and n.image: n.interpolation = 'Closest' if card and n.interpolation == 'Closest' else 'Linear' if max(n.image.size) > FINE and card is None else style['materials']['texture_filter']


def shade(m, style, L, gains=(1, 1, 1), card=None, eyes=()):
    """material m in the style's shader; card: the UV map of a face mesh (sit()'s normals), eyes: glint()'s"""
    mt = style['materials']; colour, alphas, out = base(m); nt = m.node_tree; new, link = nt.nodes.new, nt.links.new
    if colour.links: c = colour.links[0].from_socket
    else: rgb = new('ShaderNodeRGB'); rgb.outputs[0].default_value = colour.default_value; c = rgb.outputs[0]
    if tuple(gains) != (1, 1, 1): c = _mix(nt, 1.0, c, gains, 'MULTIPLY')
    hsv = new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = mt['saturation']; link(c, hsv.inputs['Color']); c = hsv.outputs[0]
    diff = new('ShaderNodeBsdfDiffuse'); normal = new('ShaderNodeNewGeometry').outputs['Normal']
    if card: normal = _card_normal(nt, card); link(normal, diff.inputs['Normal'])
    if mt['shader'] == 'flat': link(c, diff.inputs['Color']); surf = diff.outputs[0]
    else:
        diff.inputs['Color'].default_value = (1, 1, 1, 1); rgb = new('ShaderNodeShaderToRGB'); link(diff.outputs[0], rgb.inputs[0])
        k = _dot(nt, rgb.outputs['Color'], (1 / 3,) * 3); n = mt['toon']['bands'] - 1; w = mt['toon']['shadow_edge'] or EDGE[style['lighting']['shadows']]     # k: the key's share, its shadows in it
        steps = [_ramp(nt, k, e - w, e + w) for e in (STEP + (0.92 - STEP) * i / n for i in range(n))]; band = steps[0]
        for s in steps[1:]: band = _math(nt, 'ADD', band, s)
        lit = _mix(nt, _math(nt, 'DIVIDE', band, n), _mix(nt, 1.0, c, L['dark'], 'MULTIPLY'), _mix(nt, 1.0, c, L['lit'], 'MULTIPLY'))
        soft = new('ShaderNodeVectorMath'); soft.operation = 'SCALE'; link(lit, soft.inputs[0]); link(_ramp(nt, k, 0, 1, 0.88, 1, 'LINEAR'), soft.inputs['Scale']); c = soft.outputs[0]    # a little form left inside a band
        if L['rim'] > 0:
            face = new('ShaderNodeLayerWeight'); face.inputs['Blend'].default_value = 0.5
            if card: link(normal, face.inputs['Normal'])
            edge = _math(nt, 'MULTIPLY', _ramp(nt, face.outputs['Facing'], 0.60, 0.80), _ramp(nt, _dot(nt, normal, L['rim_from']), 0.05, 0.45))
            c = _mix(nt, _math(nt, 'MULTIPLY', edge, L['rim']), c, L['rim_tint'])
        for e in eyes: c = _mix(nt, _glint(nt, *e), c, (0.95, 0.95, 0.95))
        em = new('ShaderNodeEmission'); link(c, em.inputs['Color']); surf = em.outputs[0]
    for a, clear in alphas:
        if not a.links and a.default_value == (0.0 if clear else 1.0): continue
        mx = new('ShaderNodeMixShader'); link(new('ShaderNodeBsdfTransparent').outputs[0], mx.inputs[2 if clear else 1]); link(surf, mx.inputs[1 if clear else 2]); surf = mx.outputs[0]
        if a.links: link(a.links[0].from_socket, mx.inputs[0])
        else: mx.inputs[0].default_value = a.default_value
    link(surf, out.inputs['Surface'])


def _glint(nt, centre, across, up):
    """1 on a painted eye's two small lights (GLINTS); centre and the two axes (one half eye long) in the body's rest coordinates"""
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'rest_position'; d = nt.nodes.new('ShaderNodeVectorMath'); d.operation = 'SUBTRACT'
    nt.links.new(at.outputs['Vector'], d.inputs[0]); d.inputs[1].default_value = centre; u, v = _dot(nt, d.outputs[0], across), _dot(nt, d.outputs[0], up); on = None
    for x, y, r in GLINTS:
        d2 = _math(nt, 'ADD', _math(nt, 'POWER', _math(nt, 'SUBTRACT', u, x), 2.0), _math(nt, 'POWER', _math(nt, 'SUBTRACT', v, y), 2.0))
        s = _ramp(nt, d2, (0.88 * r) ** 2, (1.12 * r) ** 2, 1.0, 0.0); on = s if on is None else _math(nt, 'MAXIMUM', on, s)
    return on


# ---------------------------------------------------------------- the face
class Skin:
    """a body's surface at rest, asked by place: near(p) -> (its shading normal, its base colour in sRGB or None); p and the
    normal are in the space place(M) set, M from it to the body's own coordinates (at first those)"""
    def __init__(self, body):
        from mathutils import Matrix
        from mathutils.bvhtree import BVHTree
        me = body.data; me.calc_loop_triangles(); self.me, self.uv, self.turned = me, me.uv_layers.active, [n.vector.copy() for n in me.corner_normals]; self.place(Matrix())
        self.tris = [(tuple(t.vertices), tuple(t.loops), t.material_index) for t in me.loop_triangles]; self.co = [v.co.copy() for v in me.vertices]
        self.tree = BVHTree.FromPolygons(self.co, [t[0] for t in self.tris]); c = me.attributes.get('look_clear'); self.clear = [c.data[t.polygon_index].value for t in me.loop_triangles] if c else None
        found = [base(s.material) if s.material else None for s in body.material_slots]; self.tex = [Texture(shining(s.material) or f[0]) if f else None for s, f in zip(body.material_slots, found)]; self.unlit = [bool(s.material and shining(s.material)) for s in body.material_slots]
    def unlit_at(self, p):
        """whether the body's material nearest to a point is drawn without light (shining()): that is no skin"""
        m = self.tris[self.tree.find_nearest(self.M @ p)[2]][2]; return m < len(self.unlit) and self.unlit[m]
    def place(self, M): self.M, self.N = M, M.inverted().to_3x3(); return self
    def near(self, p):
        from mathutils import Vector
        from mathutils.interpolate import poly_3d_calc
        q, _, i, _ = self.tree.find_nearest(self.M @ p); vs, ls, mat = self.tris[i]; w = poly_3d_calc([self.co[v] for v in vs], q)
        n = self.N @ sum((self.turned[l] * x for l, x in zip(ls, w)), Vector()); tex = self.tex[mat] if mat < len(self.tex) else None
        if tex is None or (tex.px is not None and self.uv is None): return n.normalized(), None
        u = sum((self.uv.data[l].uv * x for l, x in zip(ls, w)), Vector((0, 0))) if tex.px is not None else (0, 0); return n.normalized(), tex.at(*u)
    def corners(self, loops):
        """the base colour at each of these corners of the mesh, nan where it is not known"""
        import numpy as np
        mat = np.zeros(len(self.me.loops), int)
        for p in self.me.polygons: mat[p.loop_start:p.loop_start + p.loop_total] = p.material_index
        none = np.full(3, np.nan); out = []
        for l in loops:
            t = self.tex[mat[l]] if mat[l] < len(self.tex) else None; rgb = None if t is None or (t.px is not None and self.uv is None) else t.at(*(self.uv.data[l].uv if t.px is not None else (0, 0))); out.append(none if rgb is None else rgb)
        return np.array(out)
    def hit(self, p, way):
        """(how far off, the base colour, whether it is drawn without light) of the surface a ray from p along way meets, see-through faces passed; None past it"""
        at, d = self.M @ p, (self.M.to_3x3() @ way).normalized()
        for _ in range(16):
            q, _, i, _ = self.tree.ray_cast(at, d)
            if q is None: return None
            if not (self.clear and self.clear[i]): break
            at = q + d * 1e-4 / max(1e-9, self.M.inverted().median_scale)
        else: return None
        q = self.M.inverted() @ q; return (q - p).length, self.near(q)[1], self.unlit_at(q)
    def texels(self):
        import numpy as np
        return np.concatenate([(t.px[::16, ::16].reshape(-1, 3) / 255 if t.px is not None else np.array([t.rgb] * 16)) for t in self.tex if t is not None and (t.px is not None or t.rgb is not None)] or [np.zeros((0, 3))])


def complexion(fig, skins, t=0.0):
    """the colour of a figure's face (sRGB; fig its tag), as it stands: of what rays at it meet (face_seen()) the colour that the others are nearest to
    (brows, eyes, a fringe are the few); None when nothing there has a colour that can be read, and for an own rig. skins: its body's surfaces, posed()'s, at t s"""
    return tone_of(face_seen(fig, skins, t))


def tone_of(seen):
    """complexion()'s colour of what face_seen() met"""
    import numpy as np
    if len(seen) < 9: return None
    got = np.array([c for c, _ in seen]); return got[np.linalg.norm(got[:, None] - got[None], axis=-1).sum(1).argmin()]


def face_seen(fig, skins, t=0.0):
    """what rays at a figure's face from in front meet: [(the base colour, whether it is drawn there without light)]; [] for an own rig"""
    import numpy as np
    from .clips import is_own
    from .figures import bone_world, eyes_world, head_world
    if is_own(fig): return []
    foot, top = bone_world(fig, 'head', t), bone_world(fig, 'head', t, tail=True); up = top - foot; tall = up.length; up = up.normalized()
    way = eyes_world(fig, t) - head_world(fig, t); way = (way - up * way.dot(up)).normalized(); side = way.cross(up); got = []
    for x in np.linspace(-0.24, 0.24, 9):
        for y in np.linspace(0.08, 0.44, 7):
            hits = [h for h in (s.hit(foot + side * (x * tall) + way * (1.5 * tall) + up * (y * tall), -way) for s in skins) if h is not None]
            if hits and min(hits, key=lambda h: h[0])[1] is not None: got.append(min(hits, key=lambda h: h[0])[1:])
    return got


def seen_at(tag):
    """a time (s) at which the cut shows a figure: the middle of its first shot (before, it may not be there yet); 0 for none"""
    from .cameras import SHOTS, PLAN
    return next(((t0 + t1) / 2 for _, i, t0, t1 in PLAN if tag in SHOTS[i]['in_frame']), 0.0)


def posed(meshes):
    """the meshes as they stand at the scene's frame, as Skins placed in the world: those that show, or all of them when none does"""
    import bpy
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in [o for o in meshes if not o.hide_viewport] or meshes:
        c = bpy.data.objects.new('look-posed', bpy.data.meshes.new_from_object(o.evaluated_get(dg))); s = Skin(c).place(place(o).inverted()); s.body = c; out.append(s)
    return out


class Patches:
    """a face mesh as face.py builds it: grids of quads, one for the mouth or an eye's tears, one an eye or a brow. co: its points as it shows (the lids
    closed); grids: each one's vertices, rows from the bottom, (rows, across)"""
    def __init__(self, o):
        import numpy as np
        k = o.data.shape_keys; self.points = k.key_blocks['closed'].data if k and 'closed' in k.key_blocks else o.data.vertices
        co = np.empty(3 * len(self.points)); self.points.foreach_get('co', co); self.co = co.reshape(-1, 3)
        q = o.data.polygons[0].vertices; self.across = q[3] - q[0]; n = len(o.data.vertices); cells = 2 if o['hh_face'] in ('lids', 'smile', 'cover') else 1
        self.grids = [np.arange(n)[i * n // cells:(i + 1) * n // cells].reshape(-1, self.across) for i in range(cells)]
    def frame(self, g):
        """grid g's middle, its half across, its half up and the way out of the face. face.py lays the grid evenly and then
        moves each point out onto the face, so what bends it is that way"""
        import numpy as np
        P = self.co[g]; bend = np.concatenate([np.diff(P, 2, 0).reshape(-1, 3), np.diff(P, 2, 1).reshape(-1, 3)]); a, u = (P[0, -1] - P[0, 0]) / 2, (P[-1, 0] - P[0, 0]) / 2; out = np.cross(a, u); out /= np.linalg.norm(out)
        if np.abs(bend).max() > 1e-3 * np.linalg.norm(a): way = np.linalg.svd(bend, full_matrices=False)[2][0]; out = way if way @ out > 0 else -way
        return P.reshape(-1, 3).mean(0), a - (a @ out) * out, u - (u @ out) * out, out
    def at(self, g, x, y):
        """the place on grid g at x, y (0 to 1)"""
        r, c = y * (g.shape[0] - 1), x * (g.shape[1] - 1); i, j = min(int(r), g.shape[0] - 2), min(int(c), g.shape[1] - 2); a, b = r - i, c - j; P = self.co[g]
        return (1 - a) * ((1 - b) * P[i, j] + b * P[i, j + 1]) + a * ((1 - b) * P[i + 1, j] + b * P[i + 1, j + 1])


def even(X, Y, keep=0.75, rounds=3):
    """the plane Y = X @ q fitted to samples, the worst quarter left out each round"""
    import numpy as np
    for _ in range(rounds):
        q = np.linalg.lstsq(X, Y, rcond=1e-3)[0]; r = np.linalg.norm(X @ q - Y, axis=1); ok = r <= max(np.quantile(r, keep), 1e-4); X, Y = X[ok], Y[ok]
    return q


def sit(o, patches, skin):
    """the normals a face mesh is shaded with: the skin's round it, evened out over it, as tangent-space colours on its corners,
    so they turn with the head"""
    import bpy, numpy as np
    from mathutils import Vector
    want = np.zeros_like(patches.co); patches.planes = []
    for g in patches.grids:
        P = patches.co[g]; mid, _, _, out = patches.frame(g); out = Vector(out)
        rim = np.concatenate([P[0], P[-1], P[1:-1, 0], P[1:-1, -1]]); at = np.concatenate([mid + (rim - mid) * k for k in (1.0, 1.3, 1.6)])
        got = [(p - mid, n) for p in at for n in [skin.near(Vector(p))[0]] if n.dot(out) > 0.6]      # (round the head's edge is not the face)
        q = np.array([out, *np.zeros((3, 3))]) if len(got) < 12 else even(np.array([[1, *d] for d, _ in got]), np.array([n for _, n in got])); patches.planes.append((mid, q, np.array(out)))
        n = np.c_[np.ones(g.size), P.reshape(-1, 3) - mid] @ q
        want[g.ravel()] = n / np.linalg.norm(n, axis=1)[:, None]
    h = apart(o, patches.co); t = h.data; col = o.data.color_attributes.new('look_normal', 'FLOAT_COLOR', 'CORNER')
    for l in t.loops: n = Vector(want[l.vertex_index]); col.data[l.index].color = (*[n.dot(a) / 2 + 0.5 for a in (l.tangent, l.bitangent, l.normal)], 1)
    bpy.data.objects.remove(h); bpy.data.meshes.remove(t)


def around(home, patches, g, skin):
    """the body's points as grid g sees them: (their places from its middle, where on it, in half patches (across, up), the
    unit direction out of the face, the matrix from the body's coordinates), in the face mesh's space"""
    import numpy as np
    me = home.data; co = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('co', co); back = np.linalg.inv(np.array(skin.M)); mid, a, u, out = patches.frame(g)
    d = co.reshape(-1, 3) @ back[:3, :3].T + back[:3, 3] - mid; x, y = d @ a / (a @ a), d @ u / (u @ u); return d, np.stack([x, y], -1), out, back


def skin_round(patches, g, skin):
    """places on the skin right round grid g, from its middle, evenly spread: what rays from in front of the face meet there and is of the
    skin's own colour. The body's points would not do: they crowd where a brow, a cap or the hair is, and a surface through those
    stands off the face"""
    import numpy as np
    from mathutils import Vector
    mid, a, u, out = patches.frame(g); wide = 2 * np.linalg.norm(a); got = []
    for r in np.linspace(1.1, 1.8, 6):
        for t in np.linspace(0, 2 * np.pi, 32, endpoint=False):
            p = mid + r * (np.cos(t) * a + np.sin(t) * u) + wide * out; h = skin.hit(Vector(p), Vector(-out))
            if h is not None and h[0] < 2 * wide: got.append((p - h[0] * out - mid, h[1]))
    seen = np.array([c for _, c in got if c is not None])
    tone = np.median(seen, axis=0) if len(seen) > len(got) / 2 else None
    return np.array([p for p, c in got if tone is None or c is not None and np.linalg.norm(np.asarray(c) - tone) < 0.16]).reshape(-1, 3)


def hold(me, moved):
    """the faces that touch no moved point keep their light when those move: the edge between the two is a sharp one, so no face past it
    turns its shading with them (a long one would show it beside the lid). The normals stay as they are"""
    import numpy as np
    nor = np.empty(3 * len(me.loops)); me.corner_normals.foreach_get('vector', nor); touch = [any(moved[v] for v in p.vertices) for p in me.polygons]; sides = {}
    for p, t in zip(me.polygons, touch):
        for e in p.edge_keys: sides.setdefault(e, set()).add(t)
    sharp = np.zeros(len(me.edges), bool); me.edges.foreach_get('use_edge_sharp', sharp); sharp |= np.array([len(sides.get(e.key, ())) == 2 for e in me.edges]); me.edges.foreach_set('use_edge_sharp', sharp); me.normals_split_custom_set(nor.reshape(-1, 3).tolist())


def shut(home, o, patches, skin):
    """a moulded eye goes with the blink: under a closed lid (hh_blink) the body's eye sinks behind the skin's own surface, taken
    from the skin round it and carried on across, and the lid lies on that surface: flat on the face, not on the eye's bulge. A mood's
    patch over an old brow is a lid too. Returns each grid's surface: (its middle, half across, half up, the way out
    of the face, how far that way points, given from the middle, are from lying on it)"""
    import numpy as np
    me = home.data; nor = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('normal', nor); move = np.zeros((len(me.vertices), 3)); ends = np.empty(2 * len(me.edges), int); me.edges.foreach_get('vertices', ends); ends = ends.reshape(-1, 2)
    form = lambda x, y: np.stack([np.ones(len(x)), x, y, x * x, x * y, y * y], -1); onto = []
    for g in patches.grids:
        d, q, _, _ = around(home, patches, g, skin); r = np.hypot(*q.T); mid, a, u, out = patches.frame(g); wide = 2 * np.linalg.norm(a); G = patches.co[g]
        n = np.cross(G[0, -1] - G[0, 0], G[-1, 0] - G[0, 0]); n /= np.linalg.norm(n); e = a - (a @ n) * n; e /= np.linalg.norm(e) * wide / 2; k = np.cross(n, e)      # the skin's own slope there: the surface is a height over it
        deep = d @ n; front = (nor.reshape(-1, 3) @ np.array(skin.N).T @ n > 0) & (np.abs(deep) < 0.8 * wide); ring = np.where(front & (r > 1.1) & (r < 1.8))[0]
        rim = skin_round(patches, g, skin); d_, up = (rim, rim @ n) if len(rim) > 23 else (d[ring], deep[ring])
        f = even(form(d_ @ e, d_ @ k), up[:, None], 0.7, 4) if len(d_) > 23 else np.zeros((6, 1)); face = lambda p, e=e, k=k, f=f: (form(p @ e, p @ k) @ f)[:, 0]; lift = 0.012 * wide
        onto.append((mid, a, u, out, lambda P, face=face, lift=lift, n=n, out=out: (face(P) + lift - P @ n) / (out @ n)))
        reach = r.copy(); np.maximum.at(reach, ends[:, 0], r[ends[:, 1]]); np.maximum.at(reach, ends[:, 1], r[ends[:, 0]])      # (a point whose faces come out from under the lid stays)
        sink = np.where((np.abs(deep) < 0.8 * wide) & (r < 0.97) & (reach < WIDER * 0.92))[0]; down = np.minimum(0, face(d[sink]) - lift - deep[sink]) * np.clip((0.97 - r[sink]) / 0.10, 0, 1); move[sink] += down[:, None] * n
        P = G.reshape(-1, 3) - mid; P = P + (WIDER - 1) * (P - (P @ out)[:, None] * out)
        for _ in range(8): P = P + onto[-1][-1](P)[:, None] * out          # each point out or in, never sideways: the drawing keeps its shape
        patches.co[g] = (P + mid).reshape(G.shape)
    hold(me, np.linalg.norm(move, axis=1) > 0)
    patches.points.foreach_set('co', patches.co.ravel()); o.data.update(); key = None if me.shape_keys else home.shape_key_add(name='Basis', from_mix=False); key = home.shape_key_add(name='look_shut', from_mix=False)
    co = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('co', co); key.data.foreach_set('co', (co.reshape(-1, 3) + move @ np.array(skin.M)[:3, :3].T).ravel())
    drv = key.driver_add('value').driver; drv.type = 'AVERAGE'; v = drv.variables.new(); v.type = 'SINGLE_PROP'; v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = 'OBJECT', o, '["hh_blink"]'
    return onto


def lay_brows(o, cover, onto, skin, pixel):
    """a mood's drawn brows on the patches over the old ones (cover, onto: shut()'s), each of their poses: on the skin's surface, and
    in front of a moulded eye they come down over. A pixel brow stays the plate face.py made. Their normals are the skin's there"""
    import numpy as np
    from mathutils import Vector
    keys = o.data.shape_keys.key_blocks[1:]; n = len(o.data.vertices); frames = [s[:4] for s in onto] if onto else [cover.frame(g) for g in cover.grids]; poses = {}
    for kb in keys:
        co = np.empty(3 * n); kb.data.foreach_get('co', co); co = co.reshape(-1, 3)
        side = np.array([int(np.argmin([np.linalg.norm(p - f[0]) for f in frames])) for p in co])
        for i, (mid, a, u, out) in enumerate(frames if not pixel else ()):
            at = np.where(side == i)[0]; P = co[at] - mid; wide = 2 * np.linalg.norm(a)
            for _ in range(8): P = P + onto[i][-1](P)[:, None] * out
            for j, p in enumerate(P):
                x, y = p @ a / (a @ a), p @ u / (u @ u)
                if y > -0.8 * np.sqrt(max(0.0, 1 - x * x)): continue                 # (on the patch or over it; a brim or hair stays before it)
                h = skin.hit(Vector(mid + p + 0.5 * wide * out), Vector(-out))
                if h is not None and h[0] < 0.5 * wide: P[j] = p + (0.5 * wide - h[0]) * out
            co[at] = mid + P + 0.02 * wide * out
        kb.data.foreach_set('co', co.ravel()); poses[kb.name] = co, side
    o.data.update(); co, side = poses['own']; h = apart(o, co); t = h.data; col = o.data.color_attributes.new('look_normal', 'FLOAT_COLOR', 'CORNER')
    for l in t.loops:
        mid, q, _ = cover.planes[side[l.vertex_index]]; m = Vector(np.r_[1, co[l.vertex_index] - mid] @ q).normalized()
        col.data[l.index].color = (*[m.dot(v) / 2 + 0.5 for v in (l.tangent, l.bitangent, l.normal)], 1)
    import bpy; bpy.data.objects.remove(h); bpy.data.meshes.remove(t)


def apart(o, co):
    """a face mesh by itself with its points at co, its tangents there"""
    import bpy
    h = bpy.data.objects.new('look-sit', o.data.copy()); t = h.data
    if t.shape_keys: h.shape_key_clear()
    t.vertices.foreach_set('co', co.ravel()); t.update(); t.calc_tangents(uvmap=t.uv_layers[0].name); return h


def calm(home, patches, skin):
    """the skin right round a face mesh shaded as the mesh is: near a moulded eye or mouth a generated surface is dented, and the
    dents would ring a closed lid. Only skin (its colour says), and less and less further out"""
    import numpy as np
    me = home.data; n = len(me.loops); vi = np.empty(n, int); me.loops.foreach_get('vertex_index', vi); nor = np.empty(3 * n); me.corner_normals.foreach_get('vector', nor)
    R = np.array(skin.N); own = nor.reshape(-1, 3) @ R.T; own /= np.linalg.norm(own, axis=1)[:, None]      # in the face mesh's space
    for g, (mid, q, _) in zip(patches.grids, patches.planes):
        d, at, out, _ = around(home, patches, g, skin); far = np.hypot(*at.T); a = patches.frame(g)[1]
        near = np.where((far < 1.9)[vi] & (np.abs(d @ out) < 1.2 * np.linalg.norm(a))[vi] & (own @ out > 0.1))[0]
        if not len(near): continue
        rgb = skin.corners(near); near, rgb = near[~np.isnan(rgb[:, 0])], rgb[~np.isnan(rgb[:, 0])]       # (a colour nobody can read: left as it is)
        if not len(near): continue
        tone = np.median(rgb[far[vi[near]] > 1.1], axis=0) if (far[vi[near]] > 1.1).any() else rgb.mean(0)
        w = np.clip((1.9 - far[vi[near]]) / 0.7, 0, 1) * np.clip((0.30 - np.linalg.norm(rgb - tone, axis=1)) / 0.10, 0, 1)
        want = np.c_[np.ones(len(near)), d[vi[near]]] @ q; want /= np.linalg.norm(want, axis=1)[:, None]; own[near] += (want - own[near]) * w[:, None]
    own /= np.linalg.norm(own, axis=1)[:, None]; nor = own @ np.linalg.inv(R).T; nor /= np.linalg.norm(nor, axis=1)[:, None]; me.normals_split_custom_set(nor.tolist())


def redraw(o, patches, skin, gains):
    """the face mesh's images with a better skin behind the drawing: clean() for smooth art, open_up() for pixel art. Only the
    skin takes the body's gains (balance()): teeth are white already. Returns whether it is pixel art"""
    import numpy as np
    m = o.material_slots[0].material; tex = next((n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image), None)
    if tex is None: return False
    if o['hh_face'].startswith('tear'):                                  # (water alone, no skin behind it)
        im = tex.image.copy(); px = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(px); px.reshape(-1, 4)[:, :3] *= [srgb(1 / g) for g in gains]; im.pixels.foreach_set(px); im.update(); im.pack(); tex.image = im; return tex.interpolation == 'Closest'
    w, h = tex.image.size; n = len(o['hh_images']) if o['hh_face'] == 'mouth' else len(patches.grids); cw = w // n
    px = np.empty(w * h * 4, np.float32); tex.image.pixels.foreach_get(px); px = px.reshape(h, w, 4); pixel = tex.interpolation == 'Closest'
    if pixel and o['hh_face'] == 'cover': return True                  # (its pixels are the skin already, and its own rows hold too much brow to tell)
    for i in range(n):
        cell = px[:, i * cw:(i + 1) * cw]
        drawn = open_up(cell, patches, patches.grids[i % len(patches.grids)], skin) if pixel else clean(cell, WIDER if o['hh_face'] != 'mouth' else 1.0)
        if drawn is not None: cell[..., :3] *= 1 + (np.array([srgb(1 / g) for g in gains]) - 1) * drawn[..., None]
    im = tex.image.copy(); im.name = tex.image.name + '-look'; im.pixels.foreach_set(px.ravel()); im.update(); im.pack(); tex.image = im; return pixel


def clean(cell, wider=1.0):
    """smooth art (h, w, rgba), in place, the drawing `wider` times smaller in it: the skin behind the drawing is the colours round the image's edge, evened out over it,
    not the face map's cells, which carry specks of the painted eye or mouth, and it fades out round, so no square is seen.
    What the drawing's own line goes round is the drawing, whatever its colour: a tongue is as near to a red chin as those specks, and
    the line itself to dark skin or a beard. A mouth half on a beard has no one colour behind it, which stays as it is then. Returns how far each pixel is the drawing's"""
    import numpy as np
    h, w = cell.shape[:2]; y, x = np.mgrid[0:h, 0:w]; u, v = x / w - 0.5, y / h - 0.5; X = np.stack([np.ones_like(u), u, v], -1)
    ring = (np.maximum(abs(u), abs(v)) > 0.36) & (cell[..., 3] > 0.5)
    if ring.sum() < 12: return None
    q = even(X[ring], cell[ring][:, :3], 0.8, 4); skin = X @ q; away = cell[..., :3] - skin; odd = np.linalg.norm(away, axis=-1); bright = max(0.5, float(np.linalg.norm(skin, axis=-1).mean())); inked = outlined(cell[..., :3], LINE * bright)
    if wider == 1 and (odd[ring] > 0.12 * bright).mean() > 0.1: skin, away, drawn = cell[..., :3].copy(), np.zeros_like(away), inked        # skin and a beard: no one colour, so each stays
    else: drawn = np.maximum(np.clip((odd - 0.30) / 0.15, 0, 1), inked)
    cell[..., :3] = skin + away * drawn[..., None]
    if wider > 1:
        r, c = (v + 0.5 for v in ((wider * v * h, wider * u * w))); r, c = r + h / 2 - 0.5, c + w / 2 - 0.5; inside = (r > 0) & (c > 0) & (r < h - 1) & (c < w - 1); r, c = np.clip(r, 0, h - 1.001), np.clip(c, 0, w - 1.001)
        i, j = r.astype(int), c.astype(int); a, b = (r - i)[..., None], (c - j)[..., None]; both = np.dstack([away * drawn[..., None], drawn])
        got = ((1 - a) * ((1 - b) * both[i, j] + b * both[i, j + 1]) + a * ((1 - b) * both[i + 1, j] + b * both[i + 1, j + 1])) * inside[..., None]; cell[..., :3] = np.clip(X * (1, wider, wider) @ q + got[..., :3], 0, 1); drawn = got[..., 3]; cell[..., 3] = 1.0
    fade = np.clip((1.0 - np.hypot(2 * u, 2 * v)) / 0.10, 0, 1); cell[..., 3] = np.minimum(cell[..., 3], np.maximum(drawn, fade * fade * (3 - 2 * fade))); return drawn


def outlined(rgb, edge):
    """1 on the pixels of an image (h, w, 3) that steps of edge or more go all the way round, 0 on the rest: the drawing, whatever its
    colours. What is behind it is the face map's cells drawn many pixels large, so no step there is as sharp"""
    import numpy as np
    step = np.zeros(rgb.shape[:2], bool)
    for ax in (0, 1):
        far = np.linalg.norm(np.diff(rgb, axis=ax), axis=-1) > edge; a, b = np.moveaxis(step, ax, 0), np.moveaxis(far, ax, 0); a[1:] |= b; a[:-1] |= b
    free = np.pad(~step, 1, constant_values=True); out = np.zeros_like(free); out[0] = out[-1] = out[:, 0] = out[:, -1] = True; n = 0
    def grown(m): g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]; return g
    while n != (n := int(out.sum())): out = grown(out) & free
    return (~grown(out)[1:-1, 1:-1]).astype(float)                # (the pixel outside each edge is no drawing)


def open_up(cell, patches, g, skin):
    """pixel art (h, w, rgba), in place: the plain skin round the drawing is let go, so the face's own pixels show, but for the
    pixels over something painted (the model's own mouth or eye), which take the colour of the skin beside them. Returns the
    drawing's pixels, as clean()"""
    import numpy as np
    from mathutils import Vector
    h, w = cell.shape[:2]; plain = np.median(cell.reshape(-1, 4)[:, :3], axis=0); drawn = np.linalg.norm(cell[..., :3] - plain, axis=-1) > 0.15; own = np.zeros((h, w, 9, 3))
    for r in range(h):
        for c in range(w):
            for k in range(9):
                rgb = skin.near(Vector(patches.at(g, (c + 0.17 + 0.33 * (k % 3)) / w, (r + 0.17 + 0.33 * (k // 3)) / h)))[1]
                if rgb is None: return drawn.astype(float)
                own[r, c, k] = rgb
    paint = (np.linalg.norm(own - np.median(own.reshape(-1, 3), axis=0), axis=-1) > 0.28).any(-1); near = paint.copy()
    near[1:] |= paint[:-1]; near[:-1] |= paint[1:]; near[:, 1:] |= paint[:, :-1]; near[:, :-1] |= paint[:, 1:]; free = np.argwhere(~near); mean = own.mean(2)
    for r in range(h):
        for c in range(w):
            if drawn[r, c]: continue
            if near[r, c] and len(free): f = free[np.argsort(((free - (r, c)) ** 2).sum(1))[:4]]; cell[r, c, :3] = mean[f[:, 0], f[:, 1]].mean(0)
            elif not near[r, c]: cell[r, c, 3] = 0.0
    return drawn.astype(float)


def painted_eyes(patches, skin, M, key, shares=()):
    """glint()'s eyes: [(centre, across, up)] in the body's rest coordinates (M: from the lids' to them), across toward the key;
    none for an eye with a light, or a white, of its own. shares: how much of each lid's width is its eye's (face.py's hh_eye; 1 when it
    does not say): a slit's lid is wider than the eye"""
    import numpy as np
    from mathutils import Vector
    out = []
    for g, share in itertools.zip_longest(patches.grids, list(shares)[:len(patches.grids)], fillvalue=1.0):
        c, a, u, _ = (Vector(v) for v in patches.frame(g)); a, u = a * share / LID_GROW, u / LID_GROW
        own = [skin.near(Vector(patches.at(g, 0.5 + 0.28 * share * x, 0.5 + 0.28 * y)))[1] for x in np.linspace(-1, 1, 9) for y in np.linspace(-1, 1, 9) if x * x + y * y < 1]
        if any(rgb is None or min(rgb) > 0.72 for rgb in own): continue
        side = 1.0 if a.dot(key) >= 0 else -1.0; R = M.to_3x3(); axis = lambda v: (R @ v) / (R @ v).length_squared
        out.append((M @ c, axis(a) * side, axis(u)))
    return out


# ---------------------------------------------------------------- the light and the outline
def to_lens():
    """the compass from the scene toward its cameras, over the cut"""
    from .cameras import SHOTS, PLAN, cam_state
    x = y = 0.0
    for _, i, t0, t1 in PLAN: a = math.radians(cam_state(SHOTS[i], (t0 + t1) / 2)[1] + 180); x += (t1 - t0) * math.cos(a); y += (t1 - t0) * math.sin(a)
    return math.degrees(math.atan2(y, x))


def between(a, b):
    """the degrees from compass b to compass a, the short way: -180 to 180"""
    return (a - b + 180) % 360 - 180


def faced(way, lens, faces):
    """(the key's compass, how far it is from the farthest of the faces): way, where the light would come from, brought within MOST
    degrees of where every face looks (their compasses), so that its shadow falls beside a talking face and not across it. When
    one light cannot be near them all (two who face each other), it comes from the cameras' side, as far from the one as from
    the other: lit alike. No faces: way as it is, measured from the lens"""
    if not faces: return way, abs(between(way, lens))
    off = lambda c: max(abs(between(c, f)) for f in faces)
    if off(way) <= MOST: return way, off(way)
    near = [c for c in (f + d for f in faces for d in (-MOST, MOST)) if off(c) <= MOST + 1e-6]
    if near: at = min(near, key=lambda c: abs(between(c, way)))
    else: at = min((lens + d for d in range(-90, 91)), key=lambda c: (round(off(c)), abs(between(c, lens))))
    return at, off(at)


def looks(tags):
    """where the faces look: [(tag, shot, compass, [the compasses near its start, middle and end])], the middle one over a shot, for each of these figures' faces the shot's camera
    sees (not a back)"""
    from .cameras import SHOTS, PLAN, cam_state
    from .figures import eyes_world, head_world
    out = []
    for tag in tags:
        for lab, i, t0, t1 in PLAN:
            if tag not in SHOTS[i]['in_frame']: continue
            x = y = 0.0; each = []
            for k in (0.15, 0.5, 0.85): t = t0 + (t1 - t0) * k; d = eyes_world(tag, t) - head_world(tag, t); r = math.hypot(d.x, d.y) or 1.0; x += d.x / r; y += d.y / r; each.append(math.degrees(math.atan2(d.y, d.x)))
            e = eyes_world(tag, (t0 + t1) / 2); pos = cam_state(SHOTS[i], (t0 + t1) / 2)[0]; at = math.degrees(math.atan2(y, x))
            if abs(between(at, math.degrees(math.atan2(pos[1] - e.y, pos[0] - e.x)))) < 100: out.append((tag, lab, at, each))
    return out


def light(style, given, tags=()):
    """the rig in the scene, the script's own lights out; returns levels() with the key's compass and the rim's direction"""
    from .core import S, heading
    from .lights import sun
    li = style['lighting']; rig = RIGS[li['rig']]; front = to_lens(); toon = style['materials']['shader'] == 'toon'
    off = [o for o in S.sc.objects if o.type == 'LIGHT' and not o.get('hh_place')]
    for o in off: o.animation_data_clear(); o.hide_render = True
    at = (given or {}).get('compass'); faces = looks(tags); at, turn = faced(front + rig['side'] if at is None else float(at), front, [f[2] for f in faces]); side = 1 if between(at, front) > 0 else -1; L = levels(style, given, turn)
    far = [dict(who=t, shot=lab, degrees=round(abs(between(at, f)))) for t, lab, f, _ in faces if abs(between(at, f)) > MOST + 0.5]
    turns = [dict(who=t, shot=lab, degrees=round(max(abs(between(at, e)) for e in each))) for t, lab, f, each in faces if abs(between(at, f)) <= MOST + 0.5 and max(abs(between(at, e)) for e in each) > SHADED]
    k = sun('look-key', at, rig['up'], math.pi * L['key'], (1, 1, 1) if toon else L['tint'], rig[li['shadows']]); k.data.shadow_maximum_resolution = 0.0004        # m: a face's own shadows, close, without teeth
    if li['rig'] == 'three_point' and not toon:
        sun('look-fill', front - side * 50, 15, math.pi * L['ambient'], L['sky'], 40); L['ambient'] *= 0.38; sun('look-rim', at + 180, 35, math.pi * L['key'] * 0.8, L['tint'], 10)
    from .places import apart
    apart([o for o in S.sc.objects if o.type == 'LIGHT' and o.name.startswith('look-')])      # (in a place: this light for the characters, the lamps for the room)
    nt = S.sc.world.node_tree; seen = nt.nodes['Background']; seen.inputs['Color'].default_value = (*li['world'], 1); seen.inputs['Strength'].default_value = 1.0
    amb = nt.nodes.new('ShaderNodeBackground'); amb.inputs['Color'].default_value = (*L['sky'], 1); amb.inputs['Strength'].default_value = L['ambient']      # what lights is not what is seen
    ray, mx = nt.nodes.new('ShaderNodeLightPath'), nt.nodes.new('ShaderNodeMixShader')
    for a, b in ((ray.outputs['Is Camera Ray'], mx.inputs[0]), (amb.outputs[0], mx.inputs[1]), (seen.outputs[0], mx.inputs[2]), (mx.outputs[0], nt.nodes['World Output'].inputs['Surface'])): nt.links.new(a, b)
    back = heading(front + 180 - 30 * side); L.update(compass=at % 360, key_from=heading(at), rim_from=(0.9 * back.x, 0.9 * back.y, 0.43), off=[o.name for o in off], far=far, turns=turns); return L


def part_of(name):
    """line, ink or '' for a material's name"""
    m = re.fullmatch(r'(line|ink)(?:[-_.]\S*)?', name); return m[1] if m else ''


def drawn_parts(o):
    """for a line drawn by hand, which faces of a mesh are the drawing's own: those of a material named line (line, line-arm, line.001; the
    word alone counts, not "Line green shirt") are lines themselves, a thin tube that is made as wide as the outline and strays as it does
    (look_line); those of one named ink are black already and get no line round them (look_ink: an eye's dot, the inside of a mouth).
    Returns {line, ink: the materials that are}"""
    import numpy as np
    me = o.data; at = np.empty(len(me.polygons), int); me.polygons.foreach_get('material_index', at); full = [s.material.name if s.material else '' for s in o.material_slots] or ['']; names = [part_of(n) for n in full]; used = set(np.minimum(at, len(names) - 1).tolist())
    for kind in ('line', 'ink'):
        if 'look_' + kind in me.attributes: me.attributes.remove(me.attributes['look_' + kind])
        me.attributes.new('look_' + kind, 'BOOLEAN', 'FACE').data.foreach_set('value', np.array([n == kind for n in names])[np.minimum(at, len(names) - 1)])
    return {kind: {re.sub(r'\.\d+$', '', full[i]) for i in used if names[i] == kind} for kind in ('line', 'ink')}       # (without the .001 of its own copy)


def outline(style, meshes, height):
    """an ink line round each mesh: its shell as posed, pushed out by the line's width at its distance from the lens, its faces
    turned in, so only the far side shows, past the body's edge. The shell also stands outline.fold of the character's height further back, so a crease shallower than that draws
    no line. The see-through faces (clear_faces()) have none, or the shell would show through them as a dark pane.
    An object of its own: it casts no shadow on the body. outline.of_height: never wider than that share of the character's height, so a small figure far
    away is not all line. outline.uneven: drawn by hand (the module doc)"""
    import bpy
    from .core import S, F, fcurve, set_interp
    from .cameras import SHOTS, PLAN, cam_state, hfov, vfov
    ink = style['materials']['outline']; hand, redraw, most = ink['uneven'], ink['redraw'], ink['of_height']; m = bpy.data.materials.new('look-ink'); nt = m.node_tree; nt.nodes.clear(); m.use_backface_culling = True
    em, out = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial'); em.inputs['Color'].default_value = (*ink['color'], 1); nt.links.new(em.outputs[0], out.inputs[0])
    g = bpy.data.node_groups.new('look-outline', 'GeometryNodeTree'); new, link = g.nodes.new, g.links.new
    g.interface.new_socket('Shell', in_out='OUTPUT', socket_type='NodeSocketGeometry'); body = g.interface.new_socket('Body', in_out='INPUT', socket_type='NodeSocketObject').identifier; grain, own = (g.interface.new_socket(n, in_out='INPUT', socket_type='NodeSocketFloat').identifier for n in ('Grain', 'Own')) if hand else (None, None)
    def node(kind, op=None, **inputs):
        n = new(kind)
        if op: n.operation = op
        for k, v in inputs.items(): link(v, n.inputs[int(k[1:]) if k[1:].isdigit() else k])
        return n
    def sum_(op, a, b, clamp=False):
        n = new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if hasattr(v, 'node'): link(v, n.inputs[i])
            else: n.inputs[i].default_value = v
        return n.outputs[0]
    def named(name, kind='BOOLEAN'): n = new('GeometryNodeInputNamedAttribute'); n.data_type = kind; n.inputs['Name'].default_value = name; return n.outputs['Attribute']
    given = new('NodeGroupInput'); shape = node('GeometryNodeObjectInfo', Object=given.outputs['Body']); lens = node('GeometryNodeObjectInfo', Object=new('GeometryNodeInputActiveCamera').outputs[0])
    shape.transform_space = lens.transform_space = 'RELATIVE'; solid = shape.outputs['Geometry']; wide = new('ShaderNodeValue')
    for name in ('look_clear', 'look_ink')[:2 if hand else 1]: cut = node('GeometryNodeDeleteGeometry', Geometry=solid, Selection=named(name)); cut.domain = 'FACE'; solid = cut.outputs[0]
    far = node('ShaderNodeVectorMath', 'DISTANCE', _0=new('GeometryNodeInputPosition').outputs[0], _1=lens.outputs['Location'])
    width = node('ShaderNodeMath', 'MULTIPLY', _0=far.outputs['Value'], _1=wide.outputs[0]).outputs[0]
    if most: width = sum_('MINIMUM', width, most * height / (1 + DRAWN['most'] * hand))        # (its widest places are at the limit)
    if hand:            # noise by the place on the body at rest, and by the number of the drawing
        noise = new('ShaderNodeTexNoise'); noise.noise_dimensions = '4D'; noise.inputs['Scale'].default_value = DRAWN['size']; noise.inputs['Detail'].default_value = DRAWN['detail']
        spot = node('ShaderNodeVectorMath', 'SCALE', _0=named('rest_position', 'FLOAT_VECTOR'), Scale=given.outputs['Grain']); link(spot.outputs[0], noise.inputs['Vector'])
        time = sum_('FLOOR', sum_('DIVIDE', sum_('SUBTRACT', new('GeometryNodeInputSceneTime').outputs['Frame'], 1.0), float(redraw)), 0.0) if redraw else 0.0
        link(sum_('ADD', sum_('MULTIPLY', time, 7.31), given.outputs['Own']), noise.inputs['W']); stray = node('ShaderNodeVectorMath', 'SUBTRACT', _0=noise.outputs['Color']); stray.inputs[1].default_value = (0.5, 0.5, 0.5)
        off = new('ShaderNodeClamp'); off.inputs['Min'].default_value = -1.0; link(sum_('MULTIPLY', sum_('SUBTRACT', noise.outputs[0], 0.5), DRAWN['swing']), off.inputs['Value']); width = sum_('MULTIPLY', width, sum_('ADD', sum_('MULTIPLY', off.outputs[0], DRAWN['most'] * hand), 1.0))
        apart = node('GeometryNodeSeparateGeometry', Geometry=solid, Selection=named('look_line')); apart.domain = 'FACE'; solid = apart.outputs['Inverted']; half = sum_('MULTIPLY', width, 0.5)
        way = node('ShaderNodeVectorMath', 'SCALE', _0=stray.outputs[0], Scale=sum_('MULTIPLY', half, DRAWN['swing'] * DRAWN['stray'] * hand)); fat = node('ShaderNodeVectorMath', 'SCALE', _0=new('GeometryNodeInputNormal').outputs[0], Scale=half)
        lines = node('GeometryNodeSetPosition', Geometry=apart.outputs['Selection'], Offset=node('ShaderNodeVectorMath', 'ADD', _0=way.outputs[0], _1=fat.outputs[0]).outputs[0]).outputs[0]
    push = node('ShaderNodeVectorMath', 'SCALE', _0=new('GeometryNodeInputNormal').outputs[0], Scale=width)
    away = node('ShaderNodeVectorMath', 'SCALE', _0=node('ShaderNodeVectorMath', 'NORMALIZE', _0=node('ShaderNodeVectorMath', 'SUBTRACT', _0=new('GeometryNodeInputPosition').outputs[0], _1=lens.outputs['Location']).outputs[0]).outputs[0])
    away.inputs['Scale'].default_value = ink['fold'] * height; push = node('ShaderNodeVectorMath', 'ADD', _0=push.outputs[0], _1=away.outputs[0])        # straight back from the lens: the line stays where it is
    bare = node('GeometryNodeRemoveAttribute', Geometry=node('GeometryNodeSetPosition', Geometry=solid, Offset=push.outputs[0]).outputs[0]); bare.inputs['Pattern Mode'].default_value = 'Wildcard'; bare.inputs['Name'].default_value = '*'      # (the body's normals and UVs, a second time a frame, for nothing)
    shell = node('GeometryNodeFlipFaces', Mesh=bare.outputs[0]).outputs[0]
    if hand: both = new('GeometryNodeJoinGeometry'); link(lines, both.inputs[0]); link(shell, both.inputs[0]); shell = both.outputs[0]        # (the last one linked comes first)
    shell = node('GeometryNodeSetMaterial', Geometry=shell)
    shell.inputs['Material'].default_value = m; link(shell.outputs[0], new('NodeGroupOutput').inputs[0])
    for _, i, t0, t1 in PLAN:       # the line's width a metre from the lens, for the lens of each shot (every frame of a zoom)
        zoom = 'diag' in (SHOTS[i]['move'] or {}) or SHOTS[i].get('follow')
        for f in range(F(t0), F(t1) if zoom else F(t0) + 1):
            d = cam_state(SHOTS[i], (f - 1) / S.fps)[4]; wide.outputs[0].default_value = ink['width_px'] / 1080 * 2 * math.tan(math.radians(min(hfov(d), vfov(d)) / 2)); wide.outputs[0].keyframe_insert('default_value', frame=f)
    set_interp(g, 'CONSTANT'); parts = dict(line=set(), ink=set())
    for o in meshes:
        h = bpy.data.objects.new(o.name + '-ink', bpy.data.meshes.new(o.name + '-ink')); h.data.materials.append(m); S.sc.collection.objects.link(h); h.visible_shadow = False; h['hh_ink'] = True
        if o.get('character'): h['fig'] = o['character']        # (a figure's, for the sight check)
        md = h.modifiers.new('look-ink', 'NODES'); md.node_group = g; getattr(md.properties.inputs, body).value = o
        if hand:
            for k, v in drawn_parts(o).items(): parts[k] |= v
            o.add_rest_position_attribute = True; getattr(md.properties.inputs, grain).value = o.matrix_world.median_scale / height; getattr(md.properties.inputs, own).value = zlib.crc32(str(o.get('character') or o.name).encode()) % 997 / 10
        h.hide_render = o.hide_render; fc = fcurve(o, 'hide_render')
        for kp in (fc.keyframe_points if fc else ()): h.hide_render = kp.co.y > 0.5; h.keyframe_insert('hide_render', frame=int(kp.co.x))
        set_interp(h, 'CONSTANT', 'hide_render')
    return parts


def settle(m, card):
    """a face mesh's own material, kept (principled), with sit()'s normals; one that glows by its own picture, on a face without light, by that alone"""
    nt = m.node_tree; p = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if p is None: return
    nt.links.new(_card_normal(nt, card), p.inputs['Normal'])
    if p.inputs['Emission Color'].links and p.inputs['Emission Strength'].default_value > 0:
        for l in list(p.inputs['Base Color'].links): nt.links.remove(l)
        p.inputs['Base Color'].default_value = (0, 0, 0, 1)


def dress(style, L, tag, meshes, height):
    """a character's meshes in the style: {white: balance()'s gains, glints: how many eyes got a light, unshaded: its materials the
    look cannot read, unlined: its see-through parts, with no outline, and the share of each}"""
    from .core import S, F
    mt = style['materials']; cards = [o for o in meshes if o.get('hh_face')]; body = [o for o in meshes if o not in cards]; eyes = []; gains = [1.0, 1.0, 1.0]; own = mt['shader'] == 'principled'
    glass = {o.name: clear_faces(o) for o in body}; whole = lambda o: sum(c.value for c in o.data.attributes['look_clear'].data) > 0.5 * len(o.data.polygons)
    solid = [o for o in body if not whole(o)] or body
    home = solid[0] if len(solid) == 1 or not cards else min(solid, key=lambda b: _off(b, cards[0]))      # the mesh the face's meshes lie on (not a visor before it)
    skin = Skin(home)
    if mt['white_balance'] > 0 and not own:
        import bpy, numpy as np
        t = seen_at(tag); S.sc.frame_set(F(t)); stand = posed(solid); tone = complexion(tag, stand, t); gains = [1.0, 1.0, 1.0] if tone is None else balance(np.concatenate([(skin if b is home else Skin(b)).texels() for b in body]), mt['white_balance'], tone)
        for s in stand: me = s.body.data; bpy.data.objects.remove(s.body); bpy.data.meshes.remove(me)
        if tone is None: print('previz kit: NOTE %s: no white balance, as its face\'s own colour cannot be read' % tag)
        if max(gains) > 1.25: print('previz kit: %s: white balance: green x%.2f, blue x%.2f in all its colours, for the cream in its whites (materials.white_balance 0 turns it off)' % (tag, *gains[1:]))
    laid = None
    for o in sorted(cards, key=lambda o: o['hh_face'] == 'brows'):          # (the drawn brows last: they lie on their cover)
        if o['hh_face'] == 'brows':
            if laid: skin.place(place(home).inverted() @ place(o)); lay_brows(o, *laid)
            continue
        M = place(home).inverted() @ place(o); skin.place(M); patches = Patches(o)
        if o['hh_face'] == 'lids' and mt['shader'] == 'toon':
            eyes = painted_eyes(patches, skin, M, place(o).to_3x3().inverted() @ L['key_from'], o.get('hh_eye') or ()); home.add_rest_position_attribute = True
        tear = o['hh_face'].startswith('tear'); pixel = redraw(o, patches, skin, gains)
        if pixel: eyes = []                                   # round lights on square pixels, over the brows drawn beside the eye: none
        onto = shut(home, o, patches, skin) if o['hh_face'] != 'mouth' and not tear and not pixel else None
        sit(o, patches, skin)
        if o['hh_face'] in ('mouth', 'lids'): calm(home, patches, skin)          # (what a mood brings leaves the face at rest as it is)
        if o['hh_face'] == 'cover': laid = patches, onto, skin, pixel
    mine, left, flat = {}, [], []
    for o in body + cards:          # (on copies: another character may wear the same material)
        for sl in o.material_slots:
            m = sl.material
            if m is None: continue
            if m.name in mine: sl.material = mine[m.name]; continue
            m = mine[m.name] = sl.material = m.copy(); uv = o.data.uv_layers[0].name if o in cards else None; sift(m, style, uv)
            if own and uv: settle(m, uv)
            elif not own and shining(m): flat.append(m.name)          # (drawn, not lit: it stays as the model has it)
            elif not own and base(m): shade(m, style, L, gains, uv, eyes if o is home else ())
            elif not own: left.append(m.name)
    bare = [dict(part=n, share=round(k, 3)) for g in glass.values() for n, k in g] if mt['outline']['on'] else []
    parts = outline(style, body, height) if mt['outline']['on'] else {}; own_parts = {k: sorted(v) for k, v in parts.items() if v}
    if own_parts: print('previz kit: %s: by their material\'s name, %s' % (tag, '; '.join(dict(line='drawn as lines themselves: %s', ink='black already, no line round them: %s')[k] % ', '.join(v) for k, v in own_parts.items())))
    if bare: print('previz kit: NOTE %s: no outline round what is see-through: %s' % (tag, ', '.join('%s (%s)' % (b['part'], 'all of it' if b['share'] > 0.995 else '%.2g %% of it' % (100 * b['share'])) for b in bare)))
    return dict(white=list(gains), glints=len(eyes), unshaded=left, unlined=bare, **(dict(drawn_parts=own_parts) if own_parts else {}), **(dict(unlit=sorted(set(flat))) if flat else {}))


def _off(body, card):
    """how far the middle of a face mesh lies off a body's own surface: read from its mesh as it is at rest, as Skin is, so it is told alike whether the
    body shows at the scene's frame or is hidden there (Blender has no evaluated mesh of what is hidden)"""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    me = body.data; tree = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    at = tree.find_nearest(place(body).inverted() @ place(card) @ Vector(Patches(card).co.mean(0))); return at[3] if at[0] is not None else math.inf


def place(o):
    """where an object stands at the scene's frame, also while it is hidden: Blender leaves a hidden one's matrix_world as it was when it last showed"""
    return place(o.parent) @ o.matrix_parent_inverse @ o.matrix_basis if o.hide_viewport and o.parent and o.parent_type == 'OBJECT' else o.matrix_world


def apply(B):
    """the beauty run's second call point: the style on the scene (the module doc)"""
    from .beauty import Refused, SOLID, is_grey
    from .cameras import SHOTS
    from .core import S
    from .figures import clear_probes
    style, r, mt = B.style, B.style['render'], B.style['materials']; bad = refusals(style)
    if bad: raise Refused('the film\'s style asks what the look cannot do:\n' + '\n'.join('  ' + b for b in bad))
    vs = S.sc.view_settings; vs.view_transform = r['view_transform']
    try: vs.look = r['look']
    except TypeError as e: raise Refused('the film\'s style asks what the look cannot do:\n  render.look: this Blender\'s %s view has no look "%s": %s' % (r['view_transform'], r['look'], str(e).split('not found in')[-1].strip()))
    S.sc.render.filter_size = r['filter_px']; S.sc.render.use_motion_blur = r['motion_blur']
    lifted = sorted({'shot %s by %g' % (s['id'], s['exposure']) for s in SHOTS if s['exposure']}) or (['the scene by %g' % vs.exposure] if vs.exposure else [])
    if lifted: print('previz kit: WARN the look lights for an exposure of 0; the script lifts or sinks the whole picture, backdrop and all: %s' % ', '.join(lifted))
    lost = sorted({'%s: material %s has no picture (%s)' % (o.name, s.material.name, empty(s.material)) for o in S.sc.objects if o.type in SOLID and not o.hide_render for s in o.material_slots if s.material is not None and empty(s.material)})
    if lost: raise Refused('a texture is missing, so what wears it would render black:\n' + '\n'.join('  ' + x for x in lost))
    L = light(style, (B.background or {}).get('light'), list(B.models)); who = {tag: dress(style, L, tag, M['meshes'], M['data'].get('height') or 1.0) for tag, M in B.models.items()}
    theirs = {s.material for M in B.models.values() for o in M['meshes'] for s in o.material_slots}; left = [n for w in who.values() for n in w['unshaded']]
    rest = {s.material for o in S.sc.objects if o.type in SOLID and not o.get('hh_backdrop') and not o.get('hh_place') and not o.get('hh_ink') for s in o.material_slots if s.material is not None}
    for m in sorted(rest - theirs, key=lambda m: m.name):
        if is_grey(m) or glows(m): continue
        sift(m, style)
        if mt['shader'] != 'principled':
            if base(m): shade(m, style, L)
            else: left.append(m.name)
    drawn = [o for o in S.sc.objects if o.get(LINED) and o.type == 'MESH']
    if mt['outline']['on']:
        for high in sorted({o[LINED] for o in drawn}): outline(style, [o for o in drawn if o[LINED] == high], high)
    clear_probes()
    if left: print('previz kit: WARN not in the style\'s %s shader, as the look can read no base colour in them: %s' % (mt['shader'], ', '.join(left)))
    if L['far']: print('previz kit: NOTE one light cannot be within %d degrees of every face in this scene: %s. It comes from the cameras\' side, so they are lit alike, each with a shadow side' % (MOST, ', '.join('shot %(shot)s, %(who)s (%(degrees)d)' % f for f in L['far'])))
    if L['turns']: print('previz kit: NOTE who turns away from the light within a shot, and is in shade there: %s' % ', '.join('shot %(shot)s, %(who)s (%(degrees)d degrees from it)' % f for f in L['turns']))
    idle = unused(style); newer = newer_style(style, S.film_dir)
    if newer: print('previz kit: NOTE the film\'s style is %s v%d, frozen; v%d is there and renders otherwise: %s. To take it: %s' % (style['id'], style['version'], newer['version'], '; '.join(newer['changed']), newer['command']))
    print('previz kit: look %s: %s, the key from %d°%s%s' % (style['id'], mt['shader'], round(L['compass']), '; the script\'s own lights are out: ' + ', '.join(L['off']) if L['off'] else '', '; no effect here: ' + ', '.join(idle) if idle else ''))
    return dict(shader=mt['shader'], rig=style['lighting']['rig'], key=dict(compass=round(L['compass'], 1), rgb=[round(x, 4) for x in L['tint']], far=L['far'], turns=L['turns']), lights_off=L['off'], unused=idle, unshaded=left, characters=who, **(dict(drawn=dict(uneven=mt['outline']['uneven'], redraw=mt['outline']['redraw'])) if mt['outline']['on'] and mt['outline']['uneven'] else {}), **(dict(newer_style=newer) if newer else {}))
