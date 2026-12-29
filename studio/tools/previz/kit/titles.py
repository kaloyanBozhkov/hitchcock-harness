"""Words in the room, not on the screen: a title in a picture frame on the wall, and a word as large as the wall (#266).

    R.fade('poster', 3.2)                                              kit/places.py: the picture there fades to its bare paper
    title_in(R, 'poster', 'the lost keys', number=2, t0=3.4, t1=4.2)   words in that frame, on its paper: a small number, the title large under it
    shot('T2', 3.4, 4.2, in_frame=[], **frame_view(R, 'poster', 3.4, 4.2))     and a camera that is already on its way to it
    word_on('KEYS', (0, 2.6, 1.9), 3.0, t0=5)                          a word, thick, before a wall that faces the front: its middle, how wide

The letters are the shapes of a font file of the film's, or a font of this Mac by name (nametag()'s rules: the file stays where it is).
In a place they are lit by its lamps, as its pictures are. broken() is plain Python: tools/previz/test_titles.py."""
import itertools, math, sys

__all__ = ['title_in', 'frame_view', 'word_on']
INK = '#5a2a18'
ROOM = 0.84, 0.86       # the share of the frame's width and height the words may fill
LEAD = 1.20             # from one line's middle to the next, times the letters' height
WORTH = 1.18            # a line more has to make the letters this much larger
NUMBER = 0.5            # the number's height, times the title's
SHARE = 0.86            # how much of the picture's width a frame fills when frame_view() has come to it
NEARER = 0.10           # how much nearer it comes


def broken(wide, high, box, space, most=5, extra=0.0, lines=None):
    """(how large the letters can be, [the words of each line, by number]): words so wide each and so high at size 1, `space` between two, in a box
    (width, height); extra: lines more that something else takes; lines: how many words each line has, when that is said already"""
    n = len(wide); best = (0.0, [])
    for k in range(min(most, n)):
        for cuts in itertools.combinations(range(1, n), k):
            if lines and list(cuts) != list(itertools.accumulate(lines))[:-1]: continue
            rows = [list(range(a, b)) for a, b in zip((0, *cuts), (*cuts, n))]; long = max(sum(wide[i] for i in r) + space * (len(r) - 1) for r in rows)
            size = min(box[0] / long, box[1] / (high * (1 + LEAD * (len(rows) - 1 + extra))))
            if size > best[0] * (WORTH if len(rows) > len(best[1]) > 0 else 1) + 1e-9: best = size, rows
    return best


def _shape(font, text):
    """(points, triangles) of a line of text at size 1, centred; its width; its height"""
    N = sys.modules['kit.nametag']; pts, tris = N._flat(N._font(font)[0], text); return pts, tris, float(pts[:, 0].max() - pts[:, 0].min()), float(pts[:, 1].max() - pts[:, 1].min())


def _file(font):
    """a font file of the film's folder, or the name as it is"""
    import os
    from .core import S
    p = os.path.join(S.film_dir, font); return p if os.path.isfile(p) else font


def title_in(R, name, title, number=None, t0=0.0, t1=None, font=None, colour=INK):
    """the words in the place's frame `name` from t0 to t1, as large as they fit; a '\\n' in the title is where its lines break. Returns their object"""
    import bpy
    import numpy as np
    from .core import S, mat, show
    from .picture import rgb
    font = _file(font or sys.modules['kit.nametag'].FONT); p = R._named('prints', name); o = bpy.data.objects[p['object']]; words = str(title).split(); given = [r.split() for r in str(title).split('\n') if r.split()]
    if not words: sys.exit('previz kit: title_in(%s): it needs a title' % name)
    cut = {w: _shape(font, w) for w in words}; high = _shape(font, 'H')[3]; box = [a * b for a, b in zip(p['size'], ROOM)]; up = 0.0 if number is None else NUMBER * 1.25; size, rows = broken([cut[w][2] for w in words], high, box, 0.42 * high, extra=up, lines=[len(r) for r in given] if len(given) > 1 else None)
    rows = [[words[i] for i in r] for r in rows]; lead = LEAD * high * size; whole = high * size + lead * (len(rows) - 1 + up); y = whole / 2 - high * size - up * lead; pts, tris = [], []
    def put(text, x, y, k, own):
        v, t, w, h = own; n = sum(len(q) for q in pts); pts.append(np.c_[v[:, 0] * k + x, v[:, 1] * k + y]); tris.extend([[i + n for i in q] for q in t])
    if number is not None: put(str(number), 0.0, whole / 2 - NUMBER * high * size, size * NUMBER, _shape(font, str(number)))
    for r in rows:
        x = -(sum(cut[w][2] for w in r) + 0.42 * high * (len(r) - 1)) * size / 2
        for w in r: put(w, x + cut[w][2] * size / 2, y, size, cut[w]); x += (cut[w][2] + 0.42 * high) * size
        y -= lead
    v = np.concatenate(pts); me = bpy.data.meshes.new('title-' + name); me.from_pydata([(a, -0.004, b) for a, b in v.tolist()], [], tris); me.materials.append(mat('title %s' % colour, tuple(float(c) for c in rgb(colour)), 0.8)); me.update()
    q = bpy.data.objects.new('title-' + name, me); S.sc.collection.objects.link(q); q.parent = o.parent; q.matrix_parent_inverse = o.matrix_parent_inverse.copy(); q.matrix_basis = o.matrix_basis.copy(); q['hh_place'] = R.name; q.visible_shadow = False
    if t0 > 0: show(q, 0, False)
    show(q, t0, True)
    if t1 is not None and t1 < S.dur: show(q, t1, False)
    return q


def frame_view(R, name, t0, t1, share=SHARE, side=7, diag=50):
    """where a camera stands, for shot(): straight before the place's frame `name`, a little to one side (side, degrees), coming nearer all the time from t0
    to t1; share: how much of the picture's width the frame fills at the end"""
    import bpy
    from mathutils import Vector
    from .cameras import hfov
    p = R._named('prints', name); bpy.context.view_layer.update(); M = bpy.data.objects[p['object']].matrix_world; c = M.translation; out = -M.col[1].to_3d().normalized(); across = M.col[0].to_3d().normalized()
    d = (p['size'][0] + 0.08) / share / 2 / math.tan(math.radians(hfov(diag) / 2)); at = lambda q, a: tuple(c + out * q * math.cos(math.radians(a)) + across * q * math.sin(math.radians(a)) + Vector((0, 0, -0.03 * q)))
    return dict(pos=at(d * (1 + NEARER), side), pt=tuple(c), diag=diag, fstop=5.6, move=dict(pos=at(d, side * 0.3), t0=t0, t1=t1, ease='out'))


def word_on(word, at, width, t0=0.0, t1=None, font=None, colour='#fff0cf', side='#d9603f', thick=0.07, tall=1.0, glow=0.0, spring=0.0):
    """a word as thick letters before a wall that faces the front (-Y): at, its middle; width, in metres; tall: its height, times the font's own;
    side: the colour of its edges; glow: how much it shines by itself; spring: its letters spring up one by one from the left, the last one this many seconds after t0. Returns its empty"""
    import bpy
    import numpy as np
    from .bubble import POP, sprung
    from .core import F, S, empty, mat, set_interp, show
    from .picture import rgb
    from .places import here
    from .style import LINED
    N = sys.modules['kit.nametag']; f = N._font(_file(font or N.FONT))[0]; root = empty('word-' + word, at); x, made = 0.0, []; gap = 0.05
    for ch in word:
        if ch == ' ': x += 0.35; continue
        c = bpy.data.curves.new('letter', 'FONT'); c.body = ch; c.align_x = 'LEFT'; c.resolution_u = 8; c.extrude = 0.5; c.bevel_depth = 0.012; c.bevel_resolution = 2
        if f: c.font = f
        o = bpy.data.objects.new('letter', c); S.sc.collection.objects.link(o); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); bpy.data.curves.remove(c)
        v = np.array([q.co for q in me.vertices]); lo, hi = v.min(0), v.max(0); v[:, 0] += x - lo[0]; x += hi[0] - lo[0] + gap; made.append((ch, me, v))
    k = width / (x - gap); high = max(v[:, 1].max() for _, _, v in made); face, edge = (mat('word %s %.2f' % (c, glow), tuple(float(q) for q in rgb(c)), 0.6, emit=tuple(float(q) for q in rgb(c)) if glow else None, strength=glow) for c in (colour, side)); place = here()
    for ch, me, v in made:
        mid = (v[:, 0].min() + v[:, 0].max()) / 2; w = np.c_[(v[:, 0] - mid) * k, -v[:, 2] * thick, v[:, 1] * k * tall]; me.vertices.foreach_set('co', w.ravel()); me.materials.clear(); me.materials.append(face); me.materials.append(edge); me.update()
        me.polygons.foreach_set('material_index', [0 if p.normal.y < -0.9 else 1 for p in me.polygons]); o = bpy.data.objects.new('word-%s-%s' % (word, ch), me); S.sc.collection.objects.link(o); o.parent = root; o.location = ((mid - (x - gap) / 2) * k, 0, -high * k * tall / 2)
        o[LINED] = width / 4
        if place: o['hh_place'] = place.name
    letters = list(root.children)
    for i, o in enumerate(sorted(letters, key=lambda o: o.location.x)):
        t = t0 + spring * i / max(1, len(letters) - 1)
        if t > 0: show(o, 0, False); show(o, t, True)
        for f in range(F(t), F(t) + 2 * POP) if spring else (): q = max(0.05, sprung(f, F(t))); o.scale = (0.7 + 0.3 * q, 1, q); o.keyframe_insert('scale', frame=f)
        if spring: set_interp(o, 'LINEAR', 'scale')
    if t1 is not None and t1 < S.dur: show(root, t1, False)
    return root
