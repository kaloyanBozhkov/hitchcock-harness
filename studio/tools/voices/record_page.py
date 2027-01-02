"""The record page's two jobs in the studio (the app's page /record/<film>, src/components/record/): the list of a film's
lines, scene by scene, for a person who speaks them on their phone; and filing what they sent.
    FILM=<film> .venv/bin/python tools/voices/record_page.py make [--own C01 …] [--goes-on alma|director] [--talk <slug>]
Writes <film>/voices/record/sheet.json from script.md and voices/spec.py, and prints the page's link. The app only ever reads
that file: it never runs spec.py. Run it again whenever a line or a scene changed. Any python3 will do (standard library only).
    --own C01 …         who the person speaks, one or more; kept by the next run that does not say it. A character marked as
                        own already (pick.py --own) is theirs anyway
    --goes-on WHO       who goes on with the film once the lines are in: alma (from the start), or the director, for a film
                        made from the chat. Kept by the next run that does not say it
    --talk SLUG         the film is made from this talk (talk.py): the person's lines that are in it word for word are looked up there, and
                        the page has them as recorded already (talk_lines.py). The run says which. Kept by the next run that does not say it
A film in a universe starts with its voices (tools/blender/universe.py voice): each character of it who has one there is the person's to speak, when
--own doesn't say who, and gets that voice and its edit in voices/polish.json, as if chosen on the page. Not one who has a choice in this film already
(an AI voice picked for it, or lines built with one, too), nor one with a recording here: what is recorded never changes its voice by itself. The run says
who got which, and who none.
Each line of spec.py is put in its scene by its words and its speaker, in the script's order. When the two files do not hold
the same lines, each one that differs is named, nothing is written, and the exit code is 1. Refused (exit 1): a film that is
not made in Blender, and an episode of a series.
The link starts with HARNESS_PHONE_URL from the app's .env.local, else with the address `npm run dev:remote` keeps in
harness/phone-url while it runs, else with $HARNESS_URL, the running app's own (set in Alma's shell). With none, only the page's path is printed: no address is guessed.

    FILM=<film> .venv/bin/python tools/voices/record_page.py check --take audio/own/V05-page-2.m4a --line V05
The app runs it on each recording as it comes up: does it say the line? Whisper hears it once (the words are kept beside it, for
filing), and the line is looked for as own_voice.py looks for it, among the list's lines and never with spec.py. It writes
nothing else, and prints one line of JSON: line, state "right", "words" (said otherwise: heard, and fold, the same as they are
compared; "another": true when it cannot be this line heard wrong: it says another one, or hardly a word fits) or
"nothing" (nobody speaks in it). Exit 0; anything else: it could not listen.

    FILM=<film> .venv/bin/python tools/voices/record_page.py file --submission N
The app runs it when the person has pressed Send; nobody else needs to. It hands each recording of
voices/record/submitted-<N>.json to own_voice.py, one line at a time, and writes voices/record/filed-<N>.json: after each line,
and with "finished" at the end. One run at a time in a film (a lock the system lets go of when the run ends), LINE_SECONDS a
line at most, from when no other run writes the film's lines. own_voice.py runs the film's own spec.py: only while script.md and spec.py are byte for byte those the list was
made from. A submission is filed once: what was not filed is sent again, as the next one. Exit 0: every line is in the
film; 1: one is not; 2: it cannot be filed; 3: another run was filing for longer than a line takes.
    filed-<N>.json   submission, goes_on, ai (characters the person wants an AI voice for), pid, started, finished, lines, and
                     missing: the ids of the lines a person speaks that are not in the film yet, and sounds: those of theirs that
                     are only a sound ("[laughs]"), which the page cannot record: still to be made some other way
    a line that is in   line, character, state "in", recording (as it came), file (the line's sound), seconds, speech_start and
                     speech_end (s in that file), transcript
    one that is not  state "words" (said otherwise: script, heard, fold), "nothing" (no speech in it) or "failed" (why: the tool's words)
    one whose words are to stand   state "mine": the person said it in words of their own and wants to keep them, for this line only.
                     script (the words of now), heard (theirs, as Whisper wrote them) and at, the line of each file where they
                     are to go: {"script.md": 31, "voices/spec.py": 12}. Whoever goes on with the film puts them into both
                     (script.md as a new version), and runs make: the page then sends the same recording again, or
                     own_voice.py <recording> --lines V05 files it
A line the person says was only heard wrong ("answer": "script") goes through own_voice.py --said.

    lines_of(spec) -> [{id, character, feeling, words, read, fold}]   words: what is said. read: the same with its (beat)s, and
                      [directions] where the feeling changes on the way. fold: the words as they are compared (film.canon).
                      In the list each has `at` too, where it stands in the two files, as a kept line's below, and `gap`: s from
                      the last word of the line before to its first (GAP, GAP_BEFORE)
                      `talk`, in a line that is in the talk: {recording, part (its number for people), first, last (its words' places
                      among the part's in transcript.json), start, end, and why it is to be recorded all the same (talk.py span()), or
                      "unmeasured" when that shows only when it is cut}
    in_the_talk(slug, lines, eq) -> {line id: that}
                      In the list a character of the film's universe has `member`: who it is there (universe.py who_is_who())
    match(ours, script) -> {our place: the script's}            the longest run of the same lines in the same order
    sheet(F, own, goes_on, talk) -> (the list, give(list) -> [line]: gives it the universe's voices, and says so)
Tested by tools/voices/test_record_page.py."""
import argparse, ast, fcntl, hashlib, json, os, re, signal, subprocess, sys, time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'lib')]
import film, person, scene_id, script_md, voice_choice

WHO = ('alma', 'director')
SOURCES = ('script.md', 'voices/spec.py')
VERSION = 1
CHECK_SECONDS = int(os.environ.get('HARNESS_RECORD_CHECK_SECONDS') or 200)    # the app stops a check at 180 s; this is for when the app is gone
LINE_SECONDS = 300               # one line: Whisper on a busy Mac, and its first run
VOICE_SECONDS = 1800             # more, for a line that the voice box says in another voice, twice if need be (voice_box.py); and the longest
                                 # wait for another run that is writing the film's lines, which counts for no line


CUT = re.compile(r'audio/own/V\d+[A-Za-z]?-talk-\d+\.wav')          # a line that was cut out of the owner's talk (talk_lines.py)


class Differs(Exception):
    """The list cannot be made, in words."""


def path_of(F): return os.path.join(F, 'voices', 'record', 'sheet.json')


def folded(text, eq): return film.canon(re.sub(r'\((?:a )?beat\)', ' ', text, flags=re.I), eq)


def base(cid):
    """The person behind a look: C01b speaks as C01."""
    return cid and re.sub(r'[a-z]$', '', cid)


def lines_of(spec):
    out, eq = [], getattr(spec, 'EQUIV', {})
    for lid, cid, tags, parts in spec.LINES:
        P = film.parts_of(tags, parts, 0)
        read = ' (beat) '.join((f'[{t}] ' if t and t != tags else '') + re.sub(r'\s+', ' ', text).strip() for text, t, _ in P)
        words = ' '.join(film.clean(p[0]) for p in P)
        out.append(dict(id=lid, character=cid, feeling=tags or '', words=words, read=read, fold=' '.join(folded(words, eq))))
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
    return base(cid) if cid and len({base(c) for c, n in names.items() if person.spelt(n) == person.spelt(names[cid])}) == 1 else None


def rows_of(F):
    """{line id: where its row stands in voices/spec.py, from 1}, read without running it; a table that is put together by the
    file's own code has none."""
    with open(os.path.join(F, 'voices', 'spec.py'), encoding='utf-8') as fh: tree = ast.parse(fh.read())
    return {n.elts[0].value: n.lineno for a in tree.body if isinstance(a, ast.Assign) and any(getattr(t, 'id', '') == 'LINES' for t in a.targets)
            for n in ast.walk(a.value) if isinstance(n, ast.Tuple) and n.elts and isinstance(n.elts[0], ast.Constant)}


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


# what make says of a line that is in the talk, by talk.py span()'s word for it
WHY = {'runs on': 'to record, as they run on there, without a stop or a comma and a pause at both ends (a passage beside it may do)',
       'unwritten': 'to record, as there is sound in it or right beside it that has no words: speech that Whisper left out, or a noise in the pause',
       'pause': 'to record, as there is a long pause in the middle',
       'unmeasured': 'in the talk, in a part that was written down before pauses were noted: the page says whether they can be cut out'}


def fold_of(W, texts, eq):
    """What the words W of a talk say, as words are compared; texts: the lines', for a number to be put as they have it."""
    return ' '.join(t for w in film.as_written(W, texts, eq) for t in film.canon(w['text'], eq))


def in_the_talk(slug, lines, eq):
    """Where the talk has each line [{id, words, fold, language}] word for word, in the parts that count: {recording, part, first, last, start,
    end}, and why when it can't be cut out cleanly (talk.py span()): it is to be recorded then. Of several times the last that can be cut out, as
    own_voice.py takes the last. No word is in two lines: the longest line first, and of two with the same words the later one has the later
    place."""
    import talk                                                               # (it needs this module)
    folder, _, P = talk.open_talk(slug); out, heard = {}, []
    for k, p in enumerate(P['parts'], 1):
        if p.get('out'): continue
        p = talk.part_of(folder, p, k); W = p['words']
        for w in film.as_written([dict(w, at=m) for m, w in enumerate(W)], [l['words'] for l in lines], eq):
            last = max((m for m in range(w['at'], len(W)) if W[m]['end'] <= w['end'] + 1e-6), default=w['at'])      # three can have become one: "двадесет и пет"
            heard += [dict(w, last=last, part=p, fold=t, whole=k == 0, ends=k + 1 == n) for toks in [film.canon(w['text'], eq)] for n in [len(toks)] for k, t in enumerate(toks)]
    used = set()
    for l in sorted(reversed(lines), key=lambda l: -len(l['fold'].split())):
        want = l['fold'].split(); n = len(want); found = None
        for k in range(len(heard) - n, -1, -1) if n else ():
            H = heard[k:k + n]
            if ([h['fold'] for h in H] == want and H[0]['whole'] and H[-1]['ends'] and H[0]['part'] is H[-1]['part'] and H[0]['part']['language'] == l['language']
                    and not used & set(range(k, k + n))):
                p = H[0]['part']; i, j = H[0]['at'], H[-1]['last']; why = talk.span(p, i, j) if 'rests' in p else 'unmeasured'
                place = dict(recording=p['recording'], part=p['n'], first=i, last=j, start=p['words'][i]['start'], end=p['words'][j]['end'], **({'why': why} if isinstance(why, str) else {}))
                if not found or not isinstance(why, str): found = k, place
                if not isinstance(why, str): break
        if found: used |= set(range(found[0], found[0] + n)); out[l['id']] = found[1]
    return out


def read_json(p):
    try:
        with open(p, encoding='utf-8') as fh: d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def own_people(cast):
    """Who voices/cast.json says speaks with own recordings, as base() has them; a note in it is nobody."""
    return {base(c) for c, row in cast.items() if isinstance(row, dict) and film.own(row)}


def ai_picked(row):
    """Whether voices/cast.json has an AI voice that was picked for this film; the default one that came along with a model of the Workshop is none."""
    return isinstance(row, dict) and not film.own(row) and bool(row.get('voice_id') or row.get('preview') or row.get('fal')) and not str(row.get('source')).startswith('library: model ')


def read_or_stop(F, rel, empty):
    """A file of the film, or empty when there is none. ValueError for one that does not read: it may hold what has to stay."""
    try:
        with open(os.path.join(F, rel), encoding='utf-8') as fh: d = json.load(fh)
    except FileNotFoundError: return empty
    except (OSError, ValueError) as e: raise ValueError(f"{rel} can't be read ({e})") from None
    if not isinstance(d, type(empty)): raise ValueError(f"{rel} can't be read: it is no {'list' if isinstance(empty, list) else 'object'}")
    return d


def in_universe(F, names):
    """(the film's universe or None, {person: who they are there}, [what is to be said]); names: {person: their name in the film}"""
    at = os.path.join(os.path.dirname(HERE), 'blender')
    if at not in sys.path: sys.path.append(at)
    import universe                                                           # here, not at the top: only make needs it
    there, broken = universe.read_universes(); u = universe.of_film(F, there)
    if u: return u, universe.who_is_who(F, names, u), []
    project = universe.project_of(F) if broken else None
    return None, {}, [f'the project of this film is {project}, and no universe that can be read has that name. Not read: ' + '; '.join(f'{i} ({", ".join(faults)})' for i, faults in broken) + '. Mend it, then run this again: no voice was taken'] if project else []


def has_already(F, who):
    """What the film has by now, by person: an edit or a voice chosen (and both as they are in voices/polish.json), a recording of the person's own, an AI
    voice that was picked or that lines are built with. who: {line id: character}. ValueError when one of its files does not read."""
    hows, voices = voice_choice.settings(F)
    page, cast, built = (read_or_stop(F, rel, empty) for rel, empty in (('voices/record/page.json', {}), ('voices/cast.json', {}), ('audio/lines.json', [])))
    taken, rows = page.get('lines', {}), [l for l in built if isinstance(l, dict)]
    if not isinstance(taken, dict): raise ValueError("voices/record/page.json can't be read: its lines are no object")
    return dict(hows=hows, voices=voices, chosen={base(c) for c in [*hows, *voices]}, recorded={base(who[i]) for i in taken if i in who} | {base(l.get('character')) for l in rows if l.get('own')},
                ai={base(c) for c, row in cast.items() if ai_picked(row)} | {base(l.get('character')) for l in rows if not l.get('own')})


def give_voices(F, S, u, has):
    """The universe's voices for who speaks in the list S and has none in this film yet (has_already()): written down, and said; and who gets none, and why."""
    C = {c['id']: c for c in S['characters'] if 'language' in c}; open_ = [c for c in C if base(c) not in has['chosen']]
    its = {c: u['voices'][C[c]['member']] for c in open_ if C[c].get('member') in u['voices']}; names = voice_choice.box_voices(); own = lambda v: v['voice'] == 'own'
    recorded = [c for c in its if base(c) in has['recorded']]; ai = [c for c in its if base(c) in has['ai'] and c not in recorded]
    new = {c: v for c, v in its.items() if c not in recorded + ai and (own(v) or v['voice'] in names)}; gone = [c for c in its if c not in new and c not in recorded + ai]
    if new: voice_choice.keep(F, {**has['hows'], **{c: v.get('how', voice_choice.DEFAULT) for c, v in new.items()}}, {**has['voices'], **{c: v['voice'] for c, v in new.items() if not own(v)}})
    none = [c for c in open_ if c not in its and base(c) not in has['recorded'] | has['ai']]; of = u['name']
    called = lambda L: ', '.join(dict.fromkeys(C[c]['name'] for c in L)); voiced = lambda L: '; '.join(dict.fromkeys(f'{C[c]["name"]}: {"their own" if own(new[c]) else names[new[c]["voice"]]}, {new[c].get("how", voice_choice.DEFAULT)}' for c in L))
    said = ((f'voices of {of}: ', voiced([c for c in new if c in S['own']])), (f'voices of {of}, if the person speaks them too (--own): ', voiced([c for c in new if c not in S['own']])),
            ('recorded here already, so the voice stays as it is: ', called(recorded)), ('with an AI voice here already, so it stays: ', called(ai)), (f'{of} has a voice that is not there any more for: ', called(gone)),
            (f'no voice in {of} for: ', called([c for c in none if 'member' in C[c]])), (f'no voice in {of}, as they are not in it, or two there have that name: ', called([c for c in none if 'member' not in C[c]])))
    return [head + L for head, L in said if L]


def sha(F, rel):
    with open(os.path.join(F, rel), 'rb') as fh: return 'sha256:' + hashlib.sha256(fh.read()).hexdigest()


def sheet(F, own=None, goes_on=None, talk=None):
    script = os.path.join(F, 'script.md')
    if not os.path.isfile(script): raise Differs('the film has no script.md yet')
    sums = {rel: sha(F, rel) for rel in SOURCES if os.path.isfile(os.path.join(F, rel))}     # of what is read below
    spec = film.load_spec(F); eq = getattr(spec, 'EQUIV', {}); ours = lines_of(spec)
    with open(script, encoding='utf-8') as fh: names = {c: n for c, n in script_md.names_in(fh.read().splitlines()).items() if re.fullmatch(r'C\d+[a-z]?', c, re.A)}
    said, scenes = script_md.lines(script), script_md.scenes(script)
    check_scenes(scenes)
    at = match([(base(l['character']), l['fold']) for l in ours], [(speaker(r['name'], names), ' '.join(folded(r['line'], eq))) for r in said])
    cast = read_json(os.path.join(F, 'voices', 'cast.json'))
    name = lambda cid: (names.get(cid) or names.get(base(cid)) or (getattr(spec, 'SPEC', {}).get(cid) or {}).get('name')
                        or (cast[cid].get('name') if isinstance(cast.get(cid), dict) else '') or cid)
    wrong = [f'  {l["id"]}  {name(l["character"])}: "{l["words"]}"  is in voices/spec.py, and not in script.md at its place' for i, l in enumerate(ours) if i not in at]
    wrong += [f'  {r["gen"]} line {r["n"]}  {r["who"]}: "{r["line"]}"  is in script.md, and not in voices/spec.py at its place' for j, r in enumerate(said) if j not in at.values()]
    if wrong:
        raise Differs('\n'.join([*wrong, 'script.md and voices/spec.py have to hold the same lines, word for word and in the same order. Mend the one that is wrong, then run this again.']))
    if not ours: raise Differs('voices/spec.py has no lines')
    rows = rows_of(F)
    gap, before = getattr(spec, 'GAP', 0.5), getattr(spec, 'GAP_BEFORE', {})
    for i, l in enumerate(ours): l['gap'] = before.get(l['id'], gap); l['at'] = {'script.md': said[at[i]]['at'], **({'voices/spec.py': rows[l['id']]} if l['id'] in rows else {})}
    before = read_json(path_of(F))
    speak = list(dict.fromkeys(l['character'] for l in ours))
    unknown = [c for c in own or () if base(c) not in map(base, speak)]
    if unknown: raise Differs(f'nobody speaks as {", ".join(unknown)}: the lines are of {", ".join(f"{c} {name(c)}" for c in speak)}')
    kept = before.get('own') if isinstance(before.get('own'), list) else []
    u, member, notes = in_universe(F, {base(c): names.get(base(c)) or name(c) for c in speak})
    were = {base(l['character']) for s in before.get('scenes', []) for l in s['lines']} if kept else set()       # whoever was in the last list stays as it was there
    try: has = has_already(F, {l['id']: l['character'] for l in ours}) if u else None
    except ValueError as e: has = None; notes.append(f'no voice was taken from {u["name"]}: {e}')
    told = {c for c, m in member.items() if m in u['voices'] and c not in were | has['ai']} if has and own is None else set()
    theirs = {base(c) for c in (kept if own is None else own)} | own_people(cast) | told
    mine = [c for c in speak if base(c) in theirs]                    # every look of a person has their voice
    slug = talk or (before.get('talk') if isinstance(before.get('talk'), str) else None)
    if slug:
        import talk as talks
        ours_ = [dict(l, language=film.language_of(spec, l['character'])) for l in ours if l['character'] in mine]
        try: there = in_the_talk(slug, ours_, eq)
        except (talks.Refused, OSError) as e:
            if talk: raise Differs(f'the talk: {e}')
            print(f'{e}: its lines stay as they are, and none is looked up')                          # the film goes on without it
            was = {(l['id'], l['fold']): l['talk'] for s in before.get('scenes', []) for l in s['lines'] if l.get('talk')}; there = {l['id']: was[l['id'], l['fold']] for l in ours if (l['id'], l['fold']) in was}
        for l in ours: l.update({'talk': there[l['id']]} if l['id'] in there else {})
    out = []
    for s in scenes:
        L = [l for i, l in enumerate(ours) if said[at[i]]['gen'] == s['gen']]
        who = list(dict.fromkeys([l['character'] for l in L]))
        who += [c for c in seen_in(s['action'], names) if base(c) not in map(base, who)]
        out.append(dict(id=s['gen'], title=s['title'] or s['placed'], place=s['place'], happens=happens(s['action']), people=who, lines=L))
    people = list(dict.fromkeys(speak + [c for s in out for c in s['people']]))
    return dict(version=VERSION, made=time.strftime('%Y-%m-%dT%H:%M:%S%z'), goes_on=goes_on or (before.get('goes_on') if before.get('goes_on') in WHO else WHO[0]),
                own=mine, **({'talk': slug} if slug else {}), sums=sums, equiv=eq, characters=[dict(id=c, name=name(c), **(dict(language=film.language_of(spec, c)) if c in speak else {}), **(dict(member=member[base(c)]) if c in speak and base(c) in member else {})) for c in people], scenes=out), lambda S: notes + (give_voices(F, S, u, has) if has else [])


def write_whole(p, data):
    """whole or not at all: the page may be reading it"""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8') as fh: json.dump(data, fh, indent=1, ensure_ascii=False)
    os.replace(p + '.tmp', p)


running = None                                      # the tool at work on a line: a process group of its own, with Whisper in it
lock = None                                         # held while lines are filed, by that tool too: it may outlive this run


def stop(*_):
    if running and running.poll() is None: os.killpg(running.pid, signal.SIGKILL)


def heard_in(src):
    """All the words Whisper heard in a recording, as own_voice.py keeps them beside it."""
    try:
        with open(os.path.splitext(src)[0] + '.stt.json', encoding='utf-8') as fh: d = json.load(fh)
    except (OSError, ValueError):
        return ''
    return ' '.join(w['text'] for w in (d['words'] if isinstance(d, dict) else d) if w.get('type', 'word') == 'word')


def give_up(*_):
    """A check that hangs, with nobody left to stop it: this run, and all it started when it leads its own group (the app's do)."""
    if os.getpgid(0) == os.getpid(): os.killpg(0, signal.SIGKILL)
    os._exit(1)


def check(F, take, line):
    """Whether a recording says its line, as own_voice.py will find it later: see "check" above."""
    import own_voice                                                          # numpy: the list needs none
    S = read_json(path_of(F)); lines = [l for s in S.get('scenes', []) for l in s['lines']]; eq = S.get('equiv', {})
    mine = next((l for l in lines if l['id'] == line), None)
    if not mine: raise Differs(f'voices/record/sheet.json has no line {line}')
    speaks = {c['id']: c.get('language', 'en') for c in S['characters']}; language = speaks[mine['character']]
    theirs = {base(mine['character'])} | {base(c) for c in S['own']} | own_people(read_json(os.path.join(F, 'voices', 'cast.json')))
    pool = sorted((l for l in lines if base(l['character']) in theirs and speaks[l['character']] == language), key=lambda l: l['id'] != line)
    src = os.path.join(F, take); x = own_voice.samples(src)
    got = own_voice.listen(x, film.words_of(src, language=language), [l['words'] for l in lines], eq) if len(x) else None
    if not got: return dict(line=line, state='nothing')
    W, gaps = got
    found, other, _ = own_voice.find(W, [b - a for a, b in gaps], [(l['id'], l['words']) for l in pool], eq, [l['id'] for l in lines], [line], set(), [line])
    if line in found: return dict(line=line, state='right')
    i, j = other.get(line, (0, len(W) - 1)); heard = ' '.join(w['text'] for w in W[i:j + 1])
    return dict(line=line, state='words', heard=heard, fold=' '.join(folded(heard, eq)), **({} if line in other and could_be(mine['fold'], folded(heard, eq)) else {'another': True}))


def could_be(fold, heard):
    """Whether a line can have been heard as this. Whisper can miss every word of a short one (Niamh, Neve); of four words or more
    it gets at least one in four."""
    want = fold.split()
    return len(want) < 4 or len(heard) < 3 or 4 * len(set(want) & set(heard)) >= len(set(want))


def one_line(F, l, S, sums):
    """Hands one recording in, and says what became of it, by the film's files and not by what the tool printed."""
    out = dict(line=l['line'], character=l['character'], recording=l['recording']); eq = S.get('equiv', {})
    if sums != {rel: sha(F, rel) for rel in SOURCES if os.path.isfile(os.path.join(F, rel))}:
        return dict(out, state='failed', why='script.md or voices/spec.py changed after the lines were sent: make the list again (record_page.py make), then send them again')
    if l.get('answer') == 'mine':
        at = next((x.get('at') for s in S.get('scenes', []) for x in s['lines'] if x['id'] == l['line']), None)
        return dict(out, state='mine', script=l['words'], heard=l['heard'], at=at or {})
    src = os.path.join(F, l['recording'])
    got = hand_in(F, src, l, ['--lines', l['line']])
    texts = [x['words'] for s in S.get('scenes', []) for x in s['lines']]; seen = lambda heard: fold_of([dict(text=t) for t in heard.split()], texts, eq)
    if got['state'] == 'words' and l.get('answer') == 'script' and seen(got['heard']) == seen(l.get('heard') or ''):      # what they were shown, and nothing else
        got = hand_in(F, src, l, ['--said', l['line']])
    if got['state'] == 'words': got['fold'] = ' '.join(folded(got['heard'], eq))
    return dict(out, **got)


def hand_in(F, src, l, args):
    """One run of own_voice.py, and what it came to."""
    global running
    choice = read_json(os.path.join(F, 'voices', 'polish.json')).get(l['character']); longest = LINE_SECONDS + (VOICE_SECONDS if isinstance(choice, dict) and choice.get('voice') else 0)
    until = time.time() + VOICE_SECONDS; own = film.lock_lines(F, wait=False)
    while own is None and time.time() < until: time.sleep(0.5); own = film.lock_lines(F, wait=False)
    if own is None: return dict(state='failed', why='another run is writing the film\'s lines, and did not end')
    # it gives way to a recording of the person's own, which can have come into the film through the chat since Send: nobody else writes now
    there = next((r for r in film.load_lines(F) if r['id'] == l['line']), {})
    if CUT.fullmatch(l['recording']) and there.get('own') and not CUT.fullmatch((there.get('takes') or [{}])[0].get('recording') or ''):
        os.close(own); return dict(state='in', **{k: there.get(k) for k in ('file', 'seconds', 'speech_start', 'speech_end', 'transcript')})
    running = subprocess.Popen([sys.executable, os.path.join(HERE, 'own_voice.py'), src, *args], env=dict(os.environ, FILM=F, HARNESS_LINES_LOCK=str(own)),
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
                               pass_fds=[own, *([lock.fileno()] if lock else [])])
    os.close(own)                                                        # the run has it now, until it ends
    try:
        said, _ = running.communicate(timeout=longest)
    except subprocess.TimeoutExpired:
        stop(); running.communicate()
        return dict(state='failed', why=f'it took more than {longest} s and was stopped')
    rec = next((r for r in film.load_lines(F) if r['id'] == l['line']), {})
    take = (rec.get('takes') or [{}])[0]
    # said in another voice it can have come out with other words, or nobody listened: the recording had the right ones, and is in
    if rec.get('own') and (rec.get('verified') or (take.get('polish') or {}).get('said_as')) and take.get('recording') == l['recording']:
        return dict(state='in', **{k: rec.get(k) for k in ('file', 'seconds', 'speech_start', 'speech_end', 'transcript')})
    other = read_json(os.path.splitext(src)[0] + '.shown.json').get(l['line'])
    if other: return dict(state='words', script=other['text'], heard=other['heard'])
    if 'NOT HEARD' in said:                                              # another line's words, say
        return dict(state='words', script=l['words'], heard=heard_in(src), another=True)
    if 'no speech was heard' in said or 'there is no sound in it' in said: return dict(state='nothing')
    return dict(state='failed', why=(said.strip().split('\n') or [''])[-1][:400] or f'own_voice.py stopped (exit {running.returncode})')


def still_missing(F, S, ai):
    """(the lines a person speaks that have no recording of the words of now in the film, those of theirs that are only a sound
    ("[laughs]") and are not in it at all: nobody can record one on the page, so somebody has to make it)"""
    theirs = {base(c) for c in S['own']} | own_people(read_json(os.path.join(F, 'voices', 'cast.json')))
    built = film.load_lines(F); have = {r['id']: ' '.join(folded(r.get('text', ''), S['equiv'])) for r in built if r.get('own')}
    mine = [l for s in S['scenes'] for l in s['lines'] if base(l['character']) in theirs - {base(c) for c in ai}]
    return [l['id'] for l in mine if l['fold'] and have.get(l['id']) != l['fold']], [l['id'] for l in mine if not l['fold'] and l['id'] not in {r['id'] for r in built}]


def file_(F, n):
    at = lambda name: os.path.join(F, 'voices', 'record', f'{name}-{n}.json')
    sub = read_json(at('submitted')); S = read_json(path_of(F))
    if not sub.get('lines') and not sub.get('ai'): print(f'there is no submission {n} to file'); return 2
    global lock
    lock = open(os.path.join(F, 'voices', 'record', '.filing.lock'), 'w'); until = time.time() + LINE_SECONDS + VOICE_SECONDS + 30
    while True:                                     # what a run that was killed had started may still be at its line: wait for it
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); break
        except BlockingIOError:
            if time.time() > until: print('another run is filing lines of this film'); return 3
            time.sleep(0.2)
    if os.path.exists(at('filed')): print(f'submission {n} was filed already, or was cut off: send the lines again'); return 2
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):                # cut off: "finished" stays away, and the page says so
        signal.signal(s, lambda n, _: (stop(), os._exit(128 + n)))
    now = lambda: time.strftime('%Y-%m-%dT%H:%M:%S%z')
    out = dict(version=VERSION, submission=n, goes_on=sub.get('goes_on'), ai=sub.get('ai', []), pid=os.getpid(), started=now(), lines=[])
    write_whole(at('filed'), out)
    for l in sub['lines']:
        out['lines'].append(one_line(F, l, S, sub['sums'])); write_whole(at('filed'), out)
    kept = {l['line'] for l in out['lines'] if l['state'] == 'mine'}                                 # recorded; the script comes to them
    missing, sounds = still_missing(F, S, out['ai'])
    out.update(missing=[l for l in missing if l not in kept], sounds=sounds, finished=now()); write_whole(at('filed'), out)
    print(f'voices/record/filed-{n}.json: ' + (', '.join(f'{l["line"]} {l["state"]}' for l in out['lines']) or 'no lines'))
    return 0 if all(l['state'] == 'in' for l in out['lines']) else 1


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
    mk.add_argument('--talk', metavar='SLUG', help='the talk the film is made from')
    fl = sub.add_parser('file', help='what the app runs after Send')
    fl.add_argument('--film', default=argparse.SUPPRESS)
    fl.add_argument('--submission', type=int, required=True, metavar='N')
    ck = sub.add_parser('check', help='whether a recording says its line (the app runs it)')
    ck.add_argument('--film', default=argparse.SUPPRESS)
    ck.add_argument('--take', required=True, metavar='FILE'); ck.add_argument('--line', required=True, metavar='VID')
    A = ap.parse_args()
    F = film.film_root(['--film', A.film] if A.film else [])
    if os.path.basename(os.path.dirname(F)) != 'films' or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,80}', os.path.basename(F)):
        sys.exit(f'the record page is for a film with a folder of its own under assets/films/, not an episode of a series: {F}')
    if not film.on_blender(F):
        sys.exit('the record page is for a Blender film ("- Video: Blender" in the brief): on Higgsfield the video model speaks the lines itself')
    if A.do == 'file': sys.exit(file_(F, A.submission))
    try:
        if A.do == 'check':
            signal.signal(signal.SIGALRM, give_up); signal.alarm(CHECK_SECONDS)
            print(json.dumps(check(F, A.take, A.line), ensure_ascii=False)); return
        S, give = sheet(F, A.own, A.goes_on, A.talk)
    except Differs as e:
        sys.exit(f'{e}\nNothing was written.')
    voices = give(S)
    write_whole(path_of(F), S)
    name = {c['id']: c['name'] for c in S['characters']}; n = sum(l['character'] in S['own'] for s in S['scenes'] for l in s['lines'])
    print(f'voices/record/sheet.json: {sum(len(s["lines"]) for s in S["scenes"])} lines in {len(S["scenes"])} scenes; '
          + (f'{n} for the person to speak, as {" and ".join(name[c] for c in S["own"])}' if S['own'] else 'nobody is spoken by a person yet (--own C01)')
          + f'; then {S["goes_on"]} goes on')
    if voices: print('\n'.join(voices))
    if S.get('talk'):
        mine = [l for s in S['scenes'] for l in s['lines'] if l['character'] in S['own'] and l['fold']]
        where = lambda why: ', '.join(f'{l["id"]} (part {l["talk"]["part"]}, {int(l["talk"]["start"]) // 60}:{int(l["talk"]["start"]) % 60:02d})' for l in mine if 'talk' in l and l['talk'].get('why') == why)
        print(f'from the talk {S["talk"]}, no recording needed: {where(None) or "no line"}')
        for why, words in WHY.items():
            if where(why): print(f'{words}: {where(why)}')
        if any('talk' not in l for l in mine): print('to record, not in the talk word for word: ' + ', '.join(l['id'] for l in mine if 'talk' not in l))
    url, phone = link(F)
    print(url)
    if not phone:
        print(('This opens on this computer only.' if '://' in url else "This goes after the app's own address, as the browser shows it.")
              + ' For a link that opens on a phone, start the app with "npm run dev:remote" (the app\'s README, Your phone).')


if __name__ == '__main__':
    main()
