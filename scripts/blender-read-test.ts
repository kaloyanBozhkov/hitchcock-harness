// npx tsx scripts/blender-read-test.ts   (--write-golden: write the Higgsfield golden again, from the code as it is)
// A Higgsfield film reads exactly as before (#25): builds a small Higgsfield film in the temp folder (a spend table with a
// seedance row, a bare 0, a refund, a fal row and rows that mention Blender; a take in flight with its record and no
// spend row; a landed take with its card; two scenes' prompts for the go) and compares what the readers make of it,
// byte for byte, with scripts/fixtures/blender-read/higgsfield-golden.json, written from main's code before the app
// knew Blender. No real film is read or written.
import { mkdtempSync, rmSync, readFileSync, writeFileSync } from 'node:fs';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { readScenes } from '../src/server/films/read/scenes';
import { readLanded } from '../src/server/films/read/landed';
import { addCosts, readSpend, serviceOf } from '../src/server/films/read/spend';
import { modelChip } from '../src/components/takes/landed';
import { readGo } from '../src/server/films/read/prompts';
import { Warnings } from '../src/server/films/util';
import { flightRows, flightWords } from '../src/components/shell/inFlight';
import type { FilmTarget } from '../src/server/actions/film';

const GOLDEN = path.resolve('scripts/fixtures/blender-read/higgsfield-golden.json');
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
const SPEND = [
  '# Spend', '',
  '| date | stage | service | job | seconds | cost | what for |',
  '|---|---|---|---|---|---|---|',
  `| 2026-12-20 | 7 Takes | Higgsfield seedance_2_5 omni_reference, 480p draft, 9:16, 12 s | ${LANDED_JOB} | 12 s | 36 cr | S1 prompt v1, take 1 |`,
  '| 2026-12-20 | 7 Takes | Higgsfield seedance_2_5, 480p draft | 33a2b3c4-3333-4aaa-8bbb-000000000003 | 12 s | 0 | S1 take 0, blocked |',
  '| 2026-12-20 | 7 Takes | Higgsfield seedance_2_5 (refund) | 33a2b3c4-3333-4aaa-8bbb-000000000003 | 12 s | +36 cr | S1 take 0 refunded |',
  '| 2026-12-20 | 2 Characters | fal.ai · fal-ai/hunyuan3d for the Blender rig | 44a2b3c4-4444-4aaa-8bbb-000000000004 | 1 model | about $0.30 (€0.28) | C01 model |',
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

/** The Higgsfield film: S1 has a landed take with its card, S2 a take in flight (its record, no spend row, no video). */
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
    scenes, landed, chips: Object.values(landed).map((l) => modelChip(l.spend)), spend, services: lines.map((l) => serviceOf(l.service) ?? null),
    total: addCosts(lines.map((l) => l.cost)), flights, flightWords: flights.map((r) => flightWords(r, NOW).what), go, warnings: ctx.warn.list,
  }, null, 1);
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

  console.log(bad ? `\n${bad} failed` : '\nall passed');
  if (bad) process.exit(1);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
