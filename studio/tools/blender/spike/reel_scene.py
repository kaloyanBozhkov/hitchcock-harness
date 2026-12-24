"""Proof clip (R0, #142): a bound character says one line in a 9:16 close-up, in front of a painted, blurred bakery, with
soft light, a push in, blinks, and a little life in the head and arms. Spike code from hello_scene.py: may be thrown away.
Through the slot wrapper (or the Mac runner):

    tools/previz/blender_run.py tools/blender/spike/reel_scene.py -- --beauty draft --version <model/vN folder>
        --cues <cues.json> --audio <line.wav> --out <clip.mp4> [--look '{"key": 2.0}'] [--stills 1,30,60]

    ... -- --sheet <clip.mp4>      only <clip>-sheet.png: every second frame of a finished clip, decoded, 10 in a row

LOOKS holds each style's numbers; --look changes some for one run. --stills renders those frames only, for a quick check.
Writes <out> (H.264, AAC), <out>-f<N>.png for four telling frames, and <out>.json: the seconds a frame and, on each of
those frames, the share of face skin with a colour channel at 250 or more (skin: the texture's own colour, unlit, within
0.16 of the face's median)."""
import json, math, os, shutil, subprocess, sys, time, wave

import bpy
import numpy as np
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'previz'))
ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
W, H, FPS, DUR, AT = 1080, 1920, 24, 5.0, 0.8
BLINKS = (0.35, 2.3, 4.3)

# wide, close: the frame's width in m at the first and last frame; top: the share of the frame above the head
LOOKS = {
    'cute': dict(wide=0.395, close=0.35, top=0.06, exposure=0.22, key=2.5, fill=0.7, bounce=0.6, rim=3.0, world=0.5, soft=25, rough=0.7, yaw=-6, hands=1, rest=6, tilt=1, glint=0.0042,
                 key_rgb=(1, 0.98, 0.96), world_rgb=(0.86, 0.84, 1.0), rim_rgb=(0.85, 0.93, 1), mouth=1.3, blur=11, pixel=0,
                 wall=((0.42, 0.67, 0.72), (0.60, 0.78, 0.78)), wood=(0.80, 0.55, 0.48), bread=(0.93, 0.70, 0.45), glow=(1.0, 0.88, 0.70)),
    'blocky': dict(wide=0.37, close=0.325, top=0.09, exposure=0.15, key=2.5, fill=0.5, bounce=0.4, rim=2.4, world=0.45, soft=2, rough=1.0, yaw=11, hands=0.35, rest=0, tilt=0.5, glint=0,
                   key_rgb=(1, 0.96, 0.9), world_rgb=(0.85, 0.9, 1.0), rim_rgb=(0.9, 0.95, 1), mouth=1.0, blur=1.5, pixel=20,
                   wall=((0.20, 0.42, 0.46), (0.30, 0.54, 0.54)), wood=(0.45, 0.29, 0.20), bread=(0.85, 0.58, 0.30), glow=(1.0, 0.84, 0.55)),
}


def arg(k, d=None):
    return ARGV[ARGV.index(k) + 1] if k in ARGV else d


def fr(t):
    return int(round(t * FPS)) + 1


def constant(o, prop, path, keys):
    """o's prop, at the data path, keyed at each (frame, value), each value held to the next key. The interpolation is set on the keys: the
    preference hello_scene.py sets (keyframe_new_interpolation_type) does nothing here, and the mouth slid through every
    image between two cues"""
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    for f, v in keys:
        if path == prop:
            setattr(o, prop, v)
        else:
            o[prop] = v
        o.keyframe_insert(path, frame=f)
    ad = o.animation_data
    for fc in action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
        if fc.data_path == path:
            for k in fc.keyframe_points:
                k.interpolation = 'CONSTANT'


def pose(pb, turns, frame):
    """pb turned by each (armature-space axis, degrees) about its own head, keyed at frame"""
    r = pb.bone.matrix_local.to_quaternion()
    q = Quaternion()
    for axis, deg in turns:
        q = Quaternion(axis, math.radians(deg)) @ q
    pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = r.inverted() @ q @ r
    pb.keyframe_insert('rotation_quaternion', frame=frame)


def ease(t, keys):
    """the value at t through (time, value) keys, eased in and out of each"""
    if t <= keys[0][0]:
        return keys[0][1]
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if t <= b:
            k = (t - a) / (b - a)
            return x + (y - x) * k * k * (3 - 2 * k)
    return keys[-1][1]


def loudness(path):
    """the line's loudness at each frame of the clip, 0 to 1, smoothed over about 5 frames"""
    with wave.open(path) as w:
        rate, chans = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float).reshape(-1, chans).mean(axis=1)
    n = rate // FPS
    env = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1))
    out = np.zeros(fr(DUR) + 8)
    out[fr(AT):fr(AT) + len(env)] = env[:len(out) - fr(AT)] / env.max()
    return np.convolve(out, np.hanning(7) / np.hanning(7).sum(), 'same')


def act(arm, volume, L):
    """a sway, nods on the loud words, both hands up in a complaint on the question, a head shake on "Not again" """
    pbs, last = arm.pose.bones, fr(DUR) - 1
    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    for f in range(1, last + 1):
        t = (f - 1) / FPS
        s = t - AT
        hands = ease(s, [(-0.25, 0), (0.2, 1), (1.7, 0.85), (2.15, 0.15), (2.9, 0.1), (3.6, 0)])
        shake = ease(s, [(2.0, 0), (2.25, 1), (2.5, -1), (2.75, 0.7), (3.05, 0)])
        tilt = L['tilt'] * ease(s, [(-0.3, 0), (0.25, 1), (1.8, 0.6), (2.2, -0.5), (3.2, 0)])
        breath = math.sin(2 * math.pi * t / 2.6)
        pose(pbs['hips'], ((X, 0.8 * breath + 1.5 * hands), (Z, L['yaw'] + 2.5 * math.sin(t * 1.5)), (Y, 1.2 * math.sin(t * 1.1 + 1))), f)
        pose(pbs['head'], ((X, -5.0 * volume[f] + 1.5 * hands), (Z, 9 * shake - 5 * tilt - 0.4 * L['yaw']), (Y, 4 * tilt + 1.0 * math.sin(t * 1.9))), f)
        for side, sx in (('L', 1), ('R', -1)):
            lift = L['hands'] * hands * (1 if side == 'R' else 0.85)
            beat = 6 * volume[f] * hands
            pose(pbs['uarm.' + side], ((X, -14 * lift), (Y, -sx * (7 * lift - L['rest'] * (1 - lift) + 1.5 * breath))), f)
            pose(pbs['farm.' + side], ((X, -78 * lift - beat), (Z, -sx * 8 * lift)), f)


def blurred(img, r):
    """img (h, w, 3) under a gaussian of r px, its edges held"""
    k = int(3 * r) + 1
    g = np.exp(-0.5 * (np.arange(-k, k + 1) / r) ** 2)
    g /= g.sum()
    for ax in (0, 1):
        pad = [(0, 0)] * 3
        pad[ax] = (k, k)
        img = np.apply_along_axis(np.convolve, ax, np.pad(img, pad, mode='edge'), g, 'valid')
    return img


def bakery(L):
    """a wall with two shelves of loaves, hanging lamps and their glow, blurred: (h, w, 3) in sRGB, bottom row first"""
    h, w = (640, 540)
    if L['pixel']:
        h, w = h // 8, w // 8
    y, x = np.mgrid[0:h, 0:w]
    y, x = (y + 0.5) / h * 640, (x + 0.5) / w * 540
    lo, hi = np.array(L['wall'][0]), np.array(L['wall'][1])
    img = lo + (hi - lo) * (y / 640)[..., None]
    if L['pixel']:                                              # wall tiles, each its own shade
        rng = np.random.default_rng(4)
        shade = rng.uniform(-0.035, 0.035, (40, 40))
        img = img + shade[(y // 32).astype(int), (x // 32).astype(int)][..., None]

    def put(mask, rgb, a=1.0):
        m = (np.clip(mask, 0, 1) * a)[..., None]
        img[:] = img * (1 - m) + np.array(rgb) * m

    wood, bread = np.array(L['wood']), np.array(L['bread'])
    for z in (215, 385):
        put((abs(y - z) < 9) * 1.0, wood)
        put((abs(y - z + 13) < 5) * 1.0, wood * 0.72)
        for i, cx in enumerate((24, 82, 140, 198, 342, 400, 458, 516)):
            rx, ry = (26, 22) if (i + z) % 2 else (21, 34)
            loaf = (abs(x - cx) < rx) & (y > z + 9) & (y < z + 9 + 1.5 * ry) if L['pixel'] else \
                (((x - cx) / rx) ** 2 + ((y - z - 6) / (1.5 * ry)) ** 2 < 1) & (y > z + 9)
            put(loaf * 1.0, bread * (0.86 + 0.07 * (i % 3)))
            put((loaf & (y > z + 9 + 0.95 * ry)) * 1.0, np.minimum(bread * 1.1, 1), 0.7)
    glow = np.array(L['glow'])
    for cx in (165, 375):
        d = np.hypot(x - cx, y - 540)
        put(np.exp(-(d / 80) ** 2), glow, 0.55)
        put((np.maximum(abs(x - cx), abs(y - 540)) < 22 if L['pixel'] else d < 24) * 1.0, np.minimum(glow * 1.05, 1))
    put(np.exp(-(((x - 270) / 170) ** 2 + ((y - 330) / 210) ** 2)), glow, 0.30)   # a halo behind the head
    if L['pixel']:
        img = np.repeat(np.repeat(img, 8, 0), 8, 1)
    return np.clip(blurred(img, L['blur']), 0, 1)


def bigger_mouth(card, grow):
    """the card grow times its size, its top edge where it was (the eyes are right above), and its images' skin gone but
    for a feather around the mouth and a spot over the model's own painted mouth: no square shows on the cheeks"""
    v = np.array([p.co for p in card.data.vertices])
    lo, hi = v.min(axis=0), v.max(axis=0)
    for p in card.data.vertices:
        p.co = Vector(((lo[0] + hi[0]) / 2 + (p.co.x - (lo[0] + hi[0]) / 2) * grow, p.co.y - 0.001, hi[2] + (p.co.z - hi[2]) * grow))
    im = next(n.image for n in card.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE')
    n, (w, h) = len(card['hh_images']), im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    px, cw = px.reshape(h, w, 4), w // n
    y, x = np.mgrid[0:h, 0:cw]
    spot = np.clip(2.2 - 2.2 * np.hypot((x / cw - 0.5) / 0.44, (y / h - (1 - 0.5 / grow)) / 0.24), 0, 1)
    for k in range(n):
        cell = px[:, k * cw:(k + 1) * cw]
        skin = np.median(cell[h // 8:-h // 8, cw // 12:cw // 7, :3].reshape(-1, 3), axis=0)
        ink = (np.linalg.norm(cell[..., :3] - skin, axis=2) > 0.33).astype(float)
        near = blurred(np.repeat(ink[..., None], 3, 2), 3)[..., 0]
        cell[..., 3] *= np.maximum(np.clip(near * 3, 0, 1), spot)
    im.pixels.foreach_set(px.ravel())
    im.update()


def glints(sc, arm, lids, r):
    """a small light in each eye, gone while it blinks"""
    shut = np.array([k.co for k in lids.data.shape_keys.key_blocks['closed'].data])
    co, faces = [], []
    for eye in np.array_split(shut, 2):
        mid = (eye.min(axis=0) + eye.max(axis=0)) / 2
        for dx, dz, size in ((-0.003, 0.0075, r), (0.006, -0.007, r * 0.45)):
            x, z = mid[0] + dx, mid[2] + dz
            y = eye[np.argmin(np.hypot(eye[:, 0] - x, eye[:, 2] - z)), 1] - 0.0015
            faces.append(tuple(range(len(co), len(co) + 20)))
            co += [(x + size * math.sin(a), y, z + size * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 20, endpoint=False)]
    me = bpy.data.meshes.new('glints')
    me.from_pydata(co, [], faces)
    mat = bpy.data.materials.new('glint')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    em, out = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial')
    em.inputs['Color'].default_value = (1, 0.96, 0.9, 1)
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    me.materials.append(mat)
    o = bpy.data.objects.new('glints', me)
    sc.collection.objects.link(o)
    o.parent, o.visible_shadow = arm, False
    o.vertex_groups.new(name='head').add(list(range(len(co))), 1.0, 'REPLACE')
    o.modifiers.new('arm', 'ARMATURE').object = arm
    constant(o, 'hide_render', 'hide_render', [(1, False)] + [k for t in BLINKS for k in ((fr(t), True), (fr(t) + 3, False))])


def backdrop(sc, L, wide_m, z, y):
    img = bakery(L)
    h, w = img.shape[:2]
    im = bpy.data.images.new('bakery', w, h)
    im.pixels.foreach_set(np.dstack([img, np.ones((h, w))]).astype(np.float32).ravel())
    im.pack()
    mat = bpy.data.materials.new('backdrop')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    tex, em, out = (nt.nodes.new(n) for n in ('ShaderNodeTexImage', 'ShaderNodeEmission', 'ShaderNodeOutputMaterial'))
    tex.image = im
    nt.links.new(tex.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    a, b = wide_m / 2, wide_m * h / w / 2
    me = bpy.data.meshes.new('backdrop')
    me.from_pydata([(-a, 0, -b), (a, 0, -b), (a, 0, b), (-a, 0, b)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    me.materials.append(mat)
    o = bpy.data.objects.new('backdrop', me)
    o.location = (0, y, z)
    o.visible_shadow = False
    sc.collection.objects.link(o)
    return o


def matte(meshes, rough):
    """every principled material without its metal and shine, so the texture's colour is what shows"""
    for m in {s.material for o in meshes for s in o.material_slots if s.material and s.material.use_nodes}:
        for n in [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']:
            for name, v in (('Metallic', 0), ('Roughness', rough), ('Specular IOR Level', 0.25)):
                for l in list(n.inputs[name].links):
                    m.node_tree.links.remove(l)
                n.inputs[name].default_value = v


def unlit(meshes):
    """every principled material shows its own colour, without light: what is skin is read from it"""
    for m in {s.material for o in meshes for s in o.material_slots if s.material and s.material.use_nodes}:
        nt = m.node_tree
        for n in [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']:
            em = nt.nodes.new('ShaderNodeEmission')
            c = n.inputs['Base Color']
            em.inputs['Color'].default_value = c.default_value
            if c.links:
                nt.links.new(c.links[0].from_socket, em.inputs['Color'])
            for l in list(n.outputs[0].links):
                nt.links.new(em.outputs[0], l.to_socket)


def light(sc, L):
    def sun(name, energy, rot, rgb, soft):
        d = bpy.data.lights.new(name, 'SUN')
        d.energy, d.color, d.angle = energy, rgb, math.radians(soft)
        o = bpy.data.objects.new(name, d)
        o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)
    sun('key', L['key'], (62, 0, -32), L['key_rgb'], L['soft'])
    sun('fill', L['fill'], (75, 0, 45), L['world_rgb'], 40)
    sun('bounce', L['bounce'], (115, 0, -10), (1, 0.9, 0.97), 40)
    sun('rim-l', L['rim'], (62, 0, 205), L['rim_rgb'], 10)
    sun('rim-r', L['rim'], (62, 0, 155), L['rim_rgb'], 10)
    bg = sc.world.node_tree.nodes['Background'].inputs
    bg['Color'].default_value, bg['Strength'].default_value = (*L['world_rgb'], 1), L['world']


def pixels(path):
    im = bpy.data.images.load(path, check_existing=False)
    px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(im.size[1], im.size[0], 4)[..., :3]
    bpy.data.images.remove(im)
    return px


def sheet(clip):
    ff = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
    subprocess.run([ff, '-y', '-loglevel', 'error', '-i', clip, '-vf', r'select=not(mod(n\,2)),scale=192:-2,tile=10x6',
                    '-frames:v', '1', '-update', '1', clip[:-4] + '-sheet.png'], check=True)


def main():
    import rig
    from bpy_extras.object_utils import world_to_camera_view
    from import_model import neutral_scene
    vdir, out = os.path.abspath(arg('--version')), os.path.abspath(arg('--out'))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(os.path.join(vdir, 'model.json')) as f:
        rec = json.load(f)
    L = {**LOOKS[rec['style']['id']], **json.loads(arg('--look', '{}'))}
    blend = next(os.path.join(vdir, n) for n in os.listdir(vdir) if n.endswith('.blend'))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(blend, link=False) as (src, dst):      # a version's .blend has no scene: as swap() loads it
        dst.objects = list(src.objects)
    sc = bpy.context.scene
    for o in filter(None, dst.objects):
        sc.collection.objects.link(o)
    meshes = [o for o in sc.objects if o.type == 'MESH']
    arm = next((o for o in sc.objects if o.type == 'ARMATURE'), None)
    if arm is None:
        arm = rig.armature('BAKER', {b: tuple(map(tuple, v)) for b, v in rec['proportions']['bones'].items()})
        for o in meshes:
            for md in [md for md in o.modifiers if md.type == 'ARMATURE']:
                o.modifiers.remove(md)
            o.parent = arm
            rig.deform(o, arm, (rec.get('rig') or {}).get('skinning', 'lbs'))
    card = next(o for o in meshes if o.get('hh_face') == 'mouth')
    lids = next(o for o in meshes if o.get('hh_face') == 'lids')
    last = fr(DUR) - 1
    sc.frame_start, sc.frame_end = 1, last

    if L['mouth'] > 1:
        bigger_mouth(card, L['mouth'])
    if L['glint']:
        glints(sc, arm, lids, L['glint'])
    with open(arg('--cues')) as f:
        cues = json.load(f)['mouthCues']
    images, shapes = list(card['hh_images']), rec['face']['shapes']
    mouth = sorted({1: 0, **{fr(AT + c['start']): images.index(shapes[c['value']]) for c in cues}}.items())
    constant(card, 'hh_mouth', '["hh_mouth"]', mouth)
    constant(lids, 'hh_blink', '["hh_blink"]', [(1, 0)] + [k for t in BLINKS for k in ((fr(t), 1), (fr(t) + 3, 0))])
    act(arm, loudness(arg('--audio')), L)

    neutral_scene(W)
    for o in [o for o in sc.objects if o.type == 'LIGHT']:
        bpy.data.objects.remove(o)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = W, H, FPS
    sc.render.use_motion_blur = False
    sc.eevee.taa_render_samples = 32
    sc.view_settings.view_transform = 'Khronos PBR Neutral'    # rolls the brights off, keeps the hue
    sc.view_settings.exposure = L['exposure']
    matte(meshes, L['rough'])
    light(sc, L)

    # the camera level with the frame's middle, pushing in: the head's top stays at L['top']
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens, cam.data.sensor_fit, cam.data.sensor_width = 60, 'HORIZONTAL', 36
    cam.rotation_euler = (math.radians(90), 0, 0)
    top, face_y = rec['proportions']['head_top'], rec['proportions']['eyes'][1]
    for f in range(1, last + 1):
        k = (f - 1) / (last - 1)
        width = L['wide'] + (L['close'] - L['wide']) * k * k * (3 - 2 * k)
        tall = width * H / W
        cam.location = (0, face_y - width * 60 / 36, top + tall * (L['top'] - 0.5))
        cam.keyframe_insert('location', frame=f)
    far = 0.9
    need = L['wide'] * (1 + (far - face_y) / (L['wide'] * 60 / 36))     # the frame's width where the backdrop stands
    drop = backdrop(sc, L, need * 1.75, top - 0.62 * L['wide'], far)

    opened = next(f for f, k in mouth if images[k] in ('open', 'd', 'c'))
    told = [int(f) for f in arg('--stills', '').split(',') if f] or [opened, fr(BLINKS[1]) + 1, fr(AT + 2.45), last]
    sc.render.image_settings.file_format = 'PNG'
    frames, t0 = out[:-4] + '-frames', time.time()

    def still(f, path):
        sc.frame_set(f)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

    if '--stills' in ARGV:
        for f in told:
            still(f, f'{out[:-4]}-f{f:03d}.png')
        n = len(told)
    else:
        sc.render.filepath = frames + '/'
        bpy.ops.render.render(animation=True)
        n = last
        for f in told:
            shutil.copyfile(os.path.join(frames, f'{f:04d}.png'), f'{out[:-4]}-f{f:03d}.png')
    seconds = (time.time() - t0) / n

    if '--stills' not in ARGV:
        ff = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
        subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', frames + '/%04d.png', '-i', arg('--audio'),
                        '-af', f'loudnorm=I=-14:TP=-1.5:LRA=11,adelay={int(AT * 1000)}:all=1,apad',
                        '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-colorspace', 'bt709',
                        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:v', 'libx264', '-profile:v', 'high', '-crf', '17',
                        '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '160k', '-t', str(DUR), '-movflags', '+faststart', out], check=True)
        shutil.rmtree(frames, ignore_errors=True)

    # the blown-out share of the face's skin
    drop.hide_render = True
    unlit(meshes)
    ex, ey, ez = rec['proportions']['eyes']
    chin, half = rec['proportions']['bones']['head'][0][2], 0.9 * rec['proportions']['half_width']
    blown = {}
    for f in told:
        still(f, out[:-4] + '-unlit.png')
        lit, own = pixels(f'{out[:-4]}-f{f:03d}.png'), pixels(out[:-4] + '-unlit.png')
        hb = arm.pose.bones['head']
        move = arm.matrix_world @ hb.matrix @ hb.bone.matrix_local.inverted()
        c = [world_to_camera_view(sc, cam, move @ Vector(p)) for p in ((ex - half, ey, chin), (ex + half, ey, ez + 0.03))]
        box = (slice(int(c[0].y * H), int(c[1].y * H)), slice(max(0, int(c[0].x * W)), int(c[1].x * W)))
        lit, own = lit[box].reshape(-1, 3), own[box].reshape(-1, 3)
        skin = np.linalg.norm(own - np.median(own, axis=0), axis=1) < 0.16
        blown[f] = dict(blown=round(float((lit[skin].max(axis=1) >= 250 / 255).mean()), 4), skin_px=int(skin.sum()),
                        median=[round(float(c) * 255) for c in np.median(lit[skin], axis=0)],
                        own=[round(float(c) * 255) for c in np.median(own[skin], axis=0)])
    os.remove(out[:-4] + '-unlit.png')
    made = {'version': vdir, 'look': L, 'frames': n, 's_per_frame': round(seconds, 3), 'res': [W, H], 'fps': FPS, 'at': AT,
            'mouth': mouth, 'images': images, 'blinks': BLINKS, 'face_skin': blown}
    with open(out[:-4] + '.json', 'w') as f:
        json.dump(made, f, indent=1)
    print('reel: ' + json.dumps({k: made[k] for k in ('frames', 's_per_frame', 'face_skin')}))


sheet(os.path.abspath(arg('--sheet'))) if '--sheet' in ARGV else main()
