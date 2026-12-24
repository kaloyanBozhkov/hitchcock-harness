"""A cute baker with a round belly and a puffy cap, 1.0 m: what the Modeler adds to the build guide's parts (hand_built.py
--extra; it runs after recipes/model.md's COLOURS, colour, part and GUIDE). Worth copying:
- the shape is big round parts fused into each other: the belly into the jacket, the ears and the nose into the head, the
  cap a band and three puffs;
- the head is a little lower under the cap, so the cap's top is the height, and the eyes come back with its front;
- the hair is lumps on the back of the head, none reaching in front of its middle: a skin hidden inside the head would
  stand between the face and the bone, and the eyes would get no weights from it;
- the small things that are not fused (eyes, brows, buttons, scarf) go deep into the body and stand out a little, so the
  rig's weights find the bones through them;
- one strong colour, the red of the scarf, the buttons and the shoes, against pale clothes."""
COLOURS.update({'Shirt': (0.88, 0.76, 0.56), 'Trousers': (0.28, 0.16, 0.11), 'Shoes': (0.50, 0.09, 0.06),
                'Cap': (0.93, 0.89, 0.84), 'Scarf': (0.60, 0.06, 0.05), 'Hair': (0.17, 0.075, 0.03)})
for name in ('Shirt', 'Trousers', 'Shoes'):
    colour(name)
h, eyes = GUIDE['height'], GUIDE['eyes']
at = lambda *v: [c * h for c in v]
part('head', 'ellipsoid', at(0, 0, 0.822), at(0.33, 0.31, 0.27), 'Skin')
part('hair', 'ellipsoid', at(0, 0.098, 0.84), at(0.26, 0.15, 0.19), 'Hair')
part('nose', 'ellipsoid', at(0, -0.152, 0.828), at(0.036, 0.04, 0.032), 'Skin')
part('belly', 'ellipsoid', at(0, -0.022, 0.475), at(0.275, 0.27, 0.25), 'Shirt')
part('scarf', 'ellipsoid', at(0, 0, 0.65), at(0.155, 0.15, 0.036), 'Scarf', fuse=False)
part('band', 'ellipsoid', at(0, 0, 0.925), at(0.27, 0.262, 0.07), 'Cap')
part('puff', 'ellipsoid', at(0, 0, 0.955), at(0.3, 0.28, 0.09), 'Cap')
for side, centre, way in zip('LR', eyes['centres'], (1, -1)):
    part('puff.' + side, 'ellipsoid', at(way * 0.095, 0, 0.95), at(0.17, 0.22, 0.085), 'Cap')
    part('hair.' + side, 'ellipsoid', at(way * 0.118, 0.066, 0.845), at(0.12, 0.14, 0.17), 'Hair')
    part('ear.' + side, 'ellipsoid', at(way * 0.168, -0.01, 0.815), at(0.055, 0.055, 0.075), 'Skin')
    part('eye.' + side, 'ellipsoid', (centre[0], centre[1] + 0.006 * h, 0.836 * h), eyes['size'], 'Eyes', fuse=False, turn=way * eyes['turn'])
    part('brow.' + side, 'ellipsoid', at(way * 0.064, -0.102, 0.892), at(0.062, 0.084, 0.014), 'Hair', fuse=False, turn=way * 24)
    part('cuff.' + side, 'ellipsoid', at(way * 0.345, 0, 0.61), at(0.055, 0.12, 0.12), 'Shirt')
    part('hand.' + side, 'ellipsoid', at(way * 0.398, 0, 0.61), at(0.104, 0.125, 0.115), 'Skin')
for n, (y, z) in enumerate(((-0.082, 0.575), (-0.112, 0.52), (-0.122, 0.465))):
    part('button.%d' % n, 'ellipsoid', at(0, y, z), at(0.028, 0.08, 0.028), 'Scarf', fuse=False)
