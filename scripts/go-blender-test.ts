// npx tsx scripts/go-blender-test.ts   (--write-golden: write the Higgsfield golden again, from the code as it is)
// "Go for the video?" for Blender scenes (#26), and a Higgsfield film's go exactly as before.
//   - A Higgsfield film: builds a small one in the temp folder (two scenes with prompts, checks and media lists, one
//     list naming a file that is not there; seedance rows and a balance line in spend.md) and compares what the go makes
//     of it (readGo, then goList, totalCredits, creditsBasis and goMessage over that review), and what What's next and
//     the gate list make of every sample film with scenes (takesReady, goScenes), byte for byte with
//     scripts/fixtures/go-blender/higgsfield-golden.json, written from main's code before the go knew Blender. A render
//     quote file in that film changes nothing: a Higgsfield scene never reads it.
//   - A Blender film (- Video: Blender, style blocky), two scenes with their render quotes: each reads "0 cr · about N
//     min to render" and is ready; the footer, title, chip and go message total the minutes at 0 credits. Without its
//     quote a scene is held ("no render quote yet (…)"), and What's next says "S1 has no render quote yet"; a quote
//     that does not read holds it too. Its readiness asks the boards and their yes, never a sheet, element or view.
//   - A mixed film (- Video for S2: Higgsfield): both scenes show, the footer and the message carry both totals, the
//     Higgsfield scene keeps its seedance warnings and its prompt check, the Blender one has neither.
// No real film is read or written.
import { mkdtempSync, rmSync, readFileSync, writeFileSync } from 'node:fs';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { readScenes } from '../src/server/films/read/scenes';
import { readSpend } from '../src/server/films/read/spend';
import { readGo } from '../src/server/films/read/prompts';
import { Warnings } from '../src/server/films/util';
import { creditsBasis, fmtCr, fmtMinutes, goCounts, goLabel, goList, goMessage, goQuote, goSummary, renderWords, totalCredits, totalSeconds } from '../src/components/go/lib';
import { takesReady } from '../src/components/edit/takesReady';
import { goScenes } from '../src/components/lib/derive';
import { mockFilms, mockState } from '../src/fixtures/mock';
import { briefVideo, type FilmVideo } from '../src/lib/video';
import type { FilmState, GoReview, GoScene, SceneRef } from '../src/server/types';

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

const quote = (minutes: unknown, basis = 'S1 previz take 4: 1.8 min a run on the beauty lane (blender-runs.log, 3 runs) × 8 for the blocky style\'s beauty draft') =>
  JSON.stringify({ minutes, resolution: '480p', basis, written: '2026-12-22', note: 'an unknown key is ignored' });

/** A film's scenes and go as the app reads them, with its Video lines. */
async function readFilm(dir: string, video: FilmVideo | undefined) {
  const ctx = { dir, warn: new Warnings() };
  const lines = (await readSpend(ctx))?.lines ?? [];
  const { scenes } = await readScenes(ctx, lines, [], video);
  return { scenes, review: await readGo(ctx, path.basename(dir), scenes, lines, undefined, undefined, video) };
}

/** A sample film whose boards passed and have the user's yes, and whose go can start (sample-day1-boards: S1 to S3), its
 *  scenes on `video` with what the reader made of each scene's render quote, and no prompts but `keep`'s. `bare`: none
 *  of Higgsfield's references made (no video element, no painted view). */
function blenderState(video: FilmVideo, quotes: Record<string, SceneRef['renderQuote']>, { keep = [] as string[], bare = true } = {}): FilmState {
  const s = mockState('sample-day1-boards') as FilmState;
  return {
    ...s, video,
    scenes: s.scenes.map((sc) => ({ ...sc, promptVersions: keep.includes(sc.id) ? sc.promptVersions : [], ...(quotes[sc.id] ? { renderQuote: quotes[sc.id] } : {}) })),
    ...(bare ? {
      characters: s.characters.map((c) => ({ ...c, element: undefined })),
      locations: s.locations.map((l) => ({ ...l, views: [], plates: undefined, master: undefined })),
    } : {}),
  };
}
const S3_QUOTE = { minutes: 5, path: 'blender/S3/S3-render-quote.json' };

async function blenderFilm(): Promise<void> {
  const dir = path.join(root, 'blender');
  const video = briefVideo('- Video: Blender, style blocky\n');
  await write(dir, 'brief.md', '# Brief\n\n- Video: Blender, style blocky\n');
  await write(dir, 'spend.md', '# Spend\n\nHiggsfield balance 812 cr on 2026-12-20.\n');
  for (const [id, secs, minutes] of [['S1', 11.6, 13.2], ['S2', 13, 17]] as const) {
    await write(dir, `generations/${id}/${id}-scene.md`, SCENE(id, `Scene ${id}`, secs, 2));
    await write(dir, `generations/${id}/${id}-shots.json`, SHOTS(secs));
    await write(dir, `blender/${id}/${id}-render-quote.json`, quote(minutes));
  }
  // SC1, SC2: the quote file, read for the Go page and kept in the state
  const { scenes, review } = await readFilm(dir, video);
  const [s1, s2] = review.scenes;
  check(JSON.stringify(scenes.map((sc) => sc.renderQuote)) === JSON.stringify([{ minutes: 13.2, path: 'blender/S1/S1-render-quote.json' }, { minutes: 17, path: 'blender/S2/S2-render-quote.json' }]), 'each Blender scene keeps its render quote in the state');
  check(s1.route === 'blender' && s1.ready && !s1.blockers.length && !s1.warnings.length && s1.credits === 0 && !s1.prompt && s1.duration === 12, `S1 is ready at 0 credits, 12 s, no prompt asked (${JSON.stringify(s1.blockers)})`);
  check(JSON.stringify(s1.render) === JSON.stringify({ minutes: 13.2, basis: 'S1 previz take 4: 1.8 min a run on the beauty lane (blender-runs.log, 3 runs) × 8 for the blocky style\'s beauty draft', resolution: '480p', path: 'blender/S1/S1-render-quote.json' }), 'its quote: the minutes, where they came from, 480p, its file');
  check(review.renderMinutes === 30.2 && !review.rate && !review.warnings.length, `the review: 30.2 render minutes, no seedance rate or warning (${JSON.stringify(review.warnings)})`);

  // SC3, SC4: the words
  check(renderWords(s1) === '0 cr · about 14 min to render' && renderWords(s2) === '0 cr · about 17 min to render', `the cards: "${renderWords(s1)}", "${renderWords(s2)}"`);
  check(creditsBasis(s1, review) === 'S1 previz take 4: 1.8 min a run on the beauty lane (blender-runs.log, 3 runs) × 8 for the blocky style\'s beauty draft. Rendered at 480p; the quote is blender/S1/S1-render-quote.json. A Blender render costs 0 credits.',
    `on hover, where the minutes came from and the file: "${creditsBasis(s1, review)}"`);
  check(creditsBasis({ ...s1, render: { ...s1.render!, basis: 'measured on S1.' } }, review).startsWith('measured on S1. Rendered at'), 'a basis ending in a full stop gets no second one');
  const ready = goList(review, false).filter((s) => s.ready);
  check(goQuote(ready).cr === '0 cr' && goCounts(ready, review.rate) === '2 renders · 25 s · about 31 min to render', `the footer: "${goQuote(ready).cr}", "${goCounts(ready, review.rate)}"`);
  check(`Go for the video · ${goSummary(ready)}` === 'Go for the video · 2 renders · 0 cr · about 31 min', `the title: "Go for the video · ${goSummary(ready)}"`);
  check(goMessage(ready) === 'Go for the video: S1, S2 (Blender renders). Total 0 cr, about 31 min to render.', `the go: "${goMessage(ready)}"`);
  check(goLabel(ready) === 'Go · S1 S2 · 0 cr · about 31 min', `its chip: "${goLabel(ready)}"`);
  check(goMessage([s1]) === 'Go for the video: S1 (Blender render). Total 0 cr, about 14 min to render.', `one scene: "${goMessage([s1])}"`);
  check(goSummary([], true) === '0 renders · 0 cr' && goCounts([], undefined, true) === '0 renders · 0 s', 'nothing ready yet on a Blender film: renders, not generations, and no rate');
  check(JSON.stringify([0.4, 1, 13.2, 31, 60, 65].map(fmtMinutes)) === JSON.stringify(['under 1 min', 'about 1 min', 'about 14 min', 'about 31 min', 'about 1 h', 'about 1 h 5 min']), 'minutes in words: under 1 min, rounded up, hours');

  // a quote with its least minutes too (take.py --quote) is a range, on the card and in the total
  const ranged = (low: number, minutes: number) => ({ ...s1, render: { ...s1.render!, low, minutes } });
  check(renderWords(ranged(4.7, 7.4)) === '0 cr · 5 to 8 min to render' && goQuote([ranged(4.7, 7.4), s2]).time === '22 to 25 min', `a range: "${renderWords(ranged(4.7, 7.4))}"`);
  check(renderWords(ranged(7.1, 7.4)) === '0 cr · about 8 min to render' && renderWords(ranged(50, 70)) === '0 cr · 50 min to 1 h 10 min to render', `one minute, and over an hour: "${renderWords(ranged(50, 70))}"`);
  await write(dir, 'blender/S1/S1-render-quote.json', JSON.stringify({ minutes: 7.4, minutes_low: 4.7, basis: 'x' }));
  const low = (await readFilm(dir, video)).review.scenes[0].render;
  await write(dir, 'blender/S1/S1-render-quote.json', JSON.stringify({ minutes: 7.4, minutes_low: 9, basis: 'x' }));
  const upside = (await readFilm(dir, video)).review.scenes[0].blockers;
  check(low?.low === 4.7 && low.minutes === 7.4 && upside[0] === 'the render quote does not read: minutes_low must be a number above 0 and at most minutes', `read from the file, and refused upside down (${JSON.stringify(upside)})`);

  // SC5: readiness asks the boards and the quotes, never Higgsfield's references
  const quotes: Record<string, SceneRef['renderQuote']> = { ...Object.fromEntries(scenes.map((sc) => [sc.id, sc.renderQuote])), S3: S3_QUOTE };
  const all = (s: FilmState) => s.scenes.map((sc) => sc.id);
  const bs = blenderState(video!, quotes);
  const r = takesReady(bs, all(bs));
  check(r.ready && JSON.stringify(goScenes(bs, [])) === JSON.stringify(all(bs)), `with its quotes and its boards' yes, the go can start (${r.line})`);
  const hfSame = takesReady({ ...bs, video: undefined }, all(bs));
  check(!hfSame.ready && hfSame.missing.some((m) => /video element/.test(m)) && hfSame.missing.some((m) => /prompt/.test(m)), `the same film on Higgsfield waits for prompts and references (${hfSame.line})`);
  const noBoards = takesReady({ ...bs, feed: { ...bs.feed!, approvals: [] } }, all(bs));
  check(!noBoards.ready && noBoards.missing.includes('the boards have no yes from you yet'), `the boards' yes still holds it (${noBoards.line})`);

  // without its quote file: held, on the page and in What's next
  await fs.rm(path.join(dir, 'blender/S1/S1-render-quote.json'));
  const gone = await readFilm(dir, video);
  const g1 = gone.review.scenes[0];
  check(!('renderQuote' in gone.scenes[0]) && !g1.ready && JSON.stringify(g1.blockers) === JSON.stringify(['no render quote yet (blender/S1/S1-render-quote.json)']) && g1.credits === undefined && gone.review.renderMinutes === 17,
    `no quote file: S1 not ready (${JSON.stringify(g1.blockers)}), no credits, 17 minutes left`);
  const held = takesReady(blenderState(video!, { S2: quotes.S2, S3: S3_QUOTE }), all(bs));
  check(!held.ready && held.missing[0] === 'S1 has no render quote yet' && !goScenes(blenderState(video!, { S2: quotes.S2, S3: S3_QUOTE }), []).length, `What's next: "${held.line}"`);
  // a quote that does not read
  await write(dir, 'blender/S1/S1-render-quote.json', quote(0));
  await write(dir, 'blender/S2/S2-render-quote.json', quote(12, ' '));
  const broken = await readFilm(dir, video);
  check(JSON.stringify(broken.review.scenes.map((s) => s.blockers)) === JSON.stringify([['the render quote does not read: minutes must be a number above 0'], ['the render quote does not read: basis must say where the minutes came from']]), `a quote that does not read holds its scene (${JSON.stringify(broken.review.scenes.map((s) => s.blockers))})`);
  const unread = takesReady(blenderState(video!, { ...Object.fromEntries(broken.scenes.map((sc) => [sc.id, sc.renderQuote])), S3: S3_QUOTE }), all(bs));
  check(unread.missing[0] === 'the render quotes of S1 and S2 do not read', `What's next: "${unread.missing[0]}"`);
  await write(dir, 'blender/S1/S1-render-quote.json', '{"minutes": 14,');
  check((await readFilm(dir, video)).review.scenes[0].blockers[0] === 'the render quote does not read: it is not valid JSON', 'a file that is not JSON: "it is not valid JSON"');
}

async function mixedFilm(): Promise<void> {
  const dir = path.join(root, 'mixed');
  const video = briefVideo('- Video: Blender, style blocky\n- Video for S2: Higgsfield\n');
  await write(dir, 'spend.md', SPEND);
  await write(dir, 'cast/C01-anna/C01-sheet-v2.png', 'x');
  await write(dir, 'generations/S1/S1-scene.md', SCENE('S1', 'The bakery', 12, 2));
  await write(dir, 'generations/S1/S1-shots.json', SHOTS(12));
  await write(dir, 'blender/S1/S1-render-quote.json', quote(14));
  await write(dir, 'generations/S2/S2-scene.md', SCENE('S2', 'The door', 15, 2));
  await write(dir, 'generations/S2/S2-shots.json', SHOTS(15));
  await write(dir, 'generations/S2/prompt/S2-prompt-v1.txt', 'SCENE CONTEXT: 15 seconds. 2 shots.\nANNA leaves.\n');
  await write(dir, 'generations/S2/prompt/S2-check-v1.txt', 'S2 v1\nPASS\n');
  await write(dir, 'generations/S2/prompt/S2-media-v1.json', JSON.stringify({ settings: { model: 'kling_2_6', resolution: '480p', draft: true, duration: 15 }, media: [{ file: 'cast/C01-anna/C01-sheet-v2.png', role: 'image', tag: 'ANNA' }] }));
  const { scenes, review } = await readFilm(dir, video);
  const [s1, s2] = review.scenes;
  check(s1.route === 'blender' && s1.ready && !s1.warnings.length && s1.credits === 0 && !s1.prompt, 'S1 on Blender: ready at 0 credits, no seedance warning, no prompt');
  check(!('route' in s2) && !('render' in s2) && s2.ready && s2.credits === 45 && s2.prompt?.version === 'v1' && s2.warnings.includes('model kling_2_6, not seedance_2_5'), `S2 on Higgsfield: its prompt, 45 cr, its seedance warning (${JSON.stringify(s2.warnings)})`);
  check(!('renderQuote' in scenes[1]) && review.renderMinutes === 14 && review.rate?.crPerSec === 3, 'S2 keeps no render quote; the review has the minutes and the seedance rate');
  const ready = goList(review, false).filter((s) => s.ready);
  check(goQuote(ready).cr === '≈ 45 cr' && goCounts(ready, review.rate) === '1 generation · 1 render · 15 s at 3 cr/s · about 14 min to render', `the footer: "${goQuote(ready).cr}", "${goCounts(ready, review.rate)}"`);
  check(goMessage(ready) === 'Go for the video: S2 (prompt v1); S1 (Blender render). Total ≈ 45 cr, about 14 min to render.', `the go: "${goMessage(ready)}"`);
  check(goLabel(ready) === 'Go · S1 S2 · ≈ 45 cr · about 14 min', `its chip: "${goLabel(ready)}"`);
  check(goSummary(ready) === '1 generation · 1 render · ≈ 45 cr · about 14 min', `the title and the button count both: "${goSummary(ready)}"`);
  // its readiness: S2's prompt is checked, S1's quote is asked
  // (S2 on Higgsfield needs its references made: the sample's are)
  const bs = blenderState(video!, { S1: scenes[0].renderQuote, S3: S3_QUOTE }, { keep: ['S2'], bare: false });
  const r = takesReady(bs, ['S1', 'S2', 'S3']);
  check(r.ready && JSON.stringify(goScenes(bs, [])) === '["S1","S2","S3"]', `with S2's prompt checked and S1's and S3's quotes, the go can start (${r.line})`);
  const unchecked = blenderState(video!, { S1: scenes[0].renderQuote, S3: S3_QUOTE }, { bare: false });
  const u = takesReady(unchecked, ['S1', 'S2', 'S3']);
  check(!u.ready && u.missing[0] === 'S2 has no prompt yet' && !goScenes(unchecked, []).length, `S2 with no prompt holds it, S1 and S3 do not: "${u.line}"`);
  const bare = takesReady(blenderState(video!, { S1: scenes[0].renderQuote, S3: S3_QUOTE }, { keep: ['S2'] }), ['S1', 'S2', 'S3']);
  check(!bare.ready && bare.missing.some((m) => /video element/.test(m)), `S2 on Higgsfield still needs its references: "${bare.line}"`);
}

/** The footer, title and chip words of a Higgsfield go, as main wrote them inline on the Go page. */
function higgsfieldWords(): void {
  const main = (xs: GoScene[], r?: GoReview['rate']) => ({
    counts: `${xs.length} ${xs.length === 1 ? 'generation' : 'generations'} · ${totalSeconds(xs)} s${r ? ` at ${r.crPerSec} cr/s` : ''}`,
    summary: `${xs.length} ${xs.length === 1 ? 'generation' : 'generations'} · ≈ ${fmtCr(totalCredits(xs))}`,
    label: `Go · ${xs.map((s) => s.id).join(' ')} · ≈ ${fmtCr(totalCredits(xs))}`,
  });
  const scene = (id: string, duration: number, credits: number) => ({ id, duration, credits, ready: true, takes: 0, blockers: [], warnings: [], shots: [], versions: [], title: id, folder: '' }) as unknown as GoScene;
  const rate = { crPerSec: 3, resolution: '480p', basis: '', rows: 1 };
  for (const xs of [[scene('S1', 25, 75), scene('S2', 20, 60), scene('S3', 16, 36)], [scene('S1', 12, 36)], []]) {
    for (const r of [rate, undefined]) {
      const m = main(xs, r);
      check(goCounts(xs, r) === m.counts && goSummary(xs) === m.summary && goLabel(xs) === m.label, `a Higgsfield go reads as on main: "${goCounts(xs, r)}", "${goSummary(xs)}", "${goLabel(xs)}"`);
    }
  }
  const three = [scene('S1', 25, 75), scene('S2', 20, 60), scene('S3', 16, 36)];
  check(goCounts(three, rate) === '3 generations · 61 s at 3 cr/s' && goSummary(three) === '3 generations · ≈ 171 cr' && goLabel(three) === 'Go · S1 S2 S3 · ≈ 171 cr', 'the three-scene go: "3 generations · 61 s at 3 cr/s", "3 generations · ≈ 171 cr", "Go · S1 S2 S3 · ≈ 171 cr"');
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
  // a render quote file in a Higgsfield film is never read: the go and the state are as they were
  await write(hf, 'blender/S1/S1-render-quote.json', quote(14));
  const again = await readAll(hf);
  const { scenes } = await readScenes({ dir: hf, warn: new Warnings() }, [], []);
  check(`${again}\n` === golden && scenes.every((sc) => !('renderQuote' in sc)), 'a render quote file in a Higgsfield film changes nothing');

  higgsfieldWords();
  await blenderFilm();
  await mixedFilm();

  console.log(bad ? `\n${bad} failed` : '\nall passed');
  if (bad) process.exit(1);
}

main().catch((e: unknown) => {
  console.error(e);
  process.exit(1);
});
