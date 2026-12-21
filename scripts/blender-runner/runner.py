#!/usr/bin/env python3
"""The Mac's job runner (#61): runs the Blender, Rhubarb and ffprobe jobs a sandbox writes into harness/blender-jobs/
of this repo folder (which the sandbox shares live), one at a time and in order, and writes each one's result beside it,
so nobody has to carry runs between the sandbox and the Mac. launchd keeps it running once
scripts/blender-runner/install.sh is run; README.md beside it says what a job may do and why.
    python3 scripts/blender-runner/runner.py [--once]
--once runs what is in the inbox, then exits (the tests); without it, it looks for a new job every second, for ever.

The queue, under harness/blender-jobs/: a job is inbox/<id>.json; it moves to running/<id>/job.json while it runs, and
then, whole, to done/<id>/ with result.json, stdout.log and stderr.log. `heartbeat` is written every second (also while
a job runs), so submit.py and the Settings page can tell the runner is alive. Each job adds one JSON line to
harness/blender-runner.log: when, its id, tool and script, its arguments (cut at 200 characters), its exit and seconds.

A job: {"id": "[a-z0-9-]{1,64}" (its file's name), "tool": "blender" | "rhubarb" | "ffprobe", "script": a .py under
studio/tools/ (Blender only), "args": [strings], "timeout_s": 900 (at most 3600)}. Anything else is refused and never
runs: result.json says why under "refused". The rules:
  - the script, with every link followed, must be a .py file inside studio/tools/;
  - an argument (or the value of an --x=value) that looks like a path out of the folder (it starts with / or ~, or has
    a .. in it) must, with every link followed, land inside the repo or inside studio/assets (a link to another disk);
  - no NUL in any string. Nothing goes through a shell: each job is one program and its argument list.
The programs: Blender always goes through studio/tools/previz/blender_run.py (its slots, its memory check and its
beauty lane), the job's args being the scene script's (a -- is put in front when the first is not one); Rhubarb is
RHUBARB_BIN, else the one setup installed (~/Library/Application Support/hitchcock-harness/rhubarb/), else rhubarb on
the PATH; ffprobe is HARNESS_FFPROBE, else ffprobe on the PATH. BLENDER_BIN, RHUBARB_BIN and HARNESS_FFPROBE come from
the environment, else from the repo's .env.local (launchd gives the runner neither the app's settings nor a login PATH).
Each job runs in the repo folder, in a process group of its own: past timeout_s the whole group is stopped (TERM, then
KILL 5 s later), and anything of it still alive when the job ends is killed too. result.json: {exit, signal, started,
finished, seconds, refused?, timed_out?, stopped?, error?, stdout_tail, stderr_tail}; the tails are the last 8 KB of each
log, the whole logs stay beside it. A job left in running/ by a runner that stopped (the Mac restarted) is moved
to done/ at the next start with "lost" in its result. Standard library only, Python 3.9 or later."""
import fcntl, json, os, re, shutil, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.realpath(os.path.dirname(os.path.dirname(HERE)))
JOBS = os.path.join(REPO, 'harness', 'blender-jobs')
INBOX, RUNNING, DONE = (os.path.join(JOBS, d) for d in ('inbox', 'running', 'done'))
HEARTBEAT = os.path.join(JOBS, 'heartbeat')
LOG = os.path.join(REPO, 'harness', 'blender-runner.log')
TOOLS_DIR = os.path.join(REPO, 'studio', 'tools')
BLENDER_RUN = os.path.join(TOOLS_DIR, 'previz', 'blender_run.py')
SETUP_RHUBARB = os.path.expanduser('~/Library/Application Support/hitchcock-harness/rhubarb/rhubarb')
ID = re.compile(r'[a-z0-9-]{1,64}')
TOOLS = ('blender', 'rhubarb', 'ffprobe')
SETTINGS = ('BLENDER_BIN', 'RHUBARB_BIN', 'HARNESS_FFPROBE')
TIMEOUT_S, MAX_TIMEOUT_S = 900, 3600
TAIL = 8192
POLL_S = 1.0
GRACE_S = 5


class Refused(Exception):
    """a job that may not run, with the reason"""


class Stop(BaseException):
    """launchd (or a person) stops the runner: the running job's group is stopped with it"""


def now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


def write_json(path, data):
    """written beside and moved in, so a reader never sees half a file"""
    tmp = '%s.%d.tmp' % (path, os.getpid())
    with open(tmp, 'w') as fh: json.dump(data, fh, indent=1)
    os.replace(tmp, path)


def setting(name):
    """the environment, else the last NAME= line of the repo's .env.local, as setup.sh reads it: export, quotes and a
    trailing " # comment" taken off, a leading ~/ made the home folder"""
    if os.environ.get(name): return os.environ[name]
    found = None
    try:
        with open(os.path.join(REPO, '.env.local'), encoding='utf-8') as fh:
            for line in fh:
                m = re.match(r'\s*(?:export\s+)?%s=(.*)$' % name, line)
                if m: found = m.group(1)
    except OSError:
        return None
    if found is None: return None
    v = re.sub(r'\s+#.*$', '', found).strip().strip('"\'')
    return os.path.expanduser(v) if v.startswith('~/') else v or None


def executable(p):
    return bool(p) and os.path.isfile(p) and os.access(p, os.X_OK)


def program(tool):
    """the program a Rhubarb or ffprobe job runs, or None"""
    if tool == 'rhubarb':
        for p in (setting('RHUBARB_BIN'), SETUP_RHUBARB):
            if executable(p): return p
        return shutil.which('rhubarb')
    return setting('HARNESS_FFPROBE') or shutil.which('ffprobe')


def inside(path, root):
    return path == root or path.startswith(root + os.sep)


def checked_arg(a):
    """refused unless every path-like part of the argument lands inside the repo or studio/assets"""
    if not isinstance(a, str): raise Refused('args must be strings')
    if '\0' in a: raise Refused('an argument has a NUL byte')
    roots = (REPO, os.path.realpath(os.path.join(REPO, 'studio', 'assets')))
    for part in [a] + ([a.split('=', 1)[1]] if a.startswith('-') and '=' in a else []):
        if part.startswith(('/', '~')) or '..' in part.split('/'):
            real = os.path.realpath(os.path.join(REPO, os.path.expanduser(part)))
            if not any(inside(real, r) for r in roots): raise Refused('a path outside the repo: %s' % part[:200])
    return a


def plan(job, name):
    """(argv, timeout_s) for a job, or Refused"""
    if not isinstance(job, dict): raise Refused('a job is a JSON object')
    if not isinstance(job.get('id'), str) or not ID.fullmatch(job['id']): raise Refused('id must be 1 to 64 of a-z, 0-9 and -')
    if job['id'] != name: raise Refused('the id is not the file name (%s.json)' % name)
    tool = job.get('tool')
    if tool not in TOOLS: raise Refused('unknown tool %r: blender, rhubarb or ffprobe' % (tool,))
    args = job.get('args', [])
    if not isinstance(args, list): raise Refused('args must be a list of strings')
    args = [checked_arg(a) for a in args]
    t = job.get('timeout_s', TIMEOUT_S)
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 < t <= MAX_TIMEOUT_S:
        raise Refused('timeout_s must be a number of seconds above 0, at most %d' % MAX_TIMEOUT_S)
    script = job.get('script')
    if tool != 'blender':
        if script is not None: raise Refused('only a blender job has a script')
        exe = program(tool)
        if not exe: raise Refused('no %s on this Mac: %s' % (tool, 'run ./setup.sh, or set RHUBARB_BIN in .env.local' if tool == 'rhubarb' else 'brew install ffmpeg, or set HARNESS_FFPROBE in .env.local'))
        return [exe] + args, t
    if not isinstance(script, str) or not script or '\0' in script: raise Refused('a blender job needs its script (a .py under studio/tools/)')
    real = os.path.realpath(os.path.join(REPO, script))
    if not inside(real, os.path.realpath(TOOLS_DIR)) or not real.endswith('.py') or not os.path.isfile(real):
        raise Refused('the script must be a .py file inside studio/tools/ (links followed): %s' % script[:200])
    return [sys.executable, BLENDER_RUN, real] + (args if args[:1] == ['--'] else ['--'] + args), t


def kill_group(pid, sig):
    try: os.killpg(pid, sig)
    except (ProcessLookupError, PermissionError): pass


def stop(p):
    """the job's whole group: TERM, then KILL GRACE_S later; its exit"""
    kill_group(p.pid, signal.SIGTERM)
    try: p.wait(GRACE_S)
    except subprocess.TimeoutExpired:
        kill_group(p.pid, signal.SIGKILL); p.wait()
    return p.returncode


def tail(path):
    try:
        with open(path, 'rb') as fh:
            fh.seek(max(0, os.path.getsize(path) - TAIL))
            return fh.read().decode('utf-8', 'replace')
    except OSError:
        return ''


def beat(job_id):
    try: write_json(HEARTBEAT, dict(at=now(), pid=os.getpid(), job=job_id))
    except OSError: pass


def run(argv, timeout, folder, job_id):
    """(exit code, timed out): the job in its own process group, its output into the folder's two logs"""
    with open(os.path.join(folder, 'stdout.log'), 'wb') as out, open(os.path.join(folder, 'stderr.log'), 'wb') as err:
        try:
            p = subprocess.Popen(argv, cwd=REPO, env=dict(os.environ, **{k: v for k in SETTINGS for v in [setting(k)] if v}),
                                 stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True)
        except OSError as e:
            raise Refused('could not start %s: %s' % (os.path.basename(argv[0]), e))
        end = time.monotonic() + timeout
        try:
            while True:
                beat(job_id)
                try: return p.wait(POLL_S), False
                except subprocess.TimeoutExpired: pass
                if time.monotonic() > end: return stop(p), True
        except BaseException:
            stop(p); raise
        finally:
            kill_group(p.pid, signal.SIGKILL)   # anything of the job's still alive once it is over


def log(job, folder_id, result):
    job = job if isinstance(job, dict) else {}
    args = job.get('args') if isinstance(job.get('args'), list) else []
    line = dict(at=result['finished'], id=folder_id, tool=job.get('tool') if isinstance(job.get('tool'), str) else None,
                script=job.get('script') if isinstance(job.get('script'), str) else None, args=' '.join(map(str, args))[:200],
                exit=result['exit'], signal=result['signal'], seconds=result['seconds'])
    line.update({k: result[k] for k in ('refused', 'timed_out', 'lost', 'stopped', 'error') if k in result})
    try:
        with open(LOG, 'a') as fh: fh.write(json.dumps(line) + '\n')
    except OSError:
        pass


def finish(folder_id, job, result):
    """result.json written, the folder moved whole to done/ (where submit.py waits for it), the log line added"""
    write_json(os.path.join(RUNNING, folder_id, 'result.json'), result)
    os.replace(os.path.join(RUNNING, folder_id), os.path.join(DONE, folder_id))
    log(job, folder_id, result)


def folder_for(name):
    """the folder a job runs and lands in: its id, or, for a file named against the rules or an id already used, a new
    name (the job is refused then)"""
    base = name if ID.fullmatch(name) else 'bad-%s' % (re.sub(r'[^a-z0-9-]+', '-', name.lower()).strip('-')[:40] or 'job')
    folder, n = base, 1
    while os.path.lexists(os.path.join(RUNNING, folder)) or os.path.lexists(os.path.join(DONE, folder)):
        n += 1; folder = '%s-%d' % (base, n)
    return folder


def process(path):
    name = os.path.basename(path)[:-len('.json')]
    folder_id = folder_for(name)
    folder = os.path.join(RUNNING, folder_id)
    os.makedirs(folder)
    try: os.replace(path, os.path.join(folder, 'job.json'))
    except OSError:   # taken back by submit.py meanwhile
        os.rmdir(folder); raise
    started, t0, job = now(), time.monotonic(), None
    result = dict(exit=None, signal=None, started=started)
    try:
        try:
            with open(os.path.join(folder, 'job.json'), encoding='utf-8') as fh: job = json.load(fh)
        except (ValueError, OSError) as e:
            raise Refused('not a JSON job: %s' % e)
        if folder_id != name: raise Refused('id %s was already used' % name if ID.fullmatch(name) else 'the file name is not a job id')
        argv, timeout = plan(job, name)
        rc, timed_out = run(argv, timeout, folder, folder_id)
        result.update(exit=rc if rc >= 0 else None, signal=-rc if rc < 0 else None)
        if timed_out: result['timed_out'] = True
    except Refused as e:
        result['refused'] = str(e)
    except (Stop, KeyboardInterrupt):
        result['stopped'] = 'the runner was stopped while this job ran'
        raise
    except Exception as e:
        result['error'] = 'the runner failed on this job: %s: %s' % (type(e).__name__, e)
    finally:
        result.update(finished=now(), seconds=round(time.monotonic() - t0, 1),
                      stdout_tail=tail(os.path.join(folder, 'stdout.log')), stderr_tail=tail(os.path.join(folder, 'stderr.log')))
        finish(folder_id, job, result)


def recover():
    """jobs a stopped runner left in running/ go to done/, marked lost (they did not finish here)"""
    for folder_id in sorted(os.listdir(RUNNING)):
        if os.path.exists(os.path.join(DONE, folder_id)): continue
        result = dict(exit=None, signal=None, started=None, finished=now(), seconds=0, lost='the runner stopped while this job ran',
                      stdout_tail=tail(os.path.join(RUNNING, folder_id, 'stdout.log')), stderr_tail=tail(os.path.join(RUNNING, folder_id, 'stderr.log')))
        try:
            with open(os.path.join(RUNNING, folder_id, 'job.json'), encoding='utf-8') as fh: job = json.load(fh)
        except (ValueError, OSError):
            job = None
        finish(folder_id, job, result)


def next_job(skip):
    """the oldest inbox/<name>.json (written first; then by name); a name starting with . is a file still being written"""
    found = []
    for f in os.listdir(INBOX):
        p = os.path.join(INBOX, f)
        if f.startswith('.') or not f.endswith('.json') or p in skip: continue
        try: found.append((os.stat(p).st_mtime_ns, f, p))
        except OSError: pass
    return min(found)[2] if found else None


def on_term(*_):
    raise Stop()


def main():
    if any(a in ('-h', '--help') for a in sys.argv[1:]): print(__doc__); return 0
    for d in (INBOX, RUNNING, DONE): os.makedirs(d, exist_ok=True)
    lock = open(os.path.join(JOBS, 'runner.lock'), 'w')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('another runner is already running for %s' % REPO, file=sys.stderr); return 1
    signal.signal(signal.SIGTERM, on_term)
    once, skip = '--once' in sys.argv[1:], set()
    try:
        recover()
        while True:
            beat(None)
            path = next_job(skip)
            if path:
                try: process(path)
                except Exception as e:   # one job's trouble never ends the runner: its file is not tried again
                    print('%s: %s: %s' % (now(), os.path.basename(path), e), file=sys.stderr, flush=True)
                    skip.add(path)
                continue
            if once: return 0
            time.sleep(POLL_S)
    except (Stop, KeyboardInterrupt):
        return 0


if __name__ == '__main__':
    sys.exit(main())
