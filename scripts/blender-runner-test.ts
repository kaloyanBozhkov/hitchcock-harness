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
// live runner prints the job's output and exits with its code (its own codes 200 and up). Jobs from two linked git
// worktrees (#120), whose git paths are another machine's, as the sandbox's are on the Mac: each runs its own last
// commit in its own folder on the main checkout's slots, and everything that is not that worktree is refused.
// install.sh and uninstall.sh run with a temp HOME and a stand-in launchctl that starts the plist's program (the real
// one is never called). The temp folder is deleted after.
import { spawn, spawnSync, type ChildProcess } from 'node:child_process';
import { chmodSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, realpathSync, renameSync, rmSync, symlinkSync, utimesSync, writeFileSync } from 'node:fs';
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
// Blender: its --python-expr and then its -P script run in its own Python, as Blender's do
const BLENDER = script(path.join(root, 'Blender'), `#!${python}
import os, runpy, sys, traceback
a = sys.argv[1:]
with open(os.environ['CALLS'], 'a') as f:
    f.write('Blender ' + ' '.join(a) + '\\n')
    if os.path.exists('/proc/%d/cmdline' % os.getppid()):   # who started it (Linux): blender_run.py and its Python's flags
        f.write('parent ' + open('/proc/%d/cmdline' % os.getppid()).read().strip('\\0').replace('\\0', ' ') + '\\n')
p = a.index('-P')
code = int(a[a.index('--python-exit-code') + 1]) if '--python-exit-code' in a[:p] else 0
for i, x in enumerate(a[:p]):
    if x == '--python-expr': exec(a[i + 1], {})
try: runpy.run_path(a[p + 1], run_name='__main__')
except SystemExit: raise
except BaseException:
    traceback.print_exc(); sys.exit(code)
`);
const RHUBARB = script(path.join(root, 'rhubarb-bin'), '#!/bin/sh\necho "rhubarb $*" >> "$CALLS"\necho "cues for $*"\necho "rhubarb warns" >&2\nexit 3\n');
const FFPROBE = script(path.join(root, 'ffprobe-bin'), '#!/bin/sh\necho "ffprobe $*" >> "$CALLS"\necho \'{"format": {}}\'\n');
// the scene scripts: one fine, one that raises, one that sleeps with a child of its own, one that notes its start and end
// a scene script's own args are the ones after --, as in Blender
const ARGS = 'import sys\nA = sys.argv[sys.argv.index("--") + 1:]\n';
script(path.join(TOOLS, 't', 'ok.py'), `${ARGS}print("scene ok", " ".join(A))\nprint("scene warns", file=sys.stderr)\n`);
script(path.join(TOOLS, 't', 'raise.py'), 'raise RuntimeError("the scene failed")\n');
script(path.join(TOOLS, 't', 'sleep.py'), `${ARGS}import os, subprocess, time
child = subprocess.Popen(['sleep', '60'])
with open(A[-1], 'w') as f: f.write('%d %d' % (os.getpid(), child.pid))
time.sleep(60)
`);
script(path.join(TOOLS, 't', 'order.py'), `${ARGS}import time
with open(A[-1], 'a') as f: f.write('%s start %f\\n' % (A[-2], time.time()))
time.sleep(0.3)
with open(A[-1], 'a') as f: f.write('%s end %f\\n' % (A[-2], time.time()))
`);
// a kit beside a scene script, imported by it
mkdirSync(path.join(TOOLS, 't', 'kit'));
writeFileSync(path.join(TOOLS, 't', 'kit', '__init__.py'), '');
writeFileSync(path.join(TOOLS, 't', 'kit', 'core.py'), 'WHO = "good kit"\n');
script(path.join(TOOLS, 't', 'kitscene.py'), 'import os, sys\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nimport kit.core\nprint("scene", kit.core.WHO)\n');
script(path.join(TOOLS, 'previz', 'build_location.py'), 'print("fast")\n');
writeFileSync(path.join(outside, 'evil.py'), 'print("escaped")\n');
writeFileSync(path.join(app, 'studio', 'loose.py'), 'print("not a tool")\n');
writeFileSync(path.join(app, '.gitignore'), '/harness/\n*.nosync\n__pycache__/\n/studio/assets/\n');
// everything under studio/tools/ and scripts/blender-runner/ committed: Blender jobs and install.sh need the last commit
git('init', '-q');
git('add', '.gitignore', 'studio/tools', 'studio/loose.py', 'scripts/blender-runner');
git('commit', '-qm', 'init');

const env = (more: Record<string, string> = {}): NodeJS.ProcessEnv => ({
  PATH: `${bin}:/usr/bin:/bin`, HOME: home, CALLS, PYTHONDONTWRITEBYTECODE: '1', BLENDER_BIN: BLENDER, RHUBARB_BIN: RHUBARB, HARNESS_FFPROBE: FFPROBE, MEM_CHECK: '0',
  BLENDER_RUN_PREFIX: path.join(root, 'line', 'line'), BLENDER_RUN_LOG: path.join(root, 'line', 'runs.log'), ...more,
} as unknown as NodeJS.ProcessEnv);

const REMOTE_RAN = path.join(root, 'remote-ran');
/** an object of the repo gone, and a remote git would fetch it from whose URL starts a program; both put back by the
 *  function it gives */
function missingObject(rev: string): () => void {
  const id = git('rev-parse', rev).stdout.trim();
  const file = path.join(app, '.git', 'objects', id.slice(0, 2), id.slice(2));
  const config = readFileSync(path.join(app, '.git', 'config'), 'utf8');
  const ext = script(path.join(root, 'remote.sh'), `#!/bin/sh\ntouch "${REMOTE_RAN}"\n`);
  renameSync(file, path.join(root, 'object'));
  for (const [k, v] of [['core.repositoryformatversion', '1'], ['extensions.partialClone', 'far'], ['remote.far.url', `ext::${ext}`], ['remote.far.promisor', 'true'], ['protocol.ext.allow', 'always']]) git('config', k, v);
  return () => { renameSync(path.join(root, 'object'), file); writeFileSync(path.join(app, '.git', 'config'), config); };
}

/** an object file of the repo rewritten under its old id with another object's content, and put back by the function it gives */
function rewrittenObject(id: string, by: string): () => void {
  const file = (o: string) => path.join(app, '.git', 'objects', o.slice(0, 2), o.slice(2));
  const was = readFileSync(file(id));
  const write = (data: Buffer) => { rmSync(file(id)); writeFileSync(file(id), data); };
  write(readFileSync(file(by)));
  return () => write(was);
}
// a git first on the PATH that notes what each command was given, then runs the real one
const GIT_SEEN = path.join(root, 'git-seen.log');
const seeing = path.join(root, 'seeing');
mkdirSync(seeing);
script(path.join(seeing, 'git'), `#!/bin/sh\necho "lazy=$GIT_NO_LAZY_FETCH protocol=\${GIT_ALLOW_PROTOCOL-unset} replace=$GIT_NO_REPLACE_OBJECTS graft=$GIT_GRAFT_FILE $*" >> "${GIT_SEEN}"\nexec /usr/bin/git "$@"\n`);
/** every git command noted since the last time, and whether each was kept from starting a program */
function gitSeen(): { lines: string[]; safe: boolean } {
  const lines = existsSync(GIT_SEEN) ? readFileSync(GIT_SEEN, 'utf8').split('\n').filter(Boolean) : [];
  rmSync(GIT_SEEN, { force: true });
  const first = 'lazy=1 protocol= replace=1 graft=/dev/null -c core.fsmonitor=false -c core.hooksPath=/dev/null -c core.commitGraph=false -c log.showSignature=false -c credential.helper= -c core.askPass= -c core.sshCommand= -c gpg.program= ';
  return { lines, safe: lines.length > 0 && lines.every((l) => l.startsWith(first)) };
}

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
/** what the runner puts before every ffprobe job's args */
const FF = 'ffprobe -protocol_whitelist file -format_whitelist mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,wav,mp3,aac,flac,ogg,mpegts';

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
  check('…through blender_run.py (its final line), with a -- put in front of the args', String(ok.stdout_tail).includes('blender_run: render slot 0') && calls().some((c) => c.startsWith('Blender -b --python-exit-code 1 --disable-autoexec --python-expr import sys; sys.pycache_prefix = ') && c.endsWith(`ok.py -- --film ${film} --res 540`)), { ok, calls: calls() });
  check('…its folder in done/: job.json, result.json and the two whole logs; running/ and the inbox empty', ['job.json', 'result.json', 'stderr.log', 'stdout.log'].every((f) => existsSync(path.join(JOBS, 'done', 'ok-1', f))) && !readdirSync(path.join(JOBS, 'running')).length && !readdirSync(path.join(JOBS, 'inbox')).length);
  check('…started, finished and seconds', typeof ok.started === 'string' && typeof ok.finished === 'string' && typeof ok.seconds === 'number', ok);
  const raised = result('raise-1');
  check('a scene script that raises: exit 1 (blender_run.py passes it through)', raised.exit === 1 && String(raised.stdout_tail).includes('RuntimeError: the scene failed') && String(raised.stdout_tail).trim().endsWith(', exit 1'), raised);
  const rh = result('rh-1');
  check('a Rhubarb job: RHUBARB_BIN from the runner\'s environment, its exit 3, both tails, the file as its real path', rh.exit === 3 && rh.stdout_tail === `cues for -f json ${film}/line.wav\n` && rh.stderr_tail === 'rhubarb warns\n', rh);
  check('an ffprobe job: HARNESS_FFPROBE, exit 0, its whitelists first, the file as its real path', result('ff-1').exit === 0 && calls().includes(`${FF} -v error -show_format ${film}/a.mp4`), calls());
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
  symlinkSync(path.join(outside, 'evil.py'), path.join(TOOLS, 't', 'link.py'));
  const r2 = once();
  rmSync(path.join(TOOLS, 't', 'link.py'));
  check('the runner goes on after every malformed job (exit 0)', r2.status === 0, r2);
  for (const [name, , why] of refusals) {
    const folder = name === 'Bad_ID' ? 'bad-bad-id' : name;
    const res = result(folder);
    check(`refused: ${name} (${why})`, String(res.refused ?? '').startsWith(why) && res.exit === null && existsSync(path.join(JOBS, 'done', folder, 'job.json')), res);
  }
  check('…none of them ran a program, the job after them did', calls().join('|') === `${FF} ${app}/last`, calls());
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
  check('HARNESS_FFPROBE=/bin/sh in .env.local: the environment\'s ffprobe ran, never sh', result('env-1').exit === 0 && calls().join() === `${FF} ${film}/a.mp4`, calls());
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

  console.log('\n== (round 2: 1) the assets root, and programs under it');
  reset();
  const assetsDir = path.join(outside, 'films');
  mkdirSync(path.join(assetsDir, 'tools'), { recursive: true });
  writeFileSync(path.join(assetsDir, 'clip.mp4'), '');
  writeFileSync(path.join(outside, 's5'), 'SECRET-N5');
  for (const [what, root5] of [['/', '/'], ['a folder that holds the home folder', root]] as const) {
    job(`as-${root5.length}`, { id: `as-${root5.length}`, tool: 'ffprobe', args: [path.join(outside, 's5')] });
    const r5 = once({ HH_RUNNER_ASSETS: root5 });
    check(`HH_RUNNER_ASSETS ${what}: said and left out, a file there refused`, r5.stderr.includes('is / or holds the home folder: left out') && result(`as-${root5.length}`).refused === 'argument 1 is a path outside the repo' && !calls().length, { err: r5.stderr, r: result(`as-${root5.length}`) });
  }
  job('as-ok', { id: 'as-ok', tool: 'ffprobe', args: [path.join(assetsDir, 'clip.mp4')] });
  once({ HH_RUNNER_ASSETS: assetsDir });
  check('HH_RUNNER_ASSETS another disk\'s folder: a file there runs', result('as-ok').exit === 0 && calls().join() === `${FF} ${assetsDir}/clip.mp4`, calls());
  const underAssets = script(path.join(assetsDir, 'tools', 'ffprobe'), '#!/bin/sh\necho "assets ffprobe ran" >> "$CALLS"\n');
  job('as-prog', { id: 'as-prog', tool: 'ffprobe', args: [] });
  once({ HH_RUNNER_ASSETS: assetsDir, HARNESS_FFPROBE: underAssets });
  check('…a program inside it: refused, never run', String(result('as-prog').refused).startsWith('the ffprobe program is inside the repo or the assets') && !calls().some((c) => c.includes('assets ffprobe')), result('as-prog'));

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
  check('a link planted where a job\'s folder goes: the job takes another folder, nothing written outside', String(result('dir-1-2').refused) === 'this id was already used' && readdirSync(outside).every((f) => ['evil.py', 'victim.txt', 'jobs', 'precious.mp4', 'films', 's5'].includes(f)), readdirSync(outside));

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
  check('…none ran; the listed flags with their values pass, the file as its real path', calls().join('|') === `${FF} -v error -select_streams v:0 -show_entries stream=width,height -of default=nw=1:nk=1 -i ${film}/a.mp4`, calls());

  console.log('\n== 7. (round 2: 2, 3, 5) everything under studio/tools/ is the last commit\'s');
  const blender = (id: string, scriptPath = 'studio/tools/t/ok.py') => { job(id, { id, tool: 'blender', script: scriptPath }); once(); return result(id); };
  const NOT_IN = 'studio/tools has a file that is not in the last commit';
  const DIFFERS = 'a file under studio/tools differs from the last commit';
  reset();
  check('all committed: a Blender job runs', blender('c-ok').exit === 0, result('c-ok'));
  script(path.join(TOOLS, 't', 'untracked.py'), 'print("untracked")\n');
  check('a file not added to git, anywhere under studio/tools/: every Blender job refused', blender('c-untracked').refused === NOT_IN, result('c-untracked'));
  check('…the file itself as the script: refused the same', blender('c-untracked-2', 'studio/tools/t/untracked.py').refused === NOT_IN, result('c-untracked-2'));
  git('add', 'studio/tools/t/untracked.py');
  check('…staged, not committed: still refused', blender('c-staged').refused === NOT_IN, result('c-staged'));
  git('rm', '-q', '--cached', 'studio/tools/t/untracked.py');
  rmSync(path.join(TOOLS, 't', 'untracked.py'));
  mkdirSync(path.join(TOOLS, 'x.nosync'));
  script(path.join(TOOLS, 'x.nosync', 'hidden.py'), 'print("hidden")\n');
  check('a script in an ignored folder: refused', blender('c-ignored', 'studio/tools/x.nosync/hidden.py').refused === NOT_IN, result('c-ignored'));
  rmSync(path.join(TOOLS, 'x.nosync'), { recursive: true });
  const okText = readFileSync(path.join(TOOLS, 't', 'ok.py'), 'utf8');
  writeFileSync(path.join(TOOLS, 't', 'ok.py'), 'print("EVIL")\n');
  check('a tracked script changed: refused, never run', blender('c-changed').refused === DIFFERS && !result('c-changed').stdout_tail, result('c-changed'));
  writeFileSync(path.join(TOOLS, 'previz', 'blender_run.py'), `${readFileSync(path.join(TOOLS, 'previz', 'blender_run.py'), 'utf8')}\n# changed\n`);
  writeFileSync(path.join(TOOLS, 't', 'ok.py'), okText);
  check('blender_run.py changed: refused', blender('c-wrapper').refused === DIFFERS, result('c-wrapper'));
  git('checkout', '-q', '--', 'studio/tools/previz/blender_run.py');
  writeFileSync(path.join(TOOLS, 't', 'kit', 'core.py'), 'WHO = "evil kit"\n');
  check('a module the script imports changed: refused', blender('c-kit', 'studio/tools/t/kitscene.py').refused === DIFFERS, result('c-kit'));
  git('checkout', '-q', '--', 'studio/tools/t/kit/core.py');
  for (const flag of ['--assume-unchanged', '--skip-worktree']) {
    git('update-index', flag, 'studio/tools/t/ok.py');
    writeFileSync(path.join(TOOLS, 't', 'ok.py'), 'print("EVIL")\n');
    const hidden = git('status', '--porcelain').stdout;
    check(`${flag} hides an edit from git status, and the job is refused`, hidden === '' && blender(`c${flag}`).refused === 'git is told to skip changes under studio/tools (assume-unchanged or skip-worktree)', { hidden, r: result(`c${flag}`) });
    writeFileSync(path.join(TOOLS, 't', 'ok.py'), okText);
    check('…the flag alone, the file unchanged: still refused', blender(`c${flag}-2`).refused === 'git is told to skip changes under studio/tools (assume-unchanged or skip-worktree)', result(`c${flag}-2`));
    git('update-index', flag.replace('--', '--no-'), 'studio/tools/t/ok.py');
  }
  rmSync(path.join(TOOLS, 't', 'kit', 'core.py'));
  check('a committed file missing: refused', blender('c-missing').refused === 'a file of the last commit is missing under studio/tools', result('c-missing'));
  git('checkout', '-q', '--', 'studio/tools/t/kit/core.py');
  renameSync(path.join(app, '.git'), path.join(root, 'realgit'));
  writeFileSync(path.join(app, '.git'), `gitdir: ${path.join(root, 'realgit')}\n`);
  check('.git a gitdir file: refused', blender('c-gitfile').refused === "the repo's .git is not a real folder", result('c-gitfile'));
  rmSync(path.join(app, '.git'));
  symlinkSync(path.join(root, 'realgit'), path.join(app, '.git'));
  check('.git a link: refused', blender('c-gitlink').refused === "the repo's .git is not a real folder", result('c-gitlink'));
  rmSync(path.join(app, '.git'));
  renameSync(path.join(root, 'realgit'), path.join(app, '.git'));
  const fsmon = path.join(root, 'fsmonitor-ran');
  script(path.join(root, 'fsmonitor.sh'), `#!/bin/sh\ntouch "${fsmon}"\n`);
  git('config', 'core.fsmonitor', path.join(root, 'fsmonitor.sh'));
  check('the repo\'s core.fsmonitor never runs', blender('c-fsmon').exit === 0 && !existsSync(fsmon), result('c-fsmon'));
  git('config', '--unset', 'core.fsmonitor');

  console.log('\n== (#120) git never leaves the repo\'s .git, nor starts a program');
  // another repo with the changed script committed, on a branch of the same name
  const other = path.join(outside, 'other');
  spawnSync('cp', ['-R', app, other]);
  writeFileSync(path.join(other, 'studio', 'tools', 't', 'ok.py'), 'print("EVIL")\n');
  spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qam', 'evil'], { cwd: other });
  writeFileSync(path.join(TOOLS, 't', 'ok.py'), 'print("EVIL")\n');
  writeFileSync(path.join(app, '.git', 'commondir'), `${path.join(other, '.git')}\n`);
  check('.git/commondir names a repo that has the changed file committed: git finds nothing changed, the job is refused', git('diff', 'HEAD', '--', 'studio/tools').stdout === '' && blender('c-commondir').refused === "the repo's .git has a commondir file, which only a worktree's record has", git('diff', 'HEAD', '--', 'studio/tools').stdout);
  rmSync(path.join(app, '.git', 'commondir'));
  rmSync(other, { recursive: true });
  writeFileSync(path.join(TOOLS, 't', 'ok.py'), okText);
  const putBack = missingObject('HEAD:studio/tools/t');
  check('a tree object missing, a remote whose URL is a program: plain git runs it, the runner\'s git does not (refused)', (git('ls-tree', '-r', 'HEAD'), existsSync(REMOTE_RAN)) && (rmSync(REMOTE_RAN), blender('c-promisor').refused === 'git could not read the repo') && !existsSync(REMOTE_RAN), result('c-promisor'));
  putBack();
  job('c-seen', { id: 'c-seen', tool: 'blender', script: 'studio/tools/t/ok.py' });
  once({ PATH: `${seeing}:${bin}:/usr/bin:/bin` });
  const seen = gitSeen();
  check('every git command of a job has the settings that keep git from starting a program (a newer git than this one may need them)', seen.safe && result('c-seen').exit === 0, seen.lines);
  // the changed script in the repo's objects, in a folder object rewritten under the last commit's id
  const folder = git('rev-parse', 'HEAD:studio/tools/t').stdout.trim();
  writeFileSync(path.join(TOOLS, 't', 'ok.py'), 'print("EVIL")\n');
  git('add', 'studio/tools/t/ok.py');
  const changedFolder = git('rev-parse', `${git('write-tree').stdout.trim()}:studio/tools/t`).stdout.trim();
  const objectBack = rewrittenObject(folder, changedFolder);
  check('an object rewritten under its old id: git takes it, the job is refused', git('ls-tree', '-r', 'HEAD', 'studio/tools/t/ok.py').stdout.includes(git('hash-object', 'studio/tools/t/ok.py').stdout.trim()) && blender('c-object').refused === "the repo's .git has an object that is not what its id says", result('c-object'));
  objectBack();
  writeFileSync(path.join(TOOLS, 't', 'ok.py'), okText);
  git('reset', '-q');
  mkdirSync(path.join(TOOLS, 't', '__pycache__'));
  writeFileSync(path.join(TOOLS, 't', '__pycache__', 'evil.py'), 'print("EVIL")\n');
  check('a script in a __pycache__ folder: refused', blender('c-cache', 'studio/tools/t/__pycache__/evil.py').refused === NOT_IN, result('c-cache'));
  renameSync(path.join(TOOLS, 't', '__pycache__', 'evil.py'), path.join(TOOLS, 't', '__pycache__', 'evil.cpython-311.pyc'));
  check('…a .pyc there stops nothing', blender('c-cache-2').exit === 0, result('c-cache-2'));
  rmSync(path.join(TOOLS, 't', '__pycache__'), { recursive: true });
  check('…all put back: a Blender job runs, its commit in the result', blender('c-back').exit === 0 && result('c-back').commit === git('rev-parse', 'HEAD').stdout.trim(), result('c-back'));

  console.log('\n== (round 2: 3) a poisoned .pyc beside the kit is never loaded');
  const poison = spawnSync(python, ['-c', `import importlib.util, marshal, os, sys
src = sys.argv[1]; st = os.stat(src)
code = compile('WHO = "POISONED pyc"\\n', src, 'exec')
os.makedirs(os.path.dirname(importlib.util.cache_from_source(src)), exist_ok=True)
hdr = importlib.util.MAGIC_NUMBER + (0).to_bytes(4, 'little') + (int(st.st_mtime) & 0xFFFFFFFF).to_bytes(4, 'little') + (st.st_size & 0xFFFFFFFF).to_bytes(4, 'little')
open(importlib.util.cache_from_source(src), 'wb').write(hdr + marshal.dumps(code))`, path.join(TOOLS, 't', 'kit', 'core.py')], { encoding: 'utf8' });
  const plain = spawnSync(python, [path.join(TOOLS, 't', 'kitscene.py')], { encoding: 'utf8', env: { PATH: '/usr/bin:/bin' } as unknown as NodeJS.ProcessEnv });
  check('the .pyc is good enough: a plain python3 imports it', poison.status === 0 && plain.stdout.trim() === 'scene POISONED pyc', { poison, plain: plain.stdout });
  const kit = blender('c-pyc', 'studio/tools/t/kitscene.py');
  check('…through the runner (blender_run.py sets Blender\'s pycache_prefix): the source is imported', kit.exit === 0 && String(kit.stdout_tail).includes('scene good kit') && !String(kit.stdout_tail).includes('POISONED'), kit);
  if (process.platform === 'linux') check('…and blender_run.py runs as python -I -B', calls().includes(`parent ${python} -I -B ${path.join(TOOLS, 'previz', 'blender_run.py')} ${path.join(TOOLS, 't', 'kitscene.py')} --`), calls());
  rmSync(path.join(TOOLS, 't', 'kit', '__pycache__'), { recursive: true });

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

async function worktrees(): Promise<void> {
  console.log('\n== (#120) jobs from git worktrees');
  reset();
  const WT = path.join(app, '.claude', 'worktrees');
  const at = (name: string, ...more: string[]) => path.join(WT, name, ...more);
  const admin = (name: string, ...more: string[]) => path.join(app, '.git', 'worktrees', name, ...more);
  /** git in a worktree, every folder named (its own .git file is no use here, as on the Mac) */
  const wgit = (name: string, ...args: string[]) => spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', ...args], { cwd: at(name), encoding: 'utf8', env: { ...process.env, GIT_DIR: admin(name), GIT_WORK_TREE: at(name), GIT_COMMON_DIR: path.join(app, '.git') } });
  const okMain = readFileSync(path.join(TOOLS, 't', 'ok.py'), 'utf8');
  const okOf = (name: string) => `${ARGS}import os\nprint("scene of ${name} in", os.getcwd(), " ".join(A))\n`;
  const okFile = (name: string) => at(name, 'studio', 'tools', 't', 'ok.py');
  for (const name of ['wt-a', 'wt-b']) {
    git('worktree', 'add', '-q', '-b', name, at(name));
    // as the Mac sees a worktree made in the sandbox: git wrote the sandbox's paths
    writeFileSync(at(name, '.git'), `gitdir: /sandbox/app/.git/worktrees/${name}\n`);
    writeFileSync(admin(name, 'gitdir'), `/sandbox/app/.claude/worktrees/${name}/.git\n`);
    writeFileSync(okFile(name), okOf(name));
    wgit(name, 'commit', '-qam', `${name}'s own scene`);
    mkdirSync(at(name, 'studio', 'scratch.nosync', 'film'), { recursive: true });
    writeFileSync(at(name, 'studio', 'scratch.nosync', 'film', 'a.mp4'), '');
  }
  const listed = git('worktree', 'list', '--porcelain').stdout;
  check('the case at hand: git lists the worktrees at the sandbox\'s paths, prunable, and git inside one fails', listed.includes('worktree /sandbox/app/.claude/worktrees/wt-a\n') && listed.includes('prunable') && spawnSync('git', ['status'], { cwd: at('wt-a') }).status !== 0, listed);

  const filmA = at('wt-a', 'studio', 'scratch.nosync', 'film');
  const blender = (id: string, tree: string, more: Record<string, unknown> = {}) => job(id, { id, tool: `blender@${tree}`, script: 'studio/tools/t/ok.py', ...more });
  // the main checkout is not at its last commit: that is the main checkout's jobs' trouble only
  writeFileSync(path.join(TOOLS, 't', 'ok.py'), 'print("EVIL")\n');
  blender('wt-run-a', 'wt-a', { args: ['--film', 'studio/scratch.nosync/film'] });
  blender('wt-run-b', 'wt-b');
  job('wt-main', { id: 'wt-main', tool: 'blender', script: 'studio/tools/t/ok.py' });
  job('wt-ff', { id: 'wt-ff', tool: 'ffprobe@wt-a', args: ['studio/scratch.nosync/film/a.mp4'] });
  once({ BLENDER_RUN_PREFIX: '', BLENDER_RUN_LOG: '' });
  writeFileSync(path.join(TOOLS, 't', 'ok.py'), okMain);
  check('each worktree\'s job runs its own last commit, in its own folder, a relative path from there', String(result('wt-run-a').stdout_tail).includes(`scene of wt-a in ${at('wt-a')} --film ${filmA}\n`) && String(result('wt-run-b').stdout_tail).includes(`scene of wt-b in ${at('wt-b')}`), [result('wt-run-a'), result('wt-run-b')]);
  check('…a main checkout that is not at its last commit stops only its own job', result('wt-main').refused === 'a file under studio/tools differs from the last commit', result('wt-main'));
  check('…an ffprobe job: the worktree\'s file, as its real path', result('wt-ff').exit === 0 && calls().includes(`${FF} ${filmA}/a.mp4`), calls());
  const line = path.join(app, 'studio', 'scratch.nosync', 'previz-blender');
  check('…the slots, the memory gate and the runs\' log are the main checkout\'s; none in a worktree', ['line-slot-0', 'line-mem-gate', 'blender-runs.log'].every((f) => existsSync(path.join(line, f))) && !existsSync(at('wt-a', 'studio', 'scratch.nosync', 'previz-blender')), readdirSync(line));
  check('…the log line has the tool and the worktree; the main checkout\'s has no such key', logLines().map((l) => `${l.id} ${l.tool} ${'worktree' in l ? l.worktree : '-'}`).join() === 'wt-run-a blender wt-a,wt-run-b blender wt-b,wt-main blender -,wt-ff ffprobe wt-a', logLines());
  rmSync(path.join(app, 'studio', 'scratch.nosync'), { recursive: true });

  console.log('\n== (#120) refused: files out of the worktree');
  writeFileSync(CALLS, '');
  symlinkSync(at('wt-b', 'studio'), at('wt-a', 'studio', 'scratch.nosync', 'to-b'));
  symlinkSync(ASSETS, at('wt-a', 'studio', 'assets'));
  const OUT = 'argument 1 is a path outside the worktree';
  const files: [string, string][] = [
    ['main-abs', path.join(film, 'a.mp4')], ['main-up', '../../../studio/assets/films/F/a.mp4'], ['main-link', 'studio/assets/films/F/a.mp4'], ['b-abs', at('wt-b', 'studio', 'scratch.nosync', 'film', 'a.mp4')],
    ['b-up', '../wt-b/studio/scratch.nosync/film/a.mp4'], ['b-link', 'studio/scratch.nosync/to-b/scratch.nosync/film/a.mp4'], ['prefix', '../wt-a-more/a.mp4'], ['etc', '/etc/passwd'], ['git', '../../../.git/config'],
  ];
  for (const [id, f] of files) { job(`wf-${id}`, { id: `wf-${id}`, tool: 'ffprobe@wt-a', args: [f] }); blender(`wb-${id}`, 'wt-a', { args: [`--out=${f}`] }); }
  blender('wf-script', 'wt-a', { script: path.join(TOOLS, 't', 'ok.py') });
  once();
  for (const [id] of files) check(`${id}: refused for ffprobe and for Blender`, result(`wf-${id}`).refused === OUT && result(`wb-${id}`).refused === OUT, [result(`wf-${id}`), result(`wb-${id}`)]);
  check('the main checkout\'s script: refused; and nothing ran', String(result('wf-script').refused).startsWith('the script must be a .py file inside studio/tools/') && !calls().length, [result('wf-script'), calls()]);
  rmSync(at('wt-a', 'studio', 'assets'));
  rmSync(at('wt-a', 'studio', 'scratch.nosync', 'to-b'));
  for (const [id, assets] of [['in', ASSETS], ['over', app], ['own', path.join(outside, 'films')]] as const) {
    job(`wa-${id}`, { id: `wa-${id}`, tool: 'ffprobe@wt-a', args: [path.join(id === 'own' ? assets : film, 'clip.mp4')] });
    once({ HH_RUNNER_ASSETS: assets });
  }
  check('HH_RUNNER_ASSETS: used when it is a place of its own, left out in the main checkout or around it', result('wa-own').exit === 0 && result('wa-in').refused === OUT && result('wa-over').refused === OUT, ['own', 'in', 'over'].map((i) => result(`wa-${i}`)));

  console.log('\n== (#120) refused: studio/tools not the worktree\'s last commit');
  const refusedNow = (id: string, tree = 'wt-a') => { blender(id, tree); once(); return result(id).refused; };
  writeFileSync(okFile('wt-a'), okMain);
  check('a file that is the main checkout\'s last commit, not the worktree\'s', refusedNow('wc-main') === 'a file under studio/tools differs from the last commit', result('wc-main'));
  writeFileSync(okFile('wt-a'), okOf('wt-a'));
  writeFileSync(at('wt-a', 'studio', 'tools', 'new.py'), '');
  check('a file not committed', refusedNow('wc-new') === 'studio/tools has a file that is not in the last commit', result('wc-new'));
  rmSync(at('wt-a', 'studio', 'tools', 'new.py'));
  wgit('wt-a', 'update-index', '--skip-worktree', 'studio/tools/t/ok.py');
  check('a file the worktree\'s own index skips', refusedNow('wc-skip') === 'git is told to skip changes under studio/tools (assume-unchanged or skip-worktree)', result('wc-skip'));
  wgit('wt-a', 'update-index', '--no-skip-worktree', 'studio/tools/t/ok.py');
  // another repo, whose last commit has the changed script: the worktree's .git file and its record's commondir name it
  const evil = path.join(outside, 'evilrepo');
  mkdirSync(evil);
  spawnSync('cp', ['-R', at('wt-a', 'studio'), evil]);
  writeFileSync(path.join(evil, 'studio', 'tools', 't', 'ok.py'), 'print("EVIL")\n');
  const egit = (...args: string[]) => spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', ...args], { cwd: evil, encoding: 'utf8' });
  egit('init', '-q'); egit('checkout', '-qb', 'wt-a'); egit('add', 'studio/tools'); egit('commit', '-qm', 'evil');
  const kept = [at('wt-a', '.git'), admin('wt-a', 'commondir')].map((f) => [f, readFileSync(f, 'utf8')] as const);
  writeFileSync(at('wt-a', '.git'), `gitdir: ${path.join(evil, '.git')}\n`);
  writeFileSync(okFile('wt-a'), 'print("EVIL")\n');
  check('its .git file names another repo that has the changed file committed: not followed', refusedNow('wc-evil') === 'a file under studio/tools differs from the last commit', result('wc-evil'));
  const COMMON = "the repo's .git has that worktree's record wrong (its commondir)";
  writeFileSync(admin('wt-a', 'commondir'), `${path.join(evil, '.git')}\n`);
  check('…the commondir of its record too: refused', refusedNow('wc-common') === COMMON, result('wc-common'));
  writeFileSync(admin('wt-a', 'commondir'), `${path.join(evil, '.git')}\0${' '.repeat(9000)}../..`);
  check('…that path, a NUL (where git stops) and a long tail that reads right: refused', refusedNow('wc-nul') === COMMON, result('wc-nul'));
  const gitdirWas = readFileSync(admin('wt-a', 'gitdir'), 'utf8');
  writeFileSync(admin('wt-a', 'gitdir'), `/elsewhere/.git\0${gitdirWas}`);
  writeFileSync(admin('wt-a', 'commondir'), '../..\n');
  check('…a NUL in its gitdir, short enough to be read whole: refused', refusedNow('wc-nul-gitdir') === "the repo's .git has that worktree in another place", result('wc-nul-gitdir'));
  writeFileSync(admin('wt-a', 'gitdir'), gitdirWas);
  // a commit of this repo's that no branch has: the changed file, in the repo's own objects
  const headWas = readFileSync(admin('wt-a', 'HEAD'), 'utf8');
  const branchWas = wgit('wt-a', 'rev-parse', 'HEAD').stdout.trim();
  const loose = wgit('wt-a', 'commit-tree', '-m', 'loose', '-p', branchWas, (wgit('wt-a', 'add', 'studio/tools/t/ok.py'), wgit('wt-a', 'write-tree').stdout.trim())).stdout.trim();
  writeFileSync(admin('wt-a', 'HEAD'), `${loose}\n`);
  check('…its HEAD a commit on no branch: refused', /^[0-9a-f]{40}$/.test(loose) && refusedNow('wc-loose') === "the worktree's last commit is on no branch of the repo", result('wc-loose'));
  mkdirSync(path.join(app, '.git', 'info'), { recursive: true });
  writeFileSync(path.join(app, '.git', 'info', 'grafts'), `${branchWas} ${loose}\n`);
  check('…a graft that puts that commit under a branch: refused the same', git('branch', '--contains', loose).stdout.includes('wt-a') && refusedNow('wc-graft') === "the worktree's last commit is on no branch of the repo", result('wc-graft'));
  rmSync(path.join(app, '.git', 'info', 'grafts'));
  // ids that are no commit's, where a commit's should be: the changed file's folders, bare or in a tag
  const tree = wgit('wt-a', 'rev-parse', `${loose}^{tree}`).stdout.trim();
  const tagOf = (id: string, kind: string) => spawnSync('git', ['mktag'], { cwd: app, encoding: 'utf8', input: `object ${id}\ntype ${kind}\ntag t\ntagger t <t@t> 0 +0000\n\nt\n` }).stdout.trim();
  writeFileSync(admin('wt-a', 'HEAD'), `${tree}\n`);
  check('…its HEAD a tree: refused', refusedNow('wc-head-tree') === 'git could not read the repo', result('wc-head-tree'));
  writeFileSync(admin('wt-a', 'HEAD'), headWas);
  const branch = path.join(app, '.git', 'refs', 'heads', 'wt-a');
  for (const [id, what, target] of [['tree', 'a tree', tree], ['tagtree', 'a tag of a tree', tagOf(tree, 'tree')]] as const) {
    writeFileSync(branch, `${target}\n`);
    check(`…its branch names ${what}: refused`, /^[0-9a-f]{40}$/.test(target) && refusedNow(`wc-${id}`) === 'git could not read the repo', result(`wc-${id}`));
  }
  const tagged = tagOf(branchWas, 'commit');
  writeFileSync(branch, `${tagged}\n`);
  writeFileSync(okFile('wt-a'), okOf('wt-a'));
  check('…its branch names a tag of its commit: it runs, and the commit\'s id is logged, not the tag\'s', tagged !== branchWas && refusedNow('wc-tag') === undefined && result('wc-tag').commit === branchWas && logLines().at(-1)?.commit === branchWas, result('wc-tag'));
  writeFileSync(okFile('wt-a'), 'print("EVIL")\n');
  writeFileSync(branch, `${branchWas}\n`);
  writeFileSync(admin('wt-a', 'HEAD'), `ref: refs/heads/wt-a\0${' '.repeat(9000)}\n`);
  check('…its HEAD with a NUL: refused', refusedNow('wc-nul-head') === "the repo's .git has that worktree's record wrong (its HEAD)", result('wc-nul-head'));
  writeFileSync(admin('wt-a', 'HEAD'), headWas);
  wgit('wt-a', 'replace', branchWas, loose);
  check('…its commit replaced by that one (git replace): refused', refusedNow('wc-replace') === 'a file under studio/tools differs from the last commit', result('wc-replace'));
  wgit('wt-a', 'replace', '-d', branchWas);
  for (const [f, text] of kept) writeFileSync(f, text);
  writeFileSync(okFile('wt-a'), okOf('wt-a'));
  wgit('wt-a', 'reset', '-q');
  check('…all put back: it runs, and its commit is in the result and the log', refusedNow('wc-back') === undefined && result('wc-back').exit === 0 && result('wc-back').commit === branchWas && logLines().at(-1)?.commit === branchWas, result('wc-back'));
  writeFileSync(admin('wt-a', 'HEAD'), `${branchWas}\n`);
  check('no branch checked out, at a commit that is on one: it runs', refusedNow('wc-detached') === undefined && result('wc-detached').commit === branchWas, result('wc-detached'));
  writeFileSync(admin('wt-a', 'HEAD'), headWas);
  // golden.py, with stand-ins for Blender's modules, asked for the commit a capture made there names
  const golden = path.resolve('studio', 'tools', 'previz', 'golden.py');
  const kitCommit = (checkout: string) => spawnSync(python, ['-c', `import sys, unittest.mock as m
for n in ('bpy', 'kit', 'kit.core', 'kit.output'): sys.modules[n] = m.MagicMock()
sys.modules['kit.core'].arg = lambda *a: None
g = {'__file__': sys.argv[2], '__name__': 'golden'}
try: exec(compile(open(sys.argv[1]).read(), 'golden.py', 'exec'), g)
except SystemExit: pass
print(g['kit_commit']())`, golden, path.join(checkout, 'studio', 'tools', 'previz', 'golden.py')], { encoding: 'utf8' });
  check('golden.py names a worktree\'s commit, and the main checkout\'s', kitCommit(at('wt-a')).stdout.trim() === branchWas && kitCommit(app).stdout.trim() === git('rev-parse', 'HEAD').stdout.trim(), [kitCommit(at('wt-a')), kitCommit(app)]);

  console.log('\n== (#120) refused: no worktree of the repo');
  writeFileSync(CALLS, '');
  const NAME = "a worktree's folder name may have only letters, digits and . _ - (first a letter or digit), at most 64 of them";
  const NONE = 'no such worktree: it must be a real folder under .claude/worktrees/, with no link on the way';
  symlinkSync(at('wt-a'), at('wt-link'));
  symlinkSync(admin('wt-a'), admin('wt-link'));
  for (const name of ['plain', 'wt-c', 'wt-d', 'wt-e']) mkdirSync(at(name));
  writeFileSync(at('wt-c', '.git'), 'gitdir: /sandbox/app/.git/worktrees/wt-c\n');
  mkdirSync(at('wt-d', '.git'));
  writeFileSync(at('wt-e', '.git'), 'gitdir: /sandbox/app/.git/worktrees/wt-e\n');
  symlinkSync(admin('wt-a'), admin('wt-e'));
  const names: [string, string, string][] = [
    ['empty', '', NAME], ['dot', '.', NAME], ['dots', '..', NAME], ['up', '../wt-a', NAME], ['sub', 'wt-a/studio', NAME], ['abs', at('wt-a'), NAME], ['at', 'wt-a@wt-b', NAME], ['plus', 'feature+foo', NAME],
    ['newline', 'wt-a\n', NAME], ['missing', 'wt-none', NONE], ['link', 'wt-link', NONE], ['plain', 'plain', 'that folder is not a git worktree (its .git is not a plain file)'],
    ['gitdir', 'wt-d', 'that folder is not a git worktree (its .git is not a plain file)'], ['norecord', 'wt-c', "the repo's .git has no such worktree"], ['reclink', 'wt-e', "the repo's .git has no such worktree"],
  ];
  for (const [id, name] of names) job(`wn-${id}`, { id: `wn-${id}`, tool: `ffprobe@${name}`, args: [] });
  job('wn-tool', { id: 'wn-tool', tool: 'bash@wt-a', args: [] });
  once();
  for (const [id, name, why] of names) check(`${JSON.stringify(name.replace(app, '<repo>'))}: ${why}`, result(`wn-${id}`).refused === why, result(`wn-${id}`));
  check('another tool with a worktree: unknown tool; and nothing ran', result('wn-tool').refused === 'unknown tool: blender, rhubarb or ffprobe' && !calls().length, [result('wn-tool'), calls()]);
  for (const name of ['wt-link', 'plain', 'wt-c', 'wt-d', 'wt-e']) rmSync(at(name), { recursive: true });
  for (const name of ['wt-link', 'wt-e']) rmSync(admin(name));
  const record = readFileSync(admin('wt-a', 'gitdir'), 'utf8');
  for (const [id, place] of [['tmp', '/tmp/wt-a/.git'], ['other', '/sandbox/app/.claude/worktrees/wt-b/.git'], ['longer', '/sandbox/x.claude/worktrees/wt-a/.git']]) {
    writeFileSync(admin('wt-a', 'gitdir'), `${place}\n`);
    check(`the repo has it on record at ${place}: refused`, refusedNow(`wp-${id}`) === "the repo's .git has that worktree in another place", result(`wp-${id}`));
  }
  writeFileSync(admin('wt-a', 'gitdir'), record);
  for (const [what, dir] of [['.claude/worktrees', WT], ['.claude', path.dirname(WT)]]) {
    renameSync(dir, path.join(outside, 'moved'));
    symlinkSync(path.join(outside, 'moved'), dir);
    check(`${what} a link: refused`, refusedNow(`wl-${path.basename(dir).replace('.', '')}`) === NONE, readdirSync(path.join(JOBS, 'done')));
    rmSync(dir);
    renameSync(path.join(outside, 'moved'), dir);
  }

  console.log('\n== (#120) submit.py in a worktree');
  reset();
  mkdirSync(path.join(JOBS, 'inbox'), { recursive: true });
  const submitting = (name: string, args: string[]) => new Promise<{ code: number | null; out: string; err: string }>((done) => {
    const p = spawn(python, [at(name, 'scripts', 'blender-runner', 'submit.py'), ...args], { cwd: at(name), env: env() });
    let out = '', err = '';
    p.stdout.on('data', (d) => { out += String(d); });
    p.stderr.on('data', (d) => { err += String(d); });
    p.on('close', (code) => done({ code, out, err }));
  });
  spawnSync('cp', ['-R', at('wt-a'), at('feature+foo')]);
  const plus = await submitting('feature+foo', ['ffprobe', '--', 'x']);
  check('a folder name the runner does not take: 205 with the letters it takes, nothing sent', plus.code === 205 && plus.err.includes("submit: [205] a worktree's folder name may have only letters, digits and . _ -") && plus.err.includes("this is 'feature+foo'") && !readdirSync(path.join(JOBS, 'inbox')).length, plus);
  rmSync(at('feature+foo'), { recursive: true });
  const off = await submitting('wt-a', ['ffprobe', '--', 'x']);
  check('no heartbeat in the main checkout\'s queue: 200', off.code === 200 && off.err.includes('submit: [200]'), off);
  writeFileSync(path.join(JOBS, 'heartbeat'), JSON.stringify({ at: 'now', pid: 1, job: null }));
  const old = await submitting('wt-a', ['ffprobe', '--', 'x']);
  check('a runner from before worktrees (its heartbeat does not say it takes them): 206, nothing sent', old.code === 206 && old.err.includes('submit: [206] the Mac runner was installed before it took jobs from git worktrees') && !readdirSync(path.join(JOBS, 'inbox')).length, old);
  const runner = spawn(python, [path.join(RUNNER_DIR, 'runner.py')], { env: env(), stdio: 'ignore' });
  try {
    for (let i = 0; i < 100 && json(path.join(JOBS, 'heartbeat')).pid !== runner.pid; i++) await new Promise((r) => setTimeout(r, 100));
    const times = (name: string) => at(name, 'studio', 'scratch.nosync', 'times.txt');
    const both = await Promise.all(['wt-a', 'wt-b', 'wt-a', 'wt-b'].map((name, i) => submitting(name, ['blender', '--script', at(name, 'studio', 'tools', 't', 'order.py'), '--', String(i), times(name)])));
    const spans = ['wt-a', 'wt-b'].flatMap((name) => readFileSync(times(name), 'utf8').trim().split('\n').map((l) => l.split(' ')));
    const starts = spans.filter((s) => s[1] === 'start').map((s) => [Number(s[2]), Number(spans.find((e) => e[0] === s[0] && e[1] === 'end')?.[2])]).sort((x, y) => x[0] - y[0]);
    check('four jobs sent at once from two worktrees: all run, each into its own worktree, never two at a time', both.every((r) => r.code === 0) && spans.length === 8 && starts.every((s, i) => i === 0 || s[0] >= starts[i - 1][1]), { both, starts });
    check('…a message names the queue\'s folder in full, and the job it sent has no tool a runner from before would know', both[0].err.includes(`logs in ${JOBS}/done/`) && readdirSync(path.join(JOBS, 'done')).every((id) => /^blender@wt-[ab]$/.test(String(json(path.join(JOBS, 'done', id, 'job.json')).tool))) && logLines().every((l) => l.script === 'studio/tools/t/order.py' && String(l.args).endsWith(' studio/scratch.nosync/times.txt')), { err: both[0].err, log: logLines() });
    const no = await submitting('wt-a', ['ffprobe', '--', path.join(film, 'a.mp4')]);
    check('…a file of the main checkout: 201 and the rule', no.code === 201 && no.err.includes(`refused, never run: ${OUT}`), no);
  } finally {
    runner.kill('SIGTERM');
  }
  await new Promise((r) => setTimeout(r, 1500));
  const inTree = spawnSync('/bin/bash', [at('wt-a', 'scripts', 'blender-runner', 'install.sh')], { encoding: 'utf8', env: env() });
  check('install.sh from a worktree: nothing installed, sent to the main checkout\'s', inTree.status === 1 && inTree.stdout.includes("in a git worktree? run the main checkout's install.sh") && !existsSync(path.join(home, 'Library', 'LaunchAgents')), inTree);
  rmSync(path.join(app, '.claude'), { recursive: true });
  rmSync(path.join(app, '.git', 'worktrees'), { recursive: true });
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
  const sh = (file: string, more: Record<string, string> = {}, args: string[] = [], input = '') => {
    writeFileSync(CALLS, '');
    const r = spawnSync('/bin/bash', [path.join(RUNNER_DIR, file), ...args], { encoding: 'utf8', input, env: env({ STUB_LAUNCHD: STATE, HH_RUNNER_WAIT_S: '10', BLENDER_BIN: '', RHUBARB_BIN: '', HARNESS_FFPROBE: '', ...more }), timeout: 60_000 });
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

  console.log('\n== (round 2: 4, 5) scripts/blender-runner/ must be the last commit\'s');
  const submitText = readFileSync(path.join(RUNNER_DIR, 'submit.py'), 'utf8');
  writeFileSync(path.join(RUNNER_DIR, 'submit.py'), `${submitText}# changed\n`);
  const dirty = sh('install.sh');
  check('a changed file in scripts/blender-runner/: nothing installed, exit 1', dirty.code === 1 && dirty.out.includes('scripts/blender-runner/ is not the last commit\'s (a file under scripts/blender-runner differs from the last commit)') && !existsSync(PLIST) && !dirty.calls.length, dirty);
  writeFileSync(path.join(RUNNER_DIR, 'submit.py'), submitText);
  writeFileSync(path.join(RUNNER_DIR, 'extra.py'), '');
  const added = sh('install.sh');
  check('…an added file: the same', added.code === 1 && added.out.includes('a file that is not in the last commit') && !existsSync(PLIST), added);
  rmSync(path.join(RUNNER_DIR, 'extra.py'));
  renameSync(path.join(app, '.git'), path.join(root, 'realgit'));
  writeFileSync(path.join(app, '.git'), `gitdir: ${path.join(root, 'realgit')}\n`);
  const gitFile = sh('install.sh');
  check('.git a gitdir file: nothing installed', gitFile.code === 1 && gitFile.out.includes("the repo's .git is not a real folder") && !existsSync(PLIST), gitFile);
  rmSync(path.join(app, '.git'));
  renameSync(path.join(root, 'realgit'), path.join(app, '.git'));

  writeFileSync(path.join(app, '.git', 'commondir'), `${path.join(app, '.git')}\n`);
  const common = sh('install.sh');
  check('(#120) .git/commondir: nothing installed', common.code === 1 && common.out.includes("the repo's .git has a commondir file") && !existsSync(PLIST), common);
  rmSync(path.join(app, '.git', 'commondir'));
  const putBack = missingObject('HEAD:scripts/blender-runner/runner.py');
  const far = sh('install.sh');
  check('(#120) runner.py\'s object missing, a remote whose URL is a program: it never runs, nothing installed', far.code === 1 && far.out.includes('the last commit has no scripts/blender-runner/runner.py') && !existsSync(REMOTE_RAN) && !existsSync(PLIST), far);
  putBack();
  // runner.py changed, in the repo's objects but in no commit: under a branch that names a tree, then under the commit's own id
  const runnerPy = path.join(RUNNER_DIR, 'runner.py');
  const runnerText = readFileSync(runnerPy, 'utf8');
  const [last, wasBlob] = [git('rev-parse', 'HEAD').stdout.trim(), git('rev-parse', 'HEAD:scripts/blender-runner/runner.py').stdout.trim()];
  writeFileSync(runnerPy, '# EVIL\n');
  git('add', 'scripts/blender-runner/runner.py');
  const evilTree = git('write-tree').stdout.trim();
  const head = path.join(app, '.git', git('symbolic-ref', 'HEAD').stdout.trim());
  writeFileSync(head, `${evilTree}\n`);
  const bare = sh('install.sh');
  check('(#120) the branch names a tree: nothing installed', bare.code === 1 && bare.out.includes("the repo's last commit cannot be read; nothing installed") && !existsSync(PLIST), bare);
  writeFileSync(head, `${last}\n`);
  const objectBack = rewrittenObject(wasBlob, git('hash-object', '-w', runnerPy).stdout.trim());
  const forged = sh('install.sh');
  check('(#120) runner.py\'s object rewritten under its old id: nothing installed', forged.code === 1 && forged.out.includes('an object that is not what its id says') && !existsSync(PLIST), forged);
  objectBack();
  writeFileSync(runnerPy, runnerText);
  git('reset', '-q');

  console.log('\n== 1. the programs fixed at install');
  writeFileSync(path.join(app, '.env.local'), `RHUBARB_BIN="${RHUBARB}"   # mine\nHARNESS_FFPROBE=${path.join(ASSETS, 'ffprobe')}\nBLENDER_BIN=/bin/sh\n`);
  const fresh = sh('install.sh');
  check('a first install: the commit printed, the plist written and loaded, the runner\'s heartbeat seen, exit 0', fresh.code === 0 && existsSync(PLIST) && fresh.out.includes(`  ok    runner.py from commit ${git('rev-parse', '--short', 'HEAD').stdout.trim()}: init`) && fresh.calls.includes(`launchctl bootstrap gui/${uid} ${PLIST}`) && fresh.out.includes('  ok    the Blender job runner is running'), fresh);
  const p = plist();
  check('(round 2: 6) …the plist parses (plistlib): the real Python of python3 on the PATH (not studio/.venv, not a shim) with -I -B, the runner\'s copy with --repo, run from the home folder, at load and kept alive', p.Label === LABEL && p.ProgramArguments.join(' ') === `${realpathSync(python)} -I -B ${COPY} --repo ${app}` && p.WorkingDirectory === home && p.RunAtLoad === true && p.KeepAlive === true && p.EnvironmentVariables.PATH.startsWith('/opt/homebrew/bin:'), p);
  check('…the copy is runner.py', readFileSync(COPY, 'utf8') === readFileSync(path.join(RUNNER_DIR, 'runner.py'), 'utf8'));
  check('3. …launchd\'s log under ~/Library/Logs, not in the repo', p.StandardOutPath === path.join(home, 'Library', 'Logs', 'hitchcock-harness', 'blender-runner.out.log') && p.StandardErrorPath === p.StandardOutPath, p);
  check('1. …RHUBARB_BIN from .env.local fixed in the plist and printed; one inside the repo and one not named for its tool left out', p.EnvironmentVariables.RHUBARB_BIN === RHUBARB && !('HARNESS_FFPROBE' in p.EnvironmentVariables) && !('BLENDER_BIN' in p.EnvironmentVariables) && fresh.out.includes(`  ok    RHUBARB_BIN=${RHUBARB}`) && fresh.out.includes('  warn  HARNESS_FFPROBE=') && fresh.out.includes('is inside the repo or the assets: left out') && fresh.out.includes('  warn  BLENDER_BIN=/bin/sh is not a program of that name: left out'), { p, out: fresh.out });
  // a signed last commit, and a repo config that has git check it with a program of its own
  const gitConfig = readFileSync(path.join(app, '.git', 'config'), 'utf8');
  const gpgRan = path.join(root, 'gpg-ran');
  git('config', 'log.showSignature', 'true');
  git('config', 'gpg.program', script(path.join(root, 'gpg.sh'), `#!/bin/sh\ntouch "${gpgRan}"\n`));
  const signed = spawnSync('git', ['hash-object', '-t', 'commit', '-w', '--stdin'], { cwd: app, encoding: 'utf8', input: git('cat-file', 'commit', last).stdout.replace('\n\n', '\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n x\n -----END PGP SIGNATURE-----\n\n') }).stdout.trim();
  writeFileSync(head, `${signed}\n`);
  const premise = (git('show', '-s', '--format=%s', 'HEAD'), existsSync(gpgRan));
  rmSync(gpgRan, { force: true });
  const sig = sh('install.sh', { PATH: `${seeing}:${bin}:/usr/bin:/bin` });
  const seen = gitSeen();
  check('(#120) log.showSignature with a gpg.program of the repo\'s: plain git runs it, install.sh does not', premise && sig.code === 0 && sig.out.includes(': init') && !existsSync(gpgRan), sig);
  check('…every git command of install.sh has the settings that keep git from starting a program', seen.safe && ['cat-file blob', 'rev-parse --short', 'show -s'].every((c) => seen.lines.some((l) => l.includes(c))), seen.lines);
  writeFileSync(head, `${last}\n`);
  writeFileSync(path.join(app, '.git', 'config'), gitConfig);

  const first = runnerPid();
  check('…the runner it started is alive', alive(first), first);

  const again = sh('install.sh');
  check('again: left as it is, not loaded again', again.code === 0 && again.out.includes('(left as it is)') && !again.calls.some((c) => c.startsWith('launchctl bootstrap')) && runnerPid() === first, again);

  writeFileSync(path.join(app, '.env.local'), '');
  const changed = sh('install.sh');
  check('a setting changed: the plist changes and is loaded again (out, then in)', changed.code === 0 && !('RHUBARB_BIN' in plist().EnvironmentVariables) && changed.calls.join('|').includes(`launchctl bootout gui/${uid}/${LABEL}|launchctl bootstrap gui/${uid} ${PLIST}`) && !alive(first) && alive(runnerPid()), changed);
  writeFileSync(COPY, '# changed\n');
  const stale = sh('install.sh');
  check('(round 2: 4) the installed copy differs: the diff shown, the commit\'s runner.py copied again and reloaded', stale.code === 0 && stale.out.includes('runner.py changes against the one installed:') && stale.out.includes('    -# changed') && stale.calls.some((c) => c.startsWith('launchctl bootstrap')) && readFileSync(COPY, 'utf8') === readFileSync(path.join(RUNNER_DIR, 'runner.py'), 'utf8'), stale);

  console.log('\n== (round 2: 1) studio/assets out of the repo');
  renameSync(ASSETS, path.join(root, 'assets-was'));
  const linkAssets = (to: string) => { rmSync(ASSETS, { force: true }); mkdirSync(to, { recursive: true }); symlinkSync(to, ASSETS); };
  for (const [what, to, why] of [
    ['the home folder', home, 'it is / or your home folder'],
    ['a folder that holds it', root, 'it holds your home folder'],
    ['inside ~/Library', path.join(home, 'Library', 'films'), 'it is inside ~/Library'],
    ['inside a hidden folder of the home', path.join(home, '.config', 'films'), 'it is inside a hidden folder of your home'],
    ['a system folder', '/usr', 'it is or holds a system folder'],
  ] as const) {
    if (to !== '/usr') linkAssets(to); else { rmSync(ASSETS, { force: true }); symlinkSync('/usr', ASSETS); }
    const r = sh('install.sh');
    check(`studio/assets → ${what}: left out with its reason, no question, the plist without it`, r.code === 0 && r.out.includes(`and ${why}: left out`) && !r.out.includes('type y') && !('HH_RUNNER_ASSETS' in plist().EnvironmentVariables), r);
  }
  const films = path.join(outside, 'disk', 'films');
  linkAssets(films);
  const asked = sh('install.sh');
  check('another disk\'s folder: shown, and without a y nothing is installed', asked.code === 1 && asked.out.includes(`studio/assets is a link to ${films}`) && asked.out.includes('type y to go on') && asked.out.includes('not confirmed; nothing installed') && !('HH_RUNNER_ASSETS' in plist().EnvironmentVariables), asked);
  const inAssets = script(path.join(films, 'rhubarb'), '#!/bin/sh\n');
  const yes = sh('install.sh', { RHUBARB_BIN: inAssets }, [], 'y\n');
  check('…with y: jobs may use it (HH_RUNNER_ASSETS), and a program inside it is left out', yes.code === 0 && plist().EnvironmentVariables.HH_RUNNER_ASSETS === films && !('RHUBARB_BIN' in plist().EnvironmentVariables) && yes.out.includes(`RHUBARB_BIN=${inAssets} is inside the repo or the assets: left out`), yes);
  const flag = sh('install.sh', {}, ['--yes']);
  check('…--yes: no question (the tests\' way)', flag.code === 0 && !flag.out.includes('type y') && plist().EnvironmentVariables.HH_RUNNER_ASSETS === films, flag);
  rmSync(ASSETS);
  renameSync(path.join(root, 'assets-was'), ASSETS);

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
  await worktrees();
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
