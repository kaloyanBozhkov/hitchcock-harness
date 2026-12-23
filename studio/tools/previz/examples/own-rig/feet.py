"""The own-rig scenes' --feet measure (#76, story 76b): how well a walk's clip matches its path. Each rig.feet bone's contact
(the middle of its lowest vertices on the posed mesh, those weighted most to it or a bone under it) is followed in the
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
    mesh = max((o for o in root.children_recursive if o.type == 'MESH' and o.vertex_groups), key=lambda o: len(o.data.vertices))
    vs = _contact(mesh, feet, rig); feet = [b for b in feet if vs[b]]
    lo, hi = F(t0 + clips.XFADE + 0.25), F(t1 - clips.XFADE - 0.25); band = 0.01 * e['height']
    pts = {b: [] for b in feet}; rootp = []
    for f in range(lo, hi + 1):
        S.sc.frame_set(f); rootp.append(root.matrix_world.translation.copy())
        ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); M = ev.matrix_world
        for b in feet:
            w = [M @ me.vertices[i].co for i in vs[b]]; z0 = min(p.z for p in w); low = [p for p in w if p.z <= z0 + band / 2]
            pts[b].append(sum(low, Vector()) / len(low))        # where the foot meets the floor: its lowest vertices' middle
        ev.to_mesh_clear()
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
    """a loop that holds a frame at its wrap (a stall): every frame of a walk's steady part, the most any bone of the rig
    turns from the frame before (armature space, degrees); a frame whose step is under a tenth of the median is a stall.
    Prints STALL <tag> <t0>-<t1> s: the stalls (their frames), the smallest step and the median"""
    e = FIGS[tag]; rig = e['rig']
    lo, hi = F(t0 + clips.XFADE + 0.25), F(t1 - clips.XFADE - 0.25); prev, steps = None, []
    for f in range(lo, hi + 1):
        S.sc.frame_set(f); q = {pb.name: pb.matrix.to_quaternion() for pb in rig.pose.bones}
        if prev is not None:
            steps.append((max(math.degrees(prev[k].rotation_difference(v).angle) for k, v in q.items()), f))
        prev = q
    med = sorted(s for s, f in steps)[len(steps) // 2]; low = [f for s, f in steps if s < 0.1 * med]
    print('STALL %s %.2f-%.2f s: %d stall frame(s)%s; the smallest step %.3f deg (frame %d), the median %.3f deg' % (
        tag, t0, t1, len(low), (' at ' + ', '.join(map(str, low[:12]))) if low else '', min(steps)[0], min(steps)[1], med))
    return low
