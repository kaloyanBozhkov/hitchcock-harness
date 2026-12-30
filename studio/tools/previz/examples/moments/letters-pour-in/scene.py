"""Letters pour in on two on a sofa, one, then a few, then many (kit/pour.py). 3.6 s: the first second is quiet, so it can run round and round.
It needs $FILM/places/<name>/ (examples/place/set.py) and two characters in previz/film.json. --what chat: chat bubbles, which stay in the air; or notes, parcels.
    blender_run.py examples/moments/letters-pour-in/scene.py -- --film F [--place example] [--what letters] [--many 40] [--beauty draft] [--check]"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))); from kit import *

setup('LETTERS', 3.6, title='Letters pour in'); R = room(arg('--place', 'example')); two = list(S.film.cast)[:2]; what = arg('--what', 'letters')
for w, seat in zip(two, sorted(R.seats)):
    f = figure(w)
    for t in (0, 3.55): sit(f, t, R.seat(seat))
y = R.seat(sorted(R.seats)[0])[1]; shot('1', 0, 3.6, 66, (0, -2.8, 1.25), (0, y, 0.85), in_frame=two)
pour_in(what, many=int(arg('--many', 16 if what in ('chat', 'notes') else 40)), t0=0.3, t1=3.1, stay='air' if what in ('chat', 'notes') else 'down')
run()
