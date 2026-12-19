// MOCK=boards: the takes of the sample film cut into their shots, so the Edit page's takes grid can be used and
// tested without a real film. `GET /api/films/<film>/shots` answers this in sample-data mode.
//
// Everything is derived from the hand-written cut (boards/cut-the-lighthouse.json), deterministically:
//   - every take file the cut's picture track uses is one take of its clips' scene (`takeRef.scene`). Its cut
//     points are where its clips start and end, so each clip is exactly one shot and the rings fall where the
//     cut is. A gap of under 1.5 s between two clips (a trimmed head or tail) is folded into a shot instead of
//     being a shot of its own, and a point that falls inside another clip of the same file (footage used twice)
//     is not a cut. Its length is the larger of the cut's `sourceSeconds` and the end of its last clip.
//   - per scene, two made-up takes ("sample take A" and "B") with the shots of the scene's main take (the file
//     with the most clips there), each shot a little longer or shorter. Their files do not exist: the pictures
//     simply do not load.
//   - S2 also has a take whose file could not be read (state 'failed'), and a pick-up: one take of one 13.5 s
//     shot that redoes the scene's shot 2, in its own generation folder whose shots file (`PICKUP_FILE`) lists one shot
//     with id "2"; read as the server reads a real one (readShotTags, shotTagsFor), it carries `ids: [2]`.
//   - S3 has three variations: one of "sample take A" landed, a second of it being made (no video yet), and
//     one of "sample take B" that could not be made. The landed one changed only shot 2 (its variation.json's `shots`,
//    ): the Takes view draws only that shot in its row, under Shot 2, and leaves shot 1 out. `landSample` lands the one being made, in this server's memory
//     only (the browser tests ask for it through POST …/shots in sample mode); nothing is written to disk.
// Later test work reuses this: keep it pure and free of randomness.
import type { TakeShots } from '@/server/edit/shots';
import { readShotTags, shotTagsFor } from '@/components/edit/shotCols';
import cutFilm from './boards/cut-the-lighthouse.json';
import { trimSampleShots } from './trim';
import { gapsSampleShots } from './framegaps';
import { INBOX_SAMPLE, inboxLanded } from './takesinbox-takes';
import { parseSent } from '@/server/films/read/sent';
import { madeOf as madeBy } from '@/components/edit/takeMade';

interface FixtureClip { id: string; src: string; in: number; out: number; at: number; takeRef?: { scene: string; take: string } }
interface FixtureCut { current: { tracks: { id: string; kind: string; clips: FixtureClip[] }[] }; sourceSeconds?: Record<string, number> }

/** The sample pick-up's `generations/FIX-cork-S2/FIX-cork-S2-shots.json`, the shape of a real film's. */
export const PICKUP_FILE = { duration: 13.5, shots: [{ id: '2', t0: 0, t1: 13.5, in_frame: ['MAREN', 'TOBIAS'] }] };

// the sample pick-up and the landed variations landed after the sample's other takes (which say no day), after the day
// the sample list of takes looked at begins (server/edit/seenTakes.ts): they are new takes, "new" in the Takes view
const LATE = Date.UTC(2026, 10, 12, 12);

const FOLD = 1.5;                       // seconds: a gap shorter than this between two clips is a trim, not a shot
const r3 = (s: number) => Math.round(s * 1000) / 1000;

function derive(film: string, cut: FixtureCut): TakeShots[] {
  const v = cut.current.tracks.find((t) => t.id === 'V1') ?? cut.current.tracks.find((t) => t.kind === 'video');
  const clips = (v?.clips ?? []).filter((c) => c.takeRef);
  const files = new Map<string, { scene: string; take: string; spans: [number, number][] }>();
  for (const c of clips) {
    const f = files.get(c.src) ?? { scene: c.takeRef!.scene, take: c.takeRef!.take, spans: [] };
    f.spans.push([c.in, c.out]);
    files.set(c.src, f);
  }
  const out: TakeShots[] = [];
  const main = new Map<string, { src: string; n: number }>();
  for (const [src, f] of files) {
    const spans = [...f.spans].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const seconds = r3(Math.max(cut.sourceSeconds?.[src] ?? 0, ...spans.map((s) => s[1])));
    const inside = (t: number) => spans.some(([a, b]) => t > a + 0.1 && t < b - 0.1);
    const points = new Set<number>();
    for (let i = 0; i < spans.length; i++) {
      const [a, b] = spans[i];
      if (i > 0 || a >= FOLD) points.add(a);
      const next = spans.slice(i + 1).find((s) => s[0] >= b - 0.01)?.[0] ?? seconds;
      if (next - b >= FOLD) points.add(b);
    }
    const cuts = [...points].filter((t) => t > 0.2 && t < seconds - 0.2 && !inside(t)).map(r3).sort((a, b) => a - b);
    out.push({ src, scene: f.scene, name: f.take, seconds, cuts, state: 'ready' });
    const best = main.get(f.scene);
    if (!best || spans.length > best.n) main.set(f.scene, { src, n: spans.length });
  }
  // two made-up takes per scene, shaped like the scene's main take, each shot a few percent longer or shorter
  for (const [scene, m] of main) {
    const base = out.find((t) => t.src === m.src)!;
    const bounds = [0, ...(base.cuts ?? []), base.seconds ?? 0];
    ['A', 'B'].forEach((k, j) => {
      let at = 0;
      const cuts: number[] = [];
      for (let i = 0; i < bounds.length - 1; i++) {
        at += (bounds[i + 1] - bounds[i]) * (1 + 0.06 * (((i + j) % 3) - 1));
        cuts.push(r3(at));
      }
      const seconds = cuts.pop()!;
      out.push({ src: `assets/films/${film}/blocks/${scene}/takes/${scene}-sample-take${k}-480p.mp4`, scene, name: `sample take ${k}`, seconds, cuts, state: 'ready' });
    });
    if (scene === 'S1' && film === PICKUP_ROWS_FILM) out.push(...pickupRows(film, base));
    if (scene === 'S2') {
      out.push({ src: `assets/films/${film}/blocks/${scene}/takes/${scene}-sample-takeC-480p.mp4`, scene, name: 'sample take C', state: 'failed' });
      const tg = shotTagsFor([readShotTags(PICKUP_FILE)], []);
      out.push({ src: `assets/films/${film}/generations/FIX-cork-S2/takes/take1/FIX-cork-S2-take1-480p.mp4`, scene, name: 'FIX-cork-S2 · take 1', seconds: 13.5, cuts: [], ...(tg ?? {}), state: 'ready', made: LATE });
    }
  }
  out.sort((a, b) => a.scene.localeCompare(b.scene, undefined, { numeric: true }) || a.name.localeCompare(b.name, undefined, { numeric: true }));
  return out;
}

// The pick-ups as rows of their scene: the-lighthouse's S1 has a one-shot pick-up of its shot 2 with two
// takes (FIX-rock-S1), a pick-up of its shots 3 and 4 (FIX-hall-S1: take 1 cut into those two shots; take 2 cut into
// three, which its shot list does not say, so its shots are "other shots"), and a copy of FIX-rock-S1 take 1 kept by
// hand as a variation of the scene's take (its variation.json's copyOf), which the Takes view leaves out. They landed
// before the sample's list of takes looked at began, so none is "new" (the copy says later: left out, it is not new
// either). Their shot lists are in shotlist.ts (PICKUP_ROWS_GENS).
export const PICKUP_ROWS_FILM = 'the-lighthouse';
export const pickupRowsSrc = (film: string, g: string, k: number) => `assets/films/${film}/generations/${g}/takes/take${k}/${g}-take${k}-480p.mp4`;
function pickupRows(film: string, base: TakeShots): TakeShots[] {
  const copy = `assets/films/${film}/blocks/S1/takes/S1-grey-take1-variation1/S1-grey-take1-variation1-480p.mp4`;
  return [
    { src: pickupRowsSrc(film, 'FIX-rock-S1', 1), scene: 'S1', name: 'FIX-rock-S1 · take 1', seconds: 4.5, cuts: [], state: 'ready' },
    { src: pickupRowsSrc(film, 'FIX-rock-S1', 2), scene: 'S1', name: 'FIX-rock-S1 · take 2', seconds: 5.2, cuts: [], state: 'ready' },
    { src: pickupRowsSrc(film, 'FIX-hall-S1', 1), scene: 'S1', name: 'FIX-hall-S1 · take 1', seconds: 8, cuts: [3.5], state: 'ready' },
    { src: pickupRowsSrc(film, 'FIX-hall-S1', 2), scene: 'S1', name: 'FIX-hall-S1 · take 2', seconds: 9, cuts: [2.5, 5.5], state: 'ready' },
    { src: copy, scene: 'S1', name: 'grey-take1 variation 1', seconds: 4.5, cuts: [], state: 'ready', made: LATE,
      variation: { from: base.src, note: 'A copy of FIX-rock-S1 take 1, to switch it in', startedAt: '2026-11-25T18:10:00Z', copyOf: pickupRowsSrc(film, 'FIX-rock-S1', 1) } },
  ];
}

/** The sample variations of S3 (see the head of this file). `landed`: the second one has its video too. */
function variations(film: string, takes: TakeShots[], landed: boolean): TakeShots[] {
  const a = takes.find((t) => t.scene === 'S3' && t.name === 'sample take A');
  const b = takes.find((t) => t.scene === 'S3' && t.name === 'sample take B');
  if (!a || !b) return [];
  const dir = `assets/films/${film}/blocks/S3/takes`;
  // shaped like their source, each shot a little longer or shorter again
  const like = (t: TakeShots, k: number) => {
    const bounds = [0, ...(t.cuts ?? []), t.seconds ?? 0];
    let at = 0;
    const cuts: number[] = [];
    for (let i = 0; i < bounds.length - 1; i++) { at += (bounds[i + 1] - bounds[i]) * (1 + 0.05 * (((i + k) % 3) - 1)); cuts.push(r3(at)); }
    const seconds = cuts.pop()!;
    return { seconds, cuts };
  };
  const one = { src: `${dir}/S3-sample-takeA-variation1/S3-sample-takeA-variation1-480p.mp4`, scene: 'S3', name: 'sample take A variation 1', ...like(a, 1), state: 'ready' as const, made: LATE,
    variation: { from: a.src, note: 'Maren looks up at the end. Keep the rest as it is.', startedAt: '2026-11-14T09:40:00', shots: ['2'] } };
  const twoV = { from: a.src, note: 'Slower, and hold on her face a moment longer.', startedAt: '2026-11-14T10:58:00' };
  const two: TakeShots = landed
    ? { src: `${dir}/S3-sample-takeA-variation2/S3-sample-takeA-variation2-480p.mp4`, scene: 'S3', name: 'sample take A variation 2', ...like(a, 2), state: 'ready', made: LATE + 3600000, variation: twoV }
    : { src: `${dir}/S3-sample-takeA-variation2`, scene: 'S3', name: 'sample take A variation 2', state: 'making', variation: twoV };
  const three: TakeShots = { src: `${dir}/S3-sample-takeB-variation1`, scene: 'S3', name: 'sample take B variation 1', state: 'making',
    variation: { from: b.src, note: 'Make the light warmer.', startedAt: '2026-11-14T10:20:00', failed: 'Seedance refused the picture of the lamp twice.' } };
  return [one, two, three];
}

// sample-sound-picks (soundpick.ts) has the-lighthouse's picture, and its takes say when they landed: all on one day,
// S1's "sample take A" ten days later, so its shots show as new takes on the cut
// sample-left-landed (left.ts) the same, its files in its own folder as the left samples' cut has them, and
// "sample take A" of S1, S2 and S3 landed later: three new takes to check
const LANDED_SAMPLE = 'sample-left-landed';
export const NEWER_SAMPLE = 'sample-newer-take';
export const FILM_NUMBERS_SAMPLE = 'sample-film-numbers';
export const TWO_SCENES_SAMPLE = 'sample-two-scenes';
export const PLACE_SAMPLE = 'sample-place-engine';
const ownCut = (slug: string): FixtureCut => JSON.parse(JSON.stringify(cutFilm).split('assets/films/the-lighthouse/').join(`assets/films/${slug}/`)) as FixtureCut;
const CUTS: Record<string, FixtureCut> = { 'the-lighthouse': cutFilm as unknown as FixtureCut, 'sample-sound-picks': cutFilm as unknown as FixtureCut, [LANDED_SAMPLE]: ownCut(LANDED_SAMPLE),
  // the 16:9 samples (masters.ts): the same takes, their pictures the 1920x1080 test clip
  'sample-wide': ownCut('sample-wide'), 'sample-wide-portrait': ownCut('sample-wide-portrait'),
  // the New takes page's sample (fixtures/takesinbox.ts)
  [INBOX_SAMPLE]: ownCut(INBOX_SAMPLE),
  // a later take of a scene not in the film (newerSample below)
  [NEWER_SAMPLE]: ownCut(NEWER_SAMPLE),
  // the shot numbers the Edit page shows by the take in the film (filmNumbersSample below)
  [FILM_NUMBERS_SAMPLE]: ownCut(FILM_NUMBERS_SAMPLE),
  // a pick-up over two scenes (twoScenesSample below)
  [TWO_SCENES_SAMPLE]: ownCut(TWO_SCENES_SAMPLE),
  // takes filed by the placing engine (placeSample below)
  [PLACE_SAMPLE]: ownCut(PLACE_SAMPLE) };
const LANDED = Date.UTC(2026, 10, 10, 12);
const LATER: Record<string, (t: TakeShots) => boolean> = {
  'sample-sound-picks': (t) => t.scene === 'S1' && t.name === 'sample take A',
  [LANDED_SAMPLE]: (t) => ['S1', 'S2', 'S3'].includes(t.scene) && t.name === 'sample take A',
};
// sample-takes-inbox: five takes came back on one morning, each at its own time (fixtures/takesinbox.ts)
const LATER_AT: Record<string, (t: TakeShots) => number | undefined> = { [INBOX_SAMPLE]: inboxLanded };
// sample-takes-inbox: its S4 retake was cut into one shot fewer than its prompt planned (shotCount.ts), so
// the amber mark can be seen in the Takes view and on New takes
const countOf = (film: string, t: TakeShots): Pick<TakeShots, 'count'> =>
  film === INBOX_SAMPLE && t.scene === 'S4' && t.name === 'sample take A' && t.cuts
    ? { count: { found: t.cuts.length + 1, planned: t.cuts.length + 2, from: 'the prompt it was sent with' } } : {};
const madeOf = (film: string, t: TakeShots): TakeShots => {
  if (t.state === 'making') return t;
  const at = LATER_AT[film];
  if (at) return { ...t, made: LANDED + (at(t) ?? 0), ...countOf(film, t) };
  return !LATER[film] ? t : { ...t, made: LANDED + (LATER[film](t) ? 10 * 86400000 : 0) };
};
// What made the sample's takes, as their records of what was sent say (record_sent.py's -sent.json), read through the
// reader the server uses. S1's grey take 1 a Seedance draft; the FIX-bottle pick-up named -480p but sent to Happy Wan at
// 1080p; the FIX-rock-S1 pick-up's take 1 a Seedance draft (its hand copy under S1 says the same). Every other sample take has no record: "Model not recorded".
const SENT: Record<string, { model: string; settings: Record<string, unknown> }> = {
  'blocks/S1/takes/S1-grey-take1-480p.mp4': { model: 'seedance_2_5', settings: { mode: 'omni_reference', resolution: '480p', draft: true, aspect_ratio: '9:16', duration: 15 } },
  'blocks/FIX-bottle/takes/FIX-bottle-seedance-take2-480p.mp4': { model: 'happy_wan', settings: { resolution: '1080p', aspect_ratio: '9:16', duration: 5 } },
  'generations/FIX-rock-S1/takes/take1/FIX-rock-S1-take1-480p.mp4': { model: 'seedance_2_5', settings: { resolution: '480p', draft: true, duration: 5 } },
};
const sentMade = (film: string, t: TakeShots): TakeShots => {
  const rel = film === PICKUP_ROWS_FILM ? t.src.replace(`assets/films/${film}/`, '') : undefined;
  const r = rel ? SENT[rel] ?? (t.variation?.copyOf ? SENT[t.variation.copyOf.replace(`assets/films/${film}/`, '')] : undefined) : undefined;
  if (!r) return t;
  const m = madeBy(parseSent({ ...r, prompt: { text: 'PROMPT', version: 'v1' } }, `${rel}-sent.json`), undefined, new Map());
  return m ? { ...t, madeBy: { ...(m.model ? { model: m.model } : {}), ...(m.size ? { size: m.size } : {}), ...(m.draft ? { draft: true } : {}), from: m.from } } : t;
};
// sample-newer-take (components/edit/newerTake.ts): the cut's takes, and four that landed later and are not in the
// film: S2's grey take 2, its shots lined up with take 1's (each a little longer); S3's take 5, a long take of two shots
// where take 4 has more; S1's grey take 2, one shot like take 1's; and a pick-up of S3 (FIX-late-S3), which is no redo
// of the scene. They landed before the sample's list of takes looked at begins, so none is "new".
const NEWER_DAY = Date.UTC(2026, 11, 9, 12);
function newerSample(film: string, base: TakeShots[]): TakeShots[] {
  const F = `assets/films/${film}`;
  const s2 = base.find((t) => t.src === `${F}/blocks/S2/takes/S2-grey-take1-480p.mp4`);
  const out: TakeShots[] = [];
  if (s2?.cuts && s2.seconds) out.push({ src: `${F}/blocks/S2/takes/S2-grey-take2-480p.mp4`, scene: 'S2', name: 'grey-take2', cuts: s2.cuts.map((c) => r3(c * 1.04)), seconds: r3(s2.seconds * 1.04), state: 'ready', made: NEWER_DAY });
  out.push({ src: `${F}/blocks/S3/takes/S3-take5-480p.mp4`, scene: 'S3', name: 'take5', cuts: [9.5], seconds: 21, state: 'ready', made: NEWER_DAY + 3600000 });
  const s8 = base.find((t) => t.src === `${F}/blocks/S1/takes/S1-grey-take1-480p.mp4`);
  if (s8?.seconds) out.push({ src: `${F}/blocks/S1/takes/S1-grey-take2-480p.mp4`, scene: 'S1', name: 'grey-take2', cuts: s8.cuts ?? [], seconds: s8.seconds, state: 'ready', made: NEWER_DAY + 7200000 });
  out.push({ src: `${F}/generations/FIX-late-S3/takes/take1/FIX-late-S3-take1-480p.mp4`, scene: 'S3', name: 'FIX-late-S3 · take 1', cuts: [], seconds: 4, state: 'ready', made: NEWER_DAY + 10800000 });
  // S1's long take, cut differently from grey take 1 (four shots), with Alma's under.json: its shots 2 and 3
  // under Shot 2, shot 4 matching no shot of the film's take, shot 5 under Shot 4, Shot 3 left empty. Of another series
  // and with no landing time, so it is never the scene's "newer take"
  out.push({ src: `${F}/generations/S1-long/takes/take1/S1-long-take1-480p.mp4`, scene: 'S1', name: 'S1-long · take 1', cuts: [6, 10, 13, 15], seconds: 20, state: 'ready', under: ['1', '2', '2', null, '4'] });
  // S2's redo, cut differently from grey take 1 (five shots of other lengths, numbered 4 to 8 by its own
  // shots file) with an under.json naming grey take 1's five shots one to one: tried shot by shot, its shot 4 in Shot
  // 1's place and so on. No landing time, so never the scene's "newer take"
  out.push({ src: `${F}/generations/S2-redo/takes/take1/S2-redo-take1-480p.mp4`, scene: 'S2', name: 'S2-redo · take 1', cuts: [3, 8, 12, 14], seconds: 18, ids: [4, 5, 6, 7, 8], state: 'ready', under: ['1', '2', '3', '4', '5'] });
  // S2's pick-up from Shot 3 on, three shots with an under.json naming grey take 1's Shots 3, 4 and 5 and
  // nothing for Shots 1 and 2: tried shot by shot, Shots 1 and 2 left empty in its row. No landing time, so never the
  // scene's "newer take"
  out.push({ src: `${F}/generations/S2-from3/takes/take1/S2-from3-take1-480p.mp4`, scene: 'S2', name: 'S2-from3 · take 1', cuts: [2, 5], seconds: 9, state: 'ready', under: ['3', '4', '5'] });
  return out;
}
// sample-film-numbers (components/edit/filmNumbers.ts): S2's grey take 1, the film's take of S2 (five shots),
// carries an under.json [3,4,5,6,7] over a planned take of seven shots (made from a previz take, no list), so it is that
// plan's shots 3–7 and the Edit page shows them as 1–5; a pick-up (FIX-win-S2, one 6 s shot, its shots file "7") plays
// in the film in the place of grey take 1's fifth shot (fixtures/left.ts): under the plan's 7, shown "Shot 5".
function filmNumbersSample(film: string, base: TakeShots[]): TakeShots[] {
  const F = `assets/films/${film}`;
  const g1 = `${F}/blocks/S2/takes/S2-grey-take1-480p.mp4`;
  return [
    ...base.map((t) => (t.src === g1 ? { ...t, under: ['3', '4', '5', '6', '7'] } : t)),
    { src: `${F}/blocks/S2/takes/S2-plan-take1-480p.mp4`, scene: 'S2', name: 'plan-take1', cuts: [2, 4, 6, 8, 10, 12], seconds: 14, state: 'ready', plan: 'previz/S2/S2-previz-take-7.json' },
    { src: `${F}/generations/FIX-win-S2/takes/take1/FIX-win-S2-take1-480p.mp4`, scene: 'S2', name: 'FIX-win-S2 · take 1', cuts: [], seconds: 6, state: 'ready' },
  ];
}
// sample-two-scenes: FIX-S12-flow, one take of four shots over two scenes (its stands record in shotlist.ts:
// S1's places 3 and 4, S2's 1 and 2), in the film (fixtures/left.ts). Its scene is the record's (S2), as the server reads
// it; it landed after the sample's list of takes looked at began, so it is new though it is in the film.
function twoScenesSample(film: string, base: TakeShots[]): TakeShots[] {
  return [...base, { src: `assets/films/${film}/generations/FIX-S12-flow/takes/take1/FIX-S12-flow-take1-480p.mp4`, scene: 'S2', name: 'FIX S12 flow · take 1', cuts: [2, 4, 9], seconds: 10, state: 'ready', made: Date.UTC(2026, 10, 15, 12) }];
}
// sample-place-engine: S1's take 3 (four pieces, not in the film) comes with the placing
// engine's record, as GET …/shots sends it from harness/place.json: piece 1 under S1 shot 1; piece 2 one continuous shot
// over S1 shots 2 and 3, a moment mark at 8.5 s; piece 3 under S2 shot 1 (another scene); piece 4 not sure
function placeSample(film: string, base: TakeShots[]): TakeShots[] {
  const why = (w: string) => w;
  return [...base, {
    src: `assets/films/${film}/generations/S1/takes/take3/S1-take3-480p.mp4`, scene: 'S1', name: 'take 3', cuts: [5, 12, 16], seconds: 20, state: 'ready', made: LATE,
    place: { by: 'place engine', pieces: [
      { k: 1, from: 0, to: 5, places: ['S1:1'], kind: 'one', confidence: 0.92, why: why('S1 shot 1: speaks S1\'s line "Where is she now?"'), marks: [], flags: [] },
      { k: 2, from: 5, to: 12, places: ['S1:2', 'S1:3'], kind: 'span', confidence: 0.81, why: why('S1 shots 2–3: speaks S1\'s line "Gone." and S1\'s line "When?"'), marks: [{ t: 8.5, place: 'S1:3' }], flags: ['one continuous piece over 2 shots of the plan: moment marks at 8.50 s, not picture cuts'] },
      { k: 3, from: 12, to: 16, places: ['S2:1'], kind: 'one', confidence: 0.77, why: why('S2 shot 1 (belongs to S2, not S1): speaks S2\'s line "Light the lamp."'), marks: [], flags: [] },
      { k: 4, from: 16, to: 20, places: [], kind: 'none', confidence: 0.08, unsure: ['S1 shot 4', 'S2 shot 2'], why: 'not sure: S1 shot 4 or S2 shot 2; from the order of the take', marks: [], flags: [] },
    ] },
  }];
}
const memo = new Map<string, TakeShots[]>();
// which sample films have their variation being made landed (this server's memory; survives a dev reload)
const g = globalThis as unknown as { __sampleLanded?: Set<string> };
const landedSet = (g.__sampleLanded ??= new Set());

/** The sample film's takes with their shots ({takes, waiting: 0}); no takes for a film without a fixture cut. */
export function mockShots(film: string): { takes: TakeShots[]; waiting: number } {
  // the sample film of a take cut into its shots (trim.ts): its takes as written there
  const trim = trimSampleShots(film) ?? gapsSampleShots(film);
  if (trim) return trim;
  const cut = CUTS[film];
  if (!cut) return { takes: [], waiting: 0 };
  if (!memo.has(film)) { const d = derive(film, cut); memo.set(film, film === NEWER_SAMPLE ? [...d, ...newerSample(film, d)] : film === FILM_NUMBERS_SAMPLE ? filmNumbersSample(film, d) : film === TWO_SCENES_SAMPLE ? twoScenesSample(film, d) : film === PLACE_SAMPLE ? placeSample(film, d) : d); }
  const base = memo.get(film)!;
  const takes = [...base, ...variations(film, base, landedSet.has(film))].map((t) => sentMade(film, madeOf(film, t)));
  takes.sort((x, y) => x.scene.localeCompare(y.scene, undefined, { numeric: true }) || x.name.localeCompare(y.name, undefined, { numeric: true }));
  return { takes, waiting: 0 };
}

/** Sample mode only: the variation being made lands (`true`) or goes back to being made (`false`). */
export function landSample(film: string, on: boolean): void {
  if (on) landedSet.add(film); else landedSet.delete(film);
}
