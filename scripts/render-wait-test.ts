// npx tsx scripts/render-wait-test.ts
// The render wait (scripts/render-wait.ts), on a synthetic film in a temp folder (deleted after) with a fake app: an
// HTTP server on a free port that answers GET /api/films/<film>/cut/render/<v> as the app does, and writes the files a
// render writes (render.ts run: the mp4s, then the log section) when the test says. Covered: a 480p already there (no
// marker written), a master done (both files), a master made again (-2, its own log; an older section is not taken),
// a failure in the log, the limit reached, the marker still there after success, a master up to date (the app takes
// the ask and makes nothing), and the files alone when the app does not answer. Never touches a real film or a running app.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync, appendFileSync } from 'node:fs';
import http from 'node:http';
import type { AddressInfo } from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { sections } from './render-wait';

let n = 0;
const ok = async (what: string, f: () => Promise<void>) => { await f(); n++; console.log(`ok · ${what}`); };

const root = mkdtempSync(path.join(os.tmpdir(), 'render-wait-test-'));
const repo = path.join(root, 'repo');
let filmNo = 0;
const later = (ms: number, f: () => void) => setTimeout(f, ms);
const stamp = () => new Date().toISOString();
/** A fresh film folder with a saved v1 and an empty cut/renders/. */
function newFilm(): { slug: string; dir: string; r: (rel: string) => string } {
  const slug = `f${++filmNo}`;
  const dir = path.join(repo, 'assets', 'films', slug);
  mkdirSync(path.join(dir, 'cut', 'renders'), { recursive: true });
  writeFileSync(path.join(dir, 'cut', 'v1.json'), JSON.stringify({ version: 'v1', fps: 24, width: 1080, height: 1920, tracks: [] }));
  return { slug, dir, r: (rel) => path.join(dir, 'cut', 'renders', rel) };
}

async function main(): Promise<void> {
// the fake app: per film, the state of v1's renders it answers with
const states = new Map<string, Record<string, unknown>>();
const server = http.createServer((req, res) => {
  const m = /^\/api\/films\/([^/]+)\/cut\/render\/(v\d+)$/.exec(req.url ?? '');
  if (req.method !== 'GET' || !m) { res.writeHead(404).end(); return; }
  res.writeHead(200, { 'content-type': 'application/json' }).end(JSON.stringify({ version: m[2], ...(states.get(m[1]) ?? {}) }));
});
await new Promise<void>((r) => server.listen(0, '127.0.0.1', r));
const app = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
// a port nobody listens on: the app "does not answer"
const dead = await new Promise<string>((r) => { const s = http.createServer().listen(0, '127.0.0.1', () => { const p = (s.address() as AddressInfo).port; s.close(() => r(`http://127.0.0.1:${p}`)); }); });

function run(slug: string, extra: string[], at = app): Promise<{ code: number; out: string }> {
  return new Promise((resolve) => {
    const p = spawn('node_modules/.bin/tsx', ['scripts/render-wait.ts', '--repo', repo, '--film', slug, '--version', 'v1', '--app', at, '--grace', '2', ...extra], { env: { ...process.env, HARNESS_FILM_REPO: repo } });
    let out = '';
    p.stdout.on('data', (d) => (out += d));
    p.stderr.on('data', (d) => (out += d));
    p.on('close', (code) => resolve({ code: code ?? -1, out }));
  });
}

try {
  await ok('the log sections are read as the app writes them', async () => {
    const t = `== master render of v3 · 2026-12-09T10:00:00.000Z\nlength …\ndone in 61.2 s → cut/renders/v3-master.mp4 and cut/renders/v3-master.no-subtitles.mp4\n\n== proxy render of v3 · 2026-12-09T10:05:00.000Z (the check made when the version appeared; nothing rendered)\nFAILED: the timeline does not check out:\n  clip c1\n\n== master lufs14 render of v3 · 2026-12-09T10:06:00.000Z\ndone in 3 s → x\n\n== master render of v3 (made again: v3-master-2.mp4, beside the one before) · 2026-12-09T10:07:00.000Z\n`;
    const s = sections(t, 'cut/renders/v3.log');
    assert.equal(s.length, 2, 'the options render and the unfinished section are not taken');
    assert.deepEqual(s[0].done, ['cut/renders/v3-master.mp4', 'cut/renders/v3-master.no-subtitles.mp4']);
    assert.equal(s[1].kind, 'proxy');
    assert.match(s[1].failed!, /does not check out/);
  });

  await ok('a 480p already there is the answer at once, and nothing is asked', async () => {
    const f = newFilm();
    writeFileSync(f.r('v1-proxy.mp4'), 'x');
    const r = await run(f.slug, ['--kind', 'proxy']);
    assert.equal(r.code, 0, r.out);
    assert.match(r.out, /Done: the 480p of v1 is there/);
    assert.match(r.out, /cut\/renders\/v1-proxy\.mp4/);
    assert.ok(!existsSync(f.r('v1.proxy-requested')), 'no marker written');
  });

  await ok('a master done: both files; the marker is still there and it still says done', async () => {
    const f = newFilm();
    states.set(f.slug, { master: { state: 'none' } });
    later(400, () => states.set(f.slug, { master: { state: 'running', percent: 10, startedAt: stamp() } }));
    later(1500, () => {
      const started = stamp();
      writeFileSync(f.r('v1-master.mp4'), 'x');
      writeFileSync(f.r('v1-master.no-subtitles.mp4'), 'x');
      // the job says done a moment before its log is written (render.ts run: state, then the log in finally)
      states.set(f.slug, { master: { state: 'done', path: 'cut/renders/v1-master.mp4', finishedAt: stamp() } });
      later(1500, () => appendFileSync(f.r('v1.log'), `== master render of v1 · ${started}\ndone in 1.1 s → cut/renders/v1-master.mp4 and cut/renders/v1-master.no-subtitles.mp4\n`));
    });
    const r = await run(f.slug, ['--kind', 'master', '--limit', '30']);
    assert.equal(r.code, 0, r.out);
    assert.match(r.out, /Done: the master of v1\./);
    assert.match(r.out, /assets\/films\/f\d+\/cut\/renders\/v1-master\.mp4/);
    assert.match(r.out, /v1-master\.no-subtitles\.mp4/);
    assert.ok(existsSync(f.r('v1.master-requested')), 'the marker stays');
  });

  await ok('marker still there from an earlier ask: --no-ask waits for the section after it and says done', async () => {
    const f = newFilm();
    writeFileSync(f.r('v1.master-requested'), '');
    states.set(f.slug, { master: { state: 'running', percent: 50 } });
    later(800, () => {
      writeFileSync(f.r('v1-master.mp4'), 'x');
      appendFileSync(f.r('v1.log'), `== master render of v1 · ${stamp()}\ndone in 1 s → cut/renders/v1-master.mp4\n`);
    });
    const r = await run(f.slug, ['--kind', 'master', '--no-ask', '--limit', '20']);
    assert.equal(r.code, 0, r.out);
    assert.match(r.out, /v1-master\.mp4/);
    assert.ok(!/no-subtitles/.test(r.out), 'one file when the cut has no subtitles');
    assert.ok(existsSync(f.r('v1.master-requested')));
  });

  await ok('a master made again: the -2 files, from its own log; the first master\'s older section is not taken', async () => {
    const f = newFilm();
    writeFileSync(f.r('v1-master.mp4'), 'x');
    writeFileSync(f.r('v1-master.no-subtitles.mp4'), 'x');
    writeFileSync(f.r('v1.log'), '== master render of v1 · 2026-12-01T10:00:00.000Z\ndone in 60 s → cut/renders/v1-master.mp4 and cut/renders/v1-master.no-subtitles.mp4\n');
    states.set(f.slug, { master: { state: 'done', path: 'cut/renders/v1-master.mp4' } });
    later(300, () => states.set(f.slug, { master: { state: 'queued' } }));
    later(1200, () => states.set(f.slug, { master: { state: 'running', percent: 40 } }));
    later(2500, () => {
      writeFileSync(f.r('v1-master-2.mp4'), 'x');
      writeFileSync(f.r('v1-master-2.no-subtitles.mp4'), 'x');
      writeFileSync(f.r('v1-master-2.log'), `== master render of v1 (made again: v1-master-2.mp4, beside the one before) · ${stamp()}\ndone in 1 s → cut/renders/v1-master-2.mp4 and cut/renders/v1-master-2.no-subtitles.mp4\n`);
      states.set(f.slug, { master: { state: 'done', path: 'cut/renders/v1-master-2.mp4', finishedAt: stamp() } });
    });
    const r = await run(f.slug, ['--kind', 'master', '--limit', '30']);
    assert.equal(r.code, 0, r.out);
    assert.match(r.out, /made again/);
    assert.match(r.out, /v1-master-2\.mp4/);
    assert.match(r.out, /v1-master-2\.no-subtitles\.mp4/);
    assert.ok(!/v1-master\.mp4/.test(r.out), 'not the first master');
  });

  await ok('a failure in the log: FAILED with the log\'s last lines, exit 1', async () => {
    const f = newFilm();
    states.set(f.slug, { master: { state: 'running', percent: 5 } });
    later(1000, () => {
      appendFileSync(f.r('v1.log'), `== master render of v1 · ${stamp()}\nlength 00:00:10:00\nFAILED: ffmpeg failed:\nNo such file: take3-1080p.mp4\n`);
      states.set(f.slug, { master: { state: 'failed', error: 'ffmpeg failed', finishedAt: stamp() } });
    });
    const r = await run(f.slug, ['--kind', 'master', '--limit', '20']);
    assert.equal(r.code, 1, r.out);
    assert.match(r.out, /^FAILED: the master of v1: ffmpeg failed/m);
    assert.match(r.out, /\| No such file: take3-1080p\.mp4/);
  });

  await ok('the limit reached: "still running after N s", exit 2', async () => {
    const f = newFilm();
    states.set(f.slug, { master: { state: 'running', percent: 33 } });
    const r = await run(f.slug, ['--kind', 'master', '--limit', '3']);
    assert.equal(r.code, 2, r.out);
    assert.match(r.out, /Still running after 3 s: the master of v1 is running, 33%/);
    assert.match(r.out, /--no-ask/);
  });

  await ok('a master up to date: the app takes the ask, makes nothing; the one there is the answer', async () => {
    const f = newFilm();
    writeFileSync(f.r('v1-master-3.mp4'), 'x');
    writeFileSync(f.r('v1-master-3.no-subtitles.mp4'), 'x');
    states.set(f.slug, { master: { state: 'done', path: 'cut/renders/v1-master-3.mp4' } });
    const r = await run(f.slug, ['--kind', 'master', '--limit', '20']);
    assert.equal(r.code, 0, r.out);
    assert.match(r.out, /up to date/);
    assert.match(r.out, /v1-master-3\.mp4[\s\S]*v1-master-3\.no-subtitles\.mp4/);
  });

  await ok('the app does not answer: the files alone (a 480p made, then the limit says the app is not there)', async () => {
    const f = newFilm();
    later(800, () => {
      writeFileSync(f.r('v1-proxy.mp4'), 'x');
      appendFileSync(f.r('v1.log'), `== proxy render of v1 · ${stamp()}\ndone in 2 s → cut/renders/v1-proxy.mp4\n`);
    });
    const r = await run(f.slug, ['--kind', 'proxy', '--limit', '20'], dead);
    assert.equal(r.code, 0, r.out);
    assert.match(r.out, /v1-proxy\.mp4/);
    assert.ok(existsSync(f.r('v1.proxy-requested')), 'the marker was written');
    const g = newFilm();
    const r2 = await run(g.slug, ['--kind', 'master', '--limit', '2'], dead);
    assert.equal(r2.code, 2, r2.out);
    assert.match(r2.out, /did not answer/);
  });

  await ok('refusals: a version that is not saved, a wrong kind', async () => {
    const f = newFilm();
    const r = await new Promise<{ code: number; out: string }>((resolve) => {
      const p = spawn('node_modules/.bin/tsx', ['scripts/render-wait.ts', '--repo', repo, '--film', f.slug, '--version', 'v9', '--kind', 'master', '--app', dead]);
      let out = ''; p.stdout.on('data', (d) => (out += d)); p.on('close', (code) => resolve({ code: code ?? -1, out }));
    });
    assert.equal(r.code, 1);
    assert.match(r.out, /no saved version v9/);
    assert.ok(!existsSync(f.r('v9.master-requested')));
    const r2 = await run(f.slug, ['--kind', 'final']);
    assert.equal(r2.code, 1);
    assert.match(r2.out, /proxy or master/);
  });
  console.log(`\n${n} checks passed`);
} finally {
  server.close();
  rmSync(root, { recursive: true, force: true });
}
}

main().catch((e) => { console.error(e); process.exit(1); });
