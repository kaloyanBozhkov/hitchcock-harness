"""The look: the film's style on the scene in a beauty run, its second call point (kit/beauty.py). apply(B) puts the frozen
style's materials, outline, lights and render settings on what is there and returns what it did (the record's "look").

The light. One key, a sun, so every place in the scene is lit alike whatever the character's size: from B.background's light
when it gives one ({'compass', 'rgb', 'fill', 'behind'}, all optional: beauty.py), else from the lens's right,
turned by the rig's own angle (RIGS); never more than MOST to the side of where the faces look (faced()), so a talking face is
mostly lit. The scene script's own lights are for the previz and go out. Nothing is placed for a
shot: the light stays where it is through the cut. The levels are set so that a face turned to the lens shows its texture's own
colours at LIT, a little under white: skin is not blown out by any style.
The shaders, on the characters' and the scene's own materials (their base colour and alpha are kept, the rest is replaced):
    flat        matte: the key, its shadows and the world's light on a plain diffuse surface
    toon        the key's share of the light in `bands` steps: the last at the light's colour, the first at shadow_tint and
                fill_ratio, so the shadow is a colour, not a darkness; a rim of light on the edge away from the key. It draws its
                own fill and rim: the rig gives the key's direction and size
    principled  the body's materials stay as they are; the rig lights them
On the way in the base colour is balanced (white_balance: a generated texture has warm light painted into it, so its whites are
cream; balance()) and its saturation scaled.
The face's own meshes (hh_face) are shaded as the skin around them: they take the skin's normals, evened out over the card
(sit()), so a moulded eye under a closed lid does not show; the eye itself sinks with the blink
(shut()); an even skin colour behind the drawing (clean()), or, in pixel art,
no skin at all where nothing painted has to be covered (open_up()). No outline is drawn round them. A painted eye with no light
of its own gets a small one on the key's side (glint(), toon only); it is painted on the eye, so a closed lid covers it.
The outline is the body's shell, pushed out along its normals and seen from inside, as wide as width_px of a 1080 frame at any
distance and lens (outline()).
Left alone: what stands behind (hh_backdrop), glows, volumes; the view's exposure; the lens.
The rules (levels(), balance(), unused(), refusals()) are plain Python: tools/previz/test_style_look.py."""
import math

__all__ = []
LIT = 0.92              # a face turned to the lens shows its texture's colour times this, at key_power 1
DIM = 0.20              # before a bright background a character with no ink line is this much darker, or its lit side melts into it
GLOSS = 0.74            # the same with the model's own materials, which shine on top of it
# each rig's key: degrees to the side of the lens and up, and the sun's width with hard and with soft shadows
RIGS = {'sun_sky': dict(side=32, up=36, hard=0.5, soft=8), 'three_point': dict(side=42, up=35, hard=3, soft=18),
        'soft_key': dict(side=34, up=34, hard=5, soft=30)}
MOST = 36               # the key is at most this many degrees to the side of where the faces look
STEP, EDGE = 0.20, {'soft': 0.10, 'hard': 0.012}    # toon: the key's share where the shadow ends, and half its edge
GLINTS = ((0.24, 0.34, 0.27), (-0.28, -0.34, 0.13)) # a painted eye's lights: across (to the key), up, radius, in half eyes
WIDER = 1.25            # shut(): the lid is made this much wider, its drawing as it was, so it covers the whole slope of the eye
LID_GROW = 1.25         # tools/blender/face.py's: a lid is the eye's box times this
FOLD = 0.012            # outline(): a fold shallower than this share of the character's height draws no line
PINK = 0.6              # balance(): green goes this share of blue's way: cream turns white by way of pink, not of lemon
FINE = 1024             # an image wider than this is a picture of pixels, not pixels: Linear, or its own texels show as teeth
CREAM = 0.45            # balance(): whites are bright texels less saturated than this


class Texture:
    """a material's base colour as numbers: its image (rows from the bottom), or one colour"""
    def __init__(self, socket):
        import numpy as np
        node = socket.links[0].from_node if getattr(socket, 'links', None) else None; self.px = None; self.rgb = None
        if node is not None and node.type == 'TEX_IMAGE' and node.image is not None:
            w, h = node.image.size; px = np.empty(w * h * 4, np.float32); node.image.pixels.foreach_get(px); self.px = (px.reshape(h, w, 4)[..., :3] * 255 + 0.5).astype(np.uint8)
        elif node is None: self.rgb = np.array([srgb(x) for x in socket.default_value[:3]])
    def at(self, u, v):
        if self.px is None: return self.rgb
        h, w = self.px.shape[:2]; return self.px[int(v % 1 * h) % h, int(u % 1 * w) % w] / 255


# ---------------------------------------------------------------- the rules
def srgb(x): return 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
def linear(x): return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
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
    """the style's keys that its own choices leave without effect, for the record: nothing is passed over in silence"""
    m, li = style['materials'], style['lighting']; out = []
    if m['shader'] != 'toon': out.append('materials.toon')
    if m['shader'] == 'principled': out += ['materials.saturation', 'materials.white_balance']
    if not m['outline']['on']: out += ['materials.outline.width_px', 'materials.outline.color']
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
    return dict(version=now['version'], changed=changed, command='.venv/bin/python tools/blender/style.py copy --film %s --replace' % (folder or '<film>')) if changed else None


def levels(style, light=None, turn=None):
    """the numbers of the light: key (the sun's share at a surface square to it), ambient, and the colours lit and dark (toon),
    all linear. light: B.background's, or None; turn: the degrees between the key and the way the faces look (the rig's own side)"""
    li, m = style['lighting'], style['materials']; rig = RIGS[li['rig']]; light = light or {}
    tint = full(light.get('rgb') or (1, 1, 1)); sky = [(1 + x) / 2 for x in even_light(li['world'])]
    if light.get('fill'): sky = [(a + b) / 2 for a, b in zip(sky, [(1 + x) / 2 for x in even_light(light['fill'])])]
    top = (LIT if m['shader'] != 'principled' else GLOSS) * li['key_power']; fill = li['fill_ratio']
    front = math.cos(math.radians(rig['up'])) * math.cos(math.radians(rig['side'] if turn is None else min(75.0, abs(turn))))      # how square the faces are to the key
    behind = light.get('behind'); top *= 1 - DIM * min(1.0, max(0.0, (srgb(behind) - 0.6) / 0.2)) if behind is not None and m['shader'] != 'toon' else 1; rim = m['toon']['rim'] * (1.0 if behind is None else 1.4 - 0.8 * min(1.0, max(0.0, behind)))
    key = top / (front + fill) if m['shader'] != 'toon' else 1.0
    return dict(key=key, ambient=0.0 if m['shader'] == 'toon' else key * fill, tint=tint, sky=sky, lit=[top * c for c in tint],
                dark=[top * math.sqrt(fill) * a * min(1.15, (1 + b) / 2) for a, b in zip(m['toon']['shadow_tint'], sky)], rim=min(1.0, rim))


def balance(texels, amount):
    """the gains (linear r, g, b) that take the warm light painted into a texture out of it: its whites (the bright texels that
    are nearly grey; sRGB, n x 3), when there are enough of them, go `amount` of the way to white. 1, 1, 1 with none"""
    import numpy as np
    t = np.asarray(texels, float).reshape(-1, 3); hi, lo = t.max(1), t.min(1)
    white = t[(hi > 0.88) & (hi - lo < CREAM * hi)]
    if amount <= 0 or not len(white) or len(white) < 0.04 * len(t): return [1.0, 1.0, 1.0]
    w = [linear(x) for x in np.median(white, axis=0)]; return [round((max(w) / x) ** (amount * k), 4) for x, k in zip(w, (1, PINK, 1))]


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
    """(its base colour's socket, its alpha's or None, its output node) of a material the look can shade; None for the rest"""
    nt = m.node_tree
    if nt is None: return None
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    for kind, colour, alpha in (('BSDF_PRINCIPLED', 'Base Color', 'Alpha'), ('BSDF_DIFFUSE', 'Color', None), ('EMISSION', 'Color', None)):
        n = next((n for n in nt.nodes if n.type == kind), None)
        if n is not None and out is not None: return n.inputs[colour], n.inputs[alpha] if alpha else None, out
    return None


def glows(m):
    """a material that is a light: a principled one that emits, or an emission shader (of the scene's own: a character's is unlit)"""
    p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.node_tree else None
    if p is not None: return p.inputs['Emission Strength'].default_value > 0 and max(p.inputs['Emission Color'].default_value[:3]) > 0
    return any(n.type in ('EMISSION', 'VOLUME_SCATTER', 'PRINCIPLED_VOLUME') for n in m.node_tree.nodes) if m.node_tree else False


def _card_normal(nt, card):
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'look_normal'; n = nt.nodes.new('ShaderNodeNormalMap'); n.uv_map = card; nt.links.new(at.outputs['Color'], n.inputs['Color'])
    return n.outputs[0]


def shade(m, style, L, gains=(1, 1, 1), card=None, eyes=()):
    """material m in the style's shader; card: the UV map of a face mesh (sit()'s normals), eyes: glint()'s"""
    mt = style['materials']; colour, alpha, out = base(m); nt = m.node_tree; new, link = nt.nodes.new, nt.links.new
    for n in nt.nodes:
        if n.type == 'TEX_IMAGE' and n.image: n.interpolation = 'Linear' if max(n.image.size) > FINE and card is None else mt['texture_filter']
    if colour.links: c = colour.links[0].from_socket
    else: rgb = new('ShaderNodeRGB'); rgb.outputs[0].default_value = colour.default_value; c = rgb.outputs[0]
    if tuple(gains) != (1, 1, 1): c = _mix(nt, 1.0, c, gains, 'MULTIPLY')
    hsv = new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = mt['saturation']; link(c, hsv.inputs['Color']); c = hsv.outputs[0]
    diff = new('ShaderNodeBsdfDiffuse'); normal = new('ShaderNodeNewGeometry').outputs['Normal']
    if card: normal = _card_normal(nt, card); link(normal, diff.inputs['Normal'])
    if mt['shader'] == 'flat': link(c, diff.inputs['Color']); surf = diff.outputs[0]
    else:
        diff.inputs['Color'].default_value = (1, 1, 1, 1); rgb = new('ShaderNodeShaderToRGB'); link(diff.outputs[0], rgb.inputs[0])
        k = _dot(nt, rgb.outputs['Color'], (1 / 3,) * 3); n = mt['toon']['bands'] - 1; w = EDGE[style['lighting']['shadows']]     # k: the key's share, its shadows in it
        steps = [_ramp(nt, k, e - w, e + w) for e in (STEP + (0.92 - STEP) * i / n for i in range(n))]; band = steps[0]
        for s in steps[1:]: band = _math(nt, 'ADD', band, s)
        lit = _mix(nt, _math(nt, 'DIVIDE', band, n), _mix(nt, 1.0, c, L['dark'], 'MULTIPLY'), _mix(nt, 1.0, c, L['lit'], 'MULTIPLY'))
        soft = new('ShaderNodeVectorMath'); soft.operation = 'SCALE'; link(lit, soft.inputs[0]); link(_ramp(nt, k, 0, 1, 0.88, 1, 'LINEAR'), soft.inputs['Scale']); c = soft.outputs[0]    # a little form left inside a band
        if L['rim'] > 0:
            face = new('ShaderNodeLayerWeight'); face.inputs['Blend'].default_value = 0.5
            if card: link(normal, face.inputs['Normal'])
            edge = _math(nt, 'MULTIPLY', _ramp(nt, face.outputs['Facing'], 0.60, 0.80), _ramp(nt, _dot(nt, normal, L['rim_from']), 0.05, 0.45))
            c = _mix(nt, _math(nt, 'MULTIPLY', edge, L['rim']), c, [0.95 * x for x in L['tint']])
        for e in eyes: c = _mix(nt, _glint(nt, *e), c, (0.95, 0.95, 0.95))
        em = new('ShaderNodeEmission'); link(c, em.inputs['Color']); surf = em.outputs[0]
    if alpha is not None and (alpha.links or alpha.default_value < 1):
        mx = new('ShaderNodeMixShader'); link(new('ShaderNodeBsdfTransparent').outputs[0], mx.inputs[1]); link(surf, mx.inputs[2]); surf = mx.outputs[0]
        if alpha.links: link(alpha.links[0].from_socket, mx.inputs[0])
        else: mx.inputs[0].default_value = alpha.default_value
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
        self.tree = BVHTree.FromPolygons(self.co, [t[0] for t in self.tris])
        found = [base(s.material) if s.material else None for s in body.material_slots]; self.tex = [Texture(f[0]) if f else None for f in found]
    def place(self, M): self.M, self.N = M, M.inverted().to_3x3(); return self
    def near(self, p):
        from mathutils import Vector
        from mathutils.interpolate import poly_3d_calc
        q, _, i, _ = self.tree.find_nearest(self.M @ p); vs, ls, mat = self.tris[i]; w = poly_3d_calc([self.co[v] for v in vs], q)
        n = self.N @ sum((self.turned[l] * x for l, x in zip(ls, w)), Vector()); tex = self.tex[mat] if mat < len(self.tex) else None
        if tex is None or (tex.px is not None and self.uv is None): return n.normalized(), None
        u = sum((self.uv.data[l].uv * x for l, x in zip(ls, w)), Vector((0, 0))) if tex.px is not None else (0, 0); return n.normalized(), tex.at(*u)
    def corners(self, loops):
        """the base colour at each of these corners of the mesh"""
        import numpy as np
        mat = np.zeros(len(self.me.loops), int)
        for p in self.me.polygons: mat[p.loop_start:p.loop_start + p.loop_total] = p.material_index
        grey = np.full(3, 0.5); return np.array([(lambda t: grey if t is None or (t.px is not None and self.uv is None) else t.at(*(self.uv.data[l].uv if t.px is not None else (0, 0))))(self.tex[mat[l]] if mat[l] < len(self.tex) else None) for l in loops])
    def texels(self):
        import numpy as np
        return np.concatenate([(t.px[::16, ::16].reshape(-1, 3) / 255 if t.px is not None else np.array([t.rgb] * 16)) for t in self.tex if t is not None and (t.px is not None or t.rgb is not None)] or [np.zeros((0, 3))])


class Patches:
    """a face mesh as face.py builds it: grids of quads, one for the mouth, one an eye. co: its points as it shows (the lids
    closed); grids: each one's vertices, rows from the bottom, (rows, across)"""
    def __init__(self, o):
        import numpy as np
        k = o.data.shape_keys; self.points = k.key_blocks['closed'].data if k and 'closed' in k.key_blocks else o.data.vertices
        co = np.empty(3 * len(self.points)); self.points.foreach_get('co', co); self.co = co.reshape(-1, 3)
        q = o.data.polygons[0].vertices; self.across = q[3] - q[0]; n = len(o.data.vertices); cells = 2 if o['hh_face'] == 'lids' else 1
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
    h = bpy.data.objects.new('look-sit', o.data.copy()); t = h.data
    if t.shape_keys: h.shape_key_clear()
    t.vertices.foreach_set('co', patches.co.ravel()); t.update(); t.calc_tangents(uvmap=t.uv_layers[0].name); col = o.data.color_attributes.new('look_normal', 'FLOAT_COLOR', 'CORNER')
    for l in t.loops: n = Vector(want[l.vertex_index]); col.data[l.index].color = (*[n.dot(a) / 2 + 0.5 for a in (l.tangent, l.bitangent, l.normal)], 1)
    bpy.data.objects.remove(h); bpy.data.meshes.remove(t)


def around(home, patches, g, skin):
    """the body's points as grid g sees them: (their places from its middle, where on it, in half patches (across, up), the
    unit direction out of the face, the matrix from the body's coordinates), in the face mesh's space"""
    import numpy as np
    me = home.data; co = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('co', co); back = np.linalg.inv(np.array(skin.M)); mid, a, u, out = patches.frame(g)
    d = co.reshape(-1, 3) @ back[:3, :3].T + back[:3, 3] - mid; x, y = d @ a / (a @ a), d @ u / (u @ u); return d, np.stack([x, y], -1), out, back


def shut(home, o, patches, skin):
    """a moulded eye goes with the blink: under a closed lid (hh_blink) the body's eye sinks behind the skin's own surface, taken
    from the skin round it and carried on across, and the lid lies on that surface: flat on the face, not on the eye's bulge."""
    import numpy as np
    me = home.data; nor = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('normal', nor); move = np.zeros((len(me.vertices), 3)); ends = np.empty(2 * len(me.edges), int); me.edges.foreach_get('vertices', ends); ends = ends.reshape(-1, 2)
    form = lambda x, y: np.stack([np.ones(len(x)), x, y, x * x, x * y, y * y], -1)
    for g in patches.grids:
        d, q, _, _ = around(home, patches, g, skin); r = np.hypot(*q.T); mid, a, u, out = patches.frame(g); wide = 2 * np.linalg.norm(a); G = patches.co[g]
        n = np.cross(G[0, -1] - G[0, 0], G[-1, 0] - G[0, 0]); n /= np.linalg.norm(n); e = a - (a @ n) * n; e /= np.linalg.norm(e) * wide / 2; k = np.cross(n, e)      # the skin's own slope there: the surface is a height over it
        deep = d @ n; front = (nor.reshape(-1, 3) @ np.array(skin.N).T @ n > 0) & (np.abs(deep) < 0.8 * wide); ring = np.where(front & (r > 1.1) & (r < 1.8))[0]
        f = even(form(d[ring] @ e, d[ring] @ k), deep[ring][:, None], 0.7, 4) if len(ring) > 23 else np.zeros((6, 1)); face = lambda p: (form(p @ e, p @ k) @ f)[:, 0]; lift = 0.012 * wide
        reach = r.copy(); np.maximum.at(reach, ends[:, 0], r[ends[:, 1]]); np.maximum.at(reach, ends[:, 1], r[ends[:, 0]])      # (a point whose faces come out from under the lid stays)
        sink = np.where((np.abs(deep) < 0.8 * wide) & (r < 0.97) & (reach < WIDER * 0.92))[0]; down = np.minimum(0, face(d[sink]) - lift - deep[sink]) * np.clip((0.97 - r[sink]) / 0.10, 0, 1); move[sink] += down[:, None] * n
        P = G.reshape(-1, 3) - mid; P = P + (WIDER - 1) * (P - (P @ out)[:, None] * out)
        for _ in range(8): P = P + ((face(P) + lift - P @ n) / (out @ n))[:, None] * out          # each point out or in, never sideways: the drawing keeps its shape
        patches.co[g] = (P + mid).reshape(G.shape)
    patches.points.foreach_set('co', patches.co.ravel()); o.data.update(); key = None if me.shape_keys else home.shape_key_add(name='Basis', from_mix=False); key = home.shape_key_add(name='look_shut', from_mix=False)
    co = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('co', co); key.data.foreach_set('co', (co.reshape(-1, 3) + move @ np.array(skin.M)[:3, :3].T).ravel())
    drv = key.driver_add('value').driver; drv.type = 'AVERAGE'; v = drv.variables.new(); v.type = 'SINGLE_PROP'; v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = 'OBJECT', o, '["hh_blink"]'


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
        rgb = skin.corners(near); tone = np.median(rgb[far[vi[near]] > 1.1], axis=0) if (far[vi[near]] > 1.1).any() else rgb.mean(0)
        w = np.clip((1.9 - far[vi[near]]) / 0.7, 0, 1) * np.clip((0.30 - np.linalg.norm(rgb - tone, axis=1)) / 0.10, 0, 1)
        want = np.c_[np.ones(len(near)), d[vi[near]]] @ q; want /= np.linalg.norm(want, axis=1)[:, None]; own[near] += (want - own[near]) * w[:, None]
    own /= np.linalg.norm(own, axis=1)[:, None]; nor = own @ np.linalg.inv(R).T; nor /= np.linalg.norm(nor, axis=1)[:, None]; me.normals_split_custom_set(nor.tolist())


def redraw(o, patches, skin, gains):
    """the face mesh's images with a better skin behind the drawing: clean() for smooth art, open_up() for pixel art. Only the
    skin takes the body's gains (balance()): teeth are white already. Returns whether it is pixel art"""
    import numpy as np
    m = o.material_slots[0].material; tex = next((n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image), None)
    if tex is None: return False
    w, h = tex.image.size; n = len(o['hh_images']) if o['hh_face'] == 'mouth' else len(patches.grids); cw = w // n
    px = np.empty(w * h * 4, np.float32); tex.image.pixels.foreach_get(px); px = px.reshape(h, w, 4); pixel = tex.interpolation == 'Closest'
    for i in range(n):
        cell = px[:, i * cw:(i + 1) * cw]
        drawn = open_up(cell, patches, patches.grids[i % len(patches.grids)], skin) if pixel else clean(cell, WIDER if o['hh_face'] == 'lids' else 1.0)
        if drawn is not None: cell[..., :3] *= 1 + (np.array([srgb(1 / g) for g in gains]) - 1) * drawn[..., None]
    im = tex.image.copy(); im.name = tex.image.name + '-look'; im.pixels.foreach_set(px.ravel()); im.update(); im.pack(); tex.image = im; return pixel


def clean(cell, wider=1.0):
    """smooth art (h, w, rgba), in place, the drawing `wider` times smaller in it: the skin behind the drawing is the colours round the image's edge, evened out over it,
    not the face map's cells, which carry specks of the painted eye or mouth, and it fades out round, so no square is seen.
    Returns how far each pixel is the drawing's"""
    import numpy as np
    h, w = cell.shape[:2]; y, x = np.mgrid[0:h, 0:w]; u, v = x / w - 0.5, y / h - 0.5; X = np.stack([np.ones_like(u), u, v], -1)
    ring = (np.maximum(abs(u), abs(v)) > 0.36) & (cell[..., 3] > 0.5)
    if ring.sum() < 12: return None
    q = even(X[ring], cell[ring][:, :3], 0.8, 4); skin = X @ q; away = cell[..., :3] - skin; drawn = np.clip((np.linalg.norm(away, axis=-1) - 0.30) / 0.15, 0, 1); cell[..., :3] = skin + away * drawn[..., None]
    if wider > 1:
        r, c = (v + 0.5 for v in ((wider * v * h, wider * u * w))); r, c = r + h / 2 - 0.5, c + w / 2 - 0.5; inside = (r > 0) & (c > 0) & (r < h - 1) & (c < w - 1); r, c = np.clip(r, 0, h - 1.001), np.clip(c, 0, w - 1.001)
        i, j = r.astype(int), c.astype(int); a, b = (r - i)[..., None], (c - j)[..., None]; both = np.dstack([away * drawn[..., None], drawn])
        got = ((1 - a) * ((1 - b) * both[i, j] + b * both[i, j + 1]) + a * ((1 - b) * both[i + 1, j] + b * both[i + 1, j + 1])) * inside[..., None]; cell[..., :3] = np.clip(X * (1, wider, wider) @ q + got[..., :3], 0, 1); drawn = got[..., 3]; cell[..., 3] = 1.0
    fade = np.clip((1.0 - np.hypot(2 * u, 2 * v)) / 0.10, 0, 1); cell[..., 3] = np.minimum(cell[..., 3], np.maximum(drawn, fade * fade * (3 - 2 * fade))); return drawn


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


def painted_eyes(patches, skin, M, key):
    """glint()'s eyes: [(centre, across, up)] in the body's rest coordinates (M: from the lids' to them), across toward the key;
    none for an eye with a light, or a white, of its own"""
    import numpy as np
    from mathutils import Vector
    out = []
    for g in patches.grids:
        c, a, u, _ = (Vector(v) for v in patches.frame(g)); a, u = a / LID_GROW, u / LID_GROW
        own = [skin.near(Vector(patches.at(g, 0.5 + 0.28 * x, 0.5 + 0.28 * y)))[1] for x in np.linspace(-1, 1, 9) for y in np.linspace(-1, 1, 9) if x * x + y * y < 1]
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
    """the key's compass: way (where the light would come from) brought within MOST degrees of where the faces look, so that its
    shadow falls beside a talking face and not across it. faces: their compasses over the cut; people turned from the lens, or
    to each other, are left out of it"""
    near = [f for f in faces if abs(between(f, lens)) < 75]
    if not near: return way, lens
    x, y = (sum(g(math.radians(f)) for f in near) / len(near) for g in (math.cos, math.sin))
    if math.hypot(x, y) < 0.85: return way, lens
    face = math.degrees(math.atan2(y, x)); return face + max(-MOST, min(MOST, between(way, face))), face


def looks(tags):
    """the compass each of these figures' faces looks at, three times a shot"""
    from .cameras import SHOTS, PLAN
    from .figures import eyes_world, head_world
    out = []
    for tag in tags:
        for _, i, t0, t1 in PLAN:
            if tag not in SHOTS[i]['in_frame']: continue
            for k in (0.15, 0.5, 0.85): t = t0 + (t1 - t0) * k; d = eyes_world(tag, t) - head_world(tag, t); out.append(math.degrees(math.atan2(d.y, d.x)))
    return out


def light(style, given, tags=()):
    """the rig in the scene, the script's own lights out; returns levels() with the key's compass and the rim's direction"""
    from .core import S, heading
    from .lights import sun
    li = style['lighting']; rig = RIGS[li['rig']]; front = to_lens(); toon = style['materials']['shader'] == 'toon'
    off = [o for o in S.sc.objects if o.type == 'LIGHT']
    for o in off: o.animation_data_clear(); o.hide_render = True
    at = (given or {}).get('compass'); at, face = faced(front + rig['side'] if at is None else float(at), front, looks(tags)); side = 1 if between(at, front) > 0 else -1; L = levels(style, given, between(at, face))
    k = sun('look-key', at, rig['up'], math.pi * L['key'], (1, 1, 1) if toon else L['tint'], rig[li['shadows']]); k.data.shadow_maximum_resolution = 0.0004        # m: a face's own shadows, close, without teeth
    if li['rig'] == 'three_point' and not toon:
        sun('look-fill', front - side * 50, 15, math.pi * L['ambient'], L['sky'], 40); L['ambient'] *= 0.38; sun('look-rim', at + 180, 35, math.pi * L['key'] * 0.8, L['tint'], 10)
    nt = S.sc.world.node_tree; seen = nt.nodes['Background']; seen.inputs['Color'].default_value = (*li['world'], 1); seen.inputs['Strength'].default_value = 1.0
    amb = nt.nodes.new('ShaderNodeBackground'); amb.inputs['Color'].default_value = (*L['sky'], 1); amb.inputs['Strength'].default_value = L['ambient']      # what lights is not what is seen
    ray, mx = nt.nodes.new('ShaderNodeLightPath'), nt.nodes.new('ShaderNodeMixShader')
    for a, b in ((ray.outputs['Is Camera Ray'], mx.inputs[0]), (amb.outputs[0], mx.inputs[1]), (seen.outputs[0], mx.inputs[2]), (mx.outputs[0], nt.nodes['World Output'].inputs['Surface'])): nt.links.new(a, b)
    back = heading(front + 180 - 30 * side); L.update(compass=at % 360, key_from=heading(at), rim_from=(0.9 * back.x, 0.9 * back.y, 0.43), off=[o.name for o in off]); return L


def outline(style, meshes, height):
    """an ink line round each mesh: its shell as posed, pushed out by the line's width at its distance from the lens, its faces
    turned in, so only the far side shows, past the body's edge. The shell also stands FOLD of the character's height further back, so a crease shallower than that draws
    no line. An object of its own: it casts no shadow on the body"""
    import bpy
    from .core import S, F, fcurve, set_interp
    from .cameras import SHOTS, PLAN, cam_state, hfov, vfov
    ink = style['materials']['outline']; m = bpy.data.materials.new('look-ink'); nt = m.node_tree; nt.nodes.clear(); m.use_backface_culling = True
    em, out = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial'); em.inputs['Color'].default_value = (*ink['color'], 1); nt.links.new(em.outputs[0], out.inputs[0])
    g = bpy.data.node_groups.new('look-outline', 'GeometryNodeTree'); new, link = g.nodes.new, g.links.new
    g.interface.new_socket('Shell', in_out='OUTPUT', socket_type='NodeSocketGeometry'); body = g.interface.new_socket('Body', in_out='INPUT', socket_type='NodeSocketObject').identifier
    def node(kind, op=None, **inputs):
        n = new(kind)
        if op: n.operation = op
        for k, v in inputs.items(): link(v, n.inputs[int(k[1:]) if k[1:].isdigit() else k])
        return n
    shape = node('GeometryNodeObjectInfo', Object=new('NodeGroupInput').outputs['Body']); lens = node('GeometryNodeObjectInfo', Object=new('GeometryNodeInputActiveCamera').outputs[0])
    shape.transform_space = lens.transform_space = 'RELATIVE'; wide = new('ShaderNodeValue')
    far = node('ShaderNodeVectorMath', 'DISTANCE', _0=new('GeometryNodeInputPosition').outputs[0], _1=lens.outputs['Location'])
    push = node('ShaderNodeVectorMath', 'SCALE', _0=new('GeometryNodeInputNormal').outputs[0], Scale=node('ShaderNodeMath', 'MULTIPLY', _0=far.outputs['Value'], _1=wide.outputs[0]).outputs[0])
    away = node('ShaderNodeVectorMath', 'SCALE', _0=node('ShaderNodeVectorMath', 'NORMALIZE', _0=node('ShaderNodeVectorMath', 'SUBTRACT', _0=new('GeometryNodeInputPosition').outputs[0], _1=lens.outputs['Location']).outputs[0]).outputs[0])
    away.inputs['Scale'].default_value = FOLD * height; push = node('ShaderNodeVectorMath', 'ADD', _0=push.outputs[0], _1=away.outputs[0])        # straight back from the lens: the line stays where it is
    bare = node('GeometryNodeRemoveAttribute', Geometry=node('GeometryNodeSetPosition', Geometry=shape.outputs['Geometry'], Offset=push.outputs[0]).outputs[0]); bare.inputs['Pattern Mode'].default_value = 'Wildcard'; bare.inputs['Name'].default_value = '*'      # (the body's normals and UVs, a second time a frame, for nothing)
    shell = node('GeometryNodeSetMaterial', Geometry=node('GeometryNodeFlipFaces', Mesh=bare.outputs[0]).outputs[0])
    shell.inputs['Material'].default_value = m; link(shell.outputs[0], new('NodeGroupOutput').inputs[0])
    for _, i, t0, t1 in PLAN:       # the line's width a metre from the lens, for the lens of each shot (every frame of a zoom)
        zoom = 'diag' in (SHOTS[i]['move'] or {})
        for f in range(F(t0), F(t1) if zoom else F(t0) + 1):
            d = cam_state(SHOTS[i], (f - 1) / S.fps)[4]; wide.outputs[0].default_value = ink['width_px'] / 1080 * 2 * math.tan(math.radians(min(hfov(d), vfov(d)) / 2)); wide.outputs[0].keyframe_insert('default_value', frame=f)
    set_interp(g, 'CONSTANT')
    for o in meshes:
        h = bpy.data.objects.new(o.name + '-ink', bpy.data.meshes.new(o.name + '-ink')); h.data.materials.append(m); S.sc.collection.objects.link(h); h.visible_shadow = False
        if o.get('character'): h['fig'] = o['character']        # (a figure's, for the sight check)
        md = h.modifiers.new('look-ink', 'NODES'); md.node_group = g; getattr(md.properties.inputs, body).value = o; h.hide_render = o.hide_render; fc = fcurve(o, 'hide_render')
        for kp in (fc.keyframe_points if fc else ()): h.hide_render = kp.co.y > 0.5; h.keyframe_insert('hide_render', frame=int(kp.co.x))
        set_interp(h, 'CONSTANT', 'hide_render')


def settle(m, card):
    """a face mesh's own material, kept (principled), with sit()'s normals"""
    nt = m.node_tree; p = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if p is not None: nt.links.new(_card_normal(nt, card), p.inputs['Normal'])


def dress(style, L, meshes, height):
    """a character's meshes in the style: {white: balance()'s gains, glints: how many eyes got a light}"""
    mt = style['materials']; cards = [o for o in meshes if o.get('hh_face')]; body = [o for o in meshes if o not in cards]; eyes = []; gains = (1, 1, 1); own = mt['shader'] == 'principled'
    home = body[0] if len(body) == 1 or not cards else min(body, key=lambda b: _off(b, cards[0]))      # the mesh the face's meshes lie on
    skin = Skin(home)
    if mt['white_balance'] > 0 and not own:
        import numpy as np
        gains = balance(np.concatenate([(skin if b is home else Skin(b)).texels() for b in body]), mt['white_balance'])
    for o in cards:
        M = home.matrix_world.inverted() @ o.matrix_world; skin.place(M); patches = Patches(o)
        if o['hh_face'] == 'lids' and mt['shader'] == 'toon':
            eyes = painted_eyes(patches, skin, M, o.matrix_world.to_3x3().inverted() @ L['key_from']); home.add_rest_position_attribute = True
        pixel = redraw(o, patches, skin, gains)
        if o['hh_face'] == 'lids' and not pixel: shut(home, o, patches, skin)
        sit(o, patches, skin); calm(home, patches, skin)
    mine = {}
    for o in body + cards:          # (on copies: another character may wear the same material)
        for sl in o.material_slots:
            m = sl.material
            if m is None or not base(m): continue
            if m.name in mine: sl.material = mine[m.name]; continue
            m = mine[m.name] = sl.material = m.copy(); uv = o.data.uv_layers[0].name if o in cards else None
            if not own: shade(m, style, L, gains, uv, eyes if o is home else ())
            elif uv: settle(m, uv)
    if mt['outline']['on']: outline(style, body, height)
    return dict(white=list(gains), glints=len(eyes))


def _off(body, card):
    from mathutils import Vector
    import numpy as np
    M = body.matrix_world.inverted() @ card.matrix_world; hit = body.closest_point_on_mesh(M @ Vector(Patches(card).co.mean(0))); return (hit[1] - M @ Vector(Patches(card).co.mean(0))).length if hit[0] else math.inf


def apply(B):
    """the beauty run's second call point: the style on the scene (the module doc)"""
    from .beauty import Refused, SOLID
    from .core import S
    style, r, mt = B.style, B.style['render'], B.style['materials']; bad = refusals(style)
    if bad: raise Refused('the film\'s style asks what the look cannot do:\n' + '\n'.join('  ' + b for b in bad))
    vs = S.sc.view_settings; vs.view_transform = r['view_transform']; vs.look = r['look']; S.sc.render.filter_size = r['filter_px']; S.sc.render.use_motion_blur = r['motion_blur']
    if vs.exposure: print('previz kit: WARN the scene\'s exposure is %g: the look lights for 0, and this lifts or sinks the whole picture' % vs.exposure)
    L = light(style, (B.background or {}).get('light'), list(B.models)); who = {tag: dress(style, L, M['meshes'], M['data'].get('height') or 1.0) for tag, M in B.models.items()}
    if mt['shader'] != 'principled':
        theirs = {s.material for M in B.models.values() for o in M['meshes'] for s in o.material_slots}
        rest = {s.material for o in S.sc.objects if o.type in SOLID and not o.get('hh_backdrop') and not o.name.endswith('-ink') for s in o.material_slots if s.material is not None}
        for m in sorted(rest - theirs, key=lambda m: m.name):
            if base(m) and not m.get('kit_grey') and not glows(m): shade(m, style, L)
    idle = unused(style); newer = newer_style(style, S.film_dir)
    if newer: print('previz kit: NOTE the film\'s style is %s v%d, frozen; v%d is there and renders otherwise: %s. To take it: %s' % (style['id'], style['version'], newer['version'], '; '.join(newer['changed']), newer['command']))
    print('previz kit: look %s: %s, the key from %d°%s%s' % (style['id'], mt['shader'], round(L['compass']), '; the script\'s own lights are out: ' + ', '.join(L['off']) if L['off'] else '', '; no effect here: ' + ', '.join(idle) if idle else ''))
    return dict(shader=mt['shader'], rig=style['lighting']['rig'], key=dict(compass=round(L['compass'], 1), rgb=[round(x, 4) for x in L['tint']]), lights_off=L['off'], unused=idle, characters=who, **(dict(newer_style=newer) if newer else {}))
