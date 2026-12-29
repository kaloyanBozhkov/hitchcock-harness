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
from kit import beauty, cast, stills
from kit.core import S, ARGV, arg
from kit.cameras import PLAN
import numpy as np
sys.path.insert(0, os.path.join(STUDIO, 'tools', 'blender')); import mouths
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
def holes(name, size, share):
    """a picture whose top rows, that share of it, are clear"""
    im = picture(name, size, (0.93, 0.70, 0.55, 1)); px = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(size, size, 4); px[size - round(size * share):, :, 3] = 0; im.pixels.foreach_set(px.ravel()); im.update(); im.pack(); return im
def mouths_atlas(art='smooth'):
    """two of face.py's own mouth images, a closed and an open one, over a chin nearly as red as the tongue"""
    px = np.concatenate([mouths.draw(n, art, (0.88, 0.53, 0.35), (0.12, 0.08, 0.10)) for n in (('closed', 'open') if art == 'pixel' else 'xd')], axis=1)[::-1].astype(np.float32); im = bpy.data.images.new('mouths', px.shape[1], px.shape[0], alpha=True); im.pixels.foreach_set(px.ravel()); im.update(); im.pack(); return im
def face_card(name, part, spots, size, on, atlas, body):
    """a face mesh as tools/blender/face.py builds it, small: a grid of 12 x 6 quads at each spot (x, z), laid on the surface y = on(x, z)"""
    co, quads, uv = [], [], []; at = lambda r, c: r * 13 + c
    for k, (x, z) in enumerate(spots):
        n = len(co); co += [(x + size[0] * (c / 12 - 0.5), on(x + size[0] * (c / 12 - 0.5), z + size[1] * (r / 6 - 0.5)) - 0.001, z + size[1] * (r / 6 - 0.5)) for r in range(7) for c in range(13)]
        for r in range(6):
            for c in range(12): q = (at(r, c), at(r, c + 1), at(r + 1, c + 1), at(r + 1, c)); quads.append([n + i for i in q]); uv += [((k + (i % 13) / 12) / 2, (i // 13) / 6) for i in q]
    me = bpy.data.meshes.new(name); me.from_pydata(co, [], quads); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.ravel(uv)); me.polygons.foreach_set('use_smooth', [True] * len(quads)); me.materials.append(painted(name, atlas)); t = nodes(me.materials[0], 'TEX_IMAGE')[0]
    me.materials[0].node_tree.links.new(t.outputs['Alpha'], nodes(me.materials[0], 'BSDF_PRINCIPLED')[0].inputs['Alpha']); o = bpy.data.objects.new(name, me); S.sc.collection.objects.link(o); o['hh_face'], o['character'] = part, body['character']
    if part == 'mouth': o['hh_images'], o['hh_mouth'] = ['x', 'open'], 0
    else:
        o['hh_blink'] = 0; o.shape_key_add(name='Basis'); key = o.shape_key_add(name='closed'); hid = np.tile((co[0][0], on(0, 0) + 0.1, co[0][2]), (len(co), 1)).ravel(); me.shape_keys.key_blocks['Basis'].data.foreach_set('co', hid); me.vertices.foreach_set('co', hid)
        d = key.driver_add('value').driver; d.type = 'AVERAGE'; v = d.variables.new(); v.type = 'SINGLE_PROP'; v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = 'OBJECT', o, '["hh_blink"]'
    return o
def brow_card(name, spots, on, body):
    """two drawn brows as face.py's: hidden at the basis, a key a pose, laid where nothing of the look has been yet"""
    poses = {'own': 0.0, 'happy': 0.004}; co = {k: [(x + s * 0.026, on(x, z) - 0.03, z + up + t * 0.004) for x, z in spots for t in (-1, 1) for s in (-1, 0, 1)] for k, up in poses.items()}; quads = [(6 * k + i, 6 * k + i + 1, 6 * k + i + 4, 6 * k + i + 3) for k in range(2) for i in range(2)]
    me = bpy.data.meshes.new(name); hid = [(spots[0][0], on(*spots[0]) + 0.1, spots[0][1])] * 12; me.from_pydata(co['own'], [], quads); me.uv_layers.new(name='UVMap').data.foreach_set('uv', [v for q in quads for i in q for v in ((i % 3) / 2, (i % 6) // 3)]); me.materials.append(painted(name, picture('brown', 4, (0.4, 0.2, 0.1, 1))))
    o = bpy.data.objects.new(name, me); S.sc.collection.objects.link(o); o['hh_face'], o['character'] = 'brows', body['character']; o.shape_key_add(name='Basis').data.foreach_set('co', np.ravel(hid)); me.vertices.foreach_set('co', np.ravel(hid))
    for k, c in co.items(): o.shape_key_add(name=k).data.foreach_set('co', np.ravel(c))
    return o
def cutout(name, image):
    """a glTF's unlit cut-out as Blender brings it in: an emission mixed with a transparent shader by the image's alpha"""
    m = painted(name, image); nt = m.node_tree; nt.nodes.remove(nodes(m, 'BSDF_PRINCIPLED')[0]); em, tr, mx = (nt.nodes.new('ShaderNode' + n) for n in ('Emission', 'BsdfTransparent', 'MixShader')); t = nodes(m, 'TEX_IMAGE')[0]
    for a, b in ((t.outputs['Color'], em.inputs['Color']), (t.outputs['Alpha'], mx.inputs[0]), (tr.outputs[0], mx.inputs[1]), (em.outputs[0], mx.inputs[2]), (mx.outputs[0], nodes(m, 'OUTPUT_MATERIAL')[0].inputs[0])): nt.links.new(a, b)
    return m


def scene(style, light=None, faces=(270,), look_at=248, diag=40, face=False, sticks=False, hide=None):
    """the scene, the style on it; returns (the look's record, what is in it by name, B). hide(the objects by name, all of ANNA's): what comes off before the
    look goes on; her body is the last of her meshes then"""
    setup('CHECK', 1.0); at = lambda i: (0.9 * i, 0.0); figs = {}
    small, big = picture('small', 8, (0.93, 0.70, 0.55, 1)), picture('big', 2048, (0.93, 0.70, 0.55, 1)); skin = painted('skin', small, tint=(0.9, 0.9, 0.9)); T = SimpleNamespace(skin=skin, fine=painted('fine', big), visor=painted('visor', alpha=0.25), hair=cutout('hair', picture('hair', 8, (0.3, 0.2, 0.1, 0.0))), red=painted('red', rgb=(0.8, 0.05, 0.05)), torn=painted('torn', holes('torn', 100, 0.01)), cloth=painted('cloth', picture('cloth', 8, (0.99, 0.85, 0.64, 1)))); nt = T.torn.node_tree; nt.links.new(nodes(T.torn, 'TEX_IMAGE')[0].outputs['Alpha'], nodes(T.torn, 'BSDF_PRINCIPLED')[0].inputs['Alpha'])
    T.unlit = painted('eye-unlit', rgb=(0, 0, 0)); p = nodes(T.unlit, 'BSDF_PRINCIPLED')[0]; p.inputs['Emission Color'].default_value = (0.4, 0.2, 0.05, 1); p.inputs['Emission Strength'].default_value = 1
    for i, (tag, f) in enumerate(zip(('ANNA', 'BEN'), (*faces, 270))):
        a, _ = figure(tag, height=1.6); stand(a, 0.0, loc=at(i), facing=f); bpy.context.view_layer.update(); e = eyes_world(tag, 0.0)
        o = ell(tag + '-body', (e.x, e.y + 0.1, e.z), (0.12, 0.12, 0.15), skin, seg_=160 if face and i == 0 else 48); o.data.uv_layers.active or o.data.uv_layers.new(); o['character'] = tag; figs[tag] = o; hide_figure(tag, True)
        for part, m in (('fine', T.fine), ('visor', T.visor), ('hair', T.hair), ('torn', T.torn)) if i == 0 else (('cloth', T.cloth), ('unlit', T.unlit)):
            x = ell('%s-%s' % (tag, part), (e.x, e.y + 0.1, e.z + {'fine': 0.5, 'torn': 0.8, 'cloth': -0.4}.get(part, 0.0)), (0.14, 0.14, 0.1), m, seg_=12); x['character'] = tag; figs[part] = x; uv = x.data.uv_layers.active or x.data.uv_layers.new()
            for l in x.data.loops if part != 'unlit' else (): v = x.data.vertices[l.vertex_index].co; uv.data[l.index].uv = (0.5, min(0.999, max(0.001, (v.z - e.z - {'fine': 0.5, 'torn': 0.8, 'cloth': -0.4}.get(part, 0.0) + 0.1) / 0.2)))
        for part, r_ in (('line', (0.004, 0.004, 0.2)), ('ink', (0.01, 0.01, 0.01))) if i == 0 and sticks else ():        # a drawn character's own black parts, by their material's name
            x = ell('%s-%s' % (tag, part), (e.x + 0.25, e.y, e.z), r_, painted(part, rgb=(0.01, 0.01, 0.01)), seg_=24); x['character'] = tag; figs[part] = x
        if i == 0 and face:         # two moulded eyes 8 mm proud, a mouth card and lids
            T.eyes = [(e.x - 0.045, e.z + 0.02), (e.x + 0.045, e.z + 0.02)]; on = lambda x, z, e=e: e.y + 0.1 - 0.12 * math.sqrt(max(0.0, 1 - ((x - e.x) / 0.12) ** 2 - ((z - e.z) / 0.15) ** 2)); T.on = on
            for v in o.data.vertices: v.co.y -= 0.008 * max((max(0.0, 1 - (math.hypot(v.co.x - x_, v.co.z - z_) / 0.017) ** 4) for x_, z_ in T.eyes), default=0.0) if v.co.y < e.y + 0.1 else 0.0
            import bmesh; from mathutils import Matrix; bm = bmesh.new(); bm.from_mesh(o.data); n = len(bm.faces); o.data.materials.append(painted('brow', rgb=(0.05, 0.03, 0.02)))
            for x_, z_ in T.eyes: bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=48, radius=1, matrix=Matrix.Translation((x_, on(x_, z_ + 0.032) - 0.012, z_ + 0.032)) @ Matrix.Diagonal((0.026, 0.02, 0.006, 1)))
            for f in list(bm.faces)[n:]: f.material_index = len(o.data.materials) - 1            # a finely made brow right over each eye, that stands out
            bm.to_mesh(o.data); bm.free()
            T.mouth = face_card(tag + '-mouth', 'mouth', [(e.x, e.z - 0.06)], (0.05, 0.025), on, mouths_atlas('pixel' if face == 'pixel' else 'smooth'), o); T.cover = face_card(tag + '-cover', 'cover', [(x, z + 0.032) for x, z in T.eyes], (0.075, 0.03), lambda x, z: on(x, z) - 0.03, picture('cover', 32, (0.84, 0.63, 0.5, 1)), o); T.brows = brow_card(tag + '-brows', [(x, z + 0.032) for x, z in T.eyes], on, o); T.lids = face_card(tag + '-lids', 'lids', T.eyes, (0.043, 0.043), lambda x, z: on(x, z) - 0.009, picture('lids', 32, (0.84, 0.63, 0.5, 1)), o)
            if face == 'slit': T.lids['hh_eye'] = [0.2, 0.2]            # lids five times as wide as their eyes
    for o in (T.mouth, T.lids, T.cover) if face == 'pixel' else (): nodes(o.material_slots[0].material, 'TEX_IMAGE')[0].interpolation = 'Closest'       # (as face.py makes a blocky character's)
    T.box = box('red-box', (0.4, 0.3, 0.2), (0.2, 0.2, 0.2), T.red); T.behind = box('behind', (0, 3, 1), (9, 0.1, 9), painted('behind', rgb=(0.2, 0.6, 0.5))); T.behind['hh_backdrop'] = True; point('lamp', (0, 0, 2), 50)
    a = math.radians(look_at); d = 1.4; shot('1', 0, 1.0, diag, (d * math.cos(a), d * math.sin(a), 1.4), (0, 0, 1.4), in_frame=['ANNA'] if len(faces) == 1 else ['ANNA', 'BEN']); make_cameras(); shot_plan(); bpy.context.view_layer.update()
    models = {t: dict(cid='C01', version=1, rig='auto_weights', dir='', data=dict(height=1.6), meshes=[o for o in S.sc.objects if o.get('character') == t]) for t in ('ANNA', 'BEN')}
    if hide: models['ANNA']['meshes'].reverse(); hide(figs, models['ANNA']['meshes'])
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
    white = {t: rec['characters'][t]['white'] for t in ('ANNA', 'BEN')}; check(say('light skin keeps its colour'), near(white['ANNA'], (1, 1, 1)), white['ANNA'])
    if not own:
        put = [list(n.inputs[7].default_value)[:3] for n in nodes(b, 'MIX') if n.blend_type == 'MULTIPLY']; check(say('cream cloth is balanced, on the material too'), white['BEN'][2] > 1.05 and any(near(x, white['BEN']) for x in put), (white['BEN'], put))
    lighting(style, say, rec, a)
    check(say('a face whose colour is read'), all(look_tone(t, figs[t]) is not None for t in ('ANNA', 'BEN')), 'none')
    check(say('the backdrop is left alone'), T.behind_same and T.behind.material_slots[0].material == T.behind_was, 'its material was changed')
    key = bpy.data.objects.get('look-key'); check(say('the sun\'s size'), near([math.degrees(key.data.angle)], [look.RIGS[li['rig']][li['shadows']]], 0.01), math.degrees(key.data.angle)); check(say('the script\'s lamp is out'), bpy.data.objects['lamp'].hide_render and rec['lights_off'] == ['lamp'], rec['lights_off'])
    if not own: hair = figs['hair'].material_slots[0].material; end = nodes(hair, 'OUTPUT_MATERIAL')[0].inputs[0].links[0].from_node; ways = [end.inputs[i].links[0].from_node.type if end.type == 'MIX_SHADER' and end.inputs[i].links else None for i in (1, 2)]
    if not own: got = look.base(hair); check(say('an unlit material\'s colour is its picture\'s, with the look on it too'), got is not None and look.colour_of(got[0])[0] is not None and look.colour_of(got[0])[0].name.startswith('hair'), 'it reads the look\'s own white')
    if not own: check(say('an unlit cut-out stays cut out, where its picture is clear'), end.type == 'MIX_SHADER' and end.inputs[0].links and end.inputs[0].links[0].from_socket.name == 'Alpha' and ways[0] == 'BSDF_TRANSPARENT' != ways[1], (end.type, ways))
    eye = figs['unlit'].material_slots[0].material; check(say('a part drawn without light stays as drawn, and is told of'), own or (nodes(eye, 'BSDF_PRINCIPLED') and not nodes(eye, 'BSDF_DIFFUSE') and near(nodes(eye, 'BSDF_PRINCIPLED')[0].inputs['Emission Color'].default_value[:3], (0.4, 0.2, 0.05)) and [n.split('.')[0] for n in rec['characters']['BEN'].get('unlit', ())] == ['eye-unlit']), ([n.type for n in eye.node_tree.nodes], rec['characters']['BEN']))
    at = figs['unlit'].matrix_world @ figs['unlit'].data.vertices[0].co; check(say('what is drawn without light is no skin, the face is'), look.Skin(figs['unlit']).unlit_at(at) and not look.Skin(figs['ANNA']).unlit_at(at), 'mixed up')
    slot = figs['BEN'].material_slots[0]; was = slot.material; flat = lambda: (lambda met: stills.unlit(met, look.tone_of(met)))(look.face_seen('BEN', look.posed([figs['BEN']]))); lit = flat(); slot.material = eye; all_flat = flat(); slot.material = was
    check(say('a face wholly drawn without light is told from a lit one'), all_flat and not lit, (all_flat, lit))
    ink = {o.name[:-4]: o for o in S.sc.objects if o.get('hh_ink')}; check(say('an outline only when it is on'), bool(ink) == mt['outline']['on'], sorted(ink))
    if ink:
        wide = shell_px(ink['ANNA-body'], figs['ANNA']); check(say('the outline\'s width'), abs(wide - mt['outline']['width_px']) < 0.2 * mt['outline']['width_px'], '%.2f px for %g' % (wide, mt['outline']['width_px']))
        em = nodes(ink['ANNA-body'].data.materials[0], 'EMISSION')[0]; check(say('the ink\'s colour'), near(em.inputs[0].default_value[:3], mt['outline']['color']), list(em.inputs[0].default_value))
        dg = bpy.context.evaluated_depsgraph_get(); check(say('no ink round a visor or a cut-out'), all(len(ink['ANNA-' + p].evaluated_get(dg).to_mesh().polygons) == 0 for p in ('visor', 'hair')), 'the shell has their faces')
        n, all_ = len(ink['ANNA-torn'].evaluated_get(dg).to_mesh().polygons), len(figs['torn'].data.polygons); named = {x['part']: x['share'] for x in rec['characters']['ANNA']['unlined']}
        check(say('a hole of 1 % costs no more than its own line'), 0.9 * all_ < n <= all_, '%d of %d faces have one' % (n, all_)); check(say('what goes without a line is named'), {'visor', 'hair'} <= {k.split('.')[0] for k in named}, named)
        check(say('the ink casts no shadow'), not any(o.visible_shadow for o in ink.values()), [o.name for o in ink.values() if o.visible_shadow])


def lighting(style, say, rec, m):
    """the sun, the two worlds and what the shader does with them, on a neutral scene"""
    bpy.context.view_layer.update(); mt, li = style['materials'], style['lighting']; rig = look.RIGS[li['rig']]; toon = mt['shader'] == 'toon'; key = bpy.data.objects['look-key']; way = key.matrix_world.to_3x3().col[2]; share = key.data.energy / math.pi
    check(say('the sun\'s height'), near([math.degrees(math.asin(way.z))], [rig['up']], 0.1), math.degrees(math.asin(way.z)))
    nt = S.sc.world.node_tree; end = nodes_of(nt, 'OUTPUT_WORLD')[0].inputs['Surface'].links[0].from_node; behind, lights = (end.inputs[i].links[0].from_node.inputs for i in (2, 1)); ray = end.inputs[0].links[0]
    check(say('the world as it is seen'), ray.from_socket.name == 'Is Camera Ray' and near(behind['Color'].default_value[:3], li['world']) and behind['Strength'].default_value == 1, (ray.from_socket.name, list(behind['Color'].default_value), behind['Strength'].default_value))
    ambient = lights['Strength'].default_value; most = {'toon': 0.92, 'flat': 0.92, 'principled': 0.74}[mt['shader']] * li['key_power']; turn = math.radians(look.between(rec['key']['compass'], 270)); extra = bpy.data.objects.get('look-fill')
    if toon: check(say('the light: a toon has its shares, no ambient'), near([share, ambient], [1, 0]), (share, ambient))
    else: check(say('the light on a face to the lens'), abs(share * way.z / math.tan(math.asin(way.z)) * math.cos(turn) + (extra.data.energy / math.pi if extra else ambient) - most) < 0.02 and near([(extra.data.energy / math.pi if extra else ambient) / share], [li['fill_ratio']], 0.01), (share, ambient, most))
    check(say('the ambient light'), toon or ambient > 0, ambient)
    if not toon: return
    div = next(n for n in nodes(m, 'MATH') if n.operation == 'DIVIDE'); fork = div.outputs[0].links[0].to_node; dark, lit = (np.array(fork.inputs[i].links[0].from_node.inputs[7].default_value[:3]) for i in (6, 7)); tint = np.array(mt['toon']['shadow_tint']); t = mt['toon']
    check(say('the lit side is lit, the shadow is the tint of it'), near(lit, [most] * 3) and max(dark) < 0.9 * most and list(np.argsort(dark)) == list(np.argsort(tint)), (lit.round(3), dark.round(3)))
    check(say('as many bands as asked'), div.inputs[1].default_value == t['bands'] - 1 and sum(n.operation == 'ADD' and n.outputs[0].links and n.outputs[0].links[0].to_node in (div, *[x for x in nodes(m, 'MATH') if x.operation == 'ADD']) for n in nodes(m, 'MATH')) >= t['bands'] - 2, div.inputs[1].default_value)
    rim = [n for n in nodes(m, 'MATH') if n.operation == 'MULTIPLY' and not n.inputs[1].links and near([n.inputs[1].default_value], [t['rim']])]; check(say('the rim'), bool(nodes(m, 'LAYER_WEIGHT')) == bool(rim) == (t['rim'] > 0), (len(nodes(m, 'LAYER_WEIGHT')), len(rim)))
    if rim: check(say('the rim\'s colour'), any(near(n.inputs[7].default_value[:3], [0.95 * c for c in t['rim_color']]) for n in nodes(m, 'MIX') if not n.inputs[7].links), t['rim_color'])
    half = t['shadow_edge'] or look.EDGE[li['shadows']]; check(say('how softly a shadow ends'), any(near([n.inputs['From Min'].default_value, n.inputs['From Max'].default_value], [look.STEP - half, look.STEP + half]) for n in nodes(m, 'MAP_RANGE')), half)
def nodes_of(nt, kind): return [n for n in nt.nodes if n.type == kind]


def face(style, name):
    """the face's meshes, with a small mouth card and lids over two moulded eyes"""
    spots = []
    for compass, face in ((300.0, 'slit'), (300.0, True), (240.0, True)):
        rec, T, figs = scene(style, light=dict(compass=compass), face=face); body = figs['ANNA']; m = body.material_slots[0].material; spots.append([tuple(round(x, 3) for x in n.inputs[1].default_value) for n in nodes(m, 'VECT_MATH') if n.operation == 'DOT_PRODUCT' and n.inputs[0].links and n.inputs[0].links[0].from_node.type == 'VECT_MATH'])
    slit = spots.pop(0); size = lambda at: float(np.linalg.norm(at)); check(name + ': a slit\'s light is as narrow as the eye, not as its lid', len(slit) == 4 and near([size(slit[0]) / size(spots[0][0]), size(slit[1]) / size(spots[0][1])], [5, 1], 0.05), (slit, spots[0]))
    check(name + ': a light in each eye, on the key\'s side', rec['characters']['ANNA']['glints'] == 2 and len(spots[0]) == 4 and near(np.array(spots[0])[::2, 0], -np.array(spots[1])[::2, 0]) and spots[0][0][0] > 0, spots)
    for o in (T.mouth, T.lids, T.cover, T.brows): mt = o.material_slots[0].material; check(name + ': %s shaded with the skin\'s normals' % o['hh_face'], 'look_normal' in o.data.color_attributes and bool(nodes(mt, 'NORMAL_MAP')) and nodes(mt, 'BSDF_DIFFUSE')[0].inputs['Normal'].is_linked, 'not')
    im = nodes(T.mouth.material_slots[0].material, 'TEX_IMAGE')[0].image; w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    tongue, teeth = (px[round(h * up), w * 3 // 4, :3] / was for up, was in ((0.17, mouths.TONGUE), (0.84, mouths.TEETH))); check(name + ': the tongue is as it was drawn, on a red chin too', near(tongue, teeth, 0.03) and tongue.min() > 0.8, (tongue.round(2), teeth.round(2)))
    check(name + ': the skin round them evened out', body.data.has_custom_normals, 'its normals were not set'); proud, light = [], []
    front = [1000 * (T.on(p.co.x, p.co.z) - p.co.y) for kb in T.brows.data.shape_keys.key_blocks[1:] for p in kb.data]; flat = [1000 * (T.on(p.co.x, p.co.z) - p.co.y) for p in T.cover.data.shape_keys.key_blocks['closed'].data if math.hypot((p.co.x - min((x for x, _ in T.eyes), key=lambda x: abs(x - p.co.x))) / 0.0375, (p.co.z - T.eyes[0][1] - 0.032) / 0.015) < 0.9]
    check(name + ': a mood\'s brows lie on the patch over the old ones, and that on the skin', max(flat) < 3 and max(flat) < min(front) + 1.5 and 0 < min(front) and max(front) < 6, 'the patch %.1f to %.1f mm out, the brows %.1f to %.1f' % (min(flat), max(flat), min(front), max(front)))
    off = [1000 * abs(p.co.y - T.on(p.co.x, p.co.z)) for p in T.lids.data.shape_keys.key_blocks['closed'].data]
    check(name + ': a closed lid lies on the skin, whatever stands out beside it', max(off) < 3, 'it stands up to %.1f mm off' % max(off))
    for blink in (0, 1):
        T.lids['hh_blink'] = blink; T.lids.update_tag(); body.update_tag(); bpy.context.view_layer.update(); me = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        n = np.empty(3 * len(me.loops)); me.corner_normals.foreach_get('vector', n); light.append((n.reshape(-1, 3), np.array([v.co[:] for v in me.vertices])))
        proud.append(max(T.on(v.co.x, v.co.z) - v.co.y for v in me.vertices for x, z in T.eyes if math.hypot(v.co.x - x, v.co.z - z) < 0.012 and v.co.y < T.on(x, z) + 0.02))
    still = np.linalg.norm(light[1][1] - light[0][1], axis=1) < 1e-6; loops = np.array([l for p in body.data.polygons if all(still[v] for v in p.vertices) for l in p.loop_indices]); turn = np.degrees(np.arccos(np.clip((light[0][0][loops] * light[1][0][loops]).sum(1), -1, 1))).max()
    check(name + ': a blink turns the light on no face that stays', turn < 0.5, 'by up to %.1f degrees' % turn)
    check(name + ': a moulded eye sinks with the blink', proud[0] > 0.006 and proud[1] < 0.002, 'it stands %.1f mm out, then %.1f' % (1000 * proud[0], 1000 * proud[1]))


def guest(style, name):
    """a character whose face is drawn in pixels, in a film of a soft style (#172)"""
    rec, T, _ = scene(style, face='pixel'); got = [nodes(o.material_slots[0].material, 'TEX_IMAGE')[0].interpolation for o in (T.mouth, T.lids)]
    check(name + ': no round lights on its eyes', rec['characters']['ANNA']['glints'] == 0, rec['characters']['ANNA']['glints']); check(name + ': its mouth and lids keep their pixels', got == ['Closest'] * 2, got)


def drawn(even, name):
    """an outline drawn by hand: uneven, redrawn every so many frames, alike in every render, and on the ink alone"""
    ink = even['materials']['outline']; ways = copy.deepcopy(even), copy.deepcopy(even); ways[0]['materials']['outline'].update(uneven=0.8, redraw=3); ways[1]['materials']['outline'].update(uneven=0.8, of_height=0.0005)
    def points(o, f):
        S.sc.frame_set(f); me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); co = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('co', co); return co.reshape(-1, 3) if len(co) else np.zeros((0, 3))
    def widths(o, shell):       # (the shell also stands straight back from the lens, by outline.fold)
        way = shell - o; sight = o - np.array(SHOTS[0]['obj'].matrix_world.translation); return np.linalg.norm(way - sight / np.linalg.norm(sight, axis=1)[:, None] * even['materials']['outline']['fold'] * 1.6, axis=1)
    rec, _, figs = scene(even, sticks=True); shell = bpy.data.objects['ANNA-body-ink']; plain_, still = points(shell, 1), points(shell, 4); body = points(figs['ANNA'], 1); was = widths(body, plain_)
    check(name + ': an even line is one drawing', np.array_equal(plain_, still) and 'drawn' not in rec, np.abs(plain_ - still).max()); check(name + ': an even line leaves a part\'s name alone', len(points(bpy.data.objects['ANNA-ink-ink'], 1)) > 0, 'no line round it')
    rec, _, figs = scene(ways[0], sticks=True); shell = bpy.data.objects['ANNA-body-ink']; at = {f: points(shell, f) for f in (1, 3, 4, 7)}; lens = np.array(SHOTS[0]['obj'].matrix_world.translation)
    wide = widths(body, at[1]); off = np.linalg.norm(at[4] - at[1], axis=1)
    check(name + ': wider here, thinner there, as wide in the middle', wide.std() > 3 * was.std() and abs(np.median(wide) / np.median(was) - 1) < 0.15, (wide.std(), was.std(), np.median(wide) / np.median(was)))
    check(name + ': the same drawing for three frames, then another', np.array_equal(at[1], at[3]) and off.mean() > 0.1 * was.mean() and not np.allclose(at[4], at[7]), (off.mean(), was.mean())); check(name + ': the record says so', rec.get('drawn') == dict(uneven=0.8, redraw=3) and set(rec['characters']['ANNA'].get('drawn_parts', {})) == {'line', 'ink'}, (rec.get('drawn'), rec['characters']['ANNA'].get('drawn_parts')))
    check(name + ': the body under it stays as it is', np.array_equal(points(figs['ANNA'], 4), body), 'it moved'); check(name + ': no line round a part of ink', len(points(bpy.data.objects['ANNA-ink-ink'], 1)) == 0, 'there is one')
    stick, line = points(figs['line'], 1), points(bpy.data.objects['ANNA-line-ink'], 1); mid = lambda p: p[np.abs(p[:, 2] - p[:, 2].mean()) < 0.08]; c = stick.mean(0); d = np.linalg.norm(c - lens); px = 2 * d * math.tan(math.radians(min(hfov(40), vfov(40)) / 2)) / 1080; got = (np.ptp(mid(line)[:, 0]) - 0.008) / px
    check(name + ': a line part is a line as wide as the outline', 0.6 * ink['width_px'] < got < 1.6 * ink['width_px'], '%.1f px for %g' % (got, ink['width_px']))
    again = scene(ways[0], sticks=True) and points(bpy.data.objects['ANNA-body-ink'], 4); check(name + ': the same in every render', np.allclose(again, at[4], atol=1e-6), np.abs(again - at[4]).max())
    _, _, figs = scene(ways[1], sticks=True); thin = widths(points(figs['ANNA'], 1), points(bpy.data.objects['ANNA-body-ink'], 1)); most = 1.6 * 0.0005
    check(name + ': never wider than its share of the body', 0.85 * most < thin.max() < most + 1e-6 and thin.std() > 0.1 * most, (thin.max(), most, np.median(thin)))


def hidden(style, name):
    """what is off at the frame the look goes on at has no evaluated mesh: a part that comes off and stays off, one that is off from the start, and the whole
    character. Her face lies on the same body all the same, and gets the same look"""
    def gone(what, t, at): return lambda figs, all_: (show([figs[k] for k in what] if what else all_, t, False), S.sc.frame_set(at))
    was, T, _ = scene(style, face=True); sat = lambda T: np.array([v.co for v in T.mouth.data.vertices]); seat, light = sat(T), was['characters']['ANNA']; names = lambda: {o.name for o in bpy.data.objects}; there = names(); ways = dict([('a part off at 0.5 s for good', (['fine'], 0.5, 24)), ('a part off from the start', (['fine'], 0.0, 1)), ('all of her off', (None, 0.0, 1))])
    for what, way in ways.items():
        try: rec, T, figs = scene(style, face=True, hide=gone(*way))
        except RuntimeError as e: check('%s: %s' % (name, what), False, e); continue
        got = rec['characters']['ANNA']; off = figs['ANNA' if way[0] is None else 'fine'].hide_viewport; check('%s: %s: it was hidden there' % (name, what), off, 'it shows')
        check('%s: %s: her face lies where it lay' % (name, what), np.allclose(sat(T), seat, atol=1e-6) and got['glints'] == light['glints'] > 0, (np.abs(sat(T) - seat).max(), got['glints'], light['glints'])); check('%s: %s: the same whites' % (name, what), near(got['white'], light['white'], 0.02), (got['white'], light['white']))
        lain = [k for k, o in figs.items() if o.add_rest_position_attribute]; check('%s: %s: it lies on her body' % (name, what), lain == ['ANNA'], lain)
        check('%s: %s: nothing of it is left over' % (name, what), names() == there, names() ^ there)
    o = figs['ANNA']; o.modifiers.new('finer', 'SUBSURF').levels = 1; s = look.posed([o])[0]; n = len(s.me.vertices); bpy.data.objects.remove(s.body); check('%s: as she stands, her modifiers and all, though she is hidden' % name, n > 2 * len(o.data.vertices), (n, len(o.data.vertices)))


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
        cute = styles.load('cute'); face(cute, 'the face'); guest(cute, 'a blocky guest'); drawn(cute, 'a line by hand'); hidden(cute, 'hidden')
        read(but(cute, render__motion_blur=True, render__filter_px=0.7, render__view_transform='AgX', render__look='AgX - Punchy', lighting__shadows='hard', materials__saturation=0.4, materials__outline__width_px=6, materials__toon__bands=3, materials__toon__rim=0, lighting__world=[0.2, 0.3, 0.5]), 'changed')
        read(but(cute, materials__toon__rim_color=[1.0, 0.8, 0.5], materials__toon__shadow_edge=0.25), 'painted')
        read(but(cute, materials__shader='principled', materials__texture_filter='Closest', materials__outline__on=False, lighting__rig='three_point'), 'principled')
        read(but(styles.load('blocky'), lighting__key_power=0.8, lighting__fill_ratio=0.3), 'flat')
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
