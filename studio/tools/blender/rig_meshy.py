"""Rig path D (#34): a model version's paid rig, Meshy rigging on fal.ai, the quote and card, then the run after the go;
and the bone map that brings Meshy's skeleton onto the kit's 16 bones (bonemaps/meshy.json, through bonemap.py), for
rig.py --path D.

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
For rig.py: paid_from_receipt(), and bonemap.py's load_map(), groups(), kit_joints(), symmetrise(), upright(), joints_off()
(the bone map's code lives there, path C's too). Standard library only. Tested by tools/blender/test_rig_meshy.py, against tools/fal/standin.py, never the real fal."""
import argparse, json, os, re, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'fal'))
import fallib as fal, model
from bonemap import MapError, MAPS, extent, groups, joints_off, kit_joints, load_map, symmetrise, upright
from generate import STAGE, _folder

ENDPOINT = 'fal-ai/meshy/rigging'
MAP = 'meshy'
LABEL = re.compile(r'^(?P<cid>\S+) rig v(?P<n>\d+) meshy(?P<retry> \(retry\))?$')
RETRY = ('service_unavailable', 'http 503')         # Meshy could not finish analysing the pose (503): tried once more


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
    """(rig.paid, Meshy's rig_task_id) from the rigged file's receipt (<stem>.fal.json beside it; model.paid_from_receipt);
    MapError when it is not a rigging job's"""
    then = '; path D maps the file rig_meshy.py run downloaded, with its receipt beside it'
    try:
        paid = model.paid_from_receipt(path)
        with open(path, encoding='utf-8') as fh:
            task = (json.load(fh).get('result') or {}).get('rig_task_id')
    except (model.ModelError, OSError, ValueError, AttributeError) as e:
        raise MapError(f'{e}{then}')
    if paid is None:
        raise MapError(f'{os.path.basename(path)}: not a rigging job\'s receipt{then}')
    return paid, task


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
