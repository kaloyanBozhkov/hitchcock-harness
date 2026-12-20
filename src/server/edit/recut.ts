// A film's stored takes cut again by the new engine, never affecting anything in the timeline. `npm run take-cut:recut -- --film <slug>`
// (scripts/take-cut-recut.ts) prints what would change; `--write` changes harness/shots.json after a dated backup;
// `--undo` puts the newest backup back.
//
// What it changes: only the store's cuts of takes whose reading by cutEngine.ts differs (on the take's own frames) from
// the one kept, never a take with hand cuts (cuts.json), never a take whose file changed since it was read (the app
// reads that one again by itself, with the new engine). The length kept for a take (`seconds`) stays as it was.
// What it never changes: the cut. A take with clips in any cut on disk (cut/working.json, cut/v<n>.json, the history's
// snapshots) keeps its reading before the recut beside the new one (`laid`: the cuts and the ids of those clips), and
// the page and the renders read those clips by it (components/edit/shots.ts clipTake): they keep their pieces, their
// shot numbers and their trim limits; only the Takes view shows the take's new pieces.
import { promises as fs } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import path from 'node:path';
import type { FilmTarget } from '../actions/film';
import type { Timeline, TimelineClip } from '../types';
import { STATES_REL, WORKING_REL } from '@/components/edit/history';
import { clipRoot } from '@/components/edit/shots';
import { pickupView } from '@/components/edit/pickupRows';
import { Warnings } from '../films/util';
import { readScenes } from '../films/read/scenes';
import { readShotList } from '../films/read/shotlist';
import { measureTake, takeCutsOf } from './cutEngine';
import { filmShots, findTakes, handCuts, NEW_ENGINE, readStore, storeFile, writeStore, type Kept, type Store } from './shots';
import { readTakePlan } from './takePlan';
import { CUT_DIR, listVersions, resolveSrc } from './timeline';

export interface RecutRow {
  rel: string;                 // the store's key, the take's file in the film
  name: string;                // "S4 · take 2"
  /** 'change': the new engine cuts it otherwise; 'same': as kept; 'hand': cuts.json wins, left alone; 'stale': the file
   *  changed since it was read (the app reads it again itself); 'missing': no file; 'failed': could not be read. */
  state: 'change' | 'same' | 'hand' | 'stale' | 'missing' | 'failed';
  fps?: number;
  seconds?: number;
  old: number[];
  next?: number[];
  planned?: number;
  /** The clips of the film's current cut (working cut, else the newest version) that play this take. */
  inCut: { track: string; id: string; label: string }[];
  /** The ids of every clip of any cut on disk that plays this take (their roots: clipRoot). */
  laidIds: string[];
  /** The shot numbers the page gives the take's shots now (pickupView over the current cut), kept with `laid`. */
  ids?: number[];
  tags?: string[];
}

/** The shot numbers the page gives each take now, by its file: the Takes view's own reading (pickupView with the shot
 *  lists and the current cut), read only (nothing queued). */
async function pageNumbers(film: FilmTarget, cut: Pick<Timeline, 'tracks'> | undefined): Promise<Map<string, { ids?: number[]; tags?: string[] }>> {
  const { takes } = await filmShots(film, undefined, { queue: false });
  const [list, sc] = await Promise.all([readShotList(film).catch(() => undefined), readScenes({ dir: film.dir, warn: new Warnings() }, [], []).catch(() => undefined)]);
  const scenes = (sc?.scenes ?? []).map((s) => ({ id: s.id, title: s.title, ...(s.shots ? { shots: s.shots } : {}) }));
  const v = pickupView({ takes, scenes, ...(list ? { gens: list.gens, checks: list.checks } : {}), ...(cut ? { cut: cut as Timeline } : {}) });
  return new Map([...v.by].map(([src, t]) => [src, { ...(t.ids ? { ids: t.ids } : {}), ...(t.tags ? { tags: t.tags } : {}) }]));
}

const r6 = (x: number) => Math.round(x * 1e6) / 1e6;
export const framesOf = (cuts: number[], fps: number) => cuts.map((c) => Math.round(c * fps));
const sameFrames = (a: number[], b: number[], fps: number) => JSON.stringify(framesOf(a, fps)) === JSON.stringify(framesOf(b, fps));

interface CutFile { where: string; tl: Pick<Timeline, 'tracks'> }

/** Every cut on disk: the working cut, every version, every snapshot of the history (read only). */
export async function cutsOnDisk(film: FilmTarget): Promise<CutFile[]> {
  const out: CutFile[] = [];
  const read = async (f: string, where: string, gz = false) => {
    try {
      const buf = await fs.readFile(f);
      const j = JSON.parse((gz ? gunzipSync(buf) : buf).toString('utf8')) as Pick<Timeline, 'tracks'>;
      if (Array.isArray(j?.tracks)) out.push({ where, tl: j });
    } catch { /* none, or not a cut */ }
  };
  await read(path.join(film.dir, WORKING_REL), 'working');
  for (const v of await listVersions(film)) await read(path.join(film.dir, CUT_DIR, `${v}.json`), v);
  const states = await fs.readdir(path.join(film.dir, STATES_REL)).catch(() => [] as string[]);
  for (const n of states) if (/\.json\.gz$/.test(n)) await read(path.join(film.dir, STATES_REL, n), `state ${n.slice(0, 8)}`, true);
  return out;
}

/** The cut on screen: the working cut, else the newest version. */
export function currentOf(cuts: CutFile[]): CutFile | undefined {
  return cuts.find((c) => c.where === 'working') ?? [...cuts].reverse().find((c) => /^v\d+$/.test(c.where));
}

/** The take files a clip plays: its own and, for a processed copy, the take it was made from (absolute). */
function filesOf(film: FilmTarget, c: TimelineClip): string[] {
  return [c.src, c.madeFrom].map((s) => (s ? resolveSrc(film, s) : undefined)).filter((x): x is string => !!x);
}

/** What a recut would do, take by take, writing nothing. `only`: the takes to look at (their rel), for a test. */
export async function recutPlan(film: FilmTarget, o: { only?: string[]; log?: (r: RecutRow) => void; before?: (r: RecutRow) => Promise<void> } = {}): Promise<RecutRow[]> {
  const store = await readStore(film);
  const names = new Map((await findTakes(film)).map((t) => [t.rel, `${t.scene} · ${t.name}`]));
  const cuts = await cutsOnDisk(film);
  const cur = currentOf(cuts);
  // every clip of every cut, by the absolute take file it plays
  const laid = new Map<string, Set<string>>();
  const shown = new Map<string, RecutRow['inCut']>();
  for (const c of cuts) for (const t of c.tl.tracks ?? []) for (const k of t.clips ?? []) for (const f of filesOf(film, k)) {
    (laid.get(f) ?? laid.set(f, new Set()).get(f)!).add(clipRoot(k.id));
    if (c === cur) (shown.get(f) ?? shown.set(f, []).get(f)!).push({ track: t.id, id: k.id, label: k.label ?? '' });
  }
  const nums = await pageNumbers(film, cur?.tl);
  const rows: RecutRow[] = [];
  for (const [rel, kept] of Object.entries(store).sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }))) {
    if (o.only && !o.only.includes(rel)) continue;
    const abs = path.join(film.dir, rel);
    const base = { rel, name: names.get(rel) ?? rel, old: kept.cuts, seconds: kept.seconds, inCut: shown.get(abs) ?? [], laidIds: [...(laid.get(abs) ?? [])].sort() };
    const done = async (r: RecutRow) => { rows.push(r); await o.before?.(r); o.log?.(r); };
    const st = await fs.stat(abs).catch(() => undefined);
    if (!st) { await done({ ...base, state: 'missing' }); continue; }
    if (st.size !== kept.size || Math.floor(st.mtimeMs) !== kept.mtime) { await done({ ...base, state: 'stale' }); continue; }
    if (await handCuts(abs, kept.seconds)) { await done({ ...base, state: 'hand' }); continue; }
    const plan = await readTakePlan(film.dir, abs).catch(() => undefined);
    const m = await measureTake(abs);
    if (!m) { await done({ ...base, state: 'failed' }); continue; }
    const end = kept.seconds ?? m.seconds;
    // as the app's queue stores it: no cut in the take's last 0.2 s
    const next = takeCutsOf(m, plan, end).filter((c) => c < end - 0.2).map(r6);
    const num = nums.get(film.show(abs));
    await done({ ...base, fps: m.fps, next, ...(plan ? { planned: plan.shots } : {}), ...(num?.ids ? { ids: num.ids } : {}), ...(num?.tags ? { tags: num.tags } : {}), state: sameFrames(kept.cuts, next, m.fps) ? 'same' : 'change' });
  }
  return rows;
}

const stamp = (d = new Date()) => d.toISOString().replace(/\.\d+Z$/, '').replace(/:/g, '');
const BACKUP = /^shots\.json\.recut-(\d{4}-\d\d-\d\dT\d{6})\.bak$/;

/** The recut written: harness/shots.json copied to `shots.json.recut-<UTC time>.bak` beside it first, then only the
 *  changed takes' entries replaced (each only when the store still holds what the plan read). The store is read from
 *  disk again just before, so a take the app read meanwhile stays. */
export async function recutWrite(film: FilmTarget, rows: RecutRow[], now = new Date()): Promise<{ backup: string; written: string[]; skipped: string[] }> {
  const f = storeFile(film);
  const backup = path.join(path.dirname(f), `shots.json.recut-${stamp(now)}.bak`);
  await fs.copyFile(f, backup, (await import('node:fs')).constants.COPYFILE_EXCL);
  const store: Store = JSON.parse(await fs.readFile(f, 'utf8')) as Store;
  const written: string[] = [], skipped: string[] = [];
  for (const r of rows) {
    if (r.state !== 'change' || !r.next) continue;
    const kept = store[r.rel];
    if (!kept || JSON.stringify(kept.cuts) !== JSON.stringify(r.old)) { skipped.push(r.rel); continue; }
    // the reading the cut's clips were laid by stays with them (laid); recut again, the clips laid since go with the
    // reading they were laid by, the earlier ones keep theirs
    const before = new Set((kept.laid ?? []).flatMap((l) => l.clips));
    const fresh = r.laidIds.filter((id) => !before.has(id));
    const laid = [...(kept.laid ?? []), ...(fresh.length ? [{ cuts: kept.cuts, ...(r.ids ? { ids: r.ids } : {}), ...(r.tags ? { tags: r.tags } : {}), clips: fresh }] : [])];
    const e: Kept = { ...kept, cuts: r.next, v: NEW_ENGINE, ...(r.planned ? { planned: r.planned } : {}), ...(laid.length ? { laid } : {}) };
    if (!r.planned) delete e.planned;
    store[r.rel] = e;
    written.push(r.rel);
  }
  await writeStore(film, store);
  return { backup, written, skipped };
}

/** The newest recut backup put back as harness/shots.json (the file there now kept as `shots.json.undone-<time>.bak`). */
export async function recutUndo(film: FilmTarget, now = new Date()): Promise<{ restored?: string; kept?: string }> {
  const f = storeFile(film);
  const dir = path.dirname(f);
  const list = (await fs.readdir(dir).catch(() => [] as string[])).filter((n) => BACKUP.test(n)).sort();
  const last = list[list.length - 1];
  if (!last) return {};
  const kept = path.join(dir, `shots.json.undone-${stamp(now)}.bak`);
  await fs.copyFile(f, kept).catch(() => undefined);
  const store = JSON.parse(await fs.readFile(path.join(dir, last), 'utf8')) as Store;
  await writeStore(film, store);
  // the backup is used up: a second --undo goes one further back
  await fs.rename(path.join(dir, last), path.join(dir, last.replace(/\.bak$/, '.restored')));
  return { restored: path.join(dir, last), kept };
}

