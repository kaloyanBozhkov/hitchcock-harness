"""A character's 3D model, generated on fal.ai in the film's style: the quote and card, then the run after the go.

    python tools/blender/generate.py quote <film> --cid C01 (--prompt "<character line>" | --image <film file>)
                                     [--kind character|creature] [--style <id | path>] [--endpoint <id>]
                                     [--go "<the words that cover it>"] [--at <place>]
    python tools/blender/generate.py run <film> --quote <QID> [--timeout SECONDS]

quote: the style is the film's frozen one (blender/style.json); --style may name it, never another (a film keeps its
frozen style); a Blender film whose copy is missing takes only the style its brief names (else: run style.py copy).
A film without one (an experiment) needs --style, and its quote's words name the style
("C01 Baker model · style cute v1"). The endpoint is --endpoint, else the style's modelling.generator when it is on, of
the right kind and for characters (else a warning), else the settings' default for text-to-3D (--prompt) or image-to-3D
(--image); an endpoint the catalogue marks "characters": false (TRELLIS 2) is refused. A prompt is assembled from the
style and the character line, as prompt.py does (--kind creature: a four-legged animal for an own rig, #76, rigged
after by tools/blender/rig_hyper3d.py --template quadruped; with --prompt only; imported with import_model.py --kind
creature, #118); an image is a file inside the film. The style's
poly_budget and avoid words go to the inputs the endpoint's catalogue style_fields name (Tripo face_limit and
negative_prompt, TRELLIS decimation_target, Meshy target_polycount); a budget outside the endpoint's range is clamped to
it, with a warning, and the quote's words name the faces sent ("· 15,000 faces"). The quote is tools/fal/fal.py's
(fallib.quote), for <CID>, kind model, stage "2 Characters", label "<CID> model v<n> source". In a library model's bench it
always waits for the user's press on the model's page, whatever --go says (fallib.is_bench).
run: tools/fal/fal.py's run, into cast/<CID>-<name>/model/source/<CID>-<endpoint>-<n>.glb with its receipt beside it, then
prints the model's `generated` provenance, checked with model.py, ready for model.json.
Exit codes as tools/fal/fal.py's (0 ok, 1 refused or failed, 2 no such film, 3 waiting for the go, 4 no key, 5 still
running at fal, 6 the fal balance is used up). Standard library only. Tested by tools/blender/test_generate.py."""
import argparse, json, os, re, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'fal'))
import fallib as fal, film_video, model, prompt as prompts, style as styles

STAGE = '2 Characters'


def _folder(film, cid):
    """cast/<CID>-<name>: the character's one folder; FalError when the film has none (or several)."""
    if not model.CID.fullmatch(cid or ''):
        raise fal.FalError(f'--cid is a character id such as C01 (got {cid!r})')
    d = model.model_dir(film, cid)
    if not d:
        raise fal.FalError(f'no single cast folder for {cid} (cast/{cid}-<name>/) in the film')
    return os.path.dirname(d)


def _brief_style(film):
    """The style the film's brief names on its Video line (a Blender film), or None (an experiment, a Higgsfield film)."""
    found = film_video.read_film(film)
    route = film_video.video_of(film_video.brief_video(found[1])[0]) if found else {}
    return route.get('style') if route.get('backend') == 'blender' else None


def film_style(film, ref=None):
    """The style a quote uses, and whether --style chose it: the film's frozen one (ref may name it, never another), else
    ref's for a film without one (an experiment). A Blender film whose frozen copy is missing takes only the style its
    brief names. StyleError when ref names another style; NoStyle when there is none."""
    try:
        st = styles.load(None, film)
    except styles.NoStyle as e:
        named = _brief_style(film)
        if named and (not ref or styles.load(ref)['id'] != named):
            raise styles.NoStyle(f'{e} (the brief says style {named}' + (f', not {ref}' if ref else '')
                                 + '; a Blender film quotes in its own style)')
        if not ref:
            raise styles.NoStyle(f'{e}, or give --style <id>')
        return styles.load(ref), True
    if ref:
        other = styles.load(ref)
        if (other['id'], other['version']) != (st['id'], st['version']):
            named = other['id'] if other['id'] != st['id'] else f'{other["id"]} v{other["version"]}'
            raise styles.StyleError(f'the film\'s style is {st["id"]} v{st["version"]}, not {named}; a film keeps its frozen '
                                    'style (leave out --style, or use an experiment film without one)')
    return st, False


def style_inputs(ep, st):
    """The style's limits as the endpoint's inputs (its catalogue style_fields): (values, faces sent or None, warnings).
    poly_budget goes to faces' key, clamped to its min and max; avoid words, when there are any, to avoid's key."""
    sf = ep.get('style_fields') or {}
    values, warnings, faces = {}, [], None
    f = sf.get('faces')
    if f:
        budget = st['modelling']['poly_budget']
        lo, hi = f.get('min', budget), f.get('max', budget)
        faces = min(max(budget, lo), hi)
        if faces != budget:
            side, end = ('below', 'minimum') if budget < lo else ('above', 'maximum')
            warnings.append(f'the style\'s poly budget {budget} is {side} {ep["id"]}\'s {f["key"]} {end} {faces}; {faces} is sent')
        values[f['key']] = faces
    avoid = prompts.avoid(st)
    if sf.get('avoid') and avoid:
        values[sf['avoid']] = avoid
    return values, faces, warnings


NOT_FOR_CHARACTERS = 'its models are not for characters (open meshes in pieces, which rigging breaks); props may use it through tools/fal/fal.py'


def pick_endpoint(st, kind, given, s):
    """The endpoint and the warnings: --endpoint, else the style's generator when on, of this kind and for characters,
    else the default. An endpoint whose catalogue entry says "characters": false is refused when given (FalError)."""
    if given:
        if (s['endpoints'].get(given) or {}).get('characters') is False:
            raise fal.FalError(f'{given}: {NOT_FOR_CHARACTERS}')
        return given, []
    wanted = st['modelling']['generator']
    warnings = []
    if wanted:
        e = s['endpoints'].get(wanted)
        if wanted in s['on'] and e and e.get('kind') == kind and e.get('characters') is not False:
            return wanted, []
        why = ('is not for characters' if e and e.get('characters') is False else
               'is not on' if e and not e.get('blocked') else 'cannot be used') if e else 'is not in the catalogue'
        warnings.append(f'the style\'s generator {wanted} {why}' + ('' if not e or e.get('kind') == kind else f' or is not {kind}')
                        + '; the default is used')
    d = s['defaults'].get(kind)
    if not d:
        raise fal.FalError(f'no {kind} endpoint is on (HARNESS_FAL_ENDPOINTS)')
    return d, warnings


def quote(film, cid, prompt_line=None, image=None, endpoint_id=None, go=None, at=None, style_ref=None, kind_of='character'):
    film = os.path.abspath(os.path.expanduser(film))
    folder = _folder(film, cid)
    name = model.cast_name(folder)
    st, chosen = film_style(film, style_ref)
    s = fal.settings()
    kind = '3d-text' if prompt_line is not None else '3d-image'
    if kind_of != 'character' and image is not None:
        raise fal.FalError(f'--kind {kind_of} sets the prompt\'s words, and an image has none: draw the picture four-legged '
                           'and side on instead')
    eid, warnings = pick_endpoint(st, kind, endpoint_id, s)
    ep = fal.endpoint(eid, s)
    if ep['kind'] != kind:
        raise fal.FalError(f'{eid} is a {ep["kind"]} endpoint; {"--prompt" if kind == "3d-text" else "--image"} needs {kind}')
    if kind == '3d-text':
        if not prompts.clean_description(prompt_line):
            raise fal.FalError('the character line is empty; say who the character is, e.g. "a grumpy baker in an apron"')
        item = {ep['fields']['prompt']: prompts.assemble(st, prompt_line, kind_of)}
    else:
        item = {ep['fields']['image']: {'file': fal.film_file(film, image)}}
    limits, faces, more = style_inputs(ep, st)
    item = {**limits, **item}
    warnings += more
    versions = [int(m.group(1)) for n in os.listdir(os.path.join(folder, 'model')) if (m := model.VERSION_DIR.match(n))] \
        if os.path.isdir(os.path.join(folder, 'model')) else []
    label = f'{cid} model v{max(versions, default=0) + 1} source'
    what = ' · '.join([f'{cid} {name} model'] + ([f'style {st["id"]} v{st["version"]}'] if chosen else [])
                      + ([f'{faces:,} faces'] if faces is not None else []))
    q = fal.quote(film, eid, [item], cid, 'model', what, STAGE, label, go, at)
    return q, warnings


def run(film, qid, timeout=900):
    """The run, and the generated provenance block (model.provenance_from_receipt's, checked with model.py)."""
    film = os.path.abspath(os.path.expanduser(film))
    q = fal.load_quote(film, qid)
    folder = _folder(film, q['for'])
    n = q['id'].rsplit('-', 1)[1]
    stem = f'{q["for"]}-{re.sub(r"[^a-z0-9]+", "-", q["endpoint"].split("/", 1)[1]).strip("-")}-{n}'
    out = os.path.relpath(os.path.join(folder, 'model', 'source'), film)
    receipt = fal.run(film, qid, out, stem, timeout)[0]
    block = model.provenance_from_receipt(os.path.join(film, out, stem + '.fal.json'))
    record = {'id': q['for'], 'name': 'Model', 'version': 1, 'made': '2026-01-01', 'height': 1.7,
              'style': {'id': 'blocky', 'version': 1}, 'provenance': block}
    probs = model.problems(record)
    if probs:
        raise fal.FalError('a bug: the generated block fails model.py\'s check: ' + '; '.join(probs))
    return receipt, block


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('quote', help='quote a character\'s model and write its card')
    p.add_argument('film')
    p.add_argument('--cid', required=True)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument('--prompt', help='the character line (text-to-3D)')
    src.add_argument('--image', help='a picture in the film, from the film folder (image-to-3D)')
    p.add_argument('--kind', choices=('character', 'creature'), default='character',
                   help='the prompt\'s words: a person (default) or a four-legged animal, for an own rig (#76; --prompt only)')
    p.add_argument('--style', help='the style: the film\'s frozen one, or any for a film without one (an experiment)')
    p.add_argument('--endpoint')
    p.add_argument('--go', help='the words that cover it (the script lock\'s first model, the owner\'s standing word)')
    p.add_argument('--at')
    p = sub.add_parser('run', help='run the quoted model after its go')
    p.add_argument('film')
    p.add_argument('--quote', required=True)
    p.add_argument('--timeout', type=float, default=900)
    A = ap.parse_args()

    def act():
        if A.command == 'quote':
            q, warnings = quote(A.film, A.cid, A.prompt, A.image, A.endpoint, A.go, A.at, A.style, A.kind)
            for w in warnings:
                print(f'warning: {w}', file=sys.stderr)
            print(fal.quote_line(q))
        else:
            receipt, block = run(A.film, A.quote, A.timeout)
            print(f'{receipt["file"]}: {receipt["service"]}, job {receipt["job_id"]}')
            print(json.dumps({'generated': block}, indent=1, ensure_ascii=False))

    fal.exit_on_error(act, ((styles.NoStyle, 2), (styles.StyleError, 1)))


if __name__ == '__main__':
    main()
