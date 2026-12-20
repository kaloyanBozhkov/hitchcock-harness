// The placing engine in the app: files a film's takes and writes the engine's records, unless the film has it off
// (placeSettings.ts). Called when a take lands (server/edit/shots.ts, once it is cut; and on the Edit page's next look
// for a take that landed while nothing was running) and by `npm run take-place:apply` for takes that landed while it
// was off.
//   placeFilmTakes   the engine over some of a film's takes, in the order they landed: each with the pieces of the takes
//                    before it filed where their records say (a hand record first, else the engine's), one record a take;
//   kickPlacing      the takes that landed while it is on and have no record that fits them (or one made
//                    before their transcript was there): filed one at a time, in the background.
// What it never does: change a take's cuts, the cut (timeline), cuts.json, a stands record, an under.json, or any record
// whose `by` is not the engine's own.
import type { FilmTarget } from '../actions/film';
import { decodeFeature } from './placeFeatures';
import type { FiledPiece, Placement } from './placeEngine';
import { type FilmIn, type NewTakeV2, type Word } from './placeEngineV2';
import { measureTake, placeable, readLiveFilm, type LiveFilmX, type LiveTakeX } from './placeFilm';
import { byEngine, readPlaceFile, recordFits, viewOf, writeEngineRecords, type PlaceRecord } from './placeRecord';
import { withMadeBy } from '../films/read/takeMade';
import type { TakeShots } from '@/components/edit/shots';
import { filmScenesOf, piecesOf, wordsIn } from './placeScript';
import { placeSettingsOf } from './placeSettings';
import { disagreements, placeTake, recordPieces } from './placing';
import type { TakeIn } from './placeEngineV3';
import type { PieceFeature } from './placeFeatures';

export interface RunOpts {
  /** Write nothing: the records come back as they would be written. */
  dry?: boolean;
  /** Measure the pieces' pictures with ffmpeg (default true; the tests give features of their own). */
  measure?: boolean;
  /** The live film, when the caller has read it already (tests give a made-up one). */
  live?: LiveFilmX;
  /** The pieces' picture features when not measured (tests). */
  features?: (t: LiveTakeX) => PieceFeature[] | undefined;
}
export interface TakeRun { take: LiveTakeX; record: PlaceRecord; kept?: string }

/** The engine over the takes `which` names (their files under the film; 'all': every placeable take), in landing order. */
export async function placeFilmTakes(film: FilmTarget, which: string[] | 'all', o: RunOpts = {}): Promise<TakeRun[]> {
  const live = o.live ?? (await readLiveFilm(film));
  const scenes = filmScenesOf(live);
  const file = await readPlaceFile(film);
  const all = live.takes.filter(placeable).sort((a, b) => a.made - b.made || a.rel.localeCompare(b.rel));
  const want = new Set(which === 'all' ? all.map((t) => t.rel) : which);
  // a take Alma or the user filed by hand in place.json: never placed again, filed by it
  const handRec = (t: LiveTakeX) => { const r = file.takes[t.rel]; return r && !byEngine(r.by) ? r : undefined; };
  const done = new Map<string, PlaceRecord>();
  const featOf = async (t: LiveTakeX) => (o.features ? o.features(t) : o.measure === false ? undefined : await measureTake(t));
  /** Where a take's pieces are filed now: its hand record, else the engine's (this run's, else one on disk that fits). */
  const filedOf = async (t: LiveTakeX): Promise<FiledPiece[]> => {
    const ps = piecesOf(t);
    const rec = handRec(t) ?? done.get(t.rel) ?? (recordFits(file.takes[t.rel], t) && !want.has(t.rel) ? file.takes[t.rel] : undefined);
    const fromHand = !rec && t.hand?.places ? t.hand.places : undefined;
    if (!rec && !fromHand) return [];
    const f = rec ? undefined : await featOf(t);
    return ps.flatMap((p, i) => {
      const words = wordsIn(t, p).map((w) => w.w).join(' ');
      if (rec) {
        const rp = rec.pieces[i];
        if (!rp || !rp.places.length || rp.unsure || (rp.kind !== 'one' && rp.kind !== 'span')) return [];
        return [{ take: t.src, from: p.from, to: p.to, words, ...(rp.feature ? { feature: decodeFeature(rp.feature) } : {}), at: { kind: rp.kind, places: rp.places } as Placement }];
      }
      const h = fromHand![i];
      return h?.length ? [{ take: t.src, from: p.from, to: p.to, words, ...(f?.[i] ? { feature: f[i] } : {}), at: { kind: h.length > 1 ? 'span' : 'one', places: h } as Placement }] : [];
    });
  };
  const out: TakeRun[] = [];
  for (const t of all) {
    if (!want.has(t.rel) || handRec(t)) continue;
    const filed: FiledPiece[] = [];
    const takesIn: TakeIn[] = [];
    for (const x of all) {
      if (x.rel === t.rel || !(x.made < t.made || (x.made === t.made && x.rel < t.rel))) continue;
      const fp = await filedOf(x);
      filed.push(...fp);
      // the takes filed before, each a candidate reference for its scene, with its marks
      if (fp.length) {
        const rec = handRec(x) ?? done.get(x.rel) ?? (recordFits(file.takes[x.rel], x) ? file.takes[x.rel] : undefined);
        takesIn.push({ id: x.src, scene: x.scene, made: x.made, ...(x.fromPreviz ? { fromPreviz: true } : {}), pickup: x.pickup, seconds: x.seconds, ...(x.words ? { words: x.words } : {}),
          pieces: piecesOf(x).map((p, i) => { const rp = rec?.pieces[i]; const f = fp.find((y) => Math.abs(y.from - p.from) < 1e-6); return { k: p.k, from: p.from, to: p.to, at: f?.at ?? { kind: 'none', places: [] }, ...(rp?.marks?.length ? { marks: rp.marks } : {}) }; }) });
      }
    }
    const fi: FilmIn = { scenes, filed };
    const po = { seconds: t.seconds, ...(t.words ? { words: t.words } : {}), ...(t.holds ? { holds: t.holds } : {}), takes: takesIn };
    const f = await featOf(t);
    const nt: NewTakeV2 = {
      id: t.src, scene: t.scene, pickup: t.pickup, gen: t.gen,
      pieces: piecesOf(t).map((p, i) => { const ws = wordsIn(t, p); return { k: p.k, from: p.from, to: p.to, words: ws.map((w) => w.w).join(' '), said: ws as Word[], ...(f?.[i] ? { feature: f[i] } : {}) }; }),
      ...(t.prompt ? { prompt: { shots: t.prompt.shots, head: t.prompt.head, lines: t.prompt.lines } } : {}),
    };
    const res = placeTake(fi, nt, po);
    const by = 'place engine';
    const pieces = recordPieces(res.result, nt, by);
    const rec: PlaceRecord = {
      schema: 1, by, engine: res.engine, at: new Date().toISOString(), take: t.rel, size: t.size, mtime: t.mtime, cuts: t.cuts, seconds: t.seconds,
      ...(t.sttAt ? { sttAt: t.sttAt } : {}), scene: t.scene, window: res.result.window, how: res.how, pieces,
      ...(t.holds ? { holds: t.holds.length } : {}),
      ...(t.hand ? { hand: { kind: t.hand.kind, disagree: t.hand.places ? disagreements(pieces, t.hand.places, t.hand.kind === 'under' ? 'under.json' : t.hand.kind === 'stands' ? 'stands record' : 'shots file') : [] } } : {}),
    };
    done.set(t.rel, rec);
    out.push({ take: t, record: rec });
  }
  if (!o.dry && out.length) {
    const kept = new Set(await writeEngineRecords(film, out.map((r) => r.record)));
    for (const r of out) if (!kept.has(r.take.rel)) r.kept = 'a hand record is there: not written';
  }
  return out;
}

/** Does a take need the engine now: no record of the engine's that fits it, or one placed before its words were there. */
export function needsPlacing(t: LiveTakeX, rec: PlaceRecord | undefined): boolean {
  if (rec && !byEngine(rec.by)) return false;
  if (!recordFits(rec, t)) return true;
  return !!t.sttAt && (!rec!.sttAt || rec!.sttAt < t.sttAt);
}

const g = globalThis as unknown as { __placing?: { busy: Set<string>; failed: Set<string> } };
const mem = (g.__placing ??= { busy: new Set(), failed: new Set() });

/** File, in the background, the takes that landed while the engine is on for the film and need it (needsPlacing). Does
 *  nothing when it is off. One run per film at a time; a take whose run failed is not tried again for that file. */
export async function kickPlacing(film: FilmTarget): Promise<void> {
  const s = await placeSettingsOf(film.slug);
  if (!s.on || mem.busy.has(film.slug) || process.env.MOCK === 'boards') return;
  mem.busy.add(film.slug);
  try {
    const live = await readLiveFilm(film);
    const file = await readPlaceFile(film);
    const todo = live.takes.filter((t) => placeable(t) && t.made >= (s.since ?? 0) && needsPlacing(t, file.takes[t.rel]) && !mem.failed.has(`${film.slug}:${t.rel}:${t.mtime}`));
    for (const t of todo) {
      try { await placeFilmTakes(film, [t.rel], { live }); }
      catch (e) { mem.failed.add(`${film.slug}:${t.rel}:${t.mtime}`); console.error('[place engine]', film.slug, t.rel, (e as Error).message); }
    }
  } finally { mem.busy.delete(film.slug); }
}

/** The takes as GET …/shots sends them, read only: each with the model and size it was made with (takeMade.ts) and, the
 *  engine on for the film, its engine record (`place`, viewOf) when the record fits its cuts. `on`: the engine is on.
 *  The route (app/api/films/[film]/shots) and the take tool (scripts/take-tool.ts) both read the takes through it, so
 *  the tool files each piece where the page does. Nothing is placed or written here. */
export async function takesAsSent(film: FilmTarget, raw: TakeShots[]): Promise<{ takes: TakeShots[]; on: boolean }> {
  const takes = await withMadeBy(film, raw);
  const views = await placeViews(film, takes).catch(() => undefined);
  if (!views) return { takes, on: false };
  return { takes: takes.map((t) => { const v = views.get(t.src); return v ? { ...t, place: viewOf(v) } : t; }), on: true };
}

/** The records the Takes view reads (GET …/shots): the engine on for the film, each take's record that fits its cuts. */
export async function placeViews(film: FilmTarget, takes: { src: string; cuts?: number[]; made?: number }[]): Promise<Map<string, PlaceRecord> | undefined> {
  const s = await placeSettingsOf(film.slug);
  if (!s.on) return undefined;
  const file = await readPlaceFile(film);
  const out = new Map<string, PlaceRecord>();
  for (const t of takes) {
    const rel = t.src.replace(/^assets\/films\/[^/]+\//, '');
    const r = file.takes[rel];
    if (!r || !t.cuts || r.mtime !== t.made || r.cuts.length !== t.cuts.length || r.cuts.some((c, i) => Math.abs(c - t.cuts![i]) > 0.002)) continue;
    out.set(t.src, r);
  }
  return out;
}

