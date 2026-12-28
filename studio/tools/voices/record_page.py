"""The record page's list: a film's lines, scene by scene, for a person who speaks them on their phone (the app's page
/record/<film>, src/components/record/).
    FILM=<film> .venv/bin/python tools/voices/record_page.py make [--own C01 …] [--goes-on alma|director]
Writes <film>/voices/record/sheet.json from script.md and voices/spec.py, and prints the page's link. The app only ever reads
that file: it never runs spec.py. Run it again whenever a line or a scene changed. Any python3 will do (standard library only).
    --own C01 …         who the person speaks, one or more; kept by the next run that does not say it. A character marked as
                        own already (pick.py --own) is theirs anyway
    --goes-on WHO       who goes on with the film once the lines are in: alma (from the start), or the director, for a film
                        made from the chat. Kept by the next run that does not say it
Each line of spec.py is put in its scene by its words and its speaker, in the script's order. When the two files do not hold
the same lines, each one that differs is named, nothing is written, and the exit code is 1. Refused (exit 1): a film that is
not made in Blender, and an episode of a series.
The link starts with HARNESS_PHONE_URL from the app's .env.local, else with the address `npm run dev:remote` keeps in
harness/phone-url while it runs, else with $HARNESS_URL, the running app's own (set in Alma's shell). With none, only the page's path is printed: no address is guessed.

    lines_of(spec) -> [{id, character, feeling, words, read}]   words: what is said. read: the same with its (beat)s, and
                      [directions] where the feeling changes on the way
    match(ours, script) -> {our place: the script's}            the longest run of the same lines in the same order
    sheet(F, own, goes_on) -> the list
Tested by tools/voices/test_record_page.py."""
import argparse, hashlib, json, os, re, sys, time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'lib')]
import film, person, scene_id, script_md

WHO = ('alma', 'director')
VERSION = 1


class Differs(Exception):
    """The list cannot be made, in words."""


def path_of(F): return os.path.join(F, 'voices', 'record', 'sheet.json')


def base(cid):
    """The person behind a look: C01b speaks as C01."""
    return cid and re.sub(r'[a-z]$', '', cid)


def lines_of(spec):
    out = []
    for lid, cid, tags, parts in spec.LINES:
        P = film.parts_of(tags, parts, 0)
        read = ' (beat) '.join((f'[{t}] ' if t and t != tags else '') + re.sub(r'\s+', ' ', text).strip() for text, t, _ in P)
        out.append(dict(id=lid, character=cid, feeling=tags or '', words=' '.join(film.clean(p[0]) for p in P), read=read))
    bad = [l['id'] for i, l in enumerate(out) if not re.fullmatch(r'V\d+[A-Za-z]?', l['id'], re.A) or l['id'] in {m['id'] for m in out[:i]}]
    if bad: raise Differs(f'voices/spec.py: {", ".join(bad)}: each line needs an id of its own, as V01')
    bad = sorted({l['character'] for l in out if not re.fullmatch(r'C\d+[a-z]?', l['character'], re.A)})
    if bad: raise Differs(f'voices/spec.py: {", ".join(bad)}: a character\'s id is as C01')
    bad = [l['id'] for l in out if not l['read'].strip()]
    if bad: raise Differs(f'voices/spec.py: {", ".join(bad)}: a line with nothing in it')
    return out


def check_scenes(scenes):
    """The ids the app's page takes, each once (src/server/record/sheet.ts has the same rule)."""
    ids = [s['gen'] for s in scenes]
    bad = [g for g in ids if not (scene_id.is_scene_id(g) or re.fullmatch(scene_id.FIX_NAME, g))]
    if bad: raise Differs(f'script.md: {", ".join(bad)}: a scene\'s id is as S1, S2b or S2.1')
    twice = sorted({g for g in ids if ids.count(g) > 1})
    if twice: raise Differs(f'script.md has the heading of {" and of ".join(twice)} more than once: each scene needs an id of its own')


def speaker(name, names):
    """Whose row it is, as base() has them; None for a name the ID table does not have, or that two people share."""
    cid = person.find(name, names)
    return base(cid) if cid and len({base(c) for c, n in names.items() if person.same(n, names[cid])}) == 1 else None


def match(ours, script):
    """Both are [(who or None, words)]. A speaker the script's ID table does not know (None) is taken by the words alone."""
    same = lambda a, b: a[1] == b[1] and (b[0] is None or a[0] == b[0])
    best = [[0] * (len(script) + 1) for _ in range(len(ours) + 1)]
    for i in reversed(range(len(ours))):
        for j in reversed(range(len(script))):
            best[i][j] = best[i + 1][j + 1] + 1 if same(ours[i], script[j]) else max(best[i + 1][j], best[i][j + 1])
    out, i, j = {}, 0, 0
    while i < len(ours) and j < len(script):
        if same(ours[i], script[j]): out[i] = j; i += 1; j += 1
        elif best[i + 1][j] >= best[i][j + 1]: i += 1
        else: j += 1
    return out


def seen_in(action, names):
    """[CID] of the characters whose names stand in what the frame shows, the longest name first ("Jim" is not Jim-Jam)."""
    text, out = person.spelt(' '.join(action)), []
    for cid, name in sorted(names.items(), key=lambda x: -len(x[1])):
        text, n = re.subn(rf'(?<!\w){re.escape(person.spelt(name))}(?!\w)', ' ', text)
        if n: out.append(cid)
    return out


def happens(action):
    """What happens in a scene, short: its first two sentences, or one when they are long."""
    S = re.split(r'(?<=[.!?…])\s+', ' '.join(action[:2]))
    two = ' '.join(S[:2])
    return two if len(two) <= 180 else S[0]


def read_json(p):
    try:
        with open(p, encoding='utf-8') as fh: d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def sha(F, rel):
    with open(os.path.join(F, rel), 'rb') as fh: return 'sha256:' + hashlib.sha256(fh.read()).hexdigest()


def sheet(F, own=None, goes_on=None):
    script = os.path.join(F, 'script.md')
    if not os.path.isfile(script): raise Differs('the film has no script.md yet')
    sums = {rel: sha(F, rel) for rel in ('script.md', 'voices/spec.py') if os.path.isfile(os.path.join(F, rel))}     # of what is read below
    spec = film.load_spec(F); eq = getattr(spec, 'EQUIV', {}); ours = lines_of(spec)
    with open(script, encoding='utf-8') as fh: names = {c: n for c, n in script_md.names_in(fh.read().splitlines()).items() if re.fullmatch(r'C\d+[a-z]?', c, re.A)}
    said, scenes = script_md.lines(script), script_md.scenes(script)
    check_scenes(scenes)
    fold = lambda t: film.canon(re.sub(r'\((?:a )?beat\)', ' ', t, flags=re.I), eq)
    at = match([(base(l['character']), fold(l['words'])) for l in ours], [(speaker(r['name'], names), fold(r['line'])) for r in said])
    cast = read_json(os.path.join(F, 'voices', 'cast.json'))
    name = lambda cid: (names.get(cid) or names.get(base(cid)) or (getattr(spec, 'SPEC', {}).get(cid) or {}).get('name')
                        or (cast.get(cid) or {}).get('name') or cid)
    wrong = [f'  {l["id"]}  {name(l["character"])}: "{l["words"]}"  is in voices/spec.py, and not in script.md at its place' for i, l in enumerate(ours) if i not in at]
    wrong += [f'  {r["gen"]} line {r["n"]}  {r["who"]}: "{r["line"]}"  is in script.md, and not in voices/spec.py at its place' for j, r in enumerate(said) if j not in at.values()]
    if wrong:
        raise Differs('\n'.join([*wrong, 'script.md and voices/spec.py have to hold the same lines, word for word and in the same order. Mend the one that is wrong, then run this again.']))
    if not ours: raise Differs('voices/spec.py has no lines')
    before = read_json(path_of(F))
    speak = list(dict.fromkeys(l['character'] for l in ours))
    unknown = [c for c in own or () if base(c) not in map(base, speak)]
    if unknown: raise Differs(f'nobody speaks as {", ".join(unknown)}: the lines are of {", ".join(f"{c} {name(c)}" for c in speak)}')
    kept = before.get('own') if isinstance(before.get('own'), list) else []
    theirs = {base(c) for c in (kept if own is None else own)} | {base(c) for c, row in cast.items() if film.own(row)}
    mine = [c for c in speak if base(c) in theirs]                    # every look of a person has their voice
    out = []
    for s in scenes:
        L = [l for i, l in enumerate(ours) if said[at[i]]['gen'] == s['gen']]
        who = list(dict.fromkeys([l['character'] for l in L]))
        who += [c for c in seen_in(s['action'], names) if base(c) not in map(base, who)]
        out.append(dict(id=s['gen'], title=s['title'] or s['placed'], place=s['place'], happens=happens(s['action']), people=who, lines=L))
    people = list(dict.fromkeys(speak + [c for s in out for c in s['people']]))
    return dict(version=VERSION, made=time.strftime('%Y-%m-%dT%H:%M:%S%z'), goes_on=goes_on or (before.get('goes_on') if before.get('goes_on') in WHO else WHO[0]),
                own=mine, sums=sums, equiv=eq, characters=[dict(id=c, name=name(c), **(dict(language=film.language_of(spec, c)) if c in speak else {})) for c in people], scenes=out)


def phone_address():
    """Where a phone finds the app: HARNESS_PHONE_URL, else what scripts/dev-remote.mjs keeps in the app's harness folder while
    it runs, if that is an https address and nothing else. None without either."""
    if film.FAL_DIR not in sys.path: sys.path.insert(0, film.FAL_DIR)
    import fallib                                  # its setting(): the app's .env.local, read as the app reads it
    harness = os.environ.get('HARNESS_DIR') or fallib.setting('HARNESS_DIR') or 'harness'   # the app's own environment first, as in the app
    try:
        with open(os.path.join(os.path.dirname(fallib._env_file()), harness, 'phone-url'), encoding='utf-8') as fh: kept = fh.read(300).strip()
    except (OSError, ValueError):
        kept = ''
    return fallib.setting('HARNESS_PHONE_URL') or (kept if re.fullmatch(r'https://[A-Za-z0-9.-]+(:[0-9]+)?/?', kept) else None)


def link(F):
    """The page's address, or its path alone when nobody says where the app is; and whether a phone can open it."""
    phone = phone_address()
    return (phone or os.environ.get('HARNESS_URL') or '').rstrip('/') + '/record/' + os.path.basename(F), bool(phone)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--film', help='the film folder (else $FILM)')
    sub = ap.add_subparsers(dest='do', required=True)
    mk = sub.add_parser('make', help='write the list and print the link')
    mk.add_argument('--film', default=argparse.SUPPRESS)
    mk.add_argument('--own', nargs='*', metavar='CID')
    mk.add_argument('--goes-on', choices=WHO)
    A = ap.parse_args()
    F = film.film_root(['--film', A.film] if A.film else [])
    if os.path.basename(os.path.dirname(F)) != 'films' or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,80}', os.path.basename(F)):
        sys.exit(f'the record page is for a film with a folder of its own under assets/films/, not an episode of a series: {F}')
    if not film.on_blender(F):
        sys.exit('the record page is for a Blender film ("- Video: Blender" in the brief): on Higgsfield the video model speaks the lines itself')
    try:
        S = sheet(F, A.own, A.goes_on)
    except Differs as e:
        sys.exit(f'{e}\nNothing was written.')
    p = path_of(F); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8') as fh: json.dump(S, fh, indent=1, ensure_ascii=False)
    os.replace(p + '.tmp', p)                       # whole or not at all: the page may be reading it
    name = {c['id']: c['name'] for c in S['characters']}; n = sum(l['character'] in S['own'] for s in S['scenes'] for l in s['lines'])
    print(f'voices/record/sheet.json: {sum(len(s["lines"]) for s in S["scenes"])} lines in {len(S["scenes"])} scenes; '
          + (f'{n} for the person to speak, as {" and ".join(name[c] for c in S["own"])}' if S['own'] else 'nobody is spoken by a person yet (--own C01)')
          + f'; then {S["goes_on"]} goes on')
    url, phone = link(F)
    print(url)
    if not phone:
        print(('This opens on this computer only.' if '://' in url else "This goes after the app's own address, as the browser shows it.")
              + ' For a link that opens on a phone, start the app with "npm run dev:remote" (the app\'s README, Your phone).')


if __name__ == '__main__':
    main()
