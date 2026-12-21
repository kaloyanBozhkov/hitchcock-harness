// Optional places: folders the app lists but can do without (the final-cuts folders, which HARNESS_FINAL_CUTS may put
// on a synced or network drive). A macOS privacy block or a stuck sync makes a listing there hang for ever, which once
// held GET /api/films for ~50 s at a time: a 4 s `ls` of the root, then a 5 s `find` per delivered film, one after
// another, again on every rebuild of the registry. So, per place:
// - a request waits at most ASK_MS (1 s) for it; on no answer the call returns "not available" at once and the place
//   is marked "not answering";
// - while it is, requests do not try it at all (instant "not available"); one background check at a time lists the
//   place's root again, after 15 s, 30 s, 1 min, 2 min, then every 5 min, with a longer bound (PROBE_MS: nobody waits
//   on it, and a slow-but-alive synced folder can answer); the first answer puts the place back to normal;
// - calls to one place run one after another, so at most one child can hang there; a child that times out is sent
//   SIGTERM to its whole process group (find's `-exec stat` too), SIGKILL 2 s later if still there, and until it has
//   really exited no new child is started for that place (they cannot pile up, even if one ignores both);
// - each change of state is logged once, and `notAnswering()` names the places for the sidebar's foot.
// The studio folder with the films' own folders is not an optional place: it is read with plain fs calls as before.
import { spawn, type ChildProcess } from 'node:child_process';
import path from 'node:path';
import { harnessConfig } from '../config';
import { childEnv } from '../childEnv';

/** How long a request waits for an optional place. A listing whose metadata is on the Mac answers in a few ms (a
 *  synced final-cuts root of 20 folders: ~5 ms), so 1 s is far above a healthy answer and below what reads as a stalled
 *  page; a place that is only slow is caught by the background check, which waits longer. */
export const ASK_MS = Number(process.env.HARNESS_OPTIONAL_MS || 1000);
/** The background check's bound. */
export const PROBE_MS = Number(process.env.HARNESS_OPTIONAL_PROBE_MS || 10_000);
/** Waits between background checks while a place does not answer; the last one repeats. */
export const BACKOFF_MS: number[] = process.env.HARNESS_OPTIONAL_BACKOFF_MS
  ? process.env.HARNESS_OPTIONAL_BACKOFF_MS.split(',').map(Number)
  : [15_000, 30_000, 60_000, 120_000, 300_000];
const KILL_GRACE_MS = 2000;
const MAX_OUT = 4 << 20;

export interface RunResult {
  out?: string;        // stdout (also on a non-zero exit: find reports unreadable files and still lists the rest)
  err?: boolean;       // the command ran and failed (the place answered)
  timedOut?: boolean;  // no answer in time: the place is now "not answering"
  skipped?: boolean;   // not tried: the place is "not answering"
}

interface Place {
  key: string;
  label?: string;           // registered places only: they are the ones named in the app
  down: boolean;
  since?: number;
  fails: number;
  hung?: ChildProcess;      // a child that timed out and has not exited yet
  probe?: NodeJS.Timeout;
  probing: boolean;
  queue: Promise<unknown>;
}

interface Deps { spawn: typeof spawn; log: (line: string) => void }
type Listener = (label: string, down: boolean) => void;
interface Store { places: Map<string, Place>; roots: Map<string, string>; listeners: Set<Listener>; deps: Deps; defaults: boolean }

// on globalThis: every route bundle that loads this module sees the same places
const G = globalThis as unknown as { __harnessOptional?: Store };
const S: Store = (G.__harnessOptional ??= {
  places: new Map(),
  roots: new Map(),
  listeners: new Set(),
  deps: { spawn, log: (l) => console.log(`[harness] ${l}`) },
  defaults: false,
});

/** Tests: a stand-in spawn (a script that sleeps) and log. */
export function setOptionalDeps(d: Partial<Deps>): void {
  Object.assign(S.deps, d);
}

/** Tests: forget every place and its timers (children still alive are left to their kill timers). */
export function resetOptional(): void {
  for (const p of S.places.values()) clearTimeout(p.probe);
  S.places.clear();
}

/** Names an optional place: every path below `root` shares its state and its one child. */
export function registerPlace(root: string, label: string): void {
  S.roots.set(path.resolve(root), label);
}

/** The words a final-cuts root is named by in the app. */
export function finalCutsLabel(root: string, driveRoot: string): string {
  if (driveRoot && root.startsWith(driveRoot + '/')) return 'final cuts in the studio';
  return `final cuts (${path.basename(path.dirname(root)) || root})`;
}

/** The final cuts, from the app's config, once (the registry registers its own config's roots too). */
function ensureDefaults(): void {
  if (S.defaults) return;
  S.defaults = true;
  try {
    const cfg = harnessConfig();
    for (const r of cfg.finalCuts) if (!S.roots.has(path.resolve(r))) registerPlace(r, finalCutsLabel(r, cfg.driveRoot));
  } catch {
    // no config: places are keyed by their own paths
  }
}

const within = (p: string, root: string): boolean => p === root || p.startsWith(root.endsWith(path.sep) ? root : root + path.sep);

/** The registered root that holds `p` (the longest), else undefined. */
function rootOf(p: string): string | undefined {
  ensureDefaults();
  const abs = path.resolve(p);
  let best: string | undefined;
  for (const r of S.roots.keys()) if (within(abs, r) && (!best || r.length > best.length)) best = r;
  return best;
}

function placeOf(p: string): Place {
  const key = rootOf(p) ?? path.resolve(p);
  let pl = S.places.get(key);
  if (!pl) {
    pl = { key, label: S.roots.get(key), down: false, fails: 0, probing: false, queue: Promise.resolve() };
    S.places.set(key, pl);
  }
  return pl;
}

/** True while the registered place holding `p` is not answering (requests skip it). */
export function placeDown(p: string): boolean {
  const r = rootOf(p);
  const pl = r ? S.places.get(r) : undefined;
  return !!pl && (pl.down || !!pl.hung);
}

/** A read elsewhere (the media route's own fs calls) got no answer inside a registered place: mark it down. */
export function reportNoAnswer(p: string, ms: number): void {
  const r = rootOf(p);
  if (r) markDown(placeOf(r), ms);
}

/** The registered places not answering now, by their names ("final cuts in the studio"). */
export function notAnswering(): string[] {
  return [...S.places.values()].filter((p) => p.label && (p.down || p.hung)).map((p) => p.label!);
}

export function onPlaceChange(fn: Listener): () => void {
  S.listeners.add(fn);
  return () => S.listeners.delete(fn);
}

const nameOf = (pl: Place): string => pl.label ?? pl.key;
const secs = (ms: number): string => (ms % 60_000 === 0 && ms >= 60_000 ? `${ms / 60_000} min` : `${Math.round(ms / 100) / 10} s`);

function tell(pl: Place): void {
  for (const fn of S.listeners) {
    try {
      fn(nameOf(pl), pl.down);
    } catch {
      // a listener's problem is its own
    }
  }
}

function markDown(pl: Place, ms: number): void {
  pl.fails++;
  const wait = BACKOFF_MS[Math.min(pl.fails - 1, BACKOFF_MS.length - 1)];
  if (!pl.down) {
    pl.down = true;
    pl.since = Date.now();
    S.deps.log(`${nameOf(pl)} not answering (no answer within ${secs(ms)}; the folder may be waiting on a macOS permission prompt): requests skip it, checked again in the background, first in ${secs(wait)}`);
    tell(pl);
  }
  schedule(pl, wait);
}

function markUp(pl: Place): void {
  const was = pl.down;
  pl.down = false;
  pl.fails = 0;
  clearTimeout(pl.probe);
  pl.probe = undefined;
  if (was) {
    S.deps.log(`${nameOf(pl)} answering again (after ${secs(Math.round((Date.now() - (pl.since ?? Date.now())) / 1000) * 1000)})`);
    tell(pl);
  }
}

function schedule(pl: Place, wait: number): void {
  clearTimeout(pl.probe);
  pl.probe = setTimeout(() => void probe(pl), wait);
  pl.probe.unref?.();
}

/** The one background check of a place: list its root again, with the longer bound. */
async function probe(pl: Place): Promise<void> {
  pl.probe = undefined;
  if (pl.probing || !pl.down) return;
  if (pl.hung) {
    // the child that timed out is still there (even after SIGKILL): start nothing new beside it
    pl.fails++;
    schedule(pl, BACKOFF_MS[Math.min(pl.fails - 1, BACKOFF_MS.length - 1)]);
    return;
  }
  pl.probing = true;
  try {
    const r = await spawnBounded(pl, '/bin/ls', ['-1p', pl.key], {}, PROBE_MS);
    if (!r.timedOut) markUp(pl); // an answer, even an error (a folder gone, a refusal), is an answer
  } finally {
    pl.probing = false;
  }
}

function spawnBounded(pl: Place, cmd: string, args: string[], opts: { cwd?: string; env?: NodeJS.ProcessEnv }, ms: number): Promise<RunResult> {
  return new Promise((resolve) => {
    let child: ChildProcess;
    try {
      // its own process group, so a timeout reaches what it started (find's -exec stat) too
      child = S.deps.spawn(cmd, args, { cwd: opts.cwd, env: opts.env ?? childEnv(), stdio: ['ignore', 'pipe', 'ignore'], detached: true });
    } catch {
      return resolve({ err: true });
    }
    let out = '';
    let size = 0;
    let settled = false;
    const kill = (sig: NodeJS.Signals) => {
      try {
        if (child.pid) process.kill(-child.pid, sig);
      } catch {
        try { child.kill(sig); } catch { /* gone */ }
      }
    };
    const finish = (r: RunResult) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(r);
    };
    child.stdout?.on('data', (b: Buffer) => {
      size += b.length;
      if (size > MAX_OUT) kill('SIGKILL');
      else if (!settled) out += b.toString('utf8');
    });
    child.on('error', () => finish({ err: true }));
    child.on('exit', () => {
      if (pl.hung === child) pl.hung = undefined;
    });
    child.on('close', (code) => finish(code === 0 && size <= MAX_OUT ? { out } : { out, err: true }));
    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      if (child.exitCode === null && child.signalCode === null) {
        pl.hung = child;
        kill('SIGTERM');
        const k = setTimeout(() => {
          if (child.exitCode === null && child.signalCode === null) {
            kill('SIGKILL');
            S.deps.log(`${nameOf(pl)}: a ${path.basename(cmd)} that got no answer ignored SIGTERM; sent SIGKILL (pid ${child.pid})`);
          }
        }, KILL_GRACE_MS);
        k.unref?.();
      }
      markDown(pl, ms);
      resolve({ timedOut: true });
    }, ms);
  });
}

/** Runs a command on a path in an optional place: at most `ms` (ASK_MS) of waiting, nothing at all while the place
 *  is not answering, one call at a time per place. */
export function runInPlace(p: string, cmd: string, args: string[], opts: { cwd?: string; env?: NodeJS.ProcessEnv; ms?: number } = {}): Promise<RunResult> {
  const pl = placeOf(p);
  if (pl.down || pl.hung) return Promise.resolve({ skipped: true });
  const turn = pl.queue.then(() => (pl.down || pl.hung ? { skipped: true } : spawnBounded(pl, cmd, args, opts, opts.ms ?? ASK_MS)));
  pl.queue = turn.catch(() => undefined);
  return turn;
}
