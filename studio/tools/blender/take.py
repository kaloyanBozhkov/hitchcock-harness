"""One command for a Blender scene's take: its sound and mouth cues, the 1080p beauty render, the clip with its sound, and the
take landed in the app, at 0 credits.

    python tools/blender/take.py --film <film> --id <G> [--script <scene script>] [--phonetic]
    python tools/blender/take.py --film <film> --id <G> --quote     how long the take will need: writes the render quote
    python tools/blender/take.py --film <film> --id <G> --look      a 480p clip with sound to look at; nothing lands
    python tools/blender/take.py --film <film> --id <G> --redo-of N    take N made again after the judge (judge_redo.py start first)
    python tools/blender/take.py --film <film> --id <G> --user-asked   a new take the user asked for: the judge's redos are counted from here

A take, in this order:
  1. what a render would be wasted on is refused first, and no take is made: another run on the scene, no yes on the
     previz, a scene changed since its previz, a line it acts to recorded or changed since, a line with no recording ...
  2. dialogue.py, then lipsync.py, always both: an old cue file can still fit a line that moved to another character
  3. the take's folder and its job id (the app shows the take under way from here) and its spend.md row, 0 cr
  4. the render: the scene script with --beauty final (tools/previz/blender_run.py, or the Mac's job runner from a sandbox)
  5. the clip: the render and the dialogue track, its sound AAC, checked whole, under a name the app doesn't read
  6. cuts.json, record_sent.py, then land.py: the clip gets its name in one step, its card, and its place on the timeline
  7. verify_clip.py, then take_check.py: the numbers of the scene file it was rendered from. What they find never unmakes the take
The scene script is --script, else the one the newest previz take was made from. --phonetic (with --quote and --look too) is
lipsync.py's: for lines that are not English; --method its way of making them.

Written: generations/<G>/takes/take<N>/ holds <G>-take<N>-480p.mp4 (the name every tool finds a take by; it is 1080p),
.jobid, -sent.json, cuts.json, -action.txt, -render.json (record_sent.py's settings) and -run.json (how far the run got);
A redo (--redo-of) changes something or is refused: before any render, when nothing went in that take N didn't have; after a 480p look,
when the fault's frames show take N again. A third in a row is refused, and one that the user's own work has overtaken. Its record,
<G>-take<N>-redo.json, says which take it replaces, what was changed and the how many-th in a row it is. It is never put on the timeline,
not even in the boards' place: the user does that. Take N's --phonetic and --method go on unless another is given. A plain run on a take the
judge found really bad is written down as a redo too; --user-asked makes it the user's own.
--quote writes blender/<G>/<G>-render-quote.json, --look blender/<G>/<G>-look-<n>.mp4.
It is safe to run again. Each run makes the next take and none is written over. A run that fails or is stopped leaves
failed.txt in its take's folder, which the app shows in place of "rendering", also when it is killed outright (guard()).
When only the landing failed or was stopped, the next run lands that render instead of making another, unless the scene has
changed since.
Exit codes: 0 done, 1 refused or failed, 2 no film, no such scene id or no previz take, 3 landed, but not on the timeline
(land.py's reason is printed). ffmpeg and ffprobe on the PATH. Tested by tools/blender/test_take.py."""
import argparse, contextlib, datetime, fcntl, glob, hashlib, itertools, json, math, os, re, shutil, signal, socket, subprocess, sys, threading, time, uuid

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
STUDIO = os.path.dirname(TOOLS)
REPO = os.path.dirname(STUDIO)
RUNNER = os.path.join(REPO, 'scripts', 'blender-runner')
sys.path[:0] = [HERE] + [os.path.join(TOOLS, d) for d in ('lib', 'previz', 'fal')] + [RUNNER]
import blender_run, fallib, film_video, filehash, filmpath, scene_id
import style as styles
from dialogue import Refused, out_dir, take_json
from kit.film import Film
try: import submit                       # the Mac's job runner, from a sandbox
except ImportError: submit = None         # (a studio folder on its own)

DIALOGUE, LIPSYNC = os.path.join(HERE, 'dialogue.py'), os.path.join(HERE, 'lipsync.py')
RENDER = os.path.join(TOOLS, 'previz', 'blender_run.py')
RECORD, VERIFY = (os.path.join(TOOLS, 'takes', f) for f in ('record_sent.py', 'verify_clip.py'))
NUMBERS = os.path.join(HERE, 'take_check.py')
LAND = os.path.join(TOOLS, 'film', 'land.py')
HOUR = 3600                              # s: the longest job the Mac's runner takes
COUNTING = 600                           # s for a take's numbers, the wait for Blender in it: a check that hangs holds nothing up
QUEUE = 4 * HOUR                         # s to wait there for the jobs before ours
BUSY = 9                                 # s a busy Mac's Rhubarb took for each second of a line (lipsync.py's PATIENCE)
LOAD = 1.9                               # a busy Mac over a quiet one: the same 1080p frames took 0.76 to 1.40 s each within ten minutes (2026-12-24)
NO = re.compile(r'^(no|removed|replaced by\b.*)$', re.I)       # a yes card's answers that are no yes (the app's isYes)
ABOUT = 'How far this take\'s run got (tools/blender/take.py).'


class Stopped(Exception):
    """The run was told to stop (a signal)."""


# ---- files and programs

def load(p):
    """a JSON file's data, None when it is missing or doesn't read"""
    try:
        with open(p, encoding='utf-8') as fh: return json.load(fh)
    except (OSError, ValueError):
        return None


def write(p, body):
    """a file written whole: text as it is, anything else as JSON"""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.part', 'w', encoding='utf-8') as fh:
        fh.write(body if isinstance(body, str) else json.dumps(body, indent=1, ensure_ascii=False) + '\n')
    os.replace(p + '.part', p)


def say(text):
    """a line for whoever watches; a run whose watcher is gone goes on"""
    with contextlib.suppress(OSError): print(text, flush=True)


def now(): return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def run(cmd, quiet=False, limit=None, **env):
    """(exit code, its lines) of a program, shown as they come. It gets a process group of its own, stopped with this run, or after limit seconds
    (then Refused); env: more for its environment"""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         errors='replace', start_new_session=True, env=dict(os.environ, **env))
    lines, late = [], threading.Event()
    def stop():
        late.set()
        for sig in (signal.SIGTERM, signal.SIGKILL):
            with contextlib.suppress(ProcessLookupError, subprocess.TimeoutExpired): os.killpg(p.pid, sig); p.wait(10); break
    timer = threading.Timer(limit, stop) if limit else None
    try:
        guard.tell(p.pid)
        if timer: timer.daemon = True; timer.start()
        for l in p.stdout:
            lines.append(l.rstrip())
            if not quiet: say(lines[-1])
        code = p.wait()
        if late.is_set(): raise Refused(1, f'stopped after {limit / 60:g} minutes')
        return code, lines
    except BaseException:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            with contextlib.suppress(ProcessLookupError, subprocess.TimeoutExpired):
                os.killpg(p.pid, sig); p.wait(10); break
        for l in lines:                    # a job the Mac hasn't started is taken back
            m = re.match(r'submit: job (\S+) \(', l)
            if m and submit: submit.take_back(os.path.join(submit.JOBS, 'inbox', m.group(1) + '.json'))
        raise
    finally:
        if timer: timer.cancel()
        guard.tell(0)


def step(cmd, quiet=False):
    """run() of one of the studio's tools; Refused with its last line when it fails"""
    code, lines = run([sys.executable] + cmd, quiet)
    if code: raise Refused(1, re.sub(r'^\w+\.py: ', '', next((l for l in reversed(lines) if l.strip()), f'{os.path.basename(cmd[0])} failed (exit {code})')))
    return lines


@contextlib.contextmanager
def locked(p, busy=None):
    """the lock file p, held; when another run holds it: Refused with the words busy, or a wait without them"""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as fh:
        try: fcntl.flock(fh, fcntl.LOCK_EX | (fcntl.LOCK_NB if busy else 0))
        except BlockingIOError: raise Refused(1, busy)
        yield


class Guard:
    """A process of its own that outlives this one: it reads a pipe that closes when this run ends, however it ends. Then it
    stops the program that was still at work, and marks the take failed when the run could not do that itself."""
    def __init__(self): self.pipe = None

    def start(self, folder):
        r, w = os.pipe()
        subprocess.Popen([sys.executable, os.path.abspath(__file__), '--guard', folder], stdin=r, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        os.close(r); self.pipe = w

    def tell(self, pid):
        if self.pipe is not None:
            with contextlib.suppress(OSError): os.write(self.pipe, b'%d\n' % pid)

    @staticmethod
    def watch(folder):
        for s in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM): signal.signal(s, signal.SIG_IGN)
        pid = int(([b'0'] + sys.stdin.buffer.read().split())[-1])
        if pid:
            with contextlib.suppress(OSError): os.killpg(pid, signal.SIGTERM)
        if os.path.isdir(folder) and not landed(folder) and not os.path.exists(os.path.join(folder, 'failed.txt')):
            fail(folder, 'the run was killed before the take was done')


guard = Guard()


# ---- the take's folder

def stem(folder): return '%s-%s' % (os.path.basename(os.path.dirname(os.path.dirname(folder))), os.path.basename(folder))
def clip_of(folder): return os.path.join(folder, stem(folder) + '-480p.mp4')
def journal_of(folder): return os.path.join(folder, stem(folder) + '-run.json')
def landed(folder): return bool((load(journal_of(folder)) or {}).get('landed'))
def note(folder, **more): write(journal_of(folder), dict(load(journal_of(folder)) or {'about': ABOUT}, **more))


def fail(folder, why):
    """the take marked failed, for the app; a clip already in place stays, and the next run finishes its landing"""
    if not os.path.exists(clip_of(folder)): write(os.path.join(folder, 'failed.txt'), why + '\n')


def process_start():
    """when this process started, as ps says it (UTC): with its number, what the app looks for while the take is made"""
    try: return subprocess.run(['/bin/ps', '-o', 'lstart=', '-p', str(os.getpid())], capture_output=True, text=True, env=dict(os.environ, LC_ALL='C', TZ='UTC')).stdout.strip()
    except OSError: return ''


def takes(gd):
    """{N: folder} of the takes folder's takes"""
    d = os.path.join(gd, 'takes')
    return {int(m.group(1)): os.path.join(d, n) for n in (os.listdir(d) if os.path.isdir(d) else []) for m in [re.match(r'take(\d+)', n)] if m}


def claim(gd):
    """(N, its folder, made): the next take, past every take there is"""
    n = max(takes(gd), default=0) + 1
    os.makedirs(os.path.join(gd, 'takes'), exist_ok=True)
    folder = os.path.join(gd, 'takes', f'take{n}')
    os.mkdir(folder)
    return n, folder


# ---- what a render would be wasted on

def here(F, p):
    """a path inside the film as it is on this machine (a take json from the Mac names the Mac's folder); None outside it"""
    if not isinstance(p, str): return None
    _, sep, rest = p.rpartition(f'/{os.path.basename(F)}/')
    return p if p.startswith(F + os.sep) else os.path.join(F, rest) if sep else None


def film_and_scene(film, gid):
    """(the film's folder, the scene id, its generation folder): Refused unless the scene is on Blender and can land"""
    try: F = filmpath.film_dir(film, who='take.py')
    except SystemExit as e: raise Refused(2, re.sub(r'^take\.py: ', '', str(e.code)))
    G = scene_id.scene_id_key(gid)
    if not G: raise Refused(2, f'{gid!r} is not a scene id (S3, S3b, S3.1)')
    brief = film_video.read_film(F)
    route = film_video.video_of(film_video.brief_video(brief[1])[0] if brief else None, G)
    if route['backend'] != 'blender':
        raise Refused(1, f'{G} is not on Blender: the brief needs its line "- Video: Blender, style <id>"')
    gd = os.path.dirname(out_dir(F, G))
    if os.path.basename(os.path.dirname(gd)) != 'generations': raise Refused(1, f'{G}: a Blender take lands in generations/, and this film has none')
    return F, G, gd


def can_land(F):
    """Refused when land.py or the spend row would fail after the render"""
    for name in ('ffmpeg', 'ffprobe'):
        if not shutil.which(name): raise Refused(1, f'{name} is not installed (./setup.sh)')
    if not isinstance(load(os.path.join(F, 'review', 'cards.json')), dict):
        raise Refused(1, 'review/cards.json is missing or not valid JSON: the take could not land')
    try:
        with open(os.path.join(F, 'spend.md'), encoding='utf-8') as fh: table = fallib._spend_table(fh.read().split('\n'))
    except OSError:
        table = None
    if not table or not {'service', 'job id'} <= set(table[0]): raise Refused(1, fallib.NO_TABLE)


def when(s):
    """an ISO time in seconds, a day alone its end; None when it is neither"""
    try: t = datetime.datetime.fromisoformat(str(s).strip().replace('Z', '+00:00'))
    except ValueError: return None
    return t.timestamp() + (86399 if len(str(s).strip()) == 10 else 0)


def cards(nodes):
    """every card of review/cards.json's sections, those in groups too"""
    for c in nodes or []:
        if isinstance(c, dict):
            yield c
            yield from cards(c.get('cards'))


def covers(text, G):
    """whether a card about text is about scene G: it names G, a run of scenes with G in it ("S1 to S3"), or no scene at all (the
    whole film). A pick-up's name is no scene: a card about FIX-door-S1 alone is not about S1"""
    plain = re.sub(scene_id.FIX_NAME, ' ', text); key = scene_id.scene_sort_key
    named = re.findall(r'\b' + scene_id.SCENE_WORD_L, plain)
    spans = re.findall(r'\b(%s)\s*(?:to|-|–|—)\s*(%s)' % ((scene_id.SCENE_WORD_L,) * 2), plain)
    return G in named or any(key(a) <= key(G) <= key(b) for a, b in spans) or not named and plain == text


def previz_yes(F, G, previz, first):
    """the user's yes on the previz, in words for the spend row: the newest answer on a card that asks for it (its own, or
    the click the app keeps in harness/answers.json). Refused without one, and for the scene's first take also when the
    previz was made again after it"""
    clicks = (load(os.path.join(os.environ.get('HARNESS_DIR') or os.path.join(os.environ.get('HARNESS_APP') or REPO, 'harness'), 'answers.json')) or {}).get(os.path.basename(os.path.realpath(F))) or {}
    asked = []
    for c in cards([{'cards': s.get('cards')} for s in (load(os.path.join(F, 'review', 'cards.json')) or {}).get('sections') or [] if isinstance(s, dict)]):
        if c.get('ask') != 'yes' or c.get('at') != 'previz': continue
        for_ = c.get('for') or c.get('title') or ''
        if not covers(' '.join(map(str, for_)) if isinstance(for_, list) else str(for_), G): continue
        a = c.get('answer') or clicks.get(c.get('id'))
        a = {'option': a} if isinstance(a, str) else a if isinstance(a, dict) else {} if a else None
        asked.append((when((a or {}).get('at') or c.get('updated')) or 0, a, c))
    if not asked: raise Refused(1, f'{G}: no yes on the previz is on file. Show the user the previz on a card ("ask": "yes", "at": "previz") first')
    at, a, c = max(asked, key=lambda x: (x[0], x[1] is None))
    name = c.get('id') or c.get('title')
    if a is None: raise Refused(1, f'{G}: the previz still waits for the user\'s yes ({name})')
    if NO.match(str(a.get('option') or '').strip()): raise Refused(1, f'{G}: the user\'s last answer on the previz is no yes ({name}: {a["option"]})')
    if first and at and os.path.getmtime(previz) > at:
        raise Refused(1, f'{G}: {os.path.basename(previz)[:-5]} was made after the user\'s yes ({name}): ask for a yes on it')
    return f'the yes on the previz ({name}{", " + datetime.date.fromtimestamp(at).isoformat() if at else ""})'


def scene_script(F, G, previz, given):
    """the scene's script: given, else the previz take's own. Refused when the scene has changed since that take"""
    T = load(previz) or {}
    def differs(p, h):                     # (a file outside the film may be another machine's: only what is here is compared)
        q = here(F, p) or p
        if h == 'missing' or '/previz/kit/' in q or q.endswith(('.blend', '.blend.json', '.lock')): return False
        if not os.path.isfile(q): return here(F, p) is not None
        with open(q, 'rb') as fh: return hashlib.sha256(fh.read()).hexdigest()[:16] != h
    changed = [os.path.basename(p) for p, h in (T.get('built_from') or {}).items() if differs(p, h)]
    if changed:
        raise Refused(1, f'{G}: {", ".join(sorted(changed))} changed or went after {os.path.basename(previz)[:-5]}: render the previz again, so the take is what it shows')
    script = os.path.abspath(os.path.expanduser(given)) if given else here(F, T.get('script')) or T.get('script')
    if not script or not os.path.isfile(script): raise Refused(1, f'{G}: the scene script is not there ({given or T.get("script")}): give --script')
    if on_runner() and not submit: raise Refused(1, 'Blender is not installed (./setup.sh)')
    if on_runner() and not os.path.realpath(script).startswith(os.path.realpath(TOOLS) + os.sep):
        raise Refused(1, f'{G}: there is no Blender here, and the Mac\'s job runner takes only a script in studio/tools: run this on the Mac')
    return script


# ---- the render

def on_runner(): return not os.path.isfile(blender_run.BLENDER) and not shutil.which(blender_run.BLENDER)


def blender_job(script, most=HOUR, queue=QUEUE):
    """the program that runs a script in Blender, most seconds at the longest: the slot wrapper, or the Mac's runner from a sandbox"""
    return [RENDER, script] if not on_runner() else [submit.__file__, 'blender', '--script', script, '--timeout', str(most), '--wait', str(most + queue)]


def render(F, G, script, *flags):
    """(its lines, the seconds Blender ran) of one beauty run of the scene; Refused with its reason"""
    code, lines = run([sys.executable, *blender_job(script), '--', '--film', F, '--beauty', *flags])
    if code in (128 + signal.SIGTERM, 128 + signal.SIGKILL) and on_runner():
        raise Refused(1, f'the Mac\'s job runner stopped the render at its limit of an hour: run it on the Mac itself, or split {G}')
    if code:
        at = next((i for i in reversed(range(len(lines))) if re.match(r'previz kit: %s: |submit: \[2|\w*Error: ' % re.escape(G), lines[i])), None)
        if at is None: raise Refused(1, f'the render stopped (exit {code}); its last lines say why')
        more = [l.strip() for l in itertools.takewhile(lambda l: l.startswith('  '), lines[at + 1:])]      # (the grey things, by name)
        raise Refused(1, re.sub(r'^previz kit: [^:]+: |^submit: ', '', lines[at]) + (' ' + '; '.join(more) if more else ''))
    ran = next((float(m.group(1)) for l in reversed(lines) for m in [re.search(r'^blender_run: .* ran ([\d.]+) s', l)] if m), 0.0)
    return lines, ran


def beauty(F, G, script, level):
    """(the mp4 of a beauty render of the scene, whole, on this run's clock and lines; the seconds before its first frame)"""
    lines, ran = render(F, G, script, level)
    name = next((m.group(1) for l in reversed(lines) for m in [re.match(r'WROTE .*?(%s-beauty-\d+\.mp4)$' % re.escape(G), l)] if m), None)
    mp4 = name and os.path.join(F, 'previz', G, 'beauty', name)
    data = load(mp4[:-4] + '.json') if mp4 else None
    if not data or not os.path.isfile(mp4): raise Refused(1, 'the render ended without a clip')
    D = track(F, G)
    same = lambda a: [(l.get('text'), [round(float(t), 3) for t in l['t']]) for l in a.get('lines') or []]
    if (data['fps'], data['frames'], same(data)) != (D['fps'], D['frames'], same(D)):
        raise Refused(1, f'the render\'s length or lines are not the previz take\'s ({D["from"]}): render the previz again')
    return mp4, round(max(0.0, ran - data['beauty']['render_s']), 1)


def track(F, G): return load(os.path.join(out_dir(F, G), f'{G}-dialogue.json'))


def dialogue(F, G):
    """the dialogue track, made again. Refused when a line whose sound the previz's acting follows (its `heard`, kit/talk.py)
    was recorded or changed since: the take would act another scene than the one shown"""
    step([DIALOGUE, '--film', F, '--id', G])
    D = track(F, G); T = load(os.path.join(F, D['from'])) or {}; key = lambda l: (l['who'], l['text'], *l['t']); now = {key(l): l for l in D['lines']}
    same = lambda a, b: a.get('sha1') == b['sha1'] and all(abs(x - y) < 0.002 for x, y in zip((a['offset'], *a['speech']), (b['offset'], *b['speech'])))
    late = [l['text'] for l in T.get('heard') or [] if key(l) in now and not same(l, now[key(l)])]
    if late:
        raise Refused(1, f'{G}: {", ".join(chr(34) + x + chr(34) for x in late)}: recorded or changed after {os.path.basename(D["from"])[:-5]}, and the acting follows the sound: render the previz again')


def cues(F, G, more):
    """the mouth cues, made again from the dialogue track (more: lipsync.py's own flags); the seconds they took"""
    t = time.monotonic(); step([LIPSYNC, '--film', F, '--id', G, *more])
    return time.monotonic() - t


# ---- the clip

def mux(mp4, wav, out):
    """the render with the dialogue track as its sound, at out"""
    r = subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-xerror', '-i', mp4, '-i', wav, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy',
                        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-f', 'mp4', out], capture_output=True, text=True)
    if r.returncode: raise Refused(1, f'ffmpeg could not put the sound on the clip: {(r.stderr.strip().splitlines() or ["no reason given"])[-1]}')


def check_clip(p, size, fps, frames):
    """Refused unless p is what the app, a browser and a phone play: H.264 yuv420p of that size, every frame, and AAC sound,
    both from 0 s and as long as the scene"""
    r = subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-show_entries', 'stream=codec_type,codec_name,pix_fmt,width,height,avg_frame_rate,'
                        'nb_read_packets,start_time,duration', '-of', 'json', p], capture_output=True, text=True)
    got = {s['codec_type']: s for s in (json.loads(r.stdout or '{}').get('streams') or [])}
    v, a = got.get('video') or {}, got.get('audio') or {}
    want = dict(codec_name='h264', pix_fmt='yuv420p', width=size[0], height=size[1], avg_frame_rate=f'{fps}/1', nb_read_packets=str(frames))
    bad = [f'{k} {v.get(k)}, not {x}' for k, x in want.items() if v.get(k) != x]
    if a.get('codec_name') != 'aac': bad.append('no AAC sound')
    half = 0.5 / fps                       # (more would make the clip a frame longer on the timeline)
    bad += [f'the {k} runs from {s.get("start_time")} for {s.get("duration")} s, not {frames / fps:.3f}' for k, s in (('picture', v), ('sound', a))
            if s and (abs(float(s.get('start_time') or 9)) >= half or abs(float(s.get('duration') or 0) - frames / fps) >= half)]
    if bad: raise Refused(1, f'the clip is not whole: {"; ".join(bad)}')


def action(data):
    """the scene in words, for the record: each shot as its board says it, what happens and what is said"""
    def start(x): t = x.get('t') or x.get('at') or 0; return float(t[0] if isinstance(t, list) else t)
    out = []
    for s in data['shots']:
        out.append(f'{s["t0"]:g} to {s["t1"]:g} s, shot {s["id"]}: {s.get("board") or s.get("name") or ""}'.rstrip(': '))
        inside = lambda x: s['t0'] <= start(x) < s['t1']
        out += [f'  {m["who"]}: {m["what"]}' for m in data.get('moves') or [] if m.get('what') and inside(m)]
        out += [f'  {l["who"]}: "{l["text"]}"' for l in data.get('lines') or [] if inside(l)]
    return '\n'.join(out) + '\n'


def settings(F, G, data, previz, script):
    """record_sent.py's settings file, from the render's own record"""
    b = data['beauty']; rel = lambda p: os.path.relpath(p, F)
    if not script.startswith(F + os.sep):  # (an example of the studio's: the film keeps the one that was rendered)
        kept = os.path.join(F, 'blender', G, os.path.basename(script)); os.makedirs(os.path.dirname(kept), exist_ok=True)
        shutil.copyfile(script, kept); script = kept
    return dict(engine='eevee', samples=b['samples'], resolution=f'{min(b["size"])}p', aspect_ratio=data['ratio'], fps=data['fps'],
                duration=round(data['frames'] / data['fps'], 3), style=b['style'], blend=b['blend'], script=rel(script), set=None, cast=b['cast'],
                lipsync=b['lipsync'], previz_take=rel(previz), final=False)


def finish(F, G, n, folder, *flags):
    """the take's end, from its finished render: the clip, its records, the landing (flags: land.py's own) and the checks. Safe to
    do again"""
    J, name = load(journal_of(folder)), stem(folder)
    mp4, wav = os.path.join(F, J['beauty']), os.path.join(out_dir(F, G), f'{G}-dialogue.wav')
    data, clip, part = load(mp4[:-4] + '.json'), clip_of(folder), clip_of(folder) + '.part'
    again = J.get('redo')                  # (a redo is put in the film by the user alone, whatever stands in its place now)
    if again: flags = {*flags, '--no-timeline'}
    if not os.path.exists(clip):
        mux(mp4, wav, part)
        try: check_clip(part, Film(F).size(min(data['beauty']['size'])), data['fps'], data['frames'])
        except Refused: note(folder, useless=True); raise          # (landing it again would refuse it again)
        write(os.path.join(folder, 'cuts.json'), {'cuts': [round(round(s['t0'] * data['fps']) / data['fps'], 6) for s in data['shot_plan'] if s['t0'] > 0]})
        words, sets = (os.path.join(folder, f'{name}-{x}') for x in ('action.txt', 'render.json'))
        write(words, action(data)); write(sets, settings(F, G, data, os.path.join(F, J['previz']), J['script']))
        step([RECORD, F, '--backend', 'blender', '--id', G, '--take', str(n), '--job', J['job'], '--settings', sets, '--prompt', words, '--submitted', J['started']])
    with locked(os.path.join(F, 'blender', '.landing.lock')):       # (land.py reads and writes the film's cards and its cut)
        code, lines = run([sys.executable, LAND, F, '--kind', 'take', '--backend', 'blender', '--id', G, '--take', str(n), '--job', J['job'],
                           '--file', clip if os.path.exists(clip) else part, '--credits', '0', '--title', f'{G} take {n} (Blender 1080p)',
                           '--section', f'{G} · take {n} · landed · {datetime.date.today().isoformat()}', *flags])
    if code not in (0, 2) or not os.path.exists(clip): raise Refused(1, next((l for l in reversed(lines) if l.strip()), 'land.py failed'))
    note(folder, landed=now())
    with contextlib.suppress(FileNotFoundError): os.remove(os.path.join(folder, 'failed.txt'))
    if again: judge().came(F, G, n, again)
    say(f'{G} take {n} landed: {os.path.relpath(clip, F)}, 0 credits' + ('; it is not put in the film, that is the user\'s to do' if again else ''))
    if again and again.get('plain'): say(f'{G} take {n} counts as redo number {again["number"]} in a row. A take the user asks for is made with --user-asked')
    try: verify(F, folder)
    except Exception as e: say(f'checks: not finished ({e}); the take has landed')
    try: count(F, G, os.path.join(folder, name + '-numbers.json'), '--take', str(n))
    except Exception as e: say(f'numbers: not measured ({e}); the take has landed')
    say(f'judge due: {G} take {n}')
    return 3 if code else 0


def cuts_seen(c):
    """check.json's cuts in words: those the camera makes inside a shot are told apart, they are meant"""
    inside = [x for x in c['cuts'] if any(abs(x - m) < 0.1 for m in c.get('meant_cuts') or [])]; other = [x for x in c['cuts'] if x not in inside]
    return f'cuts seen at {other or "none"}' + (f', and at {inside} inside a shot, where the camera is meant to cut' if inside else '')


def verify(F, folder):
    """verify_clip.py's checks of the landed take, said in a line"""
    if run([sys.executable, VERIFY, folder, '--film', F], quiet=True)[0]: run([sys.executable, VERIFY, folder, '--film', F, '--no-stt'], quiet=True)
    c = load(os.path.join(folder, 'check.json')) or {}
    say('checks: ' + ('did not run' if not c else ', '.join([
        'words not heard (no Whisper here)' if 'transcript' not in c else 'every word is there' if c.get('words_match', True) else f'words missing {c["missing"]}, extra {c["extra"]}',
        cuts_seen(c), f'look at {c["sheet"]}'])))


def count(F, G, out, *which):
    """take_check.py's numbers (which: its flags) as it wrote them to out; None, with the reason said, when it could not, or not within COUNTING.
    It renders nothing, so it doesn't wait for the renders (on the Mac itself; a job of its runner stands in their line)"""
    try: code, lines = run([sys.executable, *blender_job(NUMBERS, COUNTING, 0), '--', '--film', F, '--id', G, *which], quiet=True, limit=COUNTING, BLENDER_RUN_LANE='fast')
    except Refused as e: say(f'numbers: not measured ({e})'); return None
    A = load(out) if not code else None
    if A: bad = [n for n in A['numbers'] if not n['ok']]; say(f'numbers: {len(A["numbers"]) - len(bad)} hold' + (f', {len(bad)} past their limit: ' + ', '.join(f'{n["name"]} ({n["who"]}, frame {n["frame"]})' for n in bad) if bad else ''))
    else: say('numbers: not measured (' + next((l.strip() for l in reversed(lines) if re.search(r'take_check: |Error|submit: ', l)), f'exit {code}') + ')')
    return A


# ---- the three commands

def pinned(F):
    """{TAG: (cid, version)} of the film's cast list"""
    c = (load(os.path.join(F, 'blender', 'cast.json')) or {}).get('cast') or {}
    return {t: (p.get('cid'), p.get('version')) for t, p in c.items() if isinstance(p, dict)}


def still_true(F, G, J, previz, script, more):
    """whether a render that never landed is the scene as it is now: its previz the newest, the same script, sound, characters
    and style (scene_script() has seen to the scene's files)"""
    data = load(os.path.join(F, J['beauty'][:-4] + '.json')); wav = os.path.join(out_dir(F, G), f'{G}-dialogue.wav')
    if not data or J['previz'] != os.path.relpath(previz, F) or J['script'] != script or J['wav_sha1'] != filehash.sha1(wav) \
            or J.get('flags', []) != more: return False
    b, pins, style = data['beauty'], pinned(F), styles.load(None, film=F)
    return b['style'] == {'id': style['id'], 'version': style['version']} and b['samples'] == style['render']['samples_final'] \
        and all(pins.get(t) == (c['cid'], c['version']) for t, c in b['cast'].items())


def left_over(F, G, gd, previz, script, more):
    """the run before this one, when it never landed its take: its exit code when its render is landed now, else None, and a new
    take is made. A landing that failed is tried once more; one that was stopped doesn't count. A render of the scene as it was
    before a change never takes the boards' place"""
    def late_card(n, folder):              # in the app's list already: its card, and nothing more
        try: guarded(folder, lambda: finish(F, G, n, folder, '--no-timeline'))
        except Refused as e: say(f'{G} take {n} has no card in the app yet: {e}')
    if not takes(gd): return None
    *older, (n, folder) = sorted(takes(gd).items())
    for k, d in older:                     # (a card that failed before is tried on every run)
        if os.path.exists(clip_of(d)) and (load(journal_of(d)) or {}).get('beauty') and not landed(d): late_card(k, d)
    J = load(journal_of(folder))
    if not J or J.get('landed'): return None
    if J.get('beauty') and not J.get('useless') and J.get('failed', 0) < 2 and still_true(F, G, J, previz, script, more):
        say(f'{G} take {n} was rendered and never landed: landing it now, nothing is rendered. Run this again for a new take')
        return guarded(folder, lambda: finish(F, G, n, folder))
    if os.path.exists(clip_of(folder)): late_card(n, folder)
    else: fail(folder, J.get('why') or ('the scene changed before it landed' if J.get('beauty') else 'the run was killed before the take was done'))
    return None


def same_flags(old, new):
    """lipsync.py's flags for a redo: the take's own, but the way of making the cues that is asked for now"""
    way = lambda x: x[x.index('--method'):][:2] if '--method' in x else []
    return (['--phonetic'] if '--phonetic' in old + new else []) + (way(new) or way(old))


def make(F, G, gd, script, more, redo_of=None, asked=False):
    """the take (see the module doc); the exit code. redo_of: the take the judge has made again; asked: the user asked for this one"""
    can_land(F)
    redo = judge().ready(F, G, gd, redo_of) if redo_of is not None else None if asked else judge().follows(F, G, gd)
    if redo: more = same_flags((load(journal_of(takes(gd)[redo['replaces']])) or {}).get('flags') or [], more)
    previz = take_json(F, G)
    first = not any(os.path.exists(clip_of(d)) and (landed(d) or not load(journal_of(d))) for d in takes(gd).values())
    go = previz_yes(F, G, previz, first)
    script = scene_script(F, G, previz, script)
    q = load(quote_path(F, G)) or {}
    if not isinstance(q.get('minutes'), (int, float)): q = {}
    if on_runner() and q and q['minutes'] * 60 > HOUR:
        raise Refused(1, f'{G} needs up to {math.ceil(q["minutes"])} minutes, and a job on the Mac\'s runner gets an hour: run it on the Mac itself, or split the scene')
    dialogue(F, G)                         # (a line recorded again since makes another track)
    old = left_over(F, G, gd, previz, script, more)
    if old is not None: return old
    cues(F, G, more)
    D = track(F, G)
    if redo_of is not None:
        redo = dict(redo, went_in=judge().went_in(F, G, redo_of, previz))
        say(f'{G}: changed since take {redo_of}: {redo["went_in"]}; a look at 480p first')
        small = beauty(F, G, script, 'draft')[0]
        try: redo['look'] = judge().look_shows_it(F, G, redo_of, redo, small, look_count); say(f'{G}: {redo["look"]}')
        finally:                           # (it was for this one question: nothing is left behind, however often)
            for p in (small, small[:-4] + '.json'):
                with contextlib.suppress(FileNotFoundError): os.remove(p)
        judge().ready(F, G, gd, redo_of)   # (the look took minutes: the user may have been at the scene)
    elif redo:
        say(f'{G}: the judge\'s redos go on: this take is written down as number {redo["number"]} in a row, made after take {redo["replaces"]}. {(" ".join(more) + " goes on. ") if more else ""}If the user asked for it, stop this and run it with --user-asked')
    n, folder = claim(gd)
    job = str(uuid.uuid4()); again = f'take {redo["replaces"]} made again' if redo else ''
    def work():
        if redo: write(os.path.join(folder, f'{G}-take{n}-redo.json'), redo)
        note(folder, job=job, started=now(), previz=os.path.relpath(previz, F), script=script, flags=more, recordings={l['id']: l['sha1'] for l in D['lines']},
             **({'redo': dict({k: redo[k] for k in ('replaces', 'number')}, plain=redo_of is None)} if redo else {}))
        write(os.path.join(folder, f'{G}-take{n}.jobid'), job + '\n')
        with locked(os.path.join(F, 'blender', '.landing.lock')):
            fallib.add_row(F, {'date': datetime.date.today().isoformat(), 'stage': '7 Takes', 'service': 'Blender (local) · EEVEE 1080p', 'job id': job,
                               'units': f'{D["frames"] / D["fps"]:g} s', 'rate': '0 cr', 'cost': '0 cr', 'version or take': f'{G} take {n}',
                               'purpose': f'{G}, {"first take" if first else again if redo else "rendered again"}', "the user's go": go})
        say(f'{G} take {n} is under way (job {job}){"; about %s" % minutes_words(q) if q else ""}')
        mp4, build_s = beauty(F, G, script, 'final')
        note(folder, beauty=os.path.relpath(mp4, F), build_s=build_s, **scene_file(F, mp4), wav_sha1=filehash.sha1(os.path.join(out_dir(F, G), f'{G}-dialogue.wav')),
             cues_sha1={p: filehash.sha1(os.path.join(F, p)) for p in load(mp4[:-4] + '.json')['beauty']['lipsync']['cues'] if os.path.isfile(os.path.join(F, p))})
        return finish(F, G, n, folder)
    return guarded(folder, work)


def judge():
    """judge_redo.py, which reads this module: loaded only when a take is made"""
    import judge_redo; return judge_redo


def guarded(folder, work):
    """work() on a take's folder; whatever ends it early, the take is marked failed and no part of a clip is left"""
    guard.start(folder)
    note(folder, host=socket.gethostname(), platform=sys.platform, pid=os.getpid(), pid_start=process_start())
    try: return work()
    except BaseException as e:
        why = str(e) if isinstance(e, (Refused, Stopped)) else f'{type(e).__name__}: {e}'
        with contextlib.suppress(OSError):
            for p in glob.glob(os.path.join(glob.escape(folder), '*.part')): os.remove(p)
            J = load(journal_of(folder)) or {}
            fail(folder, why); note(folder, why=why, failed=J.get('failed', 0) + (bool(J.get('beauty')) and not isinstance(e, Stopped)))
        raise


def scene_file(F, mp4):
    """{blend_sha1}: the hash of the scene file a render came from, so that its numbers are never another's; {} without one"""
    p = os.path.join(F, load(mp4[:-4] + '.json')['beauty'].get('blend') or ''); return dict(blend_sha1=filehash.sha1(p)) if os.path.isfile(p) else {}


def look_count(F, G, small):
    """the numbers of a redo's 480p look, on the scene file it was rendered from (which the drafts share)"""
    out = os.path.join(F, 'blender', G, f'{G}-look-numbers.json'); blend = load(small[:-4] + '.json')['beauty'].get('blend')
    if not blend: return None
    try: return count(F, G, out, '--blend', os.path.join(F, blend), '--clip', small, '--out', out)
    finally:
        for p in (out, out[:-len('-numbers.json')] + '-heads.json'):
            with contextlib.suppress(FileNotFoundError): os.remove(p)


def look(F, G, script, more):
    """the scene at 480p with its sound, to look at: no take, no yes needed"""
    script = scene_script(F, G, take_json(F, G), script)
    dialogue(F, G); cues(F, G, more)
    mp4 = beauty(F, G, script, 'draft')[0]
    out = os.path.join(F, 'blender', G, os.path.basename(mp4).replace('-beauty-', '-look-'))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    mux(mp4, os.path.join(out_dir(F, G), f'{G}-dialogue.wav'), out)
    say(f'{G}: a quick look at 480p, not a take: {os.path.relpath(out, F)}')
    return 0


def quote_path(F, G): return os.path.join(F, 'blender', G, f'{G}-render-quote.json')


def minutes_words(q):
    """a quote's minutes as the app says them: "4 to 7 min", "1 min" """
    lo, hi = math.ceil(q.get('minutes_low') or q['minutes']), math.ceil(q['minutes'])
    words = lambda m: f'{m} min' if m < 60 else f'{m // 60} h' + (f' {m % 60} min' if m % 60 else '')
    return words(hi) if lo >= hi else f'{lo} to {hi} min' if hi < 60 else f'{words(lo)} to {words(hi)}'


def measured(F, G, style, previz):
    """[(s a frame, s before the first)] of the scene's own takes, rendered from this previz with the style as it is now"""
    out = []
    for p in glob.glob(os.path.join(glob.escape(os.path.join(F, 'generations', G)), 'takes', '*', '*-run.json')):
        J = load(p) or {}; d = load(os.path.join(F, J['beauty'][:-4] + '.json')) if J.get('beauty') and J.get('previz') == os.path.relpath(previz, F) else None
        if d and d['beauty']['samples'] == style['render']['samples_final'] and d['beauty']['style'] == {k: style[k] for k in ('id', 'version')}: out.append((d['beauty']['render_s'] / d['frames'], J.get('build_s', 0.0)))
    return out


def stills(F, G, script):
    """the same, measured on the scene now: the stills of --check, three a shot, at the take's own size and samples"""
    there = lambda: {p: os.stat(p).st_mtime_ns for p in glob.glob(os.path.join(glob.escape(os.path.join(F, 'previz', G, 'beauty', 'check')), 'shot*.png'))}
    before = there()
    ran = render(F, G, script, 'final', '--check')[1]
    at = sorted(t / 1e9 for p, t in there().items() if before.get(p) != t)
    each = [b - a for a, b in zip(at, at[1:])]              # (the first still also builds the scene and its shaders)
    if not each: raise Refused(1, f'{G}: the check render left no stills to measure')
    return [(s, max(0.0, ran - sum(each))) for s in each]


def quote(F, G, script, more):
    """the scene's render quote, a range, as nobody knows how busy the Mac was when it was measured or will be: LOAD's root under
    the quickest frame, to the slowest, or LOAD times the quickest where that is more. The scene's own takes of its newest
    previz are the measure; before the first, a few stills of it: another scene can be many times as heavy"""
    previz = take_json(F, G); script = scene_script(F, G, previz, script)
    dialogue(F, G); cues_s = cues(F, G, more)
    D, style = track(F, G), styles.load(None, film=F); samples = style['render']['samples_final']
    takes_ = measured(F, G, style, previz); got = takes_ or stills(F, G, script)
    each, built = zip(*got)
    lo, hi = min(each) / LOAD ** 0.5, max(max(each), LOAD * min(each))
    heard = sum(l['sound'][1] - l['sound'][0] for p in glob.glob(os.path.join(glob.escape(out_dir(F, G)), f'{G}-mouth-*.json'))
                for l in (load(p) or {}).get('lines') or [] if l.get('method') == 'rhubarb')
    most = BUSY * heard; cues_s = min(cues_s, most)       # (more was a wait in the runner's queue)
    low, high = lo * D['frames'] + min(built) + cues_s, hi * D['frames'] + LOAD * max(built) + most
    q = dict(minutes=math.ceil(high / 6) / 10, minutes_low=math.ceil(low / 6) / 10, resolution='1080p', written=datetime.date.today().isoformat(),
             basis=f'{D["frames"]} frames at {lo:.2f} to {hi:.2f} s each with {samples} samples, measured on '
                   f'{"%d take%s of %s" % (len(takes_), "s" * (len(takes_) > 1), G) if takes_ else "%d stills of %s" % (len(got) + 1, G)}'
                   f'; a wait for another render is not in it')
    write(quote_path(F, G), q)
    say(f'{G}: 0 credits, {minutes_words(q)} to render ({q["basis"]}) → {os.path.relpath(quote_path(F, G), F)}')
    if q['minutes'] * 60 > HOUR: say(f'{G}: over an hour is more than a job on the Mac\'s runner gets: it can only be rendered on the Mac itself')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog='take.py', description='A Blender scene\'s take: rendered, with its sound, and landed in the app.')
    ap.add_argument('--film'); ap.add_argument('--id', required=True); ap.add_argument('--script', help='the scene script (the newest previz take\'s)')
    ap.add_argument('--method', choices=('rhubarb', 'loudness'), help='how every line\'s mouth cues are made (lipsync.py\'s flag)')
    ap.add_argument('--phonetic', action='store_true', help='for lines in a language other than English (lipsync.py\'s flag)')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--quote', action='store_true', help='measure how long the take needs and write its render quote; no take')
    g.add_argument('--look', action='store_true', help='a quick 480p clip with sound; no take')
    g.add_argument('--redo-of', type=int, metavar='N', help='take N made again after the judge: judge_redo.py start first')
    g.add_argument('--user-asked', action='store_true', help='the user asked for this take: it is no redo of the judge\'s, whose count starts again')
    a = ap.parse_args(argv)
    def stop(sig, frame): raise Stopped('the run was stopped')
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop); signal.signal(signal.SIGHUP, signal.SIG_IGN)
    try:
        F, G, gd = film_and_scene(a.film, a.id)
        with locked(os.path.join(F, 'blender', G, '.take.lock'), f'{G} is being rendered by another run of take.py: wait for it, or stop it first'):
            more = (['--phonetic'] if a.phonetic else []) + (['--method', a.method] if a.method else [])
            return quote(F, G, a.script, more) if a.quote else look(F, G, a.script, more) if a.look else make(F, G, gd, a.script, more, a.redo_of, a.user_asked)
    except (Refused, Stopped, styles.StyleError, fallib.FalError) as e:
        print(f'take.py: {e}', file=sys.stderr)
        return getattr(e, 'code', 1) if isinstance(e, Refused) else 1


if __name__ == '__main__':
    if sys.argv[1:2] == ['--guard']: sys.exit(Guard.watch(sys.argv[2]))
    sys.exit(main())
