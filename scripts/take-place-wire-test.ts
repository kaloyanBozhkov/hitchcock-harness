// npm run take-place-wire:test — the placing engine wired into the app (src/server/edit/placeRun.ts, placing.ts,
// placeRecord.ts, placeSettings.ts, components/edit/placeView.ts), on a made-up two-scene film in the system's temp
// folder: no studio, no network, nothing paid. The engine files by the take's words and picture only. Checks:
//   default   on for every film (engine v4); off and on again by the setting; off writes nothing;
//   on        one record a take in harness/place.json, by the engine: a piece of another scene, a continuous piece over
//             two planned shots with its moment mark, the record's shape;
//   hand      a take's hand record wins (its disagreement said), a record by hand in place.json is never touched;
//   holds     a sent record's `holds` is passed through, and a take with no words is filed by it stretch by stretch;
//   undo      apply's backup and undo put place.json back byte for byte (and remove it when there was none);
//   view      the Takes view's columns for a cross-scene piece, a continuous piece and an unsure one.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'place-wire-test-'));
process.env.HARNESS_DIR = path.join(TMP, 'harness');
delete process.env.MOCK;

import type { FilmTarget } from '../src/server/actions/film';
import { placeFilmTakes, placeViews, kickPlacing } from '../src/server/edit/placeRun';
import { backupPlaceFile, placeFile, readPlaceFile, undoPlaceFile, viewOf, writeEngineRecords, type PlaceRecord } from '../src/server/edit/placeRecord';
import { placeSettingsOf, setPlaceSettings } from '../src/server/edit/placeSettings';
import type { LiveFilmX, LiveTakeX } from '../src/server/edit/placeFilm';
import type { Word } from '../src/server/edit/placeEngineV2';
import { parseSent } from '../src/server/films/read/sent';
import { placedView } from '../src/components/edit/placeView';
import { shotScene, shotsOf, takeInScene, type TakeShots } from '../src/components/edit/shots';

let n = 0;
const failed: string[] = [];
async function ok(what: string, f: () => void | Promise<void>) {
  try { await f(); n++; console.log(`ok · ${what}`); } catch (e) { failed.push(what); console.log(`FAIL · ${what}\n  ${(e as Error).message.split('\n').slice(0, 8).join('\n  ')}`); }
}

// ---- the film: two scenes, invented lines, one line a planned shot
const LINES: Record<string, string[]> = {
  S1: ['Light the lamp before the tide turns.', 'The glass is cracked again, all down one side.', 'Then we mend it tonight, before the boats come in.'],
  S2: ['Who rowed out in this weather, at this hour?', 'Nobody I would ever trust with a boat.'],
};
const who = (s: string) => (s === 'S1' ? 'MAREN' : 'TOBIAS');
/** The words of `text` spread evenly from `s` to `e` seconds. */
function say(text: string, s: number, e: number): Word[] {
  const ws = text.split(/\s+/);
  const d = (e - s) / ws.length;
  return ws.map((w, i) => ({ w, s: Math.round((s + i * d) * 100) / 100, e: Math.round((s + (i + 0.8) * d) * 100) / 100 }));
}
/** A take: its pieces, each the lines it speaks ("S1:2") in order, and the seconds of each piece. */
function take(dir: string, scene: string, k: number, made: number, pieces: { lines: string[]; secs: number }[]): LiveTakeX {
  const rel = `generations/${scene}/takes/take${k}/${scene}-take${k}-480p.mp4`;
  const abs = path.join(dir, rel);
  fs.mkdirSync(path.dirname(abs), { recursive: true });
  if (!fs.existsSync(abs)) fs.writeFileSync(abs, `not a video: ${rel}`);
  const st = fs.statSync(abs);
  const cuts: number[] = [];
  const words: Word[] = [];
  let at = 0;
  pieces.forEach((p, i) => {
    const per = p.secs / Math.max(1, p.lines.length);
    p.lines.forEach((g, j) => { const [sc, id] = g.split(':'); words.push(...say(LINES[sc][Number(id) - 1], at + j * per + 0.3, at + (j + 1) * per - 0.3)); });
    at += p.secs;
    if (i < pieces.length - 1) cuts.push(Math.round(at * 1000) / 1000);
  });
  return { src: `assets/films/x/${rel}`, rel, abs, scene, name: `take ${k}`, gen: scene, pickup: false, seconds: at, cuts, made, size: st.size, mtime: Math.floor(st.mtimeMs), ...(words.length ? { words } : {}) };
}
function makeFilm(name: string): { film: FilmTarget; live: LiveFilmX } {
  const dir = path.join(TMP, 'films', name);
  fs.mkdirSync(dir, { recursive: true });
  const takes: LiveTakeX[] = [
    take(dir, 'S1', 1, 1000, [{ lines: ['S1:1'], secs: 3 }, { lines: ['S1:2'], secs: 4 }, { lines: ['S1:3'], secs: 4 }]),
    take(dir, 'S2', 1, 2000, [{ lines: ['S2:1'], secs: 4 }, { lines: ['S2:2'], secs: 4 }]),
    // a later take of S1 that runs on into S2's first line
    take(dir, 'S1', 2, 3000, [{ lines: ['S1:1'], secs: 3 }, { lines: ['S1:2'], secs: 4 }, { lines: ['S1:3'], secs: 4 }, { lines: ['S2:1'], secs: 4 }]),
    // one continuous shot over S1's first two lines, then the third
    take(dir, 'S1', 3, 4000, [{ lines: ['S1:1', 'S1:2'], secs: 7 }, { lines: ['S1:3'], secs: 4 }]),
  ];
  const plan = (sc: string) => LINES[sc].map((_, i) => ({ id: String(i + 1), t0: i * 4, t1: i * 4 + 4 }));
  const shots = (sc: string) => LINES[sc].map((l, i) => ({ id: String(i + 1), title: `Shot ${i + 1}`, text: `${who(sc)}: "${l}"`, lines: [l] }));
  const live: LiveFilmX = {
    film: name, scenes: ['S1', 'S2'], order: ['S1', 'S2'],
    gens: ['S1', 'S2'].map((sc) => ({ name: sc, scene: sc, plan: plan(sc), newest: { shots: shots(sc), lines: LINES[sc] } })),
    takes,
    moments: ['S1', 'S2'].map((sc) => ({ id: sc, title: sc, shots: LINES[sc].map((l, i) => ({ id: String(i + 1), title: `Shot ${i + 1}`, what: 'the keeper speaks', lines: [{ who: who(sc), text: l }], seconds: 4 })) })),
  };
  return { film: { slug: name, dir, repo: TMP, title: name, show: (p: string) => p }, live };
}
const S1T2 = 'generations/S1/takes/take2/S1-take2-480p.mp4', S1T3 = 'generations/S1/takes/take3/S1-take3-480p.mp4', S2T1 = 'generations/S2/takes/take1/S2-take1-480p.mp4';
const harnessFiles = (dir: string) => (fs.existsSync(path.join(dir, 'harness')) ? fs.readdirSync(path.join(dir, 'harness')) : []);
const shown = (r: PlaceRecord) => r.pieces.map((p) => (p.unsure ? '?' : p.places.join('–')));

(async () => {
  fs.mkdirSync(process.env.HARNESS_DIR!, { recursive: true });

  // ---- the default, off, on again
  await ok('default: on for every film, engine v4, every take (since 0)', async () => {
    const s = await placeSettingsOf('any-film');
    assert.deepEqual([s.on, s.engine, s.since], [true, 'v4', 0]);
  });
  await ok('off: set off, it reads off; on again, only takes from then on are filed by themselves', async () => {
    assert.equal((await setPlaceSettings('switch-film', { on: false })).on, false);
    const t0 = Date.now();
    const s = await setPlaceSettings('switch-film', { on: true });
    assert.ok(s.on && (s.since ?? 0) >= t0, JSON.stringify(s));
  });
  await ok('off: no records sent with the takes, nothing filed in the background, nothing written', async () => {
    const { film } = makeFilm('off-film');
    await setPlaceSettings('off-film', { on: false });
    assert.equal(await placeViews(film, [{ src: 'x', cuts: [], made: 0 }]), undefined);
    await kickPlacing(film);
    assert.deepEqual(harnessFiles(film.dir), []);
  });
  await ok('off: the Takes view gets every take without a record back as the same object', () => {
    const takes: TakeShots[] = [{ src: 'assets/films/x/a.mp4', scene: 'S1', name: 'take 1', seconds: 9, cuts: [3, 6], state: 'ready' }];
    const v = placedView(takes);
    assert.ok(v.takes.every((t, i) => t === takes[i]));
    assert.equal(v.notes.size + v.joins.size + v.away.size, 0);
  });

  // ---- on
  const A = makeFilm('on-film');
  fs.mkdirSync(path.join(A.film.dir, 'harness'), { recursive: true });
  // a record Alma wrote by hand for S2 take 1, before the run
  const handRec = { schema: 1, by: 'alma', engine: 'hand', at: '2026-01-01T00:00:00Z', take: S2T1, size: 0, mtime: 0, cuts: [], seconds: 0, scene: 'S2', window: ['S2'], how: 'by hand', pieces: [] };
  fs.writeFileSync(placeFile(A.film), `${JSON.stringify({ schema: 1, takes: { [S2T1]: handRec } }, null, 1)}\n`);
  const handBytes = JSON.stringify(handRec);
  const runs = await placeFilmTakes(A.film, 'all', { live: A.live, measure: false });
  const file = await readPlaceFile(A.film);
  await ok('on: one record a take (the hand-filed take left out), by the engine v4, each piece with its scene, places, kind, confidence, why, marks, flags and by', () => {
    assert.equal(runs.length, A.live.takes.length - 1);
    for (const r of runs) {
      const rec = file.takes[r.take.rel];
      assert.ok(rec, r.take.rel);
      assert.deepEqual([rec.by, rec.engine, rec.schema], ['place engine', 'v4', 1]);
      assert.equal(rec.pieces.length, r.take.cuts.length + 1);
      for (const p of rec.pieces) assert.ok(typeof p.confidence === 'number' && typeof p.why === 'string' && Array.isArray(p.marks) && Array.isArray(p.flags) && p.by === rec.by);
      assert.ok(!('reader' in rec), 'no reader field');
    }
  });
  await ok('on: a take of S1 filed shot by shot, by its words', () => {
    assert.deepEqual(shown(file.takes['generations/S1/takes/take1/S1-take1-480p.mp4']), ['S1:1', 'S1:2', 'S1:3']);
  });
  await ok('on: a piece that speaks S2\'s line is filed in S2, marked as another scene\'s', () => {
    const r = file.takes[S1T2];
    assert.deepEqual(shown(r), ['S1:1', 'S1:2', 'S1:3', 'S2:1']);
    assert.ok(r.pieces[3].other && r.pieces[3].scene === 'S2', JSON.stringify(r.pieces[3]));
  });
  await ok('on: one continuous piece over S1 shots 1 and 2 is a span with one moment mark inside it, never a cut', () => {
    const r = file.takes[S1T3];
    const p = r.pieces[0];
    assert.deepEqual([p.kind, p.places], ['span', ['S1:1', 'S1:2']], JSON.stringify(p));
    assert.equal(p.marks.length, 1);
    assert.ok(p.marks[0].place === 'S1:2' && p.marks[0].t > p.from && p.marks[0].t < p.to, JSON.stringify(p.marks));
    assert.deepEqual(r.cuts, A.live.takes.find((t) => t.rel === S1T3)!.cuts, 'its cuts untouched');
  });
  await ok('hand: a record written by hand in place.json is never touched', () => {
    assert.equal(JSON.stringify(file.takes[S2T1]), handBytes);
  });
  await ok('hand: a take\'s under.json wins; the engine still says where it would file a piece otherwise', async () => {
    const H = makeFilm('hand-film');
    const t = H.live.takes.find((x) => x.rel === S1T2)!;
    t.hand = { kind: 'under', places: [['S1:1'], ['S1:2'], ['S1:3'], ['S1:3']] };
    const r = await placeFilmTakes(H.film, [S1T2], { live: H.live, measure: false, dry: true });
    assert.equal(r[0].record.hand?.kind, 'under');
    assert.deepEqual(r[0].record.hand?.disagree.map((d) => d.k), [4]);
    assert.match(r[0].record.hand!.disagree[0].says, /under\.json is kept/);
  });
  await ok('on: a take already filed and unchanged is not filed again by the background run', async () => {
    const before = fs.readFileSync(placeFile(A.film), 'utf8');
    const again = await placeFilmTakes(A.film, [], { live: A.live, measure: false });
    assert.equal(again.length, 0);
    assert.equal(fs.readFileSync(placeFile(A.film), 'utf8'), before);
  });

  // ---- holds
  const HOLDS = [{ scene: 'S1', shots: ['1', '2'], lines: ['MAREN: Light the lamp…'], continuous: true }, { scene: 'S1', shots: ['3'], lines: [] }];
  await ok('holds: a sent record\'s list is passed through (a malformed one reads as none)', () => {
    assert.deepEqual(parseSent({ prompt: { text: 'x' }, holds: HOLDS }, 'generations/S1/takes/take3/S1-take3-sent.json')?.holds?.map((h) => h.shots.join()), ['1,2', '3']);
    assert.equal(parseSent({ prompt: { text: 'x' }, holds: [{ shots: ['1'] }] }, 'generations/S1/takes/take3/S1-take3-sent.json')?.holds, undefined);
    assert.equal('holds' in (parseSent({ prompt: { text: 'x' } }, 'generations/S1/takes/take3/S1-take3-sent.json') ?? {}), false);
  });
  await ok('holds: a take with no words is filed by its list, stretch by stretch, and the record says how many stretches', async () => {
    const G = makeFilm('holds-film');
    const t = G.live.takes.find((x) => x.rel === S1T3)!;
    delete t.words;
    t.holds = HOLDS;
    const r = await placeFilmTakes(G.film, [S1T3], { live: G.live, measure: false, dry: true });
    assert.equal(r[0].record.holds, 2);
    assert.deepEqual(r[0].record.pieces.map((p) => p.places.join('–')), ['S1:1–S1:2', 'S1:3'], JSON.stringify(r[0].record.pieces.map((p) => p.why)));
  });

  // ---- undo
  await ok('undo: backup, write, undo puts place.json back byte for byte', async () => {
    const before = fs.readFileSync(placeFile(A.film));
    await backupPlaceFile(A.film, 'test');
    await writeEngineRecords(A.film, [{ ...file.takes[S1T2], at: 'changed' }]);
    assert.notDeepEqual(fs.readFileSync(placeFile(A.film)), before);
    const u = await undoPlaceFile(A.film);
    assert.equal(u?.restored, 'file');
    assert.deepEqual(fs.readFileSync(placeFile(A.film)), before);
  });
  await ok('undo: a place.json that was not there before is removed again', async () => {
    const F = makeFilm('undo-none');
    await backupPlaceFile(F.film, 'test');
    await writeEngineRecords(F.film, [{ ...file.takes[S1T2] }]);
    assert.ok(fs.existsSync(placeFile(F.film)));
    assert.equal((await undoPlaceFile(F.film))?.restored, 'none');
    assert.equal(fs.existsSync(placeFile(F.film)), false);
    assert.equal(await undoPlaceFile(F.film), undefined);
  });

  // ---- the Takes view
  const viewTake = (r: string, name: string): TakeShots => { const rec = file.takes[r]; return { src: `assets/films/x/${r}`, scene: rec.scene, name, seconds: rec.seconds, cuts: rec.cuts, state: 'ready', place: viewOf(rec) }; };
  await ok('view: S1 take 2\'s last piece is drawn in S2 under S2\'s first column, labelled "from S1 take 2"; S1 links to it', () => {
    const t = viewTake(S1T2, 'take 2');
    const v = placedView([t]);
    const x = v.takes[0];
    assert.equal(x.placed, 'engine');
    assert.ok(x.tags!.includes('S2:1'), JSON.stringify(x.tags));
    const in2 = takeInScene(x, 'S2')!;
    const here = shotsOf(in2).filter((s) => shotScene(in2, s) === 'S2');
    assert.equal(here.length, 1);
    assert.equal(v.notes.get(`${t.src}|${here[0].i}`)?.label, 'from S1 take 2');
    assert.ok(v.away.get(t.src)!.some((a) => a.words === 'in S2 shot 1'), JSON.stringify(v.away.get(t.src)));
  });
  await ok('view: the continuous piece is offered as two parts under Shot 1 and Shot 2, joined by a dotted edge at its mark', () => {
    const t = viewTake(S1T3, 'take 3');
    const p = file.takes[S1T3].pieces[0];
    const v = placedView([t]);
    const x = v.takes[0];
    const parts = shotsOf(x).filter((s) => s.in >= p.from - 1e-6 && s.out <= p.to + 1e-6);
    assert.deepEqual(parts.map((s) => s.n), [1, 2]);
    assert.ok(Math.abs(parts[1].in - p.marks[0].t) < 1e-6);
    assert.deepEqual(x.marks, [p.marks[0].t]);
    assert.equal(v.joins.get(`${t.src}|${parts[0].i}`), 'r');
    assert.equal(v.joins.get(`${t.src}|${parts[1].i}`), 'l');
  });
  await ok('view: a piece not sure stays where its own order puts it, marked "?", its two candidates in the tooltip, never laid by number', () => {
    const t = viewTake(S1T2, 'take 2');
    const pl = JSON.parse(JSON.stringify(t.place)) as NonNullable<TakeShots['place']>;
    pl.pieces[3] = { ...pl.pieces[3], places: [], kind: 'none', unsure: ['S1 shot 3', 'S2 shot 1'] };
    const v = placedView([{ ...t, place: pl }]);
    const x = v.takes[0];
    const last = shotsOf(x)[shotsOf(x).length - 1];
    assert.equal(last.n, 4);
    assert.deepEqual(x.unplaced, [last.i]);
    assert.equal(v.notes.get(`${t.src}|${last.i}`)?.label, '4?');
    assert.match(v.notes.get(`${t.src}|${last.i}`)?.note ?? '', /S1 shot 3 or S2 shot 1/);
  });

  fs.rmSync(TMP, { recursive: true, force: true });
  console.log(failed.length ? `\n${failed.length} of ${n + failed.length} checks FAILED:\n  ${failed.join('\n  ')}` : `\n${n} take-place wiring checks passed`);
  process.exit(failed.length ? 1 : 0);
})();
