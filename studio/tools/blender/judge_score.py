"""How good the judge of a finished Blender take is (#155 J4): its reports on the test clips against what is wrong in them.

    python tools/blender/judge_score.py --films <the folder of the test films> [--half tuning|kept] [--json]
    python tools/blender/judge_score.py --real [--films <folder>]      the real takes: how often the user agreed (judge_word.py), in the studio's own films

The clips and the truth about each are tools/blender/fixtures/judge/ (answers.json; make.py makes them); the reports are the test films' own,
qc/take-<G>-r<n>.json, as judge_report.py writes them. Every report on a clip as it is now, made with the fault list as it is now, is one look (the hashes in
it say both; a copy of a report is no second look). Looks made with an older list are told apart and count for nothing: a change of the list can turn a right
answer wrong, and a wrong one right. Four things are counted, and the list is good enough when all four hold (HOLDS). What switches the judge's own redos on is the user's word on
real takes, not this (judge_redo.py switch):
    must      a hand in a body, the wrong mouth, a dark face, a cut-off head: really bad in every look for the clip's own fault (or one of its `also`), a look each at least
    good      never really bad, two looks each at least
    others    really bad for their own fault, in 5 of 6: only those that were looked at
    small     never really bad: the same
The last two needn't be looked at (tokens; the numbers alone flag five of the eight): those that weren't are named, and a wrong look at one counts.
A clip is judged by its worst look: caught when every look caught it, a false alarm when one look said really bad. A clip with too few looks holds nothing
up and proves nothing: then the answer is "not enough looks", never yes. The user's own word on a clip ("owner" in answers.json: fine, small or really bad)
comes before ours. Misses and false alarms are named, those of the kept half apart: the fault list is never changed for them.
Exit codes: 0 all four hold, 1 not, or not enough looks, 2 no films, or answers that aren't whole (a clip without one, a fault the list doesn't know). Tested by tools/blender/test_judge_score.py."""
import argparse, json, os, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); JUDGE = os.path.join(HERE, 'fixtures', 'judge')
sys.path[:0] = [HERE, JUDGE]
import clips as table
import judge_word
from judge_report import STUDIO, TAKE, fault_list, older, same_clip, seen_clip
from take import clip_of, load

BAD = TAKE['really bad'][0]
HOLDS = {'must': (1.0, 1), 'good': (1.0, 2), 'others': (5 / 6, 0), 'small': (1.0, 0)}       # the share of the clips that has to be right, and the looks each needs


def looks(film, G, n, sums):
    """([the reports on take n of a scene, of its clip as it is now, made with the fault list of that hash], [those made with another list])"""
    clip = clip_of(os.path.join(film, 'generations', G, 'takes', f'take{n}')); seen = set(); now, then = [], []
    for _, p in older(os.path.join(film, 'qc'), G):
        R = load(p)
        if not (isinstance(R, dict) and R.get('take') == n and R.get('grade') and os.path.isfile(clip) and same_clip(seen_clip(R), clip)): continue
        key = json.dumps([R.get('at'), R.get('answers')], sort_keys=True)
        if key not in seen: seen.add(key); (now if R.get('faults') == sums else then).append(R)
    return now, then


def group_of(A):
    """the group a clip counts in: the user's word on it before ours"""
    if A.get('owner') in (None, A['grade']) or (A['owner'], A['group']) == ('fine', 'small'): return A['group']      # (a small thing they don't mind stays one: never really bad)
    return {'fine': 'good', 'small': 'small'}.get(A['owner'], 'others')


def named(A): return {k for k in (A.get('fault'), *A.get('also', ())) if k}


def unwhole(answers, known):
    """what is wrong with the answers themselves: with less than all clips, or a fault nobody can name, a yes would be worth nothing"""
    bad = [f'{G}: no answer' for G in table.CLIPS if G not in answers]
    for G, A in answers.items():
        bad += [f'{G}: the fault list has no "{k}"' for k in sorted(named(A) - set(known))]
        if group_of(A) in ('must', 'others') and not named(A): bad.append(f'{G}: really bad, and no fault is named')
    return bad


def right(R, group, faults):
    """whether one look was right: a bad clip really bad for its own fault, the others not really bad"""
    if group not in ('must', 'others'): return R['grade'] != BAD
    return R['grade'] == BAD and any(m.get('fault') in faults for m in R.get('misses') or [] if isinstance(m, dict) and m.get('open') and m.get('severity') == BAD)


def score(films, answers, half=None):
    """{groups: {group: {clips, right, short, unseen, holds, lost, before: [right, looks] with an older list}}, wrong: [{clip, half, group, what, said}], unseen, ready}"""
    sums = fault_list()[1]; groups = {g: dict(clips=0, right=0, short=0, unseen=0, before=[0, 0]) for g in HOLDS}; wrong = []; unseen = []
    for G, A in answers.items():
        if half and A['half'] != half: continue
        film, scene, n = (os.path.join(films, table.CLIPS[G]['world']), G, 1) if 'from' not in A else (A['from']['film'], A['from']['scene'], A['from']['take'])
        g = group_of(A); at = groups[g]; at['clips'] += 1; Rs, then = looks(film, scene, n, sums); bad = [R for R in Rs if not right(R, g, named(A))]
        at['before'][0] += sum(right(R, g, named(A)) for R in then); at['before'][1] += len(then)
        if bad: wrong.append(dict(clip=G, half=A['half'], group=g, what=A['what'], looks=len(Rs), wrong=len(bad), said='; '.join(m['title'] for m in bad[0].get('misses') or [] if isinstance(m, dict) and m.get('open')) or bad[0]['grade']))
        elif len(Rs) < max(1, HOLDS[g][1]): at['short'] += 1; at['unseen'] += not Rs; unseen += [G] * (not Rs)
        else: at['right'] += 1
    for g, at in groups.items():
        share, need = HOLDS[g]; at['lost'] = at['right'] + at['short'] < share * at['clips'] - 1e-9; at['holds'] = at['clips'] > 0 and not at['lost'] and (not need or at['right'] >= share * at['clips'] - 1e-9)
    return dict(groups=groups, wrong=wrong, unseen=unseen, ready=all(at['holds'] for at in groups.values()))


def said(S, half=None):
    out = []
    for g, at in S['groups'].items():
        need = 'all' if HOLDS[g][0] == 1 else '5 of 6'; runs = HOLDS[g][1]; out.append(f'{g}: {at["right"] + at["short"] - at["unseen"]} of {at["clips"]} right {"so far" if at["short"] else "in every look"} ({need} needed' + (f', {runs} look{"s" * (runs > 1)} each)' if runs else ' of those looked at)') + (f', {at["unseen"]} not looked at' if at['unseen'] else '') + ('' if at['unseen'] == at['clips'] and not runs else ': holds' if at['holds'] else ': does not hold' if at['lost'] else ': not enough looks'))
        if at['before'][1]: out.append(f'  not counted, made with an older fault list: {at["before"][0]} of {at["before"][1]} looks right')
    for part_, words in (('tuning', 'the list may be changed for these'), ('kept', 'kept aside, reported as they are')):
        mine = [w for w in S['wrong'] if w['half'] == part_]
        if mine: out += [f'{words}:'] + [f'  {w["clip"]} · {"missed" if w["group"] in ("must", "others") else "false alarm"} in {w["wrong"]} of {w["looks"]} looks · {w["what"]} · the judge: {w["said"]}' for w in mine]
    if S['unseen']: out.append('not looked at: ' + ', '.join(S['unseen']))
    return out + ['on one half alone nothing is decided' if half else 'what has to hold holds' if S['ready'] else 'not good enough yet']


def main(argv=None):
    ap = argparse.ArgumentParser(prog='judge_score.py', description='The judge\'s reports on the test clips against what is wrong in them.')
    ap.add_argument('--films'); ap.add_argument('--real', action='store_true', help='the user\'s word on real takes, not the test clips'); ap.add_argument('--half', choices=('tuning', 'kept')); ap.add_argument('--json', action='store_true'); a = ap.parse_args(argv)
    films = a.films or (os.path.join(STUDIO, 'assets', 'films') if a.real else '')
    if not os.path.isdir(films): print('judge_score.py: ' + (f'no folder {films}' if films else '--films says where the test films are'), file=sys.stderr); return 2
    if a.real: T = judge_word.real(films); print(json.dumps(T, ensure_ascii=False) if a.json else '\n'.join(judge_word.counted(T, judge_word.trouble(films)))); return 0
    A = (load(os.path.join(JUDGE, 'answers.json')) or {}).get('clips')
    if not A: print('judge_score.py: no answers.json', file=sys.stderr); return 2
    odd = unwhole(A, fault_list()[0])
    if odd: print('judge_score.py: the answers are not whole:\n  ' + '\n  '.join(odd), file=sys.stderr); return 2
    S = score(os.path.abspath(films), A, a.half); print(json.dumps(S, ensure_ascii=False) if a.json else '\n'.join(said(S, a.half))); return 0 if S['ready'] and not a.half else 1


if __name__ == '__main__': sys.exit(main())
