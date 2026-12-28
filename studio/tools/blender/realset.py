"""A place as a real 3D set that whole scenes play in, again and again, in any film (#235, #144): characters sit on its sofa, stand and
hide behind it, and the cameras look at it from every side. Made of place.py's blocks and the ones below; it costs nothing.

A place is a folder of its own, $FILM/places/<name>/, with a set.py that says what stands where, in metres (x to the right, y away from
the front, z up; the middle of the floor is 0, 0). It has no character and no film's name in it. The scene script builds it by name, with
what it wants changed (kit/places.py), so the grey previz and the finished shot have one and the same room:

    R = room('living-room', time='evening', sofa='#2f7f86')

    from realset import *                                      set.py
    o = switches(time=('night', 'evening', 'day'), sofa='#dd5877', party=True)      what a scene may change, and what it is otherwise:
                                                               one of several (the first), a colour, on or off
    room(6.4, 5.4, 3.0, walls='#6b4a72', floor='#a8683f')      first: floor, ceiling and four walls
    with on('N'): window(-1.2, 1.2, 1.1, 1.3, '#f3e7cd')      place.py's blocks for a back wall, on any wall: 'N' the far one, 'S' the front,
                                                               'W' the left, 'E' the right; there x runs to the right as you face that wall
    sofa('sofa', (0, 0.6), 2.4, o.sofa)                        named pieces: seats and tops come from them
    mark('middle', 0, -0.8)                                    where somebody can stand (or hide='sofa': out of sight behind it)
    view('wide', (0, -2.5, 1.0), (0, 0.6, 0.7), 63)            a camera place: from, at, lens (degrees across the picture's diagonal)

What gives off light (string_lights, floor_lamp, lamp) lights the room too. on(), room() and the registry are here, the pieces below."""
import bpy, contextlib, math, random
from types import SimpleNamespace
from mathutils import Matrix, Vector
import place as P
from place import ball, box, window, shelf, lamp, counter, tree, _boxes, _mesh, _paint
from kit.picture import rgb

BACK = P.BACK
SET = {}                                            # what the set is: size, seats, tops, marks, views, pieces (name -> its objects), lights
TURN = dict(N=0, W=90, S=180, E=-90)                # deg: a back wall turned to that side


def begin(name, soft, **asked):
    """a new set, nothing drawn yet; asked: what the scene wants changed (switches())"""
    P.S.update(soft=soft, rnd=random.Random(name), px=(1080, 1920), side=None); SET.clear()
    SET.update(name=name, size=None, seats={}, tops={}, marks={}, hides={}, views={}, pieces={}, lights=[], asked=asked, switches={}, prints={}, air=None, before={o.name for o in bpy.data.objects})


@contextlib.contextmanager
def _made(name=None, move=None, shadow=True):
    """what is made inside belongs to the piece `name`, and is moved; shadow=False: hung high near the lamps, it would throw a big blot"""
    was = set(bpy.data.objects); yield; new = [o for o in bpy.data.objects if o not in was]
    if move is not None:
        for o in new:
            if o.parent is None: o.matrix_world = move @ o.matrix_basis
    if name: SET['pieces'].setdefault(name, []).extend(o.name for o in new)
    for o in new:
        o.visible_shadow = o.visible_shadow and shadow
        if o.type == 'LIGHT': SET['lights'].append(o.name)


def on(side, name=None):
    """what is built inside is built on that wall, as on place.py's back wall"""
    w, d, _ = SET['size']; far = (d if side in 'NS' else w) / 2
    return _made(name or 'wall-' + side, Matrix.Rotation(math.radians(TURN[side]), 4, 'Z') @ Matrix.Translation((0, far - BACK, 0)))


def at(x, y, turn=0.0, name=None):
    """what is built inside round (0, 0) stands at (x, y), turned"""
    return _made(name, Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(turn), 4, 'Z'))


def switches(**known):
    """what a scene may change here, with what it is otherwise; the scene's own words (begin()) laid over it. A tuple: one of these"""
    asked, out = SET['asked'], {k: v[0] if isinstance(v, tuple) else v for k, v in known.items()}
    for k, v in asked.items():
        if k not in known: raise ValueError('this place has no switch %r; it has %s' % (k, ', '.join(known)))
        w = known[k]
        if isinstance(w, tuple) and v not in w: raise ValueError('%s is one of %s (got %r)' % (k, ', '.join(map(repr, w)), v))
        if isinstance(w, bool) and not isinstance(v, bool): raise ValueError('%s is True or False (got %r)' % (k, v))
        if isinstance(w, str): rgb(v)
        out[k] = v
    SET['switches'] = {k: dict(now=out[k], of=list(v) if isinstance(v, tuple) else None) for k, v in known.items()}; return SimpleNamespace(**out)


def mark(name, x, y, facing=270, hide=None):
    """where somebody can stand, facing a compass direction; hide: the piece that hides who crouches there"""
    SET['marks'][name] = (x, y, facing); SET['hides'].update({name: hide} if hide else {})
def view(name, pos, to, lens=63): SET['views'][name] = (tuple(pos), tuple(to), lens)


# ---------------------------------------------------------------- the room
def room(w, d, h, walls, floor, ceiling='#3b2c45', trim='#f0dcc0', stripe=0.4, board=0.22):
    """the shell: a floor of boards, a ceiling and four striped walls with a skirting board, each a piece of its own (a camera may stand behind one)"""
    SET['size'] = (w, d, h); r = P.S['rnd']; soft = P.S['soft']
    with _made('floor'):
        paints = [_paint(floor, 0, v) for v in (0.86, 0.93, 1.0, 1.06, 1.12)]; n = math.ceil(w / board); items = []
        for i in range(n):
            y = -d / 2 - r.uniform(0, 1.2)
            while y < d / 2:
                l = r.uniform(1.0, 1.8); a, b = max(y, -d / 2), min(y + l, d / 2)
                if b - a > 0.02: items.append(((-w / 2 + (i + 0.5) * w / n, (a + b) / 2, -0.06), (w / n - 0.006, b - a - 0.006, 0.06), r.randrange(5)))
                y += l
        _boxes('floor', items, paints, 0.008)
    with _made('ceiling'): box((0, 0, h), (w, d, 0.1), ceiling, bevel=0)
    for side in 'NWSE':
        with on(side):
            wide = w if side in 'NS' else d; n = round(wide / stripe); s = wide / n
            _boxes('wall', [((-wide / 2 + (i + 0.5) * s, BACK + 0.06, 0), (s, 0.12, h), i % 2) for i in range(n)], [_paint(walls), _paint(walls, 0, 0.9)], 0)
            box((0, BACK - 0.02, 0), (wide, 0.04, 0.16), trim, bevel=0.012); box((0, BACK - 0.015, 0.16), (wide, 0.03, 0.02), trim, bevel=0.008); box((0, BACK - 0.03, h - 0.1), (wide, 0.06, 0.1), trim, bevel=0.02)


def _light(name, at_, colour, power, size=0.15, shadow=True):
    d = bpy.data.lights.new(name, 'POINT'); d.energy, d.color, d.shadow_soft_size, d.use_shadow = power, rgb(colour), size, shadow
    o = bpy.data.objects.new(name, d); o.location = at_; bpy.context.collection.objects.link(o); return o


def halo(at_, r, colour, power=0.5):
    """the soft glow round a light: a ball that is clear at its edge and shines in the middle"""
    name = 'halo %s %.2f' % (colour, power); m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); n = nt.nodes.new
        face, up, em, clear, add, out = (n('ShaderNode' + k) for k in ('LayerWeight', 'Math', 'Emission', 'BsdfTransparent', 'AddShader', 'OutputMaterial')); inv = n('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
        face.inputs[0].default_value = 0.35; up.operation = 'POWER'; up.inputs[1].default_value = 5.0; mul = n('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = power; em.inputs[0].default_value = (*rgb(colour), 1)
        for a, b in ((face.outputs['Facing'], inv.inputs[1]), (inv.outputs[0], up.inputs[0]), (up.outputs[0], mul.inputs[0]), (mul.outputs[0], em.inputs[1]), (clear.outputs[0], add.inputs[0]), (em.outputs[0], add.inputs[1]), (add.outputs[0], out.inputs[0])): nt.links.new(a, b)
        m.surface_render_method = 'BLENDED'; m.use_backface_culling = True
    n, k = 16, 10; v = [(at_[0] + r * math.sin(math.pi * i / k) * math.cos(math.tau * j / n), at_[1] + r * math.sin(math.pi * i / k) * math.sin(math.tau * j / n), at_[2] - r * math.cos(math.pi * i / k)) for i in range(k + 1) for j in range(n)]
    o = _mesh('halo', v, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k) for j in range(n)], [m]); o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); o.visible_shadow = False; return o


def tube(points, r, colour, name='tube'):
    c = bpy.data.curves.new(name, 'CURVE'); c.dimensions = '3D'; c.bevel_depth = r; c.bevel_resolution = 2; s = c.splines.new('POLY'); s.points.add(len(points) - 1)
    for p, q in zip(s.points, points): p.co = (*q, 1)
    c.materials.append(_paint(colour)); o = bpy.data.objects.new(name, c); bpy.context.collection.objects.link(o); return o


def lathe(at_, outline, colour, glow=0.0, n=28):
    """a turned thing: outline [(radius, height)] from its foot up"""
    v = [(at_[0] + r * math.cos(math.tau * j / n), at_[1] + r * math.sin(math.tau * j / n), at_[2] + z) for r, z in outline for j in range(n)]
    o = _mesh('turned', v, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(outline) - 1) for j in range(n)], [_paint(colour, glow)]); o.data.polygons.foreach_set('use_smooth', [P.S['soft']] * len(o.data.polygons)); return o


# ---------------------------------------------------------------- pieces
def sofa(name, at_, width, colour, cushions=('#f2c14e', '#6fb7b0', '#f0dcc0'), turn=0.0, seat=0.27, back=0.66, deep=0.78):
    """a big soft sofa, its front to the south: seats 'name-1'.. from the left as you face it"""
    x, y = at_; n = max(1, round((width - 0.36) / 0.75)); s = (width - 0.36) / n
    with at(x, y, turn, name):
        box((0, 0.02, 0.05), (width - 0.1, deep - 0.06, 0.13), colour, bevel=0.05); box((0, deep / 2 - 0.12, 0.08), (width - 0.12, 0.2, back - 0.12), colour, bevel=0.09)
        for i in (-1, 1): box((i * (width / 2 - 0.1), 0, 0.05), (0.22, deep, 0.4), colour, bevel=0.1); [box((i * (width / 2 - 0.12), j * (deep / 2 - 0.1), 0), (0.07, 0.07, 0.07), '#5a3a2a', bevel=0.015) for j in (-1, 1)]
        for i in range(n):
            u = (i - (n - 1) / 2) * s; box((u, -0.06, seat - 0.11), (s - 0.015, deep - 0.2, 0.115), colour, bevel=0.05); o = box((u, 0, 0), (s - 0.03, 0.15, back - seat + 0.06), colour, bevel=0.07)
            o.location = (0, deep / 2 - 0.24, seat - 0.01); o.rotation_euler = (math.radians(-9), 0, 0)
        for i, c in enumerate(cushions):
            u = (-0.5 + (i + 0.5) / len(cushions)) * (width - 0.8); o = box((0, 0, 0), (0.3, 0.1, 0.3), c, bevel=0.05); o.location = (u, deep / 2 - 0.36, seat + 0.03); o.rotation_euler = (math.radians(-18), math.radians((-14, 9, 17)[i % 3]), 0)
    a = math.radians(turn); put = lambda u, v: (x + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a))
    for i in range(n): SET['seats']['%s-%d' % (name, i + 1)] = (*put((i - (n - 1) / 2) * s, -0.02), seat, (270 + turn) % 360)
    mark(name + '-behind', *put(0, deep / 2 + 0.3), (270 + turn) % 360, hide=name); SET['tops'][name] = back


def table(name, at_, size, colour, height=0.45, turn=0.0, cloth=None):
    """a table on four legs; its top is a place for cups and bowls"""
    w, d = size
    with at(*at_, turn, name):
        box((0, 0, height - 0.05), (w, d, 0.05), colour, bevel=0.02); [box((i * (w / 2 - 0.07), j * (d / 2 - 0.07), 0), (0.06, 0.06, height - 0.05), colour, bevel=0.015) for i in (-1, 1) for j in (-1, 1)]
        if cloth: box((0, 0, height), (w * 0.94, d * 1.02, 0.008), cloth, bevel=0.003); [box((0, j * (d / 2 + 0.008), height - 0.13), (w * 0.94, 0.008, 0.135), cloth, bevel=0.003) for j in (-1, 1)]
    SET['tops'][name] = height + (0.008 if cloth else 0)


def rug(at_, size, colours, name='rug'):
    """a round-cornered rug of rings, each in the next colour"""
    x, y = at_; w, d = size
    with _made(name):
        for i, c in enumerate(colours):
            a, b = w / 2 * (1 - i * 0.17), d / 2 * (1 - i * 0.17); n = 64; e = 0.55; sgn = lambda q, p: math.copysign(abs(q) ** p, q)
            v = [(x + a * sgn(math.cos(math.tau * j / n), e), y + b * sgn(math.sin(math.tau * j / n), e), 0.012 + 0.004 * i) for j in range(n)]; _mesh('rug', v, [tuple(range(n))], [_paint(c)])


def string_lights(points, colours, sag=0.22, step=0.2, power=5.0, wire='#3a2a30', name='string-lights', bulb=0.03):
    """lights on a wire that hangs from point to point; they glow, and light what is near"""
    k = 0
    with _made(name, shadow=False):
        for (a, b) in zip(points, points[1:]):
            a, b = Vector(a), Vector(b); n = max(2, round((b - a).length / step)); way = [a.lerp(b, i / n) - Vector((0, 0, 4 * sag * (i / n) * (1 - i / n))) for i in range(n + 1)]; tube([tuple(p) for p in way], 0.006, wire, 'wire')
            for p in way[:-1]:
                c = colours[k % len(colours)]; k += 1; box((p.x, p.y, p.z - 0.03), (0.022, 0.022, 0.03), wire, bevel=0.004); ball((p.x, p.y, p.z - 0.03 - 2.3 * bulb), bulb, c, (1, 1, 1.2), glow=3.0); halo((p.x, p.y, p.z - 0.03 - 1.1 * bulb), 4.2 * bulb, c, 0.4)
            for u in (0.25, 0.75): p = a.lerp(b, u) - Vector((0, 0, 3 * sag * 0.25 + 0.16)); _light('string', p, '#ffcf8f', power, 0.35, False)


def floor_lamp(at_, colour='#f2c14e', pole='#5a3a2a', height=1.35, power=22, name='floor-lamp'):
    """a standing lamp with a shade that glows"""
    x, y = at_
    with _made(name):
        lathe((x, y, 0), [(0.0, 0.035), (0.15, 0.035), (0.17, 0.02), (0.17, 0.0)][::-1], pole); lathe((x, y, 0.02), [(0.016, 0), (0.016, height - 0.2)], pole)
        lathe((x, y, height - 0.3), [(0.25, 0), (0.17, 0.3)], colour, 0.75); lathe((x, y, height - 0.3), [(0.24, 0.0), (0.16, 0.3)][::-1], '#ffd9a0', 1.0); halo((x, y, height - 0.16), 0.62, '#ffb870', 0.2); _light('lamp', (x, y, height - 0.12), '#ffbe7a', power, 0.2)


def balloon(at_, colour, r=0.16, string=0.7):
    """a balloon, its middle at `at`, on a string"""
    x, y, z = at_; o = lathe((x, y, z - r * 1.25), [(0.0, 0.0), (0.2 * r, 0.05 * r), (0.55 * r, 0.42 * r), (0.86 * r, 0.9 * r), (r, 1.4 * r), (0.93 * r, 1.85 * r), (0.68 * r, 2.2 * r), (0.35 * r, 2.4 * r), (0.0, 2.46 * r)], colour)
    lathe((x, y, z - r * 1.36), [(0.0, 0.12 * r), (0.09 * r, 0.0)][::-1], colour); s = P.S['rnd'].uniform(-0.05, 0.05); tube([(x + s * math.sin(3 * i / 8), y + 0.5 * s * math.sin(2 * i / 8), z - r * 1.36 - string * i / 8) for i in range(9)], 0.004, '#f0dcc0', 'string'); return o


def balloons(at_, colours, name='balloons', r=0.17):
    """a bunch of them, their strings to one point on `at`"""
    x, y, z = at_; R = P.S['rnd']
    with _made(name):
        for i, c in enumerate(colours): a = math.tau * i / len(colours) + 0.4; k = 0.24 if len(colours) > 1 else 0; balloon((x + k * math.cos(a), y + k * math.sin(a), z + (0.2 if i % 2 else 0) + R.uniform(-0.05, 0.05)), c, r * R.uniform(0.9, 1.1), 0.75)


def print_on(name, size, matrix):
    """a flat place for a picture that a film may give (R.picture(name, file)): size (w, h), facing the front before matrix; not seen until then"""
    w, h = (v / 2 for v in size); o = _mesh('print-' + name, [(-w, 0, -h), (w, 0, -h), (w, 0, h), (-w, 0, h)], [(0, 1, 2, 3)], [_paint('#ffffff')]); uv = o.data.uv_layers.new(name='uv')
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = c
    o.matrix_basis = matrix; o.hide_render = o.hide_viewport = True; SET['prints'][name] = dict(object=o.name, size=tuple(size)); return o


def picture_frame(x, z, w, h, frame, inside, shapes=(), name=None):
    """a picture on the back wall: what is in it, shapes [(x, z, r, colour)] in shares of it. name: a film may put its own in"""
    if name: print_on(name, (w, h), Matrix.Translation((x, BACK - 0.056 - 0.004 * len(shapes), z + 0.04 + h / 2)))
    box((x, BACK - 0.02, z), (w + 0.08, 0.04, h + 0.08), frame, bevel=0.014); box((x, BACK - 0.035, z + 0.04), (w, 0.03, h), inside, bevel=0)
    for k, (u, v, r, c) in enumerate(shapes): _mesh('drawn', [(x + (u - 0.5) * w + r * w * math.cos(math.tau * j / 28), BACK - 0.054 - 0.004 * k, z + 0.04 + v * h + r * w * math.sin(math.tau * j / 28)) for j in range(28)], [tuple(range(28))], [_paint(c)])


def night(x, z, w, h, moon=(0.68, 0.7), stars=9, name='night'):
    """the sky in a window() on the back wall: its moon and its stars"""
    R = P.S['rnd']; disc = lambda a, b, r, c, g: _mesh('sky', [(a + r * math.cos(math.tau * j / 24), BACK - 0.053, b + r * math.sin(math.tau * j / 24)) for j in range(24)], [tuple(range(24))], [_paint(c, g)])
    a, b = x + (moon[0] - 0.5) * w, z + moon[1] * h; halo((a, BACK - 0.05, b), 0.2, '#fff2c8', 0.3); disc(a, b, 0.095, '#fff2c8', 1.6)
    for _ in range(stars): disc(x + R.uniform(-0.45, 0.45) * w, z + R.uniform(0.25, 0.95) * h, R.uniform(0.006, 0.013), '#fff8e0', 1.6)


def curtain(x, z, w, h, colour, side):
    """half a curtain beside a window() on the back wall, tied back low; x: the window's edge, side -1 its left"""
    n, m = 30, 16; wide = lambda t: w * (1 - 0.5 * math.exp(-((t - 0.62) / 0.16) ** 2)); at_ = lambda i, t: (x + side * (0.08 - (1 - i / n) * wide(t)), BACK - 0.11 + 0.028 * math.sin(i * 1.6), z + h * (1 - t))
    v = [at_(i, j / m) for j in range(m + 1) for i in range(n + 1)]; o = _mesh('curtain', v, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(m) for i in range(n)], [_paint(colour)])
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); o.modifiers.new('thick', 'SOLIDIFY').thickness = 0.012; box((x + side * (0.08 - 0.25 * w), BACK - 0.13, z + 0.35 * h), (0.54 * w, 0.09, 0.05), '#f0dcc0', bevel=0.015)


def lantern(at_, colour, r=0.17, wire=0.4, power=3.0, name='lantern'):
    """a round paper lantern that hangs, its top wire's end up at the ceiling"""
    x, y, z = at_
    with _made(name, shadow=False):
        ridge = [(r * (0.35 if i in (0, 24) else 1) * math.sin(math.pi * (0.12 + 0.76 * i / 24)) * (1 + 0.025 * (i % 2)), -0.86 * r * math.cos(math.pi * (0.12 + 0.76 * i / 24))) for i in range(25)]; lathe((x, y, z), ridge, colour, 0.85); halo((x, y, z), 1.9 * r, colour, 0.22); tube([(x, y, z + 0.8 * r), (x, y, z + wire)], 0.004, '#3a2a30', 'wire')
        if power: _light('lantern', (x, y, z - r - 0.08), colour, power, 0.2, False)


def disco_ball(at_, r=0.2, wire=0.4, name='disco-ball'):
    """a mirror ball: little tiles, some of them catching the light"""
    x, y, z = at_; pick = P.S['rnd']; items = []
    with _made(name, shadow=False):
        ball((x, y, z - r), r * 0.97, '#5b6488'); tube([(x, y, z + r), (x, y, z + wire)], 0.005, '#3a2a30', 'wire'); paints = [_paint(c, g) for c, g in (('#8fa0c8', 0), ('#c9d4f0', 0), ('#fff2c8', 1.3), ('#ffb3c8', 0.9), ('#a8e6dc', 0.9), ('#6b769c', 0))]; v, f, w = [], [], []
        for i in range(12):
            a, b = (math.pi * (0.04 + 0.92 * q / 12) for q in (i + 0.06, i + 0.94)); n = max(4, round(22 * math.sin((a + b) / 2)))
            for j in range(n):
                p, q = (math.tau * u / n for u in (j + 0.05, j + 0.95)); k = len(v); v += [(x + r * math.sin(t) * math.cos(u), y + r * math.sin(t) * math.sin(u), z + r * math.cos(t)) for t, u in ((a, p), (b, p), (b, q), (a, q))]; f.append((k, k + 1, k + 2, k + 3)); w.append(pick.choice((0, 0, 1, 1, 5, 5, 2, 3, 4)))
        _mesh('tiles', v, f, paints, w)


def coat(x, z, colour, h=0.72):
    """a coat on a hook of the back wall, its top at z"""
    o = lathe((0, 0, 0), [(0.0, 0.0), (0.19, 0.0), (0.185, 0.25 * h), (0.16, 0.6 * h), (0.15, 0.82 * h), (0.09, 0.95 * h), (0.03, h), (0.0, h)], colour); o.matrix_basis = Matrix.Translation((x, BACK - 0.1, z - h)) @ Matrix.Diagonal((1, 0.42, 1, 1))
    for i in (-1, 1): a = lathe((0, 0, 0), [(0.0, 0.0), (0.05, 0.0), (0.055, 0.35 * h), (0.045, 0.62 * h), (0.0, 0.66 * h)], colour); a.matrix_basis = Matrix.Translation((x + i * 0.165, BACK - 0.11, z - 0.74 * h)) @ Matrix.Rotation(math.radians(-i * 9), 4, 'Y')


def bunting(a, b, colours, sag=0.25, size=0.16, name='bunting'):
    """little flags on a line from a to b"""
    a, b = Vector(a), Vector(b); n = max(3, round((b - a).length / (size * 1.25))); way = lambda t: a.lerp(b, t) - Vector((0, 0, 4 * sag * t * (1 - t)))
    with _made(name, shadow=False):
        tube([tuple(way(i / 24)) for i in range(25)], 0.005, '#f0dcc0', 'line')
        for i in range(n): p, q = way((i + 0.12) / n), way((i + 0.88) / n); m = (p + q) / 2 - Vector((0, 0, size)); o = _mesh('flag', [tuple(p), tuple(q), tuple(m)], [(0, 1, 2)], [_paint(colours[i % len(colours)])]); o.modifiers.new('thick', 'SOLIDIFY').thickness = 0.004


def cup(at_, colour, drink='#8a4b2a', straw=None):
    x, y, z = at_; lathe((x, y, z), [(0.0, 0.004), (0.03, 0.0), (0.043, 0.105), (0.038, 0.105), (0.034, 0.085), (0.0, 0.085)], colour); lathe((x, y, z + 0.082), [(0.0375, 0.0), (0.0, 0.004)], drink)
    if straw: tube([(x + 0.01, y, z + 0.03), (x - 0.03, y, z + 0.17)], 0.005, straw, 'straw')


def pizza_box(at_, turn=0.0, colour='#e9d3ae', print_='#cf4f3f', size=0.34, name=None):
    """an open pizza box with what is left of a pizza. name: a film may print the inside of its lid"""
    x, y, z = at_; s = size; near = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, 'Z'); new = [box((0, 0, 0), (s, s, 0.012), colour, bevel=0)]
    new += [box((i * s / 2, 0, 0), (0.008, s, 0.035), colour, bevel=0) for i in (-1, 1)] + [box((0, i * s / 2, 0), (s, 0.008, 0.035), colour, bevel=0) for i in (-1, 1)]
    for r, h, c in ((0.44 * s, 0.018, '#d99a4e'), (0.39 * s, 0.024, '#f6c452')): ring = [(r * math.cos(a), r * math.sin(a)) for a in (math.radians(20 + 250 * i / 24) for i in range(25))]; n = len(ring); new.append(_mesh('pizza', [(0, 0, h)] + [(*p, h) for p in ring] + [(*p, 0.012) for p in ring] + [(0, 0, 0.012)], [(0, i, i + 1) for i in range(1, n)] + [(i, i + n, i + n + 1, i + 1) for i in range(1, n)] + [(0, 1, n + 1, 2 * n + 1), (0, 2 * n + 1, 2 * n, n)], [_paint(c)]))
    for a, r in ((50, 0.24), (95, 0.3), (130, 0.16), (165, 0.29), (215, 0.27), (245, 0.14)): new.append(ball((r * s * math.cos(math.radians(a)), r * s * math.sin(math.radians(a)), 0.02), 0.018, print_, (1, 1, 0.3)))
    lid = Matrix.Translation((0, s / 2, 0.035)) @ Matrix.Rotation(math.radians(-112), 4, 'X') @ Matrix.Translation((0, -s / 2, 0)); top = [box((0, 0, 0), (s, s, 0.01), colour, bevel=0), ball((0, 0, 0.0), 0.09, print_, (1, 1, 0.13))]
    if name: top.append(print_on(name, (0.92 * s, 0.92 * s), Matrix.Translation((0, 0, -0.004)) @ Matrix.Rotation(math.radians(90), 4, 'X')))
    for o in new: o.matrix_basis = near @ o.matrix_basis
    for o in top: o.matrix_basis = near @ lid @ o.matrix_basis


def book(at_, colour, size=(0.17, 0.24), turn=0.0, lean=-8, name=None):
    """a book that stands with its cover to the front. name: a film may give the cover"""
    w, h = size; M = Matrix.Translation(at_) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Rotation(math.radians(lean), 4, 'X'); new = [box((0, 0, 0), (w, 0.03, h), colour, bevel=0.004), box((0.004, 0, 0.006), (w - 0.004, 0.024, h - 0.012), '#f3e6cc', bevel=0)]
    if name: new.append(print_on(name, (w, h), Matrix.Translation((0, -0.017, h / 2))))
    for o in new: o.matrix_basis = M @ o.matrix_basis


def party_hat(at_, colour, dots, h=0.17, lean=0.0, turn=0.0):
    """a paper hat, standing or (lean) tipped over"""
    M = Matrix.Translation(at_) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Rotation(math.radians(lean), 4, 'Y'); new = [lathe((0, 0, 0), [(0.0, 0.0), (0.075, 0.0), (0.0, h)], colour), ball((0, 0, h - 0.02), 0.022, dots)]
    for i in range(9): a, t = i * 2.4, 0.12 + 0.075 * i; new.append(ball((0.075 * (1 - t) * math.cos(a), 0.075 * (1 - t) * math.sin(a), t * h - 0.009), 0.009, dots))
    for o in new: o.matrix_basis = M @ o.matrix_basis


def confetti(box_, colours, n=90, name='confetti'):
    """bits of paper on the floor in (x0, y0, x1, y1), none on top of each other's colour: calm, not a carpet"""
    r = P.S['rnd']; x0, y0, x1, y1 = box_; v, f, w = [], [], []
    for i in range(n):
        x, y, a, s = r.uniform(x0, x1), r.uniform(y0, y1), r.uniform(0, math.tau), r.uniform(0.012, 0.022); k = len(v); v += [(x + s * math.cos(a + b) * c, y + s * math.sin(a + b) * c, 0.036) for b, c in ((0, 1), (1.1, 0.8), (math.pi, 1), (math.pi + 1.1, 0.8))]; f.append((k, k + 1, k + 2, k + 3)); w.append(r.randrange(len(colours)))
    with _made(name, shadow=False): return _mesh('confetti', v, f, [_paint(c) for c in colours], w)


def bowl(at_, colour, inside, r=0.1, n=26):
    """a bowl full of round snacks in the colours of inside"""
    x, y, z = at_; R = P.S['rnd']; lathe((x, y, z), [(0.0, 0.0), (0.5 * r, 0.0), (0.85 * r, 0.3 * r), (r, 0.62 * r), (0.93 * r, 0.62 * r), (0.6 * r, 0.3 * r), (0.0, 0.28 * r)], colour)
    for i in range(n): a, d = R.uniform(0, math.tau), r * 0.8 * math.sqrt(R.random()); ball((x + d * math.cos(a), y + d * math.sin(a), z + r * (0.42 + 0.35 * (1 - d / r)) * R.uniform(0.85, 1.05)), r * R.uniform(0.14, 0.2), R.choice(inside))


def bottle(at_, colour, label='#f0dcc0', h=0.26):
    x, y, z = at_; lathe((x, y, z), [(0.0, 0.0), (0.04, 0.0), (0.042, 0.55 * h), (0.034, 0.68 * h), (0.015, 0.8 * h), (0.015, 0.97 * h), (0.019, h), (0.0, h)], colour); lathe((x, y, z + 0.2 * h), [(0.0435, 0.0), (0.0435, 0.28 * h)], label)


def plant(at_, pot, leaves, h=0.8, n=9, name=None):
    """a pot with big leaves"""
    x, y = at_; R = P.S['rnd']
    with _made(name or 'plant'):
        r = 0.16 * h + 0.03; lathe((x, y, 0), [(0.0, 0.0), (0.72 * r, 0.0), (r, 0.3 * h), (1.08 * r, 0.3 * h), (1.08 * r, 0.35 * h), (0.9 * r, 0.35 * h), (0.0, 0.32 * h)], pot)
        for i in range(n):
            a = math.tau * i / n + R.uniform(-0.2, 0.2); tall = h * R.uniform(0.55, 1.0); out_ = 0.34 * h * R.uniform(0.6, 1.1); wide = 0.13 * h; side = Vector((-math.sin(a), math.cos(a), 0)); rows = []
            for j in range(9): t = j / 8; m = Vector((x + math.cos(a) * out_ * t ** 1.6, y + math.sin(a) * out_ * t ** 1.6, 0.3 * h + tall * (math.sin(t * 2.0) / math.sin(2.0) * 0.62 if t > 0 else 0))); q = wide * math.sin(math.pi * min(1, 0.06 + 0.94 * t)) ** 0.8; rows += [tuple(m - side * q), tuple(m + Vector((0, 0, -0.25 * q))), tuple(m + side * q)]
            o = _mesh('leaf', rows, [(3 * j + k, 3 * j + k + 1, 3 * j + k + 4, 3 * j + k + 3) for j in range(8) for k in (0, 1)], [_paint(leaves, 0, R.uniform(0.85, 1.15))]); o.data.polygons.foreach_set('use_smooth', [True] * 16); o.modifiers.new('thick', 'SOLIDIFY').thickness = 0.006


def door(x, w, h, colour, knob='#f2c14e', trim='#f0dcc0'):
    """a door on the back wall"""
    box((x, BACK - 0.02, 0), (w + 0.18, 0.05, h + 0.09), trim, bevel=0.015); box((x, BACK - 0.045, 0.01), (w, 0.05, h), colour, bevel=0.012)
    for z0, k in ((0.12, 0.36), (0.55, 0.38)): [box((x + i * w * 0.23, BACK - 0.066, z0 * h), (w * 0.34, 0.025, k * h), colour, bevel=0.01) for i in (-1, 1)]
    ball((x + 0.4 * w, BACK - 0.1, 0.47 * h), 0.032, knob)


def air(colour, share=0.2):
    """the light that comes from everywhere: every colour of the set gives off this share of itself, so no corner is black. (The world's own
    light would fall on the characters too, whose light is the film's.)"""
    SET['air'] = (tuple(rgb(colour)), share)


def finish():
    """the set as the scene gets it: each piece one object (two when a part of it throws no shadow), and the air's light in its colours. {piece: [its objects]}"""
    dg = bpy.context.evaluated_depsgraph_get(); prints = {p['object'] for p in SET['prints'].values()}; known = SET.pop('before') | {o for names in SET['pieces'].values() for o in names}
    SET['pieces'].setdefault('rest', []).extend(o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and o.name not in known and o.name not in prints)
    for piece, names in SET['pieces'].items():
        parts, whole = {}, []
        for o in (bpy.data.objects[n] for n in dict.fromkeys(names) if n not in prints):
            if o.type not in ('MESH', 'CURVE'): continue
            new = bpy.data.objects.new(piece, bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=False, depsgraph=dg)); new.matrix_world = o.matrix_world.copy(); bpy.context.scene.collection.objects.link(new); parts.setdefault(o.visible_shadow, []).append((new, o))
        for shadow, pairs in parts.items():
            new = [n for n, _ in pairs]; [bpy.data.objects.remove(o) for _, o in pairs]
            if len(new) > 1:
                with bpy.context.temp_override(active_object=new[0], object=new[0], selected_objects=new, selected_editable_objects=new): bpy.ops.object.join()
            new[0].visible_shadow = shadow; new[0]['piece'] = piece; whole.append(new[0].name)
        SET['pieces'][piece] = whole
    SET['pieces'] = {k: v for k, v in SET['pieces'].items() if v}
    return SET['pieces']


def lit_by_air(materials):
    """air()'s light put in these materials, but for what gives off its own"""
    if not SET['air']: return
    tint, share = SET['air']
    for m in materials:
        b = m.node_tree.nodes.get('Principled BSDF')
        if b and not b.inputs['Emission Strength'].default_value:
            c = b.inputs['Base Color']; e = b.inputs['Emission Color']
            if c.links: mix = m.node_tree.nodes.new('ShaderNodeVectorMath'); mix.operation = 'MULTIPLY'; mix.inputs[1].default_value = tint; m.node_tree.links.new(c.links[0].from_socket, mix.inputs[0]); m.node_tree.links.new(mix.outputs[0], e)
            else: e.default_value = (*(a * t for a, t in zip(c.default_value, tint)), 1)
            b.inputs['Emission Strength'].default_value = share


def soft_light(at_, to, power, colour, size=2.5, shadow=True):
    """a wide soft light that nobody sees: the room's own twilight"""
    d = bpy.data.lights.new('soft', 'AREA'); d.energy, d.color, d.size, d.use_shadow = power, rgb(colour), size, shadow; o = bpy.data.objects.new('soft', d); o.location = at_; o.rotation_euler = (Vector(to) - Vector(at_)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.collection.objects.link(o); SET['lights'].append(o.name); return o
