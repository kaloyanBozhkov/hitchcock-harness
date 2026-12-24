"""A cute baker with a round belly and a soft cap, 1.0 m: what the Modeler adds to the build guide's parts (hand_built.py
--extra; it runs after recipes/model.md's COLOURS, colour, part and GUIDE). The head is a little lower under the cap and the
eyes come back with its front; the belly is fused into the shirt, the cap rides the head as it is."""
COLOURS.update({'Cap': (0.9, 0.88, 0.95), 'Hair': (0.18, 0.09, 0.04)})
part('head', 'ellipsoid', (0.0, 0.0, 0.838), (0.30, 0.29, 0.28), 'Skin')
part('cap', 'ellipsoid', (0.0, 0.01, 0.955), (0.24, 0.24, 0.09), 'Cap', fuse=False)
part('belly', 'ellipsoid', (0.0, -0.03, 0.545), (0.17, 0.15, 0.15), 'Shirt')
eyes = GUIDE['eyes']
for side, centre, way in zip('LR', eyes['centres'], (1, -1)):
    part('eye.' + side, 'ellipsoid', (centre[0], centre[1] + 0.005, centre[2]), eyes['size'], 'Eyes', fuse=False, turn=way * eyes['turn'])
