"""One character, one shot of 10 s, the camera following the speech (kit/speech.py, #179): --camera calm, lively or punchy.
    .venv/bin/python tools/previz/blender_run.py tools/previz/examples/talking/g_camera.py -- --film <film> --camera lively [--behind mint] [--beauty draft]
The film: film.json beside this script (the BAKER is a mannequin until blender/cast.json pins a model)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); from kit import *

setup('S5', 10.4, title='Bring me butter')
world((0.35, 0.35, 0.35))
baker = figure('BAKER'); stand(baker, 0.0, loc=(0, 0), facing=270); s = baker[0].scale[0]
area('key', (-1.6 * s, -2.6 * s, 2.6 * s), (0, 0, 1.2 * s), 90 * s * s, size=1.4 * s)
area('fill', (2.2 * s, -2.0 * s, 1.6 * s), (0, 0, 1.0 * s), 30 * s * s, size=1.8 * s)
LINES = [dict(who='BAKER', text='Who left flour all over my counter? Not again.', t=[0.4, 3.07]),
         dict(who='BAKER', text="You know what? I don't even want to know who it was.", t=[3.5, 6.34]),
         dict(who='BAKER', text='Just bring me more butter. And maybe, a very big apology.', t=[6.7, 10.18])]
close_up(baker, 'medium close-up', 0.0, 10.4, id='1')
if arg('--behind'): p = arg('--behind'); backdrop(**({'picture': os.path.relpath(p, S.film_dir) if os.path.isabs(p) else p} if '.' in p else {'colours': p}))
talk(baker, LINES, seed=int(arg('--seed', 1)))
if arg('--camera'): camera_style(arg('--camera'))
run(lines=LINES)
