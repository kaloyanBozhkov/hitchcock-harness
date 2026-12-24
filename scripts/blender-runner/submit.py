#!/usr/bin/env python3
"""Sends one job to the Mac's job runner (runner.py, #61) and waits for it: for a sandbox that shares this repo folder
with the Mac. Writes harness/blender-jobs/inbox/<id>.json, waits for done/<id>/result.json, prints the job's output
(the last 8 KB of each log) and exits with the job's exit code.
    python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/<script>.py [--timeout 900] -- --film F ...
    python3 scripts/blender-runner/submit.py rhubarb -- -f json -d line.txt line.wav
    python3 scripts/blender-runner/submit.py ffprobe -- -v error -show_format clip.mp4
After the --, the program's arguments (for Blender, the scene script's). The job runs in the repo folder on the Mac, so a
relative path is from the repo folder; an absolute path under this copy of the repo is made relative before it is sent
(the Mac's repo folder is somewhere else). --timeout is the job's limit on the Mac (900 s, at most 3600); --wait how long
this waits for the result, the queue included (the timeout plus 900 s). A stale heartbeat (the runner wrote none for
60 s) stops it at once, before or while it waits.
In a git worktree, <repo>/.claude/worktrees/<name> (#120), run the worktree's own submit.py: the job goes into the main
checkout's queue, and runs in that worktree, with that worktree's last commit; its paths are from the worktree's folder.
Exit: the job's exit code, or 128+N when signal N ended it (a timeout: 143, or 137 when it would not stop). Its own
codes are 200 and up, each with a line starting "submit: [2xx]": 200 the runner is not running; 201 the runner refused
the job (it never ran; the rule is printed); 202 no result within --wait (a job not started yet is taken back); 203 the
runner lost or stopped the job, or failed on it; 204 the inbox is full (50 jobs waiting); 205 a wrong command line; 206
this is a worktree and the Mac's runner was installed before it took jobs from one (nothing was sent).
Standard library only."""
import argparse, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
WORKTREES = os.path.join('.claude', 'worktrees')
WORKTREE_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')   # runner.py's WORKTREE


def main_checkout():
    """(the main checkout, this worktree's name), or (REPO, None) when this is no worktree under .claude/worktrees/. Found by
    where the folder is, never by the path in its .git file: that is another machine's when git ran there."""
    main, name = os.path.dirname(os.path.dirname(os.path.dirname(REPO))), os.path.basename(REPO)
    ours = REPO == os.path.join(main, WORKTREES, name) and os.path.isfile(os.path.join(REPO, '.git')) and os.path.isdir(os.path.join(main, '.git'))
    return (main, name) if ours else (REPO, None)


MAIN, WORKTREE = main_checkout()
JOBS = os.path.join(MAIN, 'harness', 'blender-jobs')
SHOWN = JOBS if WORKTREE else 'harness/blender-jobs'   # the queue's folder in a message: from a worktree, its whole path
HEARTBEAT = os.path.join(JOBS, 'heartbeat')
STALE_S = 60
MAX_WAITING = 50
NOT_RUNNING = "the Mac runner isn't running (scripts/blender-runner/install.sh)"
TOO_OLD = ('the Mac runner was installed before it took jobs from git worktrees; on the Mac, with the main checkout on a branch '
           'that has the new runner, run scripts/blender-runner/install.sh again')
NOT_RUN, REFUSED, NO_RESULT, LOST, FULL, USAGE, OLD = 200, 201, 202, 203, 204, 205, 206


def own(code, text):
    """one of submit's own outcomes: its marked line, and its code"""
    print('submit: [%d] %s' % (code, text), file=sys.stderr)
    return code


def stale():
    """seconds since the runner's last heartbeat, when that is more than STALE_S (inf: none at all); else None"""
    try: age = time.time() - os.stat(HEARTBEAT).st_mtime
    except OSError: return float('inf')
    return age if age > STALE_S else None


def takes_worktrees():
    """whether the runner that wrote the heartbeat says it takes a worktree's jobs"""
    try:
        with open(HEARTBEAT, encoding='utf-8') as fh: return json.load(fh).get('worktrees') is True
    except (OSError, ValueError, AttributeError): return False


def relative(a):
    """an absolute path under this copy of the repo, also as an --x=value, made relative to it"""
    flag, eq, value = a.partition('=') if a.startswith('-') and '=' in a else ('', '', a)
    if value == REPO or value.startswith(REPO + os.sep): value = os.path.relpath(value, REPO)
    return flag + eq + value


def take_back(inbox):
    """the job out of the inbox if the runner has not taken it yet: True when it was"""
    try: os.remove(inbox); return True
    except OSError: return False


def main(argv):
    mine, args = (argv[:argv.index('--')], argv[argv.index('--') + 1:]) if '--' in argv else (argv, [])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('tool', choices=('blender', 'rhubarb', 'ffprobe'))
    ap.add_argument('--script', help='blender only: the scene script, a .py under studio/tools/')
    ap.add_argument('--timeout', type=int, default=900, help='the job\'s limit on the Mac, in seconds (at most 3600)')
    ap.add_argument('--wait', type=float, help='how long to wait for the result, in seconds (the timeout plus 900)')
    try: o = ap.parse_args(mine)
    except SystemExit as e:
        return e.code if not e.code else own(USAGE, 'see submit.py -h')
    if (o.tool == 'blender') != bool(o.script): return own(USAGE, '--script is for a blender job, and a blender job needs one')
    if not 0 < o.timeout <= 3600: return own(USAGE, '--timeout must be 1 to 3600 seconds')
    if WORKTREE and not WORKTREE_NAME.fullmatch(WORKTREE):
        return own(USAGE, "a worktree's folder name may have only letters, digits and . _ - (first a letter or digit), at most 64 of them: "
                   'this is %r; make the worktree again under another name' % WORKTREE)
    if stale() is not None: return own(NOT_RUN, NOT_RUNNING)
    if WORKTREE and not takes_worktrees(): return own(OLD, TOO_OLD)
    try: waiting = sum(1 for f in os.listdir(os.path.join(JOBS, 'inbox')) if f.endswith('.json') and not f.startswith('.'))
    except OSError: waiting = 0
    if waiting >= MAX_WAITING: return own(FULL, '%d jobs are already waiting: try again later' % waiting)

    job_id = '%s-%s' % (time.strftime('%Y%m%d-%H%M%S'), os.urandom(3).hex())
    # an older runner knows no tool of this name, so it refuses the job instead of running it on the main checkout
    tool = '%s@%s' % (o.tool, WORKTREE) if WORKTREE else o.tool
    job = dict(id=job_id, tool=tool, args=[relative(a) for a in args], timeout_s=o.timeout)
    if o.script: job['script'] = relative(o.script)
    inbox = os.path.join(JOBS, 'inbox', job_id + '.json')
    os.makedirs(os.path.dirname(inbox), exist_ok=True)
    tmp = os.path.join(JOBS, 'inbox', '.%s.json.tmp' % job_id)
    with open(tmp, 'w') as fh: json.dump(job, fh, indent=1)
    os.replace(tmp, inbox)
    print('submit: job %s (%s) sent; waiting for the Mac' % (job_id, o.tool), file=sys.stderr, flush=True)

    done = os.path.join(JOBS, 'done', job_id)
    end = time.monotonic() + (o.wait if o.wait is not None else o.timeout + 900)
    while not os.path.exists(os.path.join(done, 'result.json')):
        age = stale()
        if age is not None:
            return own(NOT_RUN, '%s: no heartbeat for %s; %s' % (NOT_RUNNING, 'ever' if age == float('inf') else '%d s' % age,
                       'the job was taken back' if take_back(inbox) else 'the job is left in %s/' % SHOWN))
        if time.monotonic() > end:
            return own(NO_RESULT, 'no result for job %s in time; %s' % (job_id, 'it was taken back, not run' if take_back(inbox)
                       else 'it is still running on the Mac (%s/running/%s/)' % (SHOWN, job_id)))
        time.sleep(0.5)

    with open(os.path.join(done, 'result.json'), encoding='utf-8') as fh: r = json.load(fh)
    for stream, text in ((sys.stdout, r.get('stdout_tail') or ''), (sys.stderr, r.get('stderr_tail') or '')):
        stream.write(text if not text or text.endswith('\n') else text + '\n'); stream.flush()
    logs = 'logs in %s/done/%s/' % (SHOWN, job_id)
    if r.get('refused'): return own(REFUSED, 'job %s refused, never run: %s' % (job_id, r['refused']))
    code = r['exit'] if isinstance(r.get('exit'), int) else 128 + r['signal'] if isinstance(r.get('signal'), int) else None
    why = next(('%s: %s' % (k, r[k]) for k in ('stopped', 'lost', 'error') if r.get(k)), '')
    if code is None or why: return own(LOST, 'job %s did not finish (%s); %s' % (job_id, why or 'no exit code', logs))
    print('submit: job %s (%s) exit %d in %s s%s; %s' % (job_id, o.tool, code, r.get('seconds'), ' (timed out)' if r.get('timed_out') else '', logs), file=sys.stderr)
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
