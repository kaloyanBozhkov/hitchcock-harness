"""A village street on a sunny afternoon: houses on both sides, trees, hills, the sun on the right (tools/blender/place.py says how)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# in a film, $FILM/locations/<LID>-<name>/village.py, that line is:
# sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../../tools/blender')))
from place import *

place('village')
sky('#6fb3ea', '#d9f0fb')
floor('#8cc46f', board=0.5, far=40)
box((0, 14, -0.02), (1.7, 34, 0.04), '#d9c49a', bevel=0)                             # the street
for x, y, r in ((-11, 38, 11), (-4, 41, 14), (3, 43, 12), (10, 40, 15), (17, 38, 10)): ball((x, y, -1.4 * r), r, '#86bd8c', (0.45, 0.3, 1))
house(-2.0, 4.2, 1.9, 2.1, '#f2dcc0', '#c8674f')
house(2.4, 6.0, 2.1, 2.5, '#bcd8dc', '#5f7fae')
house(-2.9, 9.5, 2.3, 2.6, '#f0c3b0', '#8a6bae')
house(3.4, 12.5, 2.4, 2.4, '#f4e6b8', '#c8674f')
tree(1.35, 3.6, 1.9, '#6fae5c'); tree(-1.5, 7.6, 2.6, '#5fa060'); tree(1.9, 10.5, 3.0, '#7cba62')
light('right', '#fff0d2', outdoors=True)
picture()
