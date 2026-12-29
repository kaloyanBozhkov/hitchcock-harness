"""A name that floats above a character's head, as in an online game (#190). One line in a scene script, after figure(), before its shots:

    nametag(baker, 'name')                                    in green with a dark edge
    nametag(baker, 'name', second='group')                    and a smaller <group> under it
        size      'small', 'normal' (left out), 'large' or 'huge' (SIZES), or a number: that many times the normal one
        font      the name of a font of this Mac ('Comic Sans MS', FONT), or a font file. The file stays where it is: only the
                  letters' shapes come into the scene. Not there: Blender's own font, free, and a line says so. Letters it
                  lacks come out as empty boxes, and a WARN names them
        colour    '#rrggbb' of the letters (COLOUR)
        edge      '#rrggbb' of the line round them (left out: dark round light letters, light round dark ones)
        rim       how wide that line is, times the normal one (1 to 4): on a busy wall a wide one holds the letters together
        t         from this second on: the tag it had till then turns over to this one (nametag(baker, '???'), then nametag(baker, 'bruno', t=4.2))

It is as large in every picture, so it reads on a phone whatever the shot; it turns with the lens, goes softly with the head,
stands where the lens is sharp, or before a hand that is raised across it, and gives off its own colour: no light, no look and no exposure changes it, in the previz or the finished shot.

Room. close_up() and two_shot() leave some above the head (room()), when the tag is made before them, but a 'close-up', which is the
face alone. In each cut fits() and lay() find the place: half a line (CLEAR) over the head and the line drawn round it, from the cut's first
frame to its last, whole in the picture (EDGE from its sides), on its own side of another one's head and tag, above the subtitles; it gets
smaller for that, down to LEAST. A shot whose camera follows the speech (camera_style()) has one size for all its views. Where nothing
fits it is left out of the whole shot, never cut off, and run() says so. The take JSON has it as `nametags`.

fits(), lay() and room() are plain Python: tools/previz/test_nametag.py."""
import functools, json, math, os, sys

__all__ = ['nametag']  # what a scene script gets from here (from kit import *)
KEY = 'hh_nametags'
FONT, COLOUR = 'Comic Sans MS', '#00FF00'
FOLDERS = '/System/Library/Fonts/Supplemental', '/System/Library/Fonts', '/Library/Fonts', '~/Library/Fonts'
SIZE = 0.054            # the letters' size against the frame's height (their own height is about 0.7 of it)
SIZES = {'small': 0.75, 'normal': 1.0, 'large': 1.25, 'huge': 1.6}
SECOND = 0.67           # the second line's, against the first's
LINE = 0.95             # from the first line's foot to the second's, in sizes
RIM = 0.045             # how far the edge goes past the letters, in sizes
ROOMY = 0.85            # close_up() and two_shot() leave room for this much of it
LEAST = 0.62            # with little room it gets this small at most, of SIZE: under it nobody reads it on a phone
EDGE = 0.035            # how far it stays from the picture's sides and its top, of its width and its height
CLEAR = 0.5             # how far over the head, and over the line drawn round it, in lines
LOW = 0.65              # the subtitles go under this (talk.py: CHIN)
FLIP = 3                # frames a tag takes to turn away, and the next one to turn to the lens
POP = 0.2, 6            # the one that comes is this much larger for a moment, over so many frames
SOFT = 8                # frames before and after over which the head's way is evened out: the tag goes with it, it does not shake


# ---------------------------------------------------------------- where (plain Python)
def tall(tag): return SIZE * tag['size'] * (0.85 + 2 * RIM * tag.get('rim', 1) + (LINE + 0.17 if tag['second'] else 0.25))         # about: its letters aren't made yet
def clear(tag): return SIZE * tag['size'] * LINE * CLEAR
def room(tag, ink=0.0):
    """how far down the frame a head's top must stand for the tag (nametag()'s record) to fit over it; ink: the line round the head"""
    return EDGE + max(ROOMY, LEAST / tag['size']) * (tall(tag) + clear(tag)) + ink


def soft(v, n=SOFT):
    """the mean of each value and the n before and after it (past an end, the last one again), twice: no kink where the mean begins"""
    at = lambda u, i: u[min(len(u) - 1, max(0, i))]
    for _ in range(2): v = [sum(at(v, j) for j in range(i - n // 2, i + n // 2 + 1)) / (2 * (n // 2) + 1) for i in range(len(v))]
    return v


def spans(tags):
    """[(a tag, from which second, till which)] : one with a t holds till the same one's next"""
    return [(t, t.get('t', 0.0), min([q['t'] for q in tags if q['who'] == t['who'] and q.get('t', 0) > t.get('t', 0)], default=math.inf)) for t in tags]


def turned(f, first, last, comes, goes):
    """how wide a tag is seen on frame f of first to last: it turns to the lens at its start, when it comes in another's place, and away at its end"""
    k = min((f - first + 1) / (FLIP + 1) if comes else 1.0, (last - f + 1) / (FLIP + 1) if goes else 1.0); return math.sin(math.pi / 2 * min(1.0, k))


def popped(f, first, comes):
    """how much larger a tag is on frame f, when it came in another's place at first: up and back"""
    k = (f - first - FLIP + 1) / POP[1]; return 1 + POP[0] * math.sin(math.pi * k) if comes and 0 < k < 1 else 1.0


def held(size, x, foot, wide, high):
    """how much larger a tag may be here at most: size, or what keeps it in the picture (its middle and its foot, its width and height there)"""
    return max(1.0, min(size, 2 * (min(x, 1 - x) - 0.005) / wide, (foot - 0.005) / high))


def at_cuts(tags, cuts, fps):
    """the tags with their turns where they are seen: one that has no room before a cut or right after it happens on the cut, where nothing turns
    (never at the scene's end, where it would not show). Of one character's tags that then start together the last one said is left"""
    out = {}
    for t in tags:
        since = t.get('t', 0.0)
        if since: c = min(cuts[:-1], key=lambda c: abs(c - since)); since = c if abs(c - since) * fps < 2 * FLIP else since
        out.pop((t['who'], since), None); out[t['who'], since] = dict({k: v for k, v in t.items() if k != 't'}, **(dict(t=since) if since else {}))
    return list(out.values())


def _way(head, others):
    """(the head's top on every frame, evened out and never under the head's own; its middle; the sides it keeps to)"""
    top = soft([min(h[2] for h in head[max(0, i - SOFT):i + SOFT + 1]) for i in range(len(head))]); x = soft([(l + r) / 2 for l, r, _ in head]); lo, hi = EDGE, 1 - EDGE; mean = lambda v: sum(v) / len(v)
    for o, tagged in others:                                  # its own side of another head; of another tag, half of what lies between the two heads
        left = mean([h[0] + h[1] for h in o]) / 2 < mean(x); mine, its = (min(h[0] for h in head), max(h[1] for h in o)) if left else (max(h[1] for h in head), min(h[0] for h in o)); apart = 0.01 if left else -0.01
        end = (mine + its) / 2 + apart if tagged else (min if left else max)(its + apart, mine)
        if left: lo = max(lo, end)
        else: hi = min(hi, end)
    return top, x, lo, hi


def fits(head, others, wide, high, gap, ink=0.0, least=LEAST):
    """how much of its full size a tag can have in a cut: (that, None), or (None, why it has no place). head: its figure's on every frame,
    (left, right, top); others: [(the same of someone else in the picture, whether they have a tag)]; wide, high, gap: the tag's and what it
    keeps clear over the head, as shares of the frame at its full size; ink: the line round the head. All in the picture, 0 to 1 from the top left"""
    top, x, lo, hi = _way(head, others)
    if any(not 0 < v < 1 for v in x): return None, 'its head is not in the picture all the time'
    if max(top) > LOW: return None, 'its head stands where the subtitles go'
    up, side = (min(top) - ink - EDGE) / (high + gap), (hi - lo) / wide; k = min(1.0, up, side)
    return (k, None) if k >= least else (None, 'no room over its head' if up < least else 'the name is too long for its side of the picture')


def lay(head, others, wide, high, gap, k, ink=0.0):
    """[(its middle, its foot)] of a tag of k of its size on every frame of a cut (fits()'s words)"""
    top, x, lo, hi = _way(head, others); half = k * wide / 2; return [(min(hi - half, max(lo + half, v)), t - ink - k * gap) for v, t in zip(x, top)]


def before(at, wide, high, arms, far):
    """how far from the lens the tag stands on each frame: far, where it is sharp, but in a cut in which an arm comes across it, just before the
    nearest one that does. at: its (middle, foot) on every frame, wide and high its size, arms: every frame's [(left, right, top, foot,
    how far from the lens)]"""
    hit = [z for (x, y), boxes in zip(at, arms) for l, r, t, b, z in boxes if l < x + wide / 2 and r > x - wide / 2 and t < y and b > y - high]
    return [min(d, 0.97 * min(hit)) if hit else d for d in far]


# ---------------------------------------------------------------- in the scene
def _reset(): _font.cache_clear()
def _tags():
    from .core import S
    return json.loads(S.sc.get(KEY) or '[]')
def tag_of(name): return next((t for t in _tags() if t['who'] == name), None)
def room_for(*names):
    """what a shot of these figures leaves over the heads for their tags (0: they have none)"""
    return max([room(t, _ink()) for t in _tags() if t['who'] in names], default=0.0)


def _ink():
    """how wide the look's line round a character is, as a share of the frame's height (0: none, or a film without a style)"""
    from .beauty import Refused, film_style
    from .core import S
    try: line = film_style(S.film_dir)['materials']['outline']
    except (Refused, KeyError): return 0.0
    return line['width_px'] * (1 + (line.get('uneven') or 0)) / 1080 * min(S.aspect) / S.aspect[1] if line['on'] else 0.0      # (one drawn by hand is wider in places)


def nametag(fig, name, second=None, size='normal', font=None, colour=None, edge=None, t=0.0, rim=1.0):
    """a name over fig's head in every shot of the scene that has room for it (the module's doc)"""
    from . import picture
    from .cameras import SHOTS
    from .core import S
    from .figures import FIGS
    arm = fig[0] if isinstance(fig, (tuple, list)) else fig; who = getattr(arm, 'name', None) or str(arm).strip().upper().replace(' ', '_')
    if who not in FIGS: sys.exit('previz kit: nametag(): no figure %s here (%s)' % (who, ', '.join(FIGS) or 'none yet'))
    name, second = str(name or '').strip(), str(second or '').strip().strip('<>').strip()
    if not name: sys.exit('previz kit: nametag(%s): it needs a name' % who)
    try: big = SIZES.get(size) or float(size)
    except (TypeError, ValueError): big = 0.0
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 <= t < S.dur: sys.exit('previz kit: nametag(%s): t is a second of the scene, 0 to %.2f (got %r)' % (who, S.dur, t))
    if isinstance(rim, bool) or not isinstance(rim, (int, float)) or not 1 <= rim <= 4: sys.exit('previz kit: nametag(%s): rim is a number from 1 to 4 (got %r)' % (who, rim))
    if not 0.6 <= big <= 3: sys.exit('previz kit: nametag(%s): size is %s, or a number from 0.6 to 3 (got %r)' % (who, ', '.join(map(repr, SIZES)), size))
    rgb = []
    for c in (colour or COLOUR, edge):
        try: rgb.append(None if c is None else [float(v) for v in picture.rgb(c)])
        except ValueError as e: sys.exit('previz kit: nametag(%s): %s' % (who, e))
    if rgb[1] is None: rgb[1] = [0.004, 0.02, 0.004] if 0.2126 * rgb[0][0] + 0.7152 * rgb[0][1] + 0.0722 * rgb[0][2] > 0.12 else [0.9] * 3
    S.sc[KEY] = json.dumps([q for q in _tags() if q['who'] != who or q.get('t', 0) < t] + [dict(who=who, name=name, second=second, size=big, font=font or FONT, colour=rgb[0], edge=rgb[1], **(dict(t=float(t)) if t else {}), **(dict(rim=float(rim)) if rim != 1 else {}))])
    late = [s['id'] for s in SHOTS if who in s.get('close_up', ())]
    if late: print('previz kit: WARN nametag(%s) comes after shot %s: they left no room for it (say it after figure(), before the shots)' % (who, ', '.join(late)))


@functools.lru_cache(None)
def _font(name):
    """(the font, what it is called): a font file, a font of this Mac by name, else Blender's own (None)"""
    import bpy
    paths = [os.path.expanduser(name)] + [os.path.join(os.path.expanduser(d), name + e) for d in FOLDERS for e in ('.ttf', '.otf', '.ttc')]; path = next((p for p in paths if os.path.isfile(p)), None)
    why = 'this machine has no font "%s"' % name
    if path:
        try: return bpy.data.fonts.load(path, check_existing=True), os.path.splitext(os.path.basename(path))[0]
        except RuntimeError: why = '%s is no font' % path
    print('previz kit: NOTE name tags: %s: Blender\'s own takes its place' % why)
    return None, 'Blender\'s own font'


def _flat(font, text, grow=0.0):
    """(points, triangles) of a line of text at size 1, centred, its foot at 0; grown by so much all round"""
    import bpy
    import numpy as np
    c = bpy.data.curves.new('nametag', 'FONT'); c.body = text; c.align_x = 'CENTER'; c.offset = grow; c.resolution_u = 6
    if font: c.font = font
    o = bpy.data.objects.new('nametag', c); bpy.context.scene.collection.objects.link(o); me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles()
    out = np.array([q.co[:2] for q in me.vertices], float).reshape(-1, 2), [list(q.vertices) for q in me.loop_triangles]; bpy.data.objects.remove(o); bpy.data.curves.remove(c); return out


def _lacks(font, text):
    """the letters the font has no shape for: they look as one that no font has (an empty box, as a rule)"""
    import numpy as np
    box = _flat(font, '\uffff')[0]; return [c for c in dict.fromkeys(text) if not c.isspace() and np.array_equal(_flat(font, c)[0], box)]


def _letters(tag):
    """(the tag as one flat mesh, at size 1, its middle and its foot at 0; its width; its height; the font's name)"""
    import bpy
    import numpy as np
    font, called = _font(tag['font']); lost = _lacks(font, tag['name'] + tag['second']); pts, tris, mats = [], [], []; n = 0
    if lost: print('previz kit: WARN name tag "%s": %s has no %s: %s shown as %s. Take another font=, or other letters' % (tag['name'], called, ' '.join(lost), 'it is' if len(lost) == 1 else 'they are', 'an empty box' if len(lost) == 1 else 'empty boxes'))
    for text, size, y in [(tag['name'], 1.0, 0.0)] + ([('<%s>' % tag['second'], SECOND, -LINE)] if tag['second'] else []):
        for k, grow, back in ((1, RIM * tag.get('rim', 1) / size, -0.03), (0, 0.0, 0.0)):                     # (the edge behind the letters; as wide on both lines)
            v, t = _flat(font, text, grow); v = v * size + (0, y); pts += [(a, b, back) for a, b in v]; tris += [[i + n for i in q] for q in t]; mats += [k] * len(t); n += len(v)
    if not pts: sys.exit('previz kit: nametag(%s): the font "%s" has no letters for "%s"' % (tag['who'], called, tag['name']))
    p = np.array(pts); lo, hi = p[:, :2].min(0), p[:, :2].max(0); p[:, :2] -= (lo[0] + hi[0]) / 2, lo[1]
    me = bpy.data.meshes.new('nametag-%s' % tag['who']); me.from_pydata(p.tolist(), [], tris); me.polygons.foreach_set('material_index', mats); me.update()
    return me, float(hi[0] - lo[0]), float(hi[1] - lo[1]), called


def _paint(name, rgb):
    """a material that comes out as this colour, whatever the view, the lights and the exposure (as the backdrop's)"""
    import numpy as np
    from .backdrop import _painted
    from .core import S
    m = _painted(np.array([[rgb]], float), S.sc.view_settings.view_transform); m.name = name; m.use_backface_culling = False; return m


def _heads(s_, name, frames):
    """[(left, right, top, how far from the lens)] of a figure's head in the shot's picture on each of these frames"""
    from mathutils import Vector
    from .cameras import project
    from .core import sec
    from . import body as body_
    from .figures import FIGS, _body, _rig
    K = sys.modules['kit.talk']; out = []
    if FIGS[name].get('kind') == 'own':
        from .clips import points
        for f in frames:
            q = points(name, sec(f)); r = 0.6 * max(0.05, (q['top'] - q['chin']).length); v = [project(s_, sec(f), Vector(q['head']) + Vector((r * math.cos(i), r * math.sin(i), 0))) for i in range(6)]
            out.append((min(x[0] for x in v), max(x[0] for x in v), project(s_, sec(f), q['top'])[1], min(x[2] for x in v)))
        return out
    arm = FIGS[name]['arm']; P = _body(arm); hi = K.head_box(P)[3]; pts = [(w, (p[0], p[1], hi) if w == 'top' else p) for w, p in K._head_points(P)]; mid = body_.bones(P)['head'][0][1]; x, y, lo, _ = K.head_box(P)
    pts += [('top', ((x[0] + x[1]) / 2 + (x[1] - x[0]) / 2 * a, mid + (y[1] - mid if b > 0 else mid - y[0]) * b, lo + 0.9 * (hi - lo))) for a, b in ((0, -0.95), (0, 0.95), (-0.95, 0), (0.95, 0), (-0.7, -0.7), (0.7, -0.7))]        # (its brow and its sides, which a lens from below sees higher)
    inv = arm.data.bones['head'].matrix_local.inverted()
    for f in frames:
        e = _rig(arm, f); M = e.matrix_world @ e.pose.bones['head'].matrix @ inv; at = [(w, project(s_, sec(f), M @ Vector(p))) for w, p in pts]; x = [v[0] for w, v in at if w == 'side']
        out.append((min(x), max(x), min(v[1] for w, v in at if w == 'top'), min(v[2] for _, v in at)))
    return out


def _arms(s_, name, frames):
    """every frame's [(left, right, top, foot, how far from the lens)] of a figure's forearms and hands in the shot's picture (an own rig: none)"""
    from mathutils import Vector
    from .cameras import project
    from .core import S, sec
    from .figures import FIGS, _body, _rig
    if FIGS[name].get('kind') == 'own': return [[] for _ in frames]
    arm = FIGS[name]['arm']; r = 1.5 * sys.modules['kit.talk'].thick(_body(arm), 'hand') * arm.scale[0]; a = S.aspect[1] / S.aspect[0]; out = []           # (spread fingers reach past the hand's middle)
    for f in frames:
        e = _rig(arm, f); t = sec(f); boxes = []
        for b in ('farm.L', 'hand.L', 'farm.R', 'hand.R'):
            ps = [e.matrix_world @ p for p in (e.pose.bones[b].head, e.pose.bones[b].tail)]
            if b[0] == 'h': ps.append(ps[1] + (ps[1] - ps[0]) * 0.5)
            q = [project(s_, t, p) for p in ps]; z = min(v[2] for v in q)
            if z <= 0.05: continue
            h = abs(project(s_, t, ps[0] + Vector((0, 0, r)))[1] - q[0][1]); boxes.append((min(v[0] for v in q) - h * a, max(v[0] for v in q) + h * a, min(v[1] for v in q) - h, max(v[1] for v in q) + h, z - r))
        out.append(boxes)
    return out


def _seen(s_, name, a, b):
    """whether a figure's head is in the shot's picture at its start, its middle or its end, and not hidden"""
    from .figures import FIGS
    parts = [o for o in FIGS[name]['arm'].children_recursive if o.type == 'MESH' and not o.get('beauty_hidden')]; from .core import fcurve
    shows = lambda f: any((lambda c: c.evaluate(f) < 0.5 if c else not o.hide_render)(fcurve(o, 'hide_render')) for o in parts)
    return any(z > 0.05 and r > 0 and l < 1 and 0 < top < 1 and shows(f) for f in (a, (a + b) // 2, max(a, b - 1)) for l, r, top, z in _heads(s_, name, [f]))


def _sharp(s_, t):
    """how far from the lens the shot is in focus at t (make_cameras()' focus: a figure's eyes, else its point)"""
    from .cameras import cam_state, project
    from .figures import eyes_world
    d = project(s_, t, eyes_world(s_['subject'], t))[2] if s_.get('subject') else cam_state(s_, t)[3]; return max(0.1, d)


def build():
    """run()'s: every tag in every cut it fits in, a mesh on that cut's camera, keyed on each frame. Returns the take JSON's `nametags`"""
    import bpy
    from .cameras import PLAN, SHOTS, cam_state, hfov, vfov
    from .core import S, F, sec, set_interp
    from .figures import FIGS, clear_probes
    out = []; tags = [t for t in _tags() if t['who'] in FIGS]; ink = _ink() if tags else 0.0
    @functools.lru_cache(None)
    def heads(i, n, frames): return _heads(SHOTS[i], n, frames)
    @functools.lru_cache(None)
    def limbs(i, n, frames): return _arms(SHOTS[i], n, frames)
    cuts_ = sorted({t for _, _, a, b in PLAN for t in (a, b)}); tags = at_cuts(tags, cuts_, S.fps)
    for t, since, till in spans(tags):
        me, wide, high, font = _letters(t); [me.materials.append(_paint('nametag-%s-%s' % (t['who'], k), t[k])) for k in ('colour', 'edge')]; done, no = [], []
        for lab, i, t0, t1 in PLAN:
            s_ = SHOTS[i]; tagged = {q['who'] for q in tags}
            if t['who'] not in s_['in_frame']:
                if _seen(s_, t['who'], F(t0), F(t1)): no.append(dict(shot=lab, first=F(t0), last=max(F(t0), F(t1) - 1), why='the shot\'s in_frame does not name %s' % t['who']))
                continue
            if till <= t0 or since >= t1: continue
            whole = F(t0), max(F(t0) + 1, F(t1)); a, b = max(whole[0], F(since)), min(whole[1], F(till) if till < math.inf else whole[1])
            if a >= b: continue
            follow = s_.get('follow') or {}; cuts = [a] + [c for c in follow.get('cuts', ()) if a < c < b] + [b]; places = []        # (camera_style(): from one of its cuts to the next, one size for all of them)
            for c, d in zip(cuts, cuts[1:]):
                on = [n for n in s_['in_frame'] if n in FIGS and (not follow or any(n in v['on'] and v['first'] < d and v['last'] >= c for v in follow['views']))]
                if t['who'] not in on: continue
                frames = range(c, d); H = heads(i, t['who'], frames); others = [([h[:3] for h in heads(i, n, frames)], n in tagged) for n in on if n != t['who']]
                places.append((frames, [h[:3] for h in H], others, on, min(h[3] for h in H)))
            if not places: continue
            ratio = S.aspect[0] / S.aspect[1]; box = SIZE * t['size'] * wide / ratio, SIZE * t['size'] * high, clear(t); got = [fits(H, others, *box, ink, LEAST / t['size']) if near > 0.05 else (None, 'its head is behind the lens') for _, H, others, _, near in places]
            why = next((w for k, w in got if k is None), None)
            if why: no.append(dict(shot=lab, first=a, last=b - 1, why=why)); continue
            k = min(k for k, _ in got)
            for frames, H, others, on, _ in places:
                at = lay(H, others, *box, k, ink); arms = [sum(q, []) for q in zip(*(limbs(i, n, frames) for n in on))]; far = before(at, k * box[0], k * box[1], arms, [_sharp(s_, sec(f)) for f in frames])
                o = bpy.data.objects.new('nametag-%s-%s' % (t['who'], lab), me); S.sc.collection.objects.link(o); o.parent = s_['obj']; o['hh_tag'] = t['who']; o.visible_shadow = False
                for f, (x, y), d in zip(frames, at, far):
                    diag = cam_state(s_, sec(f))[4]; h_ = 2 * d * math.tan(math.radians(vfov(diag) / 2)); w_ = 2 * d * math.tan(math.radians(hfov(diag) / 2)); o.location = ((x - 0.5) * w_, (0.5 - y) * h_, -d); q = k * SIZE * t['size'] * h_ * held(popped(f, a, a > whole[0]), x, y, k * box[0], k * box[1]); o.scale = q * turned(f, a, b - 1, a > whole[0], b < whole[1]), q, q
                    o.keyframe_insert('location', frame=f); o.keyframe_insert('scale', frame=f)
                for f, hidden in ((0, True), (frames[0], False), (frames[-1] + 1, True)): o.hide_render = hidden; o.keyframe_insert('hide_render', frame=f)
                set_interp(o, 'CONSTANT'); done.append(dict(shot=lab, first=frames[0], last=frames[-1], size=round(k * t['size'], 2)))
        out.append(dict(who=t['who'], name=t['name'], second=t['second'], font=font, shown=done, left_out=no)); listed = lambda q: ', '.join(dict.fromkeys(x['shot'] for x in q))
        print('previz kit: name tag "%s"%s over %s, in %s: %s%s' % (t['name'], ' <%s>' % t['second'] if t['second'] else '', t['who'], font, 'shot ' + listed(done) if done else 'in no shot',
              '; left out of %s' % '; '.join('shot %s (%s)' % (x['shot'], x['why']) for x in no) if no else ''))
    if tags: clear_probes()
    return out
