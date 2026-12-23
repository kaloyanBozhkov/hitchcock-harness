"""The own-rig scenes' --feet measure (#76, story 76b): how well a walk's clip matches its path. Each rig.feet bone's end
nearer the floor at rest is followed in the world every frame of a walk's steady part (its first and last XFADE + 0.25 s
left out: the crossfades); a frame where it is within 1.5 % of the height of its lowest in that window is planted, and a
planted run of 3 frames or more is a step. Per step the slide is how far the foot moves over the floor (m); the match is
the planted feet's mean speed over the floor against the root's (0 %: they stand still while the body passes over them).
Prints FEET <tag> <t0>-<t1> s: steps, slide mean and worst per step (m), the match (%), and the clip's rate."""
import math
import bpy
from mathutils import Vector
from kit.core import S, F
from kit.figures import FIGS
from kit import clips


def report(tag, t0, t1, trace=False):
    e = FIGS[tag]; rig = e['rig']; root = e['arm']; feet = e['record'].get('feet') or []
    if not feet: print('FEET %s: no rig.feet, nothing measured' % tag); return None
    end = {}
    for b in feet:
        bb = rig.data.bones[b]; end[b] = 'head' if bb.head_local.z < bb.tail_local.z else 'tail'
    lo, hi = F(t0 + clips.XFADE + 0.25), F(t1 - clips.XFADE - 0.25)
    pts = {b: [] for b in feet}; rootp = []
    for f in range(lo, hi + 1):
        S.sc.frame_set(f); rootp.append(root.matrix_world.translation.copy())
        for b in feet:
            pb = rig.pose.bones[b]; pts[b].append(rig.matrix_world @ (pb.head if end[b] == 'head' else pb.tail))
    if trace:
        b = feet[0]
        for i in range(0, min(len(rootp), 60)):
            print('FEET trace %d root %.4f %.4f foot %s %.4f %.4f %.4f' % (lo + i, rootp[i].x, rootp[i].y, b, pts[b][i].x, pts[b][i].y, pts[b][i].z))
    n = len(rootp); root_speed = sum(((rootp[i + 1] - rootp[i]).xy.length for i in range(n - 1))) / max(1, n - 1)
    zmin = {b: min(p.z for p in pts[b]) for b in feet}; tol = 0.015 * e['height']
    slides, speeds = [], []
    for b in feet:
        run = []
        for i, p in enumerate(pts[b] + [None]):
            if p is not None and p.z <= zmin[b] + tol: run.append(p); continue
            if len(run) >= 3:
                slides.append((run[-1] - run[0]).xy.length)
                speeds += [(run[j + 1] - run[j]).xy.length for j in range(len(run) - 1)]
            run = []
    if not slides: print('FEET %s %.2f-%.2f s: no planted step found' % (tag, t0, t1)); return None
    match = 100.0 * (sum(speeds) / len(speeds)) / root_speed if root_speed > 1e-9 else float('nan')
    rate = next((p['rate'] for p in e['plays'] if p['verb'] in ('walk', 'run') and abs(p['t0'] - t0) < 1e-6), None)
    out = dict(steps=len(slides), slide_mean=sum(slides) / len(slides), slide_worst=max(slides), match_pct=match,
               root_mps=root_speed * S.fps, rate=rate)
    print('FEET %s %.2f-%.2f s: %d steps, slide mean %.4f m, worst %.4f m per step; planted feet move at %.2f %% of the '
          'root\'s %.3f m/s; clip rate %s' % (tag, t0, t1, out['steps'], out['slide_mean'], out['slide_worst'], match,
                                             out['root_mps'], '%.4fx' % rate if rate else '-'))
    return out
