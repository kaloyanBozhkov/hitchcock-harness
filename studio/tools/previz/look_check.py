"""The look, checked: stills of one of a film's characters in the film's style, close in the film's ratio, and the numbers a look
is held to (#17). A Blender script, run through the slot wrapper:
    .venv/bin/python tools/previz/blender_run.py tools/previz/look_check.py -- --film <film> --beauty draft|final
        [--who ANNA] [--shots close,turned,chest] [--faces rest,open,blink] [--backdrop <picture|colour>] [--behind mint|light|dark|sky|r,g,b[:r,g,b]]
        [--light <compass>[:r,g,b]] [--set materials.saturation=1;...] [--res 540] [--samples 16] [--times 16,64] [--name look]
--who: the character's tag (default the first one blender/cast.json pins), or two, A,B, with --shots two: side by side,
A speaks; each number is then the worse one's. --faces: the mouth's image by name, or rest, open (the widest there is) and
blink; or a mood it has (happy, sad, angry, laugh, cry), happy-open with its mouth open, happy-b as it talks. --shots mood: the head alone, whole in the middle square
(the review sheet's). --behind: a plain colour behind, one or top:bottom (linear). --backdrop: the scene's own kind instead
(kit/backdrop.py): a picture in the film folder, or one of its colours by name.
--light: where a background's light would come from, and its colour. --set: the frozen style's keys changed for this run only.
--times: seconds a frame at each number of samples, on the first shot, rendered as a take is; the still at each is kept,
<name>-<n>samples.png.
Writes previz/LOOK/beauty/check/<name>-<shot>-<face>.png, <name>.png (all of them in a row, a row a shot) and <name>.json, and
prints one line a still. The numbers (kit/stills.py), read off each still where a ray through the pixel says what it shows:
    blown       the share of the face's skin with a channel at 250 or more of 255
    edge        how far the head stands off what is behind it, in OKLab, lightness and colour together: the middle distance of
                its worst side (left, right, top), an ink line left out; light is lightness alone, over all three
    detail      the fine detail (past an 8-bit step) behind the character as a share of the face's; in brackets the background's
                own (a calm one is never too busy)
    chin, top   the chin's and the head's top's place down the frame (close and turned: the framing rule)
Exit 0 when every still holds, 1 when one does not."""
import importlib, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from kit import beauty, cast
from kit.cameras import vfov
from kit.core import S, arg, has, set_interp
from kit.faces import wear
from kit.figures import _body
from kit.talk import head_box
from kit.stills import LIMITS, measure, verdict, white, worst
from kit.style import complexion, posed
import numpy as np

SHOTS_ = {'close': (1.95, 0.64, 0), 'turned': (1.95, 0.64, 32), 'chest': (2.7, 0.48, -22), 'face': (1.25, 0.74, -14), 'side': (1.95, 0.64, -50),
          'mood': (1.35, 0.82, -14)}   # head heights in the frame, the chin's place down it, degrees round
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


def near(skins, p):
    """the base colour of the nearest of a character's surfaces to a world point"""
    return min(((s.M.inverted() @ s.tree.find_nearest(s.M @ p)[0] - p).length, i, s) for i, s in enumerate(skins))[2].near(p)[1]


def seen(c, people):
    """what each ray of a GRID wide grid through camera c meets: 0 what is behind, 1 a character's body, 2 its head, 3 the skin
    of its face, -1 only the ink of an outline (rows from the bottom), one map for each of people (person()'s, by tag), where the
    other is a 1"""
    dg = bpy.context.evaluated_depsgraph_get(); w, h = GRID, GRID * S.sc.render.resolution_y // S.sc.render.resolution_x; out = np.zeros((h, w), int); whose = np.full((h, w), -1); order = list(people); f = c.data.view_frame(scene=S.sc); M = c.matrix_world; turn = M.to_3x3()
    lo, hi = Vector((min(v.x for v in f), min(v.y for v in f), f[0].z)), Vector((max(v.x for v in f), max(v.y for v in f), f[0].z))
    back = {t: (p['arm'].matrix_world @ p['arm'].pose.bones['head'].matrix).inverted() for t, p in people.items()}
    for y in range(h):
        for x in range(w):
            d = (turn @ Vector((lo.x + (hi.x - lo.x) * (x + 0.5) / w, lo.y + (hi.y - lo.y) * (y + 0.5) / h, lo.z))).normalized(); at = M.translation.copy(); ink = False
            for _ in range(8):
                hit, p, _, _, ob, _ = S.sc.ray_cast(dg, at, d)
                if not hit or ob.get('hh_backdrop'): out[y, x] = -1 if ink else 0; break
                if ob.get('hh_ink') or ob.hide_render: ink = ink or bool(ob.get('hh_ink')); at = p + d * 1e-4; continue
                who = people.get(ob.get('character')); out[y, x] = 1
                if who is None: break
                q = back[ob['character']] @ p; out[y, x] = 1 if q.y < 0 else 2; whose[y, x] = order.index(ob['character'])
                if q.y > 0 and not ob.get('hh_face'):       # skin: the texture's own colour there, near the face's
                    rgb = near(who['skins'], p)
                    if rgb is not None and who['rgb'] is not None and q.y < 0.62 * who['arm'].pose.bones['head'].length and np.linalg.norm(rgb - who['rgb']) < 0.22: out[y, x] = 3
                break
    return [np.where((out > 0) & (whose != i), 1, out) for i in range(len(order))]


def person(tag):
    """a character of the film, standing: its armature, its head's height (chin, tall), and how far it reaches from its middle at
    head height (head: its points there) and with its arms (wide)"""
    fig = figure(tag); arm = fig[0]; stand(fig, 0.0, loc=(0, 0), facing=270); b = arm.pose.bones['head'].bone; low, high = (arm.matrix_world @ v for v in (b.head_local, b.tail_local)); bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in S.sc.objects if o.type == 'MESH' and o.get('character') == tag and not o.get('hh_face') for v in o.data.vertices]
    return dict(fig=fig, arm=arm, chin=low.z, tall=high.z - low.z, head=[v for v in pts if v.z > low.z], wide=2 * max((abs(v.x) for v in pts), default=0.3), at=(0.0, 0.0),
                box=[arm.matrix_world @ Vector(c) for c in zip(*head_box(_body(arm))[:2], head_box(_body(arm))[2:])])


def around_head(box, heads, chin, az):
    """(the frame's height, the point at its middle, degrees round) that has the whole head in the middle square (review_sheet.py's pictures), a snout that
    comes at the lens too: one is seen from the front, or it would hide an eye. box: the head's two corners in the world; heads: how many heads high, at the least"""
    (x0, y0, low), (x1, y1, top) = box; az = 0 if y1 - y0 > 1.5 * (top - low) else az; r = math.radians(az); at = [(x * math.cos(r) + y * math.sin(r), x * math.sin(r) - y * math.cos(r)) for x in (x0, x1) for y in (y0, y1)]      # (across, to the lens)
    a, b = min(p[0] for p in at), max(p[0] for p in at); size = max(heads * (top - low), (b - a) / 0.9 + 0.4 * max(0.0, *(p[1] for p in at))); mid = (a + b) / 2
    return size, Vector((mid * math.cos(r), mid * math.sin(r), low + min(chin - 0.5, 0.02 + (top - low) / size / 2) * size)), az


def framed(n, people):
    """(the frame's height in m, the point at its middle, degrees round) of shot n. A head wider than it is tall sets the frame by
    its width. Two stand side by side, turned a little to each other, their outer arms cut by the frame"""
    tallest = S.aspect[1] / S.aspect[0]; one = next(iter(people.values()))
    if n != 'two':
        if n == 'mood': return around_head(one['box'], *SHOTS_[n])
        size, chin, az = SHOTS_[n]; r = math.radians(az); wide = 2 * max((abs(v.x * math.cos(r) + v.y * math.sin(r)) for v in one['head']), default=0.0); size *= one['tall']
        if n != 'face': size = max(size, wide / 0.94 * tallest)
        return size, Vector((0, 0, one['chin'] + (chin - 0.5) * size)), az
    a, b = people.values(); apart = 0.40 * (a['wide'] + b['wide'])
    for p, x, facing in ((a, -apart / 2, 292), (b, apart / 2, 248)): p['at'] = (x, 0.0); stand(p['fig'], 0.0, loc=p['at'], facing=facing)
    size = (apart + 0.62 * (a['wide'] + b['wide']) / 2) * tallest; low = min(a['chin'], b['chin']); return size, Vector((0, 0, low + 0.08 * size)), 0


def skin_of(tag, meshes):
    """what seen() needs of a character as it stands: its surfaces, its face's own skin colour, its mouth card and lids"""
    part = lambda k: next((o for o in meshes if o.get('hh_face') == k), None); skins = posed([o for o in meshes if not o.get('hh_face')])
    rgb = complexion(tag, skins); return dict(skins=skins, rgb=rgb, white=white(rgb), mouth=part('mouth'), lids=part('lids'), parts=list(meshes))


def face_on(one, f, listens=False):
    """the face --faces calls f, on one of the characters (skin_of()): a mouth by name, rest, open, blink, a mood, or one with a mouth (sad-open)"""
    card, lids = one['mouth'], one['lids']; names = list(card['hh_images']) if card else []
    if card: wide = next((x for x in ('open', 'd', 'c') if x in names), names[-1]); g = 'rest' if listens else f; card['hh_mouth'] = names.index(wide if g == 'open' else g if g in names else names[0]); card.update_tag()
    if lids: lids['hh_blink'] = int(f == 'blink'); lids.update_tag()
    mood, _, wide = f.partition('-')
    if one['face'].get('mouth') == 'shape_keys': wear(one['face'], one['parts'], mood if mood in (one['face'].get('moods') or {}) else None, 'open' in (mood, wide) and not listens, f == 'blink')
    elif one['face'].get('moods'):
        if mood in one['face']['moods']:
            wear(one['face'], one['parts'], mood, wide == 'open')
            if f in names: card['hh_mouth'] = names.index(f)                   # (one it talks with: happy-b)
        else: held = card['hh_mouth']; wear(one['face'], one['parts'], shut=f == 'blink'); card['hh_mouth'] = held


def main():
    which = (arg('--shots') or 'close,turned,chest').split(','); faces = (arg('--faces') or 'rest,open,blink').split(','); name = arg('--name', 'look'); D = 0.5
    setup('LOOK', D * len(which), title='The look')
    if not cast.beauty(): sys.exit('look_check: give --beauty draft or final')
    who = [t.upper() for t in (arg('--who') or next(iter(cast._model().cast_list(S.film.folder)), '')).split(',')]; people = {t: person(t) for t in who}
    if (len(who) > 1) != (which == ['two']) or len(who) > 2: sys.exit('look_check: two characters (--who A,B) go with --shots two, one with the other shots')
    for i, n in enumerate(which):
        size, mid, az = framed(n, people); diag = 40; far = size / 2 / math.tan(math.radians(vfov(diag) / 2)); a = math.radians(270 + az)
        shot(n, i * D, (i + 1) * D, diag, mid + Vector((far * math.cos(a), far * math.sin(a), 0.02)), mid, in_frame=who, focus=who[0])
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
    od = os.path.join(beauty.out_dir(), 'check'); os.makedirs(od, exist_ok=True); S.sc.frame_set(1)
    for t, p in people.items(): p.update(skin_of(t, B.models[t]['meshes']), face=B.models[t]['data'].get('face') or {})
    out, rows, ok = [], [], True
    for i, n in enumerate(which):
        S.sc.frame_set(F(i * D)); c = SHOTS[i]['obj']; S.sc.camera = c; row = []
        for m_ in list(S.sc.timeline_markers): S.sc.timeline_markers.remove(m_)
        for o in S.sc.objects:
            if o.get('hh_backdrop'): o.hide_render = o.hide_viewport = o.get('shot', n) != n
        bpy.context.view_layer.update(); what = seen(c, people)
        for f in faces:
            for j, one in enumerate(people.values()):       # (of two, the first one speaks)
                face_on(one, f, listens=bool(j))
            bpy.context.view_layer.update(); p = os.path.join(od, '%s-%s-%s.png' % (name, n, f)); S.sc.render.filepath = p; t = time.time(); bpy.ops.render.render(write_still=True); t = time.time() - t
            px = pixels(p); r = worst([measure(px, w, one['white']) for w, one in zip(what, people.values())]); r['chin'] = round(max(project(SHOTS[i], i * D, (one['at'][0], one['at'][1], one['chin']))[1] for one in people.values()), 3); bad = verdict(r, n in ('close', 'turned', 'two')); ok = ok and not bad
            out.append(dict(shot=n, face=f, seconds=round(t, 2), holds=not bad, why=bad, **r)); row.append(px)
            print('LOOK %-7s %-5s blown %s  edge %s (light %s)  detail %s (%s)  chin %.2f  top %s  %.2f s  %s' % (n, f, *('%.4f' % r[k] if r[k] is not None else '-' for k in ('blown', 'edge', 'edge_light', 'detail', 'busy')), r['chin'], r['top'], t, ', '.join(bad) or 'ok'))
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
    with open(os.path.join(od, name + '.json'), 'w') as fh: json.dump(dict(who=','.join(who), style=dict(id=B.style['id'], version=B.style['version']), changed=changes, size=list(B.size), samples=B.samples, look=B.look, background=B.background, limits=LIMITS, stills=out, times=times), fh, indent=1)
    print('LOOK %s: %s' % ('ok' if ok else 'fail', os.path.join(od, name + '.png'))); sys.exit(0 if ok else 1)


if __name__ == '__main__': main()
