"""What the user said about a take the judge has looked at, written down beside its report, so that it can be counted how often the two agree
(the app's recipe recipes/qc-critic.md, "The user's word on a judged take"):

    python tools/blender/judge_word.py --film <film> --id <G> --take <N> --agreed --words "yes, do it again"
    python tools/blender/judge_word.py --film <film> --id <G> --take <N> --fault arms-held-out=fine --words "his arms are fine"

--fault <an entry's id>=<fine | small | really bad>, once for each fault the user spoke of, is what they think of it. --agreed says that they agree
with all of the judge's really bad ones, or with a take that has none. A remark about small things alone, without --agreed, is kept and counts neither
way. Alma writes it from what they say anyway; nobody is asked. A take without
it is one they said nothing about, and that is never read as a yes.

Each remark is a line of the studio's own list, judge-words.jsonl in the app's harness folder. It only grows, and it is what is counted: by the clip's
hash, so that a copied film counts nothing twice, and a deleted film, take or word file takes nothing back. The list holds the user's words, stays on
their machine and is never in the repo (.gitignore: /harness/). The same is written beside the report, <film>/qc/word-<G>-take<N>-<the clip's
hash>.json: the judge's grade then, the user's word ("agreed", "disagreed" or "neither"), each fault with both grades, their words. A second
remark about the same clip is added to the first. They disagree when one of them calls a fault really bad and the other doesn't:
    false alarm   the judge does and the user doesn't
    missed        the user does and the judge didn't
Between fine and small there is nothing to disagree about: small things are never pushed. real() reads the list and the films, trouble() says what of it
can't be read, and judge_score.py --real prints both. Exit codes: 0 written, 1 refused, 2 no film, no such scene or take, no report. Standard library only. Tested by tools/blender/test_judge_word.py."""
import argparse, contextlib, fcntl, glob, json, os, re, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dialogue import Refused
from judge_report import GRADES, TAKE, fault_list, older, same_clip, seen_clip
from take import REPO, clip_of, film_and_scene, load, now, write

BAD = 'really bad'
TEN = 10                 # the last takes with a yes or a no of the user's that count
NINE = 9                 # of them agreed, at least, and none a false alarm
FIVE = 5                 # and the last takes the judge called really bad, with the user's word on them: none a false alarm. Then its own redos may be switched on
TWO = 2                  # false alarms among them switch the redos off again, and the ten are counted anew; as many missed faults, and the user is asked whether to go on
TESTS = 'made for the judge\'s test clips'       # in a film's brief.md: it is no real one
ABOUT = 'What the user said about a take the judge has looked at (tools/blender/judge_word.py).'
WORDS = ('agreed', 'disagreed', 'neither')


def word_of(F, G, n, sha1): return os.path.join(F, 'qc', f'word-{G}-take{n}-{sha1[:8]}.json')
def list_of(): return os.path.join(os.environ.get('HARNESS_DIR') or os.path.join(os.environ.get('HARNESS_APP') or REPO, 'harness'), 'judge-words.jsonl')
def name_of(F): return os.path.basename(os.path.realpath(F))


@contextlib.contextmanager
def writing():
    """one writer at a time, from what is read to what is written: two remarks at once are both kept"""
    os.makedirs(os.path.dirname(list_of()), exist_ok=True)
    with open(list_of() + '.lock', 'w') as fh: fcntl.flock(fh, fcntl.LOCK_EX); yield


def whole(W):
    """whether a word is one: whose clip, what it comes to, and the user's own words (faults may be empty: a good take they agreed with)"""
    return isinstance(W, dict) and W.get('user') in WORDS and bool(W.get('clip_sha1')) and isinstance(W.get('faults'), list) and all(isinstance(f, dict) and {'fault', 'judge', 'user'} <= set(f) for f in W['faults']) and isinstance(W.get('words'), list) and bool(W['words'])


def listed():
    """({a clip's hash: the last line about it}, in the order the user first spoke of them; [what can't be read])"""
    out, bad = {}, []
    try:
        with open(list_of(), encoding='utf-8') as fh: lines = fh.read().splitlines()
    except FileNotFoundError: return out, bad
    except (OSError, UnicodeDecodeError) as e: return out, [f'the list of the user\'s words ({list_of()}: {type(e).__name__})']
    for i, l in enumerate(lines, 1):
        W = None
        with contextlib.suppress(ValueError): W = json.loads(l)
        if whole(W): out[W['clip_sha1']] = W          # (a later line keeps its clip's place)
        elif l.strip(): bad.append(f'line {i} of the list of the user\'s words ({list_of()})')
    return out, bad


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
    with writing(): return _put(F, G, n, agreed, faults, words, known)


def _put(F, G, n, agreed, faults, words, known):
    if not words.strip(): raise Refused(1, '--words are the user\'s own')
    if not agreed and not faults: raise Refused(1, 'what do they think? --agreed, or --fault <id>=<grade> for each fault they spoke of. When they said nothing about it, nothing is written')
    clip = clip_of(os.path.join(F, 'generations', G, 'takes', f'take{n}')); mine = [R for (t, sha1), R in looked(F, G).items() if t == n and sha1 and same_clip(sha1, clip)]
    if not mine: raise Refused(2, f'the judge has not looked at {G} take {n}: there is nothing to agree or disagree with')
    odd = [k for k in faults if k not in known]; wrong = [g for g in faults.values() if g not in GRADES]
    if odd: raise Refused(1, f'the fault list has no {", ".join(odd)}: write the entry first (the recipe, "The fault list grows")')
    if wrong: raise Refused(1, f'a grade is one of {", ".join(GRADES)}, not {", ".join(wrong)}')
    R = mine[-1]; judge = {a['fault']: a['grade'] for a in R['answers']}; sha1 = seen_clip(R); there, bad = listed()
    if bad: raise Refused(1, f'{bad[0]} can\'t be read: nothing is written until that is put right')
    if not testing(F) and not there and glob.glob(os.path.join(glob.escape(os.path.dirname(os.path.realpath(F))), '*', 'qc', 'word-*.json')): raise Refused(1, f'the list of the user\'s words is gone or empty ({list_of()}), and there are word files beside the takes: nothing is written until it is back (from a backup of the harness folder)')
    was = there.get(sha1) or {}; before = {f['fault']: f for f in was.get('faults') or []}; new = {f['fault']: f for f in compare(judge, faults, agreed)}
    for k, f in new.items(): f['judge'] = before.get(k, f)['judge']      # (what the judge said when the user first spoke of it: a later look has read their word)
    all_ = [*{**before, **new}.values()]; open_ = [k for k, g in judge.items() if g == BAD and k not in {f['fault'] for f in all_}]; agreed = agreed or bool(was.get('agreed'))
    if R['grade'] == TAKE[BAD][0] and open_ and not any(f['judge'] == BAD for f in all_): raise Refused(1, f'the judge calls it really bad for {", ".join(open_)}: --agreed, or --fault {open_[0]}=<what the user thinks of it>. When they said nothing about that, nothing is written')
    user = 'disagreed' if any(map(apart, all_)) else 'agreed' if agreed or any(f['judge'] == f['user'] == BAD for f in all_) else 'neither'
    W = dict(about=ABOUT, film=name_of(F), scene=G, take=n, clip_sha1=sha1, report=was.get('report') or R['file'], judge=was.get('judge') or R['grade'], user=user, agreed=agreed, faults=all_, words=[*(was.get('words') or []), dict(at=now(), words=words.strip())], at=now())
    if not testing(F):
        with open(list_of(), 'a+b') as fh:
            if fh.tell(): fh.seek(-1, os.SEEK_END); cut = fh.read(1) != b'\n'          # (a last line without its end, by an editor or a full disk: the new one never sticks to it)
            else: cut = False
            fh.write(b'\n' * cut + json.dumps({k: v for k, v in W.items() if k != 'about'}, ensure_ascii=False).encode() + b'\n'); fh.flush(); os.fsync(fh.fileno())
    write(word_of(F, G, n, sha1), W); return W


def told(W):
    """a word in a line: where the two differ, and the user's own words"""
    return '; '.join(f'{apart(f)}: {f["fault"]} (the judge: {f["judge"]}, the user: {f["user"]})' for f in W['faults'] if apart(f)) + (' · ' if any(map(apart, W['faults'])) else '') + ' / '.join(f'"{x["words"]}"' for x in W['words'])


def testing(F):
    """whether it is one of the judge's test films"""
    try:
        with open(os.path.join(F, 'brief.md'), encoding='utf-8') as fh: return TESTS in fh.read()
    except OSError: return False


def films(root):
    """the real films under root, each folder once, however many links lead to it"""
    return sorted({os.path.realpath(p) for p in glob.glob(os.path.join(glob.escape(root), '*')) if os.path.isfile(os.path.join(p, 'brief.md')) and not testing(p)})


def trouble(root):
    """what is lost or can't be read of the user's words, in words: a word file that is broken, or one the list doesn't have. While there is any, the
    count can't be trusted"""
    there, out = listed()
    for F in films(root):
        for p in sorted(glob.glob(os.path.join(glob.escape(F), 'qc', 'word-*.json'))):
            W = load(p); at = os.path.join(name_of(F), os.path.relpath(p, F))
            if not whole(W): out.append(f'{at} can\'t be read')
            elif len((there.get(W['clip_sha1']) or {}).get('words') or []) < len(W['words']): out.append(f'{at} has words that are not in the list ({list_of()})')
    return out


def real(root):
    """[{film, scene, take, judge, word}] of every clip the judge has looked at, each once: first those the user spoke of, as the list has them and in the
    order in which they first did, also when the film is gone; then the others in the films under root, with no word"""
    there = listed()[0]; out = [dict(film=W.get('film'), scene=W.get('scene'), take=W.get('take'), judge=W.get('judge'), word=W) for W in there.values()]; seen = set(there)
    for F in films(root):
        for G in sorted({m.group(1) for x in glob.glob(os.path.join(glob.escape(F), 'qc', 'take-*.json')) for m in [re.fullmatch(r'take-(.+)-r\d+\.json', os.path.basename(x))] if m}):
            for (n, sha1), R in looked(F, G).items():
                if sha1 not in seen: seen.add(sha1); out.append(dict(film=name_of(F), scene=G, take=n, judge=R['grade'], word=None))
    return out


def trust(takes):
    """(whether the judge has earned its own redos, [the takes with a yes or a no since it was last switched off]): worked out from the takes alone, in the
    order in which the user first spoke of them"""
    on, since = False, []; false = lambda x: any(apart(f) == 'false alarm' for f in x['word']['faults'])
    for x in takes:
        if not x['word'] or x['word']['user'] == 'neither': continue
        since.append(x); last = since[-TEN:]; bad = [y for y in since if y['judge'] == TAKE[BAD][0]][-FIVE:]
        if on and sum(map(false, last)) >= TWO: on, since = False, []
        elif not on: on = len(last) == TEN and len(bad) == FIVE and not any(map(false, last + bad)) and sum(y['word']['user'] == 'agreed' for y in last) >= NINE
    return on, since


def missed(takes):
    """how many of the last TEN takes had a fault that the judge missed"""
    return sum(any(apart(f) == 'missed' for f in x['word']['faults']) for x in trust(takes)[1][-TEN:])


def trusted(takes):
    """trust() in words: where it stands, and what it takes"""
    on, since = trust(takes); last = since[-TEN:]; bad = [y for y in since if y['judge'] == TAKE[BAD][0]][-FIVE:]; yes = sum(y['word']['user'] == 'agreed' for y in last)
    false = sum(any(apart(f) == 'false alarm' for f in y['word']['faults']) for y in since if y in last or (y in bad and not on))
    if on: return f'the judge has earned it: of the last {TEN} takes with the user\'s word, {false} were false alarms. {TWO} take it away again'
    return f'the judge has not earned it yet: {len(last)} of {TEN} takes with the user\'s word, {yes} agreed ({NINE} needed); {len(bad)} of {FIVE} that it called really bad; {false} false alarm{"s" * (false != 1)} (none allowed)'


def counted(takes, lost=()):
    """real()'s takes in words: how many, how often the two agreed, and what the user said of each, so that they can check it; lost: trouble()'s"""
    of = lambda xs, u: sum((x['word'] or {}).get('user') == u for x in xs)
    line = lambda xs: f'{of(xs, "agreed")} agreed, {of(xs, "disagreed")} disagreed, {of(xs, "neither")} counted neither way, {sum(not x["word"] for x in xs)} without a word from the user'; bad = [x for x in takes if x['judge'] == TAKE[BAD][0]]
    return [f'{len(takes)} real takes looked at: {line(takes)}'] + ([f'  really bad by the judge, {len(bad)} of them: {line(bad)}'] if bad else []) + \
        [f'  {x["film"]} {x["scene"]} take {x["take"]} · the judge: {x["judge"]} · {x["word"]["user"]} · {told(x["word"])}' for x in takes if x['word']] + [f'  not whole: {x}' for x in lost] + \
        [f'  its own redos: {"off until that is put right" if lost else trusted(takes)}']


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
