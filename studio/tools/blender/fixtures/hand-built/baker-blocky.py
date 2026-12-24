"""A grumpy blocky baker in a flat cap, 0.9 m: what the Modeler adds to the build guide's parts (hand_built.py --extra; it
runs after recipes/model.md's COLOURS, colour, part and GUIDE). The head is a little lower under the cap, so the cap's top
is the height; the belly and the bib grow forward, no wider than the chest; the moustache is two halves over a bare mouth
zone, so face.py does not take it for the mouth."""
COLOURS.update({'Cap': (0.85, 0.82, 0.75), 'Apron': (0.88, 0.86, 0.80), 'Hair': (0.18, 0.09, 0.04)})
part('head', 'box', (0.0, 0.0, 0.782), (0.225, 0.225, 0.214), 'Skin')
part('cap', 'box', (0.0, -0.006, 0.877), (0.245, 0.255, 0.046), 'Cap', fuse=False)
part('cap.peak', 'box', (0.0, -0.15, 0.862), (0.2, 0.06, 0.012), 'Cap', fuse=False)
part('belly', 'box', (0.0, -0.03, 0.535), (0.126, 0.13, 0.08), 'Shirt')
part('bib', 'box', (0.0, -0.0975, 0.54), (0.1, 0.006, 0.07), 'Apron', fuse=False)
part('nose', 'box', (0.0, -0.118, 0.772), (0.026, 0.02, 0.022), 'Skin', fuse=False)
for side, x in (('L', 0.05), ('R', -0.05)):
    part('moustache.' + side, 'box', (0.5 * x, -0.114, 0.755), (0.04, 0.01, 0.014), 'Hair', fuse=False)
    part('brow.' + side, 'box', (x, -0.115, 0.822), (0.05, 0.01, 0.01), 'Hair', fuse=False)
