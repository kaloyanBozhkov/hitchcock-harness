"""The judge's test clips (#155 J4): how each is made. What is wrong in it, and how bad that is, is in answers.json, by the same ids. Plain Python, read
by scene.py in Blender and by make.py outside it. An id is a scene's, and says nothing about its clip.
A clip:
    world   cute or blocky: the test film it is in, its style and its two characters, a and b (NAMES)
    say     [(who, the line's id in audio/lines.json, its first word's second)], and after: the seconds from the last word to the end (0.9)
    shots   [('close', who, size, {close_up()'s own}) | ('two', {two_shot()'s own}) | ('whole', who)], one, or two with a cut at `cut` s
    back    backdrop()'s own; seed, energy: talk()'s own
    plant   {what: how}: the fault, put in by scene.py; wrong_speaker is in `say` itself (V09 is V06 put down as b's line, as a mistake in the script would have it),
            and mouth_late is put into the mouth cues by make.py. arms_out is the kit's own doing so far: once it is mended, scene.py has to hold them out.
            None in a good clip"""

NAMES = {'cute': ('BRUNO', 'MIA'), 'blocky': ('OTTO', 'IDA')}
bakery, village, mint, peach = dict(picture='locations/L01-bakery/bakery.png', across=0.55), dict(picture='locations/L02-village/village.png'), dict(colours='mint'), dict(colours='peach')
cu, mcu, med = 'close-up', 'medium close-up', 'medium'


def one(line, size, back, seed, plant=None, who='a', at=0.5, world='cute', **more):
    """a clip of one character who says one line in one shot"""
    shot = {k: more.pop(k) for k in ('side', 'push') if k in more}
    return dict(world=world, say=[(who, line, at)], shots=[('whole', who) if size == 'whole' else ('close', who, size, shot)], back=back, seed=seed, plant=plant or {}, **more)


def two(line, back, seed, plant=None, who='a', at=0.5, world='cute', **more):
    """a clip of two in one shot, one of whom says a line"""
    return dict(world=world, say=[(who, line, at)], shots=[('two', {})], back=back, seed=seed, plant=plant or {}, **more)


CLIPS = {
    'S1': one('V05', mcu, mint, 5, dict(dark={})),
    'S2': one('V01', mcu, bakery, 3),
    'S3': two('V09', bakery, 8, dict(wrong_speaker={}), who='b', after=1.8),
    'S4': one('V01', 'whole', village, 16, dict(slides={}), at=0.6),
    'S5': one('V08', cu, mint, 14, dict(low_chin={}), who='b'),
    'S6': one('V03', med, bakery, 4, dict(hand_in_belly=dict(on=1.3, off=3.0, tip=(0.03, -0.02, 0.0), elbow=(0.7, -0.9, 0.0))), world='blocky'),
    'S7': one('V08', mcu, village, 2, who='b', side=12),
    'S8': one('V04', mcu, bakery, 17, dict(mouth_late=dict(seconds=0.5))),
    'S9': one('V02', mcu, village, 7, dict(frozen={})),
    'S10': two('V07', bakery, 37, who='b', at=0.6, after=1.2),
    'S11': one('V01', mcu, bakery, 21, dict(arms_out={}), world='blocky'),
    'S12': one('V03', med, bakery, 4, dict(hand_in_belly=dict(on=1.3, off=3.0, tip=(0.03, 0.0, 0.02), elbow=(0.5, -1.2, 0.2)))),
    'S13': one('V02', mcu, bakery, 20, dict(flicker=dict(on=1.4, off=2.9)), at=0.4),
    'S14': two('V09', village, 24, dict(wrong_speaker={}), who='b', after=1.8, world='blocky'),
    'S15': one('V04', med, peach, 9, at=0.4, push=0.02),
    'S16': one('V05', mcu, mint, 23, dict(dark={}), world='blocky'),
    'S17': one('V05', mcu, bakery, 12, dict(still_end=dict(seconds=0.8)), at=0.4, after=1.3, push=0),
    'S18': two('V05', bakery, 19, dict(tiny=dict(who='b', height=0.42)), at=0.4),
    'S19': two('V07', bakery, 34, who='b', at=0.6, after=1.2, world='blocky'),
    'S20': one('V03', mcu, bakery, 10, dict(head_cut=dict(by=0.42))),
    'S21': dict(world='cute', say=[('a', 'V05', 0.4), ('b', 'V07', 3.5)], shots=[('close', 'a', mcu, {}), ('close', 'b', mcu, {})], cut=3.2, back=bakery, seed=15, after=0.7, plant={}),
    'S22': one('V01', med, village, 11, dict(hand_cut=dict(by=0.1))),
    'S23': one('V03', mcu, village, 25, dict(head_cut=dict(by=0.27)), world='blocky'),
    'S24': two('V07', village, 13, dict(hand_before_other={}), who='b', after=1.6),
    'S25': one('V04', mcu, mint, 27, dict(arms_out={}), at=0.4, world='blocky', side=-14),
    'S27': one('V01', mcu, village, 27, world='blocky'),
    'S28': one('V04', mcu, bakery, 28, at=0.4, world='blocky', side=-14),
    'S26': one('V08', mcu, dict(colours=['#e6b08e', '#dea583', '#ecb998']), 18, dict(plain={}), who='b', world='blocky'),
}


def tag(clip, who): return NAMES[clip['world']]['ab'.index(who)]


def timing(clip, lines):
    """(seconds, [{id, who, text, t}]) of a clip, from the recordings (audio/lines.json): a line is as long as it was said, the scene whole frames"""
    by = {l['id']: l for l in lines}; said = []
    for who, i, t in clip['say']: l = by[i]; said.append(dict(id=i, who=tag(clip, who), text=l['text'], t=[t, round(t + l['speech_end'] - l['speech_start'], 3)]))
    return round((said[-1]['t'][1] + clip.get('after', 0.9)) * 24) / 24, said
