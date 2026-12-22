"""A rigged model version's face (#15): its mouth, which #22 drives from cues. A Blender script, run through the slot
wrapper (from the sandbox through the Mac's runner: python3 scripts/blender-runner/submit.py blender --script
studio/tools/blender/face.py -- ...):
    .venv/bin/python tools/previz/blender_run.py tools/blender/face.py -- --film <film> --cid C01 [--version N]
        [--route texture|none] [--mouth X,Z] [--mouth-w W] [--images <folder of name.png>] [--again]
The order is import, rig, face: path A cuts every mesh in the file (a card would be cut too), and the card rides the
rig's head bone (head_bone(): paths A, B and D's "head"). It writes in place, as rig.py does: the version's .blend
(the body and the face meshes, the images packed), model.json (face and checks.mouth) and check/: face.json (the
facts), face-front.png (the face map with what was found) and mouth-sheet.png. --version: the newest by default.
The route (route()): --route, else the style's face.mouth (the film's frozen style, else the model's). texture needs a
face surface in front at the mouth; none writes face {mouth: none, blink: none} and checks.mouth n/a. shape_keys comes
with #89 (15c) and bone needs a jaw the kit rig does not have: both refused.
The texture route, in this order:
  1. the face map: a GRID x GRID grid of front rays over the head box (the head bone's span, the mesh's width above the
     head base), each hit's base colour (the image at the hit's UV, else the material's colour); face_find.find() finds
     the skin, the eyes and the mouth on it. Not found, the mouth goes at the art set's head ratio, with a WARN;
     --mouth X,Z (head-local metres: x across, z above the head base, as face-front.png's grid prints them) places it;
     face.json says found_by painted, ratio or given;
  2. the images (mouths.py): the names from the shapes in effect (the model's face.shapes, else the style's), the X
     cue's first; the art set from the style's materials.texture_filter (Closest pixel, Linear smooth), drawn over a
     backing: the skin around the mouth (pixel), or the face map behind the card, the mouth's cells filled with that
     skin (smooth: face_find.patch(), so the feathered edge meets the face; the card is smooth-shaded); --images
     <folder> takes the owner's <name>.png instead (each over the same backing, all one size). Written to
     v<N>/face/<name>.png (--again removes the ones no longer named); the atlas of them (image k in cell k) is packed;
  3. the card, <CID>-mouth: a COLS x ROWS grid of quads built from data (never bpy.ops: #65), centred on the mouth,
     the painted mouth's box x 1.2 (at least 0.22 of the head's width; --mouth-w W metres), as wide as the images are
     to their height; the face behind it ray-sampled from the front SUB x SUB times a quad and lifted LIFT x (height /
     1.70) off it; each vertex at the sample under it, moved forward as far as a sample in a quad it touches stands in
     front of the card (hug(): no relief between vertices, a moulded moustache, pokes through): flat on a flat face,
     curved on a round one.
     Vertex group head at 1.0 on every vertex (kit/cast.py swap() binds it and it rides the head), hh_face "mouth",
     hh_mouth 0 (the index into face.images: the image it shows) and hh_images (the names). Its material shows cell
     hh_mouth of the atlas: an Attribute node (Object, hh_mouth) moves the UV, at the style's texture_filter. It casts
     no shadow;
  4. the measures for checks.mouth: the card within GAP of the face over its whole grid at rest and at a look to the
     left and a nod (the record's bones, the rig's skinning), plus the painted mouth's relief when it stands proud of
     the face's own shape (face_find.mouth_depth(): a moulded moustache, measured whatever placed the card), no more
     than hug() pushed the card, GAP_MOST at most (gap_limit(); face.json's checks say the allowance used); the
     painted mouth covered (no feature cell of its box hit before the card, or where the card's backing is not
     opaque); every image showing (the sheet's front tiles differ from one another over the card, each made by keying
     hh_mouth to k, as #22 keys it);
  5. sheet(): mouth-sheet.png, a column per image (its letters, "C D -> open"), front over three-quarter, TILE px each,
     the model's own materials under import_model.py's neutral light (#17 brings the style's look); #37 renders a
     version's sheet by the same function.
checks.mouth: pass when every measure holds, else fail with the reasons. Blink is none here (#88 brings the lids).
Refused, one line each, nothing written (refusal(), route()): a prop; a locked library version; an unrigged version
("rig it first"); path C and a rig of your own (#13, #76); a face already set without --again (--again removes only
<CID>-mouth and <CID>-lids and does it again); mouth bone; shape keys (#89); nothing above the head base; no face
surface in front at the mouth; an
image name the art set cannot draw and no --images PNG gives (the line names them).
Prints the facts, then FACE <CID> v<N> ok <route> (exit 0), FACE <CID> v<N> fail <why> (exit 0: written with
checks.mouth fail), FACE <CID> refused: <why> (exit 1), or no such film, model or version (exit 2).
The rules (head_bone(), refusal(), route(), the record) are plain Python, tested by tools/blender/test_face.py with
face_find.py and mouths.py."""
import json, math, os, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(TOOLS, 'previz'))
import numpy as np
try:
    import bpy
except ImportError:
    bpy = None                  # outside Blender: the rules only (test_face.py)
import face_find, mouths, model as models

GRID = 160                      # the face map's rays across and down
COLS, ROWS = 12, 6              # the card's quads
SUB = 4                         # the face behind the card sampled this many times a quad, across and down
GROW = 1.2                      # the card: the painted mouth's box x this
LEAST_W = 0.22                  # and at least this share of the head's width (the spike's)
LIFT = 0.0015                   # m off the face, at 1.70 m tall (scaled by the height)
GAP = 0.003                     # the card within this (m) of the face at rest, looking left and nodding,
GAP_MOST = 0.006                # plus the painted mouth's relief when it stands proud of the skin, to this at most
OPAQUE = 0.99                   # the backing's alpha that covers
TILE = 384                      # the sheet's tiles, px
DIFFER = 0.08                   # two tiles differ at a pixel by this much (a channel, 0..1)
DISTINCT = 0.005                # and at this share of the card's pixels, or more
PER_ROW = 5                     # the sheet's images a row
POSES = (('rest', {}), ('look', {'neck': (0, 24), 'head': (0, 36)}), ('nod', {'neck': (12, 0), 'head': (18, 0)}))
OBJECTS = ('{cid}-mouth', '{cid}-lids')   # the face meshes this writes (never *-face*: the no-mannequin check, #17)
FWD = (0.0, 1.0, 0.0)           # the rays go from the front (-y) to the back


# ---------------------------------------------------------------- the rules (plain Python)
def head_bone(rec):
    """(the bone the face rides, None) or (None, why): paths A, B and D's head; path C (#13) and a rig of your own
    (#76) each add their case here"""
    kind = (rec.get('rig') or {}).get('kind')
    if kind in ('rigid_parts', 'auto_weights'):
        return 'head', None
    if kind == 'external':
        return None, 'an external rig\'s head bone comes with its bone map (path C, #13); not yet here'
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
    why = head_bone(rec)[1]
    if why:
        return why
    if rec.get('face') is not None and not again:
        return f'v{n} has its face already (mouth {rec["face"].get("mouth")}): give --again to do it again'
    return None


def route(style, given=None):
    """(the route, None) or (None, why): --route, else the style's face.mouth"""
    r = given or style['face']['mouth']
    if r == 'bone':
        return None, 'mouth bone needs a jaw bone, and the kit rig has none; external rigs come with #13'
    if r == 'shape_keys':
        return None, 'the shape-key route comes with #89 (story 15c); give --route texture'
    return r, None


def shapes_of(rec, style):
    """The shapes in effect: the model's own texture face.shapes, else the style's"""
    face = rec.get('face') or {}
    return dict(face['shapes']) if face.get('mouth') == 'texture' and face.get('shapes') else dict(style['face']['shapes'])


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


def face_record(rt, shapes=None, names=None):
    """model.json's face for the route: texture's shapes and images (blink none until #88), or none's"""
    if rt == 'none':
        return {'mouth': 'none', 'blink': 'none'}
    return {'mouth': 'texture', 'shapes': {c: shapes[c] for c in mouths.LETTERS}, 'images': list(names), 'blink': 'none'}


def gap_limit(mouth_depth, pushed=None):
    """(the gap limit, the relief allowance), m: GAP, plus how far a painted mouth stands in front of the face's own
    shape (a moulded moustache: the card has to stand that far off the skin beside it), no more than the card was
    pushed forward to clear it (pushed), GAP_MOST at most"""
    allow = min(max(0.0, -(mouth_depth or 0.0)), max(0.0, pushed or 0.0))
    limit = min(GAP + allow, GAP_MOST)
    return round(limit, 5), round(limit - GAP, 5)


def parse_mouth(s):
    """--mouth X,Z, head-local metres"""
    try:
        x, z = (float(v) for v in s.split(','))
        return x, z
    except (ValueError, AttributeError):
        raise ValueError(f'--mouth is X,Z in head-local metres, such as 0,0.09 (got {s!r})')


def argv():
    import argparse
    ap = argparse.ArgumentParser(prog='face.py', description=__doc__.split('\n')[0])
    ap.add_argument('--film', required=True)
    ap.add_argument('--cid', required=True)
    ap.add_argument('--version', type=int, help='the version (the newest by default)')
    ap.add_argument('--route', choices=('texture', 'shape_keys', 'none'), help='the style\'s face.mouth by default')
    ap.add_argument('--mouth', help='X,Z: the mouth\'s middle, head-local metres (x across, z above the head base)')
    ap.add_argument('--mouth-w', type=float, help='the card\'s width, metres')
    ap.add_argument('--images', help='a folder of <name>.png: the owner\'s own mouth images')
    ap.add_argument('--again', action='store_true', help='a version with its face: remove its face meshes and do it again')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


# ---------------------------------------------------------------- Blender: the version, the face map
if bpy is not None:
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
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


def card_material(name, atlas, n, filt, like):
    """The card's material: cell hh_mouth of the atlas (an Attribute node, Object hh_mouth, moves the UV by k / n), at
    filt; roughness, metallic and specular from like (the face's material) where they are plain values"""
    m = bpy.data.materials.new(name)
    if m.node_tree is None:                     # Blender before 5: a new material has no nodes until asked
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, bsdf = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeBsdfPrincipled')
    uv, at = nt.nodes.new('ShaderNodeUVMap'), nt.nodes.new('ShaderNodeAttribute')
    at.attribute_type, at.attribute_name = 'OBJECT', 'hh_mouth'
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation, mul.inputs[1].default_value = 'MULTIPLY', 1.0 / n
    comb, add = nt.nodes.new('ShaderNodeCombineXYZ'), nt.nodes.new('ShaderNodeVectorMath')
    add.operation = 'ADD'
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image, tex.interpolation, tex.extension = atlas, filt, 'EXTEND'
    nt.links.new(at.outputs['Fac'], mul.inputs[0])
    nt.links.new(mul.outputs['Value'], comb.inputs['X'])
    nt.links.new(uv.outputs['UV'], add.inputs[0])
    nt.links.new(comb.outputs['Vector'], add.inputs[1])
    nt.links.new(add.outputs['Vector'], tex.inputs['Vector'])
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


def build_card(name, S, centre, size, cells, lift, y0, atlas_w, smooth=False):
    """The card mesh: COLS x ROWS quads centred on centre (x, z world) of size (w, h), each vertex at the front-most of
    the lifted face samples in the quads it touches; UVs over cell 0 of the atlas (cells (w, h) px, atlas_w px wide, half a
    pixel in from each edge). Returns (the object, {misses: the vertices with no face behind them, put on the middle's
    plane; relief_m: how far the face behind it ranges front to back; pushed_m: the most a vertex moved forward})"""
    (cx, cz), (w, h), (cw, ch) = centre, size, cells
    fwd = Vector(FWD)
    mid = S['bvh'].ray_cast(Vector((cx, y0, cz)), fwd)[0]
    Y = np.full((ROWS * SUB + 1, COLS * SUB + 1), np.nan)    # the face SUB x SUB times a quad, lifted
    for r in range(Y.shape[0]):
        for c in range(Y.shape[1]):
            loc, nor, _, _ = S['bvh'].ray_cast(Vector((cx - w / 2 + w * c / (COLS * SUB), y0, cz - h / 2 + h * r / (ROWS * SUB))), fwd)
            if loc is not None:
                Y[r, c] = loc.y - lift / max(abs(nor.y), 0.3)
    D, misses = hug(Y, mid.y - lift)
    co = [(cx - w / 2 + w * c / COLS, float(D[r, c]), cz - h / 2 + h * r / ROWS) for r in range(ROWS + 1) for c in range(COLS + 1)]
    at = lambda r, c: r * (COLS + 1) + c
    quads = [(at(r, c), at(r, c + 1), at(r + 1, c + 1), at(r + 1, c)) for r in range(ROWS) for c in range(COLS)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], quads)
    uv = lambda i: ((0.5 + (cw - 1) * (i % (COLS + 1)) / COLS) / atlas_w, (0.5 + (ch - 1) * (i // (COLS + 1)) / ROWS) / ch)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', [t for q in quads for i in q for t in uv(i)])
    if smooth:                                                # a round face's card shades as the face does
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.vertex_groups.new(name='head').add(list(range(len(co))), 1.0, 'REPLACE')
    if hasattr(o, 'visible_shadow'):
        o.visible_shadow = False
    pushed = np.nanmax(Y[::SUB, ::SUB] - D) if not np.isnan(Y[::SUB, ::SUB]).all() else 0.0
    return o, {'misses': misses, 'relief_m': relief(Y), 'pushed_m': round(float(pushed), 5)}


def hug(Y, fallback, passes=40):
    """The card's vertex depths from the lifted face samples Y ((ROWS * SUB + 1, COLS * SUB + 1), y, smaller is in
    front; nan: no face): each vertex at the sample under it; then, a pass at a time, each sample that stands in front
    of the card (the quad's corners bilinear) moves its quad's corners forward by its share (the least move that puts it
    on the card), and a last pass moves each quad's corners by the most any of its samples is still in front. So no
    relief between vertices pokes through, and the card stays on a smooth face. Returns (depths (ROWS + 1, COLS + 1),
    misses: the vertices with no face under them, put at fallback)"""
    V = Y[::SUB, ::SUB].copy()
    misses = int(np.isnan(V).sum())
    V[np.isnan(V)] = fallback
    t = np.arange(SUB + 1) / SUB
    W = [np.outer(1 - t, 1 - t), np.outer(1 - t, t), np.outer(t, 1 - t), np.outer(t, t)]    # corners a, b, d, e
    S2 = sum(w * w for w in W)
    for k in range(passes + 1):
        push = np.zeros_like(V)
        for r in range(ROWS):
            for c in range(COLS):
                q = [V[r, c], V[r, c + 1], V[r + 1, c], V[r + 1, c + 1]]
                over = sum(w * v for w, v in zip(W, q)) - Y[r * SUB:(r + 1) * SUB + 1, c * SUB:(c + 1) * SUB + 1]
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


# ---------------------------------------------------------------- Blender: the measures
def gaps(body, card, rec):
    """The farthest card vertex from the face (m) at rest, looking left and nodding (POSES), and where it is on the
    grid ("worst": the pose, the row from the bottom and the column from the figure's right of the farthest of all):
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
            far, out['worst'] = d[k], [pose] + list(divmod(k, COLS + 1))
    for o, md in mds:
        o.modifiers.remove(md)
    bpy.data.objects.remove(arm)
    return out


def uncovered(S, fm, found, card, centre, size, art, y0):
    """The painted mouth's feature cells that show: no card hit before the face, or the card's backing not opaque there"""
    b = found['mouth']
    tree = BVHTree.FromPolygons([v.co[:] for v in card.data.vertices], [p.vertices[:] for p in card.data.polygons])
    fwd, n = Vector(FWD), 0
    for i, z in enumerate(fm['zs']):
        for j, x in enumerate(fm['xs']):
            if not (found['mask'][i, j] and b['x0'] <= x <= b['x1'] and b['z0'] <= z <= b['z1']):
                continue
            o = Vector((x, y0, z + centre['base']))
            k = tree.ray_cast(o, fwd)
            f = S['bvh'].ray_cast(o, fwd)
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


def sheet(body, card, labels, head, out):
    """mouth-sheet.png at out: for each image k (hh_mouth keyed to k, CONSTANT, as #22 keys it) a column, front over
    three-quarter, TILE px each, under neutral_scene()'s light; the front tile labelled with its letters. Returns
    {distinct: the least share of the card's pixels two front tiles differ at, same: [pairs below DISTINCT]}"""
    sc = neutral_scene(TILE)
    size = 1.3 * max(head['w'], head['h'])
    mid = Vector((0.0, head['y'], head['base'] + head['h'] / 2))
    cd = bpy.data.cameras.new('mouth-sheet')
    cd.type, cd.ortho_scale, cd.clip_end = 'ORTHO', size, 100 * size
    cam = bpy.data.objects.new('mouth-sheet', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    font = bpy.data.curves.new('mouth-label', 'FONT')
    font.size, font.align_x = 0.06 * size, 'CENTER'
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
    edit = bpy.context.preferences.edit
    was, edit.keyframe_new_interpolation_type = edit.keyframe_new_interpolation_type, 'CONSTANT'
    for k in range(len(labels)):
        card['hh_mouth'] = k
        card.keyframe_insert('["hh_mouth"]', frame=k + 1)
    edit.keyframe_new_interpolation_type = was
    tmp = out + '.tiles'
    os.makedirs(tmp, exist_ok=True)
    corners = [card.matrix_world @ card.data.vertices[i].co for i in (0, COLS, len(card.data.vertices) - 1, ROWS * (COLS + 1))]
    cols, crops = [], []
    for k, text in enumerate(labels):
        sc.frame_set(k + 1)
        font.body = text
        col = []
        for view, deg in (('front', 0), ('three-quarter', 35)):
            a = math.radians(deg)
            cam.location = mid + Vector((math.sin(a), -math.cos(a), 0)) * (20 * size)
            cam.rotation_euler = (math.radians(90), 0, a)
            label.hide_render = view != 'front'
            bpy.context.view_layer.update()
            px = _render(sc, os.path.join(tmp, f'{k}-{view}.png'))
            if view == 'front':
                uv = np.array([world_to_camera_view(sc, cam, p)[:2] for p in corners])
                c0, c1 = int(uv[:, 0].min() * TILE), int(math.ceil(uv[:, 0].max() * TILE))
                r0, r1 = int((1 - uv[:, 1].max()) * TILE), int(math.ceil((1 - uv[:, 1].min()) * TILE))
                crops.append(px[max(r0, 0):r1, max(c0, 0):c1, :3])
            col.append(px)
        cols.append(np.concatenate(col, axis=0))
    card.animation_data_clear()
    card['hh_mouth'] = 0
    shutil.rmtree(tmp, ignore_errors=True)
    blank = np.empty_like(cols[0])
    blank[:] = cols[0][0, 0]                                  # the background
    rows = [cols[i:i + PER_ROW] + [blank] * (PER_ROW - len(cols[i:i + PER_ROW]) if len(cols) > PER_ROW else 0)
            for i in range(0, len(cols), PER_ROW)]
    save_png(np.concatenate([np.concatenate(r, axis=1) for r in rows], axis=0), out, 'mouth-sheet')
    differ = lambda a, b: float(np.mean(np.abs(a - b).max(axis=2) > DIFFER)) if a.size else 0.0
    pairs = {(i, j): differ(crops[i], crops[j]) for i in range(len(crops)) for j in range(i + 1, len(crops))}
    return {'distinct': round(min(pairs.values()), 4) if pairs else None,
            'same': [list(p) for p, d in pairs.items() if d < DISTINCT], 'card_px': list(crops[0].shape[:2]) if crops else None}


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
    rt, why = route(style, A.route)
    if why:
        raise Refused(why)
    given = parse_mouth(A.mouth) if A.mouth else None
    shapes = shapes_of(rec, style)
    names, art = mouths.names(shapes), art_of(style)
    own = sorted(f[:-4] for f in os.listdir(A.images) if f.endswith('.png')) if A.images and os.path.isdir(A.images) else []
    if A.images and not os.path.isdir(A.images):
        raise Refused(f'--images: no folder {A.images}')
    why = images_refusal(names, art, own) if rt == 'texture' else None
    if why:
        raise Refused(why)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    blend = os.path.join(folder, f'{A.cid}-model-v{n}.blend')
    body, old = load_objects(blend)
    mine = {s.format(cid=A.cid) for s in OBJECTS}
    if any(o.name not in mine for o in old):
        raise Refused(f'{os.path.basename(blend)} holds face meshes that are not this tool\'s: {", ".join(o.name for o in old if o.name not in mine)}')
    removed = sorted(o.name for o in old)
    for o in old:
        bpy.data.objects.remove(o)
    if not body:
        raise Refused(f'{os.path.basename(blend)} has no body mesh')
    height = float(rec['height'])
    info = {'cid': A.cid, 'version': n, 'route': rt, 'style': {'id': style['id'], 'version': style['version']},
            'folder': os.path.relpath(folder, film), 'height': height, 'again': bool(A.again), 'removed': removed,
            'warnings': [], 'blink': {'mode': 'none', 'why': 'the lids come with #88 (story 15b)'}}
    check = os.path.join(folder, 'check')
    if rt == 'none':
        record = dict(rec, face=face_record('none'), checks=dict(rec['checks'], mouth='n/a'))
        save(folder, A.cid, n, record, info, set(body), {})
        print(f'FACE {A.cid} v{n} ok none')
        return 0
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
    imgs_own = own_images(A.images, names) if own else {}
    cell = next(((a.shape[1], a.shape[0]) for a in imgs_own.values()), mouths.SIZE[art])
    w = A.mouth_w or max(GROW * (b['w'] if b and by == 'painted' else 0), GROW * (b['h'] if b and by == 'painted' else 0) * cell[0] / cell[1],
                         LEAST_W * head['w'])
    h = w * cell[1] / cell[0]
    z_world = head['base'] + mz
    if S['bvh'].ray_cast(Vector((mx, head['y0'], z_world)), Vector(FWD))[0] is None:
        raise Refused(f'no face surface in front at the mouth (x {mx:.3f}, z {mz:.3f} above the head base): give --mouth X,Z')
    zone = {'x0': mx - w / 2, 'x1': mx + w / 2, 'z0': mz - h / 2, 'z1': mz + h / 2, 'w': w, 'h': h}
    sk = face_find.ring(fm['rgb'], fm['hit'], found['mask'], b if by == 'painted' else dict(zone, x=mx, z=mz), fm['xs'], fm['zs']) or found['skin'] or [0.8, 0.7, 0.6]
    ink = ink_of(style, sk)
    back = sk if art == 'pixel' else face_find.patch(fm['rgb'], fm['hit'], found['mask'], fm['xs'], fm['zs'], (mx, mz), (w, h), cell, sk)
    images = make_images(names, art, back, ink, imgs_own)
    atlas = bl_image(f'{A.cid}-mouth-atlas', mouths.atlas(images))
    atlas.pack()
    lift = LIFT * height / 1.70
    card, built = build_card(f'{A.cid}-mouth', S, (mx, z_world), (w, h), cell, lift, head['y0'], atlas.size[0], art == 'smooth')
    at_mouth = S['bvh'].ray_cast(Vector((mx, head['y0'], z_world)), Vector(FWD))[2]
    hit_mat = S['materials'][S['src'][at_mouth]]                # the face's material where the card sits
    card.data.materials.append(card_material(f'{A.cid}-mouth', atlas, len(names), style['materials']['texture_filter'], hit_mat))
    card['hh_face'], card['hh_mouth'], card['hh_images'] = 'mouth', 0, list(names)
    info['found'] = {'skin': found['skin'], 'features': found['features'], 'below': found['below'],
                     'mouth': b, 'eyes': found['eyes'], 'eyes_score': found['eyes_score'],
                     'mouth_at': {'x': round(mx, 5), 'z': round(mz, 5)}, 'found_by': by,
                     'mouth_depth_m': face_find.mouth_depth(fm['P'][..., 1], fm['hit'], found['mask'], fm['xs'], fm['zs'], b) if b else None}
    info['card'] = {'name': card.name, 'size_m': [round(w, 5), round(h, 5)], 'size_by': 'given' if A.mouth_w else 'painted' if by == 'painted' else 'least',
                    'grid': [COLS, ROWS], 'lift_m': round(lift, 5), **built, 'backing': [round(c, 4) for c in sk[:3]],
                    'ink': [round(c, 4) for c in ink[:3]], 'art': 'own' if imgs_own and len(imgs_own) == len(names) else art,
                    'own_images': sorted(imgs_own), 'images': names}
    tmp = os.path.join(folder, f'.face-{os.getpid()}')
    os.makedirs(tmp, exist_ok=True)
    try:
        info['gap_m'] = gaps(body, card, rec)
        info['gap_m']['limit'], info['gap_m']['relief_allowance'] = gap_limit(info['found']['mouth_depth_m'], info['card']['pushed_m'])
        if info['gap_m']['relief_allowance']:
            info['warnings'].append(f'the painted mouth stands {-info["found"]["mouth_depth_m"] * 1000:.1f} mm proud of the skin: '
                                    f'the gap limit is {info["gap_m"]["limit"] * 1000:.1f} mm (a relief allowance of '
                                    f'{info["gap_m"]["relief_allowance"] * 1000:.1f} mm)')
        centre = {'x': mx, 'z': z_world, 'base': head['base']}
        info['uncovered'] = uncovered(S, fm, found, card, centre, (w, h), art, head['y0']) if b else None
        lab = mouths.labels(shapes, names)
        info['sheet'] = sheet(body, card, lab, head, os.path.join(tmp, 'mouth-sheet.png'))
        marks = [(b, (0.9, 0.1, 0.1))] + [(e, (0.1, 0.3, 0.9)) for e in found['eyes'] or ()] + [(zone, (0.1, 0.8, 0.2))]
        save_png(face_find.front_image(fm['rgb'], fm['hit'], fm['xs'], fm['zs'], marks, step=0.05 if head['w'] > 0.3 else 0.04 if head['w'] > 0.15 else 0.02),
                 os.path.join(tmp, 'face-front.png'), 'face-front')
        failed = reasons(info)
        far = max(info['gap_m'][p] for p, _ in POSES)
        info['checks'] = {'gap_m': {'value': far, 'limit': info['gap_m']['limit'], 'relief_allowance': info['gap_m']['relief_allowance'],
                                    'ok': far <= info['gap_m']['limit']},
                          'uncovered': info['uncovered'], 'distinct': info['sheet']['distinct'], 'mouth': 'fail' if failed else 'pass'}
        record = dict(rec, face=face_record('texture', shapes, names), checks=dict(rec['checks'], mouth='fail' if failed else 'pass'))
        info.update(failed=failed, seconds=round(time.time() - t0, 1))
        pngs = {f'{nm}.png': px for nm, px in zip(names, images)}
        save(folder, A.cid, n, record, info, set(body) | {card}, pngs)
        for f in ('mouth-sheet.png', 'face-front.png'):
            os.replace(os.path.join(tmp, f), os.path.join(check, f))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for w_ in info['warnings']:
        print(f'FACE {A.cid} v{n} WARN {w_}')
    for k in ('found', 'card', 'gap_m', 'uncovered', 'sheet', 'checks', 'seconds'):
        print(f'FACE {k} {json.dumps(info[k], ensure_ascii=False)}')
    print(f'FACE folder {info["folder"]}')
    allow = info['gap_m']['relief_allowance']
    print(f'FACE {A.cid} v{n} ' + (f'fail {"; ".join(failed)}' if failed else 'ok texture')
          + (f' (relief allowance {allow * 1000:.1f} mm)' if allow else ''))
    return 0


def reasons(info):
    """Why checks.mouth fails ([] when it passes): the card farther from the face than gap_m's limit, vertices with no
    face behind them, painted-mouth cells uncovered, sheet images that look the same"""
    out = []
    far, limit = max(info['gap_m'][p] for p, _ in POSES), info['gap_m']['limit']
    if far > limit:
        out.append(f'the card is {far * 1000:.1f} mm from the face (limit {limit * 1000:.1f} mm; at rest, looking and nodding: {info["gap_m"]})')
    if info['card']['misses']:
        out.append(f'{info["card"]["misses"]} of the card\'s vertices have no face behind them (give --mouth-w)')
    if info['uncovered']:
        out.append(f'{info["uncovered"]} cells of the painted mouth show past the card')
    if info['sheet']['same']:
        out.append(f'the sheet\'s images {info["sheet"]["same"]} look the same (hh_mouth does not switch the image)')
    return out


def save(folder, cid, n, record, info, saved, pngs):
    """model.json checked first, then face/<name>.png, the .blend (body and face meshes, images packed), model.json and
    check/face.json; last, any other PNG in face/ removed (the record no longer names it)"""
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
