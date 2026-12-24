"""A grumpy blocky baker in a flat cap, 0.9 m: what the Modeler adds to the build guide's parts (hand_built.py --extra; it
runs after recipes/model.md's COLOURS, colour, part and GUIDE). Worth copying:
- the costume is thick boxes that stand well out of the body, in a few plain colours far apart from each other;
- each piece sits on one part: the bib on the chest, the apron's front on the hips, so neither has to bend;
- the head is a little lower under the cap, so the cap's top is the height, and the cap overhangs it on every side;
- the sleeves are rolled (the forearms wear Skin), the boots are a box over the end of each leg;
- the moustache is two halves with a gap, over a bare mouth zone, so face.py does not take it for the mouth;
- places come from the guide's own parts, so they fit whatever the height."""
COLOURS.update({'Shirt': (0.10, 0.24, 0.42), 'Trousers': (0.15, 0.09, 0.06), 'Shoes': (0.045, 0.03, 0.025),
                'Cap': (0.30, 0.25, 0.20), 'Apron': (0.88, 0.80, 0.64), 'Hair': (0.09, 0.045, 0.025)})
for name in ('Shirt', 'Trousers', 'Shoes'):
    colour(name)
P, h = GUIDE['parts'], GUIDE['height']
head, chest, hips = P['head'], P['spine'], P['hips']
face, front = head['centre'][1] - head['size'][1] / 2, chest['centre'][1] - chest['size'][1] / 2
wide, low = head['size'][0], head['centre'][2] - head['size'][2] / 2
belt, neck = hips['centre'][2] + hips['size'][2] / 2, chest['centre'][2] + chest['size'][2] / 2
top = h - 0.028 * h
part('head', 'box', (0, 0, (low + top) / 2), (wide, wide, top - low), 'Skin')
part('hair', 'box', (0, 0.03 * h, h - 0.105 * h), (1.06 * wide, 0.8 * wide, 0.12 * h), 'Hair', fuse=False)
part('cap', 'box', (0, 0.004 * h, h - 0.029 * h), (1.18 * wide, 1.18 * wide, 0.058 * h), 'Cap', fuse=False)
part('cap.peak', 'box', (0, face - 0.045 * h, h - 0.046 * h), (0.9 * wide, 0.09 * h, 0.018 * h), 'Cap', fuse=False)
part('nose', 'box', (0, face - 0.006 * h, 0.861 * h), (0.038 * h, 0.044 * h, 0.03 * h), 'Skin', fuse=False)
part('bib', 'box', (0, front + 0.004 * h, (belt + neck) / 2 - 0.02 * h), (0.17 * h, 0.036 * h, neck - belt - 0.05 * h), 'Apron', fuse=False)
part('pocket', 'box', (0, front - 0.01 * h, belt + 0.06 * h), (0.08 * h, 0.024 * h, 0.055 * h), 'Cap', fuse=False)
part('apron', 'box', (0, front + 0.002 * h, hips['centre'][2] - 0.004 * h), (0.225 * h, 0.036 * h, hips['size'][2]), 'Apron', fuse=False)
part('strings', 'box', (0, 0, belt - 0.013 * h), (1.01 * hips['size'][0], 1.03 * hips['size'][1], 0.02 * h), 'Apron', fuse=False)
for side, x in (('L', 1), ('R', -1)):
    farm, uarm, shin = P['farm.' + side], P['uarm.' + side], P['shin.' + side]
    part('farm.' + side, 'box', farm['centre'], farm['size'], 'Skin')
    cuff = farm['centre'][0] - x * (farm['size'][0] / 2 + 0.002 * h)
    part('cuff.' + side, 'box', (cuff, 0, uarm['centre'][2]), (0.036 * h, 1.1 * uarm['size'][1], 1.1 * uarm['size'][2]), 'Apron', fuse=False)
    part('boot.' + side, 'box', (shin['centre'][0], 0, 0.082 * h), (1.1 * shin['size'][0], 1.1 * shin['size'][1], 0.075 * h), 'Shoes', fuse=False)
    part('strap.' + side, 'box', (x * 0.068 * h, 0, 0.7 * h), (0.032 * h, 1.1 * chest['size'][1], 0.05 * h), 'Apron', fuse=False)
    part('moustache.' + side, 'box', (x * 0.031 * h, face - 0.004 * h, 0.834 * h), (0.054 * h, 0.028 * h, 0.022 * h), 'Hair', fuse=False)
    part('brow.' + side, 'box', (x * 0.056 * h, face - 0.004 * h, 0.914 * h), (0.064 * h, 0.022 * h, 0.014 * h), 'Hair', fuse=False)
