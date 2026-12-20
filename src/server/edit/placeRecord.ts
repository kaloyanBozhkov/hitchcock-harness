// The placing engine's records: where each piece of a take is filed, kept by the app in the
// film's own app folder, `<film>/harness/place.json` (beside shots.json, the app's reading of the takes' cuts; never a
// file anyone writes by hand in the film's folders):
//   { "schema": 1, "takes": { "<take file under the film>": PlaceRecord } }
// One record a take. The engine writes only records whose `by` is its own ("place engine") and
// rewrites only those; a record with another `by` (Alma's or the user's, written by hand) is never touched. A take's
// hand records elsewhere (its under.json, its pick-up's stands record or shots file) always win over the engine's: the
// record then keeps what the engine would have said and where it disagrees (`hand`), shown amber, never applied.
// `npm run take-place:apply -- --write` backs place.json up before it writes (`place-backups/`), and `--undo` puts the
// last backup back byte for byte.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { FilmTarget } from '../actions/film';
import type { Placement } from './placeEngine';
import type { Mark } from './placeEngineV2';

export const ENGINE_BY = ['place engine'] as const;
export const byEngine = (by: string | undefined): boolean => !!by && (ENGINE_BY as readonly string[]).includes(by);

export interface PlacePiece {
  k: number; from: number; to: number;
  /** The scene it is filed in (its first place's), absent when it is not placed (not sure, a new moment, none). */
  scene?: string;
  /** Qualified places, "S7:1"; several for one continuous piece over a run of planned shots. */
  places: string[];
  kind: Placement['kind'];
  after?: string; before?: string;
  /** Filed in another scene than the take's own. */
  other: boolean;
  confidence: number;
  /** Not sure: the engine's two best placements, in words ("S2 shot 3", "S7 shot 1"), and as placements. */
  unsure?: [string, string];
  unsureAt?: [Placement, Placement];
  why: string;
  /** Moment marks inside a continuous piece: where each next planned shot begins (not picture cuts). */
  marks: Mark[];
  flags: string[];
  by: string;
  /** The piece's picture features (placeFeatures.ts), for the pieces of the takes that land after it. */
  feature?: string;
}
export interface PlaceRecord {
  schema: 1;
  by: string;
  engine: string;
  at: string;
  /** The take's file under the film's folder, its size and time when it was placed, and the cuts it was placed on. */
  take: string; size: number; mtime: number; cuts: number[]; seconds: number;
  /** Its transcript's time when it was placed; absent: placed without words. */
  sttAt?: number;
  scene: string;
  window: string[];
  how: string;
  /** The take's own hand record wins: which, and the pieces the engine would file elsewhere, in words. */
  hand?: { kind: 'under' | 'stands' | 'shots file' | 'record'; disagree: { k: number; says: string }[] };
  /** How many stretches its packing list (the sent record's `holds`) had, when it had one: the engine started from it. */
  holds?: number;
  pieces: PlacePiece[];
}
export interface PlaceFile { schema: 1; takes: Record<string, PlaceRecord> }

export const placeDir = (film: Pick<FilmTarget, 'dir'>) => path.join(film.dir, 'harness');
export const placeFile = (film: Pick<FilmTarget, 'dir'>) => path.join(placeDir(film), 'place.json');
export const backupDir = (film: Pick<FilmTarget, 'dir'>) => path.join(placeDir(film), 'place-backups');

/** place.json read leniently: an empty one when there is none or it does not read. */
export async function readPlaceFile(film: Pick<FilmTarget, 'dir'>): Promise<PlaceFile> {
  try {
    const v = JSON.parse(await fs.readFile(placeFile(film), 'utf8')) as Partial<PlaceFile>;
    return v && typeof v === 'object' && v.takes && typeof v.takes === 'object' ? { schema: 1, takes: v.takes as Record<string, PlaceRecord> } : { schema: 1, takes: {} };
  } catch {
    return { schema: 1, takes: {} };
  }
}

const g = globalThis as unknown as { __placeChains?: Map<string, Promise<unknown>> };
const chains = (g.__placeChains ??= new Map());

/** Write the engine's records: each one replaces the take's record only when that is absent or the engine's own; a hand
 *  record stays. One write at a time per film, as a temp file renamed over place.json. Returns the takes written. */
export function writeEngineRecords(film: Pick<FilmTarget, 'dir' | 'slug'>, recs: PlaceRecord[]): Promise<string[]> {
  const prev = chains.get(film.slug) ?? Promise.resolve();
  const run = prev.then(async () => {
    const cur = await readPlaceFile(film);
    const done: string[] = [];
    for (const r of recs) {
      const had = cur.takes[r.take];
      if (had && !byEngine(had.by)) continue;
      if (!byEngine(r.by)) continue;
      cur.takes[r.take] = r;
      done.push(r.take);
    }
    if (!done.length) return done;
    const f = placeFile(film);
    await fs.mkdir(path.dirname(f), { recursive: true });
    const tmp = `${f}.${process.pid}.${Math.random().toString(36).slice(2, 8)}.tmp`;
    await fs.writeFile(tmp, `${JSON.stringify(cur, null, 1)}\n`);
    await fs.rename(tmp, f);
    return done;
  });
  chains.set(film.slug, run.catch(() => undefined));
  return run;
}

/** A backup of place.json as it is now (its exact bytes, or that there was none), before a write that replaces records. */
export async function backupPlaceFile(film: Pick<FilmTarget, 'dir'>, why: string): Promise<string> {
  const before = await fs.readFile(placeFile(film), 'utf8').catch(() => null);
  const dir = backupDir(film);
  await fs.mkdir(dir, { recursive: true });
  const name = `${new Date().toISOString().replace(/[:.]/g, '-')}.json`;
  await fs.writeFile(path.join(dir, name), `${JSON.stringify({ at: new Date().toISOString(), why, file: 'place.json', before })}\n`);
  return path.join(dir, name);
}

/** Put the newest backup back: place.json as it was before the write it was made for (removed when there was none). The
 *  backup is moved to `place-backups/undone/`. Undefined when there is nothing to undo. */
export async function undoPlaceFile(film: Pick<FilmTarget, 'dir'>): Promise<{ backup: string; restored: 'file' | 'none' } | undefined> {
  const dir = backupDir(film);
  const names = (await fs.readdir(dir).catch(() => [] as string[])).filter((n) => n.endsWith('.json')).sort();
  const last = names.pop();
  if (!last) return undefined;
  const b = JSON.parse(await fs.readFile(path.join(dir, last), 'utf8')) as { before: string | null };
  const f = placeFile(film);
  if (b.before === null) await fs.rm(f, { force: true });
  else {
    const tmp = `${f}.${process.pid}.undo.tmp`;
    await fs.writeFile(tmp, b.before);
    await fs.rename(tmp, f);
  }
  await fs.mkdir(path.join(dir, 'undone'), { recursive: true });
  await fs.rename(path.join(dir, last), path.join(dir, 'undone', last));
  return { backup: last, restored: b.before === null ? 'none' : 'file' };
}

// ---- what the Takes view is sent (GET …/shots, unless the engine is off for the film)

/** The record as the page reads it (components/edit/placeView.ts): per piece where it is filed and why; `hand`: the
 *  take's hand record wins, the engine's places are only compared. */
export interface PlaceView {
  by: string;
  hand?: string;
  pieces: { k: number; from: number; to: number; places: string[]; kind: Placement['kind']; after?: string; before?: string; confidence: number; unsure?: [string, string]; why: string; marks: Mark[]; flags: string[]; disagree?: string }[];
}
export function viewOf(r: PlaceRecord): PlaceView {
  const dis = new Map((r.hand?.disagree ?? []).map((d) => [d.k, d.says]));
  return {
    by: r.by,
    ...(r.hand ? { hand: r.hand.kind } : {}),
    pieces: r.pieces.map((p) => ({
      k: p.k, from: p.from, to: p.to, places: p.places, kind: p.kind,
      ...(p.after ? { after: p.after } : {}), ...(p.before ? { before: p.before } : {}),
      confidence: p.confidence, ...(p.unsure ? { unsure: p.unsure } : {}), why: p.why, marks: p.marks, flags: p.flags,
      ...(dis.has(p.k) ? { disagree: dis.get(p.k) } : {}),
    })),
  };
}

/** A record still fits the take: the same file, the same cuts (to a millisecond). */
export const recordFits = (r: PlaceRecord | undefined, t: { size: number; mtime: number; cuts: number[] }): boolean =>
  !!r && r.size === t.size && r.mtime === t.mtime && r.cuts.length === t.cuts.length && r.cuts.every((c, i) => Math.abs(c - t.cuts[i]) < 0.002);
