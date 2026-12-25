// npx tsx scripts/blender-read-test.ts   (--write-golden: write the Higgsfield golden again, from the code as it is)
// The app reads a Blender take (#25), and a Higgsfield film exactly as before.
//   - A Higgsfield film: builds a small one in the temp folder (a spend table with a seedance row, a bare 0, a refund, a
//     fal row and rows that mention Blender, one naming no service; a take in flight with its record and a spend row
//     "from the Blender previz", and one with only its record; a landed take with its card; a landed sora_2 take whose
//     row is "for the Blender previz"; two scenes' prompts for the go) and compares what the readers make of it, byte
//     for byte, with scripts/fixtures/blender-read/higgsfield-golden.json, written from main's code before the app
//     knew Blender.
//   - A Blender film: #23's fixture (studio/tools/takes/fixtures/blender-sent/film), copied, with the take landed as
//     land.py leaves it (its job file, its video, its -sent.json, its card). Its spend row is Blender (local) at 0
//     credits, its chip "Blender · 480p", its Sent panel's "Rendered with" block, its take in flight on Blender (local),
//     and
//     failed once the run that makes it is gone; the go keeps the seedance warnings and rate off its Blender scene and on a Seedance one.
// No real film is read or written.
import { execFileSync, spawn, spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, readFileSync, writeFileSync } from 'node:fs';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { readScenes } from '../src/server/films/read/scenes';
import { lostRun } from '../src/server/films/read/renderRun';
import { getFilmState, type FilmStateX } from '../src/server/films/state';
import { checkWatches, filmWatches, subscribeFilm } from '../src/server/films/watcher';
import type { FilmRefX } from '../src/server/films/registry';
import { readLanded } from '../src/server/films/read/landed';
import { addCosts, parseCost, readSpend, serviceOf } from '../src/server/films/read/spend';
import { modelChip } from '../src/components/takes/landed';
import { readGo } from '../src/server/films/read/prompts';
import { readSent } from '../src/server/films/read/sent';
import { Warnings } from '../src/server/films/util';
import { flightRows, flightWords } from '../src/components/shell/inFlight';
import { madeOf, madeWords } from '../src/components/edit/takeMade';
import { blenderLines } from '../src/components/go/sentBlender';
import { briefVideo, videoOf } from '../src/lib/video';
import type { FilmTarget } from '../src/server/actions/film';
import type { FilmState } from '../src/server/types';

const GOLDEN = path.resolve('scripts/fixtures/blender-read/higgsfield-golden.json');
const FIXTURE = path.resolve('studio/tools/takes/fixtures/blender-sent');
const root = mkdtempSync(path.join(os.tmpdir(), 'blender-read-test-'));
process.on('exit', () => rmSync(root, { recursive: true, force: true }));
let bad = 0;
const check = (ok: boolean, what: string): void => { if (!ok) bad++; console.log(`${ok ? '✓' : '✗'} ${what}`); };

// every file the same time, so the readers' dates never change between runs
const DAY = new Date('2026-12-20T09:00:00Z');
const NOW = Date.parse('2026-12-21T10:10:00Z');
const write = async (dir: string, rel: string, body: string): Promise<void> => {
  const p = path.join(dir, rel);
  await fs.mkdir(path.dirname(p), { recursive: true });
  await fs.writeFile(p, body);
  await fs.utimes(p, DAY, DAY);
};
const target = (dir: string, slug: string): FilmTarget => ({ slug, repo: root, dir, title: slug, show: (a: string) => path.relative(dir, a) }) as unknown as FilmTarget;

const LANDED_JOB = '11a2b3c4-1111-4aaa-8bbb-000000000001';
const FLIGHT_JOB = '22a2b3c4-2222-4aaa-8bbb-000000000002';
const SORA_JOB = '66a2b3c4-6666-4aaa-8bbb-000000000006';
const RECORD_JOB = '88a2b3c4-8888-4aaa-8bbb-000000000008';
const SPEND = [
  '# Spend', '',
  '| date | stage | service | job | seconds | cost | what for |',
  '|---|---|---|---|---|---|---|',
  `| 2026-12-20 | 7 Takes | Higgsfield seedance_2_5 omni_reference, 480p draft, 9:16, 12 s | ${LANDED_JOB} | 12 s | 36 cr | S1 prompt v1, take 1 |`,
  '| 2026-12-20 | 7 Takes | Higgsfield seedance_2_5, 480p draft | 33a2b3c4-3333-4aaa-8bbb-000000000003 | 12 s | 0 | S1 take 0, blocked |',
  '| 2026-12-20 | 7 Takes | Higgsfield seedance_2_5 (refund) | 33a2b3c4-3333-4aaa-8bbb-000000000003 | 12 s | +36 cr | S1 take 0 refunded |',
  '| 2026-12-20 | 2 Characters | fal.ai · fal-ai/hunyuan3d for the Blender rig | 44a2b3c4-4444-4aaa-8bbb-000000000004 | 1 model | about $0.30 (€0.28) | C01 model |',
  `| 2026-12-21 | 7 Takes | Higgsfield seedance_2_5, 480p draft, from the Blender previz | ${FLIGHT_JOB} | 12 s | 36 cr | S2 prompt v1, take 1 |`,
  `| 2026-12-20 | 7 Takes | Higgsfield sora_2, 480p, for the Blender previz | ${SORA_JOB} | 8 s | 20 cr | S3 take 1 |`,
  '| 2026-12-20 | 6 Previz | nano_banana, stills for the Blender previz | 77a2b3c4-7777-4aaa-8bbb-000000000007 | 2 images | 0 | an older row naming no service |',
  '| 2026-12-20 | 6 Previz | Higgsfield nano_banana, Blender previz stills | 55a2b3c4-5555-4aaa-8bbb-000000000005 | 4 images | 8 cr | the Blender previz boards |',
  '',
].join('\n');
const sentOf = (take: string, job: string, model: string, submitted: string) => JSON.stringify({
  take, kind: 'take', id: take.split('-')[0], take_number: 1, job_id: job, submitted, model,
  settings: { mode: 'omni_reference', aspect_ratio: '9:16', resolution: '480p', duration: 12, draft: true, generate_audio: true, seed: null, count: 1, use_unlim: false },
  prompt: { file: `generations/${take.split('-')[0]}/prompt/${take.split('-')[0]}-prompt-v1.txt`, version: 'v1', text: 'PROMPT', chars: 6, same_as_file: true },
  references: [], differences: [],
});
const MEDIA = (model: string, draft: boolean) => JSON.stringify({ settings: { model, mode: 'omni_reference', resolution: '480p', draft, duration: 12, aspect_ratio: '9:16' }, media: [] });

/** The Higgsfield film: S1 has a landed take with its card, S2 a take in flight (its record and spend row, no video), S3
 *  a landed sora_2 take whose row mentions the Blender previz (no card, no record: its chip is its row's), S4 a take in
 *  flight with only its record (no spend row, no video: its service is its record's model's). */
async function higgsfieldFilm(dir: string): Promise<void> {
  await write(dir, 'spend.md', SPEND);
  await write(dir, 'generations/S1/S1-scene.md', '# S1 · The bakery\n\n**Length:** 12 s\n**Shots:** 3\n**Location:** L01 bakery\n**Characters:** ANNA\n');
  await write(dir, 'generations/S1/prompt/S1-prompt-v1.txt', 'SCENE CONTEXT: 12 seconds. 3 shots.\n');
  await write(dir, 'generations/S1/prompt/S1-check-v1.txt', 'all checks pass\nPASS\n');
  await write(dir, 'generations/S1/prompt/S1-media-v1.json', MEDIA('seedance_2_5', true));
  await write(dir, 'generations/S1/takes/take1/S1-take1.jobid', `${LANDED_JOB}\n`);
  await write(dir, 'generations/S1/takes/take1/S1-take1-480p.mp4', 'x');
  await write(dir, 'generations/S1/takes/take1/S1-take1-sent.json', sentOf('S1-take1', LANDED_JOB, 'seedance_2_5', '2026-12-20T08:00:00Z'));
  await write(dir, 'generations/S2/S2-scene.md', '# S2 · The door\n\n**Length:** 12 s\n**Shots:** 2\n**Location:** L01 bakery\n**Characters:** ANNA\n');
  await write(dir, 'generations/S2/prompt/S2-prompt-v1.txt', 'SCENE CONTEXT: 12 seconds. 2 shots.\n');
  await write(dir, 'generations/S2/prompt/S2-check-v1.txt', 'all checks pass\nPASS\n');
  await write(dir, 'generations/S2/prompt/S2-media-v1.json', MEDIA('kling_2_6', false));
  await write(dir, 'generations/S2/takes/take1/S2-take1.jobid', `${FLIGHT_JOB}\n`);
  await write(dir, 'generations/S2/takes/take1/S2-take1-sent.json', sentOf('S2-take1', FLIGHT_JOB, 'seedance_2_5', '2026-12-21T10:00:00Z'));
  await write(dir, 'generations/S3/takes/take1/S3-take1.jobid', `${SORA_JOB}\n`);
  await write(dir, 'generations/S3/takes/take1/S3-take1-480p.mp4', 'x');
  await write(dir, 'generations/S4/takes/take1/S4-take1.jobid', `${RECORD_JOB}\n`);
  await write(dir, 'generations/S4/takes/take1/S4-take1-sent.json', sentOf('S4-take1', RECORD_JOB, 'seedance_2_5', '2026-12-21T09:50:00Z'));
  await write(dir, 'review/cards.json', JSON.stringify({ sections: [{ heading: 'Takes', cards: [
    { type: 'video', title: 'S1 take 1 (Seedance draft)', sub: 'job 11a2b3c4 · 36 credits · 12.0 s · 480x854 draft', text: ['Good: every line word for word.'], file: 'generations/S1/takes/take1/S1-take1-480p.mp4' },
  ] }] }, null, 2));
}

/** What every reader makes of a film, as one JSON text. */
async function readAll(dir: string, slug: string): Promise<string> {
  const ctx = { dir, warn: new Warnings() };
  const spend = await readSpend(ctx);
  const lines = spend?.lines ?? [];
  const { scenes } = await readScenes(ctx, lines, []);
  const landed = await readLanded(target(dir, slug));
  const go = await readGo(ctx, slug, scenes, lines);
  const flights = flightRows({ scenes }, NOW);
  return JSON.stringify({
    scenes, landed, chips: Object.values(landed).map((l) => modelChip(l.spend)), made: Object.values(landed).map((l) => madeWords(madeOf(undefined, l, new Map())) ?? null), spend, services: lines.map((l) => serviceOf(l.service) ?? null),
    total: addCosts(lines.map((l) => l.cost)), flights, flightWords: flights.map((r) => flightWords(r, NOW).what), go, warnings: ctx.warn.list,
  }, null, 1);
}

const BLENDER_JOB = '3f2a9c1e-5b7d-4e8f-9a0b-1c2d3e4f5a6b';
const TAKE = 'generations/S1/takes/take1';
const SENT = `${TAKE}/S1-take1-sent.json`;
const MEDIA_V = (model: string, draft: boolean) => JSON.stringify({ settings: { model, resolution: '480p', draft, duration: 12, aspect_ratio: '9:16' }, media: [] });

/** #23's Blender film, its take landed as land.py leaves it; a second scene, S2, on Seedance by its own Video line. */
async function blenderFilm(): Promise<void> {
  const dir = path.join(root, 'blender');
  await fs.cp(path.join(FIXTURE, 'film'), dir, { recursive: true });
  const brief = '# Brief\n\n- Video: Blender, style blocky\n- Video for S2: Higgsfield\n';
  await write(dir, 'brief.md', brief);
  await write(dir, `${TAKE}/S1-take1.jobid`, `${BLENDER_JOB}\n`);
  await write(dir, `${TAKE}/S1-take1-480p.mp4`, 'x');
  await write(dir, SENT, await fs.readFile(path.join(FIXTURE, 'expected-S1-take1-sent.json'), 'utf8'));
  await write(dir, 'review/cards.json', JSON.stringify({ sections: [{ heading: 'Takes', cards: [
    { type: 'video', title: 'S1 take 1 (Blender)', sub: 'Blender · 12.0 s · 270x480 · 0 credits', text: ['Checks running; this text gets the findings.'], file: `${TAKE}/S1-take1-480p.mp4` },
  ] }] }, null, 2));
  for (const [id, model, draft] of [['S1', 'blender', false], ['S2', 'kling_2_6', true]] as const) {
    await write(dir, `generations/${id}/prompt/${id}-prompt-v1.txt`, 'SCENE CONTEXT: 12 seconds. 2 shots.\n');
    await write(dir, `generations/${id}/prompt/${id}-check-v1.txt`, 'all checks pass\nPASS\n');
    await write(dir, `generations/${id}/prompt/${id}-media-v1.json`, MEDIA_V(model, draft));
  }
  const video = briefVideo(brief);
  check(videoOf({ video }, 'S1').backend === 'blender' && videoOf({ video }, 'S2').backend === 'higgsfield', 'the brief puts S1 on Blender, S2 on Higgsfield');

  // SC1, SC2: the spend row and the total
  const ctx = { dir, warn: new Warnings() };
  const spend = await readSpend(ctx);
  const lines = spend?.lines ?? [];
  const row = lines.find((l) => l.jobId === BLENDER_JOB);
  check(!!row && serviceOf(row.service) === 'Blender (local)', `its spend row is Blender (local) (${row?.service})`);
  check(JSON.stringify(row?.cost) === '{"credits":0}' && JSON.stringify(spend?.total) === '{"credits":0}', `0 credits, the film's total 0 credits and no dollars (${JSON.stringify(spend?.total)})`);
  const mixed = addCosts([row!.cost, parseCost('12 cr', 'Higgsfield seedance_2_5, 480p draft').cost, parseCost('about $0.30 (€0.28)', 'fal.ai · Tripo v2.5 image-to-3D').cost]);
  check(JSON.stringify(mixed) === '{"credits":12,"usd":[{"service":"fal.ai","amount":0.3}]}', `beside a Higgsfield and a fal row it adds nothing (${JSON.stringify(mixed)})`);

  // SC3: the chip, on the New takes page, the Edit page and the take's cost
  const { scenes } = await readScenes(ctx, lines, []);
  const take = scenes.find((s) => s.id === 'S1')?.takes.find((t) => t.id === 'take1');
  check(take?.path === `${TAKE}/S1-take1-480p.mp4` && take.cost?.credits === 0 && !take.flight, `the take landed, at 0 credits (${JSON.stringify(take?.cost)})`);
  const landed = (await readLanded(target(dir, 'blender-read-blender')))[TAKE];
  check(modelChip(landed?.spend) === 'Blender · 480p' && landed?.spend?.credits === 0, `its chip: "${modelChip(landed?.spend)}", from its spend row, not the card's 270x480`);
  const rec = await readSent(ctx, SENT);
  check(madeWords(madeOf(rec, landed, new Map())) === 'Blender · 480p', `what made it, on the Edit page: "${madeWords(madeOf(rec, landed, new Map()))}"`);

  // SC5: the Sent panel's block
  const b = rec?.blender;
  check(!!b && JSON.stringify(blenderLines(b)) === JSON.stringify(['Style blocky v1', 'Set L01-bakery', 'Lip-sync shapes · 1 cue file', 'ANNA · C01 v2 · auto weights']),
    `the Sent panel: what it was rendered with (${JSON.stringify(b && blenderLines(b))})`);
  check(JSON.stringify(blenderLines({ cast: [{ tag: 'BO', cid: 'C02', version: 3, rig: 'rigid_parts' }, { tag: 'CY', rig: 'external' }, { tag: 'DI', rig: 'puppet' }], set: null, lipsync: { mode: 'shapes', cues: 2 }, final: true }))
    === JSON.stringify(['No set', 'Lip-sync shapes · 2 cue files', 'BO · C02 v3 · rigid parts', 'CY · external rig', 'DI · puppet', '1080p re-render']), 'each rig kind in words (one not known as written), no set, the 1080p re-render');

  // SC6: the go
  const go = await readGo(ctx, 'blender-read-blender', scenes, lines, undefined, undefined, video);
  const [s1, s2] = ['S1', 'S2'].map((id) => go.scenes.find((s) => s.id === id));
  check(!!s1 && !s1.warnings.length && s1.credits === undefined, `the Blender scene: no seedance warnings, no seedance credits (${JSON.stringify(s1?.warnings)})`);
  check(!!s2 && s2.warnings.includes('model kling_2_6, not seedance_2_5'), `the Seedance scene keeps its warning (${JSON.stringify(s2?.warnings)})`);
  check(go.warnings.some((w) => /no paid seedance_2_5 480p row/.test(w)), 'the film\'s rate warning counts the Seedance scene');
  const allBlender = await readGo(ctx, 'blender-read-blender', scenes, lines, undefined, undefined, briefVideo('- Video: Blender, style blocky\n'));
  check(!allBlender.warnings.length && allBlender.scenes.every((s) => !s.warnings.length), `a whole-film Blender go: no seedance warning at all (${JSON.stringify(allBlender.warnings)})`);

  // SC4: in flight, the video not back yet: with its spend row, and with none
  await fs.rm(path.join(dir, `${TAKE}/S1-take1-480p.mp4`));
  const soon = Date.parse('2026-12-21T10:05:00Z');
  for (const [what, paid] of [['its spend row', lines], ['no spend row, its record', []]] as const) {
    const flying = (await readScenes({ dir, warn: new Warnings() }, [...paid], [])).scenes;
    const fl = flying.find((s) => s.id === 'S1')?.takes.find((t) => t.id === 'take1')?.flight;
    const words = flightRows({ scenes: flying }, soon).map((r) => flightWords(r, soon).what);
    check(fl?.on === 'Blender (local)' && fl.model === 'Blender' && words[0] === 'S1 take 1 · Blender · rendering on Blender (local)', `in flight, from ${what}: "${words[0]}"`);
  }
  // its run gone with nobody left to mark it (take.py's own -run.json says whose it is): this test plays the run, then a
  // process of the same number that started at another time, one that is over, another computer's, and restarts since
  const env = { ...process.env, LC_ALL: 'C', TZ: 'UTC' };
  const mine = { started: new Date().toISOString(), host: os.hostname(), platform: process.platform, pid: process.pid, pid_start: execFileSync('/bin/ps', ['-o', 'lstart=', '-p', String(process.pid)], { env, encoding: 'utf8' }).trim() };
  const over = spawnSync('true').pid;
  const before = new Date(Date.now() - os.uptime() * 1000 - 60_000).toISOString();
  const film = { folder: dir } as FilmState['film'];
  const flying = (await readScenes({ dir, warn: new Warnings() }, [...lines], [])).scenes;
  for (const [what, run, gone] of [
    ['its run at work', mine, false],
    ['its number another process\'s now', { ...mine, pid_start: 'Mon Nov 16 10:00:00 2026' }, true],
    ['its run over', { ...mine, pid: over }, true],
    ['its run at work, though the clock jumped since', { ...mine, started: before }, false],
    ['another computer\'s run', { ...mine, pid: over, host: 'elsewhere', platform: 'other' }, false],
    ['another computer\'s run, from before this one started', { ...mine, pid: over, host: 'elsewhere', platform: 'other', started: before }, false],
    ['the Mac restarted since, under another name', { ...mine, host: 'elsewhere', started: before }, true],
    ['another name, no restart since', { ...mine, host: 'elsewhere' }, false],
    ['no process on record, and a restart since', { started: before }, true],
  ] as const) {
    await fs.writeFile(path.join(dir, `${TAKE}/S1-take1-run.json`), JSON.stringify(run));
    const t = (await readScenes({ dir, warn: new Warnings() }, [...lines], [])).scenes.find((s) => s.id === 'S1')?.takes.find((x) => x.id === 'take1');
    check((t?.stopped === 'failed') === gone && !t?.flight === gone && (await lostRun({ film, scenes: flying })) === gone, `${what}: ${t?.stoppedWhy ?? 'in flight'}`);
  }
  // and an open page is told, though no file changes when a run is killed: the watcher's look every minute
  const child = spawn('sleep', ['60']);
  await fs.writeFile(path.join(dir, `${TAKE}/S1-take1-run.json`), JSON.stringify({ ...mine, pid: child.pid, pid_start: execFileSync('/bin/ps', ['-o', 'lstart=', '-p', String(child.pid)], { env, encoding: 'utf8' }).trim() }));
  const ref = { slug: 'watched', folder: dir, repo: root } as FilmRefX;
  const build = async () => ({ updatedAt: new Date().toISOString(), film: ref, scenes: (await readScenes({ dir, warn: new Warnings() }, [...lines], [])).scenes }) as unknown as FilmStateX;
  const deps = { find: async () => ref, build };
  const told: (string | undefined)[] = [];
  const off = await subscribeFilm('watched', (s) => { told.push(s.scenes[0].takes.find((t) => t.id === 'take1')?.stopped); }, { find: deps.find, state: deps });
  await getFilmState('watched', deps);
  await checkWatches();
  const quiet = told.length;
  child.kill('SIGKILL');
  await new Promise((r) => child.once('exit', r));
  await checkWatches();
  await new Promise((r) => setTimeout(r, 900));
  check(!!off && quiet === 0 && told.length === 1 && told[0] === 'failed', `an open page hears of a run that was killed (${JSON.stringify([quiet, told])})`);
  off?.();
  filmWatches.closeAll();
}

async function main(): Promise<void> {
  const hf = path.join(root, 'higgsfield');
  await higgsfieldFilm(hf);
  const now = await readAll(hf, 'blender-read-higgsfield');
  if (process.argv.includes('--write-golden')) {
    await fs.mkdir(path.dirname(GOLDEN), { recursive: true });
    writeFileSync(GOLDEN, `${now}\n`);
    console.log(`wrote ${path.relative(process.cwd(), GOLDEN)}`);
  }
  const golden = readFileSync(GOLDEN, 'utf8');
  check(`${now}\n` === golden, 'a Higgsfield film reads byte for byte as the golden written from main: its scenes, landed takes, spend, total, takes in flight and go');
  if (`${now}\n` !== golden) {
    const a = golden.split('\n');
    const b = now.split('\n');
    const at = a.findIndex((l, i) => l !== b[i]);
    console.log(`  first difference, line ${at + 1}:\n  golden: ${a[at]}\n  now:    ${b[at]}`);
  }

  await blenderFilm();

  console.log(bad ? `\n${bad} failed` : '\nall passed');
  if (bad) process.exit(1);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
