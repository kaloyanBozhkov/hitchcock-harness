"""A name that floats above a character's head, as in an online game (#190). One line in a scene script, after figure(), before its shots:

    nametag(baker, 'name')                                    in green with a dark edge
    nametag(baker, 'name', second='group')                    and a smaller <group> under it
        font      the name of a font of this Mac ('Comic Sans MS', FONT), or a font file. The file stays where it is: only the
                  letters' shapes come into the scene. Not there: Blender's own font, free, and a line says so
        colour    '#rrggbb' of the letters (COLOUR)
        edge      '#rrggbb' of the line round them (left out: dark round light letters, light round dark ones)

It is as large in every picture (SIZE), so it reads on a phone whatever the shot; it turns with the lens, goes softly with the head,
stands where the lens is sharp, or before a hand that is raised across it, and gives off its own colour: no light, no look and no exposure changes it, in the previz or the finished shot.

Room. close_up() and two_shot() leave some above the head (room()), when the tag is made before them; a 'close-up' is the face
alone and has none. In each cut lay() finds the place: over the head from the cut's first frame to its last, whole in the picture (EDGE from
its sides), beside another one's head and not over it, above the subtitles; it gets smaller for that, down to LEAST. Where
nothing fits it is left out of the whole cut, never cut off, and run() says so. The take JSON has it as `nametags`.

lay() and room() are plain Python: tools/previz/test_nametag.py."""
import functools, json, math, os, sys

__all__ = ['nametag']  # what a scene script gets from here (from kit import *)
KEY = 'hh_nametags'
FONT, COLOUR = 'Comic Sans MS', '#00FF00'
FOLDERS = '/System/Library/Fonts/Supplemental', '/System/Library/Fonts', '/Library/Fonts', '~/Library/Fonts'
SIZE = 0.054            # the letters' size against the frame's height (their own height is about 0.7 of it)
SECOND = 0.78           # the second line's, against the first's
LINE = 1.02             # from the first line's foot to the second's, in sizes
RIM = 0.045             # how far the edge goes past the letters, in sizes
ROOMY = 0.85            # close_up() and two_shot() leave room for this much of it
LEAST = 0.62            # with little room it gets this much smaller at most: under it nobody reads it on a phone
EDGE = 0.035            # how far it stays from the picture's sides and its top, of its width and its height
GAP = 0.012             # how far over the head
LOW = 0.65              # the subtitles go under this (talk.py: CHIN)
SOFT = 8                # frames before and after over which the head's way is evened out: the tag goes with it, it does not shake


# ---------------------------------------------------------------- where (plain Python)
def room(tag):
    """how far down the frame a head's top must stand for the tag (nametag()'s record) to fit over it"""
    return EDGE + ROOMY * SIZE * (0.85 + 2 * RIM + (LINE + 0.2 if tag['second'] else 0.25)) + GAP


def soft(v, n=SOFT):
    """the mean of each value and the n before and after it (past an end, the last one again), twice: no kink where the mean begins"""
    at = lambda u, i: u[min(len(u) - 1, max(0, i))]
    for _ in range(2): v = [sum(at(v, j) for j in range(i - n // 2, i + n // 2 + 1)) / (2 * (n // 2) + 1) for i in range(len(v))]
    return v


def lay(head, others, wide, high):
    """where a tag stands in a cut: ((how much of its size, [(its middle, its foot) on each frame]), None), or (None, why not). head: its
    figure's on every frame, (left, right, top); others: [the same of everyone else in the picture]; wide, high: the tag's, as shares of
    the frame at its full size. All in the picture, 0 to 1 from the top left"""
    top = [min(h[2] for h in head[max(0, i - SOFT):i + SOFT + 1]) for i in range(len(head))]; foot = [t - GAP for t in soft(top)]; x = soft([(l + r) / 2 for l, r, _ in head])
    if any(not 0 < v < 1 for v in x): return None, 'its head is not in the picture all the time'
    if max(foot) > LOW: return None, 'its head stands where the subtitles go'
    lo, hi = EDGE, 1 - EDGE
    for o in others:                                          # it keeps to its own side of another head
        ol, or_ = min(h[0] for h in o), max(h[1] for h in o); ox = sum(h[0] + h[1] for h in o) / len(o) / 2; mine = sum(x) / len(x)
        if ox < mine: lo = max(lo, min(or_ + 0.01, min(h[0] for h in head)))
        else: hi = min(hi, max(ol - 0.01, max(h[1] for h in head)))
    k = min(1.0, (hi - lo) / wide, (min(foot) - EDGE) / high)
    if k < LEAST: return None, 'no room over its head' if (min(foot) - EDGE) / high < LEAST else 'the name is too long for its side of the picture'
    half = k * wide / 2; return (k, [(min(hi - half, max(lo + half, v)), f) for v, f in zip(x, foot)]), None


def before(at, wide, high, arms, far):
    """how far from the lens the tag stands on each frame: far, where it is sharp, but in a cut in which an arm comes across it, just before the
    nearest one that does. at: its (middle, foot) on every frame, wide and high its size, arms: every frame's [(left, right, top, foot,
    how far from the lens)]"""
    hit = [z for (x, y), boxes in zip(at, arms) for l, r, t, b, z in boxes if l < x + wide / 2 and r > x - wide / 2 and t < y and b > y - high]
    return [min(d, 0.97 * min(hit)) if hit else d for d in far]


# ---------------------------------------------------------------- in the scene
def _tags():
    from .core import S
    return json.loads(S.sc.get(KEY) or '[]')
def tag_of(name): return next((t for t in _tags() if t['who'] == name), None)
def room_for(*names):
    """what a shot of these figures leaves over the heads for their tags (0: they have none)"""
    return max([room(t) for t in _tags() if t['who'] in names], default=0.0)


def nametag(fig, name, second=None, font=None, colour=None, edge=None):
    """a name over fig's head in every shot of the scene that has room for it (the module's doc)"""
    from . import picture
    from .cameras import SHOTS
    from .core import S
    from .figures import FIGS
    arm = fig[0] if isinstance(fig, (tuple, list)) else fig; who = getattr(arm, 'name', None) or str(arm).strip().upper().replace(' ', '_')
    if who not in FIGS: sys.exit('previz kit: nametag(): no figure %s here (%s)' % (who, ', '.join(FIGS) or 'none yet'))
    name, second = str(name or '').strip(), str(second or '').strip().strip('<>').strip()
    if not name: sys.exit('previz kit: nametag(%s): it needs a name' % who)
    rgb = []
    for c in (colour or COLOUR, edge):
        try: rgb.append(None if c is None else [float(v) for v in picture.rgb(c)])
        except ValueError as e: sys.exit('previz kit: nametag(%s): %s' % (who, e))
    if rgb[1] is None: rgb[1] = [0.004, 0.02, 0.004] if 0.2126 * rgb[0][0] + 0.7152 * rgb[0][1] + 0.0722 * rgb[0][2] > 0.12 else [0.9] * 3
    S.sc[KEY] = json.dumps([t for t in _tags() if t['who'] != who] + [dict(who=who, name=name, second=second, font=font or FONT, colour=rgb[0], edge=rgb[1])])
    late = [s['id'] for s in SHOTS if who in s.get('close_up', ())]
    if late: print('previz kit: WARN nametag(%s) comes after shot %s: they left no room for it (say it after figure(), before the shots)' % (who, ', '.join(late)))


@functools.lru_cache(None)
def _font(name):
    """(the font, what it is called): a font file, a font of this Mac by name, else Blender's own"""
    import bpy
    paths = [os.path.expanduser(name)] + [os.path.join(os.path.expanduser(d), name + e) for d in FOLDERS for e in ('.ttf', '.otf', '.ttc')]; path = next((p for p in paths if os.path.isfile(p)), None)
    if path: return bpy.data.fonts.load(path, check_existing=True), os.path.splitext(os.path.basename(path))[0]
    own = os.path.join(bpy.utils.system_resource('DATAFILES', path='fonts') or '', 'Inter.woff2')
    print('previz kit: NOTE name tags: this machine has no font "%s": Blender\'s own takes its place' % name)
    return (bpy.data.fonts.load(own, check_existing=True), 'Inter') if os.path.isfile(own) else (None, 'Blender\'s own')


def _letters(tag):
    """(the tag as one flat mesh, at size 1, its middle and its foot at 0; its width; its height; the font's name)"""
    import bpy
    import numpy as np
    font, called = _font(tag['font']); pts, tris, mats = [], [], []; n = 0
    for text, size, y in [(tag['name'], 1.0, 0.0)] + ([('<%s>' % tag['second'], SECOND, -LINE)] if tag['second'] else []):
        for k, grow, back in ((1, RIM / size, -0.03), (0, 0.0, 0.0)):                     # (the edge behind the letters; as wide on both lines)
            c = bpy.data.curves.new('nametag', 'FONT'); c.body = text; c.align_x = 'CENTER'; c.offset = grow; c.resolution_u = 6
            if font: c.font = font
            o = bpy.data.objects.new('nametag', c); bpy.context.scene.collection.objects.link(o); me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles()
            v = np.array([q.co[:2] for q in me.vertices], float).reshape(-1, 2) * size + (0, y); t = [[i + n for i in q.vertices] for q in me.loop_triangles]
            pts += [(a, b, back) for a, b in v]; tris += t; mats += [k] * len(t); n += len(v); bpy.data.objects.remove(o); bpy.data.curves.remove(c)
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
    from .figures import FIGS, _body, _rig
    K = sys.modules['kit.talk']; out = []
    if FIGS[name].get('kind') == 'own':
        from .clips import points
        for f in frames:
            q = points(name, sec(f)); r = 0.6 * max(0.05, (q['top'] - q['chin']).length); v = [project(s_, sec(f), Vector(q['head']) + Vector((r * math.cos(i), r * math.sin(i), 0))) for i in range(6)]
            out.append((min(x[0] for x in v), max(x[0] for x in v), project(s_, sec(f), q['top'])[1], min(x[2] for x in v)))
        return out
    arm = FIGS[name]['arm']; P = _body(arm); hi = K.head_box(P)[3]; pts = [(w, (p[0], p[1], hi) if w == 'top' else p) for w, p in K._head_points(P)]; inv = arm.data.bones['head'].matrix_local.inverted()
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
    out = []; tags = [t for t in _tags() if t['who'] in FIGS]
    @functools.lru_cache(None)
    def heads(i, n, frames): return _heads(SHOTS[i], n, frames)
    @functools.lru_cache(None)
    def limbs(i, n, frames): return _arms(SHOTS[i], n, frames)
    for t in tags:
        me, wide, high, font = _letters(t); [me.materials.append(_paint('nametag-%s-%s' % (t['who'], k), t[k])) for k in ('colour', 'edge')]; done, no = [], []
        for lab, i, t0, t1 in PLAN:
            s_ = SHOTS[i]
            if t['who'] not in s_['in_frame']: continue
            cuts = [(v['first'], v['last'] + 1, v['on']) for v in (s_.get('follow') or {}).get('views', ())] or [(F(t0), max(F(t0) + 1, F(t1)), None)]       # (camera_style(): each view a cut of its own)
            for a, b, on in cuts:
                if on is not None and t['who'] not in on: continue
                frames = range(a, b); H = heads(i, t['who'], frames); near = min(h[3] for h in H); ratio = S.aspect[0] / S.aspect[1]
                others = [[h[:3] for h in heads(i, n, frames)] for n in (on if on is not None else s_['in_frame']) if n != t['who'] and n in FIGS]
                got, why = lay([h[:3] for h in H], others, SIZE * wide / ratio, SIZE * high) if near > 0.05 else (None, 'its head is behind the lens')
                if not got: no.append(dict(shot=lab, first=a, last=b - 1, why=why)); continue
                k, at = got; near_ = [n for n in (on if on is not None else s_['in_frame']) if n in FIGS]; arms = [sum(q, []) for q in zip(*(limbs(i, n, frames) for n in near_))]
                far = before(at, k * SIZE * wide / ratio, k * SIZE * high, arms, [_sharp(s_, sec(f)) for f in frames]); o = bpy.data.objects.new('nametag-%s-%s' % (t['who'], lab), me); S.sc.collection.objects.link(o); o.parent = s_['obj']; o['hh_tag'] = t['who']; o.visible_shadow = False
                for f, (x, y), d in zip(frames, at, far):
                    diag = cam_state(s_, sec(f))[4]; h_ = 2 * d * math.tan(math.radians(vfov(diag) / 2)); w_ = 2 * d * math.tan(math.radians(hfov(diag) / 2)); o.location = ((x - 0.5) * w_, (0.5 - y) * h_, -d); o.scale = (k * SIZE * h_,) * 3
                    o.keyframe_insert('location', frame=f); o.keyframe_insert('scale', frame=f)
                for f, hidden in ((0, True), (a, False), (b, True)): o.hide_render = hidden; o.hide_viewport = False; o.keyframe_insert('hide_render', frame=f)
                set_interp(o, 'CONSTANT'); done.append(dict(shot=lab, first=a, last=b - 1, size=round(k, 2)))
        out.append(dict(who=t['who'], name=t['name'], second=t['second'], font=font, shown=done, left_out=no)); listed = lambda q: ', '.join(dict.fromkeys(x['shot'] for x in q))
        print('previz kit: name tag "%s"%s over %s, in %s: %s%s' % (t['name'], ' <%s>' % t['second'] if t['second'] else '', t['who'], font, 'shot ' + listed(done) if done else 'in no shot',
              '; left out of %s' % '; '.join('shot %s (%s)' % (x['shot'], x['why']) for x in no) if no else ''))
    if tags: clear_probes()
    return out
