"""Rig path D (#34): a model version's paid rig, Meshy rigging on fal.ai, the quote and card, then the run after the go;
and the bone map that brings Meshy's skeleton onto the kit's 16 bones (bonemaps/meshy.json), for rig.py --path D.

    python tools/blender/rig_meshy.py quote <film> --cid C01 [--version N] [--go "<the words that cover it>"]
    python tools/blender/rig_meshy.py run <film> --quote <QID> [--timeout SECONDS]

Path D, in this order (tools/blender/README.md, Rigging, Path D):
  1. rig.py --path D --export writes the version's T-pose mesh as v<N>/meshy/<CID>-v<N>-rig-in.glb (on the Mac);
  2. quote: fal-ai/meshy/rigging (the catalogue's defaults: skeleton meshyrig, no fingers, no animation) with that file
     and the record's height, for <CID>, kind rig, stage "2 Characters", label "<CID> rig v<N> meshy". The card asks
     for the go unless --go names what covers it (this tool never writes one); over the cap it always asks; the film's
     open quotes (fallib.open_eur: not run yet) count against the cap, "in open quotes not run yet" on the card. Refused, one line each: a version rigged already,
     checks.proportions not pass, no input file (rig.py --export first), a Meshy rig of v<N> already in model/source/
     (nothing to pay for: rig.py --rigged), and a quote of v<N> that is still open;
  3. run: tools/fal/fal.py's run (retries, timeouts, the job id written before polling, a re-run polls and never sends
     again) into cast/<CID>-<name>/model/source/<CID>-meshy-rig-v<N>.glb with its receipt beside it (Meshy's
     rig_task_id kept in its "result"). A job that failed at fal because Meshy could not finish analysing the pose
     (service_unavailable, a 503) is quoted again once, with the same go (label "... meshy (retry)"), and run when that
     go covers it; the original quote records it (retried_by), and a second retry of the same version is refused
     ("retried once already");
  4. rig.py --path D --rigged <CID>-meshy-rig-v<N>.glb writes the record from Meshy's joints (v<N>/meshy/proportions.json)
     and names its grey control (figure_check.py --proportions <it>); then rig.py --path D --rigged ... --bends <that
     control's figure-check.json> rigs it (on the Mac, #72).
Exit codes as tools/fal/fal.py's (0 ok, 1 refused or failed, 2 no such film, 3 waiting for the go, 4 no key, 5 still
running at fal, 6 the fal balance is used up).
For rig.py: load_map(), groups(), kit_joints(), symmetrise(), upright(), joints_off(), paid_from_receipt(). Standard library
only. Tested by tools/blender/test_rig_meshy.py, against tools/fal/standin.py, never the real fal."""
import argparse, json, math, os, re, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'fal'))
import fallib as fal, model
from generate import STAGE, _folder

ENDPOINT = 'fal-ai/meshy/rigging'
MAP = 'meshy'
MAPS = os.path.join(HERE, 'bonemaps')
LABEL = re.compile(r'^(?P<cid>\S+) rig v(?P<n>\d+) meshy(?P<retry> \(retry\))?$')
RETRY = ('service_unavailable', 'http 503')         # Meshy could not finish analysing the pose (503): tried once more
MIRROR = 0.01                                       # mapped joints this far from mirrored (m) are symmetrised (body.check)
CHAIN = {'hips': 'spine', 'spine': 'neck', 'neck': 'head', 'uarm': 'farm', 'farm': 'hand', 'thigh': 'shin', 'shin': 'foot'}


class MapError(Exception):
    """A skeleton the bone map cannot take, or a map that is not one: one plain line"""


# ---------------------------------------------------------------- the files of a version
def rig_in(cid, n):
    """The export's file, from the version's folder"""
    return os.path.join('meshy', f'{cid}-v{n}-rig-in.glb')


def rigged_name(cid, n):
    """The rigged file's stem in model/source/"""
    return f'{cid}-meshy-rig-v{n}'


def rig_cmd(film, cid, n, path, *more):
    """rig.py's command line for this version on a path (what to run on the Mac)"""
    return ' '.join(['.venv/bin/python tools/previz/blender_run.py tools/blender/rig.py --', '--film', film, '--cid', cid,
                     '--version', str(n), '--path', path, *more])


def rig_d(film, cid, n, *more):
    """rig.py --path D's command line for this version (what to run on the Mac)"""
    return rig_cmd(film, cid, n, 'D', *more)


def version(film, cid, n=None):
    """(n, the version's folder, its record); FalError when there is no such version or its record has problems"""
    d = os.path.join(_folder(film, cid), 'model')
    have = model.versions(d)
    if not have:
        raise fal.FalError(f'{cid} has no model version (import one: tools/blender/import_model.py)')
    n = n or have[-1]
    if n not in have:
        raise fal.FalError(f'{cid} has no v{n} (it has {", ".join(f"v{k}" for k in have)})')
    try:
        rec = model.load(os.path.join(d, f'v{n}', 'model.json'))
    except model.ModelError as e:
        raise fal.FalError(str(e))
    return n, os.path.join(d, f'v{n}'), rec


# ---------------------------------------------------------------- quote and run
def quote(film, cid, n=None, go=None, retry=False):
    """Path D's quote (the docstring's step 2): the fal quote, its card and the refusals"""
    film = os.path.abspath(os.path.expanduser(film))
    shown = os.path.relpath(film)
    n, folder, rec = version(film, cid, n)
    why = model.rig_refusal(rec)
    if why:
        raise fal.FalError(why + ('' if rec.get('rig') is not None else
                                  f' (v{n}): path D rigs a measured T-pose, as path B does (re-import it, or use a rig of '
                                  'your own: path C, #13)'))
    src = os.path.join(os.path.dirname(folder), 'source', rigged_name(cid, n) + '.glb')
    if os.path.exists(src):
        raise fal.FalError(f'v{n} has its Meshy rig already ({os.path.relpath(src, film)}): nothing to pay for; map it: '
                           + rig_d(shown, cid, n, '--rigged', os.path.basename(src)))
    glb = os.path.join(folder, rig_in(cid, n))
    if not os.path.isfile(glb):
        raise fal.FalError(f'no {os.path.relpath(glb, film)}: export it first (on the Mac): ' + rig_d(shown, cid, n, '--export'))
    label = f'{cid} rig v{n} {MAP}' + (' (retry)' if retry else '')
    same = [q['id'] for q, _ in fal.open_quotes(film) if of(q) == (cid, n)]
    if same:
        raise fal.FalError(f'v{n}\'s Meshy rig is quoted already ({same[0]}): run it after its go: tools/blender/rig_meshy.py '
                           f'run {shown} --quote {same[0]}')
    ep = fal.endpoint(ENDPOINT)
    item = {ep['fields']['model']: {'file': os.path.relpath(glb, film)}, ep['fields']['height']: float(rec['height'])}
    what = f'{cid} {model.cast_name(_folder(film, cid))} rig v{n} · Meshy'
    return fal.quote(film, ENDPOINT, [item], cid, 'rig', what, STAGE, label, go, pending_eur=fal.open_eur(film),
                     pending_from='open')


def of(q):
    """(cid, n) of a Meshy rig's quote, its retry too; None for any other quote"""
    m = LABEL.match(q.get('label') or '') if q.get('endpoint') == ENDPOINT else None
    return (m['cid'], int(m['n'])) if m else None


def retryable(job):
    """A job Meshy failed at analysing the pose (fal's service_unavailable, or a 503): tried once more"""
    return job.get('state') == 'failed' and job.get('error_type') in RETRY


def run(film, qid, timeout=900):
    """The run (the docstring's step 3): [the receipt, its file's path from the film], and the retry's quote line when
    one was made"""
    film = os.path.abspath(os.path.expanduser(film))
    q = fal.load_quote(film, qid)
    m = LABEL.match(q.get('label') or '')
    if q.get('endpoint') != ENDPOINT or not m or m['cid'] != q.get('for'):
        raise fal.FalError(f'{qid} is not a Meshy rig\'s quote (tools/blender/rig_meshy.py quote makes them; run others with '
                           'tools/fal/fal.py run)')
    cid, n = m['cid'], int(m['n'])
    out = os.path.relpath(os.path.join(_folder(film, cid), 'model', 'source'), film)
    try:
        receipt = fal.run(film, qid, out, rigged_name(cid, n), timeout)[0]
    except fal.FalError as e:
        q = fal.load_quote(film, qid)
        if m['retry'] or not retryable(q['jobs'][0]):
            raise
        done = q.get('retried_by') or next((r['id'] for r in fal.quotes(film) if of(r) == (cid, n)
                                            and LABEL.match(r['label'])['retry']), None)
        if done:
            raise fal.FalError(f'{e}; retried once already ({done}): quote it again yourself')
        again = quote(film, cid, n, q.get('go'), retry=True)
        fal.save_quote(film, dict(q, retried_by=again['id']))
        line = f'{e}; quoted again once: {fal.quote_line(again)}'
        if again['asks']:
            raise fal.Waiting(line)
        print(line, file=sys.stderr)
        return run(film, again['id'], timeout)
    return receipt, os.path.join(out, receipt['file'])


def paid_from_receipt(path):
    """(rig.paid, Meshy's rig_task_id) from the rigged file's receipt (<stem>.fal.json beside it); MapError when it is
    not one"""
    try:
        with open(path, encoding='utf-8') as fh:
            r = json.load(fh)
        return {k: r[k] for k in ('service', 'endpoint', 'job_id', 'cost')}, (r.get('result') or {}).get('rig_task_id')
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise MapError(f'{os.path.basename(path)}: not a fal receipt ({e}); path D maps the file rig_meshy.py run '
                       'downloaded, with its receipt beside it')


# ---------------------------------------------------------------- the bone map
def load_map(name=MAP):
    """bonemaps/<name>.json, checked: every kit bone has its source bones and its head's joint; MapError otherwise"""
    try:
        with open(os.path.join(MAPS, f'{name}.json'), encoding='utf-8') as fh:
            m = json.load(fh)
    except (OSError, ValueError) as e:
        raise MapError(f'no bone map {name} ({e})')
    kit = model.bodies.BONES
    named = {b for bs in m.get('bones', {}).values() for b in bs}
    probs = [f'{k} has no source bones' for k in kit if not m.get('bones', {}).get(k)]
    probs += [f'{k}: not a kit bone' for k in sorted(set(m.get('bones', {})) - set(kit))]
    probs += [f'{k} has no head joint' for k in kit if not (m.get('joints', {}).get(k) or {}).get('head')]
    for k, j in m.get('joints', {}).items():
        tail = j.get('tail')
        ends = [j.get('head')] + (tail['extent'] if isinstance(tail, dict) else [tail] if tail else [])
        probs += [f'{k}: joint {e} is not a mapped bone' for e in ends if e not in named]
    if probs:
        raise MapError(f'bonemaps/{name}.json: ' + '; '.join(probs))
    return m


def groups(m, names):
    """{kit bone: [the rig's bones riding it]} for a rig whose bones are names, and the names the map leaves out.
    MapError, naming the kit bones left unmapped, when one of the map's bones is not in the rig (another family, or
    part of one)"""
    names = list(names)
    unmapped = [k for k, bs in m['bones'].items() if any(b not in names for b in bs)]
    if unmapped:
        missing = sorted({b for k in unmapped for b in m['bones'][k] if b not in names})
        raise MapError(f'the rig is not {m["id"]}\'s family ({m.get("family", "")}): kit bones '
                       f'{", ".join(unmapped)} unmapped (no {", ".join(missing)})')
    named = {b for bs in m['bones'].values() for b in bs}
    out = {k: list(bs) for k, bs in m['bones'].items()}
    rest = []
    for b in names:
        if b in named:
            continue
        k = next((k for k, p in (m.get('fingers') or {}).items() if b.startswith(p)), None)
        if k:
            out[k].append(b)
        else:
            rest.append(b)
    return out, rest


def _sub(a, b): return [x - y for x, y in zip(a, b)]


def extent(head, a, b, points):
    """From head along a to b, out to the farthest of points (head itself when there are none past it)"""
    d = _sub(b, a)
    k = math.sqrt(sum(x * x for x in d)) or 1.0
    u = [x / k for x in d]
    far = max((sum(x * y for x, y in zip(_sub(p, head), u)) for p in points), default=0.0)
    return [h + max(far, 0.0) * x for h, x in zip(head, u)]


def kit_joints(m, heads, points_of):
    """{kit bone: (head, tail)} from the rig's joint heads {name: [x, y, z]} by the map's joints: each head a named
    joint; a tail its chain's next kit bone's head (CHAIN), else the map's tail (a joint, or its extent over
    points_of(kit bone), that bone's own vertices)"""
    head = {k: list(heads[j['head']]) for k, j in m['joints'].items()}
    out = {}
    for k, j in m['joints'].items():
        part, _, side = k.partition('.')
        nxt = CHAIN.get(part)
        tail = j.get('tail')
        if nxt:
            t = head[nxt + ('.' + side if side else '')]
        elif isinstance(tail, dict):
            a, b = tail['extent']
            t = extent(head[k], heads[a], heads[b], points_of(k))
        else:
            t = list(heads[tail])
        out[k] = (head[k], t)
    return out


def symmetrise(bones, within=MIRROR):
    """The bones with each .L and .R pair mirrored about x = 0 (their mean) when they are more than within apart, as
    body.check needs; and {pair: how far apart they were (m)} for those"""
    out, moved = dict(bones), {}
    for n in [n for n in bones if n.endswith('.L')]:
        r = n[:-1] + 'R'
        far = max(max(abs(bones[n][i][0] + bones[r][i][0]), abs(bones[n][i][1] - bones[r][i][1]),
                      abs(bones[n][i][2] - bones[r][i][2])) for i in (0, 1))
        if far > within:
            mean = [[(abs(bones[n][i][0]) + abs(bones[r][i][0])) / 2] + [(bones[n][i][c] + bones[r][i][c]) / 2 for c in (1, 2)]
                    for i in (0, 1)]
            out[n] = tuple(list(p) for p in mean)
            out[r] = tuple([-p[0], p[1], p[2]] for p in mean)
            moved[f'{n} {r}'] = round(far, 4)
    return out, moved


def upright(bones, height):
    """The bones with the head's tail straight above its head, at the model's height (the record's head_top, as
    body.from_rest_bones takes it): the kit's rest head is upright (body.check: the eyes are measured up it) and reaches
    the top; Meshy's head_end leans and stops short"""
    h = bones['head'][0]
    return dict(bones, head=(h, [h[0], h[1], height]))


def joints_off(bones, ref):
    """{kit bone: how far its head is from ref's (m)}"""
    return {k: round(math.dist(bones[k][0], ref[k][0]), 4) for k in ref if k in bones}


# ---------------------------------------------------------------- the command line
def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('quote', help='quote a version\'s Meshy rig and write its card')
    p.add_argument('film')
    p.add_argument('--cid', required=True)
    p.add_argument('--version', type=int, help='the version (the newest by default)')
    p.add_argument('--go', help='the words that cover it (the owner\'s)')
    p = sub.add_parser('run', help='run the quoted rig after its go')
    p.add_argument('film')
    p.add_argument('--quote', required=True)
    p.add_argument('--timeout', type=float, default=900)
    A = ap.parse_args()

    def act():
        if A.command == 'quote':
            print(fal.quote_line(quote(A.film, A.cid, A.version, A.go)))
            return
        receipt, rel = run(A.film, A.quote, A.timeout)
        m = LABEL.match(fal.load_quote(os.path.abspath(A.film), receipt['quote'])['label'])
        task = (receipt.get('result') or {}).get('rig_task_id')
        print(f'{receipt["file"]}: {receipt["service"]}, job {receipt["job_id"]}' + (f', Meshy task {task}' if task else ''))
        print('next (on the Mac): ' + rig_d(os.path.relpath(os.path.abspath(A.film)), m['cid'], m['n'], '--rigged',
                                            os.path.basename(rel)))

    fal.exit_on_error(act, ((model.ModelError, 1),))


if __name__ == '__main__':
    main()
