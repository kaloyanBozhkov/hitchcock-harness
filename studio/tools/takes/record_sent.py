"""The record of what was sent to the model for one take (Flow v3.5 - 7 Takes, step 8): run right after generate_video
returns its job id, with the same inputs the submit used. Takes are submitted through the higgsfield MCP server, not a
script, so this records them from the files the submit was built from (and, best, from the arguments as sent).

    .venv/bin/python tools/takes/record_sent.py <film folder> --kind take|pickup|element --id <G | FIX-name | CID> --take N
        --version vN --job <job id> [--params <file>] [--seed N] [--prompt FILE] [--media-list FILE] [--take-medias FILE]
        [--submitted <ISO time>] [--holds FILE] [--dry-run]

--params  a file holding the generate_video arguments exactly as sent (model, mode, aspect_ratio, resolution, draft,
          duration, generate_audio, count, use_unlim, folder_id, seed, prompt, medias), saved with the file tool. With it
          the record holds what was really sent and says where it differs from the files. Without it the record is built
          from the prompt file, the media list's settings and the take-medias file, plus the fixed settings of step 7
          (count 1, use_unlim false, the folder of higgsfield.json).
--holds   a JSON file with the list of what the take is meant to hold, for a take NOT made shot for shot from its scene's
          plan (a loose long take, one continuous shot for several planned shots, a take or pick-up over two scenes; the
          shape is the app's docs/take-holds.md). A list in the take's order, one entry per stretch:
          {"scene": "S2", "shots": ["3", "4"], "lines": ["Maren: ...", "..."], "continuous": true}. scene: the scene id
          (its folder's name: "S2", "S2b", "S2.1"); shots: that scene's planned shot ids as strings, as in its
          <G>-shots.json; lines: the words meant to be spoken in the stretch, in order ("Name: " in front is allowed);
          continuous: true when the listed shots are meant as one unbroken shot; a moment the plan does not have: "shots": [] with "new": "<what it is>".
          Never given for a take made from its scene's plan: without it the app files the take as before.
The files, by default (vN as given; "8" means "v8"):
  take     generations/<G>/prompt/<G>-prompt-vN.txt, <G>-media-vN.json, <G>-take-medias-vN.json
  pickup   the same under generations/FIX-<name>/prompt/ (--id FIX-door-S4 or door-S4)
  element  elements/<CID>/E-<CID>-vN-5s.prompt.txt and E-<CID>-take-medias-vN.json (no media list: each reference's file
           is found by its media id in the upload registry)
Writes, beside the take, once (a re-run with the same content is accepted; anything else is refused):
  take     generations/<G>/takes/take<N>/<G>-take<N>-sent.json
  pickup   generations/FIX-<name>/takes/take<N>/FIX-<name>-take<N>-sent.json
  element  elements/<CID>/takes/take<N>/E-<CID>-take<N>-sent.json
and the job id file beside it (<G>-take<N>.jobid, as land.py names it) when there is none; a job id file holding another
job is refused, so a wrong take number shows at once. A reference whose file cannot be found (not in the media list, the
upload registry, elements.json, a .jobid beside a file, or a cast, props or locations prompts.json or r1.json) is named,
and the record is refused with exit 2, nothing written: give --media-list or add the id to the registry, then run again.

It completes what the kit already writes and replaces none of it: the prompt file, the media list and the take-medias
file (never overwritten), the upload registry (file, media id, sha1), the job id file, the spend.md row (found by the job
id; a missing row is said), and later stored-prompt.txt from the job itself (verify_prompt.py). No signed link goes
into it: any http(s) link found is replaced by "<link removed>".

The record (JSON; the app's view of it is built from this shape):
  about, written_by, written           what the file is, the script, when it was written (UTC)
  take, kind, id, take_number          "S3-take1", "take", "S3", 1
  job_id, submitted                    the job id; when it was submitted (given, else the time of writing)
  model                                "seedance_2_5"
  settings                             mode, aspect_ratio, resolution, duration, draft, generate_audio, seed (null when
                                       none was sent), count, use_unlim, folder_id, and declined_preset_id or
                                       draft_job_id when sent
  settings_from                        "the generate_video arguments as sent" or "the files and step 7"
  prompt                               file, version, text (exactly as sent), sha1 and chars of that text, same_as_file
  references                           in the order sent, each: order (1, 2 …), role (video_references …), kind (VIDEO,
                                       IMAGE, AUDIO), n and label (its number per kind as the prompt names it, "VIDEO
                                       REFERENCE 1"), tag ("MAREN", "PAGE 2"; null when no media list names it),
                                       media_id, file (film-relative: the file that media id was uploaded from, by the
                                       registry), listed_file (only when the media list names another file at that
                                       place), view / page when the media list has them, uploaded (the registry's date)
  holds                                only with --holds: the list of what the take is meant to hold, as given
  layout                               previz_take (file and number) and storyboard (folder and version) the media list
                                       names: the layout the take was made from; null for an element
  lists                                the media list and take-medias files read
  spend                                {"row": true|false, "cost": "<the row's cost cell>"}
  differences                          plain-words list: where the arguments as sent differ from the files, a reference
                                       whose media id is not the registry's for its file, a missing spend row

A Blender take (--backend blender), recorded by tools/blender/take.py when its render is done:

    .venv/bin/python tools/takes/record_sent.py <film folder> --backend blender --kind take|pickup --id <G | FIX-name> --take N
        --job <uuid4> --settings <file> --prompt <file> [--submitted <ISO time>] [--holds FILE] [--dry-run]

A local render: no media list, take-medias file, upload registry or higgsfield.json is read. --version, --params,
--media-list, --take-medias, --seed and --kind element are refused, as is a job id that is not a lower-case UUID v4: one
line each, exit 2, nothing written.
--prompt    the scene's action text, a UTF-8 file in the film, not empty (the app shows it as the take's prompt; its
            version is null)
--settings  the render's settings, one JSON object in the film written by take.py. Every key is checked and every
            problem named, one "--settings: <key>: <problem>" line each, then exit 2, nothing written; a key not listed
            is refused:
  engine         eevee, cycles or workbench
  samples        an integer from 1 to 4096 (16.0 is written 16, as every integer here)
  resolution     480p, 720p or 1080p
  aspect_ratio   9:16, 16:9, 21:9 or 1:1
  fps            an integer from 1 to 120
  duration       seconds, a number above 0 (and finite)
  style          {"id": <style id>, "version": <an integer of 1 or more>}
  blend, script  the scene's .blend and its script: film-relative paths to files that exist
  set            the set's id, or its file (a path, checked as blend's: one with "/", "~" or ".blend"), or null
  cast           {<TAG>: {"cid": "C01", "version": <its model version>, "rig": rigid_parts|auto_weights|external}}, {} for none
  lipsync        {"mode": open_close|shapes|visemes|none, "cues": [<film-relative paths to cue files that exist>]}
  previz_take    the previz take the take was made from, previz/<G>/<G>-previz-take-<n>.json (<G> the take's own
                 --id), a file that exists
  final          true for a 1080p render of a take first made smaller; false when left out (take.py's takes are 1080p at once)
            An absolute path inside the film is written film-relative; a path outside the film, a link or a missing file
            is refused.
The record has the shape above, with: model "blender"; settings as given (paths film-relative, final always written);
settings_from "the Blender render's settings file"; prompt.version null; references []; layout from the settings'
previz_take (storyboard null); lists {"media_list": null, "take_medias": null, "settings": <the settings file>}. The job id
file, the write-once rule, holds, the spend row and the removed links are as for a Higgsfield take."""
import argparse, datetime, hashlib, json, os, re, sys
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOLS, 'lib'))
sys.path.insert(0, os.path.join(TOOLS, 'blender'))
import scene_id, film_video, style as styles
from schema import (TAG, RIG_KINDS, character_id, Leaf, REQUIRED, integer, positive, one_of, flag, text, or_null, walk, cast,
                    got, read as read_json)

URL = re.compile(r'https?://\S+')
ROLE_KIND = {'video_references': 'VIDEO', 'image_references': 'IMAGE', 'audio_references': 'AUDIO'}
STEP7 = {'count': 1, 'use_unlim': False}
SETTING_KEYS = ['mode', 'aspect_ratio', 'resolution', 'duration', 'draft', 'generate_audio', 'seed', 'count', 'use_unlim',
                'folder_id', 'declined_preset_id', 'draft_job_id']

# the Blender render's settings file (take.py's): every key, as the docstring's table
FILM_PATH = Leaf(REQUIRED, 'a film-relative path to a file that exists', lambda v: isinstance(v, str), None)
CAST_ENTRY = {'cid': character_id(REQUIRED), 'version': integer(REQUIRED, 1), 'rig': one_of(REQUIRED, *RIG_KINDS)}
BLENDER_KEYS = {
    'engine': one_of(REQUIRED, 'eevee', 'cycles', 'workbench'),
    'samples': integer(REQUIRED, 1, 4096),
    'resolution': one_of(REQUIRED, '480p', '720p', '1080p'),
    'aspect_ratio': one_of(REQUIRED, '9:16', '16:9', '21:9', '1:1'),
    'fps': integer(REQUIRED, 1, 120),
    'duration': positive(REQUIRED),
    'style': {'id': styles.SCHEMA['id'], 'version': styles.SCHEMA['version']},
    'blend': FILM_PATH,
    'script': FILM_PATH,
    'set': or_null(text(REQUIRED)),
    'cast': Leaf(REQUIRED, 'an object of cast tags, each {cid, version, rig}', lambda v: isinstance(v, dict), None),
    'lipsync': {'mode': one_of(REQUIRED, 'open_close', 'shapes', 'visemes', 'none'),
                'cues': Leaf(REQUIRED, 'a list of film-relative paths to files that exist',
                             lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v), None)},
    'previz_take': FILM_PATH,
    'final': flag(False),
}
NEEDED = 'take.py writes every setting but final'


def load(p, default=None):
    return json.load(open(p, encoding='utf-8')) if p and os.path.exists(p) else default


def scrub(x, found):
    if isinstance(x, str):
        if URL.search(x):
            found.append(x[:40]); return URL.sub('<link removed>', x)
        return x
    if isinstance(x, list): return [scrub(v, found) for v in x]
    if isinstance(x, dict): return {k: scrub(v, found) for k, v in x.items()}
    return x


def registry_path(film):
    new, old = os.path.join(film, 'generations', 'upload-registry.json'), os.path.join(film, 'blocks', 'upload-registry.json')
    return new if os.path.exists(new) or not os.path.exists(old) else old


UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
MEDIA_EXT = ('.png', '.jpg', '.jpeg', '.webp', '.mp4', '.mp3', '.wav')


def generated_ids(film):
    """Media ids that are not uploads but earlier generations sent by their job id (an element's video, a cast, prop or
    location picture, a still made for a pick-up), each with the film file it is: from elements.json, every
    <name>.jobid beside its <name>.<ext>, and the job_id/file pairs of cast, props and locations prompts.json and r1.json.
    Without this a pick-up sent by job ids gets a record with no files, and its take's page shows its inputs empty."""
    out = {}
    try: el = load(os.path.join(film, 'elements.json'), {})
    except (OSError, ValueError): el = {}
    for c, e in ((el.get('elements') or {}) if isinstance(el, dict) else {}).items():
        v = (e or {}).get('video_element') or {} if isinstance(e, dict) else {}
        if isinstance(v, dict) and isinstance(v.get('final_job'), str) and isinstance(v.get('final_file'), str):
            out.setdefault(v['final_job'], v['final_file'])
    for root, dirs, files in os.walk(film):
        dirs[:] = [d for d in dirs if not d.startswith('.') and not d.endswith('.nosync') and d not in ('cut', 'review')]
        rel_root = os.path.relpath(root, film)
        for n in files:
            p = os.path.join(root, n)
            if n.endswith('.jobid'):
                stem = n[:-6]
                for ext in MEDIA_EXT:
                    if os.path.exists(os.path.join(root, stem + ext)):
                        try: jid = open(p).read().strip()
                        except OSError: break
                        if UUID.fullmatch(jid): out.setdefault(jid, os.path.normpath(os.path.join(rel_root, stem + ext)))
                        break
            elif n in ('prompts.json', 'r1.json') and rel_root.split(os.sep)[0] in ('cast', 'props', 'locations'):
                def walk(o):
                    if isinstance(o, dict):
                        jid, f = o.get('job_id'), o.get('file')
                        if isinstance(jid, str) and isinstance(f, str) and UUID.fullmatch(jid):
                            for cand in (os.path.join(rel_root, f), f, os.path.join(rel_root, os.path.basename(f))):
                                full = os.path.realpath(os.path.join(film, cand))
                                # only a file inside the film folder counts
                                if full.startswith(os.path.realpath(film) + os.sep) and os.path.exists(full):
                                    out.setdefault(jid, os.path.normpath(cand)); break
                        for x in o.values(): walk(x)
                    elif isinstance(o, list):
                        for x in o: walk(x)
                try: walk(load(p, {}))
                except (OSError, ValueError): pass         # a file that is not JSON names nothing
    return out


def paths(film, kind, gid, take, v):
    """(id, prompt, media list, take-medias, take folder, stem) for this take."""
    if kind == 'element':
        cid = re.sub(r'^E-', '', gid); base = os.path.join(film, 'elements', cid)
        return (cid, os.path.join(base, f'E-{cid}-{v}-5s.prompt.txt'), None, os.path.join(base, f'E-{cid}-take-medias-{v}.json'),
                os.path.join(base, 'takes', f'take{take}'), f'E-{cid}-take{take}')
    if kind == 'pickup' and not gid.startswith('FIX-'):
        gid = 'FIX-' + gid
    pr = os.path.join(film, 'generations', gid, 'prompt')
    return (gid, os.path.join(pr, f'{gid}-prompt-{v}.txt'), os.path.join(pr, f'{gid}-media-{v}.json'),
            os.path.join(pr, f'{gid}-take-medias-{v}.json'), os.path.join(film, 'generations', gid, 'takes', f'take{take}'), f'{gid}-take{take}')


def spend_row(film, job):
    p = os.path.join(film, 'spend.md')
    if not os.path.exists(p): return {'row': False}
    for line in open(p, encoding='utf-8'):
        if job in line and line.lstrip().startswith('|'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            return {'row': True, **({'cost': cells[6]} if len(cells) > 6 else {})}
    return {'row': False}


def read_holds(film, path, kind):
    """The list of what a take holds, checked: its shape, and each shot id against the scene's shots file when there is one."""
    if kind == 'element': sys.exit('--holds is for a take or a pick-up, not an element')
    try: h = json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError) as e: sys.exit(f'--holds {path}: {e}')
    if isinstance(h, dict) and 'holds' in h: h = h['holds']
    if not isinstance(h, list) or not h: sys.exit('--holds: a list with one entry per stretch of the take, in its order')
    out = []
    for i, e in enumerate(h, 1):
        w = f'--holds entry {i}'
        if not isinstance(e, dict): sys.exit(f'{w}: not an object')
        extra = set(e) - {'scene', 'shots', 'lines', 'continuous', 'new'}
        if extra: sys.exit(f'{w}: unknown field(s) {sorted(extra)}')
        sc, shots, lines = e.get('scene'), e.get('shots', []), e.get('lines', [])
        if not scene_id.is_scene_id(sc): sys.exit(f'{w}: "scene" must be a scene id like "S2", "S2b" or "S2.1"')
        if not isinstance(shots, list) or not all(isinstance(x, str) and x for x in shots):
            sys.exit(f'{w}: "shots" must be a list of shot ids as strings ("3", "4a")')
        if not isinstance(lines, list) or not all(isinstance(x, str) and x.strip() for x in lines):
            sys.exit(f'{w}: "lines" must be a list of the words spoken, each a string')
        if not shots and not (isinstance(e.get('new'), str) and e['new'].strip()):
            sys.exit(f'{w}: no shots: say what the moment is in "new"')
        if shots and 'new' in e: sys.exit(f'{w}: "new" goes only with an empty "shots"')
        if 'continuous' in e and not isinstance(e['continuous'], bool): sys.exit(f'{w}: "continuous" must be true or false')
        if e.get('continuous') and len(shots) < 2: sys.exit(f'{w}: "continuous" is for two or more planned shots played as one')
        sf = os.path.join(film, 'generations', sc, f'{sc}-shots.json')
        if shots and os.path.exists(sf):
            d = load(sf); rows = d.get('shots', d) if isinstance(d, dict) else d
            ids = {str(r.get('id', r.get('n'))) for r in rows if isinstance(r, dict)}
            bad = [x for x in shots if x not in ids]
            if ids and bad: sys.exit(f'{w}: {sc} has no planned shot {", ".join(bad)} (its shots file has {", ".join(sorted(ids))})')
        o = {'scene': sc, 'shots': shots, 'lines': [x.strip() for x in lines]}
        if e.get('continuous'): o['continuous'] = True
        if not shots: o['new'] = e['new'].strip()
        out.append(o)
    return out


def in_film(film, p):
    """(the path film-relative, None), or (None, why not): a link, a path outside the film, a missing file."""
    if URL.match(p.strip()): return None, 'a link, not a file'
    root = os.path.realpath(film)
    full = os.path.realpath(os.path.join(root, os.path.expanduser(p)))
    if not full.startswith(root + os.sep): return None, f'{got(p)} is outside the film folder'
    if not os.path.isfile(full): return None, f'no such file {got(p)}'
    return os.path.relpath(full, root), None


def is_path(v):
    """A set named by its file rather than its id: a path, made film-relative (an id has no "/")."""
    return '/' in v or v.startswith('~') or v.endswith('.blend')


def blender_settings(film, path, gid):
    """(the settings for the record, [problems]): the file checked in full, its paths made film-relative, its integers
    made integers, previz_take the take's own scene's."""
    data, out = read_json(path, lambda d, p: [])
    if data is None: return None, out
    if not isinstance(data, dict): return None, [f'a JSON object with {", ".join(BLENDER_KEYS)} (got {got(data)})']
    walk(data, BLENDER_KEYS, '', 'the settings file', out, 'setting', NEEDED)
    out += [f'{k}: missing ({NEEDED})' for k, s in BLENDER_KEYS.items() if isinstance(s, dict) and k not in data]
    tags = data.get('cast') if isinstance(data.get('cast'), dict) else {}
    for tag, e in tags.items():
        if not TAG.match(tag): out.append(f'cast.{tag}: not a cast tag (upper case, digits and _, as ANNA)')
        if isinstance(e, dict): walk(e, CAST_ENTRY, f'cast.{tag}.', tag, out, 'cast setting', 'every cast entry has cid, version and rig')
        else: out.append(f'cast.{tag}: an object with {", ".join(CAST_ENTRY)} (got {got(e)})')
    fixed = {}
    lip = data.get('lipsync') if isinstance(data.get('lipsync'), dict) else {}
    cues = lip.get('cues') if BLENDER_KEYS['lipsync']['cues'].ok(lip.get('cues')) else []
    named = [(k, data[k]) for k in ('blend', 'script', 'previz_take') if isinstance(data.get(k), str)]
    if isinstance(data.get('set'), str) and is_path(data['set']): named.append(('set', data['set']))
    for key, p in named + [(f'lipsync.cues[{i}]', c) for i, c in enumerate(cues, 1)]:
        fixed[key], why = in_film(film, p)
        if why: out.append(f'{key}: {why}')
    own = f'previz/{gid}/{gid}-previz-take-<n>.json'
    if fixed.get('previz_take') and not re.fullmatch(re.escape(own).replace('<n>', r'\d+'), fixed['previz_take']):
        out.append(f'previz_take: {got(fixed["previz_take"])} is not a previz take of {gid} ({own})')
    if out: return None, out
    data = cast(data, BLENDER_KEYS)
    data['cast'] = {tag: cast(e, CAST_ENTRY) for tag, e in data['cast'].items()}
    return {**{k: fixed.get(k, data.get(k)) for k in BLENDER_KEYS}, 'final': data.get('final', False),
            'lipsync': {**lip, 'cues': [fixed[f'lipsync.cues[{i}]'] for i in range(1, len(cues) + 1)]}}, []


def refuse(lines):
    """Each problem on its own line, then exit 2, nothing written."""
    if lines:
        for x in lines: print(x, file=sys.stderr)
        sys.exit(2)


def blender_args(A):
    """The refusals of a Blender take's command line: Higgsfield's arguments, an element, a job id that is not a UUID v4."""
    out = ['a Blender take has no prompt version: leave out --version'] if A.version else []
    out += [f'{arg} is for a Higgsfield take' for arg, v in (('--params', A.params), ('--media-list', A.media_list),
                                                              ('--take-medias', A.take_medias), ('--seed', A.seed)) if v is not None]
    if A.kind == 'element': out.append('a Blender film has no video elements')
    out.append(film_video.not_blender_job(A.job.strip()))
    out += [f'{arg} is needed for a Blender take' for arg, v in (('--settings', A.settings), ('--prompt', A.prompt)) if not v]
    return [x for x in out if x]


def action_text(path):
    """(the scene's action text, None), or (None, why not): text that is not UTF-8, or none at all."""
    try:
        with open(path, encoding='utf-8') as fh: text = fh.read().rstrip('\n')
    except UnicodeDecodeError:
        return None, 'not UTF-8 text'
    return (text, None) if text.strip() else (None, 'the action text is empty')


def build_blender(A):
    """A Blender take's record: the render's settings file and the action text, no media ids, no Higgsfield arguments."""
    film = os.path.abspath(os.path.expanduser(A.film))
    gid, _, _, _, folder, stem = paths(film, A.kind, A.id, A.take, None)
    prompt_p, why = in_film(film, os.path.abspath(os.path.expanduser(A.prompt)))
    settings_p, why_s = in_film(film, os.path.abspath(os.path.expanduser(A.settings)))
    settings, probs = blender_settings(film, os.path.join(film, settings_p), gid) if settings_p else (None, [why_s])
    text, why = action_text(os.path.join(film, prompt_p)) if prompt_p else (None, why)
    refuse(([f'--prompt: {why}'] if why else []) + [f'--settings: {x}' for x in probs])
    pt = settings['previz_take']
    m = re.search(r'take-(\d+)', pt)
    diffs = []
    sp = spend_row(film, A.job)
    if not sp['row']: diffs.append('no spend.md row with this job id yet (step 8 writes it at submission)')
    now = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + 'Z'
    rec = {
        'about': 'What was rendered for this take, written when its render was done (Flow v3.5 - 7 Takes, step 8; a Blender take).',
        'written_by': 'tools/takes/record_sent.py', 'written': now,
        'take': stem, 'kind': A.kind, 'id': gid, 'take_number': A.take,
        'job_id': A.job, 'submitted': A.submitted or now,
        'model': 'blender', 'settings': settings, 'settings_from': "the Blender render's settings file",
        'prompt': {'file': prompt_p, 'version': None, 'text': text, 'sha1': hashlib.sha1(text.encode('utf-8')).hexdigest(),
                   'chars': len(text), 'same_as_file': True},
        'references': [], **({'holds': read_holds(film, A.holds, A.kind)} if A.holds else {}),
        'layout': {'previz_take': pt, 'previz_take_number': int(m.group(1)) if m else None, 'storyboard': None, 'storyboard_version': None},
        'lists': {'media_list': None, 'take_medias': None, 'settings': settings_p},
        'spend': sp, 'differences': diffs,
    }
    found = []
    rec = scrub(rec, found)
    if found: print(f'warning: {len(found)} link(s) found and removed from the record')
    return film, folder, stem, rec


def build(A):
    film = os.path.abspath(os.path.expanduser(A.film))
    v = A.version if A.version.startswith('v') else 'v' + A.version
    gid, prompt_p, media_p, tm_p, folder, stem = paths(film, A.kind, A.id, A.take, v)
    prompt_p, media_p, tm_p = A.prompt or prompt_p, A.media_list or media_p, A.take_medias or tm_p
    rel = lambda p: os.path.relpath(os.path.realpath(p), os.path.realpath(film)) if p else None
    diffs = []
    if not os.path.exists(prompt_p): sys.exit(f'no prompt file {rel(prompt_p)} (give --prompt)')
    file_text = open(prompt_p, encoding='utf-8').read().rstrip('\n')
    ml = load(media_p) if A.kind != 'element' else None
    if A.kind != 'element' and ml is None: sys.exit(f'no media list {rel(media_p)} (give --media-list)')
    tm = load(tm_p)
    params = load(A.params) if A.params else None
    if A.params and params is None: sys.exit(f'no such file: {A.params}')
    if tm is None and not params: sys.exit(f'no take-medias file {rel(tm_p)} and no --params: the media ids sent are unknown')
    h = load(os.path.join(film, 'higgsfield.json'), {})
    reg = load(registry_path(film), {})
    by_id = {}
    for f, e in reg.items():
        mid = e.get('media_id') if isinstance(e, dict) else e
        if mid: by_id.setdefault(mid, f)
    for mid, f in generated_ids(film).items(): by_id.setdefault(mid, f)

    # the prompt
    if params is not None and isinstance(params.get('prompt'), str):
        text = params['prompt']
        same = text.rstrip('\n') == file_text
        if not same: diffs.append(f'the prompt sent differs from {rel(prompt_p)}')
    else:
        text, same = file_text, True

    # the settings
    if params is not None:
        model = params.get('model')
        settings = {k: params.get(k) for k in SETTING_KEYS if k in params or k == 'seed'}
        settings_from = 'the generate_video arguments as sent'
        mset = (ml or {}).get('settings') or {}
        for k in ('mode', 'aspect_ratio', 'resolution', 'duration', 'draft', 'generate_audio'):
            if k in mset and k in params and mset[k] != params[k]:
                diffs.append(f'{k}: {params[k]!r} sent, {mset[k]!r} in the media list')
    else:
        mset = dict((ml or {}).get('settings') or {})
        model = mset.pop('model', 'seedance_2_5')
        folders = (h.get('folders') or {})
        fid = folders.get('cast') if A.kind == 'element' else (folders.get('generations') or {}).get(gid)
        settings = {**{k: mset.get(k) for k in ('mode', 'aspect_ratio', 'resolution', 'duration', 'draft', 'generate_audio')},
                    'seed': None, **STEP7, **({'folder_id': fid} if fid else {})}
        settings_from = 'the files and step 7'
    if A.seed is not None:
        if settings.get('seed') not in (None, A.seed): diffs.append(f'seed: {settings["seed"]} in the arguments, {A.seed} given')
        settings['seed'] = A.seed

    # the references, in the order sent
    sent = params.get('medias') if params is not None and params.get('medias') is not None else tm
    if params is not None and tm is not None and params.get('medias') is not None and params['medias'] != tm:
        diffs.append(f'the medias sent differ from {rel(tm_p)}')
    entries = (ml or {}).get('media') or []
    if ml is not None and len(entries) != len(sent):
        diffs.append(f'{len(sent)} references sent, {len(entries)} in the media list')
    refs, per_kind = [], {}
    for i, m in enumerate(sent):
        role, mid = m.get('role'), m.get('value')
        kind = ROLE_KIND.get(role, (role or '?').split('_')[0].upper())
        per_kind[kind] = per_kind.get(kind, 0) + 1
        e = entries[i] if i < len(entries) else {}
        f = e.get('file')
        if e and e.get('role') and e['role'] != role:
            diffs.append(f'reference {i + 1}: sent as {role}, the media list says {e["role"]}')
        listed = None
        if f:
            re_ = reg.get(f); rid = re_.get('media_id') if isinstance(re_, dict) else re_
            if rid and rid != mid:
                owner = by_id.get(mid)
                diffs.append(f'reference {i + 1} ({e.get("tag")}): media id {mid} is not the registry\'s for {f}' + (f' (it is {owner}\'s)' if owner else ''))
                if owner: f, listed = owner, f       # the file the id was uploaded from is what was sent
        else:
            f = by_id.get(mid)
        n = e.get('n') or per_kind[kind]
        r = {'order': i + 1, 'role': role, 'kind': kind, 'n': n, 'label': f'{kind} REFERENCE {n}', 'tag': e.get('tag'),
             'media_id': mid, 'file': f}
        if listed: r['listed_file'] = listed
        for k in ('view', 'page'):
            if k in e: r[k] = e[k]
        ent = reg.get(f) if f else None
        if isinstance(ent, dict) and ent.get('uploaded'): r['uploaded'] = ent['uploaded']
        if not f: diffs.append(f'reference {i + 1}: media id {mid} is not in the upload registry')
        refs.append(r)

    # the layout the take was made from
    layout = None
    if ml is not None:
        pt, sb = ml.get('previz_take'), ml.get('storyboard')
        layout = {'previz_take': pt, 'previz_take_number': int(re.search(r'take-(\d+)', pt).group(1)) if pt and re.search(r'take-(\d+)', pt) else None,
                  'storyboard': sb, 'storyboard_version': (re.search(r'/(v\d+)/?$', sb) or [None, None])[1] if sb else None}

    sp = spend_row(film, A.job)
    if not sp['row']: diffs.append('no spend.md row with this job id yet (step 8 writes it at submission)')
    now = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + 'Z'
    rec = {
        'about': 'What was sent to the model for this take, written at submission (Flow v3.5 - 7 Takes, step 8).',
        'written_by': 'tools/takes/record_sent.py', 'written': now,
        'take': stem, 'kind': A.kind, 'id': gid, 'take_number': A.take,
        'job_id': A.job, 'submitted': A.submitted or now,
        'model': model, 'settings': settings, 'settings_from': settings_from,
        'prompt': {'file': rel(prompt_p), 'version': v, 'text': text, 'sha1': hashlib.sha1(text.encode('utf-8')).hexdigest(),
                   'chars': len(text), 'same_as_file': same},
        'references': refs, **({'holds': read_holds(film, A.holds, A.kind)} if A.holds else {}), 'layout': layout,
        'lists': {'media_list': rel(media_p) if ml is not None else None, 'take_medias': rel(tm_p) if tm is not None else None},
        'spend': sp, 'differences': diffs,
    }
    found = []
    rec = scrub(rec, found)
    if found: print(f'warning: {len(found)} link(s) found and removed from the record')
    return film, folder, stem, rec


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    ap.add_argument('film')
    ap.add_argument('--kind', default='take', choices=['take', 'pickup', 'element'])
    ap.add_argument('--id', required=True, help='S3, S2.1, FIX-door-S4 (or door-S4) or C01')
    ap.add_argument('--take', required=True, type=int)
    ap.add_argument('--backend', default='higgsfield', choices=film_video.BACKENDS,
                    help='higgsfield (the default) or blender: a local render, recorded from its settings file')
    ap.add_argument('--version', help='the prompt version sent: v8 (or 8); needed for a Higgsfield take')
    ap.add_argument('--job', required=True, help='the job id generate_video returned (a Blender take: its UUID v4)')
    ap.add_argument('--params', help='the generate_video arguments exactly as sent, saved to a file')
    ap.add_argument('--seed', type=int)
    ap.add_argument('--prompt'); ap.add_argument('--media-list'); ap.add_argument('--take-medias')
    ap.add_argument('--submitted', help='when it was submitted, ISO time (default: now)')
    ap.add_argument('--settings', help='a Blender take: the render\'s settings file (take.py writes it)')
    ap.add_argument('--holds', help='a JSON file: what the take is meant to hold, for a take not made from its scene\'s plan')
    ap.add_argument('--dry-run', action='store_true', help='print the record; write nothing')
    A = ap.parse_args()
    if A.backend == 'higgsfield' and not A.version: ap.error('the following arguments are required: --version')
    if A.backend == 'blender': refuse(blender_args(A))
    elif not re.fullmatch(r'[A-Za-z0-9-]{6,}', A.job.strip()): sys.exit(f'--job does not look like a job id: {A.job!r}')
    A.job = A.job.strip()
    film, folder, stem, rec = build_blender(A) if A.backend == 'blender' else build(A)
    out = os.path.join(folder, f'{stem}-sent.json')
    jobid = os.path.join(folder, f'{stem}.jobid')
    shown = os.path.relpath(out, film)
    blank = [r['label'] for r in rec['references'] if not r.get('file')]
    blank_msg = (f'{len(blank)} of {len(rec["references"])} inputs have no file, so the take\'s page in the app would show '
                 f'them empty: {", ".join(blank)}. Give a media list naming each file (--media-list), or add the id to the '
                 f'upload registry, and run it again.') if blank else ''
    if A.dry_run:
        print(json.dumps(rec, indent=1, ensure_ascii=False)); print(f'dry run: would write {shown}')
        if blank: print('WARNING: ' + blank_msg + ' (a real run writes nothing then)')
        return
    if blank:
        print('refused: ' + blank_msg + ' Nothing written.', file=sys.stderr)
        sys.exit(2)
    if os.path.exists(jobid) and open(jobid).read().strip() != A.job:
        sys.exit(f'{os.path.relpath(jobid, film)} holds another job ({open(jobid).read().strip()}); is --take right? nothing written')
    if os.path.exists(out):
        old = load(out)
        keep = lambda r: {k: v for k, v in r.items() if k not in ('written', 'submitted')}
        if keep(old) == keep(rec):
            print(f'{shown} is there already with the same content'); return
        sys.exit(f'{shown} exists with other content: a record is never written over (is --take right?)')
    os.makedirs(folder, exist_ok=True)
    tmp = out + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        # a Blender take's settings are refused when not finite; a Higgsfield record is written as it always was
        json.dump(rec, f, indent=1, ensure_ascii=False, allow_nan=A.backend == 'higgsfield'); f.write('\n')
    os.replace(tmp, out)
    if not os.path.exists(jobid):
        with open(jobid, 'w') as f: f.write(A.job + '\n')
    s = rec['settings']
    if A.backend == 'blender':
        print(f'wrote {shown}: blender {s["engine"]}, {s["resolution"]}, {s["aspect_ratio"]}, {s["fps"]} fps, {s["duration"]} s, '
              f'{s["samples"]} samples, style {s["style"]["id"]} v{s["style"]["version"]}, {len(s["cast"])} cast; '
              f'prompt ({rec["prompt"]["chars"]} chars); from {rec["settings_from"]}')
    else:
        print(f'wrote {shown}: {rec["model"]} {s.get("mode")}, {s.get("aspect_ratio")}, {s.get("resolution")}'
              f'{" draft" if s.get("draft") else ""}, {s.get("duration")} s, audio {"on" if s.get("generate_audio") else "off"}, '
              f'seed {s.get("seed")}; prompt {rec["prompt"]["version"]} ({rec["prompt"]["chars"]} chars); {len(rec["references"])} references; '
              f'from {rec["settings_from"]}')
    for d in rec['differences']:
        print('  note:', d)


if __name__ == '__main__':
    main()
