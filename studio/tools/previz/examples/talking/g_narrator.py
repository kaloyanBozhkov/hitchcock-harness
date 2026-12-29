"""A narrator nobody sees: 9:16, 14 s, seven shots of 3 s at most. NARRATOR tells it, the BAKER answers, and the GUEST only acts.
    .venv/bin/python tools/previz/blender_run.py tools/previz/examples/talking/g_narrator.py -- --film <film> [--behind mint] [--beauty draft]
The narrator's lines are in LINES as anybody's, and there is no figure() for them: their voice is in the take, no mouth moves for it, and a
beauty run says "off screen". In the film they are a character with an id and no model (recipes/blender-film.md, A narrator nobody
sees). The cuts are set by hand, at the words: camera_style() goes by who speaks in the shot, and the narrator is in none.
The film: film.json beside this script (BAKER and GUEST are mannequins until blender/cast.json pins their models)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); from kit import *

setup('S1', 14.0, title='Who took the bread')
if not has('--beauty'): room('L01')                            # (its walls are grey: a beauty run stands before a background)
world((0.35, 0.35, 0.35))
baker, guest = figure('BAKER'), figure('GUEST')
stand_together(baker, guest, facing=270)
area('key', (-1.6, -2.6, 2.6), (0, 0, 0.7), 90, size=1.6)
area('fill', (2.2, -2.0, 1.6), (0, 0, 0.6), 35, size=1.8)

LINES = [dict(id='V01', who='NARRATOR', text='Every morning, a hundred loaves were gone.', t=[0.4, 3.06]),
         dict(id='V02', who='BAKER', text='A hundred and two!', t=[3.4, 4.43]),
         dict(id='V03', who='NARRATOR', text='Nobody ever saw who took them. Nobody looked behind the baker.', t=[4.8, 8.93]),
         dict(id='V04', who='BAKER', text='Why? What is behind me?', t=[9.4, 10.8]),
         dict(id='V05', who='NARRATOR', text='Crumbs. Mostly crumbs.', t=[11.2, 12.82])]
close_up(baker, 'medium close-up', 0.0, 1.35, id='1')          # whom the narrator speaks of
two_shot(baker, guest, 1.35, 3.25, id='2')                     # the cut falls on "a hundred"
close_up(baker, 'close-up', 3.25, 4.65, id='3', side=12)       # who speaks
two_shot(baker, guest, 4.65, 7.0, id='4', side=-10)
close_up(guest, 'medium close-up', 7.0, 9.15, id='5')          # "Nobody looked behind the baker."
close_up(baker, 'medium close-up', 9.15, 11.0, id='6', side=-12)
close_up(guest, 'close-up', 11.0, 14.0, id='7')
if arg('--behind'):                                            # a place's picture in the film folder, or a colour (after the last shot)
    p = arg('--behind'); backdrop(**({'picture': os.path.relpath(p, S.film_dir) if os.path.isabs(p) else p} if '.' in p else {'colours': p}))
talk(baker, LINES, seed=int(arg('--seed', 1)))
# The GUEST acts on her own: she breathes, and is told where to look. (talk() would have her listen to the BAKER; where the narrator's is the only voice, it stops)
idle(guest, 0.0, S.dur, head=False)
lens, him = (lambda s, t: tuple(cam_state(s, t)[0])), eyes_world(baker, 0.0)
look_at(guest, 0.0, him, hold=7.6); look_at(guest, 8.1, lens('5', 8.1), hold=11.4)       # caught: from the baker to us
look_at(guest, 11.8, him, hold=12.3); look_at(guest, 12.7, lens('7', 12.7), hold=S.dur)
feel(guest, 'happy', 12.5, S.dur)
run(lines=LINES)
