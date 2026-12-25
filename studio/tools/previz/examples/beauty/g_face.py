"""A character says its film's recorded lines (audio/lines.json) in one close shot, or several do side by side, and in a beauty run the face is read back
from the scene and checked against the cue files. Any Blender film with a character pinned in blender/cast.json, its style
frozen and its lines recorded will do. It is a scene of its own, under an --id the film does not use (S99): it writes that scene's
previz, track and cues, so it stops at an id that another script's scene has. Delete previz/S99 and generations/S99 after.
First the previz, then the track and the cues, then the beauty run:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/examples/beauty/g_face.py -- --film <film> \\
        --tag BAKER --id S99 [--lead 0.8] [--gap 1.0] [--heads 2.2] [--beauty draft|final]
    .venv/bin/python tools/blender/dialogue.py --film <film> --id S99 && .venv/bin/python tools/blender/lipsync.py --film <film> --id S99
--tag BAKER,MAREN: both in the shot, each checked against their own cues, and still while the other speaks.
--lead: the first line starts at this second, --gap: the time between two lines and after the last; --heads: how many head
heights the frame shows. Prints FACE CHECK ok, or FAIL and what is wrong (exit 1), with the frames the eyes are shut on:
    the face in the middle of the ten longest cues is the cue's; no shape is shorter than the style's min_hold_frames; the
    mouth is at rest on every frame outside the lines' sound"""
import glob, json, os, sys
from itertools import groupby
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); from kit import *
from kit import beauty, faces
from kit.core import S, arg as _arg

FILM, TAGS, ID = _arg('--film'), _arg('--tag').split(','), _arg('--id')


def takes_id():
    """why this scene may not have the id asked for, or None: it is another scene's of the film"""
    if not ID: return 'give --id, a scene id the film does not use (S99): this makes a scene of its own'
    ours = []
    for p in glob.glob(os.path.join(glob.escape(os.path.join(FILM, 'previz', ID)), '%s-previz-take-*.json' % glob.escape(ID))):
        with open(p) as fh: ours.append(os.path.basename(json.load(fh).get('script') or '') == os.path.basename(__file__))
    there = [d for d in ('previz', 'generations', 'blocks') if os.path.isdir(os.path.join(FILM, d, ID))]
    if there and not (ours and all(ours)): return '%s is a scene of this film already (%s/%s): give --id one it does not use (S99)' % (ID, there[0], ID)


if takes_id(): sys.exit('g_face: ' + takes_id())
lead, gap = float(_arg('--lead', 0.8)), float(_arg('--gap', 1.0))
with open(os.path.join(FILM, 'audio', 'lines.json')) as fh: said = json.load(fh)
lines, t = [], lead
for l in said:
    n = l['speech_end'] - l['speech_start']; lines.append(dict(id=l['id'], who=l['name'], text=l['text'], t=[t, t + n])); t += n + gap
setup(ID, round(t, 2), title='The face')
cast = [figure(tag) for tag in TAGS]
for i, who in enumerate(cast): stand(who, 0.0, loc=(0.75 * (i - (len(cast) - 1) / 2), 0), facing=270); idle(who, 0.0, t)
sun('key', 240, 40, 2.0); world((0.5, 0.5, 0.55))
eyes = [eyes_world(who, 0.0) for who in cast]; head = max(who[0].pose.bones['head'].bone.length * who[0].matrix_world.to_scale().z for who in cast); diag = 40
mid = lambda k: (min(p[k] for p in eyes) + max(p[k] for p in eyes)) / 2; across = lambda k: max(p[k] for p in eyes) - min(p[k] for p in eyes)
e = V((mid(0), min(p[1] for p in eyes), mid(2)))
far = max(float(_arg('--heads', 2.2)) * head + across(2), across(0) and (across(0) + 1.4 * head) * S.sc.render.resolution_y / S.sc.render.resolution_x) / 2 / math.tan(math.radians(vfov(diag)) / 2)
shot('1', 0.0, t, diag, (e.x, e.y - far, e.z - 0.3 * head), (e.x, e.y, e.z - 0.3 * head), in_frame=TAGS)
run(lines=lines)


def shape_now(m, face, dg):
    """the mouth as the evaluated scene has it: the card's image, or its shape keys above 0"""
    if face['mouth'] == 'texture':
        card = next(o for o in m['meshes'] if o.get('hh_face') == 'mouth'); return card['hh_images'][card.evaluated_get(dg)['hh_mouth']]
    named = {k for v in face['shapes'].values() for k in faces.mix(v)}; keys = [o.evaluated_get(dg).data.shape_keys for o in m['meshes']]
    return {kb.name: round(kb.value, 3) for ks in keys if ks for kb in ks.key_blocks if kb.name in named and kb.value > 1e-4}


def eyes_shut(m, face, dg):
    name = 'closed' if face['blink'] == 'texture' else faces.names_of(face['blink_key'])[0]
    keys = [o.evaluated_get(dg).data.shape_keys for o in m['meshes'] if face['blink'] != 'texture' or o.get('hh_face') == 'lids']
    return any(ks.key_blocks[name].value > 0.5 for ks in keys if ks and name in ks.key_blocks)


def check(tag):
    m = beauty.models()[tag]; face = m['data']['face']; style = beauty.film_style(S.film_dir)['face']; F_ = range(1, S.nf + 1); wrong = []
    with open(os.path.join(S.film.generation_dir(S.gen), 'blender', '%s-mouth-%s.json' % (S.gen, m['cid']))) as fh: C = json.load(fh)
    as_seen = lambda v: v if face['mouth'] == 'texture' else {k: round(w, 3) for k, w in faces.mix(v).items() if w}
    seen, shut = {}, []
    for f in F_:
        S.sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); seen[f] = shape_now(m, face, dg)
        if face['blink'] != 'none' and eyes_shut(m, face, dg): shut.append(f)
    for c in sorted(C['cues'], key=lambda c: c['start'] - c['end'])[:10]:
        f = F((c['start'] + c['end']) / 2 - 0.5 / S.fps)
        if seen[f] != as_seen(face['shapes'][c['value']]): wrong.append('frame %d shows %s, its cue is %s' % (f, seen[f], c['value']))
    short = min(len(list(g)) for _, g in groupby(seen[f] for f in F_))
    if short < style['min_hold_frames']: wrong.append('a shape is held for %d frames' % short)
    rest = as_seen(face['shapes']['X'])
    loud = [f for f in F_ if seen[f] != rest and not any(a <= (f - 0.5) / S.fps < b for a, b in (l['sound'] for l in C['lines']))]
    if loud: wrong.append('the mouth moves outside the lines on frames %s' % loud)
    print('FACE CHECK %s %s v%d %s: %s; %d shapes shown, the shortest for %d frames; eyes shut on %s' % (
        'FAIL' if wrong else 'ok', m['cid'], m['version'], face['mouth'], '; '.join(wrong) or 'as its cues', len(list(groupby(seen.values()))), short, shut or 'none'))
    return not wrong


if _arg('--beauty') and not all([check(tag) for tag in TAGS]): sys.exit(1)
