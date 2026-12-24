"""The beauty run: a scene script rendered with the film's characters, --beauty draft (480p) or final (1080p). It has its own
folder, previz/<G>/beauty/, so nothing it writes is ever taken for a previz:
    <G>-beauty-<n>.mp4, .json   the render and its record: the previz take json's shape, and a "beauty" block (record())
    <G>-beauty.blend, <G>-facts.json, check/    the scene as rendered, its facts, --check's and --mannequin's stills
The previz's own files (its takes, facts, .blend, boards, plates and the generation's shots file) are never touched.

The call points. run() (kit/output.py) calls prepare() once in a beauty run that renders: after the cameras are made and the
rigs are baked, before the first picture. prepare() sets the size and the samples, then calls these three in this order:

    kit/backdrop.py  apply(B) -> dict or None    what stands behind the character
    kit/style.py     apply(B) -> dict or None    the style's materials, outline, lights and colour: "the look"
    kit/faces.py     apply(B) -> dict or None    the mouth and the blinks

Each works on the scene as built (S.sc, S.film; the shots and the cut in cameras.SHOTS and PLAN) and may move the scene's
frame. What it returns is written in the record as it is (so: plain JSON), as background, look and lipsync; None says it did
nothing. It refuses by raising Refused('<one plain line>'): the run stops there, nothing rendered.
B, the one argument:
    level       'draft' or 'final'
    style       the film's frozen style, complete (tools/blender/style.py load(): materials, lighting, render, face ...)
    size        (width, height) in pixels, and samples, both already set on the scene
    gen, folder the scene's id and its generation folder (the cue files are in <folder>/blender/)
    fps, frames the clock: frame 1 is 0 s (core.F(t), core.sec(f))
    lines       the spoken lines, by start: [{who, text, t: [t0, t1]}] in seconds (and id when the script gives one)
    models      {tag: {cid, version, rig, dir, data, meshes}}: each character in the scene, dir its version's folder, data its
                model.json, meshes its objects (those with o['hh_face'] are the face: 'mouth' the card, 'lids' the eyelids)
    background, look, lipsync   what the call points before this one returned
One agreement between two of them: a background that should light the scene returns 'light': {'compass': degrees, 'rgb':
[r, g, b]}, where its light comes FROM (0 east, 90 north, as sun()'s) and its colour (linear, 0 to 1); the look reads it.

After the three, nothing grey may be left: an object that would render with one of the kit's greys on it, or with no material,
is refused by name (grey_left()). Plain Python outside Blender but for what touches the scene: tools/previz/test_beauty.py."""
import json, os, re, shutil, subprocess
from types import SimpleNamespace
from . import cast

SHORT_SIDE = {'draft': 480, 'final': 1080}
PREVIZ_ONLY = ('--panels', '--plate', '--shots-file', '--grey')      # what these make is the previz's
NO_LIPSYNC = {'mode': 'none', 'cues': []}                            # record_sent.py's shape
SOLID = ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META')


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
    B.background = set_background(B); B.look = set_look(B); B.lipsync = set_faces(B)
    for k, v in (('background', B.background), ('look', B.look), ('lipsync', B.lipsync)):    # before the render, not after it
        try: json.dumps(v)
        except (TypeError, ValueError) as e: raise Refused('the %s cannot be written in the record: %s' % (k, e))


def prepare(lines):
    """the beauty run's own work between the build and the first picture (see the module doc); returns B"""
    from .core import S, arg
    level = cast.beauty(); style = film_style(S.film_dir)
    S.res = int(arg('--res', SHORT_SIDE[level])); S.samples = int(arg('--samples', style['render']['samples_' + level]))
    w, h = S.film.size(S.res); S.sc.render.resolution_x = w; S.sc.render.resolution_y = h; S.sc.eevee.taa_render_samples = S.samples
    B = SimpleNamespace(level=level, style=style, size=(w, h), samples=S.samples, gen=S.gen, folder=S.film.generation_dir(S.gen),
                        fps=S.fps, frames=S.nf, lines=lines, models=models(), background=None, look=None, lipsync=None)
    print('previz kit: beauty %s: %dx%d, %d samples, style %s v%d, %s' % (level, w, h, S.samples, style['id'], style['version'],
          ', '.join('%s %s v%d' % (t, m['cid'], m['version']) for t, m in B.models.items()) or 'no model'))
    put_on(B)
    left = grey_left(S.sc.objects, S.nf)
    if left:
        raise Refused('grey stand-ins would show in the beauty render, so nothing is rendered:\n%s\nPin a figure\'s model in '
                      'blender/cast.json; give the rest a material of its own, hide it or leave it out' % grey_lines(left))
    return B


def renders(o, frames):
    """whether an object renders at some frame of the take (its hide_render, keyed or not)"""
    from .core import fcurve
    fc = fcurve(o, 'hide_render')
    if fc is None or fc.mute: return not o.hide_render
    return any(fc.evaluate(f) < 0.5 for f in range(1, frames + 1))


def grey_left(objects, frames):
    """the objects that would render grey: one of the kit's greys on them (core.grey() marks them kit_grey), or no material"""
    out = []
    for o in objects:
        if o.type not in SOLID: continue
        mats = [sl.material for sl in o.material_slots if sl.material is not None]
        if (not mats or any(m.get('kit_grey') for m in mats)) and renders(o, frames): out.append(o)
    return out


def grey_lines(left, most=4):
    """grey_left()'s objects by name, a line for each thing they belong to (a figure, a prop, a chair), the first few of its parts"""
    whole = {}
    for o in left:
        top = o
        while top.parent is not None: top = top.parent
        whole.setdefault(top.name, []).append(o.name)
    rest = lambda n: ' and %d more' % (n - most) if n > most else ''
    return '\n'.join('  %s' % top if names == [top] else '  %s: %s%s' % (top, ', '.join(names[:most]), rest(len(names))) for top, names in whole.items())


def record(B, render_s):
    """the take json's "beauty" block; style, cast, samples and lipsync are in the shape record_sent.py takes (its --settings)"""
    return dict(level=B.level, style=dict(id=B.style['id'], version=B.style['version']),
                cast={t: dict(cid=m['cid'], version=m['version'], rig=m['rig']) for t, m in B.models.items()},
                background=B.background, look=B.look, lipsync=B.lipsync or dict(NO_LIPSYNC), samples=B.samples, size=list(B.size),
                render_s=round(render_s, 1))


def claim(d, gen):
    """(n, its frames folder, made): the next beauty number in folder d, past every render there and every run still at work"""
    used = [int(m.group(1)) for x in os.listdir(d) for m in [re.fullmatch(r'(?:%s-beauty-|frames-)(\d+)(?:\..+)?' % re.escape(gen), x)] if m]
    n = max(used, default=0) + 1
    while True:
        fd = os.path.join(d, 'frames-%d' % n)
        try: os.mkdir(fd); return n, fd
        except FileExistsError: n += 1


def encode(frames, fps, mp4):
    """the frames as mp4 (H.264, BT.709 and marked so, for a player to show the colours as rendered), written whole; the
    frames are deleted"""
    part = mp4[:-4] + '.part.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', str(fps), '-i', os.path.join(frames, 'f%04d.png'),
                    '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-crf', '18', '-colorspace', 'bt709',
                    '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', part], check=True)
    os.replace(part, mp4); shutil.rmtree(frames)
