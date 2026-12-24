"""An own rig's paid rig (#76, story 76e): an animal's or a creature's generated mesh rigged by Hyper3D on fal.ai, with its
stock clips; the clip list, the quote and card, then the run after the go.

    python tools/blender/rig_hyper3d.py clips [--category canine|bird|...] [--json]
    python tools/blender/rig_hyper3d.py quote <film> --cid C02 [--version N] --template quadruped|bird|dragon|kaiju|auto
                                         --clip idle=<clip id> [--clip walk=<clip id> ...] [--go "<the words that cover it>"]
    python tools/blender/rig_hyper3d.py run <film> --quote <QID> [--timeout SECONDS]

In this order (tools/blender/README.md, Import, Hyper3D):
  1. the mesh: generate.py quote --kind creature and run, then import_model.py --kind creature (#118: stood on its
     feet and faced to -Y; rig null, checks.proportions n/a, which this path does not need);
  2. rig_in.py (on the Mac) writes that version's mesh as v<N>/hyper3d/<CID>-v<N>-rig-in.glb, glTF facing +Z, as Hyper3D
     asks (+Y up, +Z forward, +X the character's left);
  3. clips: Hyper3D's stock clips from hyper3d/rigging/animations (free at fal, so no card and no spend row; it needs the
     key), one line each: its id, name, category, loop and seconds; --category canine (or human, bird, fish, heavyhooved,
     leanhooved, lizard, rodentia, seaturtle) for one kind of animal;
  4. quote: hyper3d/rigging (the catalogue's defaults: a GLB, shell skinning, looping clips in place) with that file,
     --template as its bone_template and the --clip ids as its animation_presets (idle needed: every character can
     stand; at most 10, each id once), for <CID>, kind rig, stage "2 Characters", label "<CID> rig v<N> hyper3d". The
     verbs are kept on the quote ("clips"). The card asks for the go unless --go names what covers it (this tool never
     writes one); over the cap it always asks; the film's open quotes (fallib.open_eur) count against the cap. Refused,
     one line each: a version rigged already, no rig-in file (rig_in.py first), a Hyper3D rig of v<N> already in
     model/source/ (nothing to pay for: import it), a quote of v<N> that is still open, no idle clip, more than 10 clips,
     a verb or an id twice;
  5. run: tools/fal/fal.py's run (the job id written before polling, a re-run polls and never sends again) into
     cast/<CID>-<name>/model/source/<CID>-hyper3d-rig-v<N>.glb (model_mesh: the rig with every clip) with its receipt
     beside it (each clip's action name in its "result", animations.*.action_id) and its spend.md row. A failed job
     leaves no file, so no version. It prints the import that makes the own rig: import_model.py --own, with --clip
     <verb>=<action> for each verb when every clip id came back as an action's name (Hyper3D's actions are named by
     their ids, in its own order: #96's run gave them sorted), at v<N>'s height; else with no --clip, and a line asking
     to name them from the import's clips.png with model.py clips (the order they came back in says nothing). That import keeps v<N>'s provenance (the receipt names its
     rig-in file) and takes rig.paid from the receipt; clip_check.py is its gate.
Exit codes as tools/fal/fal.py's (0 ok, 1 refused or failed, 2 no such film, 3 waiting for the go, 4 no key, 5 still
running at fal, 6 the fal balance is used up).
Standard library only. Tested by tools/blender/test_rig_hyper3d.py, against tools/fal/standin.py, never the real fal."""
import argparse, json, os, re, sys, time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'fal'))
import fallib as fal, model
from generate import STAGE, _folder
from rig_meshy import version

ENDPOINT = 'hyper3d/rigging'
CLIPS = 'hyper3d/rigging/animations'                # the stock clips' list: free at fal (the catalogue's kind list)
TEMPLATES = ('quadruped', 'bird', 'dragon', 'kaiju', 'auto')   # bone_template (human is path D's, custom not yet)
CATEGORIES = ('human', 'canine', 'bird', 'fish', 'heavyhooved', 'leanhooved', 'lizard', 'rodentia', 'seaturtle')
MAX_CLIPS = 10                                      # animation_presets' most
ACTIONS = 'animations.*.action_id'                  # the receipt's result key (the catalogue's keep)
LABEL = re.compile(r'^(?P<cid>\S+) rig v(?P<n>\d+) hyper3d$')
LIST_TIMEOUT = 120


# ---------------------------------------------------------------- the files of a version
def rig_in(cid, n):
    """The file Hyper3D rigs, from the version's folder (rig_in.py writes it)"""
    return os.path.join('hyper3d', f'{cid}-v{n}-rig-in.glb')


def unsure(folder):
    """What the version's import was not sure of (check/import.json's up and turn, sure false: a --kind creature import,
    #118): ["up: <why>", "turn: <why>"], [] when it was sure or did not say. rig_in.py prints it before the paid quote"""
    try:
        with open(os.path.join(folder, model.IMPORT), encoding='utf-8') as fh:
            facts = json.load(fh)
    except (OSError, ValueError):
        return []
    return [f'{k}: {facts[k]["evidence"]["by"]}' for k in ('up', 'turn') if (facts.get(k) or {}).get('sure') is False]


def rigged_name(cid, n):
    """The rigged file's stem in model/source/"""
    return f'{cid}-hyper3d-rig-v{n}'


def blender(script, film, cid, *more):
    """A Blender script's command line for a character (what to run on the Mac)"""
    return ' '.join(['.venv/bin/python tools/previz/blender_run.py', f'tools/blender/{script}', '--', '--film', film,
                     '--cid', cid, *more])


def import_cmd(film, cid, file, height, sent, actions):
    """import_model.py --own's command line for the rigged file, and whether its clip table is given: --clip
    verb=action for each verb of sent ({verb: clip id}) when every id came back as an action's name (Hyper3D names
    each action by its clip id, in its own order, so the order says nothing); else no --clip at all"""
    named = bool(sent) and all(i in actions for i in sent.values())
    clips = [f'--clip {v}={a}' for v, a in sent.items()] if named else []
    return blender('import_model.py', film, cid, '--source', file, '--height', f'{height:g}', '--own', *clips)


# ---------------------------------------------------------------- the stock clips
def stock_clips(category=None, timeout=LIST_TIMEOUT):
    """Hyper3D's stock clips (hyper3d/rigging/animations, free: no quote, no row), [{animation_id, category,
    display_name, content_description, frames, duration_seconds, loop}]; NoKey, FalError"""
    k = fal.key()
    if not k:
        raise fal.NoKey(fal.NO_KEY)
    ep = fal.endpoint(CLIPS)
    job = fal.submit(CLIPS, {ep['fields']['category']: category} if category else {}, k)
    got = fal.wait(job, k, time.time() + timeout)
    if 'error_type' in got:
        raise fal.FalError(f'fal could not list Hyper3D\'s clips ({got["error_type"]}): {got["error"] or "no words"}')
    clips = fal.dig(got['output'] or {}, ep['output'])
    if not isinstance(clips, list):
        raise fal.FalError('fal\'s answer has no list of clips (animations)')
    return clips


def clip_words(c):
    """One stock clip as clips prints it: "<id>  <name> · <category> · <loop> · <s> s · <what it shows>" """
    loop = (c.get('loop') or {}).get('kind') or 'none'
    loop = {'none': 'one-shot', 'in_place': 'loop in place', 'travel': 'loop that travels'}.get(loop, loop)
    s = c.get('duration_seconds')
    return ' · '.join(x for x in (f'{c.get("animation_id")}  {c.get("display_name") or ""}'.rstrip(), c.get('category'), loop,
                                  f'{s:g} s' if isinstance(s, (int, float)) else None,
                                  fal.scrub(c.get('content_description') or '')) if x)


# ---------------------------------------------------------------- quote and run
def presets(given):
    """--clip's ["verb=<clip id>", ...] as {verb: id}: idle needed, at most MAX_CLIPS, each verb and id once"""
    out = {}
    for g in given or []:
        verb, eq, cid = g.partition('=')
        if not (model.VERB.match(verb) and eq and cid.strip()):
            raise fal.FalError(f'--clip {g}: <verb>=<clip id> is wanted (a verb in lower case, digits and _; '
                               'rig_hyper3d.py clips lists the ids)')
        if verb in out:
            raise fal.FalError(f'--clip {verb}: given twice')
        out[verb] = cid.strip()
    if 'idle' not in out:
        raise fal.FalError('no idle clip: give --clip idle=<clip id> (every character can stand; rig_hyper3d.py clips '
                           'lists the ids)')
    if len(out) > MAX_CLIPS:
        raise fal.FalError(f'{len(out)} clips: Hyper3D takes {MAX_CLIPS} at most')
    twice = sorted({i for i in out.values() if list(out.values()).count(i) > 1})
    if twice:
        raise fal.FalError(f'--clip: {", ".join(twice)} for more than one verb (one clip plays one verb)')
    return out


def of(q):
    """(cid, n) of a Hyper3D rig's quote; None for any other quote"""
    m = LABEL.match(q.get('label') or '') if q.get('endpoint') == ENDPOINT else None
    return (m['cid'], int(m['n'])) if m else None


def quote(film, cid, n, template, clips, go=None):
    """The quote (the docstring's step 4): the fal quote with its "clips", its card and the refusals"""
    film = os.path.abspath(os.path.expanduser(film))
    shown = os.path.relpath(film)
    n, folder, rec = version(film, cid, n)
    if rec.get('rig') is not None:
        raise fal.FalError(f'v{n} is rigged already ({rec["rig"].get("kind")}): Hyper3D rigs an import\'s unrigged mesh '
                           '(import the generated file again for a new version)')
    src = os.path.join(os.path.dirname(folder), 'source', rigged_name(cid, n) + '.glb')
    if os.path.exists(src):
        raise fal.FalError(f'v{n} has its Hyper3D rig already ({os.path.relpath(src, film)}): nothing to pay for; import '
                           'it: ' + blender('import_model.py', shown, cid, '--source', os.path.basename(src), '--own'))
    glb = os.path.join(folder, rig_in(cid, n))
    if not os.path.isfile(glb):
        raise fal.FalError(f'no {os.path.relpath(glb, film)}: export it first (on the Mac): '
                           + blender('rig_in.py', shown, cid, '--version', str(n)))
    if template not in TEMPLATES:
        raise fal.FalError(f'--template {template}: one of {", ".join(TEMPLATES)}')
    put = presets(clips)
    same = [q['id'] for q, _ in fal.open_quotes(film) if of(q) == (cid, n)]
    if same:
        raise fal.FalError(f'v{n}\'s Hyper3D rig is quoted already ({same[0]}): run it after its go: '
                           f'tools/blender/rig_hyper3d.py run {shown} --quote {same[0]}')
    ep = fal.endpoint(ENDPOINT)
    item = {ep['fields']['model']: {'file': os.path.relpath(glb, film)}, 'bone_template': template,
            'animation_presets': list(put.values())}
    what = f'{cid} {model.cast_name(_folder(film, cid))} rig v{n} · Hyper3D {template}, clips {", ".join(put)}'
    turntable = os.path.relpath(os.path.join(folder, 'turntable.png'), film)
    note = (f'Before the go, check {turntable}: Hyper3D does not turn the model, so it must stand up and face -Y (the '
            'front view shows its face).')
    q = dict(fal.quote(film, ENDPOINT, [item], cid, 'rig', what, STAGE, f'{cid} rig v{n} hyper3d', go, note=note,
                       pending_eur=fal.open_eur(film), pending_from='open'), clips=put)
    fal.save_quote(film, q)
    return q


def run(film, qid, timeout=900):
    """The run (the docstring's step 5): the receipt and import_model.py --own's command line for its file"""
    film = os.path.abspath(os.path.expanduser(film))
    q = fal.load_quote(film, qid)
    m = LABEL.match(q.get('label') or '')
    if q.get('endpoint') != ENDPOINT or not m or m['cid'] != q.get('for'):
        raise fal.FalError(f'{qid} is not a Hyper3D rig\'s quote (tools/blender/rig_hyper3d.py quote makes them; run '
                           'others with tools/fal/fal.py run)')
    cid, n = m['cid'], int(m['n'])
    rec = version(film, cid, n)[2]
    out = os.path.relpath(os.path.join(_folder(film, cid), 'model', 'source'), film)
    receipt = fal.run(film, qid, out, rigged_name(cid, n), timeout)[0]
    actions = (receipt.get('result') or {}).get(ACTIONS) or []
    return receipt, import_cmd(os.path.relpath(film), cid, receipt['file'], float(rec['height']), q.get('clips') or {},
                               actions)


# ---------------------------------------------------------------- the command line
def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('clips', help='list Hyper3D\'s stock clips (free)')
    p.add_argument('--category', choices=CATEGORIES)
    p.add_argument('--json', action='store_true', help='fal\'s list as JSON')
    p = sub.add_parser('quote', help='quote a version\'s Hyper3D rig and write its card')
    p.add_argument('film')
    p.add_argument('--cid', required=True)
    p.add_argument('--version', type=int, help='the version (the newest by default)')
    p.add_argument('--template', required=True, choices=TEMPLATES, help='the skeleton (bone_template)')
    p.add_argument('--clip', action='append', metavar='VERB=ID', help='a stock clip for a verb (idle=<id>), up to 10')
    p.add_argument('--go', help='the words that cover it (the owner\'s)')
    p = sub.add_parser('run', help='run the quoted rig after its go')
    p.add_argument('film')
    p.add_argument('--quote', required=True)
    p.add_argument('--timeout', type=float, default=900)
    A = ap.parse_args()

    def act():
        if A.command == 'clips':
            clips = stock_clips(A.category)
            print(fal.scrub(json.dumps(clips, indent=1, ensure_ascii=False)) if A.json else
                  '\n'.join(map(clip_words, clips)) or 'no clips')
        elif A.command == 'quote':
            print(fal.quote_line(quote(A.film, A.cid, A.version, A.template, A.clip, A.go)))
        else:
            receipt, cmd = run(A.film, A.quote, A.timeout)
            actions = (receipt.get('result') or {}).get(ACTIONS) or []
            print(f'{receipt["file"]}: {receipt["service"]}, job {receipt["job_id"]}'
                  + (f', clips {", ".join(map(str, actions))}' if actions else ', no clips'))
            print(f'next (on the Mac): {cmd}')
            if ' --clip ' not in cmd:
                print('the clips did not come back under their ids, so the order says nothing: name each one on the import '
                      '(--clip <verb>=<action>, the actions above), then check them on its clips.png and fix the table '
                      'with tools/blender/model.py clips')

    fal.exit_on_error(act, ((model.ModelError, 1),))


if __name__ == '__main__':
    main()
