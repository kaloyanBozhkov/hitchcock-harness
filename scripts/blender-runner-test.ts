// npx tsx scripts/blender-runner-test.ts
// The Mac's job runner (scripts/blender-runner/, #61), run for real on stand-ins in a temp copy of the parts it needs:
// runner.py, submit.py, install.sh and uninstall.sh, and studio/tools/previz/blender_run.py. Blender (BLENDER_BIN),
// Rhubarb (RHUBARB_BIN, read from .env.local) and ffprobe (HARNESS_FFPROBE) are small scripts that write each call to
// calls.log; the Blender one runs its -P script with python3 and exits as Blender does (0 when it raises, unless
// --python-exit-code says otherwise). Jobs run and give their exit code and log tails; a raising scene script fails
// through blender_run.py; every refusal (an unknown tool, a bad id, a script outside studio/tools/ or a link out of it,
// a path out of the repo, a timeout over 3600, a NUL, a file that is no JSON) runs nothing and the runner goes on; jobs
// run one at a time, in order; a timeout ends the job's whole process tree; a job a stopped runner left is marked
// lost. submit.py fails fast on a stale heartbeat, and with a live runner prints the job's output and exits with its
// code. install.sh and uninstall.sh run with a temp HOME and a stand-in launchctl that starts the plist's program (the
// real one is never called): the plist parses with plistlib, a second install leaves it, a new Python reloads it,
// uninstall stops and removes it. The temp folder is deleted after.
import { spawn, spawnSync, type ChildProcess } from 'node:child_process';
import { chmodSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, realpathSync, rmSync, symlinkSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'blender-runner-test-')));
const app = path.join(root, 'app');
const bin = path.join(root, 'bin');
const home = path.join(root, 'home');
const CALLS = path.join(root, 'calls.log');
const RUNNER_DIR = path.join(app, 'scripts', 'blender-runner');
const TOOLS = path.join(app, 'studio', 'tools');
const JOBS = path.join(app, 'harness', 'blender-jobs');
const LABEL = 'com.hitchcock-harness.blender-runner';
for (const d of [RUNNER_DIR, path.join(TOOLS, 'previz'), path.join(TOOLS, 't'), path.join(app, 'studio', 'assets', 'films', 'F'), path.join(root, 'outside'), bin, home]) mkdirSync(d, { recursive: true });

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 1500)}`}`); throw new Error(`failed: ${what}`); }
  console.log(`ok · ${what}`);
}
const script = (file: string, body: string) => { writeFileSync(file, body); chmodSync(file, 0o755); return file; };
const python = spawnSync('python3', ['-c', 'import sys; print(sys.executable)'], { encoding: 'utf8' }).stdout.trim();
const calls = () => (existsSync(CALLS) ? readFileSync(CALLS, 'utf8').split('\n').filter(Boolean) : []);
const json = (file: string) => JSON.parse(readFileSync(file, 'utf8')) as Record<string, unknown>;
/** a process that still runs (a zombie nobody has reaped yet counts as gone) */
const alive = (pid: number) => {
  try { process.kill(pid, 0); } catch { return false; }
  try { return readFileSync(`/proc/${pid}/stat`, 'utf8').split(') ')[1]?.[0] !== 'Z'; } catch { return true; }
};

// ---- the repo's parts, copied
for (const f of ['runner.py', 'submit.py', 'install.sh', 'uninstall.sh']) copyFileSync(path.resolve('scripts', 'blender-runner', f), path.join(RUNNER_DIR, f));
for (const f of ['install.sh', 'uninstall.sh']) chmodSync(path.join(RUNNER_DIR, f), 0o755);
copyFileSync(path.resolve('studio', 'tools', 'previz', 'blender_run.py'), path.join(TOOLS, 'previz', 'blender_run.py'));

// ---- the stand-ins
symlinkSync(python, path.join(bin, 'python3'));
script(path.join(bin, 'uname'), '#!/bin/sh\necho "${STUB_OS:-Darwin}"\n');
const BLENDER = script(path.join(root, 'Blender'), `#!${python}
import os, subprocess, sys
a = sys.argv[1:]
with open(os.environ['CALLS'], 'a') as f: f.write('Blender ' + ' '.join(a) + '\\n')
p = a.index('-P')
code = int(a[a.index('--python-exit-code') + 1]) if '--python-exit-code' in a[:p] else 0
r = subprocess.run([sys.executable, a[p + 1]] + (a[a.index('--') + 1:] if '--' in a else []))
sys.exit(code if r.returncode else 0)
`);
const RHUBARB = script(path.join(root, 'rhubarb-bin'), '#!/bin/sh\necho "rhubarb $*" >> "$CALLS"\necho "cues for $*"\necho "rhubarb warns" >&2\nexit 3\n');
const FFPROBE = script(path.join(root, 'ffprobe-bin'), '#!/bin/sh\necho "ffprobe $*" >> "$CALLS"\necho \'{"format": {}}\'\n');
writeFileSync(path.join(app, '.env.local'), `HARNESS_PORT=8800\nRHUBARB_BIN="${RHUBARB}"   # a build of my own\n`);
// the scene scripts: one fine, one that raises, one that sleeps with a child of its own, one that notes its start and end
script(path.join(TOOLS, 't', 'ok.py'), 'import sys\nprint("scene ok", " ".join(sys.argv[1:]))\nprint("scene warns", file=sys.stderr)\n');
script(path.join(TOOLS, 't', 'raise.py'), 'raise RuntimeError("the scene failed")\n');
script(path.join(TOOLS, 't', 'sleep.py'), `import os, subprocess, sys, time
child = subprocess.Popen(['sleep', '60'])
with open(sys.argv[-1], 'w') as f: f.write('%d %d' % (os.getpid(), child.pid))
time.sleep(60)
`);
script(path.join(TOOLS, 't', 'order.py'), `import sys, time
with open(sys.argv[-1], 'a') as f: f.write('%s start %f\\n' % (sys.argv[-2], time.time()))
time.sleep(0.3)
with open(sys.argv[-1], 'a') as f: f.write('%s end %f\\n' % (sys.argv[-2], time.time()))
`);
writeFileSync(path.join(root, 'outside', 'evil.py'), 'print("escaped")\n');
symlinkSync(path.join(root, 'outside', 'evil.py'), path.join(TOOLS, 't', 'link.py'));
writeFileSync(path.join(app, 'studio', 'loose.py'), 'print("not a tool")\n');

const env = (more: Record<string, string> = {}): NodeJS.ProcessEnv => ({
  PATH: `${bin}:/usr/bin:/bin`, HOME: home, CALLS, PYTHONDONTWRITEBYTECODE: '1', BLENDER_BIN: BLENDER, HARNESS_FFPROBE: FFPROBE, MEM_CHECK: '0',
  BLENDER_RUN_PREFIX: path.join(root, 'line', 'line'), BLENDER_RUN_LOG: path.join(root, 'line', 'runs.log'), ...more,
} as unknown as NodeJS.ProcessEnv);

let stamp = Date.now() / 1000 - 600;
/** a job in the inbox, written in order (each a second after the one before) */
function job(name: string, body: unknown): void {
  mkdirSync(path.join(JOBS, 'inbox'), { recursive: true });
  const file = path.join(JOBS, 'inbox', `${name}.json`);
  writeFileSync(file, typeof body === 'string' ? body : JSON.stringify(body));
  stamp += 1;
  utimesSync(file, stamp, stamp);
}
const once = () => spawnSync(python, [path.join(RUNNER_DIR, 'runner.py'), '--once'], { encoding: 'utf8', env: env(), timeout: 60_000 });
const result = (id: string) => json(path.join(JOBS, 'done', id, 'result.json'));
const logLines = () => readFileSync(path.join(app, 'harness', 'blender-runner.log'), 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l) as Record<string, unknown>);

function runs(): void {
  console.log('\n== jobs');
  job('ok-1', { id: 'ok-1', tool: 'blender', script: 'studio/tools/t/ok.py', args: ['--film', path.join(app, 'studio', 'assets', 'films', 'F'), '--res', '540'] });
  job('raise-1', { id: 'raise-1', tool: 'blender', script: 'studio/tools/t/raise.py', args: ['--', '--film', 'F'] });
  job('rh-1', { id: 'rh-1', tool: 'rhubarb', args: ['-f', 'json', 'studio/assets/films/F/line.wav'] });
  job('ff-1', { id: 'ff-1', tool: 'ffprobe', args: ['-v', 'error', '-show_format', 'studio/assets/films/F/a.mp4'] });
  const r = once();
  check('the runner runs the inbox and exits 0 (--once)', r.status === 0, r);
  const ok = result('ok-1');
  check('a Blender job: exit 0, the scene\'s output in the tail (blender_run.py streams both into its stdout)', ok.exit === 0 && ok.signal === null && String(ok.stdout_tail).includes('scene ok --film ') && String(ok.stdout_tail).includes('scene warns') && !('refused' in ok), ok);
  check('…through blender_run.py (its final line), with a -- put in front of the args', String(ok.stdout_tail).includes('blender_run: render slot 0') && calls().some((c) => c.startsWith('Blender -b --python-exit-code 1 --disable-autoexec -P ') && c.endsWith(`ok.py -- --film ${path.join(app, 'studio', 'assets', 'films', 'F')} --res 540`)), { ok, calls: calls() });
  check('…its folder in done/: job.json, result.json and the two whole logs; running/ and the inbox empty', ['job.json', 'result.json', 'stderr.log', 'stdout.log'].every((f) => existsSync(path.join(JOBS, 'done', 'ok-1', f))) && !readdirSync(path.join(JOBS, 'running')).length && !readdirSync(path.join(JOBS, 'inbox')).length);
  check('…started, finished and seconds', typeof ok.started === 'string' && typeof ok.finished === 'string' && typeof ok.seconds === 'number', ok);
  const raised = result('raise-1');
  check('a scene script that raises: exit 1 (blender_run.py passes it through)', raised.exit === 1 && String(raised.stdout_tail).includes('RuntimeError: the scene failed') && String(raised.stdout_tail).trim().endsWith(', exit 1'), raised);
  const rh = result('rh-1');
  check('a Rhubarb job: RHUBARB_BIN from .env.local, its exit 3 and both tails', rh.exit === 3 && rh.stdout_tail === 'cues for -f json studio/assets/films/F/line.wav\n' && rh.stderr_tail === 'rhubarb warns\n', rh);
  check('an ffprobe job: HARNESS_FFPROBE, exit 0', result('ff-1').exit === 0 && calls().includes('ffprobe -v error -show_format studio/assets/films/F/a.mp4'), result('ff-1'));
  const lines = logLines();
  check('one log line a job: id, tool, script, exit, seconds', lines.map((l) => `${l.id} ${l.tool} ${l.script} ${l.exit}`).join() === 'ok-1 blender studio/tools/t/ok.py 0,raise-1 blender studio/tools/t/raise.py 1,rh-1 rhubarb null 3,ff-1 ffprobe null 0' && lines.every((l) => typeof l.seconds === 'number'), lines);

  console.log('\n== refused, nothing run');
  writeFileSync(CALLS, '');
  const long = 'x'.repeat(5000);
  const refusals: [string, unknown, string][] = [
    ['ref-outside', { id: 'ref-outside', tool: 'blender', script: 'studio/loose.py' }, 'the script must be a .py file inside studio/tools/'],
    ['ref-link', { id: 'ref-link', tool: 'blender', script: 'studio/tools/t/link.py' }, 'the script must be a .py file inside studio/tools/'],
    ['ref-dots', { id: 'ref-dots', tool: 'blender', script: 'studio/tools/../loose.py' }, 'the script must be a .py file inside studio/tools/'],
    ['ref-abs-script', { id: 'ref-abs-script', tool: 'blender', script: path.join(root, 'outside', 'evil.py') }, 'the script must be a .py file inside studio/tools/'],
    ['ref-noscript', { id: 'ref-noscript', tool: 'blender', args: [] }, 'a blender job needs its script'],
    ['ref-tool', { id: 'ref-tool', tool: 'bash', args: ['-c', 'echo hi'] }, "unknown tool 'bash'"],
    ['ref-script-ff', { id: 'ref-script-ff', tool: 'ffprobe', script: 'studio/tools/t/ok.py' }, 'only a blender job has a script'],
    ['Bad_ID', { id: 'Bad_ID', tool: 'ffprobe', args: [] }, 'the file name is not a job id'],
    ['ref-mismatch', { id: 'another-id', tool: 'ffprobe', args: [] }, 'the id is not the file name'],
    ['ref-abs', { id: 'ref-abs', tool: 'ffprobe', args: ['/etc/passwd'] }, 'a path outside the repo: /etc/passwd'],
    ['ref-abs-flag', { id: 'ref-abs-flag', tool: 'blender', script: 'studio/tools/t/ok.py', args: ['--out=/tmp/x.json'] }, 'a path outside the repo: /tmp/x.json'],
    ['ref-up', { id: 'ref-up', tool: 'ffprobe', args: ['../outside/evil.py'] }, 'a path outside the repo: ../outside/evil.py'],
    ['ref-home', { id: 'ref-home', tool: 'ffprobe', args: ['~/secret'] }, 'a path outside the repo: ~/secret'],
    ['ref-long', { id: 'ref-long', tool: 'ffprobe', args: [`/${long}`] }, 'a path outside the repo: /xxx'],
    ['ref-nul', { id: 'ref-nul', tool: 'ffprobe', args: ['a\u0000b'] }, 'an argument has a NUL byte'],
    ['ref-argtype', { id: 'ref-argtype', tool: 'ffprobe', args: [1] }, 'args must be strings'],
    ['ref-timeout', { id: 'ref-timeout', tool: 'ffprobe', args: [], timeout_s: 3601 }, 'timeout_s must be a number of seconds above 0, at most 3600'],
    ['ref-json', '{"id": "ref-json", "tool":', 'not a JSON job'],
    ['ref-list', '[1, 2]', 'a job is a JSON object'],
  ];
  for (const [name, body] of refusals) job(name, body);
  job('after-1', { id: 'after-1', tool: 'ffprobe', args: ['last'] });
  const r2 = once();
  check('the runner goes on after every malformed job (exit 0)', r2.status === 0, r2);
  for (const [name, , why] of refusals) {
    const folder = name === 'Bad_ID' ? 'bad-bad-id' : name;
    const res = result(folder);
    check(`refused: ${name} (${why})`, String(res.refused ?? '').includes(why) && res.exit === null && existsSync(path.join(JOBS, 'done', folder, 'job.json')), res);
  }
  check('…none of them ran a program, the job after them did', calls().join('|') === 'ffprobe last', calls());
  check('…the log keeps the reason, and never a long argument whole', logLines().every((l) => JSON.stringify(l).length < 1000) && logLines().some((l) => l.id === 'ref-long' && String(l.refused).startsWith('a path outside the repo')), logLines().slice(-3));
  job('ok-1', { id: 'ok-1', tool: 'ffprobe', args: [] });
  once();
  check('an id already used: refused, the first one\'s folder left as it is', String(result('ok-1-2').refused) === 'id ok-1 was already used' && result('ok-1').exit === 0);

  console.log('\n== in order, one at a time');
  const order = path.join(app, 'studio', 'assets', 'order.txt');   // inside the repo: a path out of it is refused
  for (const tag of ['c', 'a', 'b']) job(`order-${tag}`, { id: `order-${tag}`, tool: 'blender', script: 'studio/tools/t/order.py', args: [tag, order] });
  once();
  const ev = readFileSync(order, 'utf8').trim().split('\n').map((l) => l.split(' '));
  check('three jobs ran in the order they were written, each after the last had ended', ev.map((e) => `${e[0]} ${e[1]}`).join() === 'c start,c end,a start,a end,b start,b end' && ev.every((e, i) => i === 0 || Number(e[2]) >= Number(ev[i - 1][2])), ev);

  console.log('\n== the timeout');
  const pids = path.join(app, 'studio', 'assets', 'pids.txt');
  job('slow-1', { id: 'slow-1', tool: 'blender', script: 'studio/tools/t/sleep.py', args: [pids], timeout_s: 1 });
  const t0 = Date.now();
  once();
  const slow = result('slow-1');
  const [scenePid, childPid] = readFileSync(pids, 'utf8').split(' ').map(Number);
  check('past timeout_s: stopped, timed_out, ended by a signal', slow.timed_out === true && slow.exit === null && slow.signal === 15 && Date.now() - t0 < 15_000, slow);
  check('…the whole tree is gone: the scene script and its own child', !alive(scenePid) && !alive(childPid), { scenePid, childPid });

  console.log('\n== a job a stopped runner left');
  mkdirSync(path.join(JOBS, 'running', 'left-1'), { recursive: true });
  writeFileSync(path.join(JOBS, 'running', 'left-1', 'job.json'), JSON.stringify({ id: 'left-1', tool: 'ffprobe', args: [] }));
  writeFileSync(path.join(JOBS, 'running', 'left-1', 'stdout.log'), 'half way\n');
  once();
  check('moved to done/ at the next start, marked lost, its output kept', String(result('left-1').lost).includes('the runner stopped') && result('left-1').stdout_tail === 'half way\n' && !existsSync(path.join(JOBS, 'running', 'left-1')));
}

async function submits(): Promise<void> {
  console.log('\n== submit.py');
  const submit = (args: string[], more: Record<string, string> = {}) => {
    const t0 = Date.now();
    const r = spawnSync(python, [path.join(RUNNER_DIR, 'submit.py'), ...args], { encoding: 'utf8', env: env(more), timeout: 60_000 });
    return { code: r.status, out: r.stdout, err: r.stderr, secs: (Date.now() - t0) / 1000 };
  };
  rmSync(path.join(JOBS, 'heartbeat'), { force: true });
  const none = submit(['ffprobe', '--', '-v', 'error']);
  const HINT = "the Mac runner isn't running (scripts/blender-runner/install.sh)";
  check('no heartbeat: fails at once with the install hint, exit 69, nothing sent', none.code === 69 && none.err.includes(HINT) && none.secs < 5 && !readdirSync(path.join(JOBS, 'inbox')).length, none);
  writeFileSync(path.join(JOBS, 'heartbeat'), '{}');
  const old = Date.now() / 1000 - 120;
  utimesSync(path.join(JOBS, 'heartbeat'), old, old);
  const stale = submit(['ffprobe', '--', '-v', 'error']);
  check('a heartbeat 2 minutes old: the same', stale.code === 69 && stale.err.includes(HINT) && stale.secs < 5, stale);
  check('--script only with blender, and blender needs one', submit(['blender', '--', 'x']).code === 2 && submit(['ffprobe', '--script', 'studio/tools/t/ok.py']).code === 2);

  const runner: ChildProcess = spawn(python, [path.join(RUNNER_DIR, 'runner.py')], { env: env(), stdio: 'ignore' });
  try {
    for (let i = 0; i < 100 && (() => { try { return json(path.join(JOBS, 'heartbeat')).pid !== runner.pid; } catch { return true; } })(); i++) await new Promise((r) => setTimeout(r, 100));
    const film = path.join(app, 'studio', 'assets', 'films', 'F');
    const ok = submit(['blender', '--script', path.join(TOOLS, 't', 'ok.py'), '--timeout', '60', '--', '--film', film, `--out=${film}/x.json`]);
    check('a live runner: the job\'s output printed, exit 0', ok.code === 0 && ok.out.includes('scene ok --film studio/assets/films/F --out=studio/assets/films/F/x.json') && /submit: job \d{8}-\d{6}-[0-9a-f]{6} \(blender\) exit 0 in [\d.]+ s; logs in harness\/blender-jobs\/done\//.test(ok.err), ok);
    check('…paths under this copy of the repo sent relative, the script too', logLines().some((l) => l.script === 'studio/tools/t/ok.py' && String(l.args).startsWith('--film studio/assets/films/F')), logLines().slice(-1));
    const raised = submit(['blender', '--script', 'studio/tools/t/raise.py']);
    check('a scene script that raises: exit 1', raised.code === 1 && raised.out.includes('RuntimeError: the scene failed'), raised);
    const rh = submit(['rhubarb', '--', 'studio/assets/films/F/line.wav']);
    check('Rhubarb\'s exit 3 is submit\'s', rh.code === 3 && rh.out === 'cues for studio/assets/films/F/line.wav\n' && rh.err.includes('rhubarb warns'), rh);
    const refused = submit(['blender', '--script', 'studio/loose.py']);
    check('refused: exit 126 and the reason', refused.code === 126 && refused.err.includes('(refused: the script must be a .py file inside studio/tools/'), refused);
    const timed = submit(['blender', '--script', 'studio/tools/t/sleep.py', '--timeout', '1', '--', path.join(app, 'studio', 'assets', 'pids2.txt')]);
    check('timed out: 128+15', timed.code === 143 && timed.err.includes('(timed out)'), timed);
    const hb = json(path.join(JOBS, 'heartbeat'));
    check('the heartbeat names the runner', hb.pid === runner.pid && 'job' in hb, hb);
  } finally {
    runner.kill('SIGTERM');
  }
  await new Promise((r) => setTimeout(r, 1500));
  check('the runner stops on TERM', runner.exitCode === 0, runner.exitCode);
  const late = submit(['ffprobe', '--wait', '1', '--', 'x']);
  check('no result within --wait (the heartbeat still fresh): exit 124, the job taken back from the inbox', late.code === 124 && late.err.includes('it was taken back, not run') && !readdirSync(path.join(JOBS, 'inbox')).length, late);
}

function installs(): void {
  console.log('\n== install.sh and uninstall.sh');
  const STATE = path.join(root, 'launchd');
  mkdirSync(STATE);
  // launchctl: print, bootstrap (starts the plist's program, as launchd would) and bootout (stops it)
  script(path.join(bin, 'launchctl'), `#!${python}
import os, plistlib, signal, subprocess, sys, time
a = sys.argv[1:]
with open(os.environ['CALLS'], 'a') as f: f.write('launchctl ' + ' '.join(a) + '\\n')
state = os.environ['STUB_LAUNCHD']
def pidfile(label): return os.path.join(state, label + '.pid')
def loaded(label):
    try: pid = int(open(pidfile(label)).read())
    except OSError: return None
    try: os.kill(pid, 0)
    except OSError: return None
    try: return None if open('/proc/%d/stat' % pid).read().split(') ')[1][0] == 'Z' else pid
    except OSError: return pid
if a[0] == 'print': sys.exit(0 if loaded(a[1].split('/')[-1]) else 113)
if a[0] == 'bootstrap':
    p = plistlib.load(open(a[2], 'rb'))
    if loaded(p['Label']): sys.exit(5)
    out = open(p['StandardOutPath'], 'a')
    env = dict(p['EnvironmentVariables'], HOME=os.environ['HOME'], CALLS=os.environ['CALLS'])
    child = subprocess.Popen(p['ProgramArguments'], cwd=p['WorkingDirectory'], env=env, stdout=out, stderr=out, start_new_session=True)
    open(pidfile(p['Label']), 'w').write(str(child.pid))
    sys.exit(0)
if a[0] == 'bootout':
    label = a[1].split('/')[-1]; pid = loaded(label)
    if not pid: sys.exit(3)
    os.kill(pid, signal.SIGTERM)
    for _ in range(50):
        try: os.waitpid(pid, os.WNOHANG)
        except ChildProcessError: pass
        if not loaded(label): break
        time.sleep(0.1)
    os.remove(pidfile(label)); sys.exit(0)
sys.exit(64)
`);
  const PLIST = path.join(home, 'Library', 'LaunchAgents', `${LABEL}.plist`);
  const sh = (file: string, more: Record<string, string> = {}) => {
    writeFileSync(CALLS, '');
    const r = spawnSync('/bin/bash', [path.join(RUNNER_DIR, file)], { encoding: 'utf8', env: env({ STUB_LAUNCHD: STATE, HH_RUNNER_WAIT_S: '10', ...more }), timeout: 60_000 });
    return { code: r.status, out: `${r.stdout}${r.stderr}`, calls: calls().filter((c) => c.startsWith('launchctl ')) };
  };
  const plist = () => JSON.parse(spawnSync(python, ['-c', 'import json, plistlib, sys; print(json.dumps(plistlib.load(open(sys.argv[1], "rb"))))', PLIST], { encoding: 'utf8' }).stdout) as {
    Label: string; ProgramArguments: string[]; WorkingDirectory: string; RunAtLoad: boolean; KeepAlive: boolean; EnvironmentVariables: Record<string, string>; StandardOutPath: string;
  };
  const uid = String(process.getuid?.() ?? spawnSync('id', ['-u'], { encoding: 'utf8' }).stdout.trim());
  const runnerPid = () => Number(readFileSync(path.join(STATE, `${LABEL}.pid`), 'utf8'));

  const linux = sh('install.sh', { STUB_OS: 'Linux' });
  check('not a Mac: nothing installed, exit 1', linux.code === 1 && linux.out.includes('the runner is for a Mac') && !existsSync(PLIST) && !linux.calls.length, linux);

  const fresh = sh('install.sh');
  check('a first install: the plist written and loaded, the runner\'s heartbeat seen, exit 0', fresh.code === 0 && existsSync(PLIST) && fresh.calls.includes(`launchctl bootstrap gui/${uid} ${PLIST}`) && fresh.out.includes('  ok    the Blender job runner is running'), fresh);
  const p = plist();
  check('…the plist parses (plistlib): its label, the runner with the python3 on the PATH, the repo folder, at load and kept alive', p.Label === LABEL && p.ProgramArguments.join(' ') === `${path.join(bin, 'python3')} ${path.join(app, 'scripts', 'blender-runner', 'runner.py')}` && p.WorkingDirectory === app && p.RunAtLoad === true && p.KeepAlive === true && p.EnvironmentVariables.PATH.startsWith('/opt/homebrew/bin:') && p.StandardOutPath === path.join(app, 'harness', 'blender-runner.out.log'), p);
  const first = runnerPid();
  check('…the runner it started is alive', alive(first), first);

  const again = sh('install.sh');
  check('again: left as it is, not loaded again', again.code === 0 && again.out.includes('(left as it is)') && !again.calls.some((c) => c.startsWith('launchctl bootstrap')) && runnerPid() === first, again);

  mkdirSync(path.join(app, 'studio', '.venv', 'bin'), { recursive: true });
  symlinkSync(python, path.join(app, 'studio', '.venv', 'bin', 'python'));
  const venv = sh('install.sh');
  check('the studio\'s venv appears: the plist changes and is loaded again (out, then in)', venv.code === 0 && plist().ProgramArguments[0] === path.join(app, 'studio', '.venv', 'bin', 'python') && venv.calls.join('|').includes(`launchctl bootout gui/${uid}/${LABEL}|launchctl bootstrap gui/${uid} ${PLIST}`) && !alive(first) && alive(runnerPid()), venv);

  const second = runnerPid();
  const off = sh('uninstall.sh');
  check('uninstall: stopped and the plist removed', off.code === 0 && off.calls.includes(`launchctl bootout gui/${uid}/${LABEL}`) && !existsSync(PLIST) && off.out.includes('  ok    stopped the Blender job runner') && !alive(second), off);
  const offAgain = sh('uninstall.sh');
  check('…again: nothing to do, exit 0', offAgain.code === 0 && offAgain.out.includes('not installed (nothing to do)') && !offAgain.calls.some((c) => c.startsWith('launchctl bootout')), offAgain);
}

async function main(): Promise<void> {
  runs();
  await submits();
  installs();
}

main().then(() => console.log(`\n${checks} checks ok`))
  .catch((e) => { console.error(e); process.exitCode = 1; })
  .finally(() => {
    // a runner the stand-in launchctl started and a failed check left running
    try { process.kill(Number(readFileSync(path.join(root, 'launchd', `${LABEL}.pid`), 'utf8')), 'SIGKILL'); } catch { /* none */ }
    rmSync(root, { recursive: true, force: true });
  });
