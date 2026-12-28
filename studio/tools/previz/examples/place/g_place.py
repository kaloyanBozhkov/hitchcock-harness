"""A place (kit/places.py) seen by every kind of camera: each camera place of its own, then the film's first three characters in it, one on a
mark, one on a seat, one behind what one can hide behind, each in a close view, and the first with the second.
It needs $FILM/places/<name>/set.py (set.py beside this file is one to copy) and three characters in previz/film.json.
    blender_run.py examples/place/g_place.py -- --film F [--place example] [--changes '{"time": "day"}'] [--beauty draft] [--check]"""
import json, os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); from kit import *

name = arg('--place', 'example'); film = Film(arg('--film')); who = list(film.cast)[:3]; LONG = 0.75
setup('PLACE', LONG * 10, title='A place'); R = room(name, **json.loads(arg('--changes', '{}')))
figs = [figure(w) for w in who]; n = 0
views = (list(R.views) * 4)[:4]; last = LONG * (len(views) + len(figs) + 2)
spot, seat = R.mark(next(m for m in R.marks if m not in R.hides)), R.seat(sorted(R.seats)[len(R.seats) // 2])
for t in (0, last - 0.05): stand(figs[0], t, *spot); sit(figs[1], t, seat)      # (until the last cut, or they would drift to where they stand then)
stand(figs[2], 0, *R.mark(next(iter(R.hides))))


def cut(make, *a, **k):
    global n
    make(*a, t0=n * LONG, t1=(n + 1) * LONG, id=str(n + 1), **k) if make is not shot else shot(str(n + 1), n * LONG, (n + 1) * LONG, *a, **k)
    n += 1


for v in views: cut(shot, in_frame=who, **R.view(v))
for f in figs: cut(close_up, f, alone=False)
cut(close_up, figs[1], 'close-up', side=30, alone=False); cut(close_up, figs[0], side=-60, alone=False)
stand_together(figs[0], figs[1], t=n * LONG, loc=spot[0]); cut(two_shot, figs[0], figs[1])
run()
