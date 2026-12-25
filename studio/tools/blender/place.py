"""A place made of a few simple blocks in the film's own style, rendered once as the picture behind a talking character (#16).
It costs nothing, and it matches the character: round and soft in a soft style, cubes in a style of crisp pixels.

A place is a small script of its own, kept with its pictures as $FILM/locations/<LID>-<name>/<name>.py; places/bakery.py
(indoors) and places/village.py (outdoors) are the ones to start from. Run it from the studio folder:

    .venv/bin/python tools/previz/blender_run.py <script> -- --film <film> --location L01 [--wide 1.6] [--size 1]

It writes a new round, locations/L01-bakery/r1/L01-r1-1.png (then r2, r3: nothing is written over),
which the Locations page shows to be picked. --wide: how many times as wide as the film's frame (1.6), so that cameras from
several sides, or two characters, still have the place behind them; --size: how many times as large (1), for a scene
with a wide shot and a very close one. Each goes up to 3, both together up to PIXELS (2.5 and 2). backdrop() says when a scene needs more of either. Look at the picture before you use it: a script can run and still make a poor place.
If two tries don't make it a place anyone would know, use a plain colour (kit/backdrop.py backdrop(colours=...)).

    place('bakery')                       first: the empty scene; the location's name when it is new
    wall, floor, shelf, counter, window, lamp       indoors
    sky, floor, house, tree                         outdoors
    box, ball                                       anything else
    light('left', ...)                    the one light from a side, kept in the picture: the character's key light follows it
    picture()                             last: renders and says where

Metres: x to the right, y away from the camera, z up; `at` is the middle of a thing's foot. The camera stands at (0, -2), EYE
high, and looks level along y. At the back wall (y = BACK) an upright frame shows about x -1.3 to 1.3 and z -0.4 to 4.3, and
the picture goes on to 2.1 on both sides: put the main things in the frame, and something quiet beside them. The character
will cover the middle, from the bottom to about z 2.9: what says where we are belongs beside its head and above it.
Colours are '#rrggbb'."""
import math, os, random, shutil, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), 'previz'), os.path.join(os.path.dirname(HERE), 'lib')]
import bpy
import style as styles
from filmpath import film_dir, location_dir, next_round
from kit.film import Film
from kit.picture import mark, rgb

BACK, EYE, NEAR = 3.0, 1.95, -2.0                   # m: the back wall's y; the camera's height, and its y
TALL = 12 / 26                                      # half the frame's height over its distance (a 26 mm lens, 24 mm high)
SAMPLES = 32
LONGEST, PIXELS = 16384, 21_000_000                 # px: a longer side renders black and Blender says nothing; and the memory it takes
S = {}                                              # what place() read: film, dir, lid, soft, rnd, px (the picture's size), side (light()'s)


def _arg(k):
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None


def place(name):
    """an empty scene in the film's style; the same name gives the same picture again (its random sizes and shades)"""
    film, lid = film_dir(_arg('--film'), 'place'), _arg('--location')
    try:
        wide, size = (float(_arg(k) or d) for k, d in (('--wide', 1.6), ('--size', 1)))
        if not (1 <= wide <= 3 and 1 <= size <= 3): raise ValueError('--wide and --size go from 1 to 3')
        soft = styles.load(None, film=film)['materials']['texture_filter'] != 'Closest'; w, h = Film(film).size(round(1080 * size)); w = 2 * round(w * wide / 2)
        if max(w, h) > LONGEST or w * h > PIXELS:
            raise ValueError(f'--wide {wide:g} with --size {size:g} makes {w}x{h} px, more than Blender renders safely (at most {LONGEST} px a side '
                             f'and {PIXELS // 10**6} megapixels): make one of them smaller')
        S.update(film=film, dir=location_dir(film, lid or '', name), lid=lid, rnd=random.Random(name), soft=soft, px=(w, h), side=None)
    except (ValueError, styles.StyleError) as e: sys.exit(f'place: {e}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w = bpy.data.worlds.new('world'); bpy.context.scene.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.62, 0.60, 0.72, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.35


# ---------------------------------------------------------------- anything
def _paint(colour, glow=0.0, shade=1.0):
    key = '%s %.2f %.2f' % (colour, glow, shade); m = bpy.data.materials.get(key)
    if m: return m
    m = bpy.data.materials.new(key); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; c = (*(v * shade for v in rgb(colour)), 1)
    b.inputs['Base Color'].default_value = c; b.inputs['Roughness'].default_value = 0.75
    if glow: b.inputs['Emission Color'].default_value = c; b.inputs['Emission Strength'].default_value = glow
    return m


def _mesh(name, verts, faces, paints, which=None, bevel=0.0):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); o = bpy.data.objects.new(name, me)
    for p in paints: me.materials.append(p)
    if which: me.polygons.foreach_set('material_index', which)
    if bevel and S['soft']:
        d = o.modifiers.new('round', 'BEVEL'); d.width, d.segments = bevel, 4; me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    bpy.context.collection.objects.link(o); return o


def _boxes(name, items, paints, bevel):
    """many boxes as one object: items [(at, size, the number of its paint)]"""
    v, f, w = [], [], []
    for (x, y, z), (a, b, c), k in items:
        n = len(v); v += [(x + i * a / 2, y + j * b / 2, z + l * c) for l in (0, 1) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f += [tuple(n + i for i in q) for q in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]; w += [k] * 6
    return _mesh(name, v, f, paints, w, bevel)


def box(at, size, colour, glow=0.0, bevel=0.03):
    """a box standing on `at`, size (x, y, z); its edges round in a soft style"""
    return _boxes('box', [(at, size, 0)], [_paint(colour, glow)], min(bevel, 0.45 * min(size)))


def ball(at, r, colour, squash=(1, 1, 1), glow=0.0):
    """a ball resting on `at`, stretched by squash (x, y, z); a cube in a style of blocks"""
    a, b, c = (r * s for s in squash)
    if not S['soft']: return box(at, (1.8 * a, 1.8 * b, 1.8 * c), colour, glow)
    n, m = 32, 16; ring = lambda i: math.pi * i / m
    v = [(at[0] + a * math.sin(ring(i)) * math.cos(math.tau * j / n), at[1] + b * math.sin(ring(i)) * math.sin(math.tau * j / n), at[2] + c - c * math.cos(ring(i)))
         for i in range(m + 1) for j in range(n)]
    o = _mesh('ball', v, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m) for j in range(n)], [_paint(colour, glow)])
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); return o


def _half(y):
    """how far to each side the picture sees at y"""
    return (y - NEAR) * TALL * S['px'][0] / S['px'][1]


def _shades(colour, spread):
    """five shades of a colour, and which one is next"""
    return [_paint(colour, 0, 1 - spread + spread * i / 2) for i in range(5)], lambda: S['rnd'].randrange(5)


# ---------------------------------------------------------------- indoors
def wall(colour, tile=0.25):
    """the back wall, in tiles, each its own shade (more so in a style of blocks)"""
    paints, pick = _shades(colour, 0.04 if S['soft'] else 0.13); n = math.ceil(max(4, _half(BACK + 0.2)) / tile) + 1; g = 0.006 if S['soft'] else 0
    _boxes('wall', [((i * tile + tile / 2, BACK + 0.06, j * tile), (tile - g, 0.12, tile - g), pick()) for i in range(-n, n) for j in range(-1, math.ceil(5 / tile))], paints, 0.012)


def floor(colour, board=0.25, far=BACK):
    """the ground, in boards or strips that run away from the camera to y = far"""
    paints, pick = _shades(colour, 0.1); n = math.ceil(max(4, _half(min(far, 20))) / board) + 1
    _boxes('floor', [((i * board + board / 2, (far - 2) / 2, -0.08), (board, far + 2, 0.08), pick()) for i in range(-n, n)], paints, 0.01)


def shelf(x, z, width, colour, goods):
    """a shelf on the back wall, its middle at x, full of loaves and jars in the colours of goods"""
    r, y = S['rnd'], BACK - 0.24; box((x, y, z - 0.07), (width, 0.42, 0.07), colour)
    for i in (-0.44, 0, 0.44): box((x + i * width, BACK - 0.1, z - 0.26), (0.06, 0.18, 0.2), colour)
    at = x - width / 2 + 0.03
    while True:
        w = r.choice((0.11, 0.14, 0.17)); kind = r.random(); c = r.choice(goods)
        if at + 2 * w > x + width / 2: return
        if kind < 0.6: ball((at + w, y, z), w, c, (1, 0.9, 0.72))
        elif kind < 0.75: ball((at + w, y, z), 0.6 * w, c, (1, 1, 2.6))
        else: box((at + w, y, z), (0.17, 0.17, 0.22), c); box((at + w, y, z + 0.22), (0.13, 0.13, 0.05), colour)
        at += 2 * w + 0.05


def counter(x, y, width, front, top, height=0.9):
    """a counter, or a table with a front"""
    box((x, y, 0), (width, 0.6, height - 0.08), front); box((x, y, height - 0.08), (width + 0.15, 0.74, 0.08), top)


def window(x, z, w, h, frame, sky='#fff0cf'):
    """a bright window in the back wall, its sill at z"""
    box((x, BACK - 0.02, z), (w, 0.06, h), sky, glow=1.2, bevel=0)
    for i in (-0.5, 0, 0.5): box((x + i * w, BACK - 0.06, z - 0.04), (0.07, 0.1, h + 0.08), frame)
    for i in (0, 0.5, 1): box((x, BACK - 0.06, z + i * h - 0.035), (w + 0.07, 0.1, 0.07), frame)
    box((x, BACK - 0.14, z - 0.1), (w + 0.25, 0.3, 0.07), frame)


def lamp(x, y, z, shade, glow='#ffd9a0'):
    """a lamp hanging down to z, lit"""
    box((x, y, z + 0.2), (0.02, 0.02, 4), shade, bevel=0); ball((x, y, z + 0.06), 0.16, shade, (1, 1, 0.6)); ball((x, y, z - 0.06), 0.085, glow, glow=6)
    d = bpy.data.lights.new('lamp', 'POINT'); d.energy, d.color, d.shadow_soft_size = 14, rgb(glow), 0.1
    o = bpy.data.objects.new('lamp', d); o.location = (x, y - 0.15, z - 0.2); bpy.context.collection.objects.link(o)


# ---------------------------------------------------------------- outdoors
def sky(top, low, clouds=5):
    """the sky, from top down to low at the horizon, and its clouds"""
    a = _half(60) + 2; o = _mesh('sky', [(-a, 60, -5), (a, 60, -5), (a, 60, 45), (-a, 60, 45)], [(0, 1, 2, 3)], [m := bpy.data.materials.new('sky')]); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    uv, sep, ramp, em, out = (nt.nodes.new('ShaderNode' + k) for k in ('TexCoord', 'SeparateXYZ', 'ValToRGB', 'Emission', 'OutputMaterial'))
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.12, 0.65
    for e, c in zip(ramp.color_ramp.elements, (low, top)): e.color = (*rgb(c), 1)
    for a, b in ((uv.outputs['Generated'], sep.inputs[0]), (sep.outputs['Z'], ramp.inputs[0]), (ramp.outputs[0], em.inputs[0]), (em.outputs[0], out.inputs[0])): nt.links.new(a, b)
    o.visible_shadow = False; r = S['rnd']
    for i in range(clouds):
        x, z = ((i + 0.5) / clouds * 2 - 1) * 0.9 * _half(45) + r.uniform(-1, 1), r.uniform(11, 18)
        for k in range(3): ball((x + (k - 1) * 1.3, 45, z + (0.4 if k == 1 else 0)), 1.3 if k == 1 else 0.95, '#ffffff', (1.2, 0.6, 0.6), glow=0.35)


def house(x, y, w, h, walls, roof, door='#7a4a35', lit='#ffe3a6'):
    """a house, its front to the camera: h to the eaves, a roof on it (steps in a style of blocks), two lit windows and a door"""
    d = 0.9 * w; box((x, y + d / 2, 0), (w, d, h), walls, bevel=0.05)
    if S['soft']:
        a, t = w / 2 + 0.15, 0.62 * w; v = [(x + i * a, y + j, z) for j in (-0.15, d + 0.15) for i, z in ((-1, h - 0.03), (1, h - 0.03), (0, h + t))]
        _mesh('roof', v, [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], [_paint(roof)], bevel=0.05)
    else:
        for i in range(4): box((x, y + d / 2, h + i * 0.16 * w), (w * (1.15 - 0.28 * i), d + 0.3, 0.16 * w), roof)
    for i in (-0.25, 0.25):
        box((x + i * w, y - 0.03, 0.56 * h), (0.24 * w, 0.08, 0.24 * h), '#fff6e6'); box((x + i * w, y - 0.06, 0.58 * h), (0.17 * w, 0.08, 0.2 * h), lit, glow=0.9)
    box((x, y - 0.03, 0), (0.24 * w, 0.08, 0.42 * h), door)


def tree(x, y, h, leaves, trunk='#7a5238'):
    """a tree, h high"""
    box((x, y, 0), (0.09 * h, 0.09 * h, 0.45 * h), trunk)
    for dx, z, r in ((0, 0.34, 0.27), (-0.16, 0.42, 0.19), (0.17, 0.46, 0.18), (0.02, 0.62, 0.19)): ball((x + dx * h, y, z * h), r * h, leaves)


# ---------------------------------------------------------------- the light and the picture
def light(side='left', colour='#ffe0b0', outdoors=False):
    """the light, from the left or the right: the sun outdoors, else a wide soft light and a cool one from the camera"""
    from mathutils import Vector
    if side not in ('left', 'right'): sys.exit(f"place: light() comes from the 'left' or the 'right' (got {side!r})")
    k = -1 if side == 'left' else 1; S['side'] = side
    def put(kind, at, to, power, tint, size):
        d = bpy.data.lights.new('light', kind); d.energy, d.color = power, rgb(tint)
        if kind == 'SUN': d.angle = math.radians(size)
        else: d.size = size
        o = bpy.data.objects.new('light', d); o.location = at; o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.collection.objects.link(o)
    if outdoors: put('SUN', (k * 6, -5, 8), (0, 3, 0), 3.0, colour, 6 if S['soft'] else 1); return
    put('AREA', (k * 2.2, 1.5, 2.4), (-k * 0.8, BACK - 0.5, 1.0), 95, colour, 1.2); put('AREA', (0, -2, 2.6), (0, BACK, 1.2), 55, '#e6ecff', 3)


def picture():
    """renders the place into the location's next round"""
    sc = bpy.context.scene; c = bpy.data.cameras.new('camera'); c.sensor_fit, c.sensor_height, c.lens = 'VERTICAL', 24, 12 / TALL
    o = bpy.data.objects.new('camera', c); o.location = (0, NEAR, EYE); o.rotation_euler = (math.radians(90), 0, 0); sc.collection.objects.link(o); sc.camera = o
    sc.render.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = SAMPLES; sc.render.resolution_x, sc.render.resolution_y = S['px']
    sc.view_settings.view_transform = 'Standard'; sc.render.image_settings.file_format = 'PNG'
    if S['side'] is None: sys.exit("place: the picture has no light(): the character's light follows it")
    d, n = next_round(S['dir']); p = os.path.join(d, f"{S['lid']}-{n}-1.png"); sc.render.filepath = p
    try: bpy.ops.render.render(write_still=True); mark(p, S['side'])
    except BaseException: shutil.rmtree(d, ignore_errors=True); raise          # (no empty round on the page)
    rel = os.path.relpath(p, S['film']).replace(os.sep, '/')
    print(f"place: {rel}\nplace: look at it before you use it; then backdrop(picture='{rel}'), or the file its pick makes")
