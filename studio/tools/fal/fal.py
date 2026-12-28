"""Paid generation on fal.ai: the settings, a job's price, its quote and card, the run after the go, and the real charge.

    python tools/fal/fal.py status [--json]
    python tools/fal/fal.py check-catalogue
    python tools/fal/fal.py price <endpoint> [--input FILE]
    python tools/fal/fal.py quote <film> --endpoint <id> --input FILE --for <C01|S3|film> --kind <model|rig|voice|...>
                                  --what "<words>" --stage "<stage>" [--label "<version or take>"]
                                  [--go "<the words that cover it>"] [--at <place>] [--dry-run]
    python tools/fal/fal.py run <film> --quote <QID> --out <film-relative dir> --name <stem> [--timeout SECONDS]
    python tools/fal/fal.py settle <film>

status: whether FAL_KEY is set (never its value), the endpoints that are on with their prices, the defaults, the cap a
film gets, the € rate and whether a covered job asks; one line per warning. Exit 1 when the catalogue has problems.
check-catalogue: every problem of tools/fal/endpoints.json, one line each, or "ok".
price: "$0.30 (€0.28) · fal estimate" (or "· fal unit price", "· price table, checked <date>").
quote: --input is a JSON file, one input object or a list of 1 to 20 (a batch, one request each), the endpoint's own keys;
a film file is {"file": "<path in the film>"}, uploaded at run time; no links. It writes fal/quotes/<QID>.json and its
card GO-FAL-<QID> at the top of "Paid jobs on fal.ai" in review/cards.json. The card asks for a go, unless --go says
what covers the job (the script lock, the owner's standing word, a redo they asked for), the film stays within its fal
budget and HARNESS_FAL_ASK is not "always": then the card is a record and the job runs now. Over the budget it always
waits. A voice or a voice clone is refused here: tools/voices/fal_tts.py quotes them, and keeps the clone rule. --dry-run prints the quote and the card and writes nothing.
run: after the go, uploads, submits, waits and downloads; the spend.md row is written at submission ("about $…") and the
receipt <name>.fal.json beside the file. Run the same command again after a time-out: a job is never sent twice.
settle: replaces each "about $" fal.ai row with what fal billed, once fal has billed it.
Exit 0 ok, 1 refused or failed, 2 no such film, 3 waiting for the go (or closed without one), 4 no key or a refused key,
5 still running at fal, 6 the fal balance is used up. The rules: tools/fal/README.md. Standard library only; the client is tools/fal/fallib.py."""
import argparse, json, os, sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fallib as fal


def _read_input(path):
    if not path:
        return [{}]
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        raise fal.FalError(f'--input {path}: not a readable JSON file ({e})')


def status(as_json):
    s = fal.settings()
    probs = fal.catalogue_problems(fal.catalogue())
    eps = s['endpoints']
    on = [{'id': eid, 'label': eps[eid]['label'], 'kind': eps[eid]['kind'],
           'default': s['defaults'].get(eps[eid]['kind']) == eid,
           'usd': (eps[eid].get('price') or {}).get('usd'), 'unit': (eps[eid].get('price') or {}).get('unit', 'request'),
           'checked': (eps[eid].get('price') or {}).get('checked')}
          for eid in s['on']]
    warnings = s['warnings'] + [f'catalogue: {p}' for p in probs]
    if as_json:
        print(json.dumps({'key_set': s['key_set'], 'endpoints': on, 'defaults': s['defaults'], 'budget_eur': s['budget_eur'],
                          'budget_from': s['budget_from'], 'eur_per_usd': s['eur_per_usd'], 'rate_checked': s['rate_checked'],
                          'ask': s['ask'], 'warnings': warnings}, ensure_ascii=False))
    else:
        print('FAL_KEY: set' if s['key_set'] else 'FAL_KEY: not set (add FAL_KEY=… to .env.local in the harness folder)')
        for e in on:
            price = f'${fal.cents(e["usd"])} a {e["unit"]}, checked {e["checked"]}' if e['usd'] is not None else 'no table price'
            print(f'on: {e["label"]} ({e["id"]}), {e["kind"]}{" (default)" if e["default"] else ""}, {price}')
        print(f'fal budget: €{fal.money(s["budget_eur"])} a film ({s["budget_from"]}), unless the brief says "- fal budget: €N"')
        print(f'€ per $: {s["eur_per_usd"]} ({s["rate_checked"]})')
        print('a covered job: ' + ('waits for the go like any other (HARNESS_FAL_ASK=always)' if s['ask'] == 'always'
                                   else 'runs at once, its card a record (HARNESS_FAL_ASK=uncovered)'))
        for w in warnings:
            print(f'warning: {w}')
    return 1 if probs else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('status', help='the key (set or not), the endpoints that are on, the defaults and the cap')
    p.add_argument('--json', action='store_true')
    sub.add_parser('check-catalogue', help='every problem of tools/fal/endpoints.json')
    p = sub.add_parser('price', help='what a job on an endpoint costs')
    p.add_argument('endpoint')
    p.add_argument('--input', help='a JSON file: the input, or a list of inputs')
    p = sub.add_parser('quote', help='price a job and write its quote and card')
    p.add_argument('film')
    p.add_argument('--endpoint', required=True)
    p.add_argument('--input', required=True, help='a JSON file: the input, or a list of 1 to 20 inputs')
    p.add_argument('--for', dest='for_', required=True, help='what it is for: C01, S3 or film')
    p.add_argument('--kind', required=True, help='what it makes: model, rig, voice')
    p.add_argument('--what', required=True, help='the job in words, "C01 Anna model"')
    p.add_argument('--stage', required=True, help='the stage, "2 Characters"')
    p.add_argument('--label', help='the version or take it pays for, "C01 model v1 source"')
    p.add_argument('--go', help='the words that cover it (the script lock, the owner\'s standing word, their redo)')
    p.add_argument('--at', help='the page of the card (default: sheet; voices for a voice or sound)')
    p.add_argument('--dry-run', action='store_true')
    p = sub.add_parser('run', help='run a quoted job after its go')
    p.add_argument('film')
    p.add_argument('--quote', required=True)
    p.add_argument('--out', required=True, help='the folder for the file, from the film folder')
    p.add_argument('--name', required=True, help='the file\'s stem')
    p.add_argument('--timeout', type=float, default=900)
    p = sub.add_parser('settle', help='replace "about $" rows with what fal billed')
    p.add_argument('film')
    A = ap.parse_args()

    def act():
        if A.command == 'status':
            sys.exit(status(A.json))
        if A.command == 'check-catalogue':
            probs = fal.catalogue_problems(fal.catalogue())
            print('\n'.join(probs) if probs else 'ok')
            sys.exit(1 if probs else 0)
        if A.command == 'price':
            ep = fal.endpoint(A.endpoint)
            items = _read_input(A.input)
            p = fal.price(ep, items if isinstance(items, list) else [items])
            print(f'${fal.cents(p["usd"])} (€{fal.cents(p["eur"])}) · {fal.price_words(p)}')
        elif A.command == 'quote':
            if fal.endpoint(A.endpoint).get('kind') in ('voice', 'voice-clone', fal.CHANGE):
                raise fal.FalError(f'{A.endpoint} makes a voice: voices are quoted with tools/voices/fal_tts.py, which keeps '
                                   'the clone rule (studio-made voices only) and sends no raw recording; nothing written')
            r = fal.quote(A.film, A.endpoint, _read_input(A.input), A.for_, A.kind, A.what, A.stage, A.label, A.go, A.at,
                          A.dry_run)
            if A.dry_run:
                print(fal.scrub(json.dumps(r, indent=1, ensure_ascii=False)))
            else:
                print(fal.quote_line(r))
        elif A.command == 'run':
            for r in fal.run(A.film, A.quote, A.out, A.name, A.timeout):
                print(f'{r["file"]}: {r["service"]}, job {r["job_id"]}, about ${fal.cents(r["cost"]["amount"])}')
        else:
            done, left = fal.settle(A.film)
            print(f'settled {done} row{"" if done == 1 else "s"}; {left} not billed yet')

    fal.exit_on_error(act)


if __name__ == '__main__':
    main()
