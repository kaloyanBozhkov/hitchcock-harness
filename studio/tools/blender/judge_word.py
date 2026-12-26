"""What the user said about a take the judge has looked at, written down beside its report, so that it can be counted how often the two agree
(the app's recipe recipes/qc-critic.md, "The user's word on a judged take"):

    python tools/blender/judge_word.py --film <film> --id <G> --take <N> --agreed --words "yes, do it again"
    python tools/blender/judge_word.py --film <film> --id <G> --take <N> --fault arms-held-out=fine --words "his arms are fine"

--fault <an entry's id>=<fine | small | really bad>, once for each fault the user spoke of, is what they think of it. --agreed says that they agree
with all of the judge's really bad ones, or with a take that has none. Alma writes it from what they say anyway; nobody is asked. A take without
it is one they said nothing about, and that is never read as a yes.

It writes <film>/qc/word-<G>-take<N>.json: the judge's grade then, the user's word ("agreed" or "disagreed"), each fault with both grades, their
words. A second remark about the same take is added to the first. They disagree when one of them calls a fault really bad and the other doesn't:
    false alarm   the judge does and the user doesn't
    missed        the user does and the judge didn't
Between fine and small there is nothing to disagree about: small things are never pushed. real() reads what all films hold, and judge_score.py --real
prints it. Exit codes: 0 written, 1 refused, 2 no film, no such scene or take, no report. Standard library only. Tested by tools/blender/test_judge_word.py."""
import argparse, glob, json, os, re, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dialogue import Refused
from judge_report import GRADES, TAKE, fault_list, older, same_clip, seen_clip
from take import clip_of, film_and_scene, load, now, write

BAD = 'really bad'
TEN = 10                 # the last takes with the user's word on them that count
NINE = 9                 # of them agreed, at least, and none a false alarm
FIVE = 5                 # and the last takes the judge called really bad, with the user's word on them: none a false alarm. Then its own redos may be switched on
TWO = 2                  # false alarms among them switch the redos off again, and the ten are counted anew
TESTS = 'made for the judge\'s test clips'       # in a film's brief.md: it is no real one
ABOUT = 'What the user said about a take the judge has looked at (tools/blender/judge_word.py).'


def word_of(F, G, n): return os.path.join(F, 'qc', f'word-{G}-take{n}.json')


def looked(F, G):
    """{(take, its clip's sha1): the newest report on it} of a scene. A number given again after a take was deleted is another take"""
    out = {}
    for _, p in older(os.path.join(F, 'qc'), G):
        R = load(p)
        if isinstance(R, dict) and R.get('grade') in {t[0] for t in TAKE.values()} and isinstance(R.get('answers'), list): out[R.get('take'), seen_clip(R)] = dict(R, file=os.path.relpath(p, F))
    return out


def compare(judge, user, agreed):
    """[{fault, judge, user}] of what the user spoke of (user: {fault: grade}; agreed: with all that is really bad by the judge: {fault: grade})"""
    both = {**({k: BAD for k, g in judge.items() if g == BAD} if agreed else {}), **user}
    return [dict(fault=k, judge=judge.get(k, 'not asked'), user=g) for k, g in both.items()]


def apart(f):
    """how the two differ about one fault: 'false alarm', 'missed' or None"""
    return None if (f['judge'] == BAD) == (f['user'] == BAD) else 'false alarm' if f['judge'] == BAD else 'missed'


def put(F, G, n, agreed, faults, words, known):
    """the user's word on take n written down, or Refused"""
    if not words.strip(): raise Refused(1, '--words are the user\'s own')
    if not agreed and not faults: raise Refused(1, 'what do they think? --agreed, or --fault <id>=<grade> for each fault they spoke of. When they said nothing about it, nothing is written')
    clip = clip_of(os.path.join(F, 'generations', G, 'takes', f'take{n}')); mine = [R for (t, sha1), R in looked(F, G).items() if t == n and same_clip(sha1, clip)]
    if not mine: raise Refused(2, f'the judge has not looked at {G} take {n}: there is nothing to agree or disagree with')
    odd = [k for k in faults if k not in known]; wrong = [g for g in faults.values() if g not in GRADES]
    if odd: raise Refused(1, f'the fault list has no {", ".join(odd)}: write the entry first (the recipe, "The fault list grows")')
    if wrong: raise Refused(1, f'a grade is one of {", ".join(GRADES)}, not {", ".join(wrong)}')
    R = mine[-1]; judge = {a['fault']: a['grade'] for a in R['answers']}; p = word_of(F, G, n); was = load(p) or {}
    was = was if was.get('clip_sha1') == seen_clip(R) else {}
    before = {f['fault']: f for f in was.get('faults') or []}; new = {f['fault']: f for f in compare(judge, faults, agreed)}
    for k, f in new.items(): f['judge'] = before.get(k, f)['judge']      # (what the judge said when the user first spoke of it: a later look has read their word)
    all_ = [*{**before, **new}.values()]; open_ = [k for k, g in judge.items() if g == BAD and k not in {f['fault'] for f in all_}]
    if R['grade'] == TAKE[BAD][0] and open_ and not any(f['judge'] == BAD for f in all_): raise Refused(1, f'the judge calls it really bad for {", ".join(open_)}: --agreed, or --fault {open_[0]}=<what the user thinks of it>. When they said nothing about that, nothing is written')
    W = dict(about=ABOUT, scene=G, take=n, clip_sha1=seen_clip(R), report=was.get('report') or R['file'], judge=was.get('judge') or R['grade'], user='disagreed' if any(map(apart, all_)) else 'agreed', faults=all_, words=[*(was.get('words') or []), dict(at=now(), words=words.strip())], at=now())
    write(p, W); return W


def told(W):
    """a word in a line: where the two differ, and the user's own words"""
    return '; '.join(f'{apart(f)}: {f["fault"]} (the judge: {f["judge"]}, the user: {f["user"]})' for f in W['faults'] if apart(f)) + (' · ' if W['user'] == 'disagreed' else '') + ' / '.join(f'"{x["words"]}"' for x in W['words'])


def real(root):
    """[{film, scene, take, judge, word}] of every take the judge has looked at in the films under root, the oldest first; word: its record, None when the
    user said nothing. The judge's test films aren't real ones"""
    out = []
    for F in sorted(glob.glob(os.path.join(glob.escape(root), '*'))):
        try:
            with open(os.path.join(F, 'brief.md'), encoding='utf-8') as fh: brief = fh.read()
        except OSError: continue
        if TESTS in brief: continue
        for G in sorted({m.group(1) for x in glob.glob(os.path.join(glob.escape(F), 'qc', 'take-*.json')) for m in [re.fullmatch(r'take-(.+)-r\d+\.json', os.path.basename(x))] if m}):
            for (n, sha1), R in looked(F, G).items():
                W = load(word_of(F, G, n)); W = W if isinstance(W, dict) and W.get('clip_sha1') == sha1 and W.get('user') in ('agreed', 'disagreed') else None
                out.append(dict(film=os.path.basename(F), scene=G, take=n, judge=W['judge'] if W else R['grade'], word=W, at=(W['words'][0] if W else R).get('at') or ''))
    return sorted(out, key=lambda x: x['at'])


def trust(takes):
    """(whether the judge has earned its own redos, [the takes with a word since it was last switched off]): worked out from the takes alone, oldest first"""
    on, since = False, []; false = lambda x: any(apart(f) == 'false alarm' for f in x['word']['faults'])
    for x in takes:
        if not x['word']: continue
        since.append(x); last = since[-TEN:]; bad = [y for y in since if y['judge'] == TAKE[BAD][0]][-FIVE:]
        if on and sum(map(false, last)) >= TWO: on, since = False, []
        elif not on: on = len(last) == TEN and len(bad) == FIVE and not any(map(false, last + bad)) and sum(y['word']['user'] == 'agreed' for y in last) >= NINE
    return on, since


def trusted(takes):
    """trust() in words: where it stands, and what it takes"""
    on, since = trust(takes); last = since[-TEN:]; bad = [y for y in since if y['judge'] == TAKE[BAD][0]][-FIVE:]; yes = sum(y['word']['user'] == 'agreed' for y in last)
    false = sum(any(apart(f) == 'false alarm' for f in y['word']['faults']) for y in since if y in last or (y in bad and not on))
    if on: return f'the judge has earned it: of the last {TEN} takes with the user\'s word, {false} were false alarms. {TWO} take it away again'
    return f'the judge has not earned it yet: {len(last)} of {TEN} takes with the user\'s word, {yes} agreed ({NINE} needed); {len(bad)} of {FIVE} that it called really bad; {false} false alarm{"s" * (false != 1)} (none allowed)'


def counted(takes):
    """real()'s takes in words: how many, how often the two agreed, and each time they didn't"""
    of = lambda xs, u: sum((x['word'] or {}).get('user') == u for x in xs); line = lambda xs: f'{of(xs, "agreed")} agreed, {of(xs, "disagreed")} disagreed, {sum(not x["word"] for x in xs)} without a word from the user'
    bad = [x for x in takes if x['judge'] == TAKE[BAD][0]]
    return [f'{len(takes)} real takes looked at: {line(takes)}'] + ([f'  really bad by the judge, {len(bad)} of them: {line(bad)}'] if bad else []) + [f'  {x["film"]} {x["scene"]} take {x["take"]} · {told(x["word"])}' for x in takes if x['word'] and x['word']['user'] == 'disagreed'] + [f'  its own redos: {trusted(takes)}']


def main(argv=None):
    ap = argparse.ArgumentParser(prog='judge_word.py', description='What the user said about a take the judge has looked at.')
    ap.add_argument('--film', required=True); ap.add_argument('--id', required=True); ap.add_argument('--take', type=int, required=True)
    ap.add_argument('--agreed', action='store_true', help='with all of the judge\'s really bad faults, or with a take that has none')
    ap.add_argument('--fault', action='append', default=[], metavar='ID=GRADE', help='what the user thinks of one fault: fine, small or really bad'); ap.add_argument('--words', default='', help='the user\'s own')
    a = ap.parse_args(argv)
    try:
        F, G, _ = film_and_scene(a.film, a.id); known = fault_list()[0]
        W = put(F, G, a.take, a.agreed, dict((k.strip(), g.strip()) for k, _, g in (x.partition('=') for x in a.fault)), a.words, known)
        print(f'{G} take {a.take}: {W["user"]} · {told(W)}')
        for k in [f['fault'] for f in W['faults'] if apart(f)]: print(f'  {k}: its entry gets this too (the recipe, "The fault list grows")')
    except Refused as e:
        print(f'judge_word.py: {e}', file=sys.stderr); return e.code
    return 0


if __name__ == '__main__': sys.exit(main())
