"""The own-rig scenes' --feet measure (#76, story 76b): how well a walk's clip matches its path. Each rig.feet bone's contact
(the middle of its lowest vertices on the posed meshes, every skinned one's, those weighted most to it or a bone under it) is followed in the
world every frame of a walk's steady part (its first and last XFADE + 0.25 s
left out: the crossfades); a frame where it is within 1 % of the height of its lowest in that window is planted, and a
planted run of 3 frames or more is a step. Per step the slide is how far the foot moves over the floor (m); the drift is
the planted feet's mean move along the way the body goes, against the root's speed (0 %: they stay where they were put
down while the body passes over them; a clip played too slowly drags them forward, too fast slides them back).
Prints FEET <tag> <t0>-<t1> s: steps, slide mean and worst per step (m), the drift (%), and the clip's rate."""
import math
import bpy
from mathutils import Vector
from kit.core import S, F
from kit.figures import FIGS
from kit import clips


def _contact(mesh, feet, rig):
    """each foot's vertices: those whose strongest weight is the foot bone or a bone under it"""
    fam = {b: {b} | {c.name for c in rig.data.bones[b].children_recursive} for b in feet}
    names = {g.index: g.name for g in mesh.vertex_groups}; out = {b: [] for b in feet}
    for v in mesh.data.vertices:
        if not v.groups: continue
        g = max(v.groups, key=lambda x: x.weight); n = names.get(g.group)
        for b in feet:
            if n in fam[b]: out[b].append(v.index)
    return out


def report(tag, t0, t1, trace=False):
    e = FIGS[tag]; rig = e['rig']; root = e['arm']; feet = e['record'].get('feet') or []
    if not feet: print('FEET %s: no rig.feet, nothing measured' % tag); return None
    meshes = [o for o in root.children_recursive if o.type == 'MESH' and o.vertex_groups]
    vs = {o: _contact(o, feet, rig) for o in meshes}; feet = [b for b in feet if any(v[b] for v in vs.values())]
    if not feet: print('FEET %s: no contact vertices (no vertex weighted most to a rig.feet bone or one under it)' % tag); return None
    lo, hi = F(t0 + clips.XFADE + 0.25), F(t1 - clips.XFADE - 0.25); band = 0.01 * e['height']
    pts = {b: [] for b in feet}; rootp = []
    for f in range(lo, hi + 1):
        S.sc.frame_set(f); rootp.append(root.matrix_world.translation.copy())
        w = {b: [] for b in feet}; dg = bpy.context.evaluated_depsgraph_get()
        for o in meshes:
            ev = o.evaluated_get(dg); me = ev.to_mesh(); M = ev.matrix_world
            for b in feet: w[b] += [M @ me.vertices[i].co for i in vs[o][b]]
            ev.to_mesh_clear()
        for b in feet:
            z0 = min(p.z for p in w[b]); low = [p for p in w[b] if p.z <= z0 + band / 2]
            pts[b].append(sum(low, Vector()) / len(low))        # where the foot meets the floor: its lowest vertices' middle
    if trace:
        b = feet[0]
        for i in range(0, min(len(rootp), 60)):
            print('FEET trace %d root %.4f %.4f foot %s %.4f %.4f %.4f' % (lo + i, rootp[i].x, rootp[i].y, b, pts[b][i].x, pts[b][i].y, pts[b][i].z))
    n = len(rootp); vel = [(rootp[min(i + 1, n - 1)] - rootp[max(i - 1, 0)]).xy / max(1, min(i + 1, n - 1) - max(i - 1, 0)) for i in range(n)]
    root_speed = sum(v.length for v in vel) / n
    zmin = {b: min(p.z for p in pts[b]) for b in feet}; tol = band
    slides, drift, frames = [], 0.0, 0
    for b in feet:
        run = []
        for i, p in enumerate(pts[b] + [None]):
            if p is not None and p.z <= zmin[b] + tol: run.append(i); continue
            if len(run) >= 3:
                d = (pts[b][run[-1]] - pts[b][run[0]]).xy
                slides.append(d.length)
                for j in run[:-1]:          # the foot's move over the floor, along the way the body goes (+ dragged forward)
                    u = vel[j].normalized() if vel[j].length > 1e-9 else vel[j]
                    drift += (pts[b][j + 1] - pts[b][j]).xy.dot(u); frames += 1
            run = []
    if not slides: print('FEET %s %.2f-%.2f s: no planted step found' % (tag, t0, t1)); return None
    match = 100.0 * (drift / frames) / root_speed if root_speed > 1e-9 else float('nan')
    rate = next((p['rate'] for p in e['plays'] if p['verb'] in ('walk', 'run') and abs(p['t0'] - t0) < 1e-6), None)
    out = dict(steps=len(slides), slide_mean=sum(slides) / len(slides), slide_worst=max(slides), match_pct=match,
               root_mps=root_speed * S.fps, rate=rate)
    print('FEET %s %.2f-%.2f s: %d steps, slide mean %.4f m, worst %.4f m per step; planted feet drift %+.2f %% of the root\'s '
          '%.3f m/s along the way (+ forward: the clip too slow; - back: too fast); clip rate %s' % (
              tag, t0, t1, out['steps'], out['slide_mean'], out['slide_worst'], match, out['root_mps'], '%.4fx' % rate if rate else '-'))
    return out


def stall(tag, t0, t1):
    """a loop that holds a frame at its wrap (a stall): the walk clip's action (the appended copy the strips play) at its
    loop point against its first frame (the most any curve differs: 0 when the loop is closed there), and every frame of
    a walk's steady part as played, the most any bone turns from the frame before (armature space, degrees); a frame
    under 0.05 deg is a held frame. Prints STALL <tag> <t0>-<t1> s: the loop point, the held frames, the smallest step"""
    from kit.cast import action_curves
    e = FIGS[tag]; rig = e['rig']; f = e['facts'][e['record']['clips']['walk']['action']]
    a0 = f['frames'][0]; at = a0 + (f.get('cycle_frames') or f['frames'][1] - a0); act = e['actions']['walk']
    gap = max((abs(fc.evaluate(at) - fc.evaluate(a0)) for fc in action_curves(act)), default=0.0)
    last = max((abs(fc.evaluate(at - 1) - fc.evaluate(a0)) for fc in action_curves(act)), default=0.0)   # what an open loop held
    lo, hi = F(t0 + clips.XFADE + 0.25), F(t1 - clips.XFADE - 0.25); prev, steps = None, []
    for fr in range(lo, hi + 1):
        S.sc.frame_set(fr); q = {pb.name: pb.matrix.to_quaternion() for pb in rig.pose.bones}
        if prev is not None:
            steps.append((max(math.degrees(prev[k].rotation_difference(v).angle) for k, v in q.items()), fr))
        prev = q
    held = [fr for s, fr in steps if s < 0.05]
    print('STALL %s %.2f-%.2f s: walk loop point %s at frame %g, its curves %.5f off the first frame\'s (the last frame %.5f); '
          '%d held frame(s)%s in %d played; the smallest step %.3f deg (frame %d)' % (tag, t0, t1, f.get('loop_point'), at, gap, last, len(held),
                                                                  (' at ' + ', '.join(map(str, held[:12]))) if held else '',
                                                                  len(steps), min(steps)[0], min(steps)[1]))
    return held
