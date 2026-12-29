"""The beauty run: a scene script rendered with the film's characters, --beauty draft (480p) or final (1080p). It has its own
folder, previz/<G>/beauty/, so nothing it writes is ever taken for a previz:
    <G>-beauty-<n>.mp4, .json   the render and its record: the previz take json's shape, and a "beauty" block (record())
    <G>-beauty-<n>.blend        the scene a final was rendered from (the drafts share <G>-beauty-draft.blend)
    <G>-facts.json, check/      the scene's facts, --check's and --mannequin's stills
The previz's own files (its takes, facts, .blend, boards, plates and the generation's shots file) are never touched.

The call points. run() (kit/output.py) calls prepare() once in a beauty run that renders: after the cameras are made and the
rigs are baked, before the first picture. prepare() sets the size and the samples, then calls these three in this order:

    kit/backdrop.py  apply(B) -> dict or None    what stands behind the character (in a place: kit/places.py around(B))
    kit/style.py     apply(B) -> dict or None    the style's materials, outline, lights and colour: "the look"
    kit/faces.py     apply(B) -> dict or None    the mouth and the blinks

Each works on the scene as built (S.sc, S.film; the shots and the cut in cameras.SHOTS and PLAN) and may move the scene's
frame. What it returns is written in the record as it is (so: plain JSON), as background, look and lipsync; None says it did
nothing. It refuses by raising Refused('<one plain line>'): the run stops there, nothing rendered.
The three files must import without Blender (the offline tests import them): import bpy inside the functions.
B, the one argument:
    level       'draft' or 'final'
    style       the film's frozen style, complete (tools/blender/style.py load(): materials, lighting, render, face ...)
    size        (width, height) in pixels, and samples, both already set on the scene
    gen, folder the scene's id and its generation folder (the cue files are in <folder>/blender/)
    fps, frames the clock: frame 1 is 0 s (core.F(t), core.sec(f))
    lines       the spoken lines, by start: [{who, text, t: [t0, t1]}] in seconds (and id when the script gives one)
    models      {tag: {cid, version, rig, dir, data, meshes}}: each character in the scene, dir its version's folder, data its
                model.json, meshes its objects (those with o['hh_face'] are the face: 'mouth' the card, 'lids' the eyelids)
                Two tags may pin the same model: what is done to one's materials or keys is done per object, or on copies
    background, look, lipsync   what the call points before this one returned
lipsync is {'mode': open_close | shapes | visemes | none, 'cues': [the cue files read, film-relative paths]}, as
tools/takes/record_sent.py takes it; None is written as mode none.
An exposure of a shot's own (shot(exposure=)) is keyed on the scene at every cut (cameras.shot_plan()), so it overrides one
the look sets: the look adds to those keys, or refuses.
One agreement between two of them: a background that should light the scene returns 'light', which the look reads: {'compass':
degrees, where its light comes FROM (0 east, 90 north, as sun()'s); 'rgb': [r, g, b], that light's colour; 'fill': [r, g, b],
the colour of the light from all round; 'behind': how bright it is behind the head}, all linear, 0 to 1.

After the three, nothing grey may be left: what would render with one of the kit's greys on its faces, or with faces of no
material (an empty slot too), is refused by name (grey_left()), instanced or not. A slot no face uses doesn't count, nor
does a grey painted another colour. Plain Python outside Blender but for what touches the scene: tools/previz/test_beauty.py."""
import json, os, re, shutil, subprocess
from types import SimpleNamespace
from . import cast

SHORT_SIDE = {'draft': 480, 'final': 1080}
PREVIZ_ONLY = ('--panels', '--plate', '--shots-file', '--grey')      # what these make is the previz's
NO_LIPSYNC = {'mode': 'none', 'cues': []}                            # record_sent.py's shape
SOLID = ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META')            # what a mesh is made of


class Refused(Exception):
    """A beauty run that must not render: one plain line (or a few)"""


def check(argv, level):
    """setup()'s check of the command line argv, its --beauty read as level (cast.beauty()): the problem in one line, or None"""
    if not any(a == '--beauty' or a.startswith('--beauty=') for a in argv): return None
    if level not in SHORT_SIDE: return '--beauty takes draft or final (got %s)' % (level or 'nothing')
    bad = [f for f in PREVIZ_ONLY if f in argv]
    if bad: return 'a beauty run takes no %s: what that makes is the previz\'s' % ' or '.join(bad)
    return None


def out_dir():
    """where this run writes: previz/<G>/, a beauty run previz/<G>/beauty/ (made)"""
    from .core import S
    d = os.path.join(S.outdir, 'beauty') if cast.beauty() else S.outdir
    os.makedirs(d, exist_ok=True); return d


def film_style(folder):
    """the film's frozen style, complete; Refused without one (a film that is not a Blender film) or with problems"""
    styles = cast._model().styles
    try: return styles.load(None, film=folder)
    except styles.StyleError as e: raise Refused('a beauty run needs the film\'s style: %s' % e)


def models():
    """{tag: {cid, version, rig, dir, data, meshes}} of the figures whose pinned model stands in the scene"""
    from .core import S
    from .figures import FIGS
    out = {}
    for tag in FIGS:
        pin = cast.pinned(S.film, tag); meshes = [o for o in S.sc.objects if o.type == 'MESH' and o.get('character') == tag]
        if pin and meshes:
            out[tag] = dict(cid=pin['cid'], version=pin['version'], rig=cast.rig_kind(tag, pin), dir=pin['dir'], data=pin['data'], meshes=meshes)
    return out


def put_on(B):
    """the three call points, in their order, each one's answer put in B for the next"""
    # (each function from its module, never `from . import backdrop`: the kit gives a scene script the helper backdrop(), and
    # that name on the package is then the function, not the module)
    from .backdrop import apply as set_background
    from .style import apply as set_look
    from .faces import apply as set_faces
    from .places import around
    B.background = set_background(B) or around(B); B.look = set_look(B); B.lipsync = set_faces(B)
    for k, v in (('background', B.background), ('look', B.look), ('lipsync', B.lipsync)):    # before the render, not after it
        try: json.dumps(v)
        except (TypeError, ValueError) as e: raise Refused('the %s cannot be written in the record: %s' % (k, e))


def prepare(lines):
    """the beauty run's own work between the build and the first picture (see the module doc); returns B"""
    from .core import S, F, arg
    from .cameras import PLAN
    if S.location:
        raise Refused('a scene with a location\'s shared file cannot be a beauty run yet: location(\'%s\') brings its figures in grey, '
                      'pinned or not. Build the scene without location()' % S.location['lid'])
    level = cast.beauty(); style = film_style(S.film_dir)
    res = str(arg('--res', SHORT_SIDE[level])); samples = str(arg('--samples', style['render']['samples_' + level]))
    if not res.isdigit() or int(res) < 2 or int(res) % 2: raise Refused('--res is the short side in pixels, an even number (got %s)' % res)
    if not samples.isdigit() or int(samples) < 1: raise Refused('--samples is a whole number above 0 (got %s)' % samples)
    S.res, S.samples = int(res), int(samples)
    w, h = S.film.size(S.res); S.sc.render.resolution_x = w; S.sc.render.resolution_y = h; S.sc.eevee.taa_render_samples = S.samples
    B = SimpleNamespace(level=level, style=style, size=(w, h), samples=S.samples, gen=S.gen, folder=S.film.generation_dir(S.gen),
                        fps=S.fps, frames=S.nf, lines=lines, models=models(), background=None, look=None, lipsync=None)
    print('previz kit: beauty %s: %dx%d, %d samples, style %s v%d, %s' % (level, w, h, S.samples, style['id'], style['version'],
          ', '.join('%s %s v%d' % (t, m['cid'], m['version']) for t, m in B.models.items()) or 'no model'))
    put_on(B)
    left = grey_left(S.sc, S.nf, {min(max(f, 1), S.nf) for _, _, t0, t1 in PLAN for f in (F(t0), F(t1) - 1)})
    if left:
        raise Refused('grey stand-ins would show in the beauty render, so nothing is rendered:\n%s\nPin a figure\'s model in '
                      'blender/cast.json; give the rest a material of its own, hide it or leave it out' % grey_lines(left))
    return B


def in_picture(layer):
    """the objects of a view layer (its layer_collection) whose collections render: not excluded, nor with renders off"""
    if layer.collection.hide_render: return []
    return ([] if layer.exclude else list(layer.collection.objects)) + [o for c in layer.children for o in in_picture(c)]


def renders(o, scene, frames):
    """the first frame of the take an object renders at, None for never: its hide_render, keyed or not (by an NLA strip or a
    driver too)"""
    from .core import fcurve
    ad = o.animation_data
    if ad and (len(ad.nla_tracks) or any(d.data_path == 'hide_render' for d in ad.drivers)):
        for f in range(1, frames + 1):
            scene.frame_set(f)
            if not o.hide_render: return f
        return None
    fc = fcurve(o, 'hide_render')
    if fc is None or fc.mute: return None if o.hide_render else 1
    return next((f for f in range(1, frames + 1) if fc.evaluate(f) < 0.5), None)


def is_grey(m):
    """whether a material is a stand-in's: none at all, or one of the kit's greys (core.grey() marks them) still grey"""
    if m is None: return True
    if not m.get('kit_grey'): return False
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None or b.inputs['Base Color'].is_linked: return False
    rgb = list(b.inputs['Base Color'].default_value)[:3]
    return max(rgb) - min(rgb) < 1e-3                      # (a copy of grey() painted another colour is no stand-in)


def worn(o):
    """the materials an evaluated object shows, None for an empty slot or no slot: those its faces use; [] with no surface"""
    if o.type in ('CURVES', 'POINTCLOUD'): return (list(o.data.materials) or [None]) if len(o.data.points) else []
    if o.type not in SOLID: return []
    me = o.data if o.type == 'MESH' else o.to_mesh()       # (a curve's or a text's surface: none without thickness)
    try:
        if me is None: return []
        mats = list(me.materials)
        for i, sl in enumerate(o.material_slots):
            if sl.link == 'OBJECT' and i < len(mats): mats[i] = sl.material
        return [mats[min(i, len(mats) - 1)] if mats else None for i in sorted({f.material_index for f in me.polygons})]
    finally:
        if o.type != 'MESH': o.to_mesh_clear()


def grey_left(scene, frames, cuts):
    """[(object, name)] of what would render grey (is_grey()): an object, or what an object instances (by a collection, by
    particles, by geometry nodes). Looked at on the frames cuts (each shot's first and last) and on the first frame each
    object renders at: hidden, a curve has no surface yet and an instancer gives nothing"""
    import bpy
    shown = {o.name: o for vl in scene.view_layers if vl.use for o in in_picture(vl.layer_collection)}
    first = {n: renders(o, scene, frames) for n, o in shown.items()}
    shown = {n: o for n, o in shown.items() if first[n]}
    itself = lambda o: o.show_instancer_for_render or (o.instance_type == 'NONE' and not len(o.particle_systems))   # (else only its instances)
    nodes = [(m, m.show_viewport) for o in shown.values() for m in o.modifiers if m.type == 'NODES']
    out = {}
    def look(owner, o, name):
        if (owner.name, name) in out or (owner.name, name, o.type) in seen: return
        seen.add((owner.name, name, o.type))
        if any(is_grey(m) for m in worn(o)): out[owner.name, name] = (owner, name)
    try:
        for m, _ in nodes: m.show_viewport = m.show_render         # what is looked at is what renders
        for f in sorted(set(cuts) | {first[n] for n in shown}):
            scene.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); seen = set()
            for n, o in shown.items():
                if itself(o): look(o, o.evaluated_get(dg), n)
            for it in dg.object_instances:                  # (one object can give several kinds of surface: each comes here)
                owner = shown.get((it.parent if it.is_instance else it.object).original.name)
                if owner is None or not (it.is_instance or itself(owner)): continue
                src = it.object.original                    # (hidden, it still shows by particles and nodes, not by a collection)
                if it.is_instance and owner.instance_type == 'COLLECTION' and src.hide_render: continue
                look(owner, it.object, src.name)
    finally:
        for m, was in nodes: m.show_viewport = was
    return list(out.values())


def grey_lines(left, most=4):
    """grey_left()'s finds by name, a line for each thing they belong to (a figure, a prop, a chair), the first few of its parts"""
    whole = {}
    for o, name in left:
        while o.parent is not None: o = o.parent
        whole.setdefault(o.name, []).append(name)
    rest = lambda n: ' and %d more' % (n - most) if n > most else ''
    return '\n'.join('  %s' % top if names == [top] else '  %s: %s%s' % (top, ', '.join(names[:most]), rest(len(names))) for top, names in whole.items())


def record(B, render_s, blend):
    """the take json's "beauty" block; style, cast, samples, lipsync and blend (film-relative: blend_path()'s) are in the shape
    record_sent.py takes (its --settings)"""
    return dict(level=B.level, style=dict(id=B.style['id'], version=B.style['version']),
                cast={t: dict(cid=m['cid'], version=m['version'], rig=m['rig']) for t, m in B.models.items()},
                background=B.background, look=B.look, lipsync=B.lipsync or dict(NO_LIPSYNC), samples=B.samples, size=list(B.size),
                render_s=round(render_s, 1), blend=blend)


def mb(n): return '%.0f MB' % (n / 1e6) if n < 1e9 else '%.1f GB' % (n / 1e9)


def claim(d, B):
    """(n, its frames folder, made, its mp4): the next beauty number in folder d, past every render there and every run still
    at work. Says which frames other runs left there; Refused when the disk hasn't room for this one's (as large as
    pictures that do not compress)"""
    need, free = B.size[0] * B.size[1] * 3 * B.frames, shutil.disk_usage(d).free
    if free < need: raise Refused('the disk has %s free and %d frames can take %s: make room, then render' % (mb(free), B.frames, mb(need)))
    used = []
    for x in sorted(os.listdir(d)):
        m = re.fullmatch(r'(?:%s-beauty-|frames-)(\d+)(?:\..+)?' % re.escape(B.gen), x)
        if not m: continue
        used.append(int(m.group(1))); p = os.path.join(d, x)
        if os.path.isdir(p):
            print('previz kit: %s holds %s of frames, of a run that stopped or is still rendering: delete it when none is' % (
                p, mb(sum(e.stat().st_size for e in os.scandir(p)))))
    n = max(used, default=0) + 1
    while True:
        fd = os.path.join(d, 'frames-%d' % n)
        try: os.mkdir(fd); return n, fd, os.path.join(d, '%s-beauty-%d.mp4' % (B.gen, n))
        except FileExistsError: n += 1


def blend_path(mp4, B):
    """the scene as rendered: a final's own <G>-beauty-<n>.blend, which no later run replaces; the drafts share one"""
    return mp4[:-4] + '.blend' if B.level == 'final' else os.path.join(os.path.dirname(mp4), '%s-beauty-draft.blend' % B.gen)


def bad_frame(frames, n):
    """the first of the n frames that is missing or cut short (a PNG ends with its IEND chunk), in words; None when all are whole"""
    for f in range(1, n + 1):
        p = os.path.join(frames, 'f%04d.png' % f)
        if not os.path.isfile(p): return 'frame %d of %d is missing' % (f, n)
        with open(p, 'rb') as fh: fh.seek(max(0, os.path.getsize(p) - 12)); whole = fh.read() == b'\0\0\0\0IEND\xaeB`\x82'
        if not whole: return 'frame %d of %d is cut short' % (f, n)
    return None


def encode(frames, fps, n, out):
    """the n frames as an mp4 at out (H.264, BT.709 and marked so, for a player to show the colours as rendered); Refused
    when one is missing or damaged (a full disk cuts them short)"""
    bad = bad_frame(frames, n)
    if bad: raise Refused(bad)
    r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-xerror', '-framerate', str(fps), '-start_number', '1', '-i', os.path.join(frames, 'f%04d.png'),
                        '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-crf', '18', '-colorspace', 'bt709',
                        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', '-f', 'mp4', out],
                       capture_output=True, text=True)
    if r.returncode: raise Refused('ffmpeg could not make the mp4 (%s)' % ((r.stderr.strip().splitlines() or ['no reason given'])[-1]))
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-count_packets', '-show_entries', 'stream=nb_read_packets',
                        '-of', 'csv=p=0', out], capture_output=True, text=True)
    got = r.stdout.strip().strip(',')
    if got != str(n): raise Refused('the mp4 has %s of %d frames' % (got or 'none', n))


def finish(frames, mp4, data, B):
    """the take's end: the mp4 from its frames and its record beside it, both whole or neither, then the frames deleted.
    Refused, the frames kept, when anything fails"""
    js = mp4[:-4] + '.json'
    try:
        encode(frames, B.fps, B.frames, mp4 + '.part')
        with open(js + '.part', 'w') as fh: json.dump(data, fh, indent=1)
        os.replace(js + '.part', js); os.replace(mp4 + '.part', mp4)
    except (Refused, OSError) as e:
        for p in (mp4 + '.part', js + '.part'):
            if os.path.exists(p): os.remove(p)
        raise Refused('no take was made: %s. The disk has %s free; the frames are kept in %s' % (e, mb(shutil.disk_usage(frames).free), frames))
    try: shutil.rmtree(frames)
    except OSError as e: print('previz kit: WARN the take is whole, but its frames could not be deleted (%s): %s' % (e, frames))
