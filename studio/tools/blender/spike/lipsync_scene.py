"""M0 spike (#4): one line spoken by a generated character's head, its mouth driven by cues, rendered with the line's sound.
Spike code: may be thrown away. Run through the slot wrapper:

    .venv/bin/python tools/previz/blender_run.py tools/blender/spike/lipsync_scene.py -- --model <file.glb> --turn <deg>
        --cues <cues.json> --audio <line.wav> --mode shapes3|visemes9|open_close|shape_keys --out <clip.mp4>
        [--keys <map.json>] [--filter Closest|Linear] [--mouth 0.28 | --mouth-at <share of H>] [--mouth-w <share of H>] [--mouth-x <share of H>] [--mouth-off <m>]
        [--frame full] [--bounce] [--budget 30000] [--res 480] [--fps 24] [--hold 2]

shapes3 (the blocky mouth: closed/half/open), visemes9 (a 2D decal of all 9 Rhubarb shapes) and open_close draw their mouth
images here and show one card per image in front of the face (found by a ray from the front at --mouth, the share of the
head's height above its base), switched by keyed visibility (constant). shape_keys drives the model's own keys through
--keys, a JSON {A..H, X: key name}, with a 2-frame blend. Every shape is held at least --hold frames. Writes <out> (H.264,
AAC), <out>-slow2x.mp4 (half speed, for judging the timing by eye), <out>.blend and <out>.json (the times)."""
import json, math, os, shutil, subprocess, sys, time

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'previz'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(k, d=None):
    return ARGV[ARGV.index(k) + 1] if k in ARGV else d


SHAPES = {'shapes3': {'A': 'closed', 'B': 'half', 'C': 'open', 'D': 'open', 'E': 'half', 'F': 'half', 'G': 'half', 'H': 'half', 'X': 'closed'},
          'open_close': {**{k: 'open' for k in 'BCDEFGH'}, 'A': 'closed', 'X': 'closed'},
          'visemes9': {k: k.lower() for k in 'ABCDEFGHX'}}
# each image: (mouth width, mouth height) as shares of the card, teeth on top, tongue at the bottom, rounded or not
DRAW = {'closed': (0.7, 0.10, 0, 0, 0), 'half': (0.65, 0.35, 0, 0, 0), 'open': (0.6, 0.75, 0, 0.3, 0),
        'x': (0.55, 0.08, 0, 0, 1), 'a': (0.6, 0.12, 0, 0, 0), 'b': (0.65, 0.35, 0.35, 0, 0), 'c': (0.6, 0.55, 0.2, 0.2, 1),
        'd': (0.65, 0.85, 0.15, 0.3, 1), 'e': (0.4, 0.6, 0, 0.2, 1), 'f': (0.25, 0.3, 0, 0, 1), 'g': (0.6, 0.35, 0.5, 0, 0),
        'h': (0.55, 0.6, 0.15, 0.45, 1)}


def mouth_image(name, w=128, h=64):
    mw, mh, teeth, tongue, round_ = DRAW[name]
    y, x = np.mgrid[0:h, 0:w]
    nx, ny = (x - w / 2) / (w / 2 * mw), (y - h / 2) / (h / 2 * mh)
    inside = (nx ** 2 + ny ** 2 <= 1) if round_ else ((abs(nx) <= 1) & (abs(ny) <= 1))
    px = np.zeros((h, w, 4), dtype=np.float32)
    px[inside] = (0.12, 0.03, 0.04, 1)
    if teeth:
        px[inside & (ny > 1 - 2 * teeth)] = (0.95, 0.95, 0.92, 1)        # rows count up from the bottom in Blender
    if tongue:
        px[inside & (ny < -1 + 2 * tongue)] = (0.75, 0.25, 0.3, 1)
    img = bpy.data.images.new('mouth-' + name, w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def card(name, img, at, normal, size, interp):
    # built from data, not bpy.ops: in a background run the operator's new object was not always the one these lines
    # moved, so every card but the last stayed at the origin (inside the body) at scale 1
    me = bpy.data.meshes.new('mouth-' + name)
    me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
    me.uv_layers.new().data.foreach_set('uv', [0, 0, 1, 0, 1, 1, 0, 1])
    o = bpy.data.objects.new('mouth-' + name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = at
    o.scale = (size[0], size[1], 1)
    o.rotation_euler = normal.to_track_quat('Z', 'Y').to_euler()
    m = bpy.data.materials.new('mouth-' + name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image, tex.interpolation = img, interp
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    bsdf.inputs['Roughness'].default_value = 1.0
    o.data.materials.append(m)
    return o


def held(cues, fps, hold):
    """[(frame, shape)]: a shape held less than `hold` frames gives way to the next (which so starts a frame or two early,
    never late)."""
    out = []
    for c in cues:
        f, s = int(round(c['start'] * fps)) + 1, c['value']
        if out and out[-1][1] == s:
            continue
        if out and f - out[-1][0] < hold:
            out[-1] = (out[-1][0], s)
            if len(out) > 1 and out[-2][1] == s:
                out.pop()
            continue
        out.append((f, s))
    return out


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import rig_fit
    fps, res, hold, mode = int(arg('--fps', 24)), int(arg('--res', 480)), int(arg('--hold', 2)), arg('--mode')
    out = os.path.abspath(arg('--out'))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    mesh, ext, facts = rig_fit.load(arg('--model'), float(arg('--turn', 0)), 1.70, int(arg('--budget')) if arg('--budget') else None)
    L = rig_fit.landmarks(mesh)
    sc = bpy.context.scene
    with open(arg('--cues')) as f:
        cues = json.load(f)['mouthCues']
    keys = held(cues, fps, hold)
    head_h = L['H'] - L['head']
    mz = L['head'] + float(arg('--mouth', 0.28)) * head_h
    if arg('--mouth-at'):                       # the mouth's height as a share of the whole figure (a body that is a head)
        mz = float(arg('--mouth-at')) * L['H']
    v = rig_fit._verts(mesh)
    head_w = 2 * np.abs(v[v[:, 2] > L['head']][:, 0]).max()
    if mode == 'shape_keys':
        with open(arg('--keys')) as f:
            kmap = json.load(f)
        kb = mesh.data.shape_keys.key_blocks
        names = sorted(set(kmap.values()))
        prev = None
        for fr, s in keys:
            for n in names:
                if prev is not None:
                    kb[n].value = 1.0 if kmap[prev] == n else 0.0
                    kb[n].keyframe_insert('value', frame=fr - 1)
                kb[n].value = 1.0 if kmap[s] == n else 0.0
                kb[n].keyframe_insert('value', frame=fr + 1)
            prev = s
    else:
        dg = bpy.context.evaluated_depsgraph_get()
        hit, at, normal, *_ = sc.ray_cast(dg, Vector((0, -10, mz)), Vector((0, 1, 0)))
        if not hit:
            sys.exit(f'spike: no face found at z {mz:.3f}; change --mouth')
        smap = SHAPES[mode]
        mw = float(arg('--mouth-w')) * L['H'] if arg('--mouth-w') else 0.22 * head_w
        size = (mw, mw / 2)
        if arg('--mouth-x'):                    # a mouth off the figure's centre line: ray again at that x
            hit, at, normal, *_ = sc.ray_cast(dg, Vector((float(arg('--mouth-x')) * L['H'], -10, mz)), Vector((0, 1, 0)))
        off = float(arg('--mouth-off', 0.004))
        if arg('--mouth-off'):                  # a card facing the camera, held off a curved face so none of it sinks in
            normal = Vector((0, -1, 0))
        cards = {n: card(n, mouth_image(n), at + normal * off, normal, size, arg('--filter', 'Linear')) for n in sorted(set(smap.values()))}
        for fr, s in keys:
            for n, o in cards.items():
                o.hide_render = o.hide_viewport = n != smap[s]
                o.keyframe_insert('hide_render', frame=fr)
                o.keyframe_insert('hide_viewport', frame=fr)
    if arg('--bounce'):                         # a happy sway and hop while it speaks; the mouth cards ride along
        if mode != 'shape_keys':
            for o in cards.values():
                o.parent = mesh
                o.matrix_parent_inverse = mesh.matrix_world.inverted()
        z0, n = mesh.location.z, sc.frame_end
        for fr in range(sc.frame_start, n + 1, 6):
            ph = (fr - sc.frame_start) / 12.0 * math.pi
            mesh.rotation_euler.z = math.radians(7) * math.sin(ph)
            mesh.location.z = z0 + 0.03 * abs(math.sin(ph))
            mesh.keyframe_insert('rotation_euler', index=2, frame=fr)
            mesh.keyframe_insert('location', index=2, frame=fr)
    # camera on the head, a soft light, a grey world
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    cam.data.lens = 50
    zc, span = L['head'] + head_h / 2, head_h * 1.6
    if arg('--frame') == 'full':                # the whole figure, feet to top
        zc, span = L['H'] / 2, L['H'] * 1.25
    vfov = 2 * math.atan(36 / 2 / 50 * 9 / 16)
    cam.location = (0, -(span / 2) / math.tan(vfov / 2) - 0.3, zc)
    cam.rotation_euler = (math.radians(90), 0, 0)
    sc.camera = cam
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    sc.collection.objects.link(sun)
    sc.world = bpy.data.worlds.new('world')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.45, 0.45, 0.5, 1)
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            pass
    sc.render.resolution_x, sc.render.resolution_y = int(res * 16 / 9) // 2 * 2, res
    sc.render.fps = fps
    dur = max(c['end'] for c in cues)
    sc.frame_start, sc.frame_end = 1, int(math.ceil(dur * fps)) + fps // 2
    sc.view_settings.view_transform = 'Standard'
    frames = out[:-4] + '-frames'
    sc.render.filepath = frames + '/'
    sc.render.image_settings.file_format = 'PNG'
    bpy.ops.wm.save_as_mainfile(filepath=out[:-4] + '.blend')
    t1 = time.time()
    bpy.ops.render.render(animation=True)
    render_s = time.time() - t1
    ff = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
    subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', frames + '/%04d.png', '-i', arg('--audio'),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', out], check=True)
    subprocess.run([ff, '-y', '-loglevel', 'error', '-i', out, '-filter_complex', '[0:v]setpts=2*PTS[v];[0:a]atempo=0.5[a]',
                    '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', out[:-4] + '-slow2x.mp4'], check=True)
    shutil.rmtree(frames, ignore_errors=True)
    rec = {'mode': mode, 'model': facts, 'cues': len(cues), 'keys': len(keys), 'frames': sc.frame_end, 'res': res,
           'render_s': round(render_s, 1), 's_per_frame': round(render_s / sc.frame_end, 3), 'total_s': round(time.time() - t0, 1),
           'mouth_z': round(mz, 3), 'head_w': round(float(head_w), 3), 'log': rig_fit.LOG}
    with open(out[:-4] + '.json', 'w') as f:
        json.dump(rec, f, indent=1)
    print('spike: ' + json.dumps({k: rec[k] for k in ('mode', 'keys', 'frames', 'render_s', 's_per_frame')}))


main()
