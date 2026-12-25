"""The look, read back: puts the style on a small scene of its own (two mannequins in one painted skin, a visor, a cut-out, a red
box, a lamp and a backdrop) and reads what it left there, settings, lights, nodes, materials and the outline as Blender
evaluates it (#17). Nothing is rendered, and no film or model is needed. A Blender script, run through the slot wrapper:
    .venv/bin/python tools/previz/blender_run.py tools/previz/style_check.py -- [--style cute]
Run it after a change to kit/style.py: test_style_look.py only has the rules that need no Blender, look_check.py judges a
character's stills. Prints STYLE CHECK ok <n>, or a line for each thing that is not as the style says and exits 1."""
import copy, json, math, os, shutil, sys, tempfile
from types import SimpleNamespace
HERE = os.path.dirname(os.path.abspath(__file__)); STUDIO = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
from kit import *
from kit import beauty, cast
from kit.core import S, ARGV, arg
from kit.cameras import PLAN
import numpy as np
look = sys.modules.get('kit.style') or __import__('kit.style', fromlist=['apply'])
bad, done = [], [0]


def check(what, ok, got=''):
    done[0] += 1
    if not ok: bad.append(what); print('STYLE CHECK %s: %s' % (what, got))
def near(a, b, most=1e-3): return all(abs(x - y) <= most for x, y in zip(np.ravel(a), np.ravel(b)))
def nodes(m, kind): return [n for n in m.node_tree.nodes if n.type == kind]


def picture(name, size, rgba):
    im = bpy.data.images.new(name, size, size, alpha=True); px = np.ones((size, size, 4), np.float32); px[:] = rgba; im.pixels.foreach_set(px.ravel()); im.update(); im.pack(); return im
def painted(name, image=None, rgb=(0.8, 0.5, 0.3), alpha=1.0, tint=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = nodes(m, 'BSDF_PRINCIPLED')[0]; p.inputs['Base Color'].default_value = (*rgb, 1); p.inputs['Alpha'].default_value = alpha; nt = m.node_tree
    if image:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = image; c = t.outputs['Color']
        if tint: x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = 1; nt.links.new(c, x.inputs[6]); x.inputs[7].default_value = (*tint, 1); c = x.outputs[2]
        nt.links.new(c, p.inputs['Base Color'])
    return m
def cutout(name, image):
    """a glTF's unlit cut-out as Blender brings it in: an emission mixed with a transparent shader by the image's alpha"""
    m = painted(name, image); nt = m.node_tree; nt.nodes.remove(nodes(m, 'BSDF_PRINCIPLED')[0]); em, tr, mx = (nt.nodes.new('ShaderNode' + n) for n in ('Emission', 'BsdfTransparent', 'MixShader')); t = nodes(m, 'TEX_IMAGE')[0]
    for a, b in ((t.outputs['Color'], em.inputs['Color']), (t.outputs['Alpha'], mx.inputs[0]), (tr.outputs[0], mx.inputs[1]), (em.outputs[0], mx.inputs[2]), (mx.outputs[0], nodes(m, 'OUTPUT_MATERIAL')[0].inputs[0])): nt.links.new(a, b)
    return m


def scene(style, light=None, faces=(270,), look_at=248, diag=40):
    """the scene, the style on it; returns (the look's record, what is in it by name, B)"""
    setup('CHECK', 1.0); at = lambda i: (0.9 * i, 0.0); figs = {}
    small, big = picture('small', 8, (0.93, 0.70, 0.55, 1)), picture('big', 2048, (0.93, 0.70, 0.55, 1)); skin = painted('skin', small, tint=(0.9, 0.9, 0.9)); T = SimpleNamespace(skin=skin, fine=painted('fine', big), visor=painted('visor', alpha=0.25), hair=cutout('hair', picture('hair', 8, (0.3, 0.2, 0.1, 0.0))), red=painted('red', rgb=(0.8, 0.05, 0.05)))
    for i, (tag, f) in enumerate(zip(('ANNA', 'BEN'), (*faces, 270))):
        a, _ = figure(tag, height=1.6); stand(a, 0.0, loc=at(i), facing=f); bpy.context.view_layer.update(); e = eyes_world(tag, 0.0)
        o = ell(tag + '-body', (e.x, e.y + 0.1, e.z), (0.12, 0.12, 0.15), skin, seg_=24); o.data.uv_layers.active or o.data.uv_layers.new(); o['character'] = tag; figs[tag] = o; hide_figure(tag, True)
        for part, m in (('fine', T.fine), ('visor', T.visor), ('hair', T.hair)) if i == 0 else ():
            x = ell('%s-%s' % (tag, part), (e.x, e.y + 0.1, e.z + (0.5 if part == 'fine' else 0.0)), (0.14, 0.14, 0.1), m, seg_=12); x.data.uv_layers.active or x.data.uv_layers.new(); x['character'] = tag; figs[part] = x
    T.box = box('red-box', (0.4, 0.3, 0.2), (0.2, 0.2, 0.2), T.red); T.behind = box('behind', (0, 3, 1), (9, 0.1, 9), painted('behind', rgb=(0.2, 0.6, 0.5))); T.behind['hh_backdrop'] = True; point('lamp', (0, 0, 2), 50)
    a = math.radians(look_at); d = 1.4; shot('1', 0, 1.0, diag, (d * math.cos(a), d * math.sin(a), 1.4), (0, 0, 1.4), in_frame=['ANNA'] if len(faces) == 1 else ['ANNA', 'BEN']); make_cameras(); shot_plan(); bpy.context.view_layer.update()
    models = {t: dict(cid='C01', version=1, rig='auto_weights', dir='', data=dict(height=1.6), meshes=[o for o in S.sc.objects if o.get('character') == t]) for t in ('ANNA', 'BEN')}
    B = SimpleNamespace(style=style, background=dict(light=light) if light else None, models=models); T.behind_was = T.behind.material_slots[0].material; n = len(T.behind_was.node_tree.nodes); rec = look.apply(B); T.behind_same = len(T.behind_was.node_tree.nodes) == n; return rec, T, figs


def look_tone(tag, o):
    return look.complexion(tag, look.posed([o]))


def shell_px(ink, body, short=1080):
    """how wide the ink stands past a body at its outline, in pixels of a frame whose short side is 1080: read off the evaluated shell"""
    from bpy_extras.object_utils import world_to_camera_view as w2c
    S.sc.frame_set(1); S.sc.camera = SHOTS[0]['obj']; S.sc.render.resolution_x, S.sc.render.resolution_y = S.film.size(short); dg = bpy.context.evaluated_depsgraph_get(); a, b = (o.evaluated_get(dg).to_mesh() for o in (body, ink)); c = S.sc.camera; got = []
    for v, w in zip(a.vertices, b.vertices):
        p, q = body.matrix_world @ v.co, ink.matrix_world @ w.co; n = (body.matrix_world.to_3x3() @ v.normal).normalized(); sight = (p - c.matrix_world.translation).normalized()
        if abs(n.dot(sight)) < 0.12: x, y = w2c(S.sc, c, p), w2c(S.sc, c, q); got.append(math.hypot((x.x - y.x) * S.sc.render.resolution_x, (x.y - y.y) * S.sc.render.resolution_y))
    return float(np.median(got)) if got else 0.0


def read(style, name):
    """one style on the scene, everything it says read back"""
    mt, li, r = style['materials'], style['lighting'], style['render']; rec, T, figs = scene(style); vs = S.sc.view_settings; say = lambda what: '%s: %s' % (name, what); toon = mt['shader'] == 'toon'; own = mt['shader'] == 'principled'
    check(say('the render settings'), (vs.view_transform, vs.look, round(S.sc.render.filter_size, 3), S.sc.render.use_motion_blur) == (r['view_transform'], r['look'], round(r['filter_px'], 3), r['motion_blur']), (vs.view_transform, vs.look, S.sc.render.filter_size, S.sc.render.use_motion_blur))
    a, b = (figs[t].material_slots[0].material for t in ('ANNA', 'BEN')); check(say('two characters, one skin: each its own copy'), len({a.name, b.name, T.skin.name}) == 3 and len(nodes(T.skin, 'HUE_SAT')) == 0, (a.name, b.name))
    for m, want in ((a, mt['texture_filter']), (figs['fine'].material_slots[0].material, 'Linear')): check(say('texture_filter on %s' % m.name), {n.interpolation for n in nodes(m, 'TEX_IMAGE')} == {want}, {n.interpolation for n in nodes(m, 'TEX_IMAGE')})
    for m in (a, T.red): check(say('saturation on %s' % m.name), own or near([n.inputs['Saturation'].default_value for n in nodes(m, 'HUE_SAT')] or [-1], [mt['saturation']]), [n.inputs['Saturation'].default_value for n in nodes(m, 'HUE_SAT')])
    check(say('the shader'), {'toon': len(nodes(a, 'SHADERTORGB')) == 1, 'flat': len(nodes(a, 'BSDF_DIFFUSE')) == 1 and not nodes(a, 'SHADERTORGB'), 'principled': not nodes(a, 'BSDF_DIFFUSE')}[mt['shader']], [n.type for n in a.node_tree.nodes])
    for t in ('ANNA', 'BEN'): check(say('light skin keeps its colour (%s)' % t), near(rec['characters'][t]['white'], (1, 1, 1)), rec['characters'][t]['white'])
    check(say('a face whose colour is read'), all(look_tone(t, figs[t]) is not None for t in ('ANNA', 'BEN')), 'none')
    check(say('the backdrop is left alone'), T.behind_same and T.behind.material_slots[0].material == T.behind_was, 'its material was changed')
    key = bpy.data.objects.get('look-key'); check(say('the sun\'s size'), near([math.degrees(key.data.angle)], [look.RIGS[li['rig']][li['shadows']]], 0.01), math.degrees(key.data.angle)); check(say('the script\'s lamp is out'), bpy.data.objects['lamp'].hide_render and rec['lights_off'] == ['lamp'], rec['lights_off'])
    if not own: hair = figs['hair'].material_slots[0].material; end = nodes(hair, 'OUTPUT_MATERIAL')[0].inputs[0].links[0].from_node; check(say('an unlit cut-out stays cut out'), end.type == 'MIX_SHADER' and end.inputs[0].links and end.inputs[0].links[0].from_socket.name == 'Alpha', end.type)
    ink = {o.name[:-4]: o for o in S.sc.objects if o.get('hh_ink')}; check(say('an outline only when it is on'), bool(ink) == mt['outline']['on'], sorted(ink))
    if ink:
        wide = shell_px(ink['ANNA-body'], figs['ANNA']); check(say('the outline\'s width'), abs(wide - mt['outline']['width_px']) < 0.2 * mt['outline']['width_px'], '%.2f px for %g' % (wide, mt['outline']['width_px']))
        em = nodes(ink['ANNA-body'].data.materials[0], 'EMISSION')[0]; check(say('the ink\'s colour'), near(em.inputs[0].default_value[:3], mt['outline']['color']), list(em.inputs[0].default_value))
        dg = bpy.context.evaluated_depsgraph_get(); check(say('no ink round a visor or a cut-out'), all(len(ink['ANNA-' + p].evaluated_get(dg).to_mesh().polygons) == 0 for p in ('visor', 'hair')), 'the shell has their faces')


def main():
    if bpy.app.background and not os.environ.get('PREVIZ_SLOT'): sys.exit('style_check: run it through the slot wrapper')
    scratch = os.path.join(STUDIO, 'scratch.nosync'); os.makedirs(scratch, exist_ok=True); film = tempfile.mkdtemp(prefix='style-check-', dir=scratch); os.makedirs(os.path.join(film, 'previz'))
    with open(os.path.join(film, 'previz', 'film.json'), 'w') as fh: json.dump(dict(title='Style check', ratio='9:16', fps=24, res=540, cast={'ANNA': {'height': 1.6}, 'BEN': {'height': 1.6}}), fh)
    ARGV[:] = ['--film', film, '--beauty', 'final']; styles = cast._model().styles
    def but(base, **keys):
        s = copy.deepcopy(base)
        for k, v in keys.items():
            *path, last = k.split('__'); at = s
            for p in path: at = at[p]
            at[last] = v
        return s
    try:
        for n in ([arg_style] if arg_style else ['cute', 'blocky']): read(styles.load(n), n)
        cute = styles.load('cute')
        read(but(cute, render__motion_blur=True, render__filter_px=0.7, render__view_transform='AgX', render__look='AgX - Punchy', lighting__shadows='hard', materials__saturation=0.4, materials__outline__width_px=6), 'changed')
        read(but(cute, materials__shader='principled', materials__texture_filter='Closest', materials__outline__on=False, lighting__rig='three_point'), 'principled')
        turned = lambda **k: (scene(cute, **k)[0]['key'], -bpy.data.objects['look-key'].matrix_world.to_3x3().col[2])
        for light, want in ((dict(compass=199.0), 270 - look.MOST), (dict(compass=300.0), 300)):      # (from the backdrop: brought to the face, or near enough as it is)
            k, _ = turned(light=light); sun_ = bpy.data.objects['look-key']; v = sun_.matrix_world.to_3x3().col[2]; at = math.degrees(math.atan2(v.y, v.x)) % 360
            check('the key, asked from %g' % light['compass'], abs(look.between(at, want)) < 1 and not k['far'], '%.0f, not %g; %s' % (at, want, k['far']))
        check('36 degrees at the most', look.MOST == 36, look.MOST)
        k, _ = turned(faces=(0, 180), look_at=90 + 180); v = bpy.data.objects['look-key'].matrix_world.to_3x3().col[2]; at = math.degrees(math.atan2(v.y, v.x)) % 360
        check('two who face each other are lit alike, and told of', abs(look.between(at, 270)) < 1 and [f['degrees'] for f in k['far']] == [90, 90], (round(at), k['far']))
        try: scene(but(cute, render__view_transform='AgX', render__look='AgX - Vivid')); said = 'nothing'
        except beauty.Refused as e: said = str(e)
        check('an unknown look is refused by name', 'AgX - Vivid' in said, said)
    finally: shutil.rmtree(film, ignore_errors=True)
    print('STYLE CHECK ok %d' % done[0] if not bad else 'STYLE CHECK fail: %d of %d' % (len(bad), done[0])); sys.exit(1 if bad else 0)


arg_style = arg('--style')
if __name__ == '__main__': main()
