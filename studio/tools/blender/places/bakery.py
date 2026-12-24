"""A small bakery in the morning: tiles, three shelves of bread, a window on the left, warm lamps (tools/blender/place.py says how)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# in a film, $FILM/locations/<LID>-<name>/bakery.py, that line is:
# sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../../tools/blender')))
from place import *

place('bakery')
wall('#94c4c4'); floor('#c09c81')
for z in (1.25, 1.85, 2.45): shelf(0.45, z, 2.5, '#b98f73', ('#dca56c', '#e7bb80', '#cf935d', '#eccda2', '#efb3b5', '#f3e7cd'))
window(-1.45, 1.15, 1.05, 1.5, '#f3e7cd')
for x in (-1.8, -1.1): box((x, BACK - 0.2, 1.12), (0.17, 0.17, 0.2), '#eeb4b6'); ball((x, BACK - 0.2, 1.3), 0.14, '#adcbad')
for x, z in ((-0.35, 2.9), (0.6, 2.75)): lamp(x, 1.9, z, '#95705a')
counter(0.4, 1.9, 3.4, '#e9cbbc', '#f3e7cd')
for x, c in ((-0.8, '#efb3b5'), (1.0, '#e7bb80')): ball((x, 1.75, 0.9), 0.14, c, (1.1, 1.1, 0.8)); ball((x, 1.75, 1.12), 0.035, '#f3e7cd')
light('left', '#ffeccf')
picture()
