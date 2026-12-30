"""Two on a sofa and one beside it cheer, and confetti comes down (kit/cheer.py). 4.6 s: the first half second is quiet.
It needs $FILM/places/<name>/ (examples/place/set.py), two characters or three in previz/film.json, and the movement: tools/blender/movement.py use cheer --film F
    blender_run.py examples/moments/hooray/scene.py -- --film F [--place example] [--bits 220] [--beauty draft] [--check]"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))); from kit import *

setup('HOORAY', 4.6, title='Hooray'); R = room(arg('--place', 'example')); who = list(S.film.cast)[:3]; seats = sorted(R.seats)[:2]
for t in (0, 4.55):
    for w, seat in zip(who, seats): sit(figure(w), t, R.seat(seat))
    for w in who[2:]: stand(figure(w), t, (1.2, R.seat(seats[0])[1] - 0.15), 260)
shot('1', 0, 4.6, 84, (0, -3.1, 1.1), (0, R.seat(seats[0])[1], 0.75), in_frame=who)
cheer(0.5, bits=int(arg('--bits', 220)))
run()
