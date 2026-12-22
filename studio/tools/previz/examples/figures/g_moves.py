"""Every figure helper in one scene, for the golden check (tools/previz/golden.py): kneel in its three styles, lie on its four
sides, sit, walk, turn, a walk that does not settle and the stand after it, every HANDS preset, head_turn, look_at, a reach in reach and one out of it, a grip, a shot focused on a
figure, figures at 1.20, 1.68, 1.84 and 1.95 m and a broader build, and a location with a people file and a crowd group (the
shared file). It copies L01-people.json beside it into the film (previz/rooms/) before location() reads it.
    .venv/bin/python tools/previz/blender_run.py tools/previz/examples/figures/g_moves.py -- --film <scratch film> --facts
The film is the minimal example's (examples/minimal/film.json, the kitchen L01; golden.py writes it into a scratch film).
--proportions <fixture.json> [--height <m>]: ANNA is built from those proportions (tools/previz/fixtures/proportions/)."""
import os, sys, json, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); from kit import *

setup('GM1', 12.0, title='every move')
_rooms = os.path.join(S.film_dir, 'previz', 'rooms'); os.makedirs(_rooms, exist_ok=True)
shutil.copyfile(os.path.join(HERE, 'L01-people.json'), os.path.join(_rooms, 'L01-people.json'))
R = location('L01')                                        # KID 1.20, TALL 1.95, WIDE (build 1.2 x 1), CROWD 2, the CUP
if arg('--proportions'):
    from kit import body
    anna = figure('ANNA', height=float(arg('--height')) if arg('--height') else None, proportions=body.load(arg('--proportions')))
else:
    anna = figure('ANNA')                                  # 1.68 from the cast
ben, kid, tall, wide = figure('BEN'), figure('KID'), figure('TALL'), figure('WIDE')
CUP, FAR = (2.3, 1.75, 0.85), tuple(R.marks['FAR'])

# ANNA: kneel (both, left, right), then lie on each side
stand(anna, 0.0, loc=(1.0, 0.6), facing=90)
kneel(anna, 1.0, (1.0, 0.6), 90, style='both')
kneel(anna, 2.5, (1.0, 0.6), 90, style='left', hands='hips')
kneel(anna, 4.0, (1.0, 0.6), 90, style='right', hands='front', lean=10)
stand(anna, 5.5, loc=(1.0, 0.6), facing=90)
for i, sd in enumerate(('back', 'front', 'left', 'right')):
    lie(anna, 6.5 + i, (1.0, 0.8), 0, side=sd)
stand(anna, 10.5, loc=(1.0, 0.6), facing=90, hands='wrists_front')

# BEN: sits, looks at the cup, reaches it, then reaches for a point out of reach
sit(ben, 0.0, R.seat('chair'), hands='lap')
look_at(ben, 1.0, CUP)
reach(ben, 2.0, 'R', CUP)
grip(prop('CUP'), ben, 'R', 2.5)                           # the cup in his fist (a hand's bones place it)
hands(ben, 3.0, 'lap')
look_at(ben, 4.0, FAR, hold=5.0)
reach(ben, 5.0, 'L', FAR)
hands(ben, 6.0, 'crossed')
head_turn(ben, 7.0, nod=10, turn=-20, tilt=5)
idle(ben, 7.0, 12.0, head=False)

# KID: walks, turns, walks on still striding (settle=False) and stands; TALL: turns and goes through every hand preset; WIDE: stands, looks
stand(kid, 0.0, loc=(0.9, 2.0), facing=0)
walk(kid, [(0.9, 2.0), (1.2, 1.55), (1.5, 1.2)], 0.5, 3.5)
turn(kid, 3.5, 4.2, 90)
walk(kid, [(1.5, 1.2), (1.5, 2.3)], 5.0, 6.6, settle=False)
stand(kid, 7.2)
stand(tall, 0.0, loc=(3.4, 0.6), facing=180)
turn(tall, 0.5, 1.2, 135)
for i, pr in enumerate(('side', 'front', 'behind', 'hips', 'lap', 'crossed', 'pockets', 'wrists_front')):
    hands(tall, 1.5 + 1.2 * i, pr)
head_turn(tall, 6.0, nod=-10, turn=30)
look_at(tall, 9.0, eyes_world(ben, 9.0))
stand(wide, 0.0, loc=(3.5, 2.5), facing=225, hands='hips', spine=5, head=(5, 10))
look_at(wide, 2.0, eyes_world(kid, 2.0), hold=6.0)

eB = eyes_world(ben, 9.0)
shot('1', 0.0, 4.0, 84, (3.8, 0.15, 1.7), (1.6, 1.4, 0.8), in_frame=['ANNA', 'BEN', 'KID', 'TALL', 'CROWD'])
shot('2', 4.0, 8.0, 63, (1.6, 0.2, 1.5), (3.4, 0.6, 1.5), in_frame=['TALL'], focus='TALL')
shot('3', 8.0, 12.0, 47, ring(eB, 250, 1.2), eB, in_frame=['BEN'], move=dict(pos=ring(eB, 250, 1.0)))
run(moves=[dict(who='ANNA', what='kneels, lies down and gets up', t=[1.0, 10.5]),
           dict(who='KID', what='walks to the table and turns', t=[0.5, 4.2]),
           dict(who='KID', what='walks on past the table and stops', t=[5.0, 7.2])])
