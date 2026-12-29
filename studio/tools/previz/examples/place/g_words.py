"""What a character thinks, and words in the room (kit/bubble.py, kit/titles.py, R.fade()), in one place: a bubble that pops up, holds one thing,
then another out of focus, then nothing, and pops away; a picture that bleaches in its frame and a title on its paper; a word before the wall.
It needs $FILM/places/<name>/ with a frame called `picture` (set.py beside this file), two characters in previz/film.json and one picture in the film.
    blender_run.py examples/place/g_words.py -- --film F --picture pictures/beach.png [--place example] [--font fonts/hand.ttf] [--beauty draft] [--check]"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); from kit import *

setup('WORDS', 7.0, title='A thought and a title'); R = room(arg('--place', 'example')); a, b = (figure(w) for w in list(S.film.cast)[:2]); FONT = dict(font=arg('--font'))
for f, seat in zip((a, b), sorted(R.seats)):
    for t in (0, 6.95): sit(f, t, R.seat(seat))
gift = prop_box('GIFT', (0.3, 0.3, 0.24)); ball = prop_cyl('DRUM', 0.12, 0.2)
for o, rgb in ((gift, (0.7, 0.05, 0.08)), (ball, (0.1, 0.35, 0.12))): [setmat(q, mat(q.name, rgb)) for q in o.children]
bubble(a, gift, t=0.4); bubble(a, ball, t=1.3, blur=0.4); bubble(a, 'empty', t=2.0); bubble(a, None, t=2.7); bubble(b, arg('--picture'), t=0.8); bubble(b, None, t=2.9)
x, y, z, _ = R.seat(sorted(R.seats)[0]); R.picture('picture', arg('--picture')); R.fade('picture', 3.2)
title_in(R, 'picture', 'THE LOST KEYS', number=2, t0=3.8, t1=5.0, **FONT); word_on('KEYS', (0, y + 1.3, 1.7), 2.2, t0=5.0, tall=1.6, **FONT)
shot('1', 0, 3, 66, (0, -2.6, 1.2), (0, y, 1.05), in_frame=list(S.film.cast)[:2]); shot('2', 3, 5, in_frame=[], **frame_view(R, 'picture', 3, 5)); shot('3', 5, 7, 66, (0, -2.8, 1.2), (0, y, 1.05), in_frame=list(S.film.cast)[:2])
run()
