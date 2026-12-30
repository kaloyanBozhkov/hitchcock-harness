"""Somebody holds a phone up to us, in both hands or in one, as the arms allow, with a real picture on it, and what is on it changes (kit/phone.py). 4 s.
It needs $FILM/places/<name>/ (examples/place/set.py), a character in previz/film.json, and one or two upright pictures in the film's folder.
    blender_run.py examples/moments/phone-in-hands/scene.py -- --film F [--place example] --screen pictures/a.png [--then pictures/b.png] [--to self] [--size 1.2] [--beauty draft] [--check]"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))); from kit import *

setup('PHONE', 4.0, title='A phone in both hands'); R = room(arg('--place', 'example')); who = figure(list(S.film.cast)[0]); x, y = -0.2, -0.6
for t in (0, 3.95): stand(who, t, (x, y), 270)
idle(who, 0, 3.95); h = head_world(who, 0).z; shot('1', 0, 4, 50, (x + 0.25, y - 1.5 * h, 0.95 * h), (x, y, 0.72 * h), in_frame=[who])
phone(who, [(0, arg('--screen'))] + ([(2.4, arg('--then'))] if arg('--then') else []), t=0.4, until=3.3, to=arg('--to', 'us'), size=float(arg('--size', 1.2)))
run()
