"""The studio's fal.ai client: every paid generation (3D models, paid rigs, voices, concept pictures) goes through it, with
one FAL_KEY.

It prices a job, puts its quote on a card, checks the film's € budget, uploads the job's film files, submits it to fal's
queue, polls it, downloads the result, and writes the spend.md row and a receipt whose fields are a model's `generated`
provenance. The catalogue of endpoints is tools/fal/endpoints.json (facts); which are on, the defaults, the cap and
whether a covered job asks are settings in .env.local. The CLI is tools/fal/fal.py; the rules are tools/fal/README.md.

    Settings
    setting(name) -> str | None                 the app's .env.local ($HARNESS_APP's, else <studio>/..), fresh; else os.environ
    key() -> str | None                          FAL_KEY: os.environ, else .env.local (never printed, never in a record)
    catalogue() -> dict, catalogue_problems(cat) -> [str]   endpoints.json, and every problem in it
    settings() -> {key_set, endpoints, on, defaults, budget_eur, budget_from, eur_per_usd, rate_checked, ask, warnings}
                                                 (a list endpoint is on with its parent, parent(id), and no default)
    endpoint(id, s=None) -> dict                 a usable endpoint (its id in "id"); FalError when unknown, off or blocked
    Budget
    brief_budget(markdown) -> (eur or None, [warnings])     the brief's "- fal budget: €10" line
    cap(film) -> (eur, source, [warnings])       brief, setting or default
    spent(film) -> (eur, rows_without_eur)       the film's fal.ai rows in spend.md
    Price
    item_eur(usd, rate), items_eur(per_item_usd, rate, items=None)   € per request, rounded as its row; their sum
    eur_amount(x)                                € kept to four places
    price(endpoint, items, s=None, film=None) -> {usd, eur, per_item_usd, per_item_units, source, checked, unit, unit_usd, old}
                                                 per request, or per characters or minute (the catalogue's price "by"; a
                                                 minute is counted on the film's WAV file)
    Quotes
    quote(film, endpoint, items, for_, kind, what, stage, label=None, go=None, at=None, dry_run=False, note=None,
          pending_eur=0, pending_from='batch') -> dict   pending_eur: the batch's earlier quotes (or the film's open ones,
                                                 pending_from 'open'), not run yet, count against the cap
    quote_line(q) -> str                         the line a quote prints
    is_bench(film) -> bool                      a library model's bench: every job there waits for its card's go, --go or not
    is_file(v), film_file(film, rel) -> rel      a film file in an input; its film-relative path, or FalError (outside, missing)
    dig(obj, path), put(obj, path, value)        a value at a dotted input or result key ("voice_setting.voice_id"; dig
                                                 reads a number as a list's index, "images.0", and * as each item's,
                                                 "animations.*.action_id")
    load_quote(film, qid) -> dict, gate(film, qid) -> dict   (gate raises Waiting or Closed)
    quotes(film) -> [dict], open_quotes(film) -> [(quote, eur)], open_eur(film) -> eur   the film's quotes; those not run
                                                 yet, card not closed, and their € (the paid rigs count them against
                                                 the cap: rig_meshy.py, rig_hyper3d.py)
    save_quote(film, q)                          a quote written back (a tool's own key on it: rig_meshy.py's retried_by)
    run(film, qid, out_dir, name, timeout=900, read=None) -> [receipt]   read(item, path) -> bytes: what is sent of a
                                                 person's own recording, or Changed; the catalogue's "keep" result keys in its "result"
    settle(film) -> (settled, not_billed)
    Transport
    upload(path, key, private=False, data=None) -> url, submit(endpoint, input, key, private=False) -> job, wait(job, key, deadline) -> result,
    remove(url, key) -> bool, download(file_obj, dest), billing(job_ids, start, key) -> {job_id: usd}
    Spend
    add_row(film, row), set_cost(film, job_id, cell) -> bool, money(x), eur(x)
    Words
    redact(text), scrub(text)                    the key and any *KEY*= value out; links out ("<link removed>")
    Errors
    exit_on_error(fn, refusals=())               a command's errors as words and exit codes, never a traceback
    FalError (exit 1), NoFilm (2), Waiting and Closed (3), NoKey (4), StillRunning (5), NoBalance (6),
    SentUnknown and NetError (1)
Standard library only (urllib). Tested by tools/fal/test_fal.py against tools/fal/standin.py, never the real fal."""
import contextlib, datetime, fcntl, hashlib, http.client, json, mimetypes, os, re, secrets, sys, time, urllib.error, urllib.parse, urllib.request, wave

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
STUDIO = os.path.dirname(TOOLS)
APP = os.path.dirname(STUDIO)                       # the app's folder, when the studio is its studio/
sys.path.insert(0, os.path.join(TOOLS, 'blender'))
sys.path.insert(0, os.path.join(TOOLS, 'lib'))
import film_video, style as styles
from filehash import sha1
from schema import day

CATALOGUE = os.path.join(HERE, 'endpoints.json')
HOSTS = {'queue': 'https://queue.fal.run', 'api': 'https://api.fal.ai', 'rest': 'https://rest.fal.ai'}
TEST_URL = re.compile(r'^http://(?:127\.0\.0\.1|localhost):\d{1,5}$')
KINDS = ('3d-text', '3d-image', 'rig', 'image', 'voice', 'voice-clone', 'voice-change', 'sfx',
         'list')                                    # list: free, read, never quoted
CHANGE = 'voice-change'                             # a person's own recording is sent, spoken again in another voice: _private
ASKS = ('uncovered', 'always')                      # HARNESS_FAL_ASK: a covered job runs, or every job waits
DEFAULT_SETTINGS = {'3d-text': 'HARNESS_FAL_DEFAULT_3D_TEXT', '3d-image': 'HARNESS_FAL_DEFAULT_3D_IMAGE',
                    'image': 'HARNESS_FAL_DEFAULT_IMAGE', 'voice': 'HARNESS_FAL_DEFAULT_VOICE'}
TOP_KEYS = ('_about', 'default_budget_eur', 'default_ask', 'eur_per_usd', 'endpoints')
RATE_KEYS = ('rate', 'checked', 'source')
ENDPOINT_KEYS = ('label', 'kind', 'on', 'default_for', 'blocked', 'fields', 'style_fields', 'defaults', 'output', 'ext',
                 'turn', 'characters', 'price', 'keep')
STYLE_ROLES = ('faces', 'avoid')                    # style_fields: the style's poly_budget and its avoid words
FACES_KEYS = ('key', 'min', 'max')
PRICE_KEYS = ('usd', 'unit', 'by', 'priced_as', 'also', 'note', 'checked', 'page')
FEED_PLACES = ('story', 'loc', 'views', 'previz', 'faces', 'clothing', 'sheet', 'voices', 'elements', 'scenes', 'edit',
               'finish', 'sound', 'release')        # the app's FEED_PLACES (src/server/types.ts)
SECTION = 'Paid jobs on fal.ai'
ROLE_WORDS = {'image': 'the picture', 'model': 'the model', 'voice': 'the voice', 'text': 'the words',
              'reference': 'the voice to copy', 'audio': 'the recording'}
PER_CHARACTERS = re.compile(r'^\s*(\d+)?\s*(k)?\s*characters?\s*$', re.I)   # a price unit by the text's length: "1000 characters"
PER_MINUTE = re.compile(r'^\s*(?:1\s*)?minutes?\s*$', re.I)           # or by the recording's: "minute"
EXPIRED = 'expired'                                 # a private job's result that was not fetched in that time
PRIVATE_LIFE = 3600                                 # s: how long fal keeps what goes up and comes back in a private job
PLACEHOLDER = 'https://example.com/placeholder'     # a film file as the estimate sees it (never sent to a job)
OLD_DAYS = 90
NUMBER = re.compile(r'^\d+(?:\.\d+)?$')
BRIEF_LINE = re.compile(r'^[ \t>*-]*fal budget\**[ \t]*:[ \t*]*(?:€[ \t]*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)[ \t]*(?:€|EUR))',
                        re.I | re.M)
ANY_BRIEF_LINE = re.compile(r'^[ \t>*-]*fal budget\b[^\n]*', re.I | re.M)
SPEND_DAY = re.compile(r'^\d{4}-\d\d-\d\d')
MAX_ITEMS = 20                                      # the estimate API's limit, and a batch's
TIMEOUT, DOWNLOAD_TIMEOUT, DOWNLOAD_MAX = 30, 120, 500 * 1024 * 1024
SUBMIT_WAITS = (1, 2, 4)
UNKNOWN_JOB = 'unknown: check fal.ai › Requests'   # the job id cell of a submission whose answer was lost
NO_TABLE = 'spend.md has no spend table (a table with "date" and "cost"); add its header from templates/spend.md'
NO_KEY = 'FAL_KEY is not set: add FAL_KEY=… to .env.local in the harness folder (fal.ai › API keys)'
NO_BALANCE = 'fal balance is used up: top up at fal.ai › Billing'
EXHAUSTED = re.compile(r'exhausted balance', re.I)    # fal's words for an account with no balance left


class FalError(Exception):
    """A refusal or a failure, in words; exit 1."""
    code = 1


class NoFilm(FalError):
    code = 2


class Waiting(FalError):
    code = 3


class Closed(FalError):
    code = 3


class NoKey(FalError):
    code = 4


class StillRunning(FalError):
    code = 5


class NoBalance(FalError):
    """fal locked the account: its balance is used up. The key is fine; nothing is retried."""
    code = 6


class Changed(FalError):
    """A file that is not the one that was quoted any more: that item is not sent, the others are."""


class Gone(FalError):
    """A result that fal no longer has."""


class SentUnknown(FalError):
    """A submission that may have reached fal: never sent again."""


def exit_on_error(fn, refusals=()):
    """fn() for a command line: a FalError prints its words, scrubbed, and exits with its code; refusals are more
    (exception class, exit code) pairs said the same way; anything else exits 1 with its type and words, never a
    traceback (it could hold a link). fal.py, generate.py and fal_tts.py end with it."""
    try:
        return fn()
    except FalError as e:
        print(scrub(e), file=sys.stderr)
        sys.exit(e.code)
    except Exception as e:                          # noqa: BLE001
        code = next((c for cls, c in refusals if isinstance(e, cls)), None)
        print(scrub(e if code is not None else f'{type(e).__name__}: {e}'), file=sys.stderr)
        sys.exit(1 if code is None else code)


# ---- settings

def _env_file():
    app = os.environ.get('HARNESS_APP')
    return os.path.join(app if app else APP, '.env.local')


def _from_file(name, path):
    """The last NAME= line of an .env file, quotes stripped (the app's accounts.ts rule)."""
    try:
        with open(path, encoding='utf-8') as fh:
            text = fh.read()
    except OSError:
        return None
    found = None
    line = re.compile(rf'^\s*(?:export\s+)?{re.escape(name)}\s*=(.*)$')
    for raw in text.split('\n'):
        m = line.match(raw)
        if m:
            v = m.group(1).strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'':
                v = v[1:-1]
            found = v
    return found


def _value(v):
    return v.strip() if v and v.strip() else None


def setting(name):
    """A setting as the app reads it (src/server/envLocal.ts): the app's .env.local, read fresh at each use (a change
    needs no restart), else the environment. Empty is unset."""
    v = _from_file(name, _env_file())
    return _value(os.environ.get(name) if v is None else v)


def key():
    """FAL_KEY: the environment first (a person in a terminal who exported it), else the app's .env.local."""
    return _value(os.environ.get('FAL_KEY')) or setting('FAL_KEY')


def redact(text):
    """The key's value, and any NAME_KEY=… or Key … value, out of a text."""
    text = str(text)
    k = key()
    if k:
        text = text.replace(k, '[redacted]')
    text = re.sub(r'\b([A-Z0-9_]*(?:KEY|TOKEN|SECRET)[A-Z0-9_]*)(["\']?\s*[:=]\s*["\']?)([^\s"\'&,;]{6,})', r'\1\2[redacted]', text)
    return re.sub(r'\bKey\s+[A-Za-z0-9._:~+/=-]{12,}', 'Key [redacted]', text)


def scrub(text):
    """redact(), and every link turned into "<link removed>"."""
    return re.sub(r'\b(?:https?|wss?)://[^\s"\'<>)\]]+', '<link removed>', redact(text))


def catalogue(path=None):
    path = path or CATALOGUE
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except ValueError as e:
        raise FalError(f'{os.path.relpath(path, STUDIO)}: not valid JSON ({e})')
    except OSError as e:
        raise FalError(f'{path}: cannot be read ({e.strerror})')


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def catalogue_problems(cat):
    """Every problem of the catalogue, one line each; [] for a good one."""
    if not isinstance(cat, dict):
        return ['not a catalogue: a JSON object is wanted']
    out = [f'{k}: not a catalogue key' for k in cat if k not in TOP_KEYS]
    if not (_num(cat.get('default_budget_eur')) and cat['default_budget_eur'] > 0):
        out.append('default_budget_eur: a number above 0 is wanted')
    if cat.get('default_ask') not in ASKS:
        out.append(f'default_ask: {" or ".join(ASKS)} is wanted')
    rate = cat.get('eur_per_usd')
    if not isinstance(rate, dict):
        out.append('eur_per_usd: missing ({rate, checked, source})')
    else:
        out += [f'eur_per_usd.{k}: not a key of the rate' for k in rate if k not in RATE_KEYS]
        if not (_num(rate.get('rate')) and rate['rate'] > 0):
            out.append('eur_per_usd.rate: a number above 0 is wanted')
        if not day(rate.get('checked')):
            out.append('eur_per_usd.checked: the day the rate was read, YYYY-MM-DD')
    eps = cat.get('endpoints')
    if not isinstance(eps, dict) or not eps:
        return out + ['endpoints: missing (an object of endpoint ids)']
    defaults = {}
    for eid, e in eps.items():
        at = f'endpoints.{eid}'
        if not styles.GENERATOR.match(eid):
            out.append(f'{at}: not an endpoint id (lower case, owner/model, more /parts allowed)')
        if not isinstance(e, dict):
            out.append(f'{at}: an object is wanted')
            continue
        out += [f'{at}.{k}: not a key of an endpoint' for k in e if k not in ENDPOINT_KEYS]
        out += [f'{at}.{k}: missing' for k in ('label', 'kind', 'fields', 'output') if k not in e]
        if 'label' in e and not (isinstance(e['label'], str) and 0 < len(e['label']) <= 60):
            out.append(f'{at}.label: a name of 1 to 60 characters')
        if 'kind' in e and e['kind'] not in KINDS:
            out.append(f'{at}.kind: one of {", ".join(KINDS)}')
        if 'fields' in e and not (isinstance(e['fields'], dict) and e['fields']
                                  and all(isinstance(v, str) and v for v in e['fields'].values())):
            out.append(f'{at}.fields: an object of role names to the endpoint\'s input keys')
        if 'defaults' in e and not isinstance(e['defaults'], dict):
            out.append(f'{at}.defaults: an object of input keys and values')
        if 'output' in e and not (isinstance(e['output'], str) and e['output']):
            out.append(f'{at}.output: the result key of the file (a dotted path allowed)')
        if 'ext' in e and not (isinstance(e['ext'], str) and re.fullmatch(r'\.[a-z0-9]{1,8}', e['ext'])):
            out.append(f'{at}.ext: a file extension such as .glb')
        if 'turn' in e and not (e.get('kind') in ('3d-text', '3d-image') and _num(e['turn']) and -180 < e['turn'] <= 180):
            out.append(f'{at}.turn: degrees about Z, above -180 and up to 180, on a 3d-text or 3d-image endpoint')
        if 'characters' in e and not (e.get('kind') in ('3d-text', '3d-image') and isinstance(e['characters'], bool)):
            out.append(f'{at}.characters: true or false, on a 3d-text or 3d-image endpoint')
        if 'on' in e and not isinstance(e['on'], bool):
            out.append(f'{at}.on: true or false')
        if 'blocked' in e and not (isinstance(e['blocked'], str) and e['blocked']):
            out.append(f'{at}.blocked: the reason, in words')
        p = e.get('price')
        if p is not None:
            if not isinstance(p, dict):
                out.append(f'{at}.price: an object')
            else:
                out += [f'{at}.price.{k}: not a key of a price' for k in p if k not in PRICE_KEYS]
                if not (_num(p.get('usd')) and p['usd'] >= 0):
                    out.append(f'{at}.price.usd: a number of 0 or more')
                if not day(p.get('checked')):
                    out.append(f'{at}.price.checked: the day the price was read on fal.ai, YYYY-MM-DD')
                if 'by' in p and p['by'] not in (e.get('fields') or {}):
                    out.append(f'{at}.price.by: a role in fields (the input the price counts the characters of)')
                if 'priced_as' in p and not (isinstance(p['priced_as'], dict) and p['priced_as']):
                    out.append(f'{at}.price.priced_as: an object of the input keys and values the price is for')
                if 'also' in p and not (isinstance(p['also'], list) and p['also'] and 'priced_as' in p and all(
                        isinstance(a, dict) and set(a) == {'usd', 'priced_as'} and _num(a['usd']) and a['usd'] >= 0
                        and isinstance(a['priced_as'], dict) and a['priced_as'] for a in p['also'])):
                    out.append(f'{at}.price.also: a list of {{"usd", "priced_as"}}, the price for other inputs, beside a priced_as')
                if ('by' in p) != _by_length(p.get('unit', '')):
                    out.append(f'{at}.price: a unit of characters ("1000 characters") or "minute" goes with by, and by with it')
        out += _style_fields_problems(at, e.get('style_fields'))
        if 'keep' in e and not (isinstance(e['keep'], list) and all(isinstance(k, str) and k for k in e['keep'])):
            out.append(f'{at}.keep: a list of result keys to keep in the receipt (a dotted path allowed, * for each item of a list)')
        d = e.get('default_for')
        if d is not None:
            if d != e.get('kind'):
                out.append(f'{at}.default_for: its own kind ({e.get("kind")}) is wanted')
            if e.get('blocked') or not e.get('on'):
                out.append(f'{at}.default_for: a blocked or off endpoint cannot be a default')
            defaults.setdefault(d, []).append(eid)
    out += [f'default_for {k}: more than one ({", ".join(v)})' for k, v in defaults.items() if len(v) > 1]
    return out


def _style_fields_problems(at, sf):
    """The problems of an endpoint's style_fields: {"faces": {"key", "min", "max"}, "avoid": "<input key>"}."""
    if sf is None:
        return []
    at = f'{at}.style_fields'
    if not isinstance(sf, dict):
        return [f'{at}: an object of {" and ".join(STYLE_ROLES)} to the endpoint\'s input keys']
    out = [f'{at}.{k}: not a style role ({", ".join(STYLE_ROLES)})' for k in sf if k not in STYLE_ROLES]
    if 'avoid' in sf and not (isinstance(sf['avoid'], str) and sf['avoid']):
        out.append(f'{at}.avoid: the input key the style\'s avoid words go to')
    f = sf.get('faces')
    if f is not None:
        if not (isinstance(f, dict) and isinstance(f.get('key'), str) and f['key']):
            return out + [f'{at}.faces: {{"key": "<input key>", "min": n, "max": n}} (min and max optional)']
        out += [f'{at}.faces.{k}: not a key of faces' for k in f if k not in FACES_KEYS]
        out += [f'{at}.faces.{k}: a number above 0' for k in ('min', 'max') if k in f and not (_num(f[k]) and f[k] > 0)]
        if _num(f.get('min')) and _num(f.get('max')) and f['min'] > f['max']:
            out.append(f'{at}.faces: min is above max')
    return out


def money(x):
    """A € or $ amount as said: whole numbers plain (40), else two places (0.30); under a cent, its digits."""
    if x == int(x):
        return str(int(x))
    return f'{x:.2f}' if x >= 0.01 else f'{x:.6f}'.rstrip('0')


def cents(x):
    """Always with at least two places: 0.30, 40.00 (a price or a sum on a card or a row); a part of a cent keeps its
    digits, to six places (0.012, 0.0045)."""
    whole, _, part = f'{x:.6f}'.rstrip('0').partition('.')
    return f'{whole}.{part.ljust(2, "0")}'


def parent(eid):
    """The endpoint an endpoint's id is under (hyper3d/rigging for hyper3d/rigging/animations), or None for owner/model"""
    return eid.rsplit('/', 1)[0] if eid.count('/') > 1 else None


def settings():
    """The fal settings as they apply now, with a warning for every bad value (the app's Settings row says the same)."""
    cat = catalogue()
    eps = cat.get('endpoints', {})
    warnings = []
    usable = lambda eid: eid in eps and not eps[eid].get('blocked')
    raw = setting('HARNESS_FAL_ENDPOINTS')
    on = [eid for eid, e in eps.items() if e.get('on') and not e.get('blocked')]
    if raw:
        named = []
        for eid in [x.strip() for x in raw.split(',') if x.strip()]:
            if eid not in eps:
                warnings.append(f'HARNESS_FAL_ENDPOINTS: "{eid}" is not in the catalogue (studio/tools/fal/endpoints.json); left out')
            elif eps[eid].get('blocked'):
                warnings.append(f'HARNESS_FAL_ENDPOINTS: {eid} stays off: {eps[eid]["blocked"]}')
            elif eid not in named:
                named.append(eid)
        if named:
            on = named
        else:
            warnings.append('HARNESS_FAL_ENDPOINTS: names no endpoint that can be used; the catalogue\'s are on')
    on += [eid for eid, e in eps.items() if e.get('kind') == 'list' and not e.get('blocked') and eid not in on
           and parent(eid) in on]                    # a list is on with the endpoint it lists for (Hyper3D's clips)
    defaults = {'list': None}                        # a list is no kind's default: it is read, never chosen
    for kind in (k for k in KINDS if k != 'list'):
        cat_default = next((eid for eid in on if eps[eid].get('default_for') == kind), None)
        defaults[kind] = cat_default or next((eid for eid in on if eps[eid].get('kind') == kind), None)
    for kind, name in DEFAULT_SETTINGS.items():
        v = setting(name)
        if not v:
            continue
        fallback = f'{defaults[kind]} is the default' if defaults[kind] else 'there is no default'
        if v not in eps:
            warnings.append(f'{name}: "{v}" is not in the catalogue; {fallback}')
        elif not usable(v):
            warnings.append(f'{name}: {v} stays off: {eps[v]["blocked"]}; {fallback}')
        elif eps[v].get('kind') != kind:
            warnings.append(f'{name}: {v} is not {"an" if kind[0] in "aeiou" else "a"} {kind} endpoint; {fallback}')
        elif v not in on:
            warnings.append(f'{name}: {v} is not on (HARNESS_FAL_ENDPOINTS); {fallback}')
        else:
            defaults[kind] = v
    budget, budget_from = cat.get('default_budget_eur', 10), 'default'
    v = setting('HARNESS_FAL_BUDGET_EUR')
    if v:
        if NUMBER.match(v) and float(v) > 0:
            budget, budget_from = float(v), 'setting'
        else:
            warnings.append(f'HARNESS_FAL_BUDGET_EUR: "{v}" is not a number above 0; €{money(budget)} a film applies')
    rate = cat.get('eur_per_usd', {})
    eur_per_usd, rate_checked = rate.get('rate', 1), rate.get('checked', '')
    v = setting('HARNESS_FAL_EUR_PER_USD')
    if v:
        if NUMBER.match(v) and float(v) > 0:
            eur_per_usd, rate_checked = float(v), 'HARNESS_FAL_EUR_PER_USD'
        else:
            warnings.append(f'HARNESS_FAL_EUR_PER_USD: "{v}" is not a number above 0; {eur_per_usd} ({rate_checked}) applies')
    ask = cat.get('default_ask', 'uncovered')
    v = setting('HARNESS_FAL_ASK')
    if v:
        if v in ASKS:
            ask = v
        else:
            warnings.append(f'HARNESS_FAL_ASK: "{v}" is not {" or ".join(ASKS)}; {ask} applies')
    return {'key_set': bool(key()), 'endpoints': eps, 'on': on, 'defaults': defaults, 'budget_eur': budget,
            'budget_from': budget_from, 'eur_per_usd': eur_per_usd, 'rate_checked': rate_checked, 'ask': ask,
            'warnings': warnings}


def endpoint(eid, s=None):
    """The endpoint's catalogue entry with its id, when it may be used now; FalError when unknown, blocked or off."""
    s = s or settings()
    e = s['endpoints'].get(eid)
    if e is None:
        raise FalError(f'{eid} is not a fal endpoint the studio knows (tools/fal/endpoints.json)')
    if e.get('blocked'):
        raise FalError(f'{eid} cannot be used: {e["blocked"]}')
    if eid not in s['on']:
        raise FalError(f'{eid} is off: name it in HARNESS_FAL_ENDPOINTS in .env.local')
    return {**e, 'id': eid}


# ---- budget

def brief_budget(markdown):
    """The brief's cap in € and the warnings: the first "fal budget" line that reads counts."""
    good = list(BRIEF_LINE.finditer(markdown))
    starts = {m.start() for m in good}
    warnings = [f'fal budget: "{m.group(0).strip()}" does not read as "- fal budget: €10"; the setting applies'
                for m in ANY_BRIEF_LINE.finditer(markdown) if m.start() not in starts]
    if len(good) > 1:
        warnings.append('fal budget: more than one line; the first one counts')
    if not good:
        return None, warnings
    return float(good[0].group(1) or good[0].group(2)), warnings


def cap(film, s=None):
    """The film's cap in €, where it comes from (brief, setting or default) and the brief's warnings."""
    s = s or settings()
    found = film_video.read_film(film)
    if found:
        eur_cap, warnings = brief_budget(found[1])
        name = os.path.basename(found[0])
        warnings = [f'{name}: {w}' for w in warnings]
        if eur_cap is not None:
            return eur_cap, 'brief', warnings
        return s['budget_eur'], s['budget_from'], warnings
    return s['budget_eur'], s['budget_from'], []


def _cells(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]


def _spend_path(film):
    p = os.path.join(film, 'spend.md')
    if not os.path.isfile(p):
        raise NoFilm(f'{film}: no spend.md (start the film with tools/film/new_film.py)')
    return p


def _spend_table(lines):
    """The film's spend table (the first whose header has date and cost, as the app's spend.ts reads it):
    (header cells, header index, index of its last line)."""
    for i in range(len(lines) - 1):
        if not lines[i].lstrip().startswith('|') or not re.match(r'^\s*\|[\s:|-]+\|\s*$', lines[i + 1]):
            continue
        head = [c.lower() for c in _cells(lines[i])]
        if 'date' in head and 'cost' in head:
            end = i + 1
            while end + 1 < len(lines) and lines[end + 1].lstrip().startswith('|'):
                end += 1
            return head, i, end
    return None


def _fal_rows(film):
    """Every fal.ai row of the spend table: (line index, {column: cell})."""
    with open(_spend_path(film), encoding='utf-8') as fh:
        lines = fh.read().split('\n')
    t = _spend_table(lines)
    if not t:
        return lines, None, []
    head, i, end = t
    rows = []
    for j in range(i + 2, end + 1):
        row = dict(zip(head, _cells(lines[j])))
        if SPEND_DAY.match(row.get('date', '')) and row.get('service', '').startswith('fal.ai'):
            rows.append((j, row))
    return lines, t, rows


def spent(film, s=None):
    """The film's fal spend in €: each row's bracketed (€x), else its $ at today's rate (counted as rows without €)."""
    s = s or settings()
    total, without = 0.0, 0
    for _, row in _fal_rows(film)[2]:
        cell = row.get('cost', '')
        e = re.search(r'\(€\s*(\d+(?:\.\d+)?)\)', cell)
        d = re.search(r'\$\s*(\d+(?:\.\d+)?)', cell)
        if e:
            total += float(e.group(1))
        elif d and float(d.group(1)) > 0:
            total += item_eur(float(d.group(1)), s['eur_per_usd'])
            without += 1
    return round(total, 6), without


def _write_text(path, text):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        fh.write(text)
    os.replace(tmp, path)


def _cell(v):
    return str(v).replace('|', '/').replace('\n', ' ').strip()


def add_row(film, row):
    """One row after the last row of the film's spend table; row maps the header's names to cells."""
    p = _spend_path(film)
    lines, t, _ = _fal_rows(film)
    if not t:
        raise FalError(NO_TABLE)
    head, _, end = t
    lines.insert(end + 1, '| ' + ' | '.join(_cell(scrub(row.get(h, ''))) for h in head) + ' |')
    _write_text(p, '\n'.join(lines))


def set_cost(film, job_id, cell):
    """Rewrite the cost cell of the fal.ai row with this job id while it still says "about $"; True when it did."""
    lines, t, rows = _fal_rows(film)
    for j, row in rows:
        if job_id in row.get('job id', '') and row.get('cost', '').startswith('about $'):
            cells = _cells(lines[j])
            cells[t[0].index('cost')] = _cell(cell)
            lines[j] = '| ' + ' | '.join(cells) + ' |'
            _write_text(_spend_path(film), '\n'.join(lines))
            return True
    return False


# ---- transport

def _bases():
    """The fal hosts, or the stand-in's (HARNESS_FAL_TEST_URL, the tests only), and the stand-in's base."""
    test = _value(os.environ.get('HARNESS_FAL_TEST_URL'))   # the tests set it; never read from .env.local
    if not test:
        return dict(HOSTS), None
    t = test.rstrip('/')
    if not TEST_URL.match(t):
        raise FalError('HARNESS_FAL_TEST_URL must be the stand-in on 127.0.0.1 or localhost (http, with its port); refused')
    return {k: f'{t}/{k}' for k in HOSTS}, t


def _guard(url, keyed):
    """Refuse a request the client must never make: the key anywhere but fal's queue, API and REST hosts; anything but
    https; anything outside the stand-in while the tests run."""
    bases, test = _bases()
    if test and not url.startswith(test + '/'):
        raise FalError('refused: a request outside the stand-in while HARNESS_FAL_TEST_URL is set')
    if not test and not url.startswith('https://'):
        raise FalError('refused: a fal link that is not https')
    if keyed and not any(url.startswith(b + '/') for b in bases.values()):
        raise FalError('refused: the key goes to fal\'s queue, API and upload hosts only')


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None                                 # a keyed call is never followed elsewhere (the key would go too)


class NetError(FalError):
    """fal could not be reached, or the connection broke: refused says nothing was sent."""
    def __init__(self, cause):
        self.refused = isinstance(getattr(cause, 'reason', cause), ConnectionRefusedError)
        self.why = scrub(getattr(cause, 'reason', None) or cause) or type(cause).__name__
        super().__init__(f'fal could not be reached: {self.why}')


NET_ERRORS = (urllib.error.URLError, OSError, http.client.HTTPException)   # HTTPError is caught before them


class HttpError(FalError):
    def __init__(self, status, body):
        self.status, self.body = status, body
        super().__init__(f'fal answered {status}')


def _json(b):
    try:
        return json.loads(b or b'null')
    except ValueError:
        return None


def _call(method, url, key=None, body=None, data=None, ctype=None, timeout=TIMEOUT, headers=None):
    """One request: (status, bytes). The key goes only as "Authorization: Key …", only where _guard allows."""
    _guard(url, bool(key))
    if body is not None:
        data, ctype = json.dumps(body).encode(), 'application/json'
    req = urllib.request.Request(url, data=data, method=method)
    if key:
        req.add_header('Authorization', f'Key {key}')
    if ctype:
        req.add_header('Content-Type', ctype)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    handlers = [_NoRedirect()] if key or _bases()[1] else []
    if _bases()[1]:
        handlers.append(urllib.request.ProxyHandler({}))
    try:
        with urllib.request.build_opener(*handlers).open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        b = e.read()
        if 300 <= e.code < 400:
            raise FalError(f'refused: fal answered with a redirect ({e.code}), which is never followed'
                           + (' with the key' if key else ' while the tests run'))
        if key and EXHAUSTED.search(b.decode('utf-8', 'replace')):
            raise NoBalance(NO_BALANCE)
        if key and e.code in (401, 403):
            refused = NoKey(f'fal refused the key ({e.code}): check FAL_KEY in .env.local')
            refused.status = e.code
            raise refused
        raise HttpError(e.code, b)
    except NET_ERRORS as e:
        raise NetError(e)


def _private(submitting=False):
    """The headers of a job with a person's own recording: fal deletes what goes up and what comes back after PRIVATE_LIFE, and
    keeps no copy of the request in its history (90 days otherwise). An upload gets the life under both names: fal's docs have the
    first, its own clients send the second there."""
    life = json.dumps({'expiration_duration_seconds': PRIVATE_LIFE})
    return {'X-Fal-Object-Lifecycle-Preference': life, **({'X-Fal-Store-IO': '0'} if submitting else {'X-Fal-Object-Lifecycle': life})}


def upload(path, key, private=False, data=None):
    """A film file to fal's storage: initiate (with the key), then PUT the bytes (without it); the file's fal URL. private: it
    lives there for PRIVATE_LIFE at most, under a name that says nothing. data: its bytes, when they were read and checked already."""
    bases = _bases()[0]
    name = 'recording' + os.path.splitext(path)[1] if private else os.path.basename(path)
    ctype = mimetypes.guess_type(name)[0] or 'application/octet-stream'
    _, b = _call('POST', f'{bases["rest"]}/storage/upload/initiate?storage_type=fal-cdn-v3', key,
                 body={'file_name': name, 'content_type': ctype}, headers=_private() if private else None)
    j = _json(b) or {}
    if not (isinstance(j.get('upload_url'), str) and isinstance(j.get('file_url'), str)):
        raise FalError(f'fal gave no upload address for {name}')
    try:
        if data is None:
            with open(path, 'rb') as fh:
                data = fh.read()
    except OSError as e:
        raise FalError(f'{name}: cannot be read ({e.strerror})')
    _call('PUT', j['upload_url'], data=data, ctype=ctype)
    return j['file_url']


def remove(url, key):
    """Delete a file from fal's storage; whether fal did. A key without the assets:write permission cannot: the file then goes
    when its life there is over."""
    try:
        _call('POST', f'{_bases()[0]["rest"]}/storage/files/delete', key, body={'file_url': url})
        return True
    except FalError:
        return False


def _queue_path(url):
    """A status or result URL as a path on the queue host; FalError when it is on any other host."""
    q = _bases()[0]['queue']
    if not isinstance(url, str) or not url.startswith(q + '/'):
        raise FalError('refused: fal gave a status or result address that is not on its queue host; nothing more was sent')
    return url[len(q):]


def submit(eid, payload, key, private=False):
    """Send one job to fal's queue: {request_id, status_path, response_path, cancel_path}. Retried only when fal said
    429 or 5xx, or the connection was refused before sending; anything after sending raises SentUnknown."""
    url = f'{_bases()[0]["queue"]}/{eid}'
    for n, pause in enumerate((0,) + SUBMIT_WAITS):
        time.sleep(pause * _pace())
        try:
            _, b = _call('POST', url, key, body=payload, headers=_private(True) if private else None)
            break
        except HttpError as e:
            if (e.status == 429 or e.status >= 500) and n < len(SUBMIT_WAITS):
                continue
            j = _json(e.body) or {}
            raise FalError(f'fal refused the job ({e.status}): {scrub(json.dumps(j.get("detail", j))[:300])}')
        except NetError as e:
            if e.refused and n < len(SUBMIT_WAITS):
                continue
            if e.refused:
                raise FalError('fal\'s queue refused the connection; nothing was sent')
            raise SentUnknown(f'the job may have reached fal (the connection broke after sending: {e.why}); it is not sent again: check fal.ai › Requests before '
                              'quoting again')
    j = _json(b) or {}
    rid = j.get('request_id')
    if not isinstance(rid, str) or not rid:
        raise SentUnknown('fal answered without a request id; check fal.ai › Requests before quoting again')
    try:
        return {'request_id': rid, 'status_path': _queue_path(j.get('status_url')),
                'response_path': _queue_path(j.get('response_url')),
                'cancel_path': _queue_path(j['cancel_url']) if j.get('cancel_url') else None}
    except FalError as e:                               # fal has the job, wherever it says to look for it
        raise SentUnknown(str(e)) from None


def _pace():
    """Waits as written for fal; a twentieth of them against the stand-in (the tests)."""
    return 0.02 if _bases()[1] else 1


def _transient(fn, deadline):
    """fn() until it answers; a dropped connection, a time-out, a 429 or a 5xx are tried again within the deadline."""
    while True:
        try:
            return fn()
        except HttpError as e:
            if e.status != 429 and e.status < 500:
                raise
        except NetError:
            pass
        if time.time() >= deadline:
            raise StillRunning('still running at fal: run the same command again to keep waiting')
        time.sleep(2 * _pace())


def wait(job, key, deadline):
    """Poll the job until fal says COMPLETED: every 2 s for the first 30 s, then every 5 s. The result:
    {"output": …, "inference_s": …} or {"error_type": …, "error": …}. StillRunning at the deadline."""
    q = _bases()[0]['queue']
    began = time.time()
    while True:
        status, b = _transient(lambda: _call('GET', q + job['status_path'], key), deadline)
        j = _json(b) or {}
        if j.get('status') == 'COMPLETED':
            break
        if time.time() >= deadline:
            raise StillRunning('still running at fal: run the same command again to keep waiting')
        time.sleep((2 if time.time() - began < 30 else 5) * _pace())
    inference = (j.get('metrics') or {}).get('inference_time')
    if j.get('error') or j.get('error_type'):
        return {'error_type': str(j.get('error_type') or 'error'), 'error': scrub(str(j.get('error') or ''))[:300]}
    try:
        _, b = _transient(lambda: _call('GET', q + job['response_path'], key), deadline)
    except HttpError as e:
        r = _json(e.body) or {}
        detail = r.get('detail', r)
        kind = r.get('error_type') or (detail[0].get('type') if isinstance(detail, list) and detail and isinstance(detail[0], dict) else None)
        return {'error_type': str(kind or f'http {e.status}'), 'error': scrub(json.dumps(detail))[:300]}
    return {'output': _json(b), 'inference_s': round(inference, 1) if _num(inference) else None}


def download(file_obj, dest):
    """The result's file (no key) to dest, through dest.part. A file already there with the same bytes is kept; with other
    bytes it is refused."""
    url = file_obj.get('url') if isinstance(file_obj, dict) else None
    if not isinstance(url, str):
        raise FalError('fal\'s result has no file where the catalogue says (output)')
    _guard(url, False)
    part = dest + '.part'
    # against the stand-in a redirect is never followed (it could lead out of it); fal's CDN may redirect a download
    handlers = [_NoRedirect(), urllib.request.ProxyHandler({})] if _bases()[1] else []
    try:
        with urllib.request.build_opener(*handlers).open(urllib.request.Request(url), timeout=DOWNLOAD_TIMEOUT) as r, \
                open(part, 'wb') as fh:
            got = 0
            for b in iter(lambda: r.read(1 << 20), b''):
                got += len(b)
                if got > DOWNLOAD_MAX:
                    raise FalError(f'the result is over {DOWNLOAD_MAX >> 20} MB; not kept')
                fh.write(b)
    except NET_ERRORS as e:
        if os.path.exists(part):
            os.remove(part)
        raise (Gone if getattr(e, 'code', None) in (404, 410) else FalError)(f'the result could not be downloaded: {scrub(getattr(e, "reason", None) or e)}')
    except FalError:
        os.remove(part)
        raise
    if os.path.exists(dest):
        same = sha1(dest) == sha1(part)
        os.remove(part)
        if not same:
            raise FalError(f'{os.path.basename(dest)} exists with other bytes: refusing to replace it')
        return
    os.replace(part, dest)


def billing(job_ids, start, key):
    """What fal charged for these jobs, in $ after discounts: {job_id: usd}; a job with no event yet is left out."""
    api = _bases()[0]['api']
    found = {}
    for i in range(0, len(job_ids), 50):
        cursor, seen = None, set()
        while True:
            q = [('request_id', j) for j in job_ids[i:i + 50]] + [('start', start), ('limit', '100')]
            if cursor:
                q.append(('cursor', cursor))
            try:
                _, b = _call('GET', f'{api}/v1/models/billing-events?{urllib.parse.urlencode(q)}', key)
            except NoKey as e:
                raise NoKey(f'fal refused to show what it billed ({e.status}): this key cannot read billing (give it the '
                            'BILLING or FULL scope in fal.ai › API keys); the rows are left as they are')
            j = _json(b) or {}
            for e in j.get('billing_events') or []:
                if isinstance(e, dict) and _num(e.get('cost_total')):
                    found[e.get('request_id')] = found.get(e.get('request_id'), 0) + e['cost_total']
            cursor = j.get('next_cursor')
            if not cursor or cursor in seen:        # the last page, or a cursor fal gave before: never loop
                break
            seen.add(cursor)
    return found


# ---- price

def _estimable(payload):
    """The input as the estimate sees it: each film file a placeholder link with the file's extension (fal checks that
    the field is there, and some estimators its extension). Only for pricing/estimate: never submitted, never written."""
    return {k: PLACEHOLDER + os.path.splitext(v['file'])[1] if is_file(v) else v for k, v in payload.items()}


def item_eur(usd, rate):
    """One request's price in €, to four places (a $0.30 model is €0.2803, a voice take of 60 characters €0.0045):
    what its row and the budget count."""
    return eur_amount(usd * rate)


def eur_amount(x):
    """A € amount as a row and the budget keep it: to four places, so that a job priced in parts of a cent (a $0.012
    picture, a voice take) still adds up against the cap as it costs."""
    return round(x, 4)


def items_eur(per_item_usd, rate, items=None):
    """The € of several requests (items: their 1-based numbers; all by default), each rounded as its row is."""
    which = range(1, len(per_item_usd) + 1) if items is None else items
    return round(sum(item_eur(per_item_usd[i - 1], rate) for i in which), 6)


def _by_length(unit):
    """Whether a price unit goes by how long an input is: its characters, or its minutes."""
    return bool(PER_CHARACTERS.match(str(unit)) or PER_MINUTE.match(str(unit)))


def _seconds(film, v):
    """How long a film's WAV file is, from its own header: what a price by the minute counts."""
    if not film or not is_file(v):
        raise FalError('this endpoint is priced by the minute of its recording, a film file: quote it for a film')
    rel = film_file(film, v['file'])
    try:
        with wave.open(os.path.join(os.path.realpath(film), rel), 'rb') as w:
            return round(w.getnframes() / w.getframerate(), 3)
    except (wave.Error, EOFError, ZeroDivisionError):
        raise FalError(f'{rel}: not a plain WAV file, so its length, and the price, is not known')


def _lengths(ep, items, film=None):
    """How long each item's priced input is (the catalogue's price "by" role), in characters or in seconds, or None when the
    price does not go by that."""
    p = ep.get('price') or {}
    if not p.get('by'):
        return None
    vs = [dig(i, ep['fields'][p['by']]) for i in items]
    return [_seconds(film, v) for v in vs] if PER_MINUTE.match(str(p.get('unit'))) else [len(v) if isinstance(v, str) else 0 for v in vs]


def _by_unit(usd, unit, lengths):
    """A price per <n> characters, or per minute, made per item: usd × the item's characters / n, or its seconds / 60."""
    if PER_MINUTE.match(unit or ''):
        return [usd * s / 60 for s in lengths], [f'{s:g} s' for s in lengths]
    chars = lengths
    m = PER_CHARACTERS.match(unit or '')
    size = int(m.group(1) or 1) * (1000 if m.group(2) else 1)
    return [usd * c / size for c in chars], [f'{c} characters' for c in chars]


def _units(c):
    """An estimate component's units, as a row says them: "1 generation", "2 rigs", "500 characters" (fal's
    billing_unit name, else its metric; singular for 1, plural otherwise)."""
    q = float(c['quantity'])
    unit = c.get('billing_unit')
    word = (unit.get('name') if isinstance(unit, dict) else None) or c['metric']
    word = re.sub(r's$', '', word) if q == 1 else word if word.endswith('s') else word + 's'
    return f'{money(q)} {word}'


def _also(ep, item):
    """The entry of the catalogue's price.also that this input, under the endpoint's defaults, is priced by, or None.
    A null is a key left out, to fal as here."""
    full = {**(ep.get('defaults') or {}), **{k: v for k, v in item.items() if v is not None}}
    return next((a for a in (ep.get('price') or {}).get('also') or () if all(dig(full, k) == v for k, v in a['priced_as'].items())), None)


def price(ep, items, s=None, film=None):
    """The job's price: fal's estimate for these inputs (film files as placeholder links), else fal's unit price when it
    is per characters and the catalogue prices by them (a voice), else the catalogue's (with its date). fal's other
    units ("units", "credits", "generations") are not a request's price, so they are never used. A price per characters
    is the unit's price × the item's characters, and each item's units say how many. A price per minute goes the same way by the
    seconds of the film's file, and is never asked of fal's estimate, which sees no file."""
    s = s or settings()
    k = key()
    eid, n = ep['id'], len(items)
    lengths = _lengths(ep, items, film)
    timed = lengths is not None and bool(PER_MINUTE.match(ep['price']['unit']))
    per, units, source, unit, checked, unit_usd = None, [None] * n, None, 'request', None, None
    if k:
        api = _bases()[0]['api']
        try:
            _, b = (None, b'null') if timed else _call(
                'POST', f'{api}/v1/models/pricing/estimate', k,
                body={'items': [{'endpoint_id': eid, 'input': _estimable(i)} for i in items]})
            got = (_json(b) or {}).get('items') or []
            if len(got) == n and all(isinstance(g, dict) and not g.get('error') and g.get('cost_subtotal') is not None for g in got):
                per, source = [float(g['cost_subtotal']) for g in got], 'estimate'
                for x, g in enumerate(got):
                    comps = ((g.get('per_request') or {}).get('components') or [])
                    c = comps[0] if comps and isinstance(comps[0], dict) else {}
                    if c.get('quantity') and c.get('metric'):
                        units[x] = _units(c)
        except (FalError, ValueError, TypeError):    # a refused key too: the table's price, as with no key
            pass
        if per is None and lengths is not None:
            try:
                _, b = _call('GET', f'{api}/v1/models/pricing?{urllib.parse.urlencode({"endpoint_id": eid})}', k)
                p = next((p for p in (_json(b) or {}).get('prices') or [] if p.get('endpoint_id') == eid), None)
                if p and _num(p.get('unit_price')) and (PER_MINUTE if timed else PER_CHARACTERS).match(str(p.get('unit') or '')):
                    unit_usd, source, unit = float(p['unit_price']), 'unit price', ep['price']['unit'] if timed else p['unit']
                    per, units = _by_unit(unit_usd, unit, lengths)
            except (FalError, ValueError, TypeError):
                pass
    if per is None:
        table = ep.get('price')
        if not table:
            raise FalError(f'no price for {eid}: fal gave none{"" if k else " (no FAL_KEY)"} and the catalogue has none')
        unit_usd, source, unit, checked = float(table['usd']), 'price table', table.get('unit', 'request'), table.get('checked')
        per = [float((_also(ep, i) or table)['usd']) for i in items]
        if lengths is not None:
            per, units = _by_unit(unit_usd, unit, lengths)
    per = [round(x, 6) for x in per]
    usd = round(sum(per), 6)
    read_on = day(checked)
    old = bool(read_on and (datetime.date.today() - read_on).days > OLD_DAYS)
    return {'usd': usd, 'eur': items_eur(per, s['eur_per_usd']), 'per_item_usd': per, 'per_item_units': units,
            'source': source, 'checked': checked, 'unit': unit, 'unit_usd': unit_usd, 'old': old,
            'eur_per_usd': s['eur_per_usd'], 'rate_checked': s['rate_checked']}


def price_words(p):
    """Where the price came from, as said: "fal estimate", "fal unit price", "price table, checked 2026-12-21"."""
    if p['source'] == 'price table':
        return f'price table checked {p["checked"]}, over {OLD_DAYS} days ago' if p.get('old') else f'price table, checked {p["checked"]}'
    return f'fal {p["source"]}'


# ---- quotes

def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _when(t):
    return datetime.datetime.strptime(t, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)


def _film(film):
    film = os.path.abspath(os.path.expanduser(film))
    if not os.path.isfile(os.path.join(film, 'review', 'cards.json')):
        raise NoFilm(f'{film}: no review/cards.json (start the film with tools/film/new_film.py)')
    _spend_path(film)
    return film


def is_bench(film):
    """A library model's bench (tools/blender/model.py bench): the folder it really is, whatever link or spelling led there,
    lies in a model's folder, the one with a meta.json. Nothing covers a paid job there ahead of time (there is no script
    lock): each one waits for the go on its own card, which the app shows on the model's page (_bench_gate). When it cannot be
    told, it is one."""
    try:
        os.stat(os.path.join(os.path.dirname(os.path.realpath(os.path.expanduser(film))), 'meta.json'))
        return True
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True


def film_file(film, rel):
    """A film-relative path of a file inside the film, normalised; FalError when it is outside or missing."""
    if not isinstance(rel, str) or not rel or os.path.isabs(rel):
        raise FalError(f'{rel!r}: give a file inside the film, as a path from the film folder')
    p = os.path.realpath(os.path.join(film, rel))
    if not p.startswith(os.path.realpath(film) + os.sep):
        raise FalError(f'{rel}: outside the film; inputs are the film\'s own files')
    if not os.path.isfile(p):
        raise FalError(f'{rel}: no such file in the film')
    return os.path.relpath(p, os.path.realpath(film))


def is_file(v):
    """A film file in an input: exactly {"file": "<path in the film>"}, nothing beside it."""
    return isinstance(v, dict) and set(v) == {'file'}


def _stray_file(v, top=True):
    """A "file" key anywhere but as a film file at the top of an input ({"file": …, "x": 1}, or one nested deeper)."""
    if isinstance(v, dict):
        if 'file' in v and not (top and is_file(v)):
            return True
        return any(_stray_file(x, False) for x in v.values())
    if isinstance(v, list):
        return any(_stray_file(x, False) for x in v)
    return False


def _links(v):
    if isinstance(v, str):
        return bool(re.search(r'\b(?:https?|wss?)://', v))
    if isinstance(v, dict):
        return any(_links(x) for x in v.values())
    if isinstance(v, list):
        return any(_links(x) for x in v)
    return False


def _inputs(film, ep, items):
    """The items checked against the endpoint, files made film-relative, the catalogue's defaults under each."""
    if isinstance(items, dict):
        items = [items]
    if not (isinstance(items, list) and 1 <= len(items) <= MAX_ITEMS and all(isinstance(i, dict) for i in items)):
        raise FalError(f'the input is one JSON object, or a list of 1 to {MAX_ITEMS} of them')
    out = []
    for n, item in enumerate(items, 1):
        at = f'input {n}' if len(items) > 1 else 'the input'
        if _links(item):
            raise FalError(f'{at}: has a link; inputs are film files ({{"file": "<path in the film>"}}) and words')
        if any(_stray_file(v) for v in item.values()):
            raise FalError(f'{at}: a film file is written {{"file": "<path in the film>"}} and nothing beside it, at the top of '
                           'the input')
        missing = [v for v in ep['fields'].values() if dig(item, v) is None]   # a dotted key is a nested one
        if missing:
            raise FalError(f'{at}: does not fit {ep["id"]}: it needs {", ".join(missing)}')
        payload = dict(ep.get('defaults') or {})
        for k, v in item.items():
            if is_file(v):
                v = {'file': film_file(film, v['file'])}
            payload[k] = v
        out.append(payload)
    return out


def _slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def _quotes_dir(film):
    return os.path.join(film, 'fal', 'quotes')


def _cards(film):
    p = os.path.join(film, 'review', 'cards.json')
    with open(p, encoding='utf-8') as fh:
        return p, json.load(fh)


def _card_ids(d):
    return {c.get('id') for s in d.get('sections', []) for c in s.get('cards', []) if isinstance(c, dict)}


def _files(payloads, ep):
    """Each film file of the inputs, with the words for its role."""
    roles = {v: r for r, v in ep['fields'].items()}
    return [{'label': scrub(ROLE_WORDS.get(roles.get(k), k)), 'file': scrub(v['file'])}
            for p in payloads for k, v in p.items() if is_file(v)]


def _priced_as(ep, payloads):
    """FalError when an input differs from what the catalogue's prices are for (its priced_as, or one of price.also): without
    fal's estimate such a job has no true price. A key left out takes fal's default, which priced_as is."""
    p = ep.get('price') or {}
    kinds = [a['priced_as'] for a in (p, *(p.get('also') or ())) if a.get('priced_as')]
    wrong = lambda pl, want: [k for k, v in want.items() if dig(pl, k) not in (None, v)]
    for n, pl in enumerate(payloads, 1):
        if not kinds or not all(wrong(pl, want) for want in kinds):
            continue
        want = min(kinds, key=lambda w: len(wrong(pl, w)))      # the price it comes nearest to says which key is wrong
        k = wrong(pl, want)[0]
        at = f'input {n}' if len(payloads) > 1 else 'the input'
        good = ' or '.join(dict.fromkeys(json.dumps(w[k]) for w in kinds if k in w))
        raise FalError(f'{at}: {k} is {json.dumps(dig(pl, k))}, but the catalogue\'s price of {ep["id"]} is for {k} {good}, and '
                       f'fal gave no estimate, so the price is not known: give {k} {good}, or quote it with a FAL_KEY so that '
                       'fal prices it')


CLAIM_FRESH = 300                                   # seconds a command may take from claiming a request to writing its job id down
PENDING = {'batch': 'more quoted in this batch', 'open': 'in open quotes not run yet'}   # where pending_eur comes from


def quote(film, eid, items, for_, kind, what, stage, label=None, go=None, at=None, dry_run=False, note=None, pending_eur=0,
          pending_from='batch'):
    """Price a fal job, write its quote ($FILM/fal/quotes/<QID>.json) and its card (top of "Paid jobs on fal.ai").
    The card asks for a go unless `go` names what covers it, HARNESS_FAL_ASK is "uncovered" and the film stays within
    its cap: then it is a record without "ask", and the job may run. Over the cap, in a library model's bench (is_bench), and
    while an earlier job for the same may have been paid for and lost (_maybe_paid), it always asks. note: a line for the
    card under the words, or a function that makes it from the price. pending_eur: what earlier quotes of the same batch will spend, not run yet; it counts against
    the cap as if spent; pending_from says what it is on the card, 'batch' or 'open' (the film's open quotes, open_eur():
    the paid rigs', rig_meshy.py and rig_hyper3d.py, for now). An endpoint of kind list (free: it lists, as Hyper3D's stock
    clips) is never quoted. Every word given goes through scrub() before it is written anywhere."""
    film = _film(film)
    what, stage, label, go, note = (scrub(x) if isinstance(x, str) else x for x in (what, stage, label, go, note))
    s = settings()
    ep = endpoint(eid, s)
    if ep['kind'] == 'list':
        raise FalError(f'{eid} is free and lists (kind list): it is read by its tool, never quoted')
    payloads = _inputs(film, ep, items)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]*', for_ or ''):
        raise FalError(f'--for names a character, scene or "film" (C01, S3, film); got {for_!r}')
    if not _slug(kind or ''):
        raise FalError('--kind says what the job makes (model, rig, voice)')
    place = at or ('voices' if ep['kind'] in ('voice', 'voice-clone', CHANGE, 'sfx') else 'sheet')
    if place not in FEED_PLACES:
        raise FalError(f'--at must be one of {", ".join(FEED_PLACES)} (got {place!r})')
    p = price(ep, payloads, s, film)
    if p['source'] == 'price table':
        _priced_as(ep, payloads)
    if callable(note):
        note = scrub(note(p))
    eur_cap, cap_from, warnings = cap(film, s)
    stem = f'{for_}-{_slug(kind)}'
    if not dry_run:
        _found_lost(film)
    lost = _maybe_paid(film, stem)
    eur_spent, without = spent(film, s)
    after = round(eur_spent + pending_eur + p['eur'], 6)
    over = after > eur_cap + 1e-9
    go = (go or '').strip() or None
    asks = over or not go or s['ask'] == 'always' or is_bench(film) or bool(lost)
    cards_p, d = _cards(film)
    ids = _card_ids(d)
    taken = set(os.listdir(_quotes_dir(film))) if os.path.isdir(_quotes_dir(film)) else set()
    sent = os.path.join(film, 'fal', 'sent')        # a number whose request was claimed is taken, its quote there or not
    claimed = {x.rsplit('.', 1)[0] for x in os.listdir(sent)} if os.path.isdir(sent) else set()
    n = 1
    while f'{stem}-{n}.json' in taken or f'GO-FAL-{stem}-{n}' in ids or f'{stem}-{n}' in claimed:
        n += 1
    qid = f'{stem}-{n}'
    card_id = f'GO-FAL-{qid}'
    service = f'fal.ai · {ep["label"]}'
    files = _files(payloads, ep)
    say = lambda x: f'€{cents(x)}'
    cost = f'{say(p["eur"])} (about ${cents(p["usd"])}, {price_words(p)}) · fal budget: {say(after)} of €{money(eur_cap)} after it'
    lines = [f'{ep["label"]} on fal.ai ({ep["id"]}): {len(payloads)} request{"s" if len(payloads) > 1 else ""}.']
    if files:
        lines.append('Inputs: ' + ', '.join(f['file'] for f in files))
    prompt_key = ep['fields'].get('prompt') or ep['fields'].get('text')
    if prompt_key and isinstance(payloads[0].get(prompt_key), str):
        lines.append(f'Words: {payloads[0][prompt_key][:300]}')
    if note:
        lines.append(note)
    lines.append(f'Price: {say(p["eur"])}, about ${cents(p["usd"])} ({price_words(p)}), at €{p["eur_per_usd"]} a dollar '
                 f'({p["rate_checked"]}).')
    if not key():
        lines.append('No FAL_KEY yet: the price is the catalogue\'s; the run needs the key (fal.ai › API keys).')
    lines.append(f'fal budget: €{cents(eur_spent)} spent of €{money(eur_cap)} ({cap_from})'
                 + (f', {without} row{"s" if without > 1 else ""} at today\'s rate' if without else '')
                 + (f', {say(pending_eur)} {PENDING[pending_from]}' if pending_eur else '')
                 + f'; {say(after)} after it.')
    if lost:
        lines.append(f'{lost} for the same may have reached fal.ai and been paid for, but nothing came back: look at fal.ai › Requests before '
                     'you say yes to this one.')
    if over:
        lines.append(f'Over the film\'s fal budget: €{cents(eur_spent + pending_eur)} {"spent or quoted" if pending_eur else "spent"} of €{money(eur_cap)}, this job takes it to '
                     f'{say(after)}. It waits for your go.')
    elif go and lost:
        lines.append(f'Covered by: {go}, but it waits for your go because of that.')
    elif go and is_bench(film):
        lines.append(f'Covered by: {go}, but a library model\'s paid jobs each wait for your go on their card.')
    elif go and s['ask'] == 'always':
        lines.append(f'Covered by: {go}, but every fal job waits for your go (HARNESS_FAL_ASK=always).')
    elif go:
        lines.append(f'Covered by: {go}. Runs now.')
    card = {'type': 'card', 'id': card_id, 'title': f'{what}: {ep["label"]} on fal.ai', 'at': place, 'for': for_,
            'updated': _now()}
    if asks:
        card['ask'] = 'go'
    card['cost'] = cost
    card['text'] = scrub('\n'.join(lines))
    if files:
        card['items'] = files
    q = {'about': 'A paid fal.ai job, quoted (tools/fal/fal.py). One card per quote; run only after its go.',
         'id': qid, 'card': card_id, 'made': card['updated'], 'for': for_, 'what': what, 'stage': stage, 'label': label,
         'endpoint': ep['id'], 'service': service, 'items': [{'input': pl} for pl in payloads],
         'price': {k: p[k] for k in ('usd', 'eur', 'per_item_usd', 'per_item_units', 'source', 'checked', 'old', 'unit',
                                     'unit_usd', 'eur_per_usd', 'rate_checked')},
         'budget': {'cap_eur': eur_cap, 'cap_from': cap_from, 'spent_eur': eur_spent, 'pending_eur': pending_eur,
                    'after_eur': after, 'over': over},
         'go': go, 'asks': asks, 'warnings': warnings,
         'jobs': [{'item': k, 'job_id': None, 'state': 'quoted'} for k in range(1, len(payloads) + 1)]}
    if lost:
        q['lost'] = lost                            # what the card says of it, for the app's page
    if is_bench(film):
        q['sealed'] = json.dumps(dict(_offer(film, q), nonce=secrets.token_hex(8)), ensure_ascii=False, sort_keys=True)
        card['sum'] = _sum(q['sealed'])
    if dry_run:
        return {'quote': q, 'card': card}
    os.makedirs(_quotes_dir(film), exist_ok=True)
    qp = os.path.join(_quotes_dir(film), f'{qid}.json')
    with open(qp, 'x', encoding='utf-8') as fh:
        json.dump(q, fh, indent=1, ensure_ascii=False)
        fh.write('\n')
    try:
        secs = d.setdefault('sections', [])
        sec = next((x for x in secs if x.get('heading') == SECTION), None)
        if sec is None:
            sec = {'heading': SECTION, 'cards': []}
        else:
            secs.remove(sec)
        secs.insert(0, sec)
        sec.setdefault('cards', []).insert(0, card)
        _write_text(cards_p, json.dumps(d, indent=1, ensure_ascii=False) + '\n')
    except Exception:
        os.remove(qp)
        raise
    return q


def _sum(text):
    return 'sha256:' + hashlib.sha256(text.encode('utf-8')).hexdigest()


def _file_sum(path):
    with open(path, 'rb') as fh:
        return 'sha256:' + hashlib.sha256(fh.read()).hexdigest()


def _offer(film, q):
    """What a go in a bench is for: the model, the quote and its card, the endpoint, the items as they will be sent with the
    sums of their files, the price, and whether the card said that it goes over the cap. quote() keeps it as text in the
    quote ("sealed", with a word of its own so that no two are the same) and that text's sum on the card; the app reads the
    page's words from the same text, and the press sends the sum back (src/server/workshop/jobs.ts)."""
    files = sorted({v['file'] for i in q['items'] for v in i['input'].values() if is_file(v)})
    return {'model': os.path.basename(os.path.dirname(os.path.realpath(film))),
            **{k: q.get(k) for k in ('id', 'card', 'made', 'for', 'label', 'what', 'endpoint', 'service', 'items', 'price', 'asks', 'go', 'lost')},
            'files': {f: _file_sum(os.path.join(os.path.realpath(film), film_file(film, f))) for f in files},
            'cap_eur': q['budget']['cap_eur'], 'over': q['budget']['over']}


def _harness_dir():
    """The app's own folder of records (src/server/claude/config.ts harnessDir)"""
    return os.path.join(os.path.dirname(_env_file()), setting('HARNESS_DIR') or 'harness')


def _pressed(q, model):
    """Whether the app's log of the owner's clicks (src/server/workshop/click.ts, workshop-approvals.jsonl) has a yes to this
    quote as it is: a line with its sum for each press, less one for each line that says a press was not made (two presses at
    once are two clicks, and one of them is refused). A line that does not read is skipped; no log is no press."""
    try:
        with open(os.path.join(_harness_dir(), 'workshop-approvals.jsonl'), encoding='utf-8') as fh:
            lines = fh.read().split('\n')
    except (OSError, ValueError):
        return False
    presses, want = 0, {'what': 'job', 'model': model, 'quote': q['id'], 'sum': _sum(q['sealed']), 'yes': True}
    for line in lines:
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict) and all(x.get(k) == v and type(x.get(k)) is type(v) for k, v in want.items()):
            presses = max(0, presses + {'clicked': 1, 'not made': -1}.get(x.get('decision'), 0))
    return presses > 0


def _bench_cap(film, q, items):
    """FalError when the items (numbers) would now take the model past its cap and the card did not say so"""
    offer = json.loads(q['sealed'])
    if offer['over'] or not items:
        return
    have, most = spent(film)[0], min(cap(film)[0], offer['cap_eur'])
    if have + items_eur(q['price']['per_item_usd'], q['price']['eur_per_usd'], items) > most + 1e-9:
        raise FalError(f'{q["id"]} would now take the model past its fal budget: €{cents(have)} of €{money(most)} is spent, and its '
                       'card did not say so; quote it again')


def _bench_gate(film, qid, q, card):
    """A bench's own gate, for a card answered with a go: the quote is this card's and nothing in it changed since it was
    quoted (its items, files, price: _offer), nothing of it was sent that it does not say, the owner's press is in the app's
    log with the quote's sum, and the model stays within its cap."""
    again = f'{qid} is not what was quoted: %s; quote it again'
    if q.get('id') != qid or q.get('card') != f'GO-FAL-{qid}' or card.get('id') != q['card']:
        raise FalError(again % 'its card is another\'s')
    try:
        offer = json.loads(q['sealed'])
        offer.pop('nonce')
        same = _sum(q['sealed']) == card.get('sum') and offer == json.loads(json.dumps(_offer(film, q)))
    except (KeyError, TypeError, ValueError, AttributeError, OSError, FalError):
        same = False
    if not same:
        raise FalError(again % 'its words, its files or its price changed after')
    if [j.get('item') for j in q.get('jobs') or []] != list(range(1, len(q['items']) + 1)):
        raise FalError(again % 'its jobs changed after')
    sent = sum(row.get("the user's go") == f'go on {q["card"]}' for _, row in _fal_rows(film)[2])
    if sent > sum(j['state'] != 'quoted' for j in q['jobs']):
        raise FalError(f'{qid} was sent already ({sent} row{"s" if sent > 1 else ""} in spend.md), though the quote does not say so: it is never sent twice')
    if not _pressed(q, offer['model']):
        raise Waiting(f'{q["card"]} has a go that no press on the model\'s page stands behind: only the user\'s own click there counts')
    _bench_cap(film, q, [j['item'] for j in q['jobs'] if j['state'] == 'quoted'])


def quote_line(q):
    """The one line a quote prints: its price, and whether it waits for the go or runs now."""
    p = q['price']
    head = f'quote {q["id"]}: €{cents(p["eur"])} (about ${cents(p["usd"])}, {price_words(p)})'
    return f'{head}; waits for the go on {q["card"]}' if q['asks'] else f'{head}; covered by "{q["go"]}", run it now'


def _quote_path(film, qid):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]*', qid or ''):
        raise FalError(f'not a quote id: {qid!r}')
    return os.path.join(_quotes_dir(film), f'{qid}.json')


def load_quote(film, qid):
    p = _quote_path(film, qid)
    if not os.path.isfile(p):
        raise FalError(f'no quote {qid} in {os.path.relpath(_quotes_dir(film), film)}/ (quote it with tools/fal/fal.py quote)')
    with open(p, encoding='utf-8') as fh:
        return json.load(fh)


def save_quote(film, q):
    _write_text(_quote_path(film, q['id']), json.dumps(q, indent=1, ensure_ascii=False) + '\n')


def quotes(film):
    """Every quote of the film (fal/quotes/*.json), in file-name order; a file that does not read is left out."""
    d, out = _quotes_dir(film), []
    for name in sorted(os.listdir(d)) if os.path.isdir(d) else ():
        try:
            with open(os.path.join(d, name), encoding='utf-8') as fh:
                out.append(json.load(fh))
        except (OSError, ValueError):
            continue
    return out


def own_voice(film, q):
    """Whether a quote makes a voice for a character who now speaks with a person's own recordings (voices/cast.json, marked by
    tools/voices/pick.py --own): nothing of it is sent any more, whatever was approved before. Not one that changes the voice of
    those recordings: it makes no words, and is for such a character only."""
    if (catalogue()['endpoints'].get(q.get('endpoint')) or {}).get('kind') not in ('voice', 'voice-clone'):
        return False
    try:
        with open(os.path.join(film, 'voices', 'cast.json'), encoding='utf-8') as fh:
            return (json.load(fh).get(q.get('for')) or {}).get('voice_type') == 'own'
    except (OSError, ValueError, AttributeError):
        return False


def _held(film, q, job):
    """Whether an item is not sent any more because of own_voice(). Not one that a command took to send (_claim): it may have
    been paid for."""
    return job.get('state') == 'quoted' and own_voice(film, q) and not os.path.exists(_claim_file(film, q['id'], job['item']))


def close_voices(film, cid, note):
    """The cards of this character's voice quotes of which nothing was sent, closed with the note; their ids. One that was sent
    in part, or may have been, keeps its go, so that it can still be fetched or written off. Waits for an item being sent now."""
    try:
        film = _film(film)
        with _alone(film, 'submit', wait_for=True):
            mine = {q['card'] for q in quotes(film) if q.get('for') == cid and all(_held(film, q, j) for j in q.get('jobs') or [])}
            p, d = _cards(film) if mine else (None, {})
    except (NoFilm, OSError, ValueError):           # no cards to close; nothing runs without them, and _run holds the quotes back
        return []
    shut = [c for s in d.get('sections', []) for c in s.get('cards', []) if isinstance(c, dict) and c.get('id') in mine and c.get('answer') in (None, True)]
    for c in shut:
        c['answer'] = {'note': note, 'at': _now()}
    if shut:
        _write_text(p, json.dumps(d, indent=1, ensure_ascii=False) + '\n')
    return [c['id'] for c in shut]


def open_quotes(film):
    """The film's quotes with an item not run yet (quoted, or submitted and not done) whose card is not closed without a
    go: [(quote, the € of its items still quoted)]. The items _held() back are never run."""
    try:
        _, d = _cards(film)
    except (OSError, ValueError):
        d = {}
    answers = {c.get('id'): c.get('answer') for s in d.get('sections', []) for c in s.get('cards', []) if isinstance(c, dict)}
    out = []
    for q in quotes(film):
        jobs = [j for j in q.get('jobs') or [] if not _held(film, q, j)]
        if not any(j.get('state') in ('quoted', 'submitted') for j in jobs) or answers.get(q.get('card')) not in (None, True):
            continue
        left = [j['item'] for j in jobs if j.get('state') == 'quoted']
        out.append((q, items_eur(q['price']['per_item_usd'], q['price']['eur_per_usd'], left) if left else 0))
    return out


def open_eur(film):
    """What the film's open quotes will spend, not run yet (€, four places): pending_eur for a quote that counts them."""
    return round(sum(e for _, e in open_quotes(film)), 4)


def gate(film, qid):
    """The quote, when it may run: its card answered true, or a covered card (no ask) while HARNESS_FAL_ASK is still
    "uncovered" and the film is still within its cap. Waiting while the card asks; Closed when it was answered otherwise; FalError when there is no card."""
    film = _film(film)
    q = load_quote(film, qid)
    _, d = _cards(film)
    card = next((c for s in d.get('sections', []) for c in s.get('cards', []) if isinstance(c, dict) and c.get('id') == q['card']), None)
    if card is None:
        raise FalError(f'no card {q["card"]} in review/cards.json: every paid fal job has its card; quote it again')
    answer = card.get('answer')
    if answer is True:
        if is_bench(film):
            _bench_gate(film, qid, q, card)
        return q
    if answer is not None:
        note = answer.get('note') or answer.get('option') if isinstance(answer, dict) else answer
        raise Closed(f'{q["card"]} was closed without a go ({scrub(note)})')
    if q['asks'] or card.get('ask') or is_bench(film):
        raise Waiting(f'waiting for the go on {q["card"]}')
    s = settings()
    if s['ask'] == 'always':                        # switched since the quote: a covered job no longer runs by itself
        raise Waiting(f'every fal job now waits for its go (HARNESS_FAL_ASK=always), and {q["card"]} is a record with no '
                      'go to give: quote it again for a card that asks')
    eur_cap = cap(film, s)[0]
    left = items_eur(q['price']['per_item_usd'], q['price']['eur_per_usd'], [j['item'] for j in q['jobs'] if j['state'] == 'quoted'])
    if spent(film, s)[0] + left > eur_cap + 1e-9:
        raise FalError('the film\'s fal budget changed since the quote; quote again')
    return q


def dig(obj, path):
    """The value at a dotted path ("voice_setting.voice_id"), or None; a number is a list's index ("images.0"), and * each
    item's ("animations.*.action_id": a list)."""
    parts = path.split('.')
    for k, part in enumerate(parts):
        if part == '*':
            rest = '.'.join(parts[k + 1:])
            return [dig(x, rest) if rest else x for x in obj] if isinstance(obj, list) else None
        if isinstance(obj, list) and part.isdigit():
            obj = obj[int(part)] if int(part) < len(obj) else None
        else:
            obj = obj.get(part) if isinstance(obj, dict) else None
    return obj


def put(obj, path, value):
    """Set the value at a dotted path, making the objects on the way; obj itself."""
    *head, last = path.split('.')
    at = obj
    for part in head:
        at = at.setdefault(part, {})
    at[last] = value
    return obj


def _kept(v):
    """A result value kept in the receipt (the catalogue's "keep"), its words scrubbed; a list (a * key's) item by item."""
    if isinstance(v, list):
        return [_kept(x) for x in v]
    return scrub(v) if isinstance(v, str) else v if _num(v) or v is None or isinstance(v, bool) else scrub(json.dumps(v))


def _within(film, rel):
    p = os.path.realpath(os.path.join(film, rel))
    if os.path.isabs(rel) or not (p + os.sep).startswith(os.path.realpath(film) + os.sep):
        raise FalError(f'{rel}: --out is a folder inside the film, from the film folder')
    return p


def _row(q, i, job_cell):
    """The spend.md row of item i of a quote, written when it is submitted."""
    usd = q['price']['per_item_usd'][i - 1]
    by_unit = q['price'].get('unit_usd') is not None and _by_length(q['price']['unit'])
    units = (q['price'].get('per_item_units') or [None] * len(q['jobs']))[i - 1] or '1 request'
    rate = f'${cents(q["price"]["unit_usd"])} a {q["price"]["unit"]}' if by_unit else f'${cents(usd)} a request'
    return {'date': datetime.date.today().isoformat(), 'stage': q['stage'], 'service': q['service'], 'job id': job_cell,
            'units': units, 'rate': rate,
            'cost': f'about ${cents(usd)} (€{cents(item_eur(usd, q["price"]["eur_per_usd"]))})',
            'version or take': q.get('label') or '', 'purpose': q['what'],
            "the user's go": f'{q["go"]} (card {q["card"]})' if not q['asks'] else f'go on {q["card"]}'}


@contextlib.contextmanager
def _alone(film, name, wait_for=False):
    """One command at a time in here for this film and name on this computer, held by the system until the block ends or the
    process dies. Another one inside: StillRunning, or waited for. The lock is in /tmp, since a film's disk may take a lock and
    hold nobody off (a shared folder does); where there is none to be had, _claim alone keeps a request from going out twice."""
    key_ = hashlib.sha256(f'{os.path.realpath(film)}/{name}'.casefold().encode('utf-8')).hexdigest()
    fh = None
    try:
        folder = f'/tmp/hh-fal-{os.getuid()}'
        os.makedirs(folder, exist_ok=True)
        fh = open(os.path.join(folder, key_ + '.lock'), 'a')
        fcntl.flock(fh, fcntl.LOCK_EX | (0 if wait_for else fcntl.LOCK_NB))
    except BlockingIOError:
        fh.close()
        raise StillRunning(f'{name} is being run by another command: wait for that one, or run the same command again when it is done') from None
    except OSError:
        pass
    try:
        yield
    finally:
        if fh:
            fh.close()


def _claim_file(film, qid, i):
    return os.path.join(film, 'fal', 'sent', f'{qid}.{i}')


def _claimed_at(film, qid, i):
    """When a command took the item to send it, as _now() writes a time"""
    return datetime.datetime.fromtimestamp(os.path.getmtime(_claim_file(film, qid, i)), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _written_off(film, q, i):
    """An item a stopped command may have sent: unknown from now on, with a spend row that counts it, as SentUnknown leaves it"""
    next(j for j in q['jobs'] if j['item'] == i).update({'state': 'unknown', 'submitted': _claimed_at(film, q['id'], i)})
    save_quote(film, q)
    add_row(film, _row(q, i, UNKNOWN_JOB))


def _found_lost(film):
    """Every item of the film's quotes that a command claimed and never wrote down, once the claim is old (CLAIM_FRESH): written
    off, before the film's spend is counted"""
    if not os.path.isdir(os.path.join(film, 'fal', 'sent')):
        return
    with _alone(film, 'submit', wait_for=True):
        for q in quotes(film):
            for j in q.get('jobs') or []:
                path = _claim_file(film, q.get('id'), j.get('item'))
                if j.get('state') == 'quoted' and os.path.exists(path) and time.time() - os.path.getmtime(path) >= CLAIM_FRESH:
                    _written_off(film, q, j['item'])


def _maybe_paid(film, stem):
    """The last quote of this character (or scene) and kind with an item that may have reached fal and been lost, unless the user
    has said yes to one quoted after it was lost (the quotes of one batch are made together, so a yes to the next of them says
    nothing of it); None when there is none. Its successor is never covered by words given before."""
    try:
        answers = {c.get('id'): c.get('answer') for s in _cards(film)[1].get('sections', []) for c in s.get('cards', []) if isinstance(c, dict)}
    except (OSError, ValueError):
        answers = {}
    mine = sorted((q for q in quotes(film) if re.fullmatch(re.escape(stem) + r'-\d+', str(q.get('id')))), key=lambda q: int(q['id'].rsplit('-', 1)[1]))
    lost, since = None, ''                          # since: when the latest of them was lost, whatever the order they were quoted in
    for q in mine:
        gone = [j.get('submitted') or '' if j.get('state') == 'unknown' else _claimed_at(film, q['id'], j['item']) for j in q.get('jobs') or []
                if j.get('state') == 'unknown' or (j.get('state') == 'quoted' and os.path.exists(_claim_file(film, q['id'], j.get('item'))))]
        if gone:
            lost, since = q['id'], max(since, *gone)
        elif q.get('asks') and answers.get(q.get('card')) is True and str(q.get('made')) > since:
            lost = None
    return lost


def _claim(film, q, i):
    """The right to send item i of a quote, which one command gets once: a file in the film's fal/sent/, there from then on
    (removed only when fal is known not to have the request). Its path. Another command that finds it sends nothing: that one is
    being sent (StillRunning), or the command that made it died before it wrote the job id down, and the item is written off."""
    path = _claim_file(film, q['id'], i)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return path
    except FileExistsError:
        if time.time() - os.path.getmtime(path) < CLAIM_FRESH:
            raise StillRunning(f'{q["id"]}, item {i}, is being sent by another command: run the same command again in a few minutes') from None
        _written_off(film, q, i)
        raise SentUnknown(f'item {i}: a command that was stopped may have sent it, and it is never sent again: check fal.ai › Requests before '
                          'quoting again') from None


@contextlib.contextmanager
def _taken_back(up, key):
    """Files that went up for a job are deleted at fal again when it was not sent: {'job': True} once fal may have it, since it
    then still needs them."""
    sending = {'job': False}
    try:
        yield sending
    finally:
        if not sending['job']:
            for url in up:
                remove(url, key)


def run(film, qid, out_dir, name, timeout=900, read=None):
    """_run(), one command at a time for a quote: a second one at once would send what the first has not written down yet.
    It gets StillRunning (exit 5), as a job still at fal does."""
    film = _film(film)
    with _alone(film, load_quote(film, qid)['id']):
        return _run(film, qid, out_dir, name, timeout, read)


def _run(film, qid, out_dir, name, timeout, read=None):
    """Run a quoted job after its gate: per item, upload its files, submit (job id written to the quote and its spend
    row before any polling), wait, download <out>/<name><ext> (<name>-<k><ext> in a batch) and write
    <name>.fal.json beside it. An item with a job id is polled again, never sent again; one already done is skipped.
    A person's own recording goes out only as read() gives it, checked: the very bytes that were quoted."""
    q = gate(film, qid)
    k = key()
    if not k:
        raise NoKey(NO_KEY)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', name or ''):
        raise FalError(f'--name is a plain file stem (got {name!r})')
    ep = endpoint(q['endpoint'])
    private = ep['kind'] == CHANGE
    if not _fal_rows(film)[1]:
        raise FalError(NO_TABLE)                    # before anything is sent: every submission gets its row
    out = _within(film, out_dir)
    os.makedirs(out, exist_ok=True)
    deadline = time.time() + timeout
    batch = len(q['jobs']) > 1
    receipts, failed, held, changed = [], [], [], []
    for job in q['jobs']:
        i = job['item']
        stem = f'{name}-{i}' if batch else name
        dest = os.path.join(out, stem + ep.get('ext', ''))
        receipt_p = os.path.join(out, stem + '.fal.json')
        if job['state'] == 'done':
            with open(receipt_p, encoding='utf-8') as fh:
                receipts.append(json.load(fh))
            continue
        if job['state'] == 'failed':
            failed.append(job)
            continue
        if job['state'] == 'unknown':
            raise FalError(f'item {i}: its submission may have reached fal and is never sent again: check fal.ai › '
                           'Requests before quoting again')
        if _held(film, q, job):                     # asked for each item; those sent before still land
            held.append(i)
            continue
        if os.path.exists(dest) and job['state'] == 'quoted':
            raise FalError(f'{os.path.relpath(dest, film)} exists already: give another --name')
        usd = q['price']['per_item_usd'][i - 1]
        eur_i = item_eur(usd, q['price']['eur_per_usd'])
        up = []                                     # where its own files went: known to this run only, never written down
        if job['state'] == 'quoted' and private and not read:
            raise FalError(f'{q["id"]} sends a person\'s own recording: run it with tools/voices/fal_tts.py run, which checks what goes out')
        data = None
        if job['state'] == 'quoted' and private:
            try:
                data = read(i, next(v['file'] for v in q['items'][i - 1]['input'].values() if is_file(v)))
            except Changed as e:                    # the others still go, and what was sent before still lands
                changed.append(str(e))
                continue
        if job['state'] == 'quoted':
            payload = {}
            for key_, v in q['items'][i - 1]['input'].items():
                if isinstance(v, dict) and 'file' in v and not is_file(v):
                    raise FalError(f'item {i}: {key_} is not a film file as written ({{"file": …}} alone); quote it again')
                # checked again here: a file swapped for a link out of the film since the quote is refused
                payload[key_] = upload(os.path.join(os.path.realpath(film), film_file(film, v['file'])), k, private, data) if is_file(v) else v
                if is_file(v):
                    up.append(payload[key_])
            with _taken_back(up if private else [], k) as sending, _alone(film, 'submit', wait_for=True):      # two quotes at once: each counts the other's row
                if _held(film, q, job):                         # marked while its files went up
                    held.append(i)
                    continue
                if is_bench(film):
                    _bench_cap(film, q, [i])
                claim = _claim(film, q, i)
                try:
                    try:
                        sending['job'] = True
                        sent = submit(q['endpoint'], payload, k, private)
                    except SentUnknown:
                        raise
                    except FalError:
                        sending['job'] = False
                        os.remove(claim)                            # fal does not have it: it may be sent again
                        raise
                except NoBalance:
                    done = [j['item'] for j in q['jobs'] if j['state'] in ('submitted', 'done')]
                    if not done:
                        raise
                    raise NoBalance(f'{NO_BALANCE}; item{"s" if len(done) > 1 else ""} {", ".join(map(str, done))} of '
                                    f'{len(q["jobs"])} {"were" if len(done) > 1 else "was"} sent ({"their spend rows are" if len(done) > 1 else "its spend row is"} written), '
                                    f'item {i} and after were not: run the same command again after topping up to finish the batch')
                except SentUnknown:
                    job.update({'state': 'unknown', 'submitted': _now()})
                    save_quote(film, q)
                    add_row(film, _row(q, i, UNKNOWN_JOB))  # it may be charged: it counts against the cap
                    raise
                job.update({'job_id': sent['request_id'], 'state': 'submitted', 'submitted': _now(),
                            'status_path': sent['status_path'], 'response_path': sent['response_path'],
                            'cancel_path': sent['cancel_path']})
                save_quote(film, q)
                add_row(film, _row(q, i, sent['request_id']))
        expired = private and datetime.datetime.now(datetime.timezone.utc) - _when(job['submitted']) > datetime.timedelta(seconds=PRIVATE_LIFE)
        try:
            result = wait(job, k, deadline)
        except HttpError as e:
            if not (expired and e.status in (404, 410)):
                raise
            result = {'error_type': f'http {e.status}', 'error': ''}
        gone = private and bool(up) and all([remove(u, k) for u in up])      # fal has read it: no reason to leave it there
        if 'error_type' not in result:
            try:
                download(dig(result['output'], ep['output']), dest)
            except Gone:
                if not expired:
                    raise
                result = {'error_type': 'http 404', 'error': ''}
        if expired and result.get('error_type') in ('http 404', 'http 410'):      # paid for: its row keeps its price
            job.update({'state': 'failed', 'error_type': EXPIRED, 'finished': _now()})
            save_quote(film, q)
            failed.append(job)
            continue
        if 'error_type' in result:
            job.update({'state': 'failed', 'error_type': result['error_type'], 'error': result['error'], 'finished': _now()})
            set_cost(film, job['job_id'], f'about $0 (failed: {result["error_type"]}, refund unconfirmed)')   # settle reads it
            save_quote(film, q)
            failed.append(job)
            continue
        inputs = [v['file'] for v in q['items'][i - 1]['input'].values() if is_file(v)]
        receipt = {'service': q['service'], 'endpoint': q['endpoint'], 'job_id': job['job_id'],
                   'cost': {'amount': usd, 'currency': 'USD'}, 'cost_eur': eur_i, 'cost_from': f'about ({price_words(q["price"])})',
                   'quote': q['id'], 'submitted': job['submitted'], 'finished': _now(), 'inference_s': result['inference_s'],
                   'file': os.path.basename(dest), 'inputs': inputs}
        if private:
            receipt['upload'] = 'deleted at fal' if gone else f'deleted at fal within {PRIVATE_LIFE // 60} minutes'
        kept = {path: _kept(dig(result['output'], path)) for path in ep.get('keep') or []}
        if kept:
            receipt['result'] = kept
        _write_text(receipt_p, json.dumps(receipt, indent=1, ensure_ascii=False) + '\n')
        job.update({'state': 'done', 'finished': receipt['finished'], 'inference_s': result['inference_s'],
                    'files': [os.path.relpath(dest, os.path.realpath(film))]})
        save_quote(film, q)
        receipts.append(receipt)
    late, failed = [j['item'] for j in failed if j['error_type'] == EXPIRED], [j for j in failed if j['error_type'] != EXPIRED]
    wrong = [f'item {j["item"]} failed at fal ({j["error_type"]}): {j.get("error") or "no words"}' for j in failed]
    if failed:
        wrong[-1] += '; its spend row says $0, no file was written'
    if late:
        wrong.append(f'item{"s" * (len(late) > 1)} {", ".join(map(str, late))}: paid for, but fal keeps such a result for an hour only and it is gone: quote it again')
    wrong += changed
    if held:
        wrong.append(f'item{"s" * (len(held) > 1)} {", ".join(map(str, held))} not sent: {q["for"]} speaks with own recordings now, so no voice is '
                     'made or paid for')
    if wrong:
        raise FalError('; '.join(wrong))
    return receipts


def settle(film):
    """Every fal.ai row still "about $" looked up in fal's billing events and rewritten to the billed amount:
    (settled, not billed yet)."""
    film = _film(film)
    k = key()
    if not k:
        raise NoKey(NO_KEY)
    s = settings()
    rows = [r for _, r in _fal_rows(film)[2]
            if r.get('cost', '').startswith('about $') and r.get('job id') and r['job id'] != UNKNOWN_JOB]
    if not rows:
        return 0, 0
    first = min(datetime.date.fromisoformat(r['date'][:10]) for r in rows) - datetime.timedelta(days=1)
    ids = [r['job id'].strip() for r in rows]
    billed = billing(ids, first.isoformat(), k)
    done = 0
    for jid in ids:
        if jid in billed and set_cost(film, jid, f'${cents(billed[jid])} (€{cents(item_eur(billed[jid], s["eur_per_usd"]))})'):
            done += 1
    return done, len(ids) - done
