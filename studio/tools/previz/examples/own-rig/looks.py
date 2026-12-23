"""An own-rig scene's look measure (#94, story 76c), for its --looks flag: how far a figure's gaze (its head to its eyes,
as look_at() and the facts measure it: an own rig's look bone's head to its look.eyes) is off a point at each time, and
where its eyes are:
    LOOK FOX at 13.00s: 0.3 deg off the point (4.80, 3.40, 0.30); eyes (6.47, 2.62, 0.39); gaze yaw -21.0 pitch -8.1
(the gaze's yaw and pitch in the figure's own frame: yaw + to its left, pitch + up)
point: a world point, or a function of t (another figure's eyes: lambda t: eyes_world('BEN', t))."""
import math
from mathutils import Vector
from kit import eyes_world, head_world, facing_now


def report(fig, point, times):
    xyz = lambda v: '(%.2f, %.2f, %.2f)' % tuple(v)
    for t in times:
        p = Vector(point(t) if callable(point) else point); ey = eyes_world(fig, t); g = ey - head_world(fig, t)
        a = math.radians(-(facing_now(fig, t) + 90)); x, y = g.x * math.cos(a) - g.y * math.sin(a), g.x * math.sin(a) + g.y * math.cos(a)
        print('LOOK %s at %.2fs: %.1f deg off the point %s; eyes %s; gaze yaw %.1f pitch %.1f' % (
            fig, t, math.degrees(g.angle(p - ey, 0.0)), xyz(p), xyz(ey), math.degrees(math.atan2(x, -y)), math.degrees(math.atan2(g.z, math.hypot(x, y)))))
