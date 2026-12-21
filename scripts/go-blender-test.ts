// npx tsx scripts/go-blender-test.ts   (--write-golden: write the Higgsfield golden again, from the code as it is)
// "Go for the video?" for Blender scenes (#26), and a Higgsfield film's go exactly as before.
//   - A Higgsfield film: builds a small one in the temp folder (two scenes with prompts, checks and media lists, one
//     list naming a file that is not there; seedance rows and a balance line in spend.md) and compares what the go makes
//     of it (readGo, then goList, totalCredits, creditsBasis and goMessage over that review), and what What's next and
//     the gate list make of every sample film with scenes (takesReady, goScenes), byte for byte with
//     scripts/fixtures/go-blender/higgsfield-golden.json, written from main's code before the go knew Blender.
// No real film is read or written.
import { mkdtempSync, rmSync, readFileSync, writeFileSync } from 'node:fs';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { readScenes } from '../src/server/films/read/scenes';
import { readSpend } from '../src/server/films/read/spend';
import { readGo } from '../src/server/films/read/prompts';
import { Warnings } from '../src/server/films/util';
import { creditsBasis, goList, goMessage, totalCredits } from '../src/components/go/lib';
import { takesReady } from '../src/components/edit/takesReady';
import { goScenes } from '../src/components/lib/derive';
import { mockFilms, mockState } from '../src/fixtures/mock';
import type { FilmState } from '../src/server/types';

const GOLDEN = path.resolve('scripts/fixtures/go-blender/higgsfield-golden.json');
const root = mkdtempSync(path.join(os.tmpdir(), 'go-blender-test-'));
process.on('exit', () => rmSync(root, { recursive: true, force: true }));
let bad = 0;
const check = (ok: boolean, what: string): void => { if (!ok) bad++; console.log(`${ok ? '✓' : '✗'} ${what}`); };

// every file the same time, so the readers' dates never change between runs
const DAY = new Date('2026-12-20T09:00:00Z');
const write = async (dir: string, rel: string, body: string): Promise<void> => {
  const p = path.join(dir, rel);
  await fs.mkdir(path.dirname(p), { recursive: true });
  await fs.writeFile(p, body);
  await fs.utimes(p, DAY, DAY);
};

const SPEND = [
  '# Spend', '',
  'Higgsfield balance 812 cr on 2026-12-20.', '',
  '| date | stage | service | job | seconds | cost | what for |',
  '|---|---|---|---|---|---|---|',
  '| 2026-12-18 | 7 Takes | Higgsfield seedance_2_5 omni_reference, 480p draft, 9:16 | 11a2b3c4-1111-4aaa-8bbb-000000000001 | 12 s | 36 cr | S1 prompt v1, take 1 |',
  '| 2026-12-19 | 7 Takes | Higgsfield seedance_2_5, 480p draft | 22a2b3c4-2222-4aaa-8bbb-000000000002 | 15 s | 45 cr | S9 prompt v3, take 2 |',
  '',
].join('\n');
const SCENE = (id: string, title: string, secs: number, shots: number) => `# ${id} · ${title}\n\n**Length:** ${secs} s\n**Shots:** ${shots}\n**Location:** L01 bakery\n**Characters:** ANNA\n\n### SHOT 1: WIDE (CAM FACING: NORTH)\n### SHOT 2: CLOSE\n`;
const SHOTS = (secs: number) => JSON.stringify({ duration: secs, shots: [{ id: 1, t0: 0, t1: secs / 2 }, { id: 2, t0: secs / 2, t1: secs }] });
const MEDIA = (secs: number, files: string[]) => JSON.stringify({
  settings: { model: 'seedance_2_5', mode: 'omni_reference', resolution: '480p', draft: true, duration: secs, aspect_ratio: '9:16', generate_audio: true },
  previz_take: 'previz/S1/S1-previz-take-4.json',
  media: files.map((file) => ({ file, role: /\.wav$/.test(file) ? 'audio' : 'image', tag: file.split('/').pop()!.replace(/\.\w+$/, '').toUpperCase() })),
});

/** The Higgsfield film: S1 at prompt v2 (a diff to v1), its check PASS, every reference there; S2 at prompt v1, its
 *  check PASS, one reference missing, and a take already. */
async function higgsfieldFilm(dir: string): Promise<void> {
  await write(dir, 'spend.md', SPEND);
  await write(dir, 'cast/C01-anna/C01-sheet-v2.png', 'x');
  await write(dir, 'voices/C01-line1.wav', 'x');
  await write(dir, 'generations/S1/S1-scene.md', SCENE('S1', 'The bakery', 12, 2));
  await write(dir, 'generations/S1/S1-shots.json', SHOTS(11.6));
  await write(dir, 'generations/S1/prompt/S1-prompt-v1.txt', 'SCENE CONTEXT: 12 seconds. 2 shots.\nANNA opens the door.\n');
  await write(dir, 'generations/S1/prompt/S1-prompt-v2.txt', 'SCENE CONTEXT: 12 seconds. 2 shots.\nANNA opens the door slowly.\n');
  await write(dir, 'generations/S1/prompt/S1-check-v2.txt', 'S1 v2: 2 shots, 2 references\nPASS\n');
  await write(dir, 'generations/S1/prompt/S1-media-v2.json', MEDIA(12, ['cast/C01-anna/C01-sheet-v2.png', 'voices/C01-line1.wav']));
  await write(dir, 'generations/S2/S2-scene.md', SCENE('S2', 'The door', 15, 2));
  await write(dir, 'generations/S2/S2-shots.json', SHOTS(15));
  await write(dir, 'generations/S2/prompt/S2-prompt-v1.txt', 'SCENE CONTEXT: 15 seconds. 2 shots.\nANNA leaves.\n');
  await write(dir, 'generations/S2/prompt/S2-check-v1.txt', 'S2 v1\nPASS\n');
  await write(dir, 'generations/S2/prompt/S2-media-v1.json', MEDIA(15, ['cast/C01-anna/C01-sheet-v2.png', 'locations/L01-bakery/L01-bakery-front-v1.png']));
  await write(dir, 'generations/S2/takes/take1/S2-take1-480p.mp4', 'x');
}

/** What the go and the readiness tests make of a Higgsfield film and of every sample film, as one JSON text. */
async function readAll(dir: string): Promise<string> {
  const ctx = { dir, warn: new Warnings() };
  const lines = (await readSpend(ctx))?.lines ?? [];
  const { scenes } = await readScenes(ctx, lines, []);
  const review = await readGo(ctx, 'go-blender-higgsfield', scenes, lines);
  const ready = goList(review, true).filter((s) => s.ready);
  const samples: Record<string, unknown> = {};
  for (const f of mockFilms()) {
    const s = mockState(f.slug) as FilmState | undefined;
    if (!s?.scenes.length) continue;
    const fresh = s.scenes.filter((sc) => !sc.takes.some((t) => t.kind === 'take')).map((sc) => sc.id);
    samples[f.slug] = { goScenes: goScenes(s, []), first: takesReady(s, fresh), all: takesReady(s, s.scenes.map((sc) => sc.id)) };
  }
  return JSON.stringify({
    review, warnings: ctx.warn.list,
    list: goList(review, false).map((s) => s.id), listAll: goList(review, true).map((s) => s.id),
    total: totalCredits(ready), basis: review.scenes.map((s) => creditsBasis(s, review)), message: goMessage(ready),
    samples,
  }, null, 1);
}

async function main(): Promise<void> {
  const hf = path.join(root, 'higgsfield');
  await higgsfieldFilm(hf);
  const now = await readAll(hf);
  if (process.argv.includes('--write-golden')) {
    await fs.mkdir(path.dirname(GOLDEN), { recursive: true });
    writeFileSync(GOLDEN, `${now}\n`);
    console.log(`wrote ${path.relative(process.cwd(), GOLDEN)}`);
  }
  const golden = readFileSync(GOLDEN, 'utf8');
  check(`${now}\n` === golden, 'a Higgsfield film\'s go, and every sample film\'s readiness, read byte for byte as the golden written from main');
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
