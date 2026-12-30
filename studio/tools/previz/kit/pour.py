"""Things that pour in on somebody: letters, chat bubbles, notifications, parcels, coins, hearts. One comes, then a few, then many. In a scene script, after the
shots, and after the figures sit and act (it goes round their heads as they move):

    P = pour_in(t0=2.0, t1=5.0)                                        letters, from above and from both sides; they come to lie on the floor, the sofa and in laps
    pour_in('chat', many=18, t0=2, t1=5, stay='air', texts=['hi!', '...', 'where are you?'])        chat bubbles that stay in the air round the heads, turned to the lens
    P.lands                                                            the seconds at which each one lands, for its sound (the take JSON has them too, as `poured`)
        what      None or 'letters', 'chat', 'notes' (a phone's notification), 'parcels', or a thing of the scene (an object, or the empty its parts hang on: it is
                  copied, and is not there itself). A list takes turns
        many      how many come (1 to 400). One that no room is found for is left out, and a line says how many were
        t0, t1    the first is on its way from t0, the last one lands at t1
        who       a figure or a list of them, on whom it pours (None: everybody in the scene)
        ways      where from, in any mix: 'top', 'left', 'right'; 'pop': it is just there; 'start': out of `start`
        start     a point of the world, or an object: a letter slot, a phone
        stay      'down': they lie where they land; 'air': they hang round the heads, each whole in the picture and clear of everybody, so it can be read (it is hidden in a later shot in which it can't); 'gone': in the air, and each shrinks away after `hold` seconds
        grow      0.5: few at first, then many; 1: evenly
        texts     what stands on chat bubbles and notes, in turn: a few words, or '...' for the three dots. font: as a name tag's
        colours   '#rrggbb', in turn. size: that many times the normal one. seed: another number, another pouring
        faces     [(x, y, z, how far round it)] no one is ever before (None: the head of every figure, as it moves)
        ground    the objects they may lie on (None: all there is, as it stands at t1)

Nothing is simulated: each one's way is worked out here once and keyed, so every frame is right by itself, wherever a render begins. None is ever before a face in the
shot that is on, none flies through another. All of a kind and colour share one mesh, the ink line in it, so a hundred cost little more than one.

plan(), its way, its place and whether a face is covered, is plain Python: tools/previz/test_pour.py."""
import json, math, os, random, sys

__all__ = ['pour_in']
KEY = 'hh_poured'
THERE = []                  # after each pouring of the scene, all that are there (plan()): the next one goes round them
KINDS = 'letters', 'chat', 'notes', 'parcels'
PAINTS = {'letters': ('#fbf0d8', '#f6d7dc', '#cfe6ee', '#f7dc9a', '#fffaf0'), 'chat': ('#5aa9f0', '#ffffff', '#62c98a', '#ffffff'), 'notes': ('#ffffff',), 'parcels': ('#d9a566', '#c98f52', '#e3b87c')}
ACCENTS = '#d8344a', '#e2673c', '#4f8fa8', '#8f7ae0', '#e0a020'
TEXTS = {'chat': ('hi!', '...', 'hello?', 'are you there?', '...', 'wow', 'me too!'), 'notes': ('New message', '3 new messages', 'Missed call', 'New comment')}
SIZES = {'letters': (0.27, 0.185), 'parcels': (0.24, 0.18), 'chat': (0.36, 0.17), 'notes': (0.46, 0.15)}      # m: about how large one lies or hangs there
FLIES = {'top': (0.9, 1.3), 'left': (0.55, 0.8), 'right': (0.55, 0.8), 'start': (0.5, 0.75), 'pop': (0.3, 0.4)}      # s: how long one is on its way
STAYS = 'down', 'air', 'gone'
BESIDE = 0.47               # of a head's smaller side: this far round its middle is face
SLOPE = 0.6                 # steeper ground than this holds nothing
HEAP = 4                    # so many lie on one another at most
TRIES = 160                 # for one, before it is left out
FULL = 8                    # so many in a row in one shot that found no place: there is no more room in it, the rest isn't tried
THICK = 0.1                 # m: a thing this high stands where it lands, and goes round bodies and furniture on its way (a letter slides past them)
SPRING = 0.35, 0.68, 1.01, 1.06, 1.02, 1.0      # how large one is that comes to hang in the air, every second frame
LEANS = 0.16                # rad: as far as this one leans in the air
LOOSE = 0.02                # m: free round one that hangs in the air (it breathes)
CELLS = 45                  # across a picture: how finely it is looked at what is in the way
HANGS = 0.94, 0.72, 0.72    # as far as this to the sides, up and down they hang, of the way to the picture's edge (the apps lay their own things over the rest)


# ---------------------------------------------------------------- when, on which way, and past whom (plain Python)
def add(a, b, k=1.0): return tuple(x + y * k for x, y in zip(a, b))
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]
def length(a): return math.sqrt(dot(a, a))
def unit(a): k = length(a); return tuple(x / k for x in a)


def times(many, t0, t1, grow=0.5, seed=1):
    """when each of so many lands, sorted: the first soon after t0, closer and closer together up to t1 (grow 1: evenly)"""
    r = random.Random('when %s' % seed); first = min(0.5 * (t1 - t0), 0.8); return sorted(t0 + first + (t1 - t0 - first) * ((i + r.random()) / many) ** grow for i in range(many))


def flight(way, start, end, u, long, turn):
    """((x, y, z), the wobble, the spin) of one with a share u of its way left (1: it begins, 0: it is there). start: where it comes from; long: the seconds
    it takes; turn: its own (phase, sway, drift, direction). The wobble is a tilt in radians, the spin a turn round the upright"""
    phase, sway, drift, way_ = turn; k = min(1.0, 2.5 * u)
    if way == 'top': s = 3.2 * math.pi * u * long + phase; f = sway * math.sin(s) * k; return (end[0] + math.cos(way_) * f + drift * u, end[1] + math.sin(way_) * f, end[2] + (start[2] - end[2]) * u ** 0.92), 0.75 * math.cos(s) * k, 1.8 * u * (1 if drift > 0 else -1)
    if way == 'pop': return add(end, sub(start, end), u * u), 0.0, 0.0
    e = u ** 1.25; return add(add(end, sub(start, end), e), (0, 0, 0.10 * math.sin(math.pi * min(1.0, 1.15 * u)))), 0.30 * k, 3.0 * u


def covers(lens, faces, at, r):
    """whether a thing of radius r at `at` stands before a face, or in it, seen from the lens. faces: [(its middle, its radius)]"""
    d = sub(at, lens); far = length(d)
    if far < 1e-6: return True
    n = unit(d)
    for c, big in faces:
        to = sub(c, lens); k = dot(to, n)
        if length(sub(at, c)) < big + 0.3 * r or k > far - 0.05 and length(sub(to, tuple(x * k for x in n))) < big + r * k / far: return True          # (both as they look at the face's distance)
    return False


def seen(view, at):
    """where a view (its place, ahead, right, up, half its width and half its height for a metre away) sees a point: (to the right, up, how far ahead)"""
    d = sub(at, view[0]); z = dot(d, view[1]); return dot(d, view[2]) / max(1e-6, z), dot(d, view[3]) / max(1e-6, z), z


def readable(view, at, w, h, sight):
    """whether what hangs there is whole in the picture with nobody before it or behind it, and no thing before it; or it is all out of the picture. sight: the picture
    in cells, rows from the top, each how far ahead the first thing in it is, 0 where a figure is; or None: nothing is in the way"""
    x, y, z = seen(view, at); tx, ty = view[4:]; hw, hh = (w / 2 + LEANS * h / 2 + LOOSE) / max(1e-6, z), (h / 2 + LEANS * w / 2 + LOOSE) / max(1e-6, z)
    if z < 0.05 or abs(x) - hw > tx or abs(y) - hh > ty: return True
    if abs(x) + hw > tx or abs(y) + hh > ty: return False
    if sight is None: return True
    rows, cols = len(sight), len(sight[0]); cell = lambda v, n: min(n - 1, max(0, int(v * n))); return all(sight[j][i] > z for j in range(cell((1 - (y + hh) / ty) / 2, rows), cell((1 - (y - hh) / ty) / 2, rows) + 1) for i in range(cell(((x - hw) / tx + 1) / 2, cols), cell(((x + hw) / tx + 1) / 2, cols) + 1))


def lies(r, view, thing, far, chin, under, inside, lying):
    """a place on the ground where one could come to lie: (its middle, (its right, its front, its up), how large), or None. far: how far ahead those stand on
    whom it pours; chin: how high their lowest chin is; under(x, y, from): how high the ground is; lying: those that are there"""
    w, h, tall = thing; pos, ahead, right, up, tx, ty = view; behind = r.random() < 0.28; way = add(add(ahead, right, tx * r.uniform(-1.02, 1.02)), up, ty * (r.uniform(-0.1, 0.9) if behind else r.uniform(-1.02, 0.25)))
    if behind: at = add(pos, way, far + r.uniform(0.45, 1.3))
    elif way[2] > -0.02: return None
    else: at = add(pos, way, min((pos[2] - r.choice((0.0, 0.0, 0.0, 0.3, 0.45))) / -way[2], far + 1.6))
    if not inside(at): return None
    top = max(chin + 0.02, 0.3); a = r.uniform(0, math.tau); x, y = (math.cos(a), math.sin(a), 0.0), (-math.sin(a), math.cos(a), 0.0); X, Y = 0.44 * w, 0.44 * h; nine = [(j, k) for j in (-1, 0, 1) for k in (-1, 0, 1)]; high = {}
    for j, k in nine:
        p = add(add(at, x, j * X), y, k * Y); high[j, k] = under(p[0], p[1], top + 0.9)
        if high[j, k] > top - 0.05: return None
    stands = tall > THICK; a, b = (0.0, 0.0) if stands else (sum(high[q] * q[0] for q in nine) / 6 / X, sum(high[q] * q[1] for q in nine) / 6 / Y); z = max(high[j, k] - a * j * X - b * k * Y for j, k in nine)
    if max(abs(a), abs(b)) > SLOPE or max(z + a * j * X + b * k * Y - high[j, k] for j, k in nine) > 0.09: return None
    x = unit(add(x, (0, 0, a))); y = add(y, (0, 0, b)); y = unit(add(y, x, -dot(x, y))); n = cross(x, y); at = at[0], at[1], z + tall / 2 + 0.002; near = [o for o in lying if math.hypot(o[0][0] - at[0], o[0][1] - at[1]) < 0.5 * (max(w, h) + o[2]) and abs(o[0][2] - at[2]) < 0.25]
    if len(near) >= HEAP or near and (stands or any(o[3] or dot(o[1], n) < 0.985 for o in near)): return None
    return add(at, (0, 0, (0.85 * tall + 0.002) * len(near))), (x, y, n), max(w, h)


def hangs(r, view, thing, far, inside, there):
    """a place in the air round the heads, whole in the picture and beside the ones that are seen there: the same three. there: [(to the right, up, half its width, half its height)]"""
    w, h, _ = thing; pos, ahead, right, up, tx, ty = view; d = far + r.uniform(-0.10, 0.75); u, v = tx * r.uniform(-1, 1), ty * r.uniform(-HANGS[2], HANGS[1]); at = add(pos, add(add(ahead, right, u), up, v), d); hw, hh = w / 2 / d, h / 2 / d
    if abs(u) + hw > tx * HANGS[0] or v + hh > ty * HANGS[1] or v - hh < -ty * HANGS[2] or not inside(at) or at[2] < 0.12 or any(abs(u - o[0]) < hw + o[2] and abs(v - o[1]) < hh + o[3] for o in there): return None
    a = r.uniform(-LEANS, LEANS); return at, (add(tuple(x * math.cos(a) for x in right), up, math.sin(a)), add(tuple(x * math.cos(a) for x in up), right, -math.sin(a)), tuple(-x for x in ahead)), max(w, h)


def plan(things, lands, view, faces, far, chin, under=lambda x, y, top: 0.0, bounds=None, ways=('top', 'left', 'right'), start=None, stay='down', hold=0.8, fps=24, last=240, seed=1, sight=lambda f: None, touches=lambda p, r: False, shot=lambda f: 0, first=1, there=((), ())):
    """([one of: why it has no place, or its number, frame it lands on, the last one it is there on, those it is hidden on, way, flight {frame: (place, wobble, spin)}, own
    turn, place and axes], the ones that are there now: `there` for the next plan). things: how wide, deep and high each is; lands: when, in frames, sorted; view(f), faces(f),
    far(f), chin(f), shot(f): what the shot that is on sees on a frame, the faces there, how far ahead those stand on whom it pours, how high their lowest chin is, and which
    shot it is; first: no one is on its way before this frame; last: the scene's last; sight(f): what is in the way of those that hang in the air (readable()); touches(p, r):
    whether a body or a piece is so near a point"""
    r = random.Random(seed); air, lying, out = list(there[0]), list(there[1]), []; inside = lambda p: not bounds or all(bounds[0][i] + 0.12 < p[i] < bounds[1][i] - 0.12 for i in (0, 1)) and p[2] < bounds[1][2] - 0.2
    def one(i, thing, end):
        w, h, tall = thing; rad = 0.43 * math.hypot(w, h); v = view(end); gone = last if stay != 'gone' else min(last, end + max(1, round(hold * fps))); solid = stay != 'down' or tall > THICK
        beside = [(*seen(v, o[0])[:2], o[4] / 2 / seen(v, o[0])[2], o[5] / 2 / seen(v, o[0])[2]) for o in lying if o[8] and o[6] > end - 2]; got = lies(r, v, thing, far(end), chin(end), under, inside, lying) if stay == 'down' else hangs(r, v, thing, far(end), inside, beside)
        if not got: return 'no free place in the picture'
        at, axes, big = got; hides = set()
        if stay == 'down':
            if any(covers(view(f)[0], faces(f), at, rad) for f in range(end, gone + 1, 3)): return 'they would lie before a face'
        else:                                                # (in a later shot in which it can't be read it is hidden; in its own it has to be)
            for f in sorted({*range(end, gone + 1, 6), gone}):
                if shot(f) not in hides and not (readable(view(f), at, w, h, sight(f)) and not covers(view(f)[0], faces(f), at, 0.5 * big)): hides.add(shot(f))
            if shot(end) in hides: return 'somebody or something is in the way'
        way = r.choice(ways); long = min(r.uniform(*FLIES[way]), max(3, end - first) / fps); n = max(3, round(long * fps)); turn = r.uniform(0, math.tau), r.uniform(0.06, 0.15), r.uniform(-0.35, 0.35), r.uniform(0, math.tau); ahead = seen(v, at)[2]; middle = add(v[0], v[1], ahead)
        if way == 'top': from_ = at[0], at[1], min(max(at[2] + 0.5, middle[2] + ahead * v[5] + 0.3), bounds[1][2] + 0.25 if bounds else math.inf)
        elif way == 'pop': from_ = add(at, (0, 0, -0.10))
        elif way == 'start': from_ = start
        else: from_ = add(add(middle, v[2], (-1 if way == 'left' else 1) * (ahead * v[4] + 0.6 * w + 0.15)), (0, 0, at[2] - middle[2] + (0.22 if stay == 'down' else 0.0)))
        path = {end - j: flight(way, from_, at, j / n, long, turn) for j in range(n + 1) if end - j >= first}
        for f, (p, _, _) in path.items():
            if covers(view(f)[0], faces(f), p, rad): return 'their way goes before a face'
            if solid and end - f > (4 if stay == 'down' else -1) and touches(p, 0.45 * min(w, h)): return 'somebody or something is in their way'
            if any(f in o and length(sub(p, o[f][0])) < 0.8 * (rad + q) for o, q in air) or end - f > 5 and any(o[7] <= f <= o[6] and length(sub(p, o[0])) < 0.62 * o[2] for o in lying): return 'there are too many at once'
        if any(length(sub(at, o[f][0])) < 0.8 * (rad + q) for o, q in there[0] for f in o if f >= end): return 'there are too many at once'          # (an earlier pouring's that comes by later)
        air.append((path, rad)); lying.append((at, axes[2], big, tall > THICK, w, h, gone, end, stay != 'down')); return dict(i=i, end=end, gone=gone, hidden=[f for f in range(end, gone + 1) if shot(f) in hides], way=way, path=path, turn=turn, at=at, axes=axes)
    none = []                                                # the shots of the last ones that found no place
    for i, (thing, end) in enumerate(zip(things, lands)):
        if none[-FULL:] == [shot(end)] * FULL: out.append('there is no more room'); continue
        why = []
        for _ in range(TRIES):
            q = one(i, thing, end)
            if isinstance(q, dict): break
            why.append(q)
        out.append(q if isinstance(q, dict) else max(set(why), key=lambda k: (why.count(k), k))); none = [] if isinstance(q, dict) else none + [shot(end)]
    return out, (tuple(air), tuple(lying))


# ---------------------------------------------------------------- what they look like
def _mix(a, b, k): return tuple(x + (y - x) * k for x, y in zip(a, b))


class _Shape:
    """a mesh put together of coloured faces, its line round it: one for all of its kind and colour"""
    def __init__(self): self.v, self.f, self.c = [], [], []
    def put(self, pts, faces, colour): n = len(self.v); self.v += [tuple(p) for p in pts]; self.f += [tuple(n + i for i in q) for q in faces]; self.c += [tuple(colour)] * len(faces)
    def slab(self, ring, z0, z1, colour, side=None):
        """an outline [(x, y)], counted to the left, as thick as from z0 to z1"""
        n = len(ring); self.put([(x, y, z0) for x, y in ring] + [(x, y, z1) for x, y in ring], [tuple(range(n))[::-1], tuple(range(n, 2 * n))], colour); self.put([(x, y, z) for z in (z0, z1) for x, y in ring], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], side or colour)
    def both(self, pts, tris, z, colour):
        """flat faces [(x, y)] on both sides, a hair over them, read from either"""
        self.put([(x, y, z) for x, y in pts], tris, colour); self.put([(-x, y, -z) for x, y in pts], tris, colour)
    def mesh(self, name, ink, line):
        """its Blender mesh; ink: the line's colour, line: how wide it is, in m (0: none). The line is the shape once more, pushed out and turned inside out, in the mesh itself"""
        import bpy, bmesh
        me = bpy.data.meshes.new(name); me.from_pydata(self.v, [], self.f); at = me.attributes.new('paint', 'FLOAT_COLOR', 'FACE')
        for i, c in enumerate(self.c): at.data[i].color = (*c, 1)
        me.materials.append(_paint()); me.update()
        if line:
            solid = getattr(self, 'body', None) or len(self.f); bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); keep = [f for f in bm.faces if f.index < solid]; got = bmesh.ops.duplicate(bm, geom=list({v for f in keep for v in f.verts}) + list({e for f in keep for e in f.edges}) + keep)['geom']; new = [g for g in got if isinstance(g, bmesh.types.BMFace)]; bmesh.ops.remove_doubles(bm, verts=list({v for f in new for v in f.verts}), dist=1e-5); new = [f for f in new if f.is_valid]; bmesh.ops.recalc_face_normals(bm, faces=new); bm.normal_update(); vs = {v for f in new for v in f.verts}; out = {v: sum((f.normal for f in v.link_faces), v.normal * 0) for v in vs}
            for v in vs: d = out[v]; m = max(1e-6, d.length); v.co += d / m * line * 1.05
            bmesh.ops.reverse_faces(bm, faces=new)
            for f in new: f.material_index = 1
            bm.to_mesh(me); bm.free(); me.materials.append(_ink(ink)); me.update()
        return me


def _paint():
    """the one material that shows each face's own colour, shaded by the look as the characters are"""
    import bpy
    m = bpy.data.materials.get('poured')
    if m: return m
    m = bpy.data.materials.new('poured'); m.use_nodes = True; nt = m.node_tree; a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'paint'; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.7; nt.links.new(a.outputs['Color'], b.inputs['Base Color']); return m


def _ink(rgb):
    import bpy
    m = bpy.data.materials.get('poured-ink')
    if m: return m
    m = bpy.data.materials.new('poured-ink'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); e, o = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial'); e.inputs['Color'].default_value = (*rgb, 1); nt.links.new(e.outputs[0], o.inputs[0]); m.use_backface_culling = m.use_backface_culling_shadow = True; return m


def _round(w, h, r, n=7):
    """a round-cornered rectangle's outline, its middle at 0"""
    return [(sx * (w / 2 - r) + r * math.cos(a), sy * (h / 2 - r) + r * math.sin(a)) for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for i in range(n + 1) for a in [math.radians(a0 + 90 * i / n)]]


def _write(shape, text, font, box, at, z, colour):
    """a line of text on both sides of a shape, as large as it fits a box (w, h) round `at`"""
    N = sys.modules['kit.nametag']; pts, tris = N._flat(N._font(font or N.FONT)[0], text)
    if not len(pts): return
    lo, hi = pts.min(0), pts.max(0); k = min(box[0] / max(1e-6, hi[0] - lo[0]), box[1] / 0.72); m = (lo + hi) / 2; shape.both([((x - m[0]) * k + at[0], (y - 0.33) * k + at[1]) for x, y in pts], [tuple(t) for t in tris], z, colour)


def _letter(s, paint, accent, text, font):
    w, h = SIZES['letters']; z = 0.007; dark = _mix(paint, (0, 0, 0), 0.22); line = _mix(paint, (0.10, 0.04, 0.02), 0.75); s.slab(_round(w, h, 0.008, 1), -z, z, paint); s.body = len(s.f)
    s.put([(-w / 2, h / 2, z + 0.0012), (w / 2, h / 2, z + 0.0012), (0, -0.12 * h, z + 0.0012)], [(0, 2, 1)], line); s.put([(-w / 2 + 0.012, h / 2, z + 0.0024), (w / 2 - 0.012, h / 2, z + 0.0024), (0, -0.05 * h, z + 0.0024)], [(0, 2, 1)], dark)
    disc = lambda r, up, c, n=18: s.put([(r * math.cos(math.tau * i / n), -0.05 * h + r * math.sin(math.tau * i / n), up) for i in range(n)], [tuple(range(n))], c); disc(0.030, z + 0.0036, _mix(accent, (0, 0, 0), 0.5)); disc(0.025, z + 0.0048, accent)
    bar = lambda x, y, a, b, up, c: s.put([(x - a, y - b, -z - up), (x + a, y - b, -z - up), (x + a, y + b, -z - up), (x - a, y + b, -z - up)], [(3, 2, 1, 0)], c); bar(-0.33 * w, 0.24 * h, 0.028, 0.034, 0.0012, accent); bar(-0.33 * w, 0.24 * h, 0.020, 0.026, 0.0024, _mix(accent, (1, 1, 1), 0.8)); [bar(0.12 * w, q * h, 0.06, 0.004, 0.0012, line) for q in (0.05, -0.10, -0.25)]


def _chat(s, paint, accent, text, font):
    """a speech bubble with its tail to one side, a few words in it or three dots"""
    light = sum(paint) / 3 > 0.6; w = min(0.62, 0.15 + 0.032 * max(3, len(text))); h = SIZES['chat'][1]; z = 0.02; ring = _round(w, h, 0.075); side = -1 if light else 1; tail = [(side * (w / 2 - 0.105), -h / 2), (side * (w / 2 - 0.010), -h / 2 - 0.052)]
    ring = ring[:20] + tail[::-1] + ring[24:] if light else ring[:24] + tail + ring[28:]          # (one outline: the tail takes the place of a corner's lower part)
    s.slab(ring, -z, z, paint, _mix(paint, (0, 0, 0), 0.15)); s.body = len(s.f); ink = (0.02, 0.02, 0.05) if light else (1, 1, 1)
    if text.strip() in ('...', '…'):
        n = 16
        for i in (-1, 0, 1): s.both([(i * 0.052 + 0.0185 * math.cos(math.tau * j / n), 0.0185 * math.sin(math.tau * j / n)) for j in range(n)], [tuple(range(n))], z + 0.002, _mix(ink, paint, 0.35))
    else: _write(s, text, font, (w - 0.09, 0.075), (0, 0), z + 0.002, ink)


def _note(s, paint, accent, text, font):
    """a phone's notification: an icon, a line of words and a grey line under it"""
    w, h = SIZES['notes']; z = 0.012; s.slab(_round(w, h, 0.042), -z, z, paint, _mix(paint, (0, 0, 0), 0.12)); s.body = len(s.f); a = 0.098; x = -w / 2 + 0.026 + a / 2; ring = _round(a, a, 0.026, 5); s.both([(x + p, q) for p, q in ring], [tuple(range(len(ring)))], z + 0.002, accent)
    n = 18; s.both([(x + 0.026 * math.cos(math.tau * j / n), 0.004 + 0.022 * math.sin(math.tau * j / n)) for j in range(n)], [tuple(range(n))], z + 0.004, (1, 1, 1)); s.both([(x - 0.020, -0.010), (x - 0.022, -0.030), (x + 0.000, -0.015)], [(0, 1, 2)], z + 0.004, (1, 1, 1)); room = w - a - 0.085; cx = -w / 2 + a + 0.045 + room / 2
    _write(s, text, font, (room, 0.044), (cx, 0.028), z + 0.002, (0.02, 0.02, 0.05)); bar = _round(room * 0.72, 0.016, 0.0075, 3); s.both([(cx - room * 0.14 + p, -0.032 + q) for p, q in bar], [tuple(range(len(bar)))], z + 0.002, _mix(paint, (0, 0, 0), 0.35))


def _parcel(s, paint, accent, text, font):
    w, d = SIZES['parcels']; h = 0.15; tape = _mix(accent, (1, 1, 1), 0.55); s.slab(_round(w, d, 0.006, 1), 0.0, h, paint, _mix(paint, (0, 0, 0), 0.12)); s.body = len(s.f); e = 0.0015; a = 0.022
    s.put([(-w / 2 - e, -a, h + e), (w / 2 + e, -a, h + e), (w / 2 + e, a, h + e), (-w / 2 - e, a, h + e)], [(0, 1, 2, 3)], tape)
    for i in (-1, 1): s.put([(i * (w / 2 + e), -a, h + e), (i * (w / 2 + e), a, h + e), (i * (w / 2 + e), a, h * 0.6), (i * (w / 2 + e), -a, h * 0.6)], [(0, 1, 2, 3)[::-i]], tape)
    s.put([(0.02, -d / 2 - e, 0.04), (0.09, -d / 2 - e, 0.04), (0.09, -d / 2 - e, 0.09), (0.02, -d / 2 - e, 0.09)], [(0, 1, 2, 3)], (0.95, 0.93, 0.88)); s.v = [(x, y, z - h / 2) for x, y, z in s.v]


def _own(o):
    """a thing of the scene as one mesh, its materials kept, its middle at 0; the thing itself is out of the picture from here on"""
    import bpy
    from mathutils import Matrix, Vector
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); parts = [q for q in [o, *o.children_recursive] if q.type in ('MESH', 'CURVE', 'FONT', 'SURFACE', 'META')]
    if not parts: sys.exit('previz kit: pour_in(): %s has nothing to see on it' % o.name)
    new = []
    for q in parts: me = bpy.data.meshes.new_from_object(q.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); me.transform(q.matrix_world); c = bpy.data.objects.new('poured', me); bpy.context.scene.collection.objects.link(c); new.append(c)
    for q in [o, *o.children_recursive]: q.hide_render = q.hide_viewport = True
    if len(new) > 1:
        with bpy.context.temp_override(active_object=new[0], object=new[0], selected_objects=new, selected_editable_objects=new): bpy.ops.object.join()
    me = new[0].data; bpy.data.objects.remove(new[0]); vs = [v.co for v in me.vertices]; lo, hi = (Vector(f(v[i] for v in vs) for i in range(3)) for f in (min, max)); me.transform(Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, (lo.z + hi.z) / 2)))); return me, *(hi - lo)


DRAW = {'letters': _letter, 'chat': _chat, 'notes': _note, 'parcels': _parcel}


# ---------------------------------------------------------------- in the scene
def _reset(): THERE.clear()


class Poured:
    """what pour_in() gives back: lands, the seconds at which they land, sorted; objects, one for each; lost, how many found no room"""
    def __init__(self, lands, objects, lost): self.lands, self.objects, self.lost = lands, objects, lost


def _ball(name, t):
    """(the middle of a face, how far round it, how high its chin is) at t"""
    from mathutils import Vector
    from . import body
    from .core import F
    from .figures import FIGS, _body, _rig
    if FIGS[name].get('kind') == 'own':
        from .clips import points
        q = points(name, t); return tuple((q['top'] + q['chin']) / 2), 0.6 * (q['top'] - q['chin']).length, q['chin'].z
    arm = FIGS[name]['arm']; P = _body(arm); x, _, lo, hi = sys.modules['kit.talk'].head_box(P); e = _rig(arm, F(t)); M = e.matrix_world @ e.pose.bones['head'].matrix @ arm.data.bones['head'].matrix_local.inverted(); y, m, wide = body.bones(P)['head'][0][1], (x[0] + x[1]) / 2, x[1] - x[0]
    return tuple(M @ Vector((m, y, min((hi + lo) / 2, lo + 0.5 * wide)))), BESIDE * min(wide, hi - lo) * arm.scale[0], (M @ Vector((m, y, lo))).z


def _line(s_):
    """(the line's colour, how wide it is for a metre away) in a finished shot whose style draws one, else (None, 0)"""
    from .beauty import Refused, film_style
    from .cameras import hfov, vfov
    from .cast import beauty
    from .core import S
    try: line = film_style(S.film_dir)['materials']['outline'] if beauty() else dict(on=False)
    except (Refused, KeyError): return None, 0.0
    return (tuple(line['color']), line['width_px'] / 1080 * 2 * math.tan(math.radians(min(hfov(s_['diag']), vfov(s_['diag'])) / 2))) if line['on'] else (None, 0.0)


def _under(objects):
    """two functions, as these objects (None: all) stand now: (x, y, from what height): how high the first of them under it is, or 0; (a point, r): whether one is so near it"""
    import bpy
    from mathutils import Vector
    from .core import S
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in objects if objects is not None else S.sc.objects:
        if o.type != 'MESH' or o.hide_render or any(o.get(k) for k in ('hh_poured', 'hh_bubble', 'hh_ink', 'hh_backdrop')): continue
        e = o.evaluated_get(dg); M = e.matrix_world.copy(); c = [M @ Vector(q) for q in e.bound_box]; N = M.inverted_safe(); out.append((e, M, N, N.to_3x3() @ Vector((0, 0, -1)), *(f(q[i] for q in c) for i in (0, 1) for f in (min, max))))
    def under(x, y, top):
        z = 0.0
        for e, M, N, down, x0, x1, y0, y1 in out:
            if x0 <= x <= x1 and y0 <= y <= y1 and len(e.data.polygons):
                hit = e.ray_cast(N @ Vector((x, y, top)), down)
                if hit[0]: z = max(z, (M @ hit[1]).z)
        return z
    def touches(p, r):
        for e, M, N, _, x0, x1, y0, y1 in out:
            if x0 - r <= p[0] <= x1 + r and y0 - r <= p[1] <= y1 + r and len(e.data.polygons) and e.closest_point_on_mesh(N @ Vector(p), distance=r / max(1e-6, M.median_scale))[0]: return True
        return False
    return under, touches


def _sight(view, frame, without):
    """readable()'s cells of a picture on a frame; without: the objects that the shot leaves out"""
    import bpy
    from mathutils import Vector
    from .core import S
    from .figures import fig_objects
    S.sc.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); who = {o.name for o in fig_objects()} | {o.name for o in S.sc.objects if o.get('character')}; pos, ahead, right, up, tx, ty = (Vector(q) if isinstance(q, tuple) else q for q in view); rows = round(CELLS * ty / tx)
    def first(x, y):
        way = (ahead + right * tx * x + up * ty * y).normalized(); at = pos
        for _ in range(12):
            hit, p, _, _, o, _ = S.sc.ray_cast(dg, at, way)
            if not hit: return math.inf
            if o.name in who: return 0.0
            if o.name not in without and not o.hide_render and not o.get('hh_poured'): return (p - pos).dot(ahead)          # (what the shot leaves out is no hindrance, though the ray meets it)
            at = p + way * 1e-3
        return math.inf
    return [[first(2 * (i + 0.5) / CELLS - 1, 1 - 2 * (j + 0.5) / rows) for i in range(CELLS)] for j in range(rows)]


def _key(o, one, size, flat, stay, fps, right, front):
    """the keys of one that plan() found a way for"""
    from mathutils import Matrix, Quaternion, Vector
    from .core import set_interp
    path, end, gone, way, at, (x, y, n), turn = (one[k] for k in ('path', 'end', 'gone', 'way', 'at', 'axes', 'turn')); first = min(path); down = stay == 'down'; hidden = lambda f, off: (setattr(o, 'hide_render', off), o.keyframe_insert('hide_render', frame=f))
    rest = Matrix((x, y, n) if flat or down else (x, tuple(-v for v in n), y)).transposed().to_quaternion(); calm = 1.0 if down and flat else 0.25; tilt = Vector((-math.sin(turn[3]), math.cos(turn[3]), 0)) if way == 'top' else Vector(front) * (1 if way == 'left' else -1); was = None; o.rotation_mode = 'QUATERNION'
    def big(f, k): o.scale = (max(1e-3, size * k),) * 3; o.keyframe_insert('scale', frame=f)
    for f in sorted(path):
        if (end - f) % 2 and f != first: continue
        p, wobble, spin = path[f]; q = Quaternion(tilt, wobble * calm) @ Quaternion((0, 0, 1), spin * calm if down else 0.0) @ rest; q = -q if was and was.dot(q) < 0 else q; was = q; o.location, o.rotation_quaternion = p, q; o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_quaternion', frame=f)
    if not down:                                             # (it breathes a little as it hangs there)
        for f in range(end + 8, gone + 1, 8): k = (f - end) / fps; o.location = Vector(at) + Vector((0, 0, 0.012 * math.sin(2.1 * k))) + Vector(right) * 0.006 * math.sin(1.4 * k); o.keyframe_insert('location', frame=f)
    if not down or way == 'start':
        for j, k in enumerate(SPRING): big(first + 2 * j, k)
    if stay == 'gone' and gone - 5 > first + 2 * len(SPRING):
        for f, k in ((gone - 5, 1.0), (gone - 3, 1.1), (gone, 1e-3)): big(f, k)
    set_interp(o, 'LINEAR'); hidden(0, True); hidden(first, False)
    for f in one['hidden']:                                  # (a later shot in which it can't be read)
        if f - 1 not in one['hidden']: hidden(f, True)
        if f + 1 not in one['hidden'] and f < gone: hidden(f + 1, False)
    if stay == 'gone': hidden(gone, True)
    o.visible_shadow = False; o.keyframe_insert('visible_shadow', frame=0)          # (only what lies throws a shadow: those in the air would make the floor look dirty)
    if down: o.visible_shadow = True; o.keyframe_insert('visible_shadow', frame=end)
    for k in ('hide_render', 'visible_shadow'): set_interp(o, 'CONSTANT', k)


def watched(names):
    """what the scene shows on a frame, each worked out once: (the shot that is on, its view (seen()'s), {name: its head (_ball()'s)})"""
    from .cameras import SHOTS, cam_state, hfov, vfov
    from .core import F, sec
    views, heads = {}, {}
    on = lambda f: next((s for s in SHOTS if F(s['t0']) <= f < F(s['t1'])), SHOTS[-1])
    def view(f):
        if f not in views: pos, yaw, pitch, _, diag = cam_state(on(f), sec(f)); y, p = math.radians(yaw), math.radians(pitch); ahead = math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p); right = math.sin(y), -math.cos(y), 0.0; views[f] = tuple(pos), ahead, right, cross(right, ahead), *(math.tan(math.radians(q(diag) / 2)) for q in (hfov, vfov))
        return views[f]
    def head(f):                                             # (every third frame: they are no faster)
        f = max(1, f - f % 3)
        if f not in heads: heads[f] = {n: _ball(n, sec(f)) for n in names}
        return heads[f]
    return on, view, head


def pour_in(what=None, many=40, t0=0.5, t1=3.0, who=None, ways=('top', 'left', 'right'), start=None, stay='down', hold=0.8, grow=0.5, texts=None, colours=None, font=None, size=1.0, faces=None, ground=None, seed=1):
    """things pour in on the figures of the scene (the module's doc)"""
    import bpy
    from .cameras import SHOTS
    from .core import F, S, sec
    from .figures import FIGS, clear_probes
    from .picture import rgb
    from .places import here, left_out
    def no(why): sys.exit('previz kit: pour_in(): %s' % why)
    kinds = [k or 'letters' for k in (what if isinstance(what, (list, tuple)) else [what])]; everybody = [n for n in FIGS if FIGS[n].get('arm') is not None]; ways = (ways,) if isinstance(ways, str) else tuple(ways)
    names = everybody if who is None else [getattr(a, 'name', None) or str(a).strip().upper().replace(' ', '_') for f in (who if isinstance(who, list) else [who]) for a in [f[0] if isinstance(f, tuple) else f]]; lost = [n for n in names if n not in everybody]
    if lost or not names: no('no figure %s here (%s)' % (', '.join(lost), ', '.join(everybody) or 'none yet'))
    if not kinds or any(isinstance(k, str) and k not in KINDS for k in kinds): no('what is %s, or a thing of the scene (got %r)' % (', '.join(KINDS), what))
    if isinstance(many, bool) or not isinstance(many, int) or not 1 <= many <= 400: no('many is a number from 1 to 400 (got %r)' % (many,))
    if not 0 <= t0 < t1 <= S.dur + 1e-6: no('t0 to t1 is no time of the scene, 0 to %.2f (got %s to %s)' % (S.dur, t0, t1))
    if not ways or any(w not in FLIES for w in ways): no('ways are any of %s (got %r)' % (', '.join(FLIES), ways))
    if 'start' in ways and start is None: no('a way from \'start\' needs start=, a point or an object')
    if stay not in STAYS: no('stay is %s (got %r)' % (', '.join(STAYS), stay))
    if not (grow > 0 and size > 0): no('grow and size are more than 0 (got %r and %r)' % (grow, size))
    if not hold > 0: no('hold is more than 0 (got %r)' % (hold,))
    try: [rgb(c) for c in colours or ()]
    except ValueError as e: no(e)
    if not SHOTS: no('say it after the shots: it goes round the faces as each of them sees them')
    sights, away = {}, {}; end = F(S.dur); S.sc.frame_set(F(t1)); bpy.context.view_layer.update(); source = tuple(start.matrix_world.translation) if hasattr(start, 'matrix_world') else start and tuple(start); under, touches = _under(ground if stay == 'down' else None)
    if ground is not None and stay == 'down': touches = _under(None)[1]
    on, view, head = watched(everybody)
    def sight(f):                                            # (each half second, and anew after a cut: bodies hardly go further meanwhile)
        s = F(on(f)['t0']); f = max(1, s, s + (f - s) // 12 * 12)
        if f not in sights:
            i = SHOTS.index(on(f)); R = here()
            if i not in away: away[i] = {n for piece in (left_out([i])[SHOTS[i]['id']][0] if R is not None else ()) for n in R.parts(piece)}
            sights[f] = _sight(view(f), f, away[i])
        return sights[f]
    look = (lambda f: [((x, y, z), r) for x, y, z, r in faces]) if faces is not None else lambda f: [b[:2] for b in head(f).values()]; middle = lambda f: tuple(sum(head(f)[n][0][i] for n in names) / len(names) for i in range(3)); far = lambda f: seen(view(f), middle(f))[2]
    lands = [F(t) for t in times(many, t0, t1, grow, seed)]; half = lands[many // 2]; ink, wide = _line(on(half)); wide *= far(half) / size; made = {}
    def shape(i):
        k, j = kinds[i % len(kinds)], i // len(kinds)
        if not isinstance(k, str):
            if k.name not in made: made[k.name] = (*_own(k), False)
            return made[k.name]
        pick = lambda v: v[j % len(v)]; w = pick(texts or TEXTS[k]) if k in TEXTS else ''; c = pick(colours or PAINTS[k]); a = pick(ACCENTS); key = k, w, c, a if k != 'chat' else ''
        if key not in made: s = _Shape(); DRAW[k](s, *(tuple(float(v) for v in rgb(q)) for q in (c, a)), w, font); made[key] = (s.mesh('poured-%s' % k, ink, wide), *(max(v[q] for v in s.v) - min(v[q] for v in s.v) for q in range(3)), k != 'parcels')
        return made[key]
    all_ = [shape(i) for i in range(many)]; sizes = [tuple(v * size for v in ((w, d, h) if flat or stay == 'down' else (w, h, d))) for _, w, d, h, flat in all_]
    got, there = plan(sizes, lands, view, look, far, lambda f: min(head(f)[n][2] for n in names), under, getattr(S.room, 'bounds', None), ways, source, stay, hold, S.fps, end, seed, sight, touches, lambda f: SHOTS.index(on(f)), F(t0), THERE[-1] if THERE else ((), ())); THERE.append(there); ones = [q for q in got if isinstance(q, dict)]; why = [q for q in got if not isinstance(q, dict)]; tag = 'poured-%d' % (1 + len(record())); objects = []
    for q in ones:
        me, *_, flat = all_[q['i']]; o = bpy.data.objects.new('%s-%d' % (tag, q['i'] + 1), me); S.sc.collection.objects.link(o); o['hh_poured'] = True; o.scale = (size,) * 3; _key(o, q, size, flat, stay, S.fps, view(q['end'])[2], view(q['end'])[1]); objects.append(o)
    clear_probes(); done = [round(sec(q['end']), 3) for q in ones]; words = ', '.join(dict.fromkeys(k if isinstance(k, str) else k.name for k in kinds)); S.sc[KEY] = json.dumps(record() + [dict(what=words, who=names, stay=stay, lands=done)]); left = len(why); out = sum(bool(q['hidden']) for q in ones)
    print('previz kit: pour_in: %d of %d (%s)%s%s%s' % (len(ones), many, words, ', from %.2f to %.2f s' % (done[0], done[-1]) if done else '', '; %d left out: %s. Fewer (many=), smaller (size=) or a wider shot' % (left, '; '.join('%s (%d)' % (k, why.count(k)) for k in sorted(set(why), key=lambda k: -why.count(k)))) if left else '', '; %d hidden in a later shot, where they could not be read' % out if out else '')); return Poured(done, objects, left)


def record():
    """the take JSON's `poured`: each pouring, and when each one of it lands"""
    from .core import S
    return json.loads(S.sc.get(KEY) or '[]')
