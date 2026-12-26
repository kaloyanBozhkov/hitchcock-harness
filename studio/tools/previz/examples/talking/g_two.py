"""Two characters talking to each other: 9:16, 14 s, both in one frame, then each alone, then both (kit/talk.py:
stand_together(), two_shot(), close_up(), and talk() for each). While one speaks the other listens: looks at it, leans in, nods.
    .venv/bin/python tools/previz/blender_run.py tools/previz/examples/talking/g_two.py -- --film <film> [--behind mint] [--beauty draft]
The film: film.json beside this script (BAKER and GUEST are mannequins until blender/cast.json pins their models)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); from kit import *

setup('S2', 14.0, title='Who ate them')
if not has('--beauty'): room('L01')                            # (its walls are grey: a beauty run stands before a background)
world((0.35, 0.35, 0.35))
baker, guest = figure('BAKER'), figure('GUEST')
stand_together(baker, guest, facing=270)                       # close, half turned to each other, facing the camera
area('key', (-1.6, -2.6, 2.6), (0, 0, 0.7), 90, size=1.6)
area('fill', (2.2, -2.0, 1.6), (0, 0, 0.6), 35, size=1.8)

for who, flag in ((baker, '--nametag'), (guest, '--nametag2')):
    if arg(flag): nametag(who, arg(flag), second=arg('--group'), size=arg('--tag-size', 'normal'))   # a name over the head, before the shots: they leave it room

LINES = [dict(who='BAKER', text='Somebody ate all of my bread. Every single one!', t=[0.5, 3.4]),
         dict(who='GUEST', text='That is terrible. Who would do such a thing?', t=[3.9, 6.5]),
         dict(who='BAKER', text='You have flour on your nose.', t=[7.2, 8.7]),
         dict(who='GUEST', text='No. That is snow. It never stops snowing in here.', t=[9.4, 12.9])]
two_shot(baker, guest, 0.0, 3.6, id='1')
close_up(guest, 'medium close-up', 3.6, 6.9, id='2')
close_up(baker, 'close-up', 6.9, 9.1, id='3')
two_shot(baker, guest, 9.1, 14.0, id='4')
if arg('--behind'):                                            # a place's picture in the film folder, or a colour (after the last shot)
    p = arg('--behind'); backdrop(**({'picture': os.path.relpath(p, S.film_dir) if os.path.isabs(p) else p} if '.' in p else {'colours': p}))
for who in (baker, guest): talk(who, LINES, seed=int(arg('--seed', 1)))
if arg('--camera'): camera_style(arg('--camera'))              # calm, lively or punchy: the camera follows the speech
run(lines=LINES)
