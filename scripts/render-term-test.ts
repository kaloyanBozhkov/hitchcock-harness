// npx tsx scripts/render-term-test.ts
// A server that is stopped ends its own render's ffmpeg (render.ts stopRendersOnTerm; scripts/swap-live.sh and
// stop-live.sh, docs/built-app.md): on a tiny synthetic film in a temp folder (deleted after), with real ffmpeg and the
// real render queue. A real SIGTERM to this process (with a listener standing in for Next's own shutdown, as in
// `next start`): the running render's ffmpeg exits, the render ends cancelled with its scratch folder gone and nothing in
// cut/renders/, the queued one never starts, a new request is refused in words. A process that exits while ffmpeg runs
// (Next's exit after its shutdown) takes its ffmpeg with it. A process with no SIGTERM listener of its own gets none
// from render.ts (TERM still ends it). A TERM while the render is in its caption step (python) stops that process too. Every pid it checks is one it started; `ps -p` only reads.
import { execFileSync, spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const FFMPEG = process.env.HARNESS_FFMPEG || 'ffmpeg';
const mode = process.argv[2] ?? 'main';
const root = process.argv[3] ?? mkdtempSync(path.join(os.tmpdir(), 'render-term-test-'));
const repo = path.join(root, 'repo');
process.env.HARNESS_FILM_REPO = repo;
process.env.HARNESS_DIR = path.join(root, 'harness');
process.env.HARNESS_NO_CUT_WATCH = '1';
delete process.env.HARNESS_AUTO_480P;

let checks = 0;
function check(what: string, ok: boolean, got = ''): void {
  checks++;
  console.log(`${ok ? 'ok' : 'FAIL'} · ${what}${got ? ` · ${got}` : ''}`);
  if (!ok) throw new Error(`failed: ${what}`);
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
async function until(ok: () => boolean, ms = 20000): Promise<boolean> {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) { if (ok()) return true; await sleep(50); }
  return ok();
}
const alive = (pid: number): boolean => {
  try {
    const stat = execFileSync('/bin/ps', ['-p', String(pid), '-o', 'stat='], { encoding: 'utf8' }).trim();
    return stat.length > 0 && !stat.startsWith('Z');
  } catch { return false; }
};

const dir = path.join(repo, 'assets', 'films', 'synth');
const version = (v: string, w: number, h: number, src: string, out: number) => JSON.stringify({
  version: v, fps: 24, width: w, height: h, by: 'user', at: new Date().toISOString(), note: v, markers: [],
  tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: [{ id: 'c1', src, in: 0, out, at: 0 }] },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [{ id: 'c1a', src, in: 0, out, at: 0 }] },
  ],
}, null, 1);
function makeFilm(): void {
  mkdirSync(path.join(dir, 'media'), { recursive: true });
  mkdirSync(path.join(dir, 'cut', 'renders'), { recursive: true });
  const media = (name: string, secs: number) => execFileSync(FFMPEG, ['-hide_banner', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', `testsrc2=s=480x854:r=24:d=${secs}`, '-f', 'lavfi', '-i', `sine=frequency=440:sample_rate=48000:duration=${secs}`,
    '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', '-y', path.join(dir, 'media', name)]);
  media('long.mp4', 90);
  media('a.mp4', 2);
  writeFileSync(path.join(repo, 'films.txt'), 'synth\n');
  writeFileSync(path.join(dir, 'cut', 'v1.json'), version('v1', 1080, 1920, 'media/long.mp4', 90));
  writeFileSync(path.join(dir, 'cut', 'v2.json'), version('v2', 480, 854, 'media/a.mp4', 1.5));
  // v3: a cut with one subtitle line, so its render runs the caption step (python, stood in for by a long sleeper)
  const v3 = JSON.parse(version('v3', 480, 854, 'media/a.mp4', 1.5));
  v3.tracks.push({ id: 'C1', kind: 'captions', name: 'Subtitles', clips: [{ id: 't1', text: 'a line', in: 0, out: 1, at: 0 }] });
  writeFileSync(path.join(dir, 'cut', 'v3.json'), JSON.stringify(v3, null, 1));
  writeFileSync(path.join(root, 'slow-python.sh'), '#!/bin/sh\nexec /bin/sleep 60\n', { mode: 0o755 });
}

/** Child mode 'exit': stands in for Next, starts the long render, prints its ffmpeg pids, then exits at once. */
async function childExit(): Promise<void> {
  process.on('SIGTERM', () => undefined);
  const R = await import('../src/server/edit/render');
  await R.queueRender('synth', 'v1', 'master');
  await until(() => R.jobChildPids('synth', 'v1', 'master').length > 0, 30000);
  console.log(`PIDS ${R.jobChildPids('synth', 'v1', 'master').join(',')}`);
  process.exit(0);
}
/** Child mode 'caption': stands in for Next (a SIGTERM listener that does not exit); its render is in the caption step
 *  (python, here a sleeper); TERM to itself must stop that step's process too, as it stops ffmpeg. */
async function childCaption(): Promise<void> {
  process.on('SIGTERM', () => undefined);
  process.env.HARNESS_PYTHON = path.join(root, 'slow-python.sh');
  const R = await import('../src/server/edit/render');
  await R.queueRender('synth', 'v3', 'master');
  await until(() => R.jobChildPids('synth', 'v3', 'master').length > 0, 30000);
  const pids = R.jobChildPids('synth', 'v3', 'master');
  const cmd = pids.map((p) => { try { return execFileSync('/bin/ps', ['-p', String(p), '-o', 'command='], { encoding: 'utf8' }).trim(); } catch { return ''; } });
  console.log(`CAPTION ${pids.join(',')} ${cmd.join('|')}`);
  process.kill(process.pid, 'SIGTERM');
  const gone = await until(() => pids.every((p) => !alive(p)), 3000);
  console.log(`GONE ${gone}`);
  // never leave the sleeper behind, whatever the result: it is this process's own child
  for (const p of pids) if (alive(p)) process.kill(p, 'SIGKILL');
  process.exit(0);
}
/** Child mode 'bare': no SIGTERM listener before render.ts loads. */
async function childBare(): Promise<void> {
  await import('../src/server/edit/render');
  console.log(`LISTENERS ${process.listenerCount('SIGTERM')} ${process.listenerCount('exit')}`);
}

async function main(): Promise<void> {
  makeFilm();
  // Next's own shutdown listener in `next start` is there before any app code loads (start-server.js): a stand-in
  let termSeen = 0;
  process.on('SIGTERM', () => { termSeen++; });
  const R = await import('../src/server/edit/render');
  const N = await import('../src/server/edit/render-queue-now');
  const tmpDir = path.join(root, 'harness', 'render-tmp');
  const scratch = () => (existsSync(tmpDir) ? readdirSync(tmpDir).filter((n) => n.startsWith('synth-v1-master-')) : []);
  try {
    console.log('== a render running and one queued, then SIGTERM');
    await R.queueRender('synth', 'v1', 'master');
    await R.queueRender('synth', 'v2', 'proxy');
    check('the long master starts and its ffmpeg runs', await until(() => R.jobChildPids('synth', 'v1', 'master').length > 0, 30000));
    await sleep(800);
    const pids = R.jobChildPids('synth', 'v1', 'master');
    check('its ffmpeg is alive and its scratch folder is there', pids.every(alive) && scratch().length === 1, pids.join(','));
    process.kill(process.pid, 'SIGTERM');
    check('the stand-in for Next saw the TERM', await until(() => termSeen === 1, 2000));
    check('the render\'s ffmpeg exited within 3 s', await until(() => pids.every((p) => !alive(p)), 3000), pids.join(','));
    const film = await (await import('../src/server/edit/timeline')).cutFilm('synth');
    check('the render ends cancelled', await until(() => R.jobChildPids('synth', 'v1', 'master').length === 0, 3000) && (await until(() => scratch().length === 0, 5000)) && (await R.renderStates(film, 'v1')).master?.state === 'cancelled');
    check('nothing landed in cut/renders', !existsSync(path.join(dir, 'cut', 'renders', 'v1-master.mp4')));
    await sleep(1500);
    check('the queued 480p never started', (await R.renderStates(film, 'v2')).proxy?.state === 'queued' && !existsSync(path.join(dir, 'cut', 'renders', 'v2-proxy.mp4')) && R.jobChildPids('synth', 'v2', 'proxy').length === 0);
    check('GET /api/renders still says what is lost (the queued one)', N.renderQueueNow().busy && N.renderQueueNow().waiting.length === 1);
    let refused = '';
    try { await R.queueRender('synth', 'v2', 'master'); } catch (e) { refused = `${(e as { status?: number }).status} ${(e as Error).message}`; }
    check('a new render asked now is refused in words', refused === '503 The app is restarting; ask for the render again in a moment.', refused);

    console.log('== a process that exits while its render runs');
    const runChild = (m: string): Promise<string> => new Promise((resolve, reject) => {
      const c = spawn(process.execPath, ['--import', 'tsx', __filename, m, root], { stdio: ['ignore', 'pipe', 'inherit'], env: process.env });
      let out = '';
      c.stdout.on('data', (d: Buffer) => { out += d.toString(); });
      const t = setTimeout(() => { c.kill('SIGKILL'); reject(new Error(`child ${m} did not end: ${out}`)); }, 60000);
      c.on('exit', () => { clearTimeout(t); resolve(out); });
    });
    const out = await runChild('exit');
    const childPids = (/PIDS ([\d,]+)/.exec(out)?.[1] ?? '').split(',').filter(Boolean).map(Number);
    check('its render had ffmpeg running', childPids.length > 0, out.trim());
    check('they went with it (SIGKILL on exit)', await until(() => childPids.every((p) => !alive(p)), 3000), childPids.join(','));

    console.log('== a TERM while the render is in its caption step');
    const cap = await runChild('caption');
    const capPids = (/CAPTION ([\d,]+)/.exec(cap)?.[1] ?? '').split(',').filter(Boolean).map(Number);
    check('the caption step\'s process is the job\'s own child', capPids.length > 0 && /slow-python\.sh|sleep 60/.test(cap), cap.trim());
    check('the TERM stopped it within 3 s', /GONE true/.test(cap) && capPids.every((p) => !alive(p)), cap.trim());

    console.log('== a process with no SIGTERM listener of its own');
    const bare = await runChild('bare');
    check('render.ts adds none (TERM still ends it)', /LISTENERS 0 0/.test(bare), bare.trim());
  } finally {
    // nothing of ours left running: every child the queue still holds, stopped by its own object
    for (const [v, k] of [['v1', 'master'], ['v2', 'proxy'], ['v2', 'master']] as const) await R.cancelRender('synth', v, k).catch(() => undefined);
  }
  console.log(`\n${checks} checks passed`);
}

const run = mode === 'exit' ? childExit : mode === 'bare' ? childBare : mode === 'caption' ? childCaption : main;
run().then(() => {
  if (mode === 'main') { rmSync(root, { recursive: true, force: true }); process.exit(0); }
}, (e) => {
  console.error(e);
  if (mode === 'main') rmSync(root, { recursive: true, force: true });
  process.exit(1);
});
