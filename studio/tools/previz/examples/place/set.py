"""A small room to learn from and to test with: copy it to $FILM/places/<name>/set.py (tools/blender/realset.py says how a place is made)."""
from realset import *

o = switches(time=('evening', 'day'), sofa='#4d70b4', walls='#c98f6a', lights=True)
W, D, H = 5.0, 4.6, 2.6
room(W, D, H, walls=o.walls, floor='#b87446', ceiling='#a5826a', trim='#f0dcc0')
with on('N'): window(-1.4, 0.95, 1.0, 1.1, '#f3dfc2', sky='#e8895f' if o.time == 'evening' else '#a9dcf2'); picture_frame(0.9, 1.2, 0.5, 0.6, '#f7c451', '#7fc4c0', ((0.5, 0.4, 0.3, '#f3a3b8'),), name='picture')
sofa('sofa', (0, 0.7), 1.95, o.sofa); rug((0, -0.7), (2.4, 1.6), ('#e9c79c', '#dd5877', '#e9c79c')); table('low', (0, -0.1), (0.8, 0.4), '#a0623f', 0.24)
floor_lamp((1.6, 1.5), '#f0a05a', height=1.5, power=12); plant((-2.0, 1.7), '#f3dfc2', '#4f9a5b', 1.0)
if o.lights: string_lights([(-W / 2 + 0.1, D / 2 - 0.1, H - 0.2), (0, D / 2 - 0.1, H - 0.2), (W / 2 - 0.1, D / 2 - 0.1, H - 0.2)], ('#ffd27a', '#ff9f6b'))
soft_light((0, 0, H - 0.1), (0, 0, 0), 80, '#ffd3a8' if o.time == 'evening' else '#fff1de', 3.2); air('#ffd0a8' if o.time == 'evening' else '#fff4e8', 0.3)
mark('middle', 0, -0.9); mark('by-the-window', -1.4, 1.3, 300)
view('wide', (0, -2.2, 1.0), (0, 0.7, 0.8), 80); view('left', (-2.0, -1.8, 0.95), (0.6, 0.8, 0.8), 66); view('right', (2.0, -1.8, 0.95), (-0.6, 0.8, 0.8), 66)
