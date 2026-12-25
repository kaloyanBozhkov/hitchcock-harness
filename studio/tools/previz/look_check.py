"""The look, checked: stills of one of a film's characters in the film's style, close in the film's ratio, and the numbers a look
is held to (#17). A Blender script, run through the slot wrapper:
    .venv/bin/python tools/previz/blender_run.py tools/previz/look_check.py -- --film <film> --beauty draft|final
        [--who ANNA] [--shots close,turned,chest] [--faces rest,open,blink] [--backdrop <picture|colour>] [--behind mint|light|dark|sky|r,g,b[:r,g,b]]
        [--light <compass>[:r,g,b]] [--set materials.saturation=1;...] [--res 540] [--samples 16] [--times 16,64] [--name look]
--who: the character's tag (default the first one blender/cast.json pins). --faces: the mouth's image by name, or rest, open (the
widest there is) and blink. --behind: a plain colour behind, one or top:bottom (linear). --backdrop: the scene's
own kind instead (kit/backdrop.py): a picture in the film folder, or one of its colours by name.
--light: where a background's light would come from, and its colour. --set: the frozen style's keys changed for this run only.
--times: seconds a frame at each number of samples, on the first shot, rendered as a take is; the still at each is kept, <name>-<n>samples.png.
Writes previz/LOOK/beauty/check/<name>-<shot>-<face>.png, <name>.png (all of them in a row, a row a shot) and <name>.json, and
prints one line a still. The numbers (LIMITS), read off each still where a ray through the pixel says what it shows:
    blown       the share of the face's skin with a channel at 250 or more of 255
    edge        how far the head's edge stands off what is behind it: the middle difference of brightness (0 to 1) across it
    edge_colour the same in the colour channel that differs most: told, not judged (peach on mint is as bright, and plain to see)
    detail      the fine detail (past an 8-bit step) behind the character as a share of the face's
    chin, top   the chin's and the head's top's place down the frame (close and turned: the framing rule)
Exit 0 when every still holds, 1 when one does not."""
import importlib, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from kit import beauty, cast
from kit.cameras import vfov
from kit.core import S, arg, has, set_interp
from kit.style import Skin
import numpy as np

LIMITS = dict(blown=0.01, edge=0.10, detail=1.0, chin=0.65, top=0.08)
SHOTS_ = {'close': (1.95, 0.64, 0), 'turned': (1.95, 0.64, 32), 'chest': (2.7, 0.48, -22), 'face': (1.25, 0.74, -14), 'side': (1.95, 0.64, -50)}   # head heights in the frame, the chin's place down it, degrees round
BEHIND = {'mint': ((0.55, 0.80, 0.70), (0.25, 0.50, 0.55)), 'light': ((0.93, 0.90, 0.84), (0.80, 0.84, 0.90)), 'dark': ((0.05, 0.05, 0.09), (0.02, 0.02, 0.04)),
          'sky': ((0.45, 0.72, 0.95), (0.62, 0.84, 0.98)), 'peach': ((0.98, 0.62, 0.52), (0.40, 0.55, 0.80))}
TIMED = 12              # frames rendered to time one
GRID = 270              # the rays across the frame


def colours(s):
    if s in BEHIND: return BEHIND[s]
    a, _, b = s.partition(':'); a = tuple(float(x) for x in a.split(',')); return a, tuple(float(x) for x in b.split(',')) if b else a


def behind(B):
    """a colour behind the character in every shot, top to bottom, that no light falls on (kit/backdrop.py brings the real ones)"""
    top, low = colours(arg('--behind', 'mint')); bpy.context.view_layer.update(); m = bpy.data.materials.new('behind'); nt = m.node_tree; nt.nodes.clear(); new = nt.nodes.new
    mx, em, at, sp = new('ShaderNodeMix'), new('ShaderNodeEmission'), new('ShaderNodeTexCoord'), new('ShaderNodeSeparateXYZ'); mx.data_type = 'RGBA'; mx.inputs[6].default_value = (*low, 1); mx.inputs[7].default_value = (*top, 1)
    for a, b in ((at.outputs['Window'], sp.inputs[0]), (sp.outputs['Y'], mx.inputs['Factor']), (mx.outputs[2], em.inputs[0]), (em.outputs[0], new('ShaderNodeOutputMaterial').inputs[0])): nt.links.new(a, b)
    me = bpy.data.meshes.new('behind'); me.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)]); me.materials.append(m)
    for s_ in SHOTS:
        o = bpy.data.objects.new('behind-' + s_['id'], me); S.sc.collection.objects.link(o); o['hh_backdrop'] = True; o['shot'] = s_['id']
        o.matrix_world = s_['obj'].matrix_world @ Matrix.Translation((0, 0, -4)); o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
    out = dict(mode='colour', colours=[list(top), list(low)])
    out['light'] = dict(behind=sum(w * (a + b) / 2 for w, a, b in zip((0.2126, 0.7152, 0.0722), top, low)))
    if arg('--light'): c, _, rgb = arg('--light').partition(':'); out['light'].update(compass=float(c), rgb=[float(x) for x in rgb.split(',')] if rgb else [1, 1, 1])
    return out


def pixels(path):
    im = bpy.data.images.load(path, check_existing=False); w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im); return px.reshape(h, w, 4)[..., :3]
def save(px, path):
    im = bpy.data.images.new('sheet', px.shape[1], px.shape[0]); im.pixels.foreach_set(np.dstack([px, np.ones(px.shape[:2])]).astype(np.float32).ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)


def seen(c, arm, head):
    """what each ray of a GRID wide grid through camera c meets: 0 what is behind, 1 the character's body, 2 its head, 3 the skin
    of its face (rows from the bottom)"""
    dg = bpy.context.evaluated_depsgraph_get(); w, h = GRID, GRID * S.sc.render.resolution_y // S.sc.render.resolution_x; out = np.zeros((h, w), int); f = c.data.view_frame(scene=S.sc); M = c.matrix_world
    lo, hi = Vector((min(v.x for v in f), min(v.y for v in f), f[0].z)), Vector((max(v.x for v in f), max(v.y for v in f), f[0].z)); H = arm.matrix_world @ arm.pose.bones['head'].matrix; back = H.inverted(); long = arm.pose.bones['head'].length
    for y in range(h):
        for x in range(w):
            d = (M.to_3x3() @ Vector((lo.x + (hi.x - lo.x) * (x + 0.5) / w, lo.y + (hi.y - lo.y) * (y + 0.5) / h, lo.z))).normalized(); at = M.translation.copy()
            for _ in range(6):
                hit, p, _, _, ob, _ = S.sc.ray_cast(dg, at, d)
                if not hit or ob.get('hh_backdrop'): break
                if ob.name.endswith('-ink') or ob.hide_render: at = p + d * 1e-4; continue
                q = back @ p; out[y, x] = 1 if q.y < 0 else 2
                if q.y > 0 and not ob.get('hh_face'):       # skin: the texture's own colour there, near the face's
                    rgb = head['skin'].near(p)[1]
                    if rgb is not None and q.y < 0.62 * long and np.linalg.norm(rgb - head['rgb']) < 0.22: out[y, x] = 3
                break
    return out


def oklab(rgb):
    """sRGB (0 to 1) as OKLab: lightness 0 to 1 and two of colour, where equal distances look equally far apart"""
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lms = np.cbrt(c @ np.array([[0.4122214708, 0.2119034982, 0.0883024619], [0.5363325363, 0.6806995451, 0.2817188376], [0.0514459929, 0.1073969566, 0.6299787005]]))
    return lms @ np.array([[0.2104542553, 1.9779984951, 0.0259040371], [0.7936177850, -2.4285922050, 0.7827717662], [-0.0040720468, 0.4505937099, -0.8086757660]])


def measure(px, what):
    """a still's numbers from its pixels and seen()"""
    h, w = px.shape[:2]; gh, gw = what.shape; big = what[np.minimum(np.arange(h) * gh // h, gh - 1)][:, np.minimum(np.arange(w) * gw // w, gw - 1)]; lum = px @ np.array([0.2126, 0.7152, 0.0722]); k = max(1, w // gw)
    skin = big == 3; blown = float((px[skin].max(1) >= 250 / 255).mean()) if skin.any() else None; pool = lum[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k).mean((1, 3))      # (evened to the grid: not the dither's grain)
    fine = np.maximum(0, np.abs(4 * pool[1:-1, 1:-1] - pool[:-2, 1:-1] - pool[2:, 1:-1] - pool[1:-1, :-2] - pool[1:-1, 2:]) - 0.004); inner = big[k // 2::k, k // 2::k][:h // k, :w // k][1:-1, 1:-1]
    def within(m, k=4):       # (well inside: the head's own edge is neither's detail)
        for _ in range(k): m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
        return m
    back, face = within(inner == 0), within(inner >= 2)
    detail = float(fine[back].mean() / max(1e-6, fine[face].mean())) if back.any() and face.any() else None
    spots = ((np.arange(gh) * h // gh)[:, None] + h // gh // 2, np.arange(gw) * w // gw + w // gw // 2); lab = oklab(px[spots]); steps = []
    for y in range(gh):
        row = what[y]
        for x in range(3, gw - 3):
            for s in (1, -1):
                if row[x] >= 2 and (row[x + s * np.arange(1, 4)] == 0).all() and row[x - s * 2] >= 2: 
                    into, out = x - s * np.arange(3), x + s * np.arange(1, 4); steps.append(lab[y, into].mean(0) - lab[y, out].mean(0))
    rows = np.where((what >= 2).any(1))[0]; steps = np.array(steps); dist = np.linalg.norm(steps, axis=1) if len(steps) else None
    q = lambda a: [round(float(x), 3) for x in np.quantile(a, (0.25, 0.5, 0.75))]
    return dict(blown=blown, edge=float(np.median(dist)) if dist is not None else None, edge_light=float(np.median(np.abs(steps[:, 0]))) if dist is not None else None, quart=(q(dist), q(np.abs(steps[:, 0]))) if dist is not None else None, detail=detail, top=round(1 - (rows.max() + 1) / gh, 3) if len(rows) else None)


def verdict(n, framed):
    """what of a still's numbers does not hold, in words"""
    bad = []
    if n['blown'] is None or n['blown'] > LIMITS['blown']: bad.append('blown skin')
    if n['edge'] is None or n['edge'] < LIMITS['edge']: bad.append('the head does not stand out')
    if n['detail'] is not None and n['detail'] >= LIMITS['detail']: bad.append('the background is busier than the face')
    if framed and (n['chin'] > LIMITS['chin'] or n['top'] < LIMITS['top']): bad.append('the framing')
    return bad


def main():
    which = (arg('--shots') or 'close,turned,chest').split(','); faces = (arg('--faces') or 'rest,open,blink').split(','); name = arg('--name', 'look'); D = 0.5
    setup('LOOK', D * len(which), title='The look')
    if not cast.beauty(): sys.exit('look_check: give --beauty draft or final')
    who = (arg('--who') or next(iter(cast._model().cast_list(S.film.folder)), '')).upper(); fig = figure(who); arm = fig[0]; stand(fig, 0.0, loc=(0, 0), facing=270)
    b = arm.pose.bones['head'].bone; low, high = (arm.matrix_world @ v for v in (b.head_local, b.tail_local)); tall = high.z - low.z; up = lambda k: Vector((0, 0, low.z + k * tall))
    top = [(o.matrix_world @ v.co) for o in S.sc.objects if o.type == 'MESH' and o.get('character') == who and not o.get('hh_face') for v in o.data.vertices if (o.matrix_world @ v.co).z > low.z]
    for i, n in enumerate(which):       # (a head wider than it is tall sets the frame by its width)
        size, chin, az = SHOTS_[n]; r = math.radians(az); wide = 2 * max((abs(v.x * math.cos(r) + v.y * math.sin(r)) for v in top), default=0.0) / tall
        size = max(size, wide / 0.94 * S.aspect[1] / S.aspect[0]) if n != 'face' else size; mid = (chin - 0.5) * size; diag = 40; far = size * tall / 2 / math.tan(math.radians(vfov(diag) / 2)); a = math.radians(270 + az); p = up(mid)
        shot(n, i * D, (i + 1) * D, diag, p + Vector((far * math.cos(a), far * math.sin(a), 0.02)), p, in_frame=[who], focus=who)
    make_cameras(); shot_plan(); cast.bake_all(); real_back = arg('--backdrop')
    if real_back and os.path.isabs(real_back): real_back = os.path.relpath(real_back, S.film_dir)      # (the Mac's runner makes a path whole)
    if real_back: globals()['backdrop'](**{'picture' if '.' in real_back else 'colours': real_back})
    from kit.film import Film
    changes = [x.split('=') for x in (arg('--set') or '').split(';') if x]; real = beauty.film_style
    def style(folder):
        d = real(folder)
        for k, v in changes:
            *path, last = k.split('.'); at = d
            for q in path: at = at[q]
            at[last] = json.loads(v)
        return d
    importlib.import_module('kit.faces').apply = lambda B: None         # (the stills set the mouth and the lids themselves)
    beauty.film_style = style; sys.modules['kit.backdrop'].apply = sys.modules['kit.backdrop'].apply if real_back else behind
    try: B = beauty.prepare([])
    except (beauty.Refused, cast.CastError) as e: sys.exit('look_check: %s' % e)
    M = B.models[who]; card = next((o for o in M['meshes'] if o.get('hh_face') == 'mouth'), None); lids = next((o for o in M['meshes'] if o.get('hh_face') == 'lids'), None)
    body = [o for o in M['meshes'] if not o.get('hh_face')]; home = max(body, key=lambda o: len(o.data.vertices)); names = list(card['hh_images']) if card else []
    keys = M['data'].get('face') or {}; od = os.path.join(beauty.out_dir(), 'check'); os.makedirs(od, exist_ok=True); S.sc.frame_set(1)
    ev = home.evaluated_get(bpy.context.evaluated_depsgraph_get()); posed = bpy.data.objects.new('look-posed', bpy.data.meshes.new_from_object(ev)); posed.matrix_world = home.matrix_world   # as it stands: the scene does not move
    skin = Skin(posed).place(posed.matrix_world.inverted()); front = [skin.near(up(k) + Vector((x * tall, -tall, 0)))[1] for x in (-0.18, -0.1, 0.1, 0.18) for k in (0.12, 0.17, 0.22)]; head = dict(skin=skin, rgb=np.median([c for c in front if c is not None], axis=0) if any(c is not None for c in front) else np.zeros(3))
    out, rows, ok = [], [], True
    for i, n in enumerate(which):
        S.sc.frame_set(F(i * D)); c = SHOTS[i]['obj']; S.sc.camera = c; row = []
        for m_ in list(S.sc.timeline_markers): S.sc.timeline_markers.remove(m_)
        for o in S.sc.objects:
            if o.get('hh_backdrop'): o.hide_render = o.hide_viewport = o.get('shot', n) != n
        bpy.context.view_layer.update(); what = seen(c, arm, head)
        for f in faces:
            if card: wide = next((x for x in ('open', 'd', 'c') if x in names), names[-1]); card['hh_mouth'] = names.index(wide if f == 'open' else f if f in names else names[0]); card.update_tag()
            if lids: lids['hh_blink'] = int(f == 'blink'); lids.update_tag()
            bpy.context.view_layer.update(); p = os.path.join(od, '%s-%s-%s.png' % (name, n, f)); S.sc.render.filepath = p; t = time.time(); bpy.ops.render.render(write_still=True); t = time.time() - t
            px = pixels(p); r = measure(px, what); r['chin'] = round(project(SHOTS[i], i * D, up(0))[1], 3); bad = verdict(r, n in ('close', 'turned')); ok = ok and not bad
            out.append(dict(shot=n, face=f, seconds=round(t, 2), holds=not bad, why=bad, **r)); row.append(px)
            print(r['quart'])
            print('LOOK %-7s %-5s blown %s  edge %s (light %s)  detail %s  chin %.2f  top %s  %.2f s  %s' % (n, f, *('%.4f' % r[k] if r[k] is not None else '-' for k in ('blown', 'edge', 'edge_light', 'detail')), r['chin'], r['top'], t, ', '.join(bad) or 'ok'))
        rows.append(np.concatenate(row, 1))
    save(np.concatenate(rows[::-1], 0), os.path.join(od, name + '.png')); times = {}
    for s in [int(x) for x in (arg('--times') or '').split(',') if x]:
        for o in S.sc.objects:
            if o.get('hh_backdrop'): o.hide_render = o.get('shot', which[0]) != which[0]
        S.sc.camera = SHOTS[0]['obj']; S.sc.eevee.taa_render_samples = s; S.sc.render.filepath = os.path.join(od, 'time-'); S.sc.frame_start, S.sc.frame_end = 1, 1
        bpy.ops.render.render(animation=True); S.sc.frame_end = TIMED; t = time.time(); bpy.ops.render.render(animation=True); t = (time.time() - t) / TIMED
        png = time.time(); bpy.data.images['Render Result'].save_render(os.path.join(od, 'time-0001.png')); png = time.time() - png
        os.replace(os.path.join(od, 'time-0001.png'), os.path.join(od, '%s-%dsamples.png' % (name, s)))
        for f in range(2, TIMED + 1): os.remove(os.path.join(od, 'time-%04d.png' % f))
        times[s] = dict(frame=round(t, 3), png=round(png, 3)); print('LOOK TIME %d samples, %dx%d: %.2f s a frame, %.2f s of it writing the PNG' % (s, *B.size, t, png))
    with open(os.path.join(od, name + '.json'), 'w') as fh: json.dump(dict(who=who, style=dict(id=B.style['id'], version=B.style['version']), changed=changes, size=list(B.size), samples=B.samples, look=B.look, background=B.background, limits=LIMITS, stills=out, times=times), fh, indent=1)
    print('LOOK %s: %s' % ('ok' if ok else 'fail', os.path.join(od, name + '.png'))); sys.exit(0 if ok else 1)


if __name__ == '__main__': main()
