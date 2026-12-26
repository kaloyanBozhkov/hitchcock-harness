"""One character talking to the lens: 9:16, 15 s, four close-ups in one scene (kit/talk.py: close_up() and talk()).
    .venv/bin/python tools/previz/blender_run.py tools/previz/examples/talking/g_talk.py -- --film <film> [--height <m>] [--behind mint] [--beauty draft]
The film: film.json beside this script (the BAKER is a mannequin until blender/cast.json pins a model). With the lines recorded
(audio/lines.json) the gestures land on the loud syllables; without, on the words the text stresses."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); from kit import *

setup('S1', 15.4, title='Who left flour')
if not has('--beauty'): room('L01')                            # (its walls are grey: a beauty run stands before a background)
world((0.35, 0.35, 0.35))
baker = figure('BAKER', height=float(arg('--height')) if arg('--height') else None)
stand(baker, 0.0, loc=(0, 0), facing=270)                      # facing south, toward the camera
s = baker[0].scale[0]
area('key', (-1.6 * s, -2.6 * s, 2.6 * s), (0, 0, 1.2 * s), 90 * s * s, size=1.4 * s)
area('fill', (2.2 * s, -2.0 * s, 1.6 * s), (0, 0, 1.0 * s), 30 * s * s, size=1.8 * s)

LINES = [dict(who='BAKER', text='Who left flour all over my counter? Not again.', t=[0.6, 3.27]),
         dict(who='BAKER', text='I baked these at four in the morning, and somebody ate every single one.', t=[3.82, 7.37]),
         dict(who='BAKER', text="You know what? I don't even want to know who it was.", t=[8.17, 11.01]),
         dict(who='BAKER', text='Just bring me more butter. And maybe, a very big apology.', t=[11.56, 15.04])]
if arg('--nametag'): nametag(baker, arg('--nametag'), second=arg('--group'), size=arg('--tag-size', 'normal'))      # a name over its head, before the shots: they leave it room
# the shots first, so the face is on each shot's lens
close_up(baker, 'medium', 0.0, 3.55, id='1')
close_up(baker, 'medium close-up', 3.55, 7.75, id='2', side=18)
close_up(baker, 'close-up', 7.75, 11.3, id='3', side=-8)
close_up(baker, 'medium', 11.3, 15.4, id='4', side=-20)
if arg('--behind'):                                            # a place's picture in the film folder, or a colour (after the last shot)
    p = arg('--behind'); backdrop(**({'picture': os.path.relpath(p, S.film_dir) if os.path.isabs(p) else p} if '.' in p else {'colours': p}))
talk(baker, LINES, energy=float(arg('--energy', 1)), seed=int(arg('--seed', 1)))
run(lines=LINES)
