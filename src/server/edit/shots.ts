// Every take of a film cut into its shots (13 Nov 2026, ASKS 16: "the cuts are already made").
// A take is one generation; the hard cuts inside it are found with ffmpeg's scene detector and kept in
// <film>/harness/shots.json, keyed by the file with its size and time, so a take is read once. The Edit page
// shows the timeline shot by shot and, under it, each scene's takes by shot.
import { readStands } from '@/components/shots/stands';
import { execFile } from 'node:child_process';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { FilmTarget } from '../actions/film';
import { readShotTags, shotTagsFor } from '@/components/edit/shotCols';
import { readVariedShots } from '@/components/edit/variedShots';
import { readUnder } from '@/components/edit/underShots';
import { countNote, shotCount, type ShotCount } from '@/components/edit/shotCount';
import { FFMPEG, probe } from './probe';
import { readTakeCutsNew } from './cutEngine';
import { chooseCuts, CUT_METHOD, isShort, parseScores, softOf, type FrameScores, type TakePlan, type Tiny } from './cutChoose';
import { readTakePlan } from './takePlan';
import type { TakeMade } from '@/components/edit/takeMade';
import type { TakePlace } from '@/components/edit/placeView';
import { childEnv } from '../childEnv';

export interface TakeShots {
  src: string;                  // "assets/films/<film>/…", the form the timeline's clips use
  scene: string;                // "S2"
  name: string;                 // "take 1", "row picture · take 1", "prompt length C · take 1"
  group?: string;               // the test's folder ("prompt-length"), absent for the scene's own takes
  seconds?: number;
  cuts?: number[];              // the seconds where a new shot starts (never 0); absent until read
  /** The scene's number of each shot, in order (ASKS 60): from the shots file of the take's own generation folder
   *  (`<generation>/<generation>-shots.json`, beside its `takes/`), only when the file lists as many shots as the take
   *  was cut into and they are not simply 1, 2, 3 … (a pick-up that redoes shot 5 is `[5]`). Absent: 1, 2, 3 ….
   *  When that file has none that fit, the previz take the take's `<G>-take<N>-sent.json` names (`layout.previz_take`,
   *  written by the kit's record_sent.py) gives them, if its shots fit. */
  ids?: number[];
  /** Each shot's own id ("1", "7a", "7b": a letter after the number is a shot added to that one), when one of them has a
   *  letter; two shots can then share a number (components/edit/shotCols.ts). Read every time, never kept. */
  tags?: string[];
  /** 'making': a variation Alma started (its folder has `variation.json` and no video yet; `src` is the folder). */
  state: 'ready' | 'waiting' | 'failed' | 'making';
  /** The take is a variation of another (ASKS 51): its folder's `variation.json`, as Alma wrote it. */
  variation?: TakeVariation;
  /** The file's modification time (ms): when the take landed, so the Edit page can tell a take newer than the cut's
   *  (components/edit/openAt.ts newTakes). */
  made?: number;
  /** Its cuts do not add up to its plan (cutChoose.ts, takePlan.ts): the shots found and planned, shown as one amber
   *  mark. Absent when they do, when no plan is known, or when the take's cuts were corrected by hand (cuts.json). */
  count?: ShotCount;
  /** The model and size the take was made with, added by GET …/shots; absent
   *  when nothing on record says. */
  madeBy?: TakeMade;
  /** The shot plan it was made from (its sent record's previz take or storyboard; '' when it names none), added by GET
   *  …/shots (server/films/read/takeMade.ts); absent without a record. */
  plan?: string;
  /** The scene's shot column each of its shots goes under, from `under.json` in the take's folder
   *  (components/edit/underShots.ts readUnder): a shot id ("2", "2b") or null. Read every time, as cuts.json is; the page
   *  uses it only when it has one entry a shot. Absent without the file. */
  under?: (string | null)[];
  /** The reading from before the take was recut, for the clips of the cut laid by it (recut.ts; components/edit/shots.ts
   *  clipTake), each with its shot numbers as tagsOf gives them. Absent for a take never recut or with hand cuts. */
  laid?: { cuts: number[]; ids?: number[]; tags?: string[]; clips: string[] }[];
  /** The placing engine's record of the take (placeRecord.ts viewOf), added by GET …/shots unless the engine is off
   *  for the film. */
  place?: TakePlace;
}

/** `<take folder>/variation.json`, written by Alma when she starts a variation of a take (recipes/edit.md). `from`:
 *  the source take's file as the chip gave it; `note`: the user's words; `failed`: why it could not be made; `copyOf`:
 *  the file of the take this one is a copy of (components/edit/pickupRows.ts); `shots`: the only shots it changed ("3",
 *  "4a", components/edit/variedShots.ts), absent when the whole take is varied. */
export interface TakeVariation { from: string; note: string; startedAt: string; failed?: string; copyOf?: string; shots?: string[] }

/** A `variation.json` read leniently: undefined unless it names a source. */
export function readVariation(v: unknown): TakeVariation | undefined {
  if (!v || typeof v !== 'object') return undefined;
  const x = v as Record<string, unknown>;
  const str = (k: string) => (typeof x[k] === 'string' ? (x[k] as string).trim() : '');
  const from = str('from');
  if (!from) return undefined;
  const failed = str('failed');
  // a copy of another take put here by hand (pick-up takes copied under their scene's take 1, so they
  // could be switched in before pick-ups were listed); the Takes view leaves it out when that take is listed itself
  const copyOf = str('copyOf');
  // the only shots it changed, as the Takes view names them; absent or none that reads: the whole take
  const shots = readVariedShots(x.shots);
  return { from, note: str('note'), startedAt: str('startedAt'), ...(failed ? { failed } : {}), ...(copyOf ? { copyOf } : {}), ...(shots ? { shots } : {}) };
}

/** A take as read: `v`, the reading's version (absent: an early reading by the hard cuts alone; 2, cutChoose.ts
 *  CUT_METHOD: ffmpeg's scene score with the soft cuts; 3, NEW_ENGINE: cutEngine.ts); `planned`, the shots
 *  its plan had when it was read. A take with fewer shots than its plan is read again once when it was read before the
 *  soft cuts or for another plan (readAgain). */
export interface Kept {
  size: number; mtime: number; seconds?: number; cuts: number[]; v?: number; planned?: number;
  /** Written only by the recut tool (recut.ts): the reading of before, with the ids (clipRoot) of the clips of the
   *  film's cuts laid by it. Those clips keep their shots by it (components/edit/shots.ts clipTake). */
  laid?: Laid[];
}
/** `ids`, `tags`: the shot numbers the page gave the take's shots by those cuts (its pick-up places, under.json, copies
 *  included), absent when they were 1, 2, 3 …. */
export interface Laid { cuts: number[]; ids?: number[]; tags?: string[]; clips: string[] }
export type Store = Record<string, Kept>;

/** The reading of cutEngine.ts: every take that lands is cut by it. A take stored before keeps its reading (and is read again, when readAgain says so, by the
 *  engine that read it) until the film is recut on purpose: `npm run take-cut:recut -- --film <slug>` (recut.ts). */
export const NEW_ENGINE = 3;
/** Which engine reads a take: the new one for a take that just landed (or a file that changed), and for a take it read
 *  already; the reading of before for a take stored before it, so the switch alone changes no stored take. */
export const readWith = (fresh: boolean, kept: Pick<Kept, 'v'> | undefined): 'new' | 'old' =>
  fresh || !kept || (kept.v ?? 0) >= NEW_ENGINE ? 'new' : 'old';

const ROOTS = ['generations', 'blocks', 'tests'];
// A pick-up's own letter after the scene number is lowercase ("FIX-S6b" is a pick-up of S6): it is not part of the scene.
const SCENE = /(?:^|[^A-Za-z0-9])(S\d+(?:\.\d+)?[A-Z]?)[a-z]?(?![A-Za-z0-9]|\.\d)/;
/** The scene a take folder belongs to, from its path under the film: the folder's own name first, then the path. */
export const sceneOfFolder = (rel: string[]): string | undefined => SCENE.exec(rel[rel.length - 1] ?? '')?.[1] ?? SCENE.exec(rel.join('/'))?.[1];

const g = globalThis as unknown as { __shots?: { busy: Map<string, Promise<void>>; stores: Map<string, Store>; failed: Set<string>; stamps?: Map<string, string> } };
type Mem = { busy: Map<string, Promise<void>>; stores: Map<string, Store>; failed: Set<string>; stamps?: Map<string, string> };
const mem: Mem = (g.__shots ??= { busy: new Map(), stores: new Map(), failed: new Set() });
const stamps = (mem.stamps ??= new Map());

export const storeFile = (film: FilmTarget) => path.join(film.dir, 'harness', 'shots.json');
const stampOf = (f: string): Promise<string> => fs.stat(f).then((st) => `${st.size}:${st.mtimeMs}`, () => 'none');

/** The film's store, kept in memory and read again when the file changed on disk (the recut tool,
 *  recut.ts, writes it while the app runs; the page's next look, within a minute, shows the new pieces). */
export async function readStore(film: FilmTarget): Promise<Store> {
  const f = storeFile(film);
  const stamp = await stampOf(f);
  const hit = mem.stores.get(film.slug);
  if (hit && stamps.get(film.slug) === stamp) return hit;
  let s: Store = {};
  try { s = JSON.parse(await fs.readFile(f, 'utf8')) as Store; } catch { /* none yet */ }
  mem.stores.set(film.slug, s);
  stamps.set(film.slug, stamp);
  return s;
}
export async function writeStore(film: FilmTarget, s: Store): Promise<void> {
  const f = storeFile(film);
  await fs.mkdir(path.dirname(f), { recursive: true });
  const tmp = `${f}.${process.pid}.${Math.random().toString(36).slice(2, 8)}.tmp`;
  await fs.writeFile(tmp, `${JSON.stringify(s, null, 1)}\n`);
  await fs.rename(tmp, f);
  mem.stores.set(film.slug, s);
  stamps.set(film.slug, await stampOf(f));
}

const words = (s: string) => s.replace(/[-_]+/g, ' ').trim();
const takeWords = (folder: string) => {
  const m = /^(.*?)[-_ ]?take[-_ ]?(\d+)$/i.exec(folder);
  if (!m) return words(folder);
  return { lead: words(m[1]), n: Number(m[2]) };
};

interface Found { abs: string; rel: string; scene: string; name: string; group?: string; variation?: TakeVariation; making?: boolean; tags?: string[]; under?: (string | null)[] }

const readTags = (file: string): Promise<string[] | undefined> =>
  fs.readFile(file, 'utf8').then((x) => readShotTags(JSON.parse(x) as unknown)).catch(() => undefined);
/** `<generation>/<generation>-shots.json`'s shot ids (components/edit/shotCols.ts readShotTags); undefined without one. */
export const shotTagsIn = (dir: string): Promise<string[] | undefined> => readTags(path.join(dir, `${path.basename(dir)}-shots.json`));

/** The shot ids of the previz take a take was made from: its folder's `*-sent.json` (record_sent.py) names it as
 *  `layout.previz_take`, a path in the film; that file lists the shots with their ids. Undefined when any is missing. */
async function sentTagsIn(film: FilmTarget, takeDir: string): Promise<string[] | undefined> {
  const names = await fs.readdir(takeDir).catch(() => [] as string[]);
  const sent = names.find((n) => /-sent\.json$/i.test(n) && !n.startsWith('.'));
  if (!sent) return undefined;
  const rec = await fs.readFile(path.join(takeDir, sent), 'utf8').then((x) => JSON.parse(x) as { layout?: { previz_take?: unknown } }).catch(() => undefined);
  const rel = rec?.layout?.previz_take;
  if (typeof rel !== 'string' || !rel.trim() || path.isAbsolute(rel) || rel.split(/[\\/]/).includes('..')) return undefined;
  return readTags(path.join(film.dir, rel));
}

/** A take's shot numbers and ids for its cuts: the generation's shots file (`tags`), else the previz take its sent
 *  record names, read only then. Nothing when neither fits the take's shots (left to right, as before). */
export async function tagsOf(film: FilmTarget, abs: string, fileTags: string[] | undefined, cuts: number[]): Promise<{ ids: number[]; tags?: string[] } | undefined> {
  const own = shotTagsFor([fileTags], cuts);
  if (own || (fileTags && fileTags.length === cuts.length + 1)) return own;
  return shotTagsFor([await sentTagsIn(film, path.dirname(abs))], cuts);
}

/** A recut take's readings of before, with the shot numbers the page gave them then (recut.ts keeps them); none with
 *  hand cuts (they win). */
function laidOf(kept: Kept, hand: boolean): TakeShots['laid'] {
  if (hand || !kept.laid?.length) return undefined;
  const ints = (x: unknown): x is number[] => Array.isArray(x) && x.every((n) => Number.isInteger(n));
  const strs = (x: unknown): x is string[] => Array.isArray(x) && x.every((n) => typeof n === 'string');
  const out = kept.laid.filter((l) => Array.isArray(l?.cuts) && strs(l?.clips)).map((l) => ({
    cuts: l.cuts, ...(ints(l.ids) ? { ids: l.ids } : {}), ...(strs(l.tags) ? { tags: l.tags } : {}), clips: l.clips,
  }));
  return out.length ? out : undefined;
}

/** The takes with a video file: <root>/…/<scene or pick-up>/takes/<take>/<file>.mp4; and a take folder with a
 *  `variation.json` and no video yet, a variation being made (`making`, `abs` is then the folder). */
export async function findTakes(film: FilmTarget): Promise<Found[]> {
  const out: Found[] = [];
  const walk = async (dir: string, depth: number): Promise<void> => {
    if (depth > 5) return;
    const ents = await fs.readdir(dir, { withFileTypes: true }).catch(() => []);
    for (const e of ents) {
      if (!e.isDirectory() && !e.isSymbolicLink()) continue;
      if (e.name.startsWith('.') || e.name.endsWith('.nosync')) continue;
      const p = path.join(dir, e.name);
      if (e.name !== 'takes') { await walk(p, depth + 1); continue; }
      const rel = path.relative(film.dir, dir).split(path.sep);
      // a pick-up's scene is its stands record's when it names one ("FIX-S34-reel" over S3 and S4 is no scene
      // "S34"; its record says S4), else its folder's
      const rec = await fs.readFile(path.join(dir, `${rel[rel.length - 1]}-stands.json`), 'utf8').then((x) => readStands(JSON.parse(x) as unknown)).catch(() => undefined);
      const scene = rec?.scene ?? sceneOfFolder(rel);
      if (!scene) continue;
      const tags = await shotTagsIn(dir);
      const group = rel[0] === 'tests' ? rel[1] : undefined;
      for (const t of await fs.readdir(p, { withFileTypes: true }).catch(() => [])) {
        if (!t.isDirectory()) continue;
        const names = await fs.readdir(path.join(p, t.name)).catch(() => [] as string[]);
        const files = names.filter((n) => /\.mp4$/i.test(n) && !n.startsWith('.'));
        const file = files.find((n) => /-480p\.mp4$/i.test(n)) ?? files[0];
        const variation = names.includes('variation.json')
          ? readVariation(await fs.readFile(path.join(p, t.name, 'variation.json'), 'utf8').then((x) => JSON.parse(x) as unknown).catch(() => undefined))
          : undefined;
        if (!file && !variation) continue;
        // which column of the film's take each shot goes under, read on every look as cuts.json is
        const under = file && names.includes('under.json')
          ? readUnder(await fs.readFile(path.join(p, t.name, 'under.json'), 'utf8').then((x) => JSON.parse(x) as unknown).catch(() => undefined))
          : undefined;
        const tw = takeWords(t.name);
        const lead = [group ? words(group) : rel[rel.length - 1] !== scene ? words(rel[rel.length - 1]) : '', typeof tw === 'string' ? '' : tw.lead].filter(Boolean).join(' ');
        const name = typeof tw === 'string' ? [lead, tw].filter(Boolean).join(' · ') : [lead, `take ${tw.n}`].filter(Boolean).join(' · ');
        const abs = file ? path.join(p, t.name, file) : path.join(p, t.name);
        out.push({ abs, rel: path.relative(film.dir, abs), scene, name, group, ...(variation ? { variation } : {}), ...(file ? {} : { making: true }), ...(tags ? { tags } : {}), ...(under ? { under } : {}) });
      }
    }
  };
  for (const r of ROOTS) await walk(path.join(film.dir, r), 0);
  return out;
}

/** Every frame's scene score (the hard cuts are those over cutChoose.ts THRESHOLD, as in the earlier reading). */
function scenes(abs: string): Promise<FrameScores | undefined> {
  return new Promise((resolve) => {
    execFile(FFMPEG, ['-hide_banner', '-nostats', '-i', abs, '-vf', "select='gte(scene,0)',metadata=print:file=-", '-an', '-f', 'null', '-'],
      { env: childEnv(), signal: AbortSignal.timeout(120000), maxBuffer: 32 << 20 }, (err, out) => {
        if (err) return resolve(undefined);
        const sc = parseScores(String(out));
        resolve(sc.t.length ? sc : undefined);
      });
  });
}

/** Every frame shrunk to 32 × 56 grey pixels, for the soft cuts (read only when a take has fewer shots than planned). */
const TINY = { w: 32, h: 56 };
function tinyFrames(abs: string): Promise<Tiny | undefined> {
  return new Promise((resolve) => {
    execFile(FFMPEG, ['-v', 'error', '-i', abs, '-vf', `scale=${TINY.w}:${TINY.h}:flags=area,format=gray`, '-an', '-f', 'rawvideo', '-'],
      { env: childEnv(), signal: AbortSignal.timeout(120000), maxBuffer: 256 << 20, encoding: 'buffer' }, (err, out) => {
        if (err || !out.length) return resolve(undefined);
        resolve({ ...TINY, data: new Uint8Array(out.buffer, out.byteOffset, out.length) });
      });
  });
}

/** A take's cuts: the hard ones and, when its plan wants more shots, the soft ones that fit (cutChoose.ts). */
export async function readTakeCuts(abs: string, plan: TakePlan | undefined, seconds: number | undefined): Promise<number[] | undefined> {
  const sc = await scenes(abs);
  if (!sc) return undefined;
  const tiny = isShort(sc, plan, seconds) ? await tinyFrames(abs) : undefined;
  return chooseCuts({ scores: sc, soft: tiny ? softOf(tiny, sc.t) : undefined, plan, seconds }).cuts;
}

interface Todo { abs: string; rel: string; size: number; mtime: number; plan?: TakePlan; hand: boolean; scene: string; name: string; seconds?: number; fresh: boolean }

/** A take that landed this long ago or less, read for the first time, is told to Alma when its count is off. */
const TELL_WITHIN_MS = 24 * 3600_000;

/** Alma is told, with her next message, of a take that landed with a count off its plan; the thread shows the line. */
async function tellAlma(film: FilmTarget, t: Todo, count: ShotCount): Promise<void> {
  const { line, note } = countNote(`${t.scene} · ${t.name}`, path.relative(film.dir, t.abs), count);
  // the film's Alma wherever she runs: in this server, or in her keeper (docs/keeper.md)
  const { alma } = await import('../claude/almas');
  alma(film.slug).tellNext(line, note);
}

/** One take at a time: a film with thirty takes must not start thirty ffmpegs. */
function queue(film: FilmTarget, todo: Todo[], done: () => void): void {
  if (mem.busy.has(film.slug) || !todo.length) return;
  const run = (async () => {
    let placed = false;
    for (const t of todo) {
      const pr = t.seconds === undefined ? await probe(t.abs) : undefined;
      const end = t.seconds ?? pr?.duration;
      // a take that just landed: the new engine; a take stored before it, read again: the engine that read it
      const engine = readWith(t.fresh, (await readStore(film))[t.rel]);
      const cuts = await (engine === 'new' ? readTakeCutsNew : readTakeCuts)(t.abs, t.hand ? undefined : t.plan, end);
      if (!cuts) { mem.failed.add(`${film.slug}:${t.rel}:${t.mtime}`); continue; }
      // the store as it is now on disk (the recut tool may have written it meanwhile), with this one take changed
      const store = await readStore(film);
      store[t.rel] = { size: t.size, mtime: t.mtime, seconds: end, cuts: end ? cuts.filter((c) => c < end - 0.2) : cuts, v: engine === 'new' ? NEW_ENGINE : CUT_METHOD, ...(t.plan ? { planned: t.plan.shots } : {}) };
      await writeStore(film, store).catch(() => undefined);
      // a take that just landed with its count off its plan: Alma is told (not a hand-corrected one, not one read again)
      const count = t.hand ? undefined : shotCount(store[t.rel].cuts, t.plan);
      if (count && t.fresh && Date.now() - t.mtime < TELL_WITHIN_MS) await tellAlma(film, t, count).catch(() => undefined);
      // a take that just landed, now cut: the placing engine files its pieces, unless it is off for the film
      // (placeRun.ts)
      if (t.fresh) placed = true;
    }
    if (placed) void import('./placeRun').then((m) => m.kickPlacing(film)).catch(() => undefined);
  })().finally(() => { mem.busy.delete(film.slug); done(); });
  mem.busy.set(film.slug, run);
}

/** A take's cuts as corrected by hand (when the detector misses a cut or finds a false one): `cuts.json` in the
 *  take's folder, `{"cuts":[2.375,4.042,8]}` or the bare list, in seconds. Read leniently: the numbers inside the take,
 *  in order, once each; undefined when the file is absent or holds no list. An empty list says the take has no cut. */
export function readCuts(v: unknown, seconds?: number): number[] | undefined {
  const list = Array.isArray(v) ? v : v && typeof v === 'object' && Array.isArray((v as { cuts?: unknown }).cuts) ? (v as { cuts: unknown[] }).cuts : undefined;
  if (!list) return undefined;
  const ok = list.filter((x): x is number => typeof x === 'number' && Number.isFinite(x) && x > 0.2 && (seconds === undefined || x < seconds - 0.2));
  return [...new Set(ok.map((x) => Math.round(x * 1e6) / 1e6))].sort((x, y) => x - y);
}
/** The take's hand-corrected cuts (cuts.json), undefined without them. */
export const handCuts = async (abs: string, seconds?: number): Promise<number[] | undefined> =>
  readCuts(await fs.readFile(path.join(path.dirname(abs), 'cuts.json'), 'utf8').then((x) => JSON.parse(x) as unknown).catch(() => undefined), seconds);

/** Read again with the soft cuts (once): a take with fewer shots than its plan, read before them or for another plan.
 *  A reading of the new engine (NEW_ENGINE) has them too: read again only for another plan. */
export const readAgain = (kept: Kept, plan: TakePlan | undefined): boolean =>
  !!plan && kept.cuts.length + 1 < plan.shots && ((kept.v ?? 0) < CUT_METHOD || kept.planned !== plan.shots);

/** The film's takes with their shots; takes not read yet are queued and come back as "waiting". */
export async function filmShots(film: FilmTarget, onDone: () => void = () => undefined, o: { queue?: boolean } = {}): Promise<{ takes: TakeShots[]; waiting: number }> {
  const [found, store] = await Promise.all([findTakes(film), readStore(film)]);
  const todo: Todo[] = [];
  const takes: TakeShots[] = [];
  for (const t of found) {
    const v = t.variation ? { variation: t.variation } : {};
    // a variation still being made (or that could not be made): its folder, no shots
    if (t.making) { takes.push({ src: film.show(t.abs), scene: t.scene, name: t.name, group: t.group, ...v, state: 'making' }); continue; }
    const st = await fs.stat(t.abs).catch(() => undefined);
    if (!st) continue;
    const mtime = Math.floor(st.mtimeMs);
    const kept = store[t.rel];
    const base = { src: film.show(t.abs), scene: t.scene, name: t.name, group: t.group, ...v, made: mtime, ...(t.under ? { under: t.under } : {}) };
    const same = !!kept && kept.size === st.size && kept.mtime === mtime;
    // its cuts corrected by hand win: never read again, never marked
    const hand = await handCuts(t.abs, same ? kept!.seconds : undefined);
    const plan = hand ? undefined : await readTakePlan(film.dir, t.abs).catch(() => undefined);
    const item = { abs: t.abs, rel: t.rel, size: st.size, mtime, plan, hand: !!hand, scene: t.scene, name: t.name };
    if (same) {
      const cuts = hand ?? kept!.cuts;
      const tg = await tagsOf(film, t.abs, t.tags, cuts);
      const count = hand ? undefined : shotCount(cuts, plan);
      const laid = laidOf(kept!, !!hand);
      takes.push({ ...base, seconds: kept!.seconds, cuts, ...(tg ?? {}), ...(count ? { count } : {}), ...(laid ? { laid } : {}), state: 'ready' });
      // read before the soft cuts, and fewer shots than planned: read again once, its shots shown meanwhile
      if (!hand && readAgain(kept!, plan) && !mem.failed.has(`${film.slug}:${t.rel}:${mtime}`)) todo.push({ ...item, seconds: kept!.seconds, fresh: false });
      continue;
    }
    if (mem.failed.has(`${film.slug}:${t.rel}:${mtime}`)) { takes.push({ ...base, state: 'failed' }); continue; }
    takes.push({ ...base, state: 'waiting' });
    todo.push({ ...item, fresh: true });
  }
  // (`queue: false`: read only, as the recut tool reads the takes; nothing is cut or written)
  if (o.queue !== false) queue(film, todo, onDone);
  takes.sort((a, b) => a.scene.localeCompare(b.scene, undefined, { numeric: true }) || a.name.localeCompare(b.name, undefined, { numeric: true }));
  return { takes, waiting: todo.length };
}

/** The shots already found, by clip src, without starting any reading (the master render counts its shots the way
 *  the Edit page shows them: components/edit/shots.ts shotTimeline). A take changed since it was read is left out. */
export async function storedShots(film: FilmTarget): Promise<Map<string, TakeShots>> {
  const store = await readStore(film);
  const out = new Map<string, TakeShots>();
  for (const [rel, kept] of Object.entries(store)) {
    const abs = path.join(film.dir, rel);
    const st = await fs.stat(abs).catch(() => undefined);
    if (!st || st.size !== kept.size || Math.floor(st.mtimeMs) !== kept.mtime) continue;
    const src = film.show(abs);
    // <generation>/takes/<take>/<file>: the generation's shots file numbers the shots, as filmShots does
    const parts = rel.split(/[\\/]/);
    const hand = await handCuts(abs, kept.seconds);
    const cuts = hand ?? kept.cuts;
    const inTakes = parts.length >= 4 && parts[parts.length - 3] === 'takes';
    const fileTags = inTakes ? await shotTagsIn(path.join(film.dir, ...parts.slice(0, -3))) : undefined;
    const tg = inTakes ? await tagsOf(film, abs, fileTags, cuts) : undefined;
    // a recut take's clips laid before it keep their shots in the render's count too (components/edit/shots.ts clipTake)
    const laid = laidOf(kept, !!hand);
    out.set(src, { src, scene: '', name: '', seconds: kept.seconds, cuts, ...(tg ?? {}), ...(laid ? { laid } : {}), state: 'ready' });
  }
  return out;
}
