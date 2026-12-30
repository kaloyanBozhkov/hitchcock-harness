"""A finished Blender take measured on the scene file it was rendered from (#155 J5): what a flat picture can't show. A Blender script,
through the slot wrapper (from the sandbox, the Mac's runner):
    .venv/bin/python tools/previz/blender_run.py tools/blender/take_check.py -- --film <film> --id <G> --take <N>
    ... --id <G> --blend <scene file> --clip <mp4> --out <json>      another render of the scene: a redo's 480p look (take.py)
take.py runs it after a take has landed. It opens the scene file, goes through every frame, renders nothing and saves nothing but its two
files, beside the take:
    <G>-take<N>-numbers.json    the numbers below: {name, who, fault, value, limit, unit, ok, frame (the worst), frames ([first, last] of each
                                stretch past the limit), values (on each of those frames, or one for the stretch), note}; what was not measured, and why; the stretches in which nobody moves
    <G>-take<N>-heads.json      where each head is on every frame, for the mouths' pictures (judge_pack.py)
Only what the picture shows counts: a hand out of the frame is in nobody's body. fault: the entry of take-faults.md it speaks for.

    hand_depth      m, how deep a hand or its forearm goes into a body: one's own, its arms left out, or another's; limit 0.02 *. Under 0 it stays
                    outside, that far off at its nearest
    hand_rests      the same while the hand lies still on that body for seven frames, on the hips, round somebody: 0.04, on a small body too.
                    Past hand_depth's limit (sure) it holds, but doesn't rule the fault out: a small hand can be sunk in a belly by then
    prop_depth      the same for a thing held in a hand
    face_covered    the share of one's own head that a hand, wrist to fingertips, lies over in the picture: 0.01, for half a second or longer. A
                    movement that brings a hand to the face (its touches in the take's json: mouth, brow, cheek) is left out while it plays, and said so
    touch_gap       m, how near a hand gets to the skin at the place on the body a movement lays it on (its touches), at its nearest: 0.02 *
    arm_twist       degrees an upper arm that hangs is turned about its own length (it swings 30 at most, its elbow bends 30 at most): 45, for
                    half a second or longer. Blocks then stand askew on one another; measured on the blocky baker, 52 to 74 where it looked broken,
                    41 at most where not
    arm_out         degrees an upper arm at rest stands out to its side from straight down: 33 for a body of blocks, 40 for a round one, for 18 frames or
                    longer. At rest: the hand keeps its place against the body, hangs under the elbow and no nearer to the middle than it (so not on
                    the hips, folded or clasped), and holds nothing. stand() leaves 17 to 20; a blocky arm at 35 looks like a scarecrow's, a round one at
                    37 was fine to the user. Starting limits
    foot_slide      m, how far a foot of a body that stands slides in one go while it touches the floor, by the part of its sole that moves least: 0.05 *
    foot_height     m, how far the lowest part of a body is above what is under it (0.03 *), or a foot below it (not of a leg that kneels or lies)
    jump            m, the change of a hand's or a head's speed against the hips' from one frame to the next, cuts left out: 0.055 *. The whole body's is
                    held to as much, half its speed taken off: in a run it goes up and down with every step
    nobody_moves    frames in a row in which no head and no hand moves by more than 0.5 % of the picture's height, the camera's own movement taken out:
                    under 24; the take's last second doesn't count
    talks_still     the same of the one who speaks, while they speak, whatever the others do
    looks           degrees the face is off the lens, off another one's eyes, and off all that lies between the two: the middle of a line's frames;
                    26 alone, 30 with others in the scene
    framing         the lowest a chin stands (0.65 of the picture's height) and the highest a head's top (0.08), in a close shot; and how much of the head's
                    width, hat and hair and all, the side of the picture cuts off (0.15 of it: an ear or a hat's edge may go)
    mouth_cues      frames in a row in which the mouth isn't the one its cues ask for: 2. A fault of the tools, not of the scene
    blown, edge     one frame a shot of the clip: the burnt share of the face's skin, how far the head stands off what is behind it (kit/stills.py)
A camera that follows the speech (a shot's `follow`, kit/speech.py) cuts and zooms inside a shot: the light is then measured in each of its views,
the camera that stands is the shot's widest view, and one who isn't meant to be in a view isn't asked about their place in it or where they look.
* on a body 1.70 m tall. An own rig (an animal) isn't measured, nor a body whose own middle doesn't read as inside.
Prints TAKE CHECK <name> <who> <value> <limit> a line; exit 0 when it measured, whatever it found. Tested by tools/blender/test_take_check.py
(on a small built scene too, where there is a Blender); talk_check.py measures a character alone with the same functions (measures.py)."""
import functools, json, math, os, subprocess, sys, time
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE] + [os.path.join(os.path.dirname(HERE), d) for d in ('previz', 'lib')]
import numpy as np
import filehash, measures
from judge_report import STATUE

TWIST, HANGS, STRAIGHT, TURNED = 45, 30, 30, 12      # degrees (arm_twist), and the frames in a row it takes: an arm that swings past is none
OUT, LOW, KEPT, HELD = (40, 33), 45, 0.003, 18        # arm_out: degrees (a round body, one of blocks), the forearm's most from straight down, m a hand moves from one frame to the next, frames
SLIDE, FLOAT = 0.05, 0.03               # m
TOUCHES = 0.012                         # m: a sole nearer to the floor than this stands on it
RESTING, NEAR = 0.03, 3               # m a hand moves against the body it lies on, at most, in the frames this near on either side
LEANS = 0.5                             # a shin that leans more than 60 degrees carries nobody: one who kneels, sits on the floor or lies
STILL, STAYS = 12, 0.005                # frames: a shorter stretch is none; parts of the picture's height (judge_pack.py's)
DIFFERS = 2                             # frames
SIDE = 0.15                             # of a head's width: the kit lets a head in a shot of two past the side by 5 % of the picture (kit/talk.py _broken()), and such a head is a third of it wide
CLOSE = 0.2                             # of the picture's height: a head this tall is a close shot's
AROUND, OF_HEAD = 0.06, 0.3             # m: the skin this near the middle of a place on the body is that place; on a head no more than this much of its width
COVERS, OVER, FACE = 0.01, 12, ('mouth', 'brow', 'cheek')      # of the head, and the frames in a row it takes; the places of a movement (movement.py) at which a hand belongs before it
CONTROLS = (('spine', 0.5), ('head', 0.5))
Z = measures.ZONES; ARMS = [Z.index(b + sd) for b in ('uarm.', 'farm.', 'hand.') for sd in 'LR']
LEFT = {'L': 'left', 'R': 'right'}


# ---- plain Python: from what was measured on each frame to a number

def number(name, who, fault, each, limit, unit, ok=lambda v, lim: v <= lim, worst=max, places=4, note=None, least=1, **more):
    """one number from each: [(value, frame, words)]; frames: the stretches of least frames or more past the limit, and values what was measured
    on each frame of them; with none the number holds. apart: those past the limit (or past `sure`, under which nothing is to be said of it) by
    their words (which hand), [[frame, value], ...]"""
    v, f, words = worst(each, key=lambda e: e[0]); bad = [r for r in measures.runs({f for x, f, _ in each if not ok(x, limit)}) if r[1] - r[0] + 1 >= least]
    at = {}
    for x, g, _ in each: at[g] = worst(at.get(g, x), x)
    apart = {}
    for x, g, w in each:
        if w and not ok(x, more.get('sure', limit)): apart.setdefault(w, {})[g] = round(float(x), places)
    if bad and not any(a <= f <= b for a, b in bad): v, f, words = worst((e for e in each if any(a <= e[1] <= b for a, b in bad)), key=lambda e: e[0])
    return dict(name=name, who=who, fault=fault, value=round(float(v), places), limit=limit, unit=unit, ok=not bad, frame=f, frames=[list(r) for r in bad],
                values=[[round(float(at[f]), places) for f in range(a, b + 1)] for a, b in bad], **({'note': note or words} if note or words else {}), **({'apart': {w: sorted(map(list, vs.items())) for w, vs in apart.items()}} if apart else {}), **more)


def around(height, head=None):
    """how far (m) from the middle of a place on the body the skin is still that place, on a body this tall; head: how wide its head is, for a place on it"""
    r = measures.scaled(AROUND, height); return r if head is None else min(r, OF_HEAD * head)


def jumps(way, cuts, body=None):
    """[(m, frame)]: how much a point's speed changes at each frame, against the body's (its hips' way) or, with none, less half of its speed. way:
    {frame: (3,)} where it is in the picture; cuts: the shots' first frames"""
    change = lambda w, f: w[f + 1] - 2 * w[f] + w[f - 1]; speed = lambda w, f: min(np.linalg.norm(w[f] - w[f - 1]), np.linalg.norm(w[f + 1] - w[f]))
    return [(float(np.linalg.norm(change(way, f) - change(body, f))) if body else max(0.0, float(np.linalg.norm(change(way, f)) - speed(way, f) / 2)), f)
            for f in way if f - 1 in way and f + 1 in way and not {f, f + 1} & set(cuts)]


def resting(each, shot_of=lambda f: 0):
    """(those that move, those at rest) of a hand's depths, [(m, frame, words, side, where the hand is by the body it goes into)]: at rest is one that
    hardly moves there in the frames around, of the same shot"""
    at = {(side, f): p for _, f, _, side, p in each}
    still = lambda f, side, p: all(np.linalg.norm(at[side, g] - p) <= RESTING for g in range(f - NEAR, f + NEAR + 1) if (side, g) in at and shot_of(g) == shot_of(f))
    out = [], []
    for d, f, words, side, p in each: out[still(f, side, p)].append((d, f, words))
    return out


def follow_of(shot):
    """what a shot's record says of a camera that follows the speech, {} when it doesn't; None when that can't be read"""
    W = shot.get('follow') if isinstance(shot, dict) else None; whole = lambda x: type(x) is int
    if not W: return {}
    rows = lambda k, *more: isinstance(W.get(k), list) and all(isinstance(v, dict) and whole(v.get('first')) and whole(v.get('last')) and all(isinstance(v.get(m), t) for m, t in more) for v in W[k])
    ok = isinstance(W, dict) and isinstance(W.get('cuts'), list) and all(map(whole, W['cuts'])) and rows('views', ('on', list)) and rows('moves', ('what', str)) and all(isinstance(t, str) for v in W['views'] for t in v['on'])
    return W if ok else None


def unread(record):
    """the shots whose record of a following camera can't be read, in words: they are looked at as one view"""
    return [f'the views inside shot {s.get("id")}: the record of its camera can\'t be read, so its own cuts look like any other change' for s in (record if isinstance(record, list) else []) if follow_of(s) is None]


def views(shots, record):
    """(the shots, cut again where their camera cuts inside one: [('1a', first, last), ('1b', ...)], {its label: the shot's own}, {frame: who is meant to be in
    the picture, where a record says so}). record: the take's `shots`, with `follow` {cuts: [frames], views: [{first, last, on}]} where the camera follows the speech"""
    out, own, on = [], {}, {}
    for label, a, b in shots:
        W = next((follow_of(s) or {} for s in (record if isinstance(record, list) else []) if isinstance(s, dict) and str(s.get('id')) == label), {}); at = sorted({a, *(f for f in W.get('cuts') or [] if a < f <= b)})
        for i, (x, y) in enumerate(zip(at, [f - 1 for f in at[1:]] + [b])): name = label + (chr(96 + i // 26) * (i > 25) + chr(97 + i % 26)) * (len(at) > 1); out.append((name, x, y)); own[name] = label
        for v in W.get('views') or []: on.update({f: set(v['on']) for f in range(max(a, v['first']), min(b, v['last']) + 1)})
    return out, own, on


def still_parts(shots, way, last, cuts=()):
    """for each shot its longest stretch in which nobody moves: [{first, last, moved: {who: {head, hands}}}], those of STILL frames or more. way: {who:
    {head | hands: (frames, points, 2), in parts of the picture's height, through a camera that stands}}. cuts: the first frames of the views inside a shot. One who waits and then another one,
    each in a view of their own, are no stretch: it ends at such a cut unless somebody is seen on both sides of it"""
    there = lambda parts, f: any(np.isfinite(w[f - 1]).any() for w in parts.values())
    apart = {f for f in cuts if not any(there(parts, f - 1) and there(parts, f) for parts in way.values())}; out = []
    for a, b in [(x, y) for _, a, b in shots for at in [sorted({a, *(f for f in apart if a < f <= b)})] for x, y in zip(at, [f - 1 for f in at[1:]] + [b])]:
        every = [w[a - 1:b] for parts in way.values() for w in parts.values() if np.isfinite(w[a - 1:b]).any()]
        got = measures.longest_still(np.concatenate(every, 1), STAYS) if every else None
        if got is None or got[1] - got[0] + 1 < STILL: continue
        i, j = a + got[0], a + got[1]; moved = {}
        for who, parts in way.items():
            for k, w in parts.items():
                w = w[i - 1:j]
                if np.isfinite(w).any(): moved.setdefault(who, {})[k] = round(float(np.nanmax(np.linalg.norm(np.fmax.reduce(w) - np.fmin.reduce(w), axis=-1))), 5)
        out.append(dict(first=i, last=j, moved=moved, end=i > last))
    return out


def talking_still(shots, parts, spans):
    """[(frames, its first frame, words)]: in each line, and in each shot of it, the longest stretch in which the one who speaks doesn't move. spans: [(first, last, words)]"""
    out = []
    for a, b, words in spans:
        for _, x, y in shots:
            # (while the camera is on somebody else nobody sees whether they move)
            for i, j in measures.runs({f for f in range(max(a, x), min(b, y) + 1) if any(np.isfinite(w[f - 1]).any() for w in parts.values())}):
                w = [w[i - 1:j] for w in parts.values() if np.isfinite(w[i - 1:j]).any()]; got = measures.longest_still(np.concatenate(w, 1), STAYS)
                if got: out.append((got[1] - got[0] + 1, i + got[0], words))
    return out


def differs(shown, asked):
    """[(length of its stretch, frame)] of the frames on which the mouth shown isn't the one asked for"""
    bad = [f for f, (a, b) in enumerate(zip(shown, asked), 1) if a != b]; return [(b - a + 1, a) for a, b in measures.runs(bad)]


def said(n):
    """a number in words, a line"""
    v = 'not measured' if n['value'] is None else f'{n["value"]:g}{" " + n["unit"] if n["unit"] else ""}'
    lim = n['limit'] if isinstance(n['limit'], str) else f'limit {n["limit"]:g}'
    spans = list(dict.fromkeys(map(tuple, n['frames']))); where = ', '.join(f'{a}' if a == b else f'{a} to {b}' for a, b in spans[:4]) + (' and more' if len(spans) > 4 else '')
    return f'{n["name"]} · {n["who"]} · {v} at frame {n["frame"]} ({lim}): ' + (f'past it in frames {where}' if not n['ok'] else 'holds, but deep enough that your eye decides' if n['value'] > n.get('sure', n['value']) else 'holds') + (f' · {n["note"]}' if n.get('note') else '')


# ---- in Blender

def main():
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    import kit
    from kit.core import S, arg
    from kit.film import Film
    head_box, place = sys.modules['kit.talk'].head_box, sys.modules['kit.movements'].place
    began = time.time(); F = os.path.abspath(arg('--film')); G = arg('--id'); film = Film(F); gd = film.generation_dir(G); load = lambda p: json.load(open(p, encoding='utf-8'))
    if arg('--take'):
        name = f'{G}-take{int(arg("--take"))}'; folder = os.path.join(gd, 'takes', name.split('-')[-1]); J = load(os.path.join(folder, name + '-run.json')); mp4 = os.path.join(F, J['beauty'])
        T = load(mp4[:-4] + '.json'); blend = os.path.join(F, T['beauty']['blend']); clip = os.path.join(folder, name + '-480p.mp4'); out = os.path.join(folder, name + '-numbers.json')
    else: blend, clip, out = (os.path.abspath(arg(k)) for k in ('--blend', '--clip', '--out')); J = {}; T = load(clip[:-4] + '.json')
    if not os.path.isfile(blend): sys.exit(f'take_check: the scene file is gone: {blend}')
    if J.get('blend_sha1') and J['blend_sha1'] != filehash.sha1(blend): sys.exit(f'take_check: {os.path.basename(blend)} was changed since the take was rendered from it: its numbers would be another scene\'s')
    bpy.ops.wm.open_mainfile(filepath=blend, load_ui=False, use_scripts=False); sc = bpy.context.scene
    S.sc, S.film, S.film_dir, S.gen, S.fps, S.nf = sc, film, F, G, sc.render.fps, sc.frame_end
    nf, fps, (W, H) = sc.frame_end, sc.render.fps, (sc.render.resolution_x, sc.render.resolution_y); asp = W / H
    if (nf, fps) != (T['frames'], T['fps']): sys.exit(f'take_check: {os.path.basename(blend)} has {nf} frames at {fps}, the take {T["frames"]} at {T["fps"]}: it is another scene file')
    first = [round(s['t0'] * fps) + 1 for s in T['shot_plan']]; shots = [(str(s['label']), a, b) for s, a, b in zip(T['shot_plan'], first, [x - 1 for x in first[1:]] + [nf]) if b >= a]
    shot_of = lambda f: next(s for s in shots if s[1] <= f <= s[2]); numbers, missing = [], ['whether the scene file is still the take\'s: its hash was not noted when it was rendered'] if arg('--take') and not J.get('blend_sha1') else []

    # who is there
    who = {}
    for arm in sorted((o for o in sc.objects if o.type == 'ARMATURE' and 'body' in o), key=lambda o: o.name):
        tag = arm.name; meshes = [o for o in sc.objects if o.type == 'MESH' and o.get('character') == tag]; body = [o for o in meshes if not o.get('hh_face')]
        rig = next((o for o in arm.children_recursive if o.type == 'ARMATURE'), None); kit_of = json.loads(rig['kit_of']) if rig and 'kit_of' in rig else None
        if not body or (rig and not kit_of): missing.append(f'{tag}: ' + ('it has no body of its own in the scene file' if not body else 'its scene file is from before its rig\'s bones were written down')); continue
        P = json.loads(arm['body']); X = np.vstack([measures.weights(o, rig, kit_of) for o in body]); tris = measures.faces(body); main_ = X.argmax(1); arms = np.isin(main_, ARMS); on = lambda b: np.nonzero(X[:, Z.index(b)] > 0.5)[0]
        who[tag] = SimpleNamespace(tag=tag, arm=arm, P=P, height=P['height'], body=body, meshes=meshes, on={b: on(b) for b in Z}, tris=tris, torso=tris[~arms[tris].any(1)], zone=main_,
                                   mouth=next((o for o in meshes if o.get('hh_face') == 'mouth'), None))
        kit.figures.FIGS[tag] = dict(arm=arm, T={}, scale=arm.scale[0], height=P['height'], props={}, body=P)
    for o in sc.objects:
        if o.get('character') and o['character'] not in who and not any(m.startswith(o['character'] + ':') for m in missing): missing.append(f'{o["character"]}: an own rig is not measured')
    held = [(o, c, [m for m in [o] + list(o.children_recursive) if m.type == 'MESH' and not m.hide_render]) for o in sc.objects for c in o.constraints if c.type == 'CHILD_OF' and c.target and c.target.name in who and c.subtarget.startswith('hand.')]
    mk = sorted((m.frame, m.camera) for m in sc.timeline_markers if m.camera) or [(1, sc.camera)]; camera = lambda f: [c for a, c in mk if a <= f][-1]

    def lens(c):
        """f(points) -> (n, 3): where they are in camera c's picture now (from the top left, 0 to 1) and how far off"""
        c = c.evaluated_get(bpy.context.evaluated_depsgraph_get()); M = np.array(c.matrix_world.inverted()); fr = [v[:] for v in c.data.view_frame(scene=sc)]; lo, hi = np.min(fr, 0), np.max(fr, 0)
        def see(p):
            p = np.atleast_2d(p) @ M[:3, :3].T + M[:3, 3]; far = np.where(p[:, 2] < 0, -p[:, 2], np.nan); q = p[:, :2] / far[:, None] * -lo[2]
            return np.stack([(q[:, 0] - lo[0]) / (hi[0] - lo[0]), (hi[1] - q[:, 1]) / (hi[1] - lo[1]), far], 1)
        return see
    seen = lambda q: (q[:, 0] >= 0) & (q[:, 0] <= 1) & (q[:, 1] >= 0) & (q[:, 1] <= 1)

    def under(p, up):
        """the height of what is under a point, from `up` above it: figures, backdrops and hidden things passed; 0, the kit's floor, with nothing there"""
        o_ = Vector(p) + Vector((0, 0, up)); dg = bpy.context.evaluated_depsgraph_get()
        for _ in range(32):
            hit, q, _, _, ob, _ = sc.ray_cast(dg, o_, Vector((0, 0, -1)))
            if not hit: return 0.0, False
            if not (ob.get('character') or ob.get('hh_ink') or ob.get('hh_backdrop') or ob.hide_render or any(ob in ms for _, _, ms in held)): return q.z, True
            o_ = q - Vector((0, 0, 1e-4))
        return 0.0, False

    def in_sight(cam, pts, deep, i):
        """whether the picture shows the place where point i is that deep: the line from the lens to one of the points round it ends at it, or no farther
        before it than it is deep"""
        eye = cam.matrix_world.translation; dg = bpy.context.evaluated_depsgraph_get(); pts = pts[np.linalg.norm(pts - pts[i], axis=1) <= deep + 0.03]
        for p in pts[::max(1, len(pts) // 24)]:
            v = Vector(p) - eye; at, d = eye.copy(), v.normalized()
            for _ in range(8):
                hit, q, _, _, ob, _ = sc.ray_cast(dg, at, d)
                if not hit or (Vector(p) - q).length <= deep + 0.03 or (q - eye).length > v.length: return True
                if not (ob.get('hh_ink') or ob.hide_render): break
                at = q + d * 1e-4
        return False

    # every frame, once
    gaps = {}; wanted = [(p['who'], p['name'], i, t) for i, p in enumerate(T.get('movements') or ()) for t in p.get('touches') or ()]
    covers, meant = {}, [(p['who'], p['t'], {t['hand'] for t in p.get('touches') or () if t['on'] in FACE}) for p in T.get('movements') or ()]
    depths, props, twists, steps, heights, paths, tracks, heads, gaze, mouths = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
    held_out, arms_seen, hand_was, cut_side = {}, {}, {}, {}
    was = {}; outer = {}; unseen = set(); feet_seen = set(); grounded = True; bad_body = set()
    turn = lambda f, b: (f.arm.pose.bones[b].matrix @ f.arm.pose.bones[b].bone.matrix_local.inverted()).to_quaternion()
    missing += unread(T.get('shots')); parts, own, on = views(shots, T.get('shots')); framed = lambda t, f: f not in on or t in on[f]; middle = {}
    for l, a, b in shots:                                       # a camera that stands: the shot's own, at its middle; of one that cuts closer, at the middle of its widest view
        wide = []
        for p, x, y in parts:
            if own[p] == l: f = (x + y) // 2; sc.frame_set(f); wide.append((camera(f).evaluated_get(bpy.context.evaluated_depsgraph_get()).data.lens, f))
        f = min(wide)[1]; sc.frame_set(f); middle[l] = lens(camera(f))
    for f in range(1, nf + 1):
        sc.frame_set(f); cam = camera(f); see = lens(cam); label = shot_of(f)[0]; posed = {}
        there = [w for w in who.values() if any(not o.hide_render for o in w.body)]
        for w in there: posed[w.tag] = measures.points(w.body)
        def shape(tag, whole):
            tris = who[tag].tris if whole else who[tag].torso
            if (tag, whole) not in outer: outer[tag, whole] = measures.outside(posed[tag], tris)          # (as it stands when it is first asked)
            return measures.solid(posed[tag], tris, outer[tag, whole])
        solid = functools.lru_cache(None)(shape)
        for w in there:
            v = posed[w.tag]; q = see(v); shows = seen(q); M = np.array(w.arm.matrix_world); pb = w.arm.pose.bones; up = lambda limit: measures.scaled(limit, w.height)
            bone = lambda b, u: np.array(w.arm.matrix_world @ pb[b].head.lerp(pb[b].tail, u)); HM = M @ np.array(pb['head'].matrix); on_head = lambda y, z: (HM @ np.array([0, y, z, 1.0]))[:3]
            if f == 1 or w.tag not in was.get('control', set()):
                was.setdefault('control', set()).add(w.tag)
                if any(measures.depth(solid(w.tag, False), np.array([bone(b, u)])) <= 0 for b, u in CONTROLS): bad_body.add(w.tag); missing.append(f'{w.tag}: its body is too open to say what is inside it, so nothing is measured against it')
            eyes, top, chin, mid = (on_head(*w.P[k]) for k in ('eyes', 'top', 'chin', 'head_c'))
            # where the head is
            e, t, c, m = see(np.array([eyes, top, chin, mid]))
            if np.isfinite([*e, *t, *c]).all() and seen(np.array([e, m])).any(): heads.setdefault(w.tag, {})[f] = [round(float(x), 4) for x in (*e[:2], *m[:2], abs(t[1] - c[1]) * 1.15, t[1], c[1])]
            x = q[w.on['head'], 0]; x = x[np.isfinite(x)]
            if len(x) and x.max() > x.min(): cut_side.setdefault(w.tag, {})[f] = float((max(0.0, -x.min()) + max(0.0, x.max() - 1)) / (x.max() - x.min()))
            # what moves, through the camera that stands
            fixed = middle[label]; row = lambda k, pts: tracks.setdefault(w.tag, {}).setdefault(k, np.full((nf, len(pts), 2), np.nan)).__setitem__(f - 1, np.where(seen(see(pts))[:, None], fixed(pts)[:, :2] * [asp, 1], np.nan))
            if seen(see((eyes + top) / 2))[0] or not seen(see(chin))[0]: row('head', (eyes + top)[None] / 2)
            else: row('chin', chin[None])             # (a head cut off by the frame still nods)
            row('hands', np.array([bone('hand.' + sd, 0.35) for sd in 'LR']))
            for k, p in (('left hand', bone('hand.L', 1)), ('right hand', bone('hand.R', 1)), ('head', eyes), ('body', bone('hips', 0))):
                if k == 'body' or seen(see(p))[0]: paths.setdefault((w.tag, k), {})[f] = p
            # a hand before one's own head
            hv = w.on['head']; hv = hv[(v[hv] - HM[:3, 3]) @ HM[:3, 1] / (HM[:3, 1] @ HM[:3, 1]) > head_box(w.P)[2] - w.P['head_base']]      # (above the chin: hair that hangs on the chest is no face)
            face_ = measures.outline(q[hv, :2]) if len(hv) and seen(np.array([m]))[0] else None
            for sd in 'LR':
                h = q[w.on['hand.' + sd]]
                if face_ is None or not len(h) or not np.isfinite(h).all() or any(who_ == w.tag and sd in hs and a <= (f - 1) / fps <= b for who_, (a, b), hs in meant): continue
                covers.setdefault(w.tag, []).append((measures.covered(face_, measures.outline(h[:, :2])) if np.median(h[:, 2]) < m[2] else 0.0, f, f'the {LEFT[sd]} hand, before their own head'))
            # a hand on the place a movement lays it on
            for who_, name_, i, to in wanted:
                if who_ != w.tag or not to['t'][0] <= (f - 1) / fps <= to['t'][1]: continue
                head_ = to['on'] in FACE; zones = [Z.index(z) for z in (('head',) if head_ else ('spine', 'hips'))]; part = w.tris[np.isin(w.zone, zones)[w.tris].all(1)]; hand_ = v[w.on['hand.' + to['hand']]]; hand_ = hand_[::max(1, len(hand_) // 150)]
                if not len(hand_) or not len(part): continue
                b_ = pb['head' if head_ else 'spine']; at_ = w.arm.matrix_world @ b_.matrix @ b_.bone.matrix_local.inverted() @ Vector(to.get('place') or place(w.P, to['hand'], to['on'])[0])
                surface = BVHTree.FromPolygons(v.tolist(), part.tolist()); middle_ = surface.find_nearest(at_)[0]; near_ = around(w.height, float(np.ptp(head_box(w.P)[0])) * w.arm.scale[0] if head_ else None); far_ = max(near_, (middle_ - at_).length + up(measures.INSIDE))      # (the skin around the place, or what is nearest to it)
                gap = min([(q - Vector(p)).length for p in hand_ for q in surface.find_nearest(Vector(p))[:1] if (q - at_).length <= far_] + [float(np.linalg.norm(hand_ - np.array(middle_), axis=1).min())])
                key = (w.tag, i, to['hand'], to['on']); gaps[key] = min(gaps.get(key, (9.0, f, '')), (gap, f, f"the {LEFT[to['hand']]} hand, to the {to['on']} ({name_})"))
            # hands and held things
            for sd in 'LR':
                limb = np.concatenate([w.on['hand.' + sd], w.on['farm.' + sd]]); limb = limb[shows[limb]]; limb = limb[::min(4, max(1, len(limb) // 300))]
                for o in there if len(limb) else ():
                    if o.tag in bad_body: continue
                    d, i = measures.deepest(solid(o.tag, o is not w), v[limb])
                    if d > up(measures.INSIDE) and not in_sight(cam, v[limb], d, i): unseen.add('hand-through-body'); continue
                    by = np.linalg.inv(np.array(o.arm.matrix_world) @ np.array(o.arm.pose.bones['spine'].matrix)) @ np.array([*bone('hand.' + sd, 0.35), 1.0])
                    depths.setdefault((w.tag, o.tag), []).append((d, f, f'the {LEFT[sd]} hand, ' + ('in' if d > 0 else 'outside, nearest to') + (' their own body' if o is w else f' {o.tag}\'s body'), sd, by[:3] * o.arm.scale[0]))
                swing = [math.degrees(Vector(x.bone.tail_local - x.bone.head_local).angle((turn(w, y).inverted() @ turn(w, x.name)) @ Vector(x.bone.tail_local - x.bone.head_local))) for x, y in ((pb['uarm.' + sd], 'spine'), (pb['farm.' + sd], 'uarm.' + sd))]
                arm_ = np.concatenate([w.on['uarm.' + sd], w.on['farm.' + sd]])
                in_view = len(arm_) and shows[arm_].mean() > 0.25
                if in_view: arms_seen.setdefault((w.tag, sd), set()).add(f)
                if in_view and not any(con.target is w.arm and con.subtarget == 'hand.' + sd and con.influence > 0.5 for _, con, _ in held):
                    spine = turn(w, 'spine').inverted(); way = lambda b: np.array(spine @ (pb[b + '.' + sd].tail - pb[b + '.' + sd].head)); elbow, hand = (np.array(spine @ (pb[b + '.' + sd].head - pb['spine'].head)) for b in ('farm', 'hand')); far = 1 if sd == 'L' else -1
                    before, hand_was[w.tag, sd] = hand_was.get((w.tag, sd), (0, hand)), (f, hand)
                    if before[0] == f - 1 and np.linalg.norm(hand - before[1]) * w.arm.scale[0] <= up(KEPT) and far * hand[0] >= far * elbow[0] and measures.off(way('farm'), (0, 0, -1)) <= LOW:
                        held_out.setdefault(w.tag, []).append((measures.out(way('uarm'), sd), f, f'the {LEFT[sd]} arm'))
                if in_view and swing[0] <= HANGS and swing[1] <= STRAIGHT:
                    x = pb['uarm.' + sd]; tw = measures.twist(turn(w, 'spine').inverted() @ turn(w, x.name), (x.bone.tail_local - x.bone.head_local).normalized()); twists.setdefault(w.tag, []).append((abs(tw), f, f'the {LEFT[sd]} arm'))
            for prop, con, ms in held:
                if con.target is not w.arm or con.influence <= 0.5 or not ms: continue
                pv = measures.skin(measures.points(ms), measures.faces(ms)); pv = pv[seen(see(pv))]
                for o in there if len(pv) else ():
                    if o.tag in bad_body: continue
                    d, i = measures.deepest(solid(o.tag, o is not w), pv)
                    if d > up(measures.INSIDE) and not in_sight(cam, pv, d, i): unseen.add('hand-through-body'); continue
                    props.setdefault((w.tag, o.tag), []).append((d, f, f'{prop.name}, ' + ('in' if d > 0 else 'outside, nearest to') + (' their own body' if o is w else f' {o.tag}\'s body')))
            # the feet, when one is in the picture
            soles = {sd: w.on['foot.' + sd] for sd in 'LR'}; now_ = {}
            if any(shows[i].any() for i in soles.values()):
                feet_seen.add(w.tag); stands = {}
                for z in Z:
                    i = w.on[z]
                    if len(i): low = v[i][v[i][:, 2].argmin()]; floor, real = under(low, 0.15 * w.height); grounded = grounded and real; stands[z] = low[2] - floor
                    if len(i) and z.startswith('foot'): now_[z] = (v[i], v[i][:, 2] - floor <= up(TOUCHES))
                upright = lambda sd: (lambda d: d[2] > LEANS * np.linalg.norm(d))(bone('shin.' + sd, 0) - bone('shin.' + sd, 1))       # (the toes of one who kneels go into the floor, and nobody sees it)
                least = min(stands, key=stands.get); sunk = min(((stands[z], z) for z in stands if z.startswith('foot') and upright(z[-1])), default=(0, None))
                heights.setdefault(w.tag, []).append((-sunk[0], f, 'a foot is in the floor') if -sunk[0] > max(up(TOUCHES), stands[least]) else (stands[least], f, f'the lowest is the {least.split(".")[0]}'))
                before = was.get(w.tag, {}); on_feet = all(stands.get(z, 1) > up(FLOAT) for z in ('hips', 'thigh.L', 'thigh.R', 'shin.L', 'shin.R'))
                for z in now_ if on_feet and f not in first else ():
                    touch = now_[z][1] & before[z][1] if z in before else np.zeros(1, bool)
                    if touch.any(): steps.setdefault(w.tag, {}).setdefault(z, {})[f] = float(np.linalg.norm((now_[z][0] - before[z][0])[touch, :2], axis=1).min())
            was[w.tag] = now_
            # the eyes
            if w.tag in heads and f in heads[w.tag] and framed(w.tag, f):
                face = eyes - mid; face /= np.linalg.norm(face); others = [(np.array(o.arm.matrix_world) @ np.array(o.arm.pose.bones['head'].matrix) @ np.array([0, *o.P['eyes'], 1.0]))[:3] for o in who.values() if o is not w]
                gaze.setdefault(w.tag, {})[f] = measures.off(face, np.array(cam.matrix_world.translation) - eyes, [p - eyes for p in others])      # (one who isn't in the shot can still be looked at)
            if w.mouth: mouths.setdefault(w.tag, {})[f] = list(w.mouth['hh_images'])[int(w.mouth['hh_mouth'])]
            else: mouths.setdefault(w.tag, {})[f] = {k.name: k.value for o in w.meshes if o.data.shape_keys for k in o.data.shape_keys.key_blocks}
    print(f'TAKE CHECK {nf} frames gone through in {time.time() - began:.0f} s')

    for p in T.get('movements') or ():
        for hand in sorted({t['hand'] for t in p.get('touches') or () if t['on'] in FACE}) if p['who'] in who else (): missing.append(f'{p["who"]}\'s {LEFT[hand]} hand over the face from frame {round(p["t"][0] * fps) + 1} to {round(p["t"][1] * fps) + 1}: it belongs there ({p["name"]})')

    # the numbers
    lines = tagged(T.get('lines'), film)
    for (a, b), each in sorted(depths.items()):
        strict = round(measures.scaled(measures.INSIDE, who[a].height), 4)
        for name, some, lim, more in zip(('hand_depth', 'hand_rests'), resting(each, lambda f: shot_of(f)[0]), (strict, measures.RESTS), ({}, dict(sure=strict))):
            if some: numbers.append(number(name, a if a == b else f'{a} and {b}', 'hand-through-body', some, lim, 'm', **more))
    for (a, b), each in sorted(props.items()): lim = round(measures.scaled(measures.INSIDE, who[a].height), 4); numbers.append(number('prop_depth', a if a == b else f'{a} and {b}', 'hand-through-body', each, lim, 'm'))
    for t, w in who.items():
        up = lambda limit: round(measures.scaled(limit, w.height), 4)
        if any(k[0] == t for k in gaps): numbers.append(number('touch_gap', t, None, [g for k, g in gaps.items() if k[0] == t], up(measures.INSIDE), 'm'))
        if t in covers: numbers.append(number('face_covered', t, 'hand-over-face', covers[t], COVERS, 'of the head', least=OVER))
        if t in twists: numbers.append(number('arm_twist', t, 'arm-twisted', twists[t], TWIST, 'degrees', places=0, least=TURNED))
        if t in held_out: numbers.append(number('arm_out', t, 'arms-held-out', held_out[t], OUT[bool(w.P.get('rigid'))], 'degrees', places=0, least=HELD))
        for sd in 'LR':
            words = f'the {LEFT[sd]} arm'; gone = [x for x, some in (('is turned', twists), ('stands out', held_out)) if words not in {e[2] for e in some.get(t, [])}]
            if (t, sd) not in arms_seen: missing.append(f'{t}\'s {LEFT[sd]} arm: not in the picture')
            elif gone: missing.append(f'{t}\'s {LEFT[sd]} arm: how far it {" and ".join(gone)}, since it never ' + ('hangs down' if gone == ['is turned'] else 'rests' if 'is turned' in gone else 'rests beside the body'))
        if t in heights: numbers.append(number('foot_height', t, 'feet-slide-or-float', heights[t], up(FLOAT), 'm', least=3, **({} if grounded else {'floor': 'the kit\'s own, at 0: the scene has none to be seen'})))
        if t in steps:
            slid = sorted((a, b, d, z) for z, st in steps[t].items() for a, b, d in measures.slides(st)); far = max(slid, key=lambda s: s[2], default=(1, 1, 0.0, 'foot.')); lim = up(SLIDE); bad = [s for s in slid if s[2] > lim]
            numbers.append(dict(name='foot_slide', who=t, fault='feet-slide-or-float', value=round(far[2], 4), limit=lim, unit='m', ok=not bad, frame=far[1], frames=[[a, b] for a, b, *_ in bad], values=[round(d, 4) for _, _, d, _ in bad], **({'note': f'the {LEFT[far[3][-1]]} foot'} if slid else {})))
        elif t not in feet_seen: missing.append(f'{t}\'s feet: not in the picture')
        hips = paths.get((t, 'body')); each = [(d, f, f'the {k}') for (x, k), way in paths.items() if x == t for d, f in jumps(way, first, None if k == 'body' else hips) if k != 'body' or f in heads.get(t, {})]
        if each: numbers.append(number('jump', t, 'jerky', each, up(measures.JUMP), 'm'))
        for l in [l for l in lines if l['tag'] == t]:
            got = [gaze[t][f] for f in range(round((l['t'][0] + 0.3) * fps) + 1, min(nf, round(l['t'][1] * fps)) + 1) if f in gaze.get(t, {})]
            if got: lim = measures.LOOKS[len(who) > 1]; v = float(np.median(got)); f = round((l['t'][0] + l['t'][1]) / 2 * fps) + 1; numbers.append(dict(name='looks', who=t, fault='eyes-at-nothing', value=round(v), limit=lim, unit='degrees', ok=v <= lim, frame=f, frames=[] if v <= lim else [[round(l['t'][0] * fps) + 1, min(nf, round(l['t'][1] * fps))]], note=f'as they say "{str(l.get("text"))[:30]}"'))
        close = [(h, f) for f, h in heads.get(t, {}).items() if h[4] >= CLOSE and framed(t, f)]
        if close:
            numbers.append(number('framing', t, 'cut-off', [(h[6], f, 'the chin') for h, f in close], 0.65, 'of the height'))
            if any(f in cut_side.get(t, {}) for _, f in close): numbers.append(number('framing', t, 'cut-off', [(cut_side[t][f], f, 'the head\'s side') for _, f in close if f in cut_side[t]], SIDE, 'of its width', least=2))
            numbers.append(number('framing', t, 'cut-off', [(h[5], f, 'the head\'s top') for h, f in close], 0.08, 'of the height', ok=lambda v, lim: v >= lim, worst=min))
    whole = not any(o.get('character') and o['character'] not in who for o in sc.objects)      # (somebody who isn't measured may be the one who moves)
    still = still_parts(shots, tracks, nf - fps, {x for _, x, _ in parts} - set(first)) if whole else []; most = max((s for s in still), key=lambda s: (not s['end'], s['last'] - s['first']), default=None)
    if tracks and whole:
        n = most and most['last'] - most['first'] + 1; v = n if most else 0
        numbers.append(dict(name='nobody_moves', who='everybody', fault='frozen', value=v, limit=STATUE - 1, unit='frames', ok=v < STATUE or most['end'], frame=most['first'] if most else 1, frames=[[s['first'], s['last']] for s in still if s['last'] - s['first'] + 1 >= STATUE and not s['end']], values=[s['last'] - s['first'] + 1 for s in still if s['last'] - s['first'] + 1 >= STATUE and not s['end']]))
    for t in tracks:
        got = talking_still(shots, tracks[t], [(round(l['t'][0] * fps) + 1, min(nf, round(l['t'][1] * fps)), f'as they say "{str(l.get("text"))[:30]}"') for l in lines if l['tag'] == t])
        if got: v, f, words = max(got); numbers.append(dict(name='talks_still', who=t, fault='frozen', value=v, limit=STATUE - 1, unit='frames', ok=v < STATUE, frame=f, frames=[[f, f + n - 1] for n, f, _ in got if n >= STATUE], values=[n for n, _, _ in got if n >= STATUE], note=words))
    numbers += mouth_numbers(F, G, gd, T, J, who, mouths, nf, fps, missing)
    try: numbers += picture_numbers(clip, parts, {t: {f: h for f, h in hs.items() if framed(t, f)} for t, hs in heads.items()}, who, camera, sc, missing)
    except subprocess.CalledProcessError: missing.append('the light on the faces: the clip can\'t be read')
    except Exception as e: missing.append(f'the light on the faces: {type(e).__name__}: {e}')
    base = out[:-len('-numbers.json')] if out.endswith('-numbers.json') else out[:-5]; about = 'measured on the scene file it was rendered from (tools/blender/take_check.py). Frames are counted from 1.'
    A = dict(about=f'What a take\'s numbers say, {about}', generation=G, clip_sha1=filehash.sha1(clip), blend=os.path.relpath(blend, F), frames=nf, fps=fps, seconds=round(time.time() - began, 1), numbers=numbers, not_measured=missing, unseen=sorted(unseen),
             still=[dict({k: s[k] for k in ('first', 'last')}, moved={t: {k: round(v * H) for k, v in m.items()} for t, m in s['moved'].items()}) for s in still] if tracks and whole else None, still_px=H)
    for p, body in ((out, A), (base + '-heads.json', dict(about=f'Where each head is, {about} [the eyes\' x and y, the head\'s, how tall it is, its top, its chin], parts of the picture.', clip_sha1=A['clip_sha1'], heads=heads))):
        with open(p + '.part', 'w', encoding='utf-8') as fh: json.dump(body, fh, ensure_ascii=False, indent=None if 'heads' in body else 1); fh.write('\n')
        os.replace(p + '.part', p)
    for n in numbers: print('TAKE CHECK ' + said(n))
    for m in missing: print('TAKE CHECK not measured: ' + m)
    print(f'TAKE CHECK DONE {out} · {sum(n["ok"] for n in numbers)} hold, {sum(not n["ok"] for n in numbers)} past their limit · {A["seconds"]} s')


def tagged(lines, film):
    """a take's lines, each with the previz tag of who says it"""
    return [dict(l, tag=(film.fits(l.get('who', ''), l.get('character')) or ['_'.join(str(l.get('who', '')).upper().split())])[0]) for l in lines or []]


def mouth_numbers(F, G, gd, T, J, who, mouths, nf, fps, missing):
    """whether each mouth shows what its cue file asks for, worked out again as the render did (kit/faces.py). mouths: {tag: {frame: what it shows}}, without the
    frames in which the scene hides the character: nobody sees that mouth, and what is left out is said"""
    import model as models, style as styles
    from kit import beauty, faces as kf, moods
    lip = T['beauty'].get('lipsync') or {}
    if lip.get('mode') in (None, 'none') and not T.get('lines'): return []
    again = [p for p, h in (J.get('cues_sha1') or {}).items() if not os.path.isfile(os.path.join(F, p)) or filehash.sha1(os.path.join(F, p)) != h]
    if again: missing.append(f'the mouths against their cues: {", ".join(map(os.path.basename, again))} was made again since'); return []
    M = {}
    for t, c in T['beauty']['cast'].items():
        try: M[t] = dict(cid=c['cid'], version=c['version'], data=models.load(models.version_file(F, c['cid'], c['version'])))
        except Exception as e: missing.append(f'{t}\'s mouth against its cues: its model\'s record can\'t be read ({e})')
    B = SimpleNamespace(lines=sorted(T.get('lines') or [], key=lambda l: l['t'][0]), folder=gd, gen=G, fps=fps, frames=nf, models=M); out = []
    try: cues = kf.spoken(B, F)[0]
    except beauty.Refused as e: missing.append(f'the mouths against their cues: {e}'); return []
    hold = styles.load(None, film=F)['face']['min_hold_frames']
    for t, m in M.items():
        face = moods.whole(m['data'].get('face') or {})
        if t not in who or t not in mouths or face.get('mouth') not in kf.PLAYED: continue
        gone = measures.runs(set(range(1, nf + 1)) - set(mouths[t]))
        if gone: missing.append(f'{t}\'s mouth against its cues in frames {", ".join(f"{a} to {b}" for a, b in gone)}: hidden there')
        felt = moods.frames_of(T.get('feels') or [], t, fps, nf); asked = kf.play(face, cues.get(t), fps, nf, hold, [moods.shows(w) for w in felt])[1]
        if face['mouth'] == 'shape_keys':
            feels = (face.get('moods') or {}).values(); shut = {*kf.names_of(face.get('blink_key') or []), *(k for m in feels for k in m['lids'])}        # (the blinks aren't worked out here)
            names = sorted(({k for s in face['shapes'].values() for k in kf.mix(s)} | {k for m in feels for p in ('brows', 'mouth', 'talk') for k in m[p]}) - shut); at = lambda d: [round(float(d.get(k, 0.0)), 2) for k in names]
            tracks = kf.key_tracks(face, asked, felt, cues.get(t), fps); asked = [at({k: v[f] for k, v in tracks.items()}) for f in range(nf)]
        else: at = lambda d: d
        shown = [at(mouths[t][f]) if f in mouths[t] else x for f, x in enumerate(asked, 1)]
        bad = differs(shown, asked); v, f = max(bad, default=(0, 1))
        out.append(dict(name='mouth_cues', who=t, fault=None, value=v, limit=DIFFERS, unit='frames', ok=v <= DIFFERS, frame=f, frames=[[f, f + n - 1] for n, f in bad if n > DIFFERS], note='' if v <= DIFFERS else 'a fault of the tools, not of the scene: a redo would repeat it, tell the user'))
    return out


def picture_numbers(clip, shots, heads, who, camera, sc, missing):
    """the light on the faces, on the middle frame of each shot of the clip, or of each view inside one, with what each part of it shows by the scene file"""
    import bpy, look_check
    from kit.stills import LIMITS, measure
    at = [(a + b) // 2 for _, a, b in shots]; w, h = sc.render.resolution_x, sc.render.resolution_y; out = {}; pale = set()
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', clip, '-an', '-vf', 'select=' + '+'.join(f'eq(n\\,{f - 1})' for f in at) + f',scale={w}:{h},format=rgb24', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'], stdin=subprocess.DEVNULL, capture_output=True, check=True)
    px = np.frombuffer(r.stdout, np.uint8).reshape(-1, h, w, 3)
    for f, im in zip(at, px):
        there = [t for t in who if f in heads.get(t, {}) and any(not o.hide_render for o in who[t].body)]
        if not there: continue
        sc.frame_set(f); cam = camera(f); people = {t: dict(arm=who[t].arm, **look_check.skin_of(t, who[t].meshes)) for t in there}
        what = look_check.seen(cam, people); bpy.context.view_layer.update()
        for t, m in zip(people, what):
            n = measure(im[::-1] / 255.0, m)
            if people[t]['white']: pale.add(t)          # (in any of the shots: in another a wide-open mouth may be most of the face)
            if n['blown'] is not None: out.setdefault((t, 'blown'), []).append((n['blown'], f, None))
            if n['edge'] is not None: out.setdefault((t, 'edge'), []).append((n['edge'], f, f'the {n["side"]} side'))
    for o in [o for o in bpy.data.objects if o.name.startswith('look-posed')]: bpy.data.objects.remove(o)
    out = {k: v for k, v in out.items() if k[1] != 'blown' or k[0] not in pale}; missing += [f'whether {t}\'s face is burnt out: it is white by its own colour, or drawn without light, so the picture decides' for t in sorted(pale)]
    got = [number('blown', t, 'face-blown-out', each, LIMITS['blown'], 'of the skin') if k == 'blown' else number('edge', t, 'melts-into-background', each, LIMITS['edge'], '', ok=lambda v, lim: v >= lim, worst=min) for (t, k), each in sorted(out.items())]
    of = lambda f: next([a, b] for _, a, b in shots if a <= f <= b); return [dict(n, frames=[of(f) for f, _ in n['frames']], values=[v[0] for v in n['values']]) for n in got]      # (one frame speaks for its shot)


if __name__ == '__main__': main()
