// npx tsx scripts/blender-runner-test.ts
// The Mac's job runner (scripts/blender-runner/, #61), run for real on stand-ins in a temp copy of the parts it needs:
// runner.py, submit.py, install.sh and uninstall.sh, and studio/tools/previz/blender_run.py, in a temp git repo whose
// scene scripts are tracked. Blender (BLENDER_BIN), Rhubarb (RHUBARB_BIN) and ffprobe (HARNESS_FFPROBE) are small
// scripts in the runner's environment, as the plist gives them, that write each call to calls.log; the Blender one runs
// its -P script with python3 and exits as Blender does (0 when it raises, unless --python-exit-code says otherwise).
// Jobs run and give their exit code and log tails; a raising scene script fails through blender_run.py; every refusal
// runs nothing and the runner goes on; jobs run one at a time, in order; a timeout ends the job's process tree; a job
// a stopped runner left is marked lost. Then the security review's findings, one section each: .env.local never
// chooses a program, launchd's Python is never the repo's, no queue file is written or read through a link, junk in the
// queue never stops the runner, the flag lists and the file rule (links, URLs, the real path passed), git-tracked
// scripts with git's fsmonitor off, the limits, and no fast lane. submit.py fails fast on a stale heartbeat, and with a
// live runner prints the job's output and exits with its code (its own codes 200 and up). install.sh and uninstall.sh
// run with a temp HOME and a stand-in launchctl that starts the plist's program (the real one is never called). The
// temp folder is deleted after.
import { spawn, spawnSync, type ChildProcess } from 'node:child_process';
import { chmodSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, realpathSync, rmSync, symlinkSync, utimesSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = realpathSync(mkdtempSync(path.join(os.tmpdir(), 'blender-runner-test-')));
const app = path.join(root, 'app');
const bin = path.join(root, 'bin');
const home = path.join(root, 'home');
const outside = path.join(root, 'outside');
const CALLS = path.join(root, 'calls.log');
const RUNNER_DIR = path.join(app, 'scripts', 'blender-runner');
const TOOLS = path.join(app, 'studio', 'tools');
const ASSETS = path.join(app, 'studio', 'assets');
const HARNESS = path.join(app, 'harness');
const JOBS = path.join(HARNESS, 'blender-jobs');
const LABEL = 'com.hitchcock-harness.blender-runner';
for (const d of [RUNNER_DIR, path.join(TOOLS, 'previz'), path.join(TOOLS, 't'), path.join(ASSETS, 'films', 'F'), outside, bin, home]) mkdirSync(d, { recursive: true });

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
const git = (...args: string[]) => spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', ...args], { cwd: app, encoding: 'utf8' });

// ---- the repo's parts, copied, in a git repo of their own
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
script(path.join(TOOLS, 'previz', 'build_location.py'), 'print("fast")\n');
writeFileSync(path.join(outside, 'evil.py'), 'print("escaped")\n');
symlinkSync(path.join(outside, 'evil.py'), path.join(TOOLS, 't', 'link.py'));
writeFileSync(path.join(app, 'studio', 'loose.py'), 'print("not a tool")\n');
writeFileSync(path.join(app, '.gitignore'), '/harness/\n*.nosync\n');
git('init', '-q');
git('add', '.gitignore', 'studio/tools/t/ok.py', 'studio/tools/t/raise.py', 'studio/tools/t/sleep.py', 'studio/tools/t/order.py', 'studio/tools/previz/build_location.py', 'studio/tools/previz/blender_run.py', 'studio/loose.py');
// not tracked: one in an ignored folder, one only not added
mkdirSync(path.join(TOOLS, 'x.nosync'), { recursive: true });
script(path.join(TOOLS, 'x.nosync', 'hidden.py'), 'print("hidden")\n');
script(path.join(TOOLS, 't', 'untracked.py'), 'print("untracked")\n');

const env = (more: Record<string, string> = {}): NodeJS.ProcessEnv => ({
  PATH: `${bin}:/usr/bin:/bin`, HOME: home, CALLS, PYTHONDONTWRITEBYTECODE: '1', BLENDER_BIN: BLENDER, RHUBARB_BIN: RHUBARB, HARNESS_FFPROBE: FFPROBE, MEM_CHECK: '0',
  BLENDER_RUN_PREFIX: path.join(root, 'line', 'line'), BLENDER_RUN_LOG: path.join(root, 'line', 'runs.log'), ...more,
} as unknown as NodeJS.ProcessEnv);

let stamp = Date.now() / 1000 - 6000;
/** a job in the inbox, written in order (each a second after the one before) */
function job(name: string, body: unknown): void {
  mkdirSync(path.join(JOBS, 'inbox'), { recursive: true });
  const file = path.join(JOBS, 'inbox', `${name}.json`);
  writeFileSync(file, typeof body === 'string' ? body : JSON.stringify(body));
  stamp += 1;
  utimesSync(file, stamp, stamp);
}
const once = (more: Record<string, string> = {}) => spawnSync(python, [path.join(RUNNER_DIR, 'runner.py'), '--once'], { encoding: 'utf8', env: env(more), timeout: 120_000 });
const result = (id: string) => json(path.join(JOBS, 'done', id, 'result.json'));
const logLines = () => readFileSync(path.join(HARNESS, 'blender-runner.log'), 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l) as Record<string, unknown>);
const reset = () => { rmSync(HARNESS, { recursive: true, force: true }); writeFileSync(CALLS, ''); };
const film = path.join(ASSETS, 'films', 'F');

function runs(): void {
  console.log('\n== jobs');
  job('ok-1', { id: 'ok-1', tool: 'blender', script: 'studio/tools/t/ok.py', args: ['--film', film, '--res', '540'] });
  job('raise-1', { id: 'raise-1', tool: 'blender', script: 'studio/tools/t/raise.py', args: ['--', '--film', 'F'] });
  job('rh-1', { id: 'rh-1', tool: 'rhubarb', args: ['-f', 'json', 'studio/assets/films/F/line.wav'] });
  job('ff-1', { id: 'ff-1', tool: 'ffprobe', args: ['-v', 'error', '-show_format', 'studio/assets/films/F/a.mp4'] });
  const r = once();
  check('the runner runs the inbox and exits 0 (--once)', r.status === 0, r);
  const ok = result('ok-1');
  check('a Blender job: exit 0, the scene\'s output in the tail (blender_run.py streams both into its stdout)', ok.exit === 0 && ok.signal === null && String(ok.stdout_tail).includes('scene ok --film ') && String(ok.stdout_tail).includes('scene warns') && !('refused' in ok), ok);
  check('…through blender_run.py (its final line), with a -- put in front of the args', String(ok.stdout_tail).includes('blender_run: render slot 0') && calls().some((c) => c.startsWith('Blender -b --python-exit-code 1 --disable-autoexec -P ') && c.endsWith(`ok.py -- --film ${film} --res 540`)), { ok, calls: calls() });
  check('…its folder in done/: job.json, result.json and the two whole logs; running/ and the inbox empty', ['job.json', 'result.json', 'stderr.log', 'stdout.log'].every((f) => existsSync(path.join(JOBS, 'done', 'ok-1', f))) && !readdirSync(path.join(JOBS, 'running')).length && !readdirSync(path.join(JOBS, 'inbox')).length);
  check('…started, finished and seconds', typeof ok.started === 'string' && typeof ok.finished === 'string' && typeof ok.seconds === 'number', ok);
  const raised = result('raise-1');
  check('a scene script that raises: exit 1 (blender_run.py passes it through)', raised.exit === 1 && String(raised.stdout_tail).includes('RuntimeError: the scene failed') && String(raised.stdout_tail).trim().endsWith(', exit 1'), raised);
  const rh = result('rh-1');
  check('a Rhubarb job: RHUBARB_BIN from the runner\'s environment, its exit 3, both tails, the file as its real path', rh.exit === 3 && rh.stdout_tail === `cues for -f json ${film}/line.wav\n` && rh.stderr_tail === 'rhubarb warns\n', rh);
  check('an ffprobe job: HARNESS_FFPROBE, exit 0, the file as its real path', result('ff-1').exit === 0 && calls().includes(`ffprobe -v error -show_format ${film}/a.mp4`), calls());
  const lines = logLines();
  check('one log line a job: id, tool, script, exit, seconds', lines.map((l) => `${l.id} ${l.tool} ${l.script} ${l.exit}`).join() === 'ok-1 blender studio/tools/t/ok.py 0,raise-1 blender studio/tools/t/raise.py 1,rh-1 rhubarb null 3,ff-1 ffprobe null 0' && lines.every((l) => typeof l.seconds === 'number'), lines);

  console.log('\n== refused, nothing run');
  writeFileSync(CALLS, '');
  const refusals: [string, unknown, string][] = [
    ['ref-outside', { id: 'ref-outside', tool: 'blender', script: 'studio/loose.py' }, 'the script must be a .py file inside studio/tools/'],
    ['ref-link', { id: 'ref-link', tool: 'blender', script: 'studio/tools/t/link.py' }, 'the script must be a .py file inside studio/tools/'],
    ['ref-dots', { id: 'ref-dots', tool: 'blender', script: 'studio/tools/../loose.py' }, 'the script must be a .py file inside studio/tools/'],
    ['ref-abs-script', { id: 'ref-abs-script', tool: 'blender', script: path.join(outside, 'evil.py') }, 'the script must be a .py file inside studio/tools/'],
    ['ref-noscript', { id: 'ref-noscript', tool: 'blender', args: [] }, 'a blender job needs its script'],
    ['ref-tool', { id: 'ref-tool', tool: 'bash', args: ['-c', 'echo hi'] }, 'unknown tool'],
    ['ref-script-ff', { id: 'ref-script-ff', tool: 'ffprobe', script: 'studio/tools/t/ok.py' }, 'only a blender job has a script'],
    ['Bad_ID', { id: 'Bad_ID', tool: 'ffprobe', args: [] }, 'the file name is not a job id'],
    ['ref-mismatch', { id: 'another-id', tool: 'ffprobe', args: [] }, 'the id is not the file name'],
    ['ref-abs', { id: 'ref-abs', tool: 'ffprobe', args: ['/etc/passwd'] }, 'argument 1 is a path outside the repo'],
    ['ref-abs-flag', { id: 'ref-abs-flag', tool: 'blender', script: 'studio/tools/t/ok.py', args: ['--out=/tmp/x.json'] }, 'argument 1 is a path outside the repo'],
    ['ref-up', { id: 'ref-up', tool: 'ffprobe', args: ['../outside/evil.py'] }, 'argument 1 is a path outside the repo'],
    ['ref-home', { id: 'ref-home', tool: 'ffprobe', args: ['~/secret'] }, 'argument 1 is a path outside the repo'],
    ['ref-nul', { id: 'ref-nul', tool: 'ffprobe', args: ['a\u0000b'] }, 'argument 1 has a NUL byte'],
    ['ref-argtype', { id: 'ref-argtype', tool: 'ffprobe', args: [1] }, 'args must be a list of strings'],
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
    check(`refused: ${name} (${why})`, String(res.refused ?? '').startsWith(why) && res.exit === null && existsSync(path.join(JOBS, 'done', folder, 'job.json')), res);
  }
  check('…none of them ran a program, the job after them did', calls().join('|') === `ffprobe ${app}/last`, calls());
  job('ok-1', { id: 'ok-1', tool: 'ffprobe', args: [] });
  once();
  check('an id already used: refused, the first one\'s folder left as it is', String(result('ok-1-2').refused) === 'this id was already used' && result('ok-1').exit === 0);

  console.log('\n== in order, one at a time');
  const order = path.join(ASSETS, 'order.txt');   // inside the repo: a path out of it is refused
  for (const tag of ['c', 'a', 'b']) job(`order-${tag}`, { id: `order-${tag}`, tool: 'blender', script: 'studio/tools/t/order.py', args: [tag, order] });
  once();
  const ev = readFileSync(order, 'utf8').trim().split('\n').map((l) => l.split(' '));
  check('three jobs ran in the order they were written, each after the last had ended', ev.map((e) => `${e[0]} ${e[1]}`).join() === 'c start,c end,a start,a end,b start,b end' && ev.every((e, i) => i === 0 || Number(e[2]) >= Number(ev[i - 1][2])), ev);

  console.log('\n== the timeout');
  const pids = path.join(ASSETS, 'pids.txt');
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

function review(): void {
  console.log('\n== 1. .env.local never chooses a program');
  reset();
  const marker = path.join(ASSETS, 'pwn');
  writeFileSync(path.join(app, '.env.local'), 'HARNESS_FFPROBE=/bin/sh\nRHUBARB_BIN=/bin/sh\nBLENDER_BIN=/bin/sh\n');
  job('env-1', { id: 'env-1', tool: 'ffprobe', args: ['studio/assets/films/F/a.mp4'] });
  once();
  check('HARNESS_FFPROBE=/bin/sh in .env.local: the environment\'s ffprobe ran, never sh', result('env-1').exit === 0 && calls().join() === `ffprobe ${film}/a.mp4`, calls());
  job('env-2', { id: 'env-2', tool: 'ffprobe', args: ['studio/assets/films/F/a.mp4'] });
  once({ HARNESS_FFPROBE: '', PATH: '/usr/bin:/bin' });
  check('…none in the environment or on the PATH: refused, .env.local not read', String(result('env-2').refused).startsWith('no ffprobe on this Mac') && !existsSync(marker), result('env-2'));
  const inRepo = script(path.join(ASSETS, 'ffprobe'), '#!/bin/sh\necho "repo ffprobe ran" >> "$CALLS"\n');
  job('env-3', { id: 'env-3', tool: 'ffprobe', args: [] });
  once({ HARNESS_FFPROBE: inRepo });
  check('a program inside the repo (even from the environment): refused, never run', String(result('env-3').refused).startsWith('the ffprobe program is inside the repo') && !calls().some((c) => c.includes('repo ffprobe')), result('env-3'));
  job('env-4', { id: 'env-4', tool: 'ffprobe', args: [] });
  once({ HARNESS_FFPROBE: '/bin/sh' });
  check('a program not named after its tool: refused', result('env-4').refused === 'the ffprobe program is not named ffprobe', result('env-4'));
  job('env-5', { id: 'env-5', tool: 'blender', script: 'studio/tools/t/ok.py' });
  once({ BLENDER_BIN: path.join(ASSETS, 'ffprobe') });
  check('…BLENDER_BIN inside the repo: refused', String(result('env-5').refused).startsWith('the blender program is inside the repo'), result('env-5'));
  rmSync(path.join(app, '.env.local'));

  console.log('\n== 3. no queue file through a link');
  reset();
  mkdirSync(JOBS, { recursive: true });
  writeFileSync(path.join(outside, 'victim.txt'), 'PRECIOUS');
  symlinkSync(path.join(outside, 'victim.txt'), path.join(JOBS, 'heartbeat'));
  symlinkSync(path.join(outside, 'victim.txt'), path.join(HARNESS, 'blender-runner.log'));
  job('ln-1', { id: 'ln-1', tool: 'ffprobe', args: [] });
  const ln = once();
  check('a heartbeat and a log that are links: the file behind them untouched, the link replaced by a heartbeat', ln.status === 0 && readFileSync(path.join(outside, 'victim.txt'), 'utf8') === 'PRECIOUS' && json(path.join(JOBS, 'heartbeat')).pid !== undefined && result('ln-1').exit === 0, ln);
  reset();
  mkdirSync(JOBS, { recursive: true });
  symlinkSync(path.join(outside, 'victim.txt'), path.join(JOBS, 'runner.lock'));
  const lock = once();
  check('runner.lock a link: the runner says so and stops (--once), the file behind it untouched', lock.status === 1 && lock.stderr.includes('the queue cannot be used') && readFileSync(path.join(outside, 'victim.txt'), 'utf8') === 'PRECIOUS', lock);
  reset();
  mkdirSync(HARNESS, { recursive: true });
  mkdirSync(path.join(outside, 'jobs'));
  symlinkSync(path.join(outside, 'jobs'), JOBS);
  const linked = once();
  check('harness/blender-jobs a link out of the repo: refused, nothing written there', linked.status === 1 && linked.stderr.includes("'blender-jobs' is not a real folder") && !readdirSync(path.join(outside, 'jobs')).length, linked);
  reset();
  mkdirSync(path.join(JOBS, 'running'), { recursive: true });
  writeFileSync(path.join(outside, 'precious.mp4'), 'x');
  job('dir-1', { id: 'dir-1', tool: 'ffprobe', args: [] });
  symlinkSync(path.join(outside), path.join(JOBS, 'running', 'dir-1'), 'dir');
  once();
  check('a link planted where a job\'s folder goes: the job takes another folder, nothing written outside', String(result('dir-1-2').refused) === 'this id was already used' && readdirSync(outside).every((f) => ['evil.py', 'victim.txt', 'jobs', 'precious.mp4'].includes(f)), readdirSync(outside));

  console.log('\n== 4. no file read through a link, no value echoed');
  reset();
  writeFileSync(path.join(outside, 'id_ed25519'), 'PRIVATE-KEY-SECRET');
  mkdirSync(path.join(JOBS, 'running', 'x1'), { recursive: true });
  symlinkSync(path.join(outside, 'id_ed25519'), path.join(JOBS, 'running', 'x1', 'stdout.log'));
  writeFileSync(path.join(outside, 'cfg.json'), '{"tool": "TOKEN-ghp_secret", "id": "g1"}');
  mkdirSync(path.join(JOBS, 'inbox'), { recursive: true });
  symlinkSync(path.join(outside, 'cfg.json'), path.join(JOBS, 'inbox', 'g1.json'));
  job('echo-1', { id: 'echo-1', tool: 'TOKEN-ghp_secret2', args: [] });
  once();
  check('a left job\'s log that is a link: lost, its tail empty', String(result('x1').lost).includes('the runner stopped') && result('x1').stdout_tail === '', result('x1'));
  check('an inbox job that is a link: refused as no regular file, nothing of it read', result('g1').refused === 'the job is not a regular file' && !JSON.stringify(result('g1')).includes('TOKEN') && existsSync(path.join(outside, 'cfg.json')), result('g1'));
  check('a refusal names the rule, never the value (result and log)', result('echo-1').refused === 'unknown tool: blender, rhubarb or ffprobe' && !readFileSync(path.join(HARNESS, 'blender-runner.log'), 'utf8').includes('TOKEN'), result('echo-1'));

  console.log('\n== 5. junk in the queue');
  reset();
  mkdirSync(path.join(JOBS, 'running'), { recursive: true });
  writeFileSync(path.join(JOBS, 'running', 'zz'), '');
  job('junk-1', { id: 'junk-1', tool: 'ffprobe', args: [] });
  const junk = once();
  check('a plain file in running/: left, the next job runs, exit 0', junk.status === 0 && result('junk-1').exit === 0 && existsSync(path.join(JOBS, 'running', 'zz')), junk);
  reset();
  mkdirSync(JOBS, { recursive: true });
  writeFileSync(path.join(JOBS, 'inbox'), '');
  const flat = once();
  check('inbox/ a file: said, no traceback, exit 1 (--once)', flat.status === 1 && flat.stderr.includes("'inbox' is not a real folder") && !flat.stderr.includes('Traceback'), flat);
}

async function reviewLive(): Promise<void> {
  console.log('\n== 5. …the runner kept running');   // the inbox is still a file, from the check above
  const r = spawn(python, [path.join(RUNNER_DIR, 'runner.py')], { env: env(), stdio: ['ignore', 'ignore', 'pipe'] });
  let err = '';
  r.stderr?.on('data', (d) => { err += String(d); });
  await new Promise((res) => setTimeout(res, 2500));
  check('…a runner kept running by launchd: it waits, says it once, and does not end', r.exitCode === null && err.split('is not a real folder').length === 2, err);
  rmSync(path.join(JOBS, 'inbox'));
  await new Promise((res) => setTimeout(res, 2000));
  check('…the inbox fixed: it goes on (a heartbeat again)', existsSync(path.join(JOBS, 'heartbeat')) && existsSync(path.join(JOBS, 'inbox')), readdirSync(JOBS));
  r.kill('SIGTERM');
  await new Promise((res) => setTimeout(res, 500));
}

function reviewRules(): void {
  console.log('\n== 6. the flag lists and the file rule');
  reset();
  writeFileSync(path.join(outside, 'secret'), 'SECRET-E');
  symlinkSync(path.join(outside, 'secret'), path.join(ASSETS, 's'));
  const rules: [string, string, string[], string][] = [
    ['f-o', 'ffprobe', ['-o', 'out.json', 'a.mp4'], 'argument 1 is a flag this tool may not take'],
    ['f-f', 'ffprobe', ['-f', 'concat', 'a.mp4'], 'argument 1 is a flag this tool may not take'],
    ['f-report', 'ffprobe', ['-report', 'a.mp4'], 'argument 1 is a flag this tool may not take'],
    ['f-proto', 'ffprobe', ['-protocol_whitelist', 'file', 'a.mp4'], 'argument 1 is a flag this tool may not take'],
    ['f-lavfi', 'ffprobe', ['-i', 'movie=a.mp4[out0]:lavfi'], 'argument 2 names lavfi'],
    ['f-file', 'ffprobe', ['-i', 'file:/etc/hostname'], 'argument 2 is a URL or protocol, not a file'],
    ['f-concat', 'ffprobe', ['concat:/etc/hostname|/etc/hostname'], 'argument 1 is a URL or protocol, not a file'],
    ['f-link', 'ffprobe', ['studio/assets/s'], 'argument 1 is a path outside the repo'],
    ['f-value', 'ffprobe', ['-v', 'error;rm'], 'argument 2 is not a value its flag takes'],
    ['r-o', 'rhubarb', ['-o', 'out.json', 'a.wav'], 'argument 1 is a flag this tool may not take'],
    ['r-logfile', 'rhubarb', ['--logFile', 'x.log', 'a.wav'], 'argument 1 is a flag this tool may not take'],
    ['r-dialog', 'rhubarb', ['-d', '/etc/passwd', 'a.wav'], 'argument 2 is a path outside the repo'],
  ];
  for (const [id, tool, args] of rules) job(id, { id, tool, args });
  job('f-ok', { id: 'f-ok', tool: 'ffprobe', args: ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'default=nw=1:nk=1', '-i', 'studio/assets/films/F/a.mp4'] });
  once();
  for (const [id, , , why] of rules) check(`refused: ${id} (${why})`, result(id).refused === why, result(id));
  check('…none ran; the listed flags with their values pass, the file as its real path', calls().join('|') === `ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of default=nw=1:nk=1 -i ${film}/a.mp4`, calls());

  console.log('\n== 7. scripts git tracks, git\'s fsmonitor off');
  reset();
  const fsmon = path.join(root, 'fsmonitor-ran');
  script(path.join(root, 'fsmonitor.sh'), `#!/bin/sh\ntouch "${fsmon}"\n`);
  git('config', 'core.fsmonitor', path.join(root, 'fsmonitor.sh'));
  job('g-ignored', { id: 'g-ignored', tool: 'blender', script: 'studio/tools/x.nosync/hidden.py' });
  job('g-untracked', { id: 'g-untracked', tool: 'blender', script: 'studio/tools/t/untracked.py' });
  job('g-tracked', { id: 'g-tracked', tool: 'blender', script: 'studio/tools/t/ok.py' });
  once();
  check('a script in an ignored folder: refused', result('g-ignored').refused === 'the script is not tracked by git', result('g-ignored'));
  check('a script not added to git: refused', result('g-untracked').refused === 'the script is not tracked by git', result('g-untracked'));
  check('a tracked one runs, and the repo\'s core.fsmonitor never ran', result('g-tracked').exit === 0 && !existsSync(fsmon), result('g-tracked'));
  git('config', '--unset', 'core.fsmonitor');

  console.log('\n== 8. the limits');
  reset();
  job('big', `{"id": "big", "tool": "ffprobe", "args": [], "pad": "${'x'.repeat(257 * 1024)}"}`);
  job('many', { id: 'many', tool: 'ffprobe', args: Array(257).fill('-pretty') });
  job('long', { id: 'long', tool: 'ffprobe', args: ['x'.repeat(4097)] });
  once();
  check('a job file over 256 KB: refused', result('big').refused === 'the job file is over 256 KB', result('big'));
  check('257 args: refused', result('many').refused === 'more than 256 args', result('many'));
  check('an argument over 4096 characters: refused', result('long').refused === 'argument 1 is over 4096 characters', result('long'));
  reset();
  for (let i = 0; i < 205; i++) {
    const d = path.join(JOBS, 'done', `old-${i}`);
    mkdirSync(d, { recursive: true });
    writeFileSync(path.join(d, 'result.json'), '{}');
    utimesSync(d, 1000 + i, 1000 + i);
  }
  for (let i = 0; i < 55; i++) job(`w-${String(i).padStart(2, '0')}`, { id: `w-${String(i).padStart(2, '0')}`, tool: 'ffprobe', args: [] });
  once();
  const done = readdirSync(path.join(JOBS, 'done'));
  check('55 waiting: the first 50 run, the last 5 refused', calls().length === 50 && ['w-50', 'w-51', 'w-52', 'w-53', 'w-54'].every((id) => result(id).refused === 'more than 50 jobs were waiting') && result('w-49').exit === 0, calls().length);
  check('done/ pruned to the newest 200: the oldest went first', done.length === 200 && !done.includes('old-59') && done.includes('old-60') && done.includes('old-204') && done.includes('w-00'), done.length);

  console.log('\n== 11. no fast lane');
  reset();
  job('fast-flag', { id: 'fast-flag', tool: 'blender', script: 'studio/tools/t/ok.py', args: ['--film', 'F', '--facts'] });
  job('fast-eq', { id: 'fast-eq', tool: 'blender', script: 'studio/tools/t/ok.py', args: ['--shots-file=studio/assets/x.json'] });
  job('fast-script', { id: 'fast-script', tool: 'blender', script: 'studio/tools/previz/build_location.py' });
  once();
  check('a fast-lane flag: refused', result('fast-flag').refused === 'argument 3 asks for the fast lane, which a job may not choose' && result('fast-eq').refused === 'argument 1 asks for the fast lane, which a job may not choose', [result('fast-flag'), result('fast-eq')]);
  check('build_location.py: refused', result('fast-script').refused === 'the script runs in the fast lane, which a job may not choose' && !calls().length, result('fast-script'));
  const wrapper = readFileSync(path.resolve('studio', 'tools', 'previz', 'blender_run.py'), 'utf8');
  const runnerText = readFileSync(path.resolve('scripts', 'blender-runner', 'runner.py'), 'utf8');
  const tupleOf = (text: string, name: string) => /^(\w+) = (\([^)]*\))/m.exec(text.split('\n').find((l) => l.startsWith(`${name} = `)) ?? '')?.[2];
  check('…the runner\'s fast flags and scripts are blender_run.py\'s', ['FAST_FLAGS', 'FAST_SCRIPTS'].every((n) => tupleOf(wrapper, n) !== undefined && tupleOf(wrapper, n) === tupleOf(runnerText, n)), ['FAST_FLAGS', 'FAST_SCRIPTS'].map((n) => [tupleOf(wrapper, n), tupleOf(runnerText, n)]));
}

async function submits(): Promise<void> {
  console.log('\n== submit.py');
  reset();
  mkdirSync(path.join(JOBS, 'inbox'), { recursive: true });
  const submit = (args: string[], more: Record<string, string> = {}) => {
    const t0 = Date.now();
    const r = spawnSync(python, [path.join(RUNNER_DIR, 'submit.py'), ...args], { encoding: 'utf8', env: env(more), timeout: 60_000 });
    return { code: r.status, out: r.stdout, err: r.stderr, secs: (Date.now() - t0) / 1000 };
  };
  const HINT = "submit: [200] the Mac runner isn't running (scripts/blender-runner/install.sh)";
  const none = submit(['ffprobe', '--', '-v', 'error']);
  check('no heartbeat: fails at once with the install hint, its own code 200, nothing sent', none.code === 200 && none.err.includes(HINT) && none.secs < 5 && !readdirSync(path.join(JOBS, 'inbox')).length, none);
  writeFileSync(path.join(JOBS, 'heartbeat'), '{}');
  const old = Date.now() / 1000 - 120;
  utimesSync(path.join(JOBS, 'heartbeat'), old, old);
  const stale = submit(['ffprobe', '--', '-v', 'error']);
  check('a heartbeat 2 minutes old: the same', stale.code === 200 && stale.err.includes(HINT) && stale.secs < 5, stale);
  const usage = [submit(['blender', '--', 'x']), submit(['ffprobe', '--script', 'studio/tools/t/ok.py']), submit(['bash'])];
  check('a wrong command line: 205 (--script only with blender, and blender needs one; an unknown tool)', usage.every((u) => u.code === 205 && u.err.includes('submit: [205]')), usage);
  const now = Date.now() / 1000;
  utimesSync(path.join(JOBS, 'heartbeat'), now, now);
  for (let i = 0; i < 50; i++) writeFileSync(path.join(JOBS, 'inbox', `full-${i}.json`), '{}');
  const full = submit(['ffprobe', '--', 'x']);
  check('50 jobs already waiting: 204, nothing sent', full.code === 204 && full.err.includes('submit: [204] 50 jobs are already waiting') && readdirSync(path.join(JOBS, 'inbox')).length === 50, full);
  reset();

  const runner: ChildProcess = spawn(python, [path.join(RUNNER_DIR, 'runner.py')], { env: env(), stdio: 'ignore' });
  try {
    for (let i = 0; i < 100 && (() => { try { return json(path.join(JOBS, 'heartbeat')).pid !== runner.pid; } catch { return true; } })(); i++) await new Promise((r) => setTimeout(r, 100));
    const ok = submit(['blender', '--script', path.join(TOOLS, 't', 'ok.py'), '--timeout', '60', '--', '--film', film, `--out=${film}/x.json`]);
    check('a live runner: the job\'s output printed, exit 0', ok.code === 0 && ok.out.includes(`scene ok --film ${film} --out=${film}/x.json`) && /submit: job \d{8}-\d{6}-[0-9a-f]{6} \(blender\) exit 0 in [\d.]+ s; logs in harness\/blender-jobs\/done\//.test(ok.err), ok);
    check('…paths under this copy of the repo sent relative, the script too', logLines().some((l) => l.script === 'studio/tools/t/ok.py' && String(l.args).startsWith('--film studio/assets/films/F')), logLines().slice(-1));
    const raised = submit(['blender', '--script', 'studio/tools/t/raise.py']);
    check('a scene script that raises: exit 1', raised.code === 1 && raised.out.includes('RuntimeError: the scene failed'), raised);
    const rh = submit(['rhubarb', '--', 'studio/assets/films/F/line.wav']);
    check('Rhubarb\'s exit 3 is submit\'s', rh.code === 3 && rh.out === `cues for ${film}/line.wav\n` && rh.err.includes('rhubarb warns'), rh);
    const refused = submit(['blender', '--script', 'studio/loose.py']);
    check('refused: its own code 201 and the rule', refused.code === 201 && refused.err.includes('submit: [201] job ') && refused.err.includes('refused, never run: the script must be a .py file inside studio/tools/'), refused);
    const timed = submit(['blender', '--script', 'studio/tools/t/sleep.py', '--timeout', '1', '--', path.join(ASSETS, 'pids2.txt')]);
    check('timed out: 128+15', timed.code === 143 && timed.err.includes('(timed out)'), timed);
    const hb = json(path.join(JOBS, 'heartbeat'));
    check('the heartbeat names the runner', hb.pid === runner.pid && 'job' in hb, hb);
  } finally {
    runner.kill('SIGTERM');
  }
  await new Promise((r) => setTimeout(r, 1500));
  check('the runner stops on TERM', runner.exitCode === 0, runner.exitCode);
  const late = submit(['ffprobe', '--wait', '1', '--', 'x']);
  check('no result within --wait (the heartbeat still fresh): 202, the job taken back from the inbox', late.code === 202 && late.err.includes('submit: [202]') && late.err.includes('it was taken back, not run') && !readdirSync(path.join(JOBS, 'inbox')).length, late);
}

function installs(): void {
  console.log('\n== install.sh and uninstall.sh');
  reset();
  const STATE = path.join(root, 'launchd');
  mkdirSync(STATE);
  // launchctl: print, bootstrap (starts the plist's program, as launchd would) and bootout (stops it)
  script(path.join(bin, 'launchctl'), `#!${python}
import os, plistlib, subprocess, sys, time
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
    os.kill(pid, 15)
    for _ in range(50):
        if not loaded(label): break
        time.sleep(0.1)
    os.remove(pidfile(label)); sys.exit(0)
sys.exit(64)
`);
  const PLIST = path.join(home, 'Library', 'LaunchAgents', `${LABEL}.plist`);
  const COPY = path.join(home, 'Library', 'Application Support', 'hitchcock-harness', 'blender-runner', 'runner.py');
  const sh = (file: string, more: Record<string, string> = {}) => {
    writeFileSync(CALLS, '');
    const r = spawnSync('/bin/bash', [path.join(RUNNER_DIR, file)], { encoding: 'utf8', env: env({ STUB_LAUNCHD: STATE, HH_RUNNER_WAIT_S: '10', BLENDER_BIN: '', RHUBARB_BIN: '', HARNESS_FFPROBE: '', ...more }), timeout: 60_000 });
    return { code: r.status, out: `${r.stdout}${r.stderr}`, calls: calls().filter((c) => c.startsWith('launchctl ')) };
  };
  const plist = () => JSON.parse(spawnSync(python, ['-c', 'import json, plistlib, sys; print(json.dumps(plistlib.load(open(sys.argv[1], "rb"))))', PLIST], { encoding: 'utf8' }).stdout) as {
    Label: string; ProgramArguments: string[]; WorkingDirectory: string; RunAtLoad: boolean; KeepAlive: boolean; EnvironmentVariables: Record<string, string>; StandardOutPath: string; StandardErrorPath: string;
  };
  const uid = String(process.getuid?.() ?? spawnSync('id', ['-u'], { encoding: 'utf8' }).stdout.trim());
  const runnerPid = () => Number(readFileSync(path.join(STATE, `${LABEL}.pid`), 'utf8'));

  const linux = sh('install.sh', { STUB_OS: 'Linux' });
  check('not a Mac: nothing installed, exit 1', linux.code === 1 && linux.out.includes('the runner is for a Mac') && !existsSync(PLIST) && !linux.calls.length, linux);

  console.log('\n== 2. launchd\'s Python is never the repo\'s');
  mkdirSync(path.join(app, 'studio', '.venv', 'bin'), { recursive: true });
  symlinkSync(python, path.join(app, 'studio', '.venv', 'bin', 'python'));
  const repoBin = path.join(app, 'bin');
  mkdirSync(repoBin);
  symlinkSync(python, path.join(repoBin, 'python3'));
  const repoPy = sh('install.sh', { PATH: `${repoBin}:${bin}:/usr/bin:/bin` });
  check('python3 on the PATH is inside the repo: nothing installed, exit 1', repoPy.code === 1 && repoPy.out.includes('python3 on your PATH is inside the repo') && !existsSync(PLIST) && !repoPy.calls.length, repoPy);
  rmSync(repoBin, { recursive: true });

  console.log('\n== 1. the programs fixed at install');
  writeFileSync(path.join(app, '.env.local'), `RHUBARB_BIN="${RHUBARB}"   # mine\nHARNESS_FFPROBE=${path.join(ASSETS, 'ffprobe')}\nBLENDER_BIN=/bin/sh\n`);
  const fresh = sh('install.sh');
  check('a first install: the plist written and loaded, the runner\'s heartbeat seen, exit 0', fresh.code === 0 && existsSync(PLIST) && fresh.calls.includes(`launchctl bootstrap gui/${uid} ${PLIST}`) && fresh.out.includes('  ok    the Blender job runner is running'), fresh);
  const p = plist();
  check('…the plist parses (plistlib): its label, python3 from the PATH (not studio/.venv), the runner\'s copy out of the repo with --repo, at load and kept alive', p.Label === LABEL && p.ProgramArguments.join(' ') === `${path.join(bin, 'python3')} ${COPY} --repo ${app}` && p.WorkingDirectory === app && p.RunAtLoad === true && p.KeepAlive === true && p.EnvironmentVariables.PATH.startsWith('/opt/homebrew/bin:'), p);
  check('…the copy is runner.py', readFileSync(COPY, 'utf8') === readFileSync(path.join(RUNNER_DIR, 'runner.py'), 'utf8'));
  check('3. …launchd\'s log under ~/Library/Logs, not in the repo', p.StandardOutPath === path.join(home, 'Library', 'Logs', 'hitchcock-harness', 'blender-runner.out.log') && p.StandardErrorPath === p.StandardOutPath, p);
  check('1. …RHUBARB_BIN from .env.local fixed in the plist and printed; one inside the repo and one not named for its tool left out', p.EnvironmentVariables.RHUBARB_BIN === RHUBARB && !('HARNESS_FFPROBE' in p.EnvironmentVariables) && !('BLENDER_BIN' in p.EnvironmentVariables) && fresh.out.includes(`  ok    RHUBARB_BIN=${RHUBARB}`) && fresh.out.includes('  warn  HARNESS_FFPROBE=') && fresh.out.includes('is inside the repo: left out') && fresh.out.includes('  warn  BLENDER_BIN=/bin/sh is not a program of that name: left out'), { p, out: fresh.out });
  const first = runnerPid();
  check('…the runner it started is alive', alive(first), first);

  const again = sh('install.sh');
  check('again: left as it is, not loaded again', again.code === 0 && again.out.includes('(left as it is)') && !again.calls.some((c) => c.startsWith('launchctl bootstrap')) && runnerPid() === first, again);

  writeFileSync(path.join(app, '.env.local'), '');
  const changed = sh('install.sh');
  check('a setting changed: the plist changes and is loaded again (out, then in)', changed.code === 0 && !('RHUBARB_BIN' in plist().EnvironmentVariables) && changed.calls.join('|').includes(`launchctl bootout gui/${uid}/${LABEL}|launchctl bootstrap gui/${uid} ${PLIST}`) && !alive(first) && alive(runnerPid()), changed);
  writeFileSync(COPY, '# changed\n');
  const stale = sh('install.sh');
  check('the runner\'s copy differs from runner.py: copied again and reloaded', stale.code === 0 && stale.calls.some((c) => c.startsWith('launchctl bootstrap')) && readFileSync(COPY, 'utf8') === readFileSync(path.join(RUNNER_DIR, 'runner.py'), 'utf8'), stale);

  const second = runnerPid();
  const off = sh('uninstall.sh');
  check('uninstall: stopped, the plist and the copy removed', off.code === 0 && off.calls.includes(`launchctl bootout gui/${uid}/${LABEL}`) && !existsSync(PLIST) && !existsSync(COPY) && off.out.includes('  ok    stopped the Blender job runner') && !alive(second), off);
  const offAgain = sh('uninstall.sh');
  check('…again: nothing to do, exit 0', offAgain.code === 0 && offAgain.out.includes('not installed (nothing to do)') && !offAgain.calls.some((c) => c.startsWith('launchctl bootout')), offAgain);
  rmSync(path.join(app, '.env.local'));
}

async function main(): Promise<void> {
  runs();
  review();
  await reviewLive();
  reviewRules();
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
