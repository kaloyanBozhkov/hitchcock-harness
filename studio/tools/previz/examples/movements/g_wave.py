"""One character waves: 9:16, 7 s, once as it stands, once as it talks (kit/movements.py: play()).
    .venv/bin/python tools/blender/movement.py use wave --film <film>
    .venv/bin/python tools/previz/blender_run.py tools/previz/examples/movements/g_wave.py -- --film <film> [--side L] [--size 1.3] [--behind mint] [--beauty draft]
The film: film.json beside the talking example (the BAKER is a mannequin until blender/cast.json pins a model)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); from kit import *

setup('S1', 7.0, title='Hello and good morning')
world((0.35, 0.35, 0.35))
baker = figure('BAKER')
stand(baker, 0.0, loc=(0, 0), facing=270)                      # facing south, toward the camera
s = baker[0].scale[0]
area('key', (-1.6 * s, -2.6 * s, 2.6 * s), (0, 0, 1.2 * s), 90 * s * s, size=1.4 * s)
area('fill', (2.2 * s, -2.0 * s, 1.6 * s), (0, 0, 1.0 * s), 30 * s * s, size=1.8 * s)

LINES = [dict(who='BAKER', text='Good morning! The bread is ready, and it is still warm.', t=[3.0, 6.4])]
close_up(baker, 'medium', 0.0, 7.0, id='1')
if arg('--behind'): backdrop(colours=arg('--behind'))
talk(baker, LINES, t0=2.6)                                     # the pose, the shots and the talk first ...
how = dict(side=arg('--side'), size=float(arg('--size', 1)))
play(baker, 0.4, 'wave', **how)                                # ... and the movements last: over standing,
play(baker, 3.0, 'wave', **how)                                # and over talking
run(lines=LINES)
