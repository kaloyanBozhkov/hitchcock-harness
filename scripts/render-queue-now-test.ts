// npx tsx scripts/render-queue-now-test.ts
// What GET /api/renders answers (src/server/edit/render-queue-now.ts), which swap-live.sh and stop-live.sh ask before
// they stop the server: on a tiny synthetic film in a temp folder (deleted after), with real ffmpeg and the real render
// queue, it says busy while a render runs and while one waits, names them, and says not busy once the queue is empty
// or every job left in it was cancelled. Never touches a real film.
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const FFMPEG = process.env.HARNESS_FFMPEG || 'ffmpeg';
const root = mkdtempSync(path.join(os.tmpdir(), 'render-queue-now-test-'));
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

const dir = path.join(repo, 'assets', 'films', 'synth');
const version = (v: string, w: number, h: number, src: string, out: number) => JSON.stringify({
  version: v, fps: 24, width: w, height: h, by: 'user', at: new Date().toISOString(), note: v, markers: [],
  tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: [{ id: 'c1', src, in: 0, out, at: 0 }] },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [{ id: 'c1a', src, in: 0, out, at: 0 }] },
  ],
}, null, 1);

async function main(): Promise<void> {
  const N = await import('../src/server/edit/render-queue-now');
  console.log('== a server that never rendered');
  const empty = N.renderQueueNow();
  check('not busy, its own pid, nothing waiting', !empty.busy && empty.pid === process.pid && empty.waiting.length === 0 && !empty.running, JSON.stringify(empty));
  check('said plainly', N.saidOf(empty) === 'no render queued or running');

  mkdirSync(path.join(dir, 'media'), { recursive: true });
  mkdirSync(path.join(dir, 'cut', 'renders'), { recursive: true });
  const media = (name: string, secs: number) => execFileSync(FFMPEG, ['-hide_banner', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', `testsrc2=s=480x854:r=24:d=${secs}`, '-f', 'lavfi', '-i', `sine=frequency=440:sample_rate=48000:duration=${secs}`,
    '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', '-y', path.join(dir, 'media', name)]);
  media('long.mp4', 60);
  media('a.mp4', 2);
  writeFileSync(path.join(repo, 'films.txt'), 'synth\n');
  writeFileSync(path.join(dir, 'cut', 'v1.json'), version('v1', 1080, 1920, 'media/long.mp4', 60));
  writeFileSync(path.join(dir, 'cut', 'v2.json'), version('v2', 480, 854, 'media/a.mp4', 1.5));

  const R = await import('../src/server/edit/render');
  try {
    console.log('== a render running and one waiting');
    await R.queueRender('synth', 'v1', 'master');
    await R.queueRender('synth', 'v2', 'proxy');
    let q = N.renderQueueNow();
    for (let i = 0; i < 100 && !q.running; i++) { await sleep(50); q = N.renderQueueNow(); }
    check('busy', q.busy, JSON.stringify(q));
    check('names the running one', q.running?.film === 'synth' && q.running.version === 'v1' && q.running.kind === 'master', JSON.stringify(q.running));
    check('names the waiting one', q.waiting.length === 1 && q.waiting[0].version === 'v2' && q.waiting[0].kind === 'proxy', JSON.stringify(q.waiting));
    check('said in words', /^rendering the master of v1 \(synth(, \d+%)?\); 1 more queued: the 480p of v2 \(synth\)$/.test(N.saidOf(q)), N.saidOf(q));

    console.log('== the waiting one cancelled: only the running one counts');
    await R.cancelRender('synth', 'v2', 'proxy');
    q = N.renderQueueNow();
    check('still busy, nothing waiting', q.busy && q.waiting.length === 0 && q.running?.version === 'v1', JSON.stringify(q));

    console.log('== the running one cancelled too');
    await R.cancelRender('synth', 'v1', 'master');
    let idle = false;
    for (let i = 0; i < 200 && !idle; i++) { idle = !N.renderQueueNow().busy; if (!idle) await sleep(50); }
    check('not busy once it has stopped', idle, JSON.stringify(N.renderQueueNow()));

    console.log('== a short render to the end');
    await R.queueRender('synth', 'v2', 'master');
    check('busy while it is queued or runs', N.renderQueueNow().busy);
    await R.drain();
    check('not busy after it is done', !N.renderQueueNow().busy, JSON.stringify(N.renderQueueNow()));
  } finally {
    for (const [v, k] of [['v1', 'master'], ['v2', 'master'], ['v2', 'proxy']] as const) await R.cancelRender('synth', v, k).catch(() => undefined);
    await R.drain().catch(() => undefined);
    rmSync(root, { recursive: true, force: true });
  }
  console.log(`\n${checks} checks passed`);
}
main().then(() => process.exit(0), (e: unknown) => { console.error(e); rmSync(root, { recursive: true, force: true }); process.exit(1); });
