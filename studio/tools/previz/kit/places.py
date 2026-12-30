"""A place: a real 3D set that a scene plays in, in any film (#235). It is a folder, $FILM/places/<name>/, with a set.py made of the blocks
of tools/blender/realset.py, which says how to write one, and what tools/blender/build_place.py built from it. The scene script asks for it by
name, before its figures sit down in it, and gets the built file, never running set.py itself:

    R = room('living-room', time='evening', sofa='#2f7f86')      with these changes (its set.py's switches())
    sit(fig, 0, R.seat('sofa-2')); stand(fig, 0, *R.mark('middle')); R.top('low')      its seats, marks and tops, by name
    shot('1', 0, 2.4, **R.view('wide'))                          its camera places: from, at, lens
    R.picture('poster', 'locations/poster.png')                  a picture of the film's on a wall, a lid, a book (R.prints lists them)
    R.fade('poster', 3.2)                                        and from 3.2 s on it fades to its bare paper; the frame stays
    R.obj('floor-lamp').location.x -= 0.4                         a piece moved whole, with its light; its seats and marks stay

Previz and finished shot load the same file, so a mark or a seat is in both where it is in one. The previz shows it grey, with its lamps; the
beauty run shows it in its colours, lit by its own lamps, which light nobody: a character's light is the film's look, a little of the
room's colour in it, or a face would change with every step. The characters throw their shadows in the room.

A camera may stand where a wall or a lamp is: open_up() takes each piece that hides a face from the lens, or stands right before it, out of that
shot alone, as a film set's wall is rolled away. A piece that somebody hides behind on purpose stays: whoever stands at one of the
place's hiding marks (R.hides), or R.keep('sofa', '3'). R.hide('plant-1', '3') takes one out by hand. In a shot of one or two faces the room is a little darker (QUIET), so the
faces are what the eye goes to; R.light(0.6, '3') says how much in a shot of your own. Plain Python but for what touches the scene: tools/previz/test_places.py."""
import hashlib, json, math, os, re, sys

QUIET = {1: 0.72, 2: 0.86}      # the room's light in a shot of one and of two, as a share of what it is
BEFORE = 0.35                   # a piece nearer the lens than this share of the way to the face stands in the picture, not in the room
CLOSE = 0.6                     # m: and one nearer than this
HIDING = 0.7                    # m: who is at most this far from a piece, on its hiding mark's side, hides there
GRID = (5, 9)                   # the rays that look for what stands right before the lens, across and up
LEFT_OUT = re.compile(r'\..*|.*~|#.*#|.*\.pyc|Icon\r?')      # what editors and the Mac leave beside a set.py
NAME = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*')
BLOCKS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'blender')
PAPER, SOFT_EDGE = '#fbf1dc', 0.22     # fade(): what is under a picture, and how soft the edge of a patch is
KINDS = {'floor': 'floor', 'ceiling': 'ceiling'}


def folder(name):
    """the folder of the film's place of that name, or None"""
    from .core import S
    if not NAME.fullmatch(str(name)): return None
    d = os.path.join(S.film_dir, 'places', name); return d if os.path.isfile(os.path.join(d, 'set.py')) else None


def known():
    """the film's places, in words"""
    from .core import S
    d = os.path.join(S.film_dir, 'places'); names = sorted(n for n in (os.listdir(d) if os.path.isdir(d) else []) if folder(n))
    return 'it has ' + ', '.join(names) if names else 'it has none'


class Place(dict):
    """what room('<place>') returns: a room's words (seat, top), and more; the names are the set's own"""
    def __init__(self, name, SET, files):
        dict.__init__(self); self.place = True; self.name = name; self.plan = {}; self.files = files; w, d, h = SET['size']; self.H, self.ceil_t = h, 0.1
        self.bounds = ((-w / 2, -d / 2, -0.1), (w / 2, d / 2, h + 0.1)); self.seats, self.tops, self.marks, self.hides, self.views, self.prints, self.switches, self.pieces = (dict(SET[k]) for k in ('seats', 'tops', 'marks', 'hides', 'views', 'prints', 'switches', 'pieces')); self.whole = {}
        self.air = SET['air']; self.made_of = SET.get('sources', {}).get('place', {}).get('set.py'); self.by_hand = []; self.given = {}; self.out = {}; self.levels = {}

    def _named(self, what, name):
        d = getattr(self, what)
        if name not in d: raise KeyError('%s has no %s %r (%s)' % (self.name, what[:-1], name, ', '.join(d) or 'none'))
        return d[name]
    def seat(self, name, up=0.0):
        """(x, y, seat top, facing), for sit()"""
        x, y, z, facing = self._named('seats', name); return (x, y, z + up, facing)
    def top(self, name): return self._named('tops', name)
    def mark(self, name):
        """((x, y, 0), facing), for stand(fig, t, *R.mark('middle'))"""
        x, y, facing = self._named('marks', name); return (x, y, 0.0), facing
    def view(self, name):
        """a camera place, for shot(id, t0, t1, **R.view('wide'))"""
        pos, pt, diag = self._named('views', name); return dict(pos=tuple(pos), pt=tuple(pt), diag=diag)
    def obj(self, name):
        """the piece, to move or turn it whole: an empty that holds all its parts, its lamps and its prints. (Its seats and marks stay where
        set.py put them.)"""
        import bpy
        self._named('pieces', name); return bpy.data.objects[self.whole[name]]
    def parts(self, piece):
        """the names of what is seen of a piece: its meshes, and the prints on it that have a picture"""
        return list(self.pieces.get(piece, ())) + [p['object'] for n, p in self.prints.items() if p.get('piece', 'rest') == piece and n in self.given]
    def hide(self, piece, *shots): self._named('pieces', piece); self.by_hand += [(piece, str(s), True) for s in shots]
    def keep(self, piece, *shots): self._named('pieces', piece); self.by_hand += [(piece, str(s), False) for s in shots]
    def light(self, share, *shots):
        """the room's own light in these shots, as a share of what it is (0.2 to 1.5): lower, the characters stand out more. Left out, QUIET"""
        if not 0.2 <= share <= 1.5: raise ValueError('light(): 0.2 to 1.5 (got %r)' % (share,))
        self.levels.update({str(s): float(share) for s in shots})
    def _file(self, file):
        """a file of the film's, whole path; an error for one that is not there or not the film's"""
        from .core import S
        path = os.path.realpath(os.path.join(S.film_dir, file))
        if not path.startswith(os.path.realpath(S.film_dir) + os.sep) or not os.path.isfile(path): raise ValueError('no picture %s in the film folder' % file)
        return path
    def picture(self, name, file):
        """a picture of the film's (a path in its folder) on the place's print `name`, the whole surface filled, cut where it is too wide or too high"""
        import bpy
        from .core import S
        p = self._named('prints', name); path = self._file(file)
        o = bpy.data.objects[p['object']]; im = bpy.data.images.load(path, check_existing=True); a, b = im.size[0] / im.size[1], p['size'][0] / p['size'][1]; u, v = min(1, b / a), min(1, a / b)
        for i, (x, y) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): o.data.uv_layers[0].data[i].uv = (0.5 + (x - 0.5) * u, 0.5 + (y - 0.5) * v)
        m = bpy.data.materials.new('print ' + name); m.use_nodes = True; nt = m.node_tree; t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; q = nt.nodes['Principled BSDF']; q.inputs['Roughness'].default_value = 0.75
        nt.links.new(t.outputs['Color'], q.inputs['Base Color']); o.data.materials.clear(); o.data.materials.append(m); o.hide_render = o.hide_viewport = False; self.files.append(path); self.given[name] = file

    def fade(self, name, t, to='paper', over=0.5):
        """from t on what is on the print `name` turns into something else, in patches, as a photo that bleaches: 'paper', bare and warm (PAPER), a colour,
        'picture', the one picture() gave it, or another picture's path (of the same shape). One that turns into its picture first has none till then"""
        import bpy
        from .core import F, S, set_interp
        from .picture import rgb
        p = self._named('prints', name); o = bpy.data.objects[p['object']]
        if name not in self.given: raise ValueError('fade(): print %r has no picture yet: R.picture(%r, <file>) first' % (name, name))
        if not 0 <= t < S.dur: raise ValueError('fade(): t is a second of the scene, 0 to %.2f (got %r)' % (S.dur, t))
        m = o.data.materials[0]; nt = m.node_tree; new, link = nt.nodes.new, nt.links.new; paper = nt.nodes['Principled BSDF']; paper.inputs['Specular IOR Level'].default_value = 0.0; base = paper.inputs['Base Color']; tex = next(n for n in nt.nodes if n.type == 'TEX_IMAGE'); was = base.links[0].from_socket
        bare = tuple(float(c) for c in rgb(PAPER)); other = '.' in to; goal = None if to == 'picture' or other else bare if to == 'paper' else tuple(float(c) for c in rgb(to))
        if to == 'picture' and was.node == tex: first = new('ShaderNodeRGB'); first.outputs[0].default_value = (*bare, 1); was = first.outputs[0]
        gone, patch, sub_, mul, mix = new('ShaderNodeValue'), new('ShaderNodeTexNoise'), new('ShaderNodeMath'), new('ShaderNodeMath'), new('ShaderNodeMix')
        patch.inputs['Scale'].default_value = 2.6; patch.inputs['Detail'].default_value = 3.0; link(new('ShaderNodeTexCoord').outputs['UV'], patch.inputs['Vector']); sub_.operation = 'SUBTRACT'; mul.operation = 'MULTIPLY'; mul.use_clamp = True; mul.inputs[1].default_value = 1 / SOFT_EDGE
        link(gone.outputs[0], sub_.inputs[0]); link(patch.outputs[0], sub_.inputs[1]); link(sub_.outputs[0], mul.inputs[0]); mix.data_type = 'RGBA'; link(mul.outputs[0], mix.inputs['Factor']); a, b = (s for s in mix.inputs if s.type == 'RGBA'); link(was, a)
        if other: t_ = new('ShaderNodeTexImage'); t_.image = bpy.data.images.load(self._file(to), check_existing=True); self.files.append(self._file(to)); link(t_.outputs['Color'], b)
        elif goal is None: link(tex.outputs['Color'], b)
        else: b.default_value = (*goal, 1)
        link(next(s for s in mix.outputs if s.type == 'RGBA'), base)
        for f, v in ((F(t), 0.0), (max(F(t) + 1, F(t + over)), 1 + SOFT_EDGE)): gone.outputs[0].default_value = v; gone.outputs[0].keyframe_insert('default_value', frame=f)
        set_interp(nt, 'LINEAR')


def soft(film):
    """whether the film's style has round edges (a style of blocks has not)"""
    from .cast import _model
    styles = _model().styles
    try: return styles.load(None, film=film)['materials']['texture_filter'] != 'Closest'
    except styles.StyleError: return True


def built(folder_, name, changes, soft_):
    """the built file of a place with these changes (tools/blender/build_place.py writes it, its record beside it as .json)"""
    word = json.dumps(changes, sort_keys=True) + ('' if soft_ else ' blocks')
    return os.path.join(folder_, 'built', name + ('' if word == '{}' else '-' + hashlib.sha1(word.encode()).hexdigest()[:8]) + '.blend')


def sha(path):
    with open(path, 'rb') as fh: return hashlib.sha1(fh.read()).hexdigest()


def sources(folder_):
    """what a built place was made from, each file's hash: {place: every file of its folder but what was built, blocks: this repo's}"""
    mine = {}
    for d, ds, fs in os.walk(folder_):
        ds[:] = sorted(x for x in ds if not (d == folder_ and x == 'built') and x != '__pycache__' and not x.startswith('.'))
        mine.update({os.path.relpath(p, folder_): sha(p) for f in sorted(fs) for p in [os.path.join(d, f)] if not LEFT_OUT.fullmatch(f) and os.path.isfile(p)})      # (a link that leads nowhere is no file)
    return dict(place=mine, blocks={f: sha(os.path.join(BLOCKS, f)) for f in ('realset.py', 'place.py')})


def record(path, changes=None):
    """(a built place's record, what is wrong with it in words): the file whole, the very one that was built with it and with these changes, or (None, why)"""
    try:
        with open(path[:-6] + '.json', encoding='utf-8') as fh: made = json.load(fh)
        if not all(k in made for k in ('blend', 'sources', 'pieces', 'lamps')) or 'place' not in made['sources']: return None, 'was built by an older build_place.py'
        if changes is not None and made.get('changes') != json.loads(json.dumps(changes)): return None, 'has a built file with other changes under this name'
        return (made, None) if made['blend'] == sha(path) else (None, 'has a built file that is not the one its record was written with, or is cut off')
    except (OSError, ValueError, TypeError): return None, 'has a built file that can\'t be read'


def build(name, changes):
    """room('<place>'): the built place put in the scene, grey in a previz. Its set.py is never run here (build_place.py says why)"""
    import bpy
    from .core import S, grey, world
    from .cast import beauty
    from .rooms import ROOMS
    from .style import glows
    if getattr(S.room, 'place', None): raise ValueError('the scene plays in %s already: one place a scene' % S.room.name)
    d = folder(name); path = built(d, name, changes, soft(S.film_dir)); how = 'build it first, not through blender_run.py: <blender> -b --factory-startup --python-exit-code 1 -P tools/blender/build_place.py -- --film %s --place %s%s' % (S.film_dir, name, " --changes '%s'" % json.dumps(changes) if changes else '')
    if not os.path.isfile(path) or not os.path.isfile(path[:-6] + '.json'): sys.exit('previz kit: room(): %s is not built%s: %s' % (name, ' with these changes' if changes else '', how))
    made, wrong = record(path, changes); now = sources(d)
    if wrong: sys.exit('previz kit: room(): %s %s: %s' % (name, wrong, how))
    other = sorted(f for f in {*made['sources']['place'], *now['place']} if made['sources']['place'].get(f) != now['place'].get(f))
    if other: sys.exit('previz kit: room(): %s changed since it was built (%s): %s' % (name, ', '.join(other), how))
    if made['sources']['blocks'] != now['blocks']: print('previz kit: NOTE %s was built with older blocks (tools/blender/realset.py); to take the new ones, %s' % (name, how))
    from mathutils import Matrix, Vector
    was = _everything()
    with bpy.data.libraries.load(path, link=False) as (src, dst): names = list(src.objects); dst.objects = list(names)
    if any(x.library for k in dir(bpy.data) for c in [getattr(bpy.data, k)] if isinstance(c, bpy.types.bpy_prop_collection) for x in c if x.as_pointer() not in was and isinstance(x, bpy.types.ID)):
        sys.exit('previz kit: room(): %s has a built file that links to another file, and a place needs none: %s' % (name, how))
    _only_shapes(was)
    now_ = {n: o for n, o in zip(names, dst.objects) if o is not None}; mine = list(now_.values())
    for o in mine: S.sc.collection.objects.link(o)
    made['pieces'] = {k: [now_[n].name for n in v if n in now_] for k, v in made['pieces'].items()}
    for p in made['prints'].values(): p['object'] = now_[p['object']].name
    for o in mine: o.hide_viewport = o.hide_render = bool(o.get('hh_print'))          # (a print is seen once it has its picture)
    made['lamps'] = {k: [now_[n].name for n in v if n in now_] for k, v in made['lamps'].items()}; R = Place(name, made, [os.path.join(d, f) for f in now['place']] + [path, path[:-6] + '.json'])
    bpy.context.view_layer.update()                              # (where the parts are, before a middle is taken)
    for piece, own in made['pieces'].items():                    # one handle for each piece, on the floor in its middle
        ps = [bpy.data.objects[n] for n in own + made['lamps'].get(piece, []) + [p['object'] for p in made['prints'].values() if p.get('piece', 'rest') == piece]]; c = [o.matrix_world @ Vector(q) for n in own for o in [bpy.data.objects[n]] for q in o.bound_box]
        e = bpy.data.objects.new('place-' + piece, None); e.empty_display_size = 0.1; e['hh_place'] = name; S.sc.collection.objects.link(e); e.location = [(min(q[i] for q in c) + max(q[i] for q in c)) / 2 for i in (0, 1)] + [0.0]; R.whole[piece] = e.name
        for o in ps: o.parent = e; o.matrix_parent_inverse = Matrix.Translation(e.location).inverted()
    if not beauty():
        for o in [o for o in mine if o.type == 'LIGHT' and o.data.type == 'POINT' and not o.data.use_shadow]: mine.remove(o); bpy.data.objects.remove(o)      # (the small lamps' own shine: a colour, and slow)
        for o in mine:
            for s in o.material_slots if o.type == 'MESH' and o.get('piece') else ():
                if not glows(s.material): s.material = grey(KINDS.get(o['piece'], 'wall' if o['piece'].startswith('wall-') else 'furniture'))
        world((1, 1, 1), 0.35)
    ROOMS[name] = R; S.room = R
    print('previz kit: place %s: %d pieces, %d lamps; %s' % (name, len(R.pieces), sum(o.type == 'LIGHT' for o in mine), ', '.join('%s=%r' % (k, v['now']) for k, v in R.switches.items()) or 'nothing to change')); return R


def _everything():
    """every datablock there is now, by its address"""
    import bpy
    return {x.as_pointer() for k in dir(bpy.data) for c in [getattr(bpy.data, k)] if isinstance(c, bpy.types.bpy_prop_collection) for x in c}


def _only_shapes(was):
    """of what a built file brought in: no drivers, no keys and no texts. A place needs none, and a driver or a text can hold code, which would
    stay in the scene and in every .blend saved from it"""
    import bpy
    for k in dir(bpy.data):
        c = getattr(bpy.data, k)
        if not isinstance(c, bpy.types.bpy_prop_collection): continue
        for x in [x for x in c if x.as_pointer() not in was]:
            for y in (x, getattr(x, 'node_tree', None), getattr(x, 'shape_keys', None)):
                if y is not None and getattr(y, 'animation_data', None): y.animation_data_clear()
            if k == 'texts': bpy.data.texts.remove(x)


def here():
    """the scene's place, or None"""
    from .core import S
    return S.room if getattr(S.room, 'place', None) else None


# ---------------------------------------------------------------- what stands in the way
def in_the_way(trees, lens, faces, frame):
    """the pieces to take out of a shot: trees {piece: a function (from, way, how far) -> the distance to its first surface, or None}; lens, a
    point; faces, [the points of a face]; frame, the ways the picture's rays go. A piece between the lens and a face's middle, or most of its points; or one right before the lens"""
    out = set(); sub = lambda a, b: tuple(x - y for x, y in zip(a, b)); size = lambda a: math.sqrt(sum(x * x for x in a)); near = min((size(sub(f[0], lens)) for f in faces), default=0.0)
    for piece, hit in trees.items():
        for f in faces:
            seen = []
            for p in f: d = sub(p, lens); n = size(d); seen.append(hit(lens, tuple(x / n for x in d), n - 0.02) is not None)
            if seen[0] or 2 * sum(seen) > len(seen): out.add(piece)
        if piece not in out and near and any(hit(lens, w, max(CLOSE, BEFORE * near)) is not None for w in frame): out.add(piece)
    return out


def hides(mark, box, at):
    """whether somebody at `at` hides behind a piece, box its (left, right, front, back) on the floor: near it, on the side its hiding mark is"""
    c = (box[0] + box[1]) / 2, (box[2] + box[3]) / 2; m = mark[0] - c[0], mark[1] - c[1]; k = 0 if abs(m[0]) / (box[1] - box[0]) > abs(m[1]) / (box[3] - box[2]) else 1; edge = box[2 * k + (m[k] > 0)]
    past = (at[k] - edge) * (1 if m[k] > 0 else -1); return -0.1 < past < HIDING and box[2 - 2 * k] - 0.2 < at[1 - k] < box[3 - 2 * k] + 0.2


def _round(name, t):
    """a figure as in_the_way()'s hit function: its head and its chest, two balls"""
    from .figures import FIGS, _body, head_world, _fig
    from .talk import head_box
    h = head_world(name, t); arm = _fig(name)[0]; r = 0.2 * FIGS[name].get('height', 1.7)
    if FIGS[name].get('kind') != 'own': x, _, lo, hi = head_box(_body(arm)); r = max(hi - lo, x[1] - x[0]) / 2 * arm.scale[0]
    balls = [(tuple(h), r), ((h.x, h.y, h.z - 1.6 * r), 0.8 * r)]
    def hit(a, w, far):
        for c, q in balls:
            d = [y - x for x, y in zip(a, c)]; b = sum(x * y for x, y in zip(d, w)); k = b * b - sum(x * x for x in d) + q * q
            if k >= 0 and b + math.sqrt(k) > 0 and b - math.sqrt(k) < far: return max(0.0, b - math.sqrt(k))
        return None
    return hit


def left_out(shots):
    """{a shot's id: (the pieces of the scene's place that are out of its picture, the ways its rays go)}, for these shots (their numbers): in_the_way() over each one's time, and what the script says"""
    R = here()
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from .cameras import SHOTS, cam_state, hfov, vfov
    from .figures import FIGS, head_world
    bpy.context.view_layer.update(); trees = {}                  # (a script may have moved a piece)
    for piece in dict.fromkeys([*R.pieces, *(p.get('piece', 'rest') for n, p in R.prints.items() if n in R.given)]):
        names = R.parts(piece)
        if piece == 'floor': continue
        ts = [BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [p.vertices for p in o.data.polygons]) for o in (bpy.data.objects[n] for n in names)]
        trees[piece] = lambda a, w, far, ts=ts: next((d for t in ts for d in [t.ray_cast(Vector(a), Vector(w), far)[3]] if d is not None), None) if far > 0 else None
    corners = lambda p: [bpy.data.objects[n].matrix_world @ Vector(c) for n in R.pieces[p] for c in bpy.data.objects[n].bound_box]
    boxes = {p: [f(c[i] for c in corners(p)) for i in (0, 1) for f in (min, max)] for p in set(R.hides.values())}; gone_ = {}
    for i in shots:
        s = SHOTS[i]; out = set()
        for t in [s['t0'] + (s['t1'] - s['t0']) * q for q in (0.02, 0.35, 0.65, 0.98)]:
            pos, yaw, pitch, _, diag = cam_state(s, t); y, p = math.radians(yaw), math.radians(pitch); f = Vector((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p))); r = Vector((math.sin(y), -math.cos(y), 0)); u = r.cross(f)
            tx, ty = math.tan(math.radians(hfov(diag) / 2)), math.tan(math.radians(vfov(diag) / 2)); n, m = GRID
            rays = [tuple((f + r * tx * (2 * a / (n - 1) - 1) + u * ty * (2 * b / (m - 1) - 1)).normalized()) for a in range(n) for b in range(m)]; faces = []; kept = set()
            for who in s['in_frame'] or [k for k in FIGS]:
                if who not in FIGS: continue
                h = head_world(who, t); size = 0.12 * FIGS[who].get('height', 1.7); faces.append([tuple(h + d * size) for d in (Vector(), Vector((0, 0, 1)), Vector((0, 0, -1)), r, -r)])
                kept |= {piece for mark, piece in R.hides.items() if hides(R.marks[mark], boxes[piece], h)}
            out |= in_the_way(trees, tuple(pos), faces, rays) - kept
        for piece, sid, gone in R.by_hand:
            if sid == s['id']: (out.add if gone else out.discard)(piece)
        gone_[s['id']] = sorted(out), rays
    return gone_


def open_up():
    """run()'s, once the cut is known: each piece keyed out of the shots it is out of (left_out())"""
    R = here()
    if R is None: return
    import bpy
    from .core import S, F, set_interp
    from .cameras import SHOTS, PLAN, cam_state
    from .figures import FIGS, head_world, clear_probes, fig_tag
    from .talk import _out
    shots = sorted({i for _, i, _, _ in PLAN}); found = left_out(shots); R.out = {k: v[0] for k, v in found.items()}
    for s in (SHOTS[i] for i in shots):
        if s.get('close_up') and not s.get('alone'):          # one who stands in the way of a close view is out of it too
            t = s['t0']; lens = tuple(cam_state(s, t)[0]); others = {n: _round(n, t) for n in FIGS if n not in s['close_up'] and fig_tag(FIGS[n]['arm']) == n}
            for n in in_the_way(others, lens, [[tuple(head_world(w, t))] for w in s['close_up'] if w in FIGS], found[s['id']][1]): _out(n, s['t0'], s['t1']); print('previz kit: shot %s: %s stands in the way: not in it' % (s['id'], n))
    clear_probes()
    for piece in {p for v in R.out.values() for p in v}:
        for o in (bpy.data.objects[n] for n in R.parts(piece)):
            for _, i, t0, _ in PLAN: o.hide_render = piece in R.out[SHOTS[i]['id']]; o.keyframe_insert('hide_render', frame=F(t0))
            set_interp(o, 'CONSTANT', 'hide_render')
    for sid, v in R.out.items():
        if v: print('previz kit: shot %s looks past %s: out of the picture there' % (sid, ', '.join(v)))


# ---------------------------------------------------------------- in the beauty run
def _group(R, name, only):
    """a collection for a light: the room alone, or all but the room"""
    import bpy
    c = bpy.data.collections.new(name)
    for o in bpy.data.objects:
        if o.get('hh_place') and o.type == 'MESH': c.objects.link(o)
    if not only:
        for x in c.collection_objects: x.light_linking.link_state = 'EXCLUDE'
    return c


def _air(air, materials):
    """the light from everywhere (realset.py's air()): each colour gives off a share of itself, but for what gives off its own"""
    if not air: return
    tint, share = air
    for m in materials:
        b = m.node_tree.nodes.get('Principled BSDF')
        if not b or b.inputs['Emission Strength'].default_value: continue
        c, e = b.inputs['Base Color'], b.inputs['Emission Color']
        if c.links: mix = m.node_tree.nodes.new('ShaderNodeVectorMath'); mix.operation = 'MULTIPLY'; mix.inputs[1].default_value = tint; m.node_tree.links.new(c.links[0].from_socket, mix.inputs[0]); m.node_tree.links.new(mix.outputs[0], e)
        else: e.default_value = (*(a * t for a, t in zip(c.default_value, tint)), 1)
        b.inputs['Emission Strength'].default_value = share


def apart(lights):
    """the look's lights on everything but the room, whose pieces throw no shadow in them; the room's lamps on the room alone"""
    R = here()
    if R is None: return
    from .core import S
    room, others = _group(R, 'place-lit', True), _group(R, 'place-unlit', False)
    for o in S.sc.objects:
        if o.type != 'LIGHT': continue
        if o.get('hh_place'): o.light_linking.receiver_collection = room
        elif o in lights: o.light_linking.receiver_collection = others; o.light_linking.blocker_collection = others


def around(B):
    """the beauty run's first call point in a place: its colours and its lamps, a little darker behind a close face (QUIET); what the look takes from it"""
    R = here()
    if R is None: return None
    import bpy
    from .core import S, F, set_interp
    from .cameras import SHOTS, PLAN
    mats = {s.material for o in S.sc.objects if o.get('hh_place') and o.type == 'MESH' and not o.hide_viewport for s in o.material_slots if s.material}; _air(R.air, mats)
    dim = [R.levels.get(SHOTS[i]['id'], QUIET.get(len(SHOTS[i].get('close_up') or ()), 1.0)) for _, i, _, _ in PLAN]
    if any(q != 1.0 for q in dim):
        what = [(m.node_tree, n.inputs['Strength' if n.type == 'EMISSION' else 'Emission Strength']) for m in mats for n in m.node_tree.nodes if n.type in ('EMISSION', 'BSDF_PRINCIPLED')]
        for tree, socket in what:
            if socket.is_linked:                                  # (a halo's: its colour is darkened instead)
                socket = next(n for n in tree.nodes if n.type == 'EMISSION').inputs['Color']
            full = socket.default_value[:] if hasattr(socket.default_value, '__len__') else socket.default_value
            for q, (_, _, t0, _) in zip(dim, PLAN):
                socket.default_value = [v * q for v in full[:3]] + [1] if isinstance(full, (tuple, list)) else full * q; socket.keyframe_insert('default_value', frame=F(t0))
            set_interp(tree, 'CONSTANT', socket.path_from_id('default_value'))          # (its own keys alone: a picture's fade() has some here too)
        for o in S.sc.objects:
            if o.type == 'LIGHT' and o.get('hh_place'):
                full = o.data.energy
                for q, (_, _, t0, _) in zip(dim, PLAN): o.data.energy = full * q; o.data.keyframe_insert('energy', frame=F(t0))
                set_interp(o.data, 'CONSTANT')
    warm = [round(0.75 + 0.25 * v / max(R.air[0]), 4) for v in R.air[0]] if R.air else [1, 1, 1]
    return dict(kind='place', place=R.name, sha1=R.made_of, switches={k: v['now'] for k, v in R.switches.items()}, pictures=R.given, out=R.out, light=dict(rgb=warm, fill=warm))
