"""The scene test_names.py builds: one or two people who stand and talk, with a shot of each and one of both, each written as --as has them. Nothing is
rendered: it prints whom every step of the kit took for whom, and writes the scene's facts. (--ids: the pins of blender/cast.json, whose models it has not.)
    <Blender> -b -P tools/blender/fixtures/names_scene.py -- --film <film> --ids '{"ZOE": "C01", "ZOE_2": "C02"}' --as '[["Zoë", "ZOE_2"], [{"who": "ZOË"}, {"who": "ZOE", "character": "C02"}]]' --facts"""
import json, os, sys


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'previz'))
    from kit import SHOTS, camera_move, close_up, figure, run, setup, stand, stand_together, talk, two_shot
    from kit import speech
    from kit.core import S, arg
    names, said = json.loads(arg('--as')); setup('S1', 3.0, title='names'); S.film.pins = json.loads(arg('--ids')); figs = [figure(n) for n in names]; two = len(names) > 1
    if two: stand_together(*figs)
    else: stand(figs[0], 0.0, loc=(0, 0), facing=270)
    lines = [dict(l, text=text, t=[i + 0.2, i + 0.8]) for i, (l, text) in enumerate(zip(said, ('Not me.', 'Then who?', 'Ask the cat.')))]
    for i, n in enumerate(names): close_up(n, 'medium close-up', float(i), i + 1.0, id=str(i + 1))
    if two: two_shot(*names, 2.0, 3.0, id='3')
    else: close_up(names[0], 'close-up', 1.0, 3.0, id='2')
    camera_move('zoom', 2.2, to=names[-1])
    for n in names: talk(n, lines)
    print('NAMES ' + json.dumps(dict(figures=[f[0].name for f in figs], in_frame=[s['in_frame'] for s in SHOTS], to=speech.WANTED[-1]['to'],
                                     says={n: [l['text'] for S_ in scores for l in S_['lines']] for n, scores in sys.modules['kit.talk'].SCORES.items()})))
    run(lines=lines, moves=[dict(who=n, what='nods', t=[2.1, 2.5]) for n in names])


if __name__ == '__main__': main()
