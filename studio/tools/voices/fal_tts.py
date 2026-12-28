"""A Blender film's voices on fal.ai, with the one FAL_KEY: voice candidates, a clone, and every line still to speak. Each
job is priced, quoted on a card and counted against the film's fal budget (tools/fal), then run after the go; its files
land where the voice scripts already look.

    FILM=<film> .venv/bin/python tools/voices/fal_tts.py preview quote <CID> --round <r> --voice [<endpoint>#]<voice> [...]
                                                         [--set <key>=<value> ...] [--go "<words>"] [--dry-run]
    FILM=<film> .venv/bin/python tools/voices/fal_tts.py clone quote <CID> --from <film file> [--round <r>] [--go "<words>"]
                                                         [--dry-run]
    FILM=<film> .venv/bin/python tools/voices/fal_tts.py record quote [<CID> ...] [--todo | --redo V05 ...] [--go "<words>"]
                                                         [--dry-run]
    FILM=<film> .venv/bin/python tools/voices/fal_tts.py change quote V05 [...] --voice <voice> [...] [--model <id>]
                                                         [--endpoint <id>] [--go "<words>"] [--dry-run]
    FILM=<film> .venv/bin/python tools/voices/fal_tts.py run --quote <QID> [--timeout S]
    FILM=<film> .venv/bin/python tools/voices/fal_tts.py voices [<endpoint>]

preview: at most 6 candidates a round, each a preset (tools/voices/fal_voices.json) speaking the character's candidate text
(SPEC[<CID>]['text'] in voices/spec.py); one quote per endpoint, the default voice endpoint (HARNESS_FAL_DEFAULT_VOICE)
when a --voice names none. A character's first round is covered by the script lock;
a later one needs the user's words (--go). In a library model's bench there is no script lock: every quote waits for the
user's go on its card, on the model's Workshop page, whatever --go says (fallib.is_bench). --set puts a setting under every candidate (voice_setting.emotion=sad): only
the endpoint's own settings in fal_voices.json, plain values; speed is never set (record.py's TEMPO speeds the lines). Resemble's Chatterbox copies a film file with --voice
resemble-ai/chatterboxhd/text-to-speech#ref:<film file>. run: each candidate into voices/options/ and
voices/options.json (hf_candidates.py's add, kind and voice type "fal", voice id "fal:<endpoint>#<voice>"), ready for
pick.py.
clone: a MiniMax clone of a voice the studio made (clone_source(): a candidate, or a library voice picked into
voices/options/; 10 s or more), then
at once its first words in MiniMax Speech 2.8 HD, which become the option (and keep the clone from expiring after 7 days).
The clone's card always asks, unless --go names the user's words.
record: the parts record.py --todo lists (or every part of the --redo lines) for the characters named (all by default),
in each character's picked fal voice (voices/cast.json "fal"): one quote per character per 20 parts, after a table of
takes, characters and price per character and a total against the film's cap. A line's first take is covered by the voice pick; a redo needs the user's
words. ElevenLabs hears "[<tags>] <part>", directions inside kept; MiniMax hears the part without [directions] (it reads
only (laughs)-style interjections); Kokoro and Chatterbox hear the words only. A part of 1 or 2 words (or a line in
spec.CONTEXT) is spoken after the part before it, in this voice, and record.py cuts it out by its word times. run: each
take into audio/raw/<VID>-<name>-<part><ext> (-t<N>- before the part when that name is taken; a take is never
overwritten), then record.py builds the lines as for any film.
A character who speaks with a person's own recordings (pick.py --own) is left out of the takes to speak, and any command that
names it is refused; what is left of an earlier quote is never sent (fallib.own_voice), and what was sent still lands.
run: fal.py's run into voices/fal/<QID>/ (the files and their receipts), then the copies above; safe to run again (a job
is never sent twice, a file never copied twice). The plan of each quote is voices/fal/<QID>.plan.json.
A film whose voices are on Higgsfield (no "- Video: Blender" line, or "- Voices: Higgsfield" in the brief) is refused:
exit 2, nothing written. Exit codes as tools/fal/fal.py's (1 refused or failed, 2 no film or Higgsfield voices, 3 waiting
for the go, 4 no key, 5 still running at fal, 6 the fal balance is used up). Standard library (the candidates' pitch is
measured with measure.py, as hf_candidates.py does). Tested by tools/voices/test_fal_tts.py, never against fal."""
import argparse, hashlib, json, os, re, shutil, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(TOOLS, 'fal'))
import fallib as fal, film
import film_video                                  # tools/blender, on the path through fallib
from filehash import sha1

STAGE = '3 Voices'
PRESETS = os.path.join(HERE, 'fal_voices.json')
CLONE = 'fal-ai/minimax/voice-clone'
CLONE_VOICE = 'fal-ai/minimax/speech-2.8-hd'      # a clone's first words: its option, and what keeps it from expiring
MAX_A_ROUND = 6
MIN_CLONE_S = 10
OPTIONS = 'voices/options/'                        # where the studio's own voices are
# a library voice's preview as the app copies it in (src/server/actions/pick.ts): <CID>-<slug>-library-<entry id>[-vN].<ext>
LIBRARY_COPY = lambda cid: re.compile(re.escape(cid) + r'-[a-z0-9][a-z0-9-]*-library-[a-z0-9][a-z0-9-]*\.[a-z0-9]+$')
CHANGED = 'audio/changed'                          # a line in another voice, beside it and never over it
TWINS = {'fal-ai/elevenlabs/voice-changer': 'elevenlabs/tts/eleven-v4',        # whose presets (fal_voices.json) a voice changer has
         'resemble-ai/chatterboxhd/speech-to-speech': 'resemble-ai/chatterboxhd/text-to-speech'}
MODELS = ('eleven_voice_changer_v2', 'eleven_multilingual_sts_v2', 'eleven_english_sts_v2')      # ElevenLabs'; the first unless --model
SHORT_WORDS = 2                                    # a part this short is spoken after the part before it
PAUSE = '<#0.4#>'                                  # MiniMax's pause between that context and the part
VOICES_LINE = re.compile(r'^[ \t>*-]*voices\**[ \t]*:[ \t*]*(fal|higgsfield)\b', re.I | re.M)
ON_HIGGSFIELD = ('this film\'s voices are on Higgsfield (no "- Video: Blender" line, or "- Voices: Higgsfield" in the '
                 'brief): make them through the higgsfield MCP server, as the voices note says; nothing was written')


def voice_backend(F):
    """'fal' or 'higgsfield': the brief's "- Voices: fal" or "- Voices: Higgsfield" line, else the film's video route
    (Blender: fal; Higgsfield, or no brief: higgsfield)."""
    found = film_video.read_film(F)
    if not found:
        return 'higgsfield'
    m = VOICES_LINE.search(found[1])
    if m:
        return m.group(1).lower()
    video = film_video.brief_video(found[1])[0]
    return 'fal' if video and video['backend'] == 'blender' else 'higgsfield'


def _json(path, default=None):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
        fh.write('\n')


def _recordings(row):
    """The files a picked voice in voices/cast.json names: its preview, the recording it copies, its clone's clip."""
    block = row.get('fal') or {}
    voice = str(block.get('voice') or '')
    return [f for f in (row.get('preview'), voice[4:] if voice.startswith('ref:') else None, block.get('clone_of')) if f]


# The owner's question Q1 on #40 is open: until the flow says otherwise, a voice is cloned only from a voice the studio
# made (a candidate in voices/options.json, or a library voice's preview picked into the film), never from a recording of
# a person. This function is that rule's one home in the code; relax it here.
def clone_source(F, rel, min_seconds=MIN_CLONE_S):
    """The film-relative path of a voice that may be cloned or copied; FalError when it is outside the film, missing, not
    a voice the studio made, or shorter than min_seconds. Studio-made: a file under voices/options/ that is an option in
    voices/options.json, or a recording a picked voice in voices/cast.json has when its source is the library
    ("library: …"): its preview, the one it copies (fal.voice "ref:…"), the clip its clone was made from (fal.clone_of).
    Such a file has the name the app gives a library voice's copy (LIBRARY_COPY), so one copied there by hand never counts."""
    rel = fal.film_file(F, rel)
    O = _json(os.path.join(F, 'voices', 'options.json'), {})
    C = _json(os.path.join(F, 'voices', 'cast.json'), {})
    options = {o.get('file') for v in O.values() for o in v.get('options') or []}
    made = options | {f for cid, c in C.items() if str(c.get('source') or '').startswith('library:')
                      for f in _recordings(c) if LIBRARY_COPY(cid).match(os.path.basename(f))}
    if not (rel.startswith(OPTIONS) and rel in made):
        raise fal.FalError(f'{rel}: not a voice the studio made (a candidate in voices/options.json, or a library voice picked '
                           'into voices/options/); a voice is never cloned from a recording of a person')
    secs = film.dur(os.path.join(F, rel))
    if secs < min_seconds:
        raise fal.FalError(f'{rel}: {secs:.1f} s of voice; a clone needs {min_seconds} s or more')
    return rel


def not_own(F, cids):
    """FalError when one of these characters speaks with a person's own recordings (pick.py --own): nothing is made for
    them, quoted or sent."""
    C = _json(os.path.join(F, 'voices', 'cast.json'), {})
    for cid in cids:
        if film.own(C.get(cid)):
            raise fal.FalError(f'{cid} {C[cid].get("name") or ""}'.strip() + f' {film.OWN_NOTHING}. Hand a recording in with own_voice.py')


def presets():
    return _json(PRESETS)['endpoints']


def check_voice(F, eid, voice, cid=None):
    """A voice the endpoint takes: one of its presets, an ElevenLabs voice id, a clone made for this film (MiniMax), or
    the clone character cid already speaks in when it came from the library (cast.json, source "library: …"), or
    ref:<film file> (Chatterbox, a voice the studio made: clone_source); FalError otherwise."""
    p = presets().get(eid)
    if p is None:
        raise fal.FalError(f'{eid}: not a voice endpoint fal_tts.py knows (tools/voices/fal_voices.json)')
    ids = [v['id'] for v in p['voices']]
    clones = {(o.get('fal') or {}).get('voice') for v in _json(os.path.join(F, 'voices', 'options.json'), {}).values()
              for o in v.get('options') or [] if (o.get('fal') or {}).get('clone_of')}
    row = _json(os.path.join(F, 'voices', 'cast.json'), {}).get(cid) or {} if cid else {}
    if str(row.get('source') or '').startswith('library:') and (row.get('fal') or {}).get('endpoint') == eid \
            and not voice.startswith('ref:'):
        clones.add(row['fal'].get('voice'))          # a clone picked from the library, as cast.json records it
    if (voice in ids or (p.get('ids') == 'any' and re.fullmatch(r'[A-Za-z0-9]{20}', voice))
            or (p.get('ids') == 'clones' and voice in clones)):
        return voice
    if p.get('ids') == 'reference' and voice.startswith('ref:'):
        return 'ref:' + clone_source(F, voice[4:], 0)
    raise fal.FalError(f'{voice} is not a voice of {eid}: one of {", ".join(ids)} (fal_tts.py voices {eid})')


def check_settings(ep, settings):
    """The settings, when the endpoint may be sent every one (fal_voices.json "settings"): never a role or a default of
    the catalogue, never a file or any object, nothing else; FalError otherwise. --set and a picked voice's settings."""
    allowed = set((presets().get(ep['id']) or {}).get('settings') or ())
    fixed = set(ep['fields'].values()) | set(ep.get('defaults') or {})
    for k, v in (settings or {}).items():
        if 'speed' in k.lower():
            raise fal.FalError('speed is never set on fal: record.py speeds every line by TEMPO')
        if k not in allowed or k in fixed or not (v is None or isinstance(v, (str, int, float, bool))):
            raise fal.FalError(f'{k}: not a setting fal_tts.py sends to {ep["id"]} (a plain value of '
                               f'{", ".join(sorted(allowed)) or "no setting"})')
    return settings or {}


def item(ep, text, voice, settings):
    """One request's input: the settings, the voice and the words at the endpoint's own (dotted) keys. A ref:<file>
    voice goes at the endpoint's reference key (fal_voices.json), which takes precedence over the preset Chatterbox
    still wants."""
    it = {}
    for k, v in check_settings(ep, settings).items():
        fal.put(it, k, v)
    if voice.startswith('ref:'):
        it[presets()[ep['id']]['reference']] = {'file': voice[4:]}
        voice = presets()[ep['id']]['voices'][0]['id']
    fal.put(it, ep['fields']['voice'], voice)
    fal.put(it, ep['fields']['text'], text)
    return it


def spoken(style, tags, text, context=None):
    """What a take speaks on an endpoint that reads tags in this style (fal_voices.json), and whether directions were
    left out: brackets "[<tags>] <context> <part>"; parens without [directions], a <#0.4#> pause after the context; none
    without [directions] or (interjections)."""
    if style == 'brackets':
        body = f'{context} {text}' if context else text
        return (f'[{tags}] ' if tags else '') + body, False
    words = film.clean(text)
    if style != 'parens':
        words = re.sub(r'\s+', ' ', re.sub(r'\([^)]*\)', ' ', words)).strip()
    lost = bool(tags) or words != text.strip()
    if context:
        words = f'{context} {PAUSE} {words}' if style == 'parens' else f'{context} {words}'
    return words, lost


def settings_of(pairs):
    """--set key=value pairs (a dotted key, a JSON value or plain words), checked per endpoint by check_settings()."""
    out = {}
    for p in pairs or []:
        k, sep, v = p.partition('=')
        if not sep or not k:
            raise fal.FalError(f'--set {p}: write key=value')
        try:
            out[k] = json.loads(v)
        except ValueError:
            out[k] = v
    return out


def _name(F, cid):
    S = film.load_spec(F, required=False)
    return ((getattr(S, 'SPEC', {}) if S else {}).get(cid) or {}).get('name') \
        or (_json(os.path.join(F, 'voices', 'cast.json'), {}).get(cid) or {}).get('name') or cid


def _candidate_text(F, cid):
    S = film.load_spec(F)
    text = (getattr(S, 'SPEC', {}).get(cid) or {}).get('text')
    if not text:
        raise fal.FalError(f'voices/spec.py has no candidate text for {cid} (SPEC[{cid!r}]["text"])')
    return text


def _plan_path(F, qid):
    return os.path.join(F, 'voices', 'fal', f'{qid}.plan.json')


def _table(cid, name, n, what, chars, q):
    p = q['price']
    return (f'{cid} {name:<8} {n} {what}{"" if n == 1 else "s"}  {chars} characters  €{fal.cents(p["eur"])} '
            f'(about ${fal.cents(p["usd"])}, {fal.price_words(p)})')


def _quote(F, eid, items, plan, cid, kind, what, label, go, note, dry, pending=0):
    """fal's quote and, unless a dry run, the plan beside it; the quote. pending: the € of this command's earlier quotes."""
    r = fal.quote(F, eid, items, cid, kind, what, STAGE, label, go, 'voices', dry, note, pending)
    q = r['quote'] if dry else r
    if not dry:
        _write(_plan_path(F, q['id']), {**plan, 'quote': q['id']})
    return q


def _total(qs, what):
    """The batch's total line, against the film's cap (each quote counts the ones before it)."""
    n, b = sum(len(q['jobs']) for q in qs), qs[-1]['budget']
    eur, usd = sum(q['price']['eur'] for q in qs), sum(q['price']['usd'] for q in qs)
    over = ': over it, so the cards wait for your go' if any(q['budget']['over'] for q in qs) else ''
    return (f'total: €{fal.cents(eur)} (about ${fal.cents(usd)}) for {n} {what}{"" if n == 1 else "s"} in {len(qs)} '
            f'quote{"" if len(qs) == 1 else "s"}; fal budget: €{fal.cents(b["after_eur"])} of €{fal.money(b["cap_eur"])} '
            f'after them{over}')


def _say(qs, dry):
    """Each quote's line; a dry run prints the table only."""
    for q in [] if dry else qs:
        print(fal.quote_line(q))


# ---- the commands

def preview_quote(F, cid, rnd, voices, pairs, go, dry):
    if not voices:
        raise fal.FalError('name the candidates: --voice [<endpoint>#]<voice> (fal_tts.py voices lists them)')
    not_own(F, [cid])
    if len(voices) > MAX_A_ROUND:
        raise fal.FalError(f'{len(voices)} candidates: at most {MAX_A_ROUND} a round')
    text, name, sets = _candidate_text(F, cid), _name(F, cid), settings_of(pairs)
    s = fal.settings()
    by_ep = {}
    for v in voices:
        eid, sep, voice = v.rpartition('#') if '#' in v else (s['defaults'].get('voice'), '#', v)  # no endpoint: the default
        if not eid or not voice:
            raise fal.FalError(f'--voice {v}: write [<endpoint>#]<voice>' + ('' if eid else '; no voice endpoint is on'))
        ep = fal.endpoint(eid, s)
        if ep['kind'] != 'voice':
            raise fal.FalError(f'{eid} is a {ep["kind"]} endpoint, not a voice')
        check_settings(ep, sets)
        by_ep.setdefault(eid, (ep, []))[1].append(check_voice(F, eid, voice))
    first = not ((_json(os.path.join(F, 'voices', 'options.json'), {}).get(cid) or {}).get('options'))
    go = go or ('the script lock (the first voice round)' if first and not fal.is_bench(F) else None)
    qs = []
    for eid, (ep, vs) in by_ep.items():
        plan = {'kind': 'preview', 'cid': cid, 'round': rnd, 'items': [{'voice': v, 'settings': sets} for v in vs]}
        qs.append(_quote(F, eid, [item(ep, text, v, sets) for v in vs], plan, cid, 'voice', f'{cid} {name} voice candidates',
                         f'{cid} {rnd} candidates', go, 'Each candidate speaks your character\'s own lines.', dry,
                         sum(q['price']['eur'] for q in qs)))
    for q in qs:
        print(_table(cid, name, len(q['jobs']), 'candidate', len(text) * len(q['jobs']), q))
    print(_total(qs, 'candidate'))
    _say(qs, dry)
    return qs


def clone_quote(F, cid, src, rnd, go, dry):
    not_own(F, [cid])
    rel = clone_source(F, src)
    text, name = _candidate_text(F, cid), _name(F, cid)
    ep = fal.endpoint(CLONE)
    it = {ep['fields']['text']: text, ep['fields']['reference']: {'file': rel}}
    plan = {'kind': 'clone', 'cid': cid, 'round': rnd, 'source': rel}
    q = _quote(F, CLONE, [it], plan, cid, 'voice-clone', f'{cid} {name} voice clone', f'{cid} clone of {os.path.basename(rel)}',
               go, f'A clone of {rel}. Its first words in MiniMax Speech 2.8 HD '
               + ('come next, on a card of their own' if fal.is_bench(F) else 'follow at once')
               + ' (a candidate, and what keeps the clone from being deleted after 7 days).', dry)
    print(_table(cid, name, 1, 'clone', len(text), q))
    _say([q], dry)
    return q


def own_line(F, vid):
    """(its row in lines.json, its file's sha1) of a line that may be spoken again in another voice: built from a person's own
    recording by the clean or the studio edit. FalError for any other: a raw recording is never sent."""
    row = next((l for l in film.load_lines(F) if l['id'] == vid), None)
    if row is None or not os.path.isfile(film.path_of(F, row['file'])):
        raise fal.FalError(f'{vid}: no such line in audio/lines.json')
    if not (row.get('own') and film.own(_json(os.path.join(F, 'voices', 'cast.json'), {}).get(row['character']))):
        raise fal.FalError(f'{vid}: not spoken by a person; its voice is changed by picking another (preview)')
    import polish                                  # numpy: only here
    try:
        chosen = polish.chosen(F, vid, row['character'])
    except ValueError as e:                        # voices/polish.json, broken by hand
        raise fal.FalError(str(e))
    how = {(t.get('polish') or {}).get('how') for t in row.get('takes') or []}
    if not how or how - {'clean', 'studio'} or chosen == 'raw' or os.path.dirname(row['file']) != 'audio/lines':
        raise fal.FalError(f'{vid}: this line is as it was recorded, or is to be, and a raw recording is never sent: polish.py choose {vid} clean, '
                           f'then record.py --redo {vid}')
    return row, sha1(film.path_of(F, row['file']))


def _as_quoted(F, it, rel):
    """The bytes of a line that goes to a voice changer, read once: those that were quoted, of a line that still has its edit.
    fal.Changed otherwise."""
    try:
        own_line(F, it['vid'])
        with open(os.path.join(F, rel), 'rb') as fh:
            data = fh.read()
    except (fal.FalError, OSError) as e:
        raise fal.Changed(f'{e}; not sent') from None
    if hashlib.sha1(data).hexdigest() != it['sha1']:
        raise fal.Changed(f'{it["vid"]} was built again since the quote: quote it again; it was not sent')
    return data


def change_quote(F, vids, voices, model, eid, go, dry):
    s = fal.settings()
    ep = fal.endpoint(eid or s['defaults'].get(fal.CHANGE) or 'no voice changer', s)
    if ep['kind'] != fal.CHANGE:
        raise fal.FalError(f'{ep["id"]} is a {ep["kind"]} endpoint, not a voice changer')
    twin, eleven = TWINS.get(ep['id'], ep['id']), ep['id'].startswith('fal-ai/elevenlabs/')
    for v in voices:
        if v.startswith('ref:'):
            raise fal.FalError(f'{v}: a voice changer takes a preset voice here, never a copy of a recording')
        check_voice(F, twin, v)
    if model and not eleven:
        raise fal.FalError(f'--model is ElevenLabs\'; {ep["id"]} has one')
    model = (model or MODELS[0]) if eleven else None
    sets = {'model_id': model, **({'voice_changer_mode': 'speech'} if model == MODELS[0] else {})} if model else {}
    rows = [own_line(F, v) for v in dict.fromkeys(vids)]
    cid = rows[0][0]['character']
    if any(r['character'] != cid for r, _ in rows):
        raise fal.FalError('one character at a time: these lines are spoken by more than one')
    plan, items = [], []
    for voice in dict.fromkeys(voices):
        for r, h in rows:
            it = {ep['fields']['audio']: {'file': r['file']}, ep['fields']['voice']: voice, **sets}
            items.append(it)
            plan.append({'vid': r['id'], 'voice': voice, 'model': model, 'file': r['file'], 'sha1': h})
    ids, name = [r['id'] for r, _ in rows], _name(F, cid)
    said = ', '.join(ids)
    maker = ep['label'].split()[0]
    note = lambda p: (
            f'A person\'s own recording leaves this Mac: {said}, cleaned up, as the film has {"them" if len(ids) > 1 else "it"}. The raw recording stays '
            f'here. fal.ai deletes what was sent within an hour and keeps no copy in its history; what {maker} keeps is not known here. '
            f'The new voices are put beside the lines, which stay as they are.\n'
            f'The price is for the seconds sent. fal names no smallest price; if it counted every request as a whole minute, this would be '
            f'${fal.cents(p["unit_usd"] * len(items))}.')
    q = _quote(F, ep['id'], items, {'kind': 'change', 'cid': cid, 'items': plan}, cid, 'voice-change', f'{cid} {name} in another voice',
               f'{said} as {", ".join(dict.fromkeys(voices))}'.replace('|', ' '), go, note, dry)
    p = q['price']
    print(f'{cid} {name}  {len(ids)} line{"s" * (len(ids) > 1)} in {len(items) // len(ids)} voice{"s" * (len(items) > len(ids))}  '
          f'{" + ".join(p["per_item_units"][:len(ids)])} each  €{fal.cents(p["eur"])} (about ${fal.cents(p["usd"])}, {fal.price_words(p)})')
    print(note(p))
    _say([q], dry)
    return q


def _go_date(row):
    m = re.search(r'\d{4}-\d\d-\d\d', row.get('note') or '')
    return f', {m.group(0)}' if m else ''


def record_quote(F, cids, redo, go, dry):
    S = film.load_spec(F)
    beat, context_ids = getattr(S, 'BEAT', 0.8), set(getattr(S, 'CONTEXT', ()))
    cast = _json(os.path.join(F, 'voices', 'cast.json'), {})
    seq = [dict(vid=lid, cid=cid, part=k + 1, nparts=len(P), text=p[0], tags=p[1])
           for lid, cid, tags, parts in S.LINES for P in [film.parts_of(tags, parts, beat)] for k, p in enumerate(P)]
    before = {(w['vid'], w['part']): seq[i - 1] if i else None for i, w in enumerate(seq)}
    if redo:
        unknown = sorted(set(redo) - {w['vid'] for w in seq})
        if unknown:
            raise fal.FalError(f'no line {", ".join(unknown)} in voices/spec.py')
        want = [w for w in seq if w['vid'] in redo]
    else:
        want = film.todo(F, S.LINES, beat)
    unknown = sorted(set(cids or ()) - {w['cid'] for w in seq})
    if unknown:
        raise fal.FalError(f'no lines for {", ".join(unknown)} in voices/spec.py')
    want = [w for w in want if not cids or w['cid'] in cids]
    not_own(F, sorted({*(cids or ()), *(w['cid'] for w in want)}))
    if not want:
        print('no takes to speak: every line has its raw takes (record.py builds the lines)')
        return []
    by_cid = {}
    for w in want:
        by_cid.setdefault(w['cid'], []).append(w)
    s = fal.settings()
    for cid in by_cid:
        block = (cast.get(cid) or {}).get('fal')
        if not block:
            raise fal.FalError(f'{cid} has no voice on fal.ai in voices/cast.json: pick one first (pick.py {cid} <N> on a fal '
                               'option, fal_tts.py preview)')
        check_settings(fal.endpoint(block['endpoint'], s), block.get('settings'))   # what cast.json says is checked again
        check_voice(F, block['endpoint'], block['voice'], cid)
    qs, rows, notes = [], [], []
    for cid, ws in by_cid.items():
        row = cast[cid]
        block, name = row['fal'], row.get('name') or cid
        ep = fal.endpoint(block['endpoint'], s)
        style = (presets().get(ep['id']) or {}).get('tags', 'none')
        items, plan, dropped = [], [], False
        for w in ws:
            prev = before[(w['vid'], w['part'])]
            short = len(film.clean(w['text']).split()) <= SHORT_WORDS or w['vid'] in context_ids
            ctx = film.clean(prev['text']) if short and prev else None
            text, lost = spoken(style, w['tags'], w['text'], ctx)
            dropped = dropped or lost
            items.append(item(ep, text, block['voice'], block.get('settings')))
            plan.append({**{k: w[k] for k in ('vid', 'cid', 'part', 'nparts')}, 'text': text, 'context': ctx})
        words = go or (None if redo else f'the voice pick ({cid}{_go_date(row)})')
        if dropped:
            notes.append(f'{cid} {name}: {ep["label"]} does not read the delivery tags'
                         + ('; set the emotion on the voice' if style == 'parens' else '; they were left out'))
        mine = []
        for b in range(0, len(items), fal.MAX_ITEMS):
            part = plan[b:b + fal.MAX_ITEMS]
            label = f'{part[0]["vid"]}' + (f'–{part[-1]["vid"]}' if part[-1]['vid'] != part[0]['vid'] else '') + ' takes'
            mine.append(_quote(F, ep['id'], items[b:b + fal.MAX_ITEMS], {'kind': 'record', 'items': part}, cid, 'lines',
                               f'{cid} {name} lines', label, words, f'Each take is one part of a line in {name}\'s voice; '
                               'record.py builds the lines from them.', dry, sum(q['price']['eur'] for q in qs + mine)))
        chars = sum(len(p['text']) for p in plan)
        usd, eur = sum(q['price']['usd'] for q in mine), sum(q['price']['eur'] for q in mine)
        rows.append(_table(cid, name, len(plan), 'take', chars, {'price': {**mine[0]['price'], 'usd': usd, 'eur': eur}}))
        qs += mine
    print('\n'.join(rows + notes + [_total(qs, 'take')]))
    _say(qs, dry)
    return qs


# ---- run

def _files(F, q, ext):
    out = os.path.join(F, 'voices', 'fal', q['id'])
    n = len(q['jobs'])
    return [os.path.join(out, (f'{q["id"]}-{k}' if n > 1 else q['id']) + ext) for k in range(1, n + 1)]


def _copy_take(F, cast, w, src):
    """A take into audio/raw/<VID>-<name>-<part><ext>, or -t<N>- before the part when that name is taken; None when the
    same bytes are there already."""
    raw = os.path.join(F, 'audio', 'raw')
    os.makedirs(raw, exist_ok=True)
    h, mine = sha1(src), re.compile(re.escape(w['vid']) + r'-(?:.*-)?' + str(w['part']) + r'\.[A-Za-z0-9]+$')
    if any(mine.match(f) and '.stt.' not in f and sha1(os.path.join(raw, f)) == h for f in os.listdir(raw)):
        return None
    stem, ext = f'{w["vid"]}-{cast[w["cid"]]["name"].lower()}', os.path.splitext(src)[1]
    dest, n = os.path.join(raw, f'{stem}-{w["part"]}{ext}'), 2
    while os.path.exists(dest):
        dest, n = os.path.join(raw, f'{stem}-t{n}-{w["part"]}{ext}'), n + 1
    shutil.copyfile(src, dest)
    return os.path.relpath(dest, F)


def _heard(path):
    """The words of a recording with their times, or None when Whisper does not run here."""
    try:
        return [{k: w[k] for k in ('text', 'start', 'end')} for w in film.stt_words(path) if w.get('type', 'word') == 'word']
    except (SystemExit, Exception):
        return None


def _put_changed(F, plan, q, files):
    """Each new voice beside its line: audio/changed/<VID>-<voice>.mp3 (-multilingual for ElevenLabs' older model; -2 when the name is
    taken by another go), and in audio/changed/changed.json how its length and its words' times are against the line's."""
    import measure                                 # numpy: only here
    out, index = os.path.join(F, CHANGED), os.path.join(F, CHANGED, 'changed.json')
    seen, lines = {}, {}
    if os.path.exists(index):
        seen = _json(index)
        if not isinstance(seen, dict):
            raise fal.FalError(f'{CHANGED}/changed.json cannot be read, and is not written over: put it right or move it away, then run the same '
                               f'command again. The new voices are in voices/fal/{q["id"]}/')
    for it, job, f in zip(plan['items'], q['jobs'], files):
        if not os.path.isfile(f):
            continue
        name = next((n for n, r in seen.items() if r['job'] == job['job_id'] and os.path.isfile(os.path.join(out, n))), None)
        if name is None:
            older = '' if it['model'] in (None, MODELS[0]) else '-' + it['model'].split('_')[1]
            stem, ext, n = f'{it["vid"]}-{it["voice"].lower()}{older}', os.path.splitext(f)[1], 1
            while os.path.exists(os.path.join(out, name := stem + (f'-{n}' if n > 1 else '') + ext)):
                n += 1
            os.makedirs(out, exist_ok=True)
            shutil.copyfile(f, os.path.join(out, name))
        new, was = os.path.join(out, name), film.path_of(F, it['file'])
        r = {**(seen.get(name) or {}), 'line': it['vid'], 'voice': it['voice'], 'endpoint': q['endpoint'], 'model': it['model'], 'quote': q['id'],
             'job': job['job_id'], 'of': it['sha1']}
        if sha1(was) == it['sha1']:                # against the line that was sent, not one built since
            r.update(seconds=round(film.dur(new), 2), line_seconds=round(film.dur(was), 2), speech=measure.speech_edges(new),
                     line_speech=measure.speech_edges(was))
            if r.get('words') is None:
                if it['vid'] not in lines:
                    lines[it['vid']] = _heard(was)
                r.update(line_words=lines[it['vid']], words=_heard(new) if lines[it['vid']] else None)
        seen[name] = r
        fal._write_text(index, json.dumps(seen, indent=1, ensure_ascii=False) + '\n')
        print(f'{CHANGED}/{name}: {_against(r)}')


def _against(r):
    if 'seconds' not in r:
        return 'the line was built again since, so it is not compared'
    span = lambda s: f'{s[0]:.2f} to {s[1]:.2f} s'
    head = f'{r["seconds"]:.2f} s (the line {r["line_seconds"]:.2f} s), speech {span(r["speech"])} (the line {span(r["line_speech"])})'
    if not r.get('words') or not r.get('line_words'):
        return head + '; word times: Whisper does not run here'
    said = lambda ws: ' '.join(w['text'].strip() for w in ws)
    if film.canon(said(r['words'])) != film.canon(said(r['line_words'])) or len(r['words']) != len(r['line_words']):
        return head + f'; heard as "{said(r["words"])}" (the line "{said(r["line_words"])}")'
    off = max(abs(a[k] - b[k]) for a, b in zip(r['words'], r['line_words']) for k in ('start', 'end'))
    return head + f'; the same words, at most {off:.2f} s off'


def _add_options(F, plan, q, files):
    import hf_candidates                          # measure.py: the candidates' pitch, as for any candidate
    oj = os.path.join(F, 'voices', 'options.json')
    O = _json(oj, {})
    jobs = {o.get('job') for o in (O.get(plan['cid']) or {}).get('options') or []}
    label = film.fal_label(q['endpoint'])
    for it, job, f in zip(plan['items'], q['jobs'], files):
        if not os.path.isfile(f) or job['job_id'] in jobs:
            continue
        block = {'endpoint': q['endpoint'], 'voice': it['voice'], 'settings': it.get('settings') or {},
                 **{k: plan[k] for k in ('clone_of', 'clone_quote') if plan.get(k)}}
        hf_candidates.add(F, O, plan['cid'], plan['round'], 'fal', f, film.fal_id(q['endpoint'], it['voice']), 'fal',
                          job['job_id'], brief=f'{label}, {it["voice"]}', fal=block, copy=True)


def run(F, qid, timeout=900):
    plan = _json(_plan_path(F, qid))
    if plan is None:
        raise fal.FalError(f'{qid}: not a quote of fal_tts.py (no voices/fal/{qid}.plan.json)')
    q = fal.load_quote(F, qid)
    ext = fal.catalogue()['endpoints'][q['endpoint']].get('ext', '')
    try:
        receipts = fal.run(F, qid, os.path.join('voices', 'fal', qid), qid, timeout, lambda i, rel: _as_quoted(F, plan['items'][i - 1], rel))
    finally:                                       # what came back is kept, even when another item failed
        q = fal.load_quote(F, qid)
        files = _files(F, q, ext)
        if plan['kind'] == 'record':
            cast = _json(os.path.join(F, 'voices', 'cast.json'), {})
            for w, f in zip(plan['items'], files):
                if os.path.isfile(f):
                    got = _copy_take(F, cast, w, f)
                    print(f'{got}: {w["vid"]} part {w["part"]}' if got else f'{w["vid"]} part {w["part"]}: in audio/raw/ already')
        elif plan['kind'] == 'preview':
            _add_options(F, plan, q, files)
        elif plan['kind'] == 'change':
            with fal._alone(F, 'changed.json', wait_for=True):
                _put_changed(F, plan, q, files)
    if plan['kind'] == 'record':
        print('next: run record.py (it builds the lines and the table read from audio/raw/)')
    elif plan['kind'] == 'preview':
        print('next: the candidates are in voices/options.json; the user picks one (pick.py <CID> <N>)')
    elif plan['kind'] == 'change':
        print(f'next: listen to them in {CHANGED}/; the film still has its own lines. tools/fal/fal.py settle {F} writes what fal billed')
    else:
        _after_clone(F, plan, receipts[0], timeout)


def _after_clone(F, plan, receipt, timeout):
    """The clone's first words in MiniMax Speech 2.8 HD, quoted on the go of the clone and run at once when covered."""
    voice = (receipt.get('result') or {}).get('custom_voice_id')
    if not voice:
        raise fal.FalError(f'fal gave no custom_voice_id for {plan["quote"]}: the clone cannot speak; nothing more was sent')
    qid = plan.get('follow_up')
    if not qid and film.own((_json(os.path.join(F, 'voices', 'cast.json'), {})).get(plan['cid'])):
        print(f'the clone is made, but {plan["cid"]} {film.OWN_NOTHING}: its first words are not quoted')
        return
    if not qid:
        ep = fal.endpoint(CLONE_VOICE)
        nxt = {'kind': 'preview', 'cid': plan['cid'], 'round': plan['round'], 'clone_of': plan['source'],
               'clone_quote': plan['quote'], 'items': [{'voice': voice, 'settings': {}}]}
        name = _name(F, plan['cid'])
        q = _quote(F, CLONE_VOICE, [item(ep, _candidate_text(F, plan['cid']), voice, {})], nxt, plan['cid'], 'voice',
                   f'{plan["cid"]} {name} voice candidates', f'{plan["cid"]} clone of {os.path.basename(plan["source"])}',
                   f'the clone {plan["quote"]}', 'The clone speaks your character\'s own lines.', False)
        _write(_plan_path(F, plan['quote']), {**plan, 'follow_up': q['id']})
        qid = q['id']
        print(fal.quote_line(q))
    run(F, qid, timeout)


def voices(eid=None):
    for e, p in presets().items():
        if eid and e != eid:
            continue
        print(f'{e} ({p["tags"]} tags):')
        for v in p['voices']:
            print(f'  {v["id"]:<20} {v["gender"]:<8} {v.get("words") or ""}'.rstrip())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('preview', help='quote a round of voice candidates')
    p.add_argument('action', choices=['quote'])
    p.add_argument('cid')
    p.add_argument('--round', required=True)
    p.add_argument('--voice', action='append', help='<endpoint>#<voice>, once per candidate')
    p.add_argument('--set', action='append', dest='sets', help='key=value under every candidate (dotted key)')
    p.add_argument('--go')
    p.add_argument('--dry-run', action='store_true')
    p = sub.add_parser('clone', help='quote a clone of a voice the studio made')
    p.add_argument('action', choices=['quote'])
    p.add_argument('cid')
    p.add_argument('--from', dest='src', required=True, help='a candidate or picked preview, from the film folder')
    p.add_argument('--round', default='clone')
    p.add_argument('--go')
    p.add_argument('--dry-run', action='store_true')
    p = sub.add_parser('record', help='quote the takes still to speak')
    p.add_argument('action', choices=['quote'])
    p.add_argument('cids', nargs='*')
    g = p.add_mutually_exclusive_group()
    g.add_argument('--todo', action='store_true', help='the takes record.py --todo lists (the default)')
    g.add_argument('--redo', nargs='+', help='new takes of every part of these lines')
    p.add_argument('--go')
    p.add_argument('--dry-run', action='store_true')
    p = sub.add_parser('change', help='quote own recorded lines in another voice')
    p.add_argument('action', choices=['quote'])
    p.add_argument('lines', nargs='+', help='V05 V07')
    p.add_argument('--voice', nargs='+', required=True, help='presets (fal_tts.py voices), or an ElevenLabs voice id')
    p.add_argument('--model', choices=MODELS, help=f'ElevenLabs\' model (default {MODELS[0]})')
    p.add_argument('--endpoint', help='another voice changer (Chatterbox: resemble-ai/chatterboxhd/speech-to-speech)')
    p.add_argument('--go')
    p.add_argument('--dry-run', action='store_true')
    p = sub.add_parser('run', help='run a quote after its go, then put its files in place')
    p.add_argument('--quote', required=True)
    p.add_argument('--timeout', type=float, default=900)
    p = sub.add_parser('voices', help='the preset voices (no call)')
    p.add_argument('endpoint', nargs='?')

    def act():
        try:
            F = film.film_root()
        except SystemExit as e:                     # no FILM, or not a folder: film.py's words
            if e.code in (0, None):
                raise
            raise fal.NoFilm(str(e.code))
        A = ap.parse_args()
        if voice_backend(F) != 'fal':
            raise fal.NoFilm(ON_HIGGSFIELD)
        if A.command == 'preview':
            preview_quote(F, A.cid, A.round, A.voice, A.sets, A.go, A.dry_run)
        elif A.command == 'clone':
            clone_quote(F, A.cid, A.src, A.round, A.go, A.dry_run)
        elif A.command == 'record':
            record_quote(F, A.cids, A.redo, A.go, A.dry_run)
        elif A.command == 'change':
            change_quote(F, A.lines, A.voice, A.model, A.endpoint, A.go, A.dry_run)
        elif A.command == 'run':
            run(F, A.quote, A.timeout)
        else:
            voices(A.endpoint)

    fal.exit_on_error(act)


if __name__ == '__main__':
    main()
