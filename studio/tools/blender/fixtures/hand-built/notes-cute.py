"""The notes "a rounder belly, a smaller hat" on baker-cute.py: what a later round sends (hand_built.py --from 1 --round 2
--extra; its parts are taken over from the built file, so only what the notes name is here: the belly, the cap's puffs, and
the buttons, which stand on the belly)."""
COLOURS.update({'Shirt': (0.88, 0.76, 0.56), 'Cap': (0.93, 0.89, 0.84), 'Scarf': (0.60, 0.06, 0.05)})
h = GUIDE['height']
at = lambda *v: [c * h for c in v]
part('belly', 'ellipsoid', at(0, -0.03, 0.47), at(0.3, 0.3, 0.27), 'Shirt')
part('puff', 'ellipsoid', at(0, 0, 0.965), at(0.24, 0.23, 0.07), 'Cap')
for side, way in (('L', 1), ('R', -1)):
    part('puff.' + side, 'ellipsoid', at(way * 0.07, 0, 0.96), at(0.13, 0.18, 0.07), 'Cap')
for n, (y, z) in enumerate(((-0.082, 0.575), (-0.128, 0.52), (-0.143, 0.465))):
    part('button.%d' % n, 'ellipsoid', at(0, y, z), at(0.028, 0.08, 0.028), 'Scarf', fuse=False)
