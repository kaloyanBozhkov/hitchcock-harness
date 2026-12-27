"""A character says its film's recorded lines (audio/lines.json) to the lens, each in a mood of its own: feel() beside talk()
and the blinks (kit/moods.py). Any Blender film with a character pinned in blender/cast.json, its style frozen and a line
recorded for each mood will do (a mood left empty, happy,,sad: that line at rest). A scene of its own, under an --id the film does not use (S98).
First the previz, then the track and the cues, then the beauty run:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/examples/beauty/g_feel.py -- --film <film> \\
        --tag BAKER --id S98 [--moods happy,angry,sad] [--cut 3.1 [--side 45]] [--behind mint|<picture>] [--beauty draft|final]
    .venv/bin/python tools/blender/dialogue.py --film <film> --id S98 && .venv/bin/python tools/blender/lipsync.py --film <film> --id S98"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); from kit import *

if not arg('--id'): sys.exit('g_feel: give --id, a scene id the film does not use (S98): this makes a scene of its own')
MOODS, LEAD, GAP = arg('--moods', 'happy,angry,sad').split(','), 0.15, 0.2
with open(os.path.join(arg('--film'), 'audio', 'lines.json')) as fh: said = json.load(fh)
if len(said) < len(MOODS): sys.exit('g_feel: %d moods and %d recorded lines: one each' % (len(MOODS), len(said)))
LINES, t = [], LEAD
for l in said[:len(MOODS)]:
    n = l['speech_end'] - l['speech_start']; LINES.append(dict(id=l['id'], who=l['name'], text=l['text'], t=[round(t, 3), round(t + n, 3)])); t += n + GAP
setup(arg('--id'), round(t + 0.25, 2), title='A line in each mood')
world((0.35, 0.35, 0.35))
who = figure(arg('--tag')); stand(who, 0.0, loc=(0, 0), facing=270)
cut = float(arg('--cut', 0))                                                 # two shots, a cut at this second, the other from --side degrees round
if cut: close_up(who, 'medium close-up', 0.0, cut, id='1'); close_up(who, 'close-up', cut, S.dur, id='2', side=float(arg('--side', 12)))
else: close_up(who, 'medium close-up')
p = arg('--behind', 'mint'); backdrop(**({'picture': p} if '.' in p else {'colours': p}))
talk(who, LINES)
at = [0.0] + [l['t'][0] - GAP / 2 for l in LINES[1:]] + [S.dur + 1]
for mood, t0, t1 in zip(MOODS, at, at[1:]):
    if mood: feel(who, mood, t0, t1, ease=(0.25 if t0 else 0, 0.25))         # the first is there on the first frame
run(lines=LINES)
