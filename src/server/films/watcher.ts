// Watches a film's folder (and the film repo's taste.md) and rebuilds its FilmState on every change,
// so the state route's SSE can push it. Media contents are never read: only names and sizes.
// One native recursive watch per film (fs.watch, FSEvents on macOS): no scan of the folder to start it and nothing to
// walk to close it. Before, this was chokidar, one watch per folder (230 to 690 per film): its start scanned
// 18 to 64 thousand files and its close froze the whole server 0.7 to 1.7 s per switch of film (8.6 s for four at once).
// A watch stays open for IDLE_MS after its last page leaves, so a quick switch back finds it (and the state it keeps
// valid, state.ts) still there; at most MAX_WATCHES stay open, the longest idle closes first.
import { promises as fsp, realpathSync, statSync, watch, type FSWatcher } from 'node:fs';
import path from 'node:path';
import { harnessConfig } from '../config';
import { findFilm, refreshReleasing } from './registry';
import { LEFT_REL } from '@/components/edit/left';
import { RELEASE_REL } from '@/components/release/file';
import { FULL_PICTURE_RE, SETTLE_MS } from '@/components/edit/fullsize';
import { lostRun } from './read/renderRun';
import { filmRefStale, getFilmState, invalidateFilmState, markWatched, onFilmRefChanged, type FilmStateX, type StateDeps } from './state';
import type { FilmRefX } from './registry';

type Listener = (state: FilmStateX) => void;

interface FilmWatch {
  root: string;
  /** The folder's identity when the watch opened (device and inode): a drive unmounted and mounted again gives another. */
  ino?: string;
  taste: string;
  handles: FSWatcher[];
  listeners: Set<Listener>;
  since: number;                                  // when the watch began
  idleSince?: number;                             // when its last page left
  idleTimer?: ReturnType<typeof setTimeout>;
  retry?: ReturnType<typeof setTimeout>;
  timer?: ReturnType<typeof setTimeout>;
  /** One more look once a full-size picture that changed has rested. */
  settle?: ReturnType<typeof setTimeout>;
  fire?: () => void;
  /** Stops trusting the watch and opens it again in a while (the drive went away, or the folder did). */
  broken?: () => void;
  deps?: StateDeps;                               // tests only: how the state is found and built
  /** A change in the files the sidebar's group is read from (the release file, What's next's ticks) since the last
   *  rebuild: the registry reads them again first (registry.ts refreshReleasing), so Alma's own write moves the film. */
  group?: boolean;
}

/** The files whose change can move a delivered film between the sidebar's groups. */
const GROUP_FILES = new Set([path.normalize(LEFT_REL), path.normalize(RELEASE_REL)]);

/** For tests: how a film is found and its state built (the registry and the folder otherwise). */
export interface WatchOpts { find?: (slug: string) => Promise<FilmRefX | undefined>; state?: StateDeps }

/** How long a film's watch stays open after its last page left. */
export const IDLE_MS = Number(process.env.HARNESS_WATCH_IDLE_MS || 10 * 60_000);
/** At most this many films are watched at once (pages open on more keep theirs; only idle ones are closed). */
export const MAX_WATCHES = 4;
/** A watch younger than this is never closed to make room: it was opened for a page that is about to subscribe (else
 *  a fifth film's watch was closed as soon as it opened, and its subscription reopened it in a loop that froze the
 *  server). Pages keep theirs, so more than MAX_WATCHES can be open while pages need them. */
export const GRACE_MS = Number(process.env.HARNESS_WATCH_GRACE_MS || 15_000);
/** How often every watch is looked over: the folder still there and the same (a drive unmounted gives no event), the
 *  registry's part of the state (status, stage: from folders the watch does not see), and the cap. */
export const CHECK_MS = Number(process.env.HARNESS_WATCH_CHECK_MS || 60_000);
/** How long after a folder went away its watch is tried again. */
const RETRY_MS = Number(process.env.HARNESS_WATCH_RETRY_MS || 5_000);

// survive Next.js dev reloads: one watcher per film per process
const g = globalThis as unknown as { __filmWatches2?: Map<string, FilmWatch>; __filmWatchesOpening?: Map<string, Promise<FilmWatch | undefined>> };
const watches = (g.__filmWatches2 ??= new Map());
const opening = (g.__filmWatchesOpening ??= new Map());

/** Rebuilds the film's state after a burst of changes and hands it to every page that listens. */
function makeFire(slug: string, fw: FilmWatch): () => void {
  return () => {
    // the state is out of date from the first event of a burst (a page that asks now gets a fresh one)
    invalidateFilmState(slug);
    clearTimeout(fw.timer);
    fw.timer = setTimeout(async () => {
      if (fw.group) { fw.group = false; await refreshReleasing(slug).catch(() => false); }
      invalidateFilmState(slug);
      if (!fw.listeners.size) return;   // an idle watch only keeps the state honest; the next page builds it
      const state = await getFilmState(slug, fw.deps).catch(() => undefined);
      if (state) for (const l of fw.listeners) l(state);
    }, 500);
  };
}

// A dev reload brings new reader code, but a watch made before it kept rebuilding with the old code for as long
// as a page stayed open (13 Nov 2026: a new field never reached the pages). Each load of this file takes the
// watches over: they rebuild with the code of this load.
for (const [slug, fw] of watches) {
  fw.fire = makeFire(slug, fw);
  openHandles(slug, fw);
}
// the chokidar watches of the earlier code (a dev server running across the change) are closed
{
  const old = (globalThis as unknown as { __filmWatches?: Map<string, { watcher?: { close: () => Promise<void> } }> }).__filmWatches;
  if (old) {
    for (const [slug, fw] of old) { void fw.watcher?.close().catch(() => undefined); markWatched(slug, false); }
    old.clear();
  }
}

// scratch, caches, frame dumps and Blender autosaves change often and mean nothing to the pages; the working cut's
// snapshots (harness/cut-states/, one per step, working.ts) neither: the history file beside them says the same. The
// Mac's own files (.DS_Store, AppleDouble ._*) are kept in sync with JUNK in studio/tools/blender/model.py
const IGNORED = /(\.nosync|__pycache__|\.DS_Store|\/\._[^/]*$|\.blend1$|\.lock$|\.tmp$|\/harness\/cut-states(\/|$)|\/(fr|frames[^/]*|[^/]*-frames|compare|segs[^/]*)(\/|$))/;
/** Changes deeper than this many folders below the film's folder are not looked at (as chokidar's depth 6 did). */
const DEPTH = 6;

/** A full-size picture (a take's "…-1080p.mp4", an upscaled cut) is taken only once nothing has been written to it for
 *  SETTLE_MS (server/edit/fullsize.ts;). A file being written gives an event when it is made and
 *  one when it is closed, none in between, so the rebuild after the last one comes too soon for it: the film is looked
 *  at once more after SETTLE_MS (one look per burst, nothing on an interval), and the open pages then take the file. */
export const SETTLE_LOOK_MS = SETTLE_MS + 300;
/** True when a change at `rel` is a full-size picture: the film is looked at again once it has rested. */
export const settles = (rel: string): boolean => FULL_PICTURE_RE.test(rel);

/** True when a change at `rel` (relative to the film's folder) should rebuild the state. */
export function counts(root: string, rel: string): boolean {
  if (rel.split(path.sep).length > DEPTH + 1) return false;
  return !IGNORED.test(path.join(root, rel));
}

/** Opens (again) the native watches of a film: its folder, recursively, and the repo folder for taste.md. */
function openHandles(slug: string, fw: FilmWatch): void {
  for (const h of fw.handles) { try { h.close(); } catch { /* closed */ } }
  fw.handles = [];
  const fire = (): void => fw.fire?.();
  const onError = (): void => {
    // the drive went away, or the folder did: stop trusting the state, and look again in a while if a page waits
    for (const h of fw.handles) { try { h.close(); } catch { /* closed */ } }
    fw.handles = [];
    markWatched(slug, false);
    invalidateFilmState(slug);
    clearTimeout(fw.retry);
    fw.retry = setTimeout(() => {
      if (watches.get(slug) !== fw) return;
      fw.since = Date.now();
      openHandles(slug, fw);
      if (fw.handles.length) { markWatched(slug, true); fire(); }
    }, RETRY_MS);
    fw.retry.unref?.();
  };
  fw.broken = onError;
  try {
    const h = watch(fw.root, { recursive: true, persistent: false }, (_ev, name) => {
      if (name != null && GROUP_FILES.has(path.normalize(String(name)))) fw.group = true;
      if (name == null || counts(fw.root, String(name))) fire();
      if (name != null && settles(String(name)) && counts(fw.root, String(name))) {
        clearTimeout(fw.settle);
        fw.settle = setTimeout(fire, SETTLE_LOOK_MS);
        fw.settle.unref?.();
      }
    });
    h.on('error', onError);
    fw.handles.push(h);
  } catch {
    return onError();
  }
  fw.ino = inoOf(fw.root);
  try {
    const base = path.basename(fw.taste);
    const h = watch(path.dirname(fw.taste), { persistent: false }, (_ev, name) => {
      if (name == null || String(name) === base) fire();
    });
    h.on('error', () => undefined);
    fw.handles.push(h);
  } catch { /* no repo folder: taste.md is not watched */ }
}

function closeWatch(slug: string): void {
  const fw = watches.get(slug);
  if (!fw) return;
  watches.delete(slug);
  clearTimeout(fw.timer);
  clearTimeout(fw.settle);
  clearTimeout(fw.idleTimer);
  clearTimeout(fw.retry);
  markWatched(slug, false);
  for (const h of fw.handles) { try { h.close(); } catch { /* closed */ } }
  fw.handles = [];
}

/** The folder's device and inode ("" when it is not there). */
function inoOf(dir: string): string {
  try { const st = statSync(dir); return `${st.dev}:${st.ino}`; } catch { return ''; }
}

/** Closes the longest idle watches while more than MAX_WATCHES are open; never one with a page, nor one just opened. */
function trimWatches(): void {
  const now = Date.now();
  while (watches.size > MAX_WATCHES) {
    let old: string | undefined;
    let oldIdle = Infinity;
    for (const [slug, fw] of watches) if (!fw.listeners.size && now - fw.since >= GRACE_MS && fw.idleSince !== undefined && fw.idleSince < oldIdle) { old = slug; oldIdle = fw.idleSince; }
    if (!old) return;
    closeWatch(old);
  }
}

/** Starts watching the film's folder (or finds the watch open). The state route calls it before it reads the state, so
 *  the state it builds is newer than the watch and is trusted from then on. */
export function watchFilm(slug: string, opts: WatchOpts = {}): Promise<FilmWatch | undefined> {
  const w = watches.get(slug);
  if (w) return Promise.resolve(w);
  let p = opening.get(slug);
  if (p) return p;
  p = (async () => {
    const film = await (opts.find ?? findFilm)(slug);
    if (!film || !film.repo) return undefined;
    let root: string;
    try {
      root = realpathSync(film.folder); // through the assets link to the drive
    } catch {
      return undefined;
    }
    const again = watches.get(slug);
    if (again) return again;
    const taste = path.join(film.repo || harnessConfig().filmRepo, 'taste.md');
    const fw: FilmWatch = { root, taste, handles: [], listeners: new Set(), since: Date.now(), deps: opts.state };
    fw.fire = makeFire(slug, fw);
    openHandles(slug, fw);
    if (!fw.handles.length) return undefined;
    watches.set(slug, fw);
    // from here on the state is kept fresh by events; a state built before this was seen by no one and is dropped
    markWatched(slug, true);
    // a new watch counts as idle until a page subscribes (watchFilm alone, then the page went away)
    fw.idleSince = Date.now();
    armIdle(slug, fw);
    trimWatches();
    return fw;
  })().finally(() => opening.delete(slug));
  opening.set(slug, p);
  return p;
}

function armIdle(slug: string, fw: FilmWatch): void {
  clearTimeout(fw.idleTimer);
  fw.idleTimer = setTimeout(() => { if (watches.get(slug) === fw && !fw.listeners.size) closeWatch(slug); }, IDLE_MS);
  fw.idleTimer.unref?.();
}

/** Calls `fn` with the rebuilt state after each burst of changes; returns the unsubscribe. */
export async function subscribeFilm(slug: string, fn: Listener, opts: WatchOpts = {}): Promise<(() => void) | undefined> {
  let fw = await watchFilm(slug, opts);
  // closed meanwhile (the folder went away): open it again, a few times at most and letting the server breathe between
  for (let tries = 0; fw && watches.get(slug) !== fw; tries++) {
    if (tries >= 3) return undefined;
    await new Promise((r) => setTimeout(r, 50 * (tries + 1)));
    fw = await watchFilm(slug, opts);
  }
  if (!fw) return undefined;
  fw.listeners.add(fn);
  fw.idleSince = undefined;
  clearTimeout(fw.idleTimer);
  return () => {
    fw.listeners.delete(fn);
    if (!fw.listeners.size && watches.get(slug) === fw) {
      // kept open a while: a quick switch back finds the watch and its state
      fw.idleSince = Date.now();
      armIdle(slug, fw);
      trimWatches();
    }
  };
}

/** How often the state of a film no watch follows (a film with no repo, a folder whose watch would not open) is built
 *  again for a page that follows it. */
export const POLL_MS = Number(process.env.HARNESS_STATE_POLL_MS || 10_000);

/** As subscribeFilm, for a page's stream: when the film cannot be watched, its state is built again every POLL_MS and
 *  handed on when its stamp moved from the last one handed (`since`: the page's; the same content keeps its stamp,
 *  state.ts), and the watch is tried again each time.
 *  Before, such a film's stream sent only pings, which kept the page from its own poll: a change on disk never
 *  reached an open page. Returns the stop. */
export async function followFilm(slug: string, fn: Listener, opts: WatchOpts = {}, since?: string): Promise<() => void> {
  const un = await subscribeFilm(slug, fn, opts);
  if (un) return un;
  let stop: (() => void) | undefined;
  let stopped = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let last = since;
  const tick = async (): Promise<void> => {
    if (stopped) return;
    const sub = await subscribeFilm(slug, fn, opts).catch(() => undefined);
    if (stopped) return sub?.();
    const s = await getFilmState(slug, opts.state).catch(() => undefined);
    if (stopped) return sub?.();
    // (with the watch open now, a change since the last look is handed on here; the watch tells of the ones after)
    if (s && s.updatedAt !== last) { last = s.updatedAt; fn(s); }
    if (sub) { stop = sub; return; }
    timer = setTimeout(() => void tick(), POLL_MS);
  };
  timer = setTimeout(() => void tick(), POLL_MS);
  return () => { stopped = true; clearTimeout(timer); stop?.(); };
}

/** After the harness itself changed something the watcher does not see (harness/answers.json): drop the cached
 *  state and, when a page is listening, push the rebuilt one. */
export function pokeFilm(slug: string): void {
  invalidateFilmState(slug);
  watches.get(slug)?.fire?.();
}

/** Looks every watch over (every CHECK_MS): a folder gone or replaced (a drive unmounted, then mounted again: FSEvents
 *  may say nothing) is not trusted and is opened again; a page's state whose registry part changed (a delivery in the
 *  final cuts, a new stage folder: the registry refreshes once a minute, the watch does not see them) is rebuilt and
 *  pushed, and so is one that shows a Blender take as rendering whose run is gone; and the cap is kept. */
export async function checkWatches(): Promise<void> {
  for (const [slug, fw] of [...watches]) {
    if (watches.get(slug) !== fw) continue;
    if (fw.handles.length) {
      // async, so a drive that hangs holds up nothing else
      const now = await fsp.stat(fw.root).then((st) => `${st.dev}:${st.ino}`, () => '');
      if (watches.get(slug) !== fw) continue;
      if (!now || now !== fw.ino) { fw.broken?.(); continue; }
    }
    if (!fw.listeners.size) continue;
    const gone = async (): Promise<boolean> => { const s = await getFilmState(slug, fw.deps); return !!s && lostRun(s); };
    if (await filmRefStale(slug, fw.deps).catch(() => false) || await gone().catch(() => false)) fw.fire?.();
  }
  trimWatches();
}
{
  const gc = globalThis as unknown as { __filmWatchCheck?: ReturnType<typeof setInterval>; __filmRefOff?: () => void };
  // a read that found the registry's part changed dropped the state: the pages get the rebuilt one
  gc.__filmRefOff?.();
  gc.__filmRefOff = onFilmRefChanged((slug) => { const fw = watches.get(slug); if (fw?.listeners.size) fw.fire?.(); });
  clearInterval(gc.__filmWatchCheck);
  gc.__filmWatchCheck = setInterval(() => { void checkWatches().catch(() => undefined); }, CHECK_MS);
  gc.__filmWatchCheck.unref?.();
}

/** For tests and the timing script: which films are watched, and closing every watch. */
export const filmWatches = { open: (): string[] => [...watches.keys()], closeAll: (): void => { for (const s of [...watches.keys()]) closeWatch(s); } };
