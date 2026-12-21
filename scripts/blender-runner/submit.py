#!/usr/bin/env python3
"""Sends one job to the Mac's job runner (runner.py, #61) and waits for it: for a sandbox that shares this repo folder
with the Mac. Writes harness/blender-jobs/inbox/<id>.json, waits for done/<id>/result.json, prints the job's output
(the last 8 KB of each log) and exits with the job's exit code.
    python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/<script>.py [--timeout 900] -- --film F ...
    python3 scripts/blender-runner/submit.py rhubarb -- -f json -o out.json line.wav
    python3 scripts/blender-runner/submit.py ffprobe -- -v error -show_format clip.mp4
After the --, the program's arguments (for Blender, the scene script's). The job runs in the repo folder on the Mac, so a
relative path is from the repo folder; an absolute path under this copy of the repo is made relative before it is sent
(the Mac's repo folder is somewhere else). --timeout is the job's limit on the Mac (900 s, at most 3600); --wait how long
this waits for the result, the queue included (the timeout plus 900 s). A stale heartbeat (the runner wrote none for
60 s) stops it at once, before or while it waits.
Exit: the job's exit code, or 128+N when signal N ended it (a timeout: 143, or 137 when it would not stop). Its own
codes are 200 and up, each with a line starting "submit: [2xx]": 200 the runner is not running; 201 the runner refused
the job (it never ran; the rule is printed); 202 no result within --wait (a job not started yet is taken back); 203 the
runner lost or stopped the job, or failed on it; 204 the inbox is full (50 jobs waiting); 205 a wrong command line.
Standard library only."""
import argparse, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
JOBS = os.path.join(REPO, 'harness', 'blender-jobs')
HEARTBEAT = os.path.join(JOBS, 'heartbeat')
STALE_S = 60
MAX_WAITING = 50
NOT_RUNNING = "the Mac runner isn't running (scripts/blender-runner/install.sh)"
NOT_RUN, REFUSED, NO_RESULT, LOST, FULL, USAGE = 200, 201, 202, 203, 204, 205


def own(code, text):
    """one of submit's own outcomes: its marked line, and its code"""
    print('submit: [%d] %s' % (code, text), file=sys.stderr)
    return code


def stale():
    """seconds since the runner's last heartbeat, when that is more than STALE_S (inf: none at all); else None"""
    try: age = time.time() - os.stat(HEARTBEAT).st_mtime
    except OSError: return float('inf')
    return age if age > STALE_S else None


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
    if stale() is not None: return own(NOT_RUN, NOT_RUNNING)
    try: waiting = sum(1 for f in os.listdir(os.path.join(JOBS, 'inbox')) if f.endswith('.json') and not f.startswith('.'))
    except OSError: waiting = 0
    if waiting >= MAX_WAITING: return own(FULL, '%d jobs are already waiting: try again later' % waiting)

    job_id = '%s-%s' % (time.strftime('%Y%m%d-%H%M%S'), os.urandom(3).hex())
    job = dict(id=job_id, tool=o.tool, args=[relative(a) for a in args], timeout_s=o.timeout)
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
                       'the job was taken back' if take_back(inbox) else 'the job is left in harness/blender-jobs/'))
        if time.monotonic() > end:
            return own(NO_RESULT, 'no result for job %s in time; %s' % (job_id, 'it was taken back, not run' if take_back(inbox)
                       else 'it is still running on the Mac (harness/blender-jobs/running/%s/)' % job_id))
        time.sleep(0.5)

    with open(os.path.join(done, 'result.json'), encoding='utf-8') as fh: r = json.load(fh)
    for stream, text in ((sys.stdout, r.get('stdout_tail') or ''), (sys.stderr, r.get('stderr_tail') or '')):
        stream.write(text if not text or text.endswith('\n') else text + '\n'); stream.flush()
    logs = 'logs in harness/blender-jobs/done/%s/' % job_id
    if r.get('refused'): return own(REFUSED, 'job %s refused, never run: %s' % (job_id, r['refused']))
    code = r['exit'] if isinstance(r.get('exit'), int) else 128 + r['signal'] if isinstance(r.get('signal'), int) else None
    why = next(('%s: %s' % (k, r[k]) for k in ('stopped', 'lost', 'error') if r.get(k)), '')
    if code is None or why: return own(LOST, 'job %s did not finish (%s); %s' % (job_id, why or 'no exit code', logs))
    print('submit: job %s (%s) exit %d in %s s%s; %s' % (job_id, o.tool, code, r.get('seconds'), ' (timed out)' if r.get('timed_out') else '', logs), file=sys.stderr)
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
