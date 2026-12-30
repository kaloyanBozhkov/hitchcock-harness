"""Everybody turns to one, one after the other, and stays with it (kit/looks.py). 3.2 s: the first second is quiet.
It needs $FILM/places/<name>/ (examples/place/set.py) and three characters or more in previz/film.json: two on the sofa, the others before it. The second one is looked at.
    blender_run.py examples/moments/all-turn-to-one/scene.py -- --film F [--place example] [--beauty draft] [--check]"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))); from kit import *

setup('ALL TURN', 3.2, title='Everybody turns to one'); R = room(arg('--place', 'example')); who = list(S.film.cast)[:4]; seats = sorted(R.seats)[:2]
for w, seat in zip(who, seats):
    for t in (0, 3.15): sit(figure(w), t, R.seat(seat))
y = R.seat(seats[0])[1]
for w, x, facing in zip(who[2:], (-1.2, 1.2), (290, 250)):
    for t in (0, 3.15): stand(figure(w), t, (x, y - 0.15), facing)
for i, w in enumerate(who): idle(w, 0, 3.15, seed=i + 1)
shot('1', 0, 3.2, 78, (0, -3.1, 1.1), (0, y, 0.6), in_frame=who)
all_look_at(who[1], 1.0)
run()
