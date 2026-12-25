"""The smallest scene a take is made of (tools/blender/take.py): a character says its film's first recorded line in two shots.
Any Blender film with one character pinned in blender/cast.json, its style frozen and a line recorded will do:
    .venv/bin/python tools/previz/blender_run.py tools/previz/examples/beauty/g_take.py -- --film <film>        the previz
    .venv/bin/python tools/blender/take.py --film <film> --id S1 [--script tools/previz/examples/beauty/g_take.py]"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE))); from kit import *
from kit.core import arg as _arg

FILM = _arg('--film')
with open(os.path.join(FILM, 'audio', 'lines.json')) as fh: said = json.load(fh)[0]
with open(os.path.join(FILM, 'blender', 'cast.json')) as fh: TAG = next(iter(json.load(fh)['cast']))
long_ = said['speech_end'] - said['speech_start']; end = float(math.ceil(long_ + 0.9)); cut = 0.5 + long_ / 2

setup(_arg('--id') or 'S1', end, title='A line')
who = figure(TAG); stand(who, 0.0, loc=(0, 0), facing=270); idle(who, 0.0, end)
sun('key', 240, 40, 2.0); world((0.5, 0.5, 0.55))
e = eyes_world(who, 0.0)
shot('1', 0.0, cut, 47, (e.x, e.y - 1.3, e.z), e, in_frame=[TAG])
shot('2', cut, end, 30, (e.x + 0.2, e.y - 1.2, e.z), e, in_frame=[TAG], move=dict(pos=(e.x + 0.1, e.y - 1.1, e.z)))
run(lines=[dict(id=said['id'], who=said['name'], text=said['text'], t=[0.5, 0.5 + long_])], moves=[dict(who=TAG, what='looks into the lens', t=[0.0, end])])
