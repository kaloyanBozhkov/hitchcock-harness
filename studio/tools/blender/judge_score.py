"""How good the judge of a finished Blender take is (#155 J4): its reports on the test clips against what is wrong in them.

    python tools/blender/judge_score.py --films <the folder of the test films> [--half tuning|kept] [--json]

The clips and the truth about each are tools/blender/fixtures/judge/ (answers.json; make.py makes them); the reports are the test films' own,
qc/take-<G>-r<n>.json, as judge_report.py writes them. Every report on a clip as it is now is one look (another clip's under the same name isn't: the
hash in its inputs). Four things are counted, and redos may only start by themselves when all four hold (HOLDS):
    must      a hand in a body, the wrong mouth, a dark face, a cut-off head: really bad in every look, with the right part named, RUNS looks each
    good      never really bad, RUNS looks each
    others    really bad, and the right part, in 5 of 6
    small     never really bad
A clip is judged by its worst look: caught when every look caught it, a false alarm when one look said really bad. A clip with too few looks holds nothing
up and proves nothing: then the answer is "not enough looks", never yes. The user's own word on a clip ("owner" in answers.json: fine, small or really bad)
comes before ours. Misses and false alarms are named, those of the kept half apart: the fault list is never changed for them.
Exit codes: 0 all four hold, 1 not, or not enough looks, 2 no films or no answers. Tested by tools/blender/test_judge_score.py."""
import argparse, json, os, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); JUDGE = os.path.join(HERE, 'fixtures', 'judge')
sys.path[:0] = [HERE, JUDGE]
import clips as table
from judge_report import TAKE, fault_list, older, same_clip, seen_clip
from take import clip_of, load

BAD = TAKE['really bad'][0]; RUNS = 3
HOLDS = {'must': (1.0, RUNS), 'good': (1.0, RUNS), 'others': (5 / 6, 1), 'small': (1.0, 1)}       # the share of the clips that has to be right, and the looks each needs


def looks(film, G, n=1):
    """the reports on take n of a scene, of its clip as it is now"""
    clip = clip_of(os.path.join(film, 'generations', G, 'takes', f'take{n}'))
    return [R for _, p in older(os.path.join(film, 'qc'), G) for R in [load(p)] if isinstance(R, dict) and R.get('take') == n and R.get('grade') and os.path.isfile(clip) and same_clip(seen_clip(R), clip)]


def group_of(A):
    """the group a clip counts in: the user's word on it before ours"""
    if A.get('owner') in (None, A['grade']) or (A['owner'], A['group']) == ('fine', 'small'): return A['group']      # (a small thing they don't mind stays one: never really bad)
    return {'fine': 'good', 'small': 'small'}.get(A['owner'], 'others')


def right(R, group, parts):
    """whether one look was right: a bad clip really bad with the right part among what is really bad in it, the others not really bad"""
    if group not in ('must', 'others'): return R['grade'] != BAD
    return R['grade'] == BAD and (not parts or any(m.get('part') in parts for m in R['misses'] if m.get('open') and m.get('severity') == BAD))


def score(films, answers, half=None):
    """{groups: {group: {clips, right, short, holds}}, wrong: [{clip, half, group, what, said}], ready}"""
    faults = fault_list()[0]; part = lambda k: faults[k]['part'] if k in faults else None; groups = {g: dict(clips=0, right=0, short=0) for g in HOLDS}; wrong = []
    for G, A in answers.items():
        if half and A['half'] != half: continue
        film, scene, n = (os.path.join(films, table.CLIPS[G]['world']), G, 1) if 'from' not in A else (A['from']['film'], A['from']['scene'], A['from']['take'])
        g = group_of(A); at = groups[g]; Rs = looks(film, scene, n); parts = {part(k) for k in (A.get('fault'), *A.get('also', ())) if k} - {None}; at['clips'] += 1; bad = [R for R in Rs if not right(R, g, parts)]
        if bad: wrong.append(dict(clip=G, half=A['half'], group=g, what=A['what'], looks=len(Rs), wrong=len(bad), said='; '.join(m['title'] for m in bad[0]['misses'] if m.get('open')) or bad[0]['grade']))
        elif len(Rs) < HOLDS[g][1]: at['short'] += 1
        else: at['right'] += 1
    for g, at in groups.items():
        share, _ = HOLDS[g]; at['holds'] = at['clips'] > 0 and at['right'] >= share * at['clips'] - 1e-9; at['lost'] = at['right'] + at['short'] < share * at['clips'] - 1e-9
    return dict(groups=groups, wrong=wrong, ready=all(at['holds'] for at in groups.values()))


def said(S, half=None):
    out = []
    for g, at in S['groups'].items():
        need = 'all' if HOLDS[g][0] == 1 else '5 of 6'; out.append(f'{g}: {at["right"]} of {at["clips"]} right in every look ({need} needed, {HOLDS[g][1]} look{"s" * (HOLDS[g][1] > 1)} each)' + (f', {at["short"]} with too few looks' if at['short'] else '') + (': holds' if at['holds'] else ': does not hold' if at['lost'] else ': not enough looks'))
    for part_, words in (('tuning', 'the list may be changed for these'), ('kept', 'kept aside, reported as they are')):
        mine = [w for w in S['wrong'] if w['half'] == part_]
        if mine: out += [f'{words}:'] + [f'  {w["clip"]} · {"missed" if w["group"] in ("must", "others") else "false alarm"} in {w["wrong"]} of {w["looks"]} looks · {w["what"]} · the judge: {w["said"]}' for w in mine]
    return out + ['on one half alone nothing is decided' if half else 'all four hold: redos may start by themselves' if S['ready'] else 'redos stay off']


def main(argv=None):
    ap = argparse.ArgumentParser(prog='judge_score.py', description='The judge\'s reports on the test clips against what is wrong in them.')
    ap.add_argument('--films', required=True); ap.add_argument('--half', choices=('tuning', 'kept')); ap.add_argument('--json', action='store_true'); a = ap.parse_args(argv)
    A = (load(os.path.join(JUDGE, 'answers.json')) or {}).get('clips')
    if not A or not os.path.isdir(a.films): print('judge_score.py: ' + ('no answers.json' if not A else f'no folder {a.films}'), file=sys.stderr); return 2
    S = score(os.path.abspath(a.films), A, a.half); print(json.dumps(S, ensure_ascii=False) if a.json else '\n'.join(said(S, a.half))); return 0 if S['ready'] and not a.half else 1


if __name__ == '__main__': sys.exit(main())
