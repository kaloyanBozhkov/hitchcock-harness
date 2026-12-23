"""Demo: a bound character's real face says one line. The version's .blend (face.py's <CID>-mouth and <CID>-lids), its
hh_mouth keyed CONSTANT from Rhubarb cues through the record's face.shapes and hh_blink keyed for the blinks, a small
idle and a wave, at medium close-up, rendered with the line's sound. Spike code: may be thrown away. Through the slot
wrapper (or the Mac runner):

    tools/previz/blender_run.py tools/blender/spike/hello_scene.py -- --version <cast/<CID>/model/vN folder>
        --cues <cues.json> --audio <line.wav> --out <clip.mp4> [--at 0.75] [--dur 3.5] [--blinks 0.4,2.7] [--res 720]
        [--fps 24] [--no-wave]

The line starts at --at s. Without an armature in the .blend, one is built from the record's proportions.bones and every
mesh bound to it. Writes <out> (H.264, AAC), <out>-open.png (the first frame the mouth is fully open),
<out>-blink.png (the first blink), <out>.blend and
<out>.json (the keys)."""
import json, math, os, shutil, subprocess, sys

import bpy
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'previz'))
ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(k, d=None):
    return ARGV[ARGV.index(k) + 1] if k in ARGV else d


def constant(o, prop, keys):
    """o[prop] keyed at each (frame, value), CONSTANT (as face.sheet() keys it)"""
    edit = bpy.context.preferences.edit
    was, edit.keyframe_new_interpolation_type = edit.keyframe_new_interpolation_type, 'CONSTANT'
    for f, v in keys:
        o[prop] = v
        o.keyframe_insert(f'["{prop}"]', frame=f)
    edit.keyframe_new_interpolation_type = was


def turn(pb, axis, deg, frame):
    """pb turned deg about the armature-space axis (about its own head), keyed at frame"""
    r = pb.bone.matrix_local.to_quaternion()
    pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = r.inverted() @ Quaternion(axis, math.radians(deg)) @ r
    pb.keyframe_insert('rotation_quaternion', frame=frame)


def main():
    import rig
    vdir = os.path.abspath(arg('--version'))
    with open(os.path.join(vdir, 'model.json')) as f:
        rec = json.load(f)
    blend = next(os.path.join(vdir, n) for n in os.listdir(vdir) if n.endswith('.blend'))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(blend, link=False) as (src, dst):      # a version's .blend has no scene: as swap() loads it
        dst.objects = list(src.objects)
    sc = bpy.context.scene
    for o in filter(None, dst.objects):
        sc.collection.objects.link(o)
    fps, res, at, dur = int(arg('--fps', 24)), int(arg('--res', 720)), float(arg('--at', 0.75)), float(arg('--dur', 3.5))
    out = os.path.abspath(arg('--out'))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    meshes = [o for o in sc.objects if o.type == 'MESH']
    arm = next((o for o in sc.objects if o.type == 'ARMATURE'), None)
    if arm is None:
        arm = rig.armature('BAKER', {b: tuple(map(tuple, v)) for b, v in rec['proportions']['bones'].items()})
        for o in meshes:
            for md in [md for md in o.modifiers if md.type == 'ARMATURE']:
                o.modifiers.remove(md)
            o.parent = arm
            rig.deform(o, arm, (rec.get('rig') or {}).get('skinning', 'lbs'))
    card = next((o for o in meshes if o.get('hh_face') == 'mouth'), None)
    if card is None:                  # a shape-key face (face.mouth shape_keys) has no card: this demo keys a card only
        sys.exit(f'hello_scene: {vdir} has no mouth card (face.mouth is {(rec.get("face") or {}).get("mouth")}): '
                 'the demo keys a texture mouth only')
    lids = next((o for o in meshes if o.get('hh_face') == 'lids'), None)
    sc.frame_start, sc.frame_end = 1, int(round(dur * fps))
    fr = lambda t: int(round(t * fps)) + 1

    # the mouth: each cue's image through the record's shapes, from --at
    with open(arg('--cues')) as f:
        cues = json.load(f)['mouthCues']
    images, shapes = list(card['hh_images']), rec['face']['shapes']
    mouth = dict((fr(at + c['start']), images.index(shapes[c['value']])) for c in cues)
    mouth = sorted({1: 0, **mouth}.items())
    constant(card, 'hh_mouth', mouth)
    blinks = [float(t) for t in arg('--blinks', '0.4,2.7').split(',')] if lids else []
    if lids:
        constant(lids, 'hh_blink', [(1, 0)] + [k for t in blinks for k in ((fr(t), 1), (fr(t) + 3, 0))])

    # a small idle (a sway and a head tilt) and a wave with the right arm while it speaks
    pbs = arm.pose.bones
    for f in range(1, sc.frame_end + 1, 6):
        ph = (f - 1) / fps * math.pi
        turn(pbs['spine'], (0, 0, 1), 3 * math.sin(ph * 0.7), f)
        turn(pbs['head'], (0, 1, 0), 4 * math.sin(ph * 0.5 + 1), f)
    if '--no-wave' not in ARGV:
        up, down = fr(at - 0.4), fr(at + 1.9)
        for f, deg in ((1, 0), (up - 6, 0), (up, 140), (down, 140), (down + 8, 0)):
            turn(pbs['uarm.R'], (0, 1, 0), deg, f)
        for i, f in enumerate(range(up, down + 1, 5)):
            turn(pbs['farm.R'], (0, 1, 0), 20 if i % 2 else -10, f)
        turn(pbs['farm.R'], (0, 1, 0), 0, down + 8)

    # camera on the chest and head, three soft lights, a grey world
    from import_model import neutral_scene
    neutral_scene(res)
    sc.render.resolution_x, sc.render.resolution_y = int(res * 16 / 9) // 2 * 2, res
    sc.render.fps = fps
    sc.render.use_motion_blur = False
    H = max(v[1][2] for v in rec['proportions']['bones'].values())
    zc, span = 0.72 * H, 0.75 * H
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    cam.data.lens = 50
    vfov = 2 * math.atan(36 / 2 / 50 * 9 / 16)
    cam.location = (0, -(span / 2) / math.tan(vfov / 2) - 0.1, zc)
    cam.rotation_euler = (math.radians(90), 0, 0)
    sc.camera = cam

    frames = out[:-4] + '-frames'
    sc.render.filepath = frames + '/'
    sc.render.image_settings.file_format = 'PNG'
    bpy.ops.wm.save_as_mainfile(filepath=out[:-4] + '.blend')
    bpy.ops.render.render(animation=True)
    opened = next((f for f, k in mouth if images[k] == 'open'), mouth[-1][0])
    shutil.copyfile(os.path.join(frames, f'{opened:04d}.png'), out[:-4] + '-open.png')
    if blinks:
        shutil.copyfile(os.path.join(frames, f'{fr(blinks[0]) + 1:04d}.png'), out[:-4] + '-blink.png')
    ff = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
    subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', frames + '/%04d.png', '-i', arg('--audio'),
                    '-af', f'adelay={int(at * 1000)}:all=1,apad', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                    '-ar', '48000', '-b:a', '160k', '-shortest', out], check=True)
    shutil.rmtree(frames, ignore_errors=True)
    rec_out = {'blend': blend, 'images': images, 'mouth': mouth, 'blinks': blinks, 'open_frame': opened,
               'frames': sc.frame_end, 'fps': fps, 'res': [sc.render.resolution_x, res], 'at': at}
    with open(out[:-4] + '.json', 'w') as f:
        json.dump(rec_out, f, indent=1)
    print('hello: ' + json.dumps({k: rec_out[k] for k in ('mouth', 'blinks', 'open_frame', 'frames')}))


main()
