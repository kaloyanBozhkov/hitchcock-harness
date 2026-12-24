'use client';
// What this browser keeps of the last films visited, in memory only (lost on a reload): each film's state as last read
// and its thread with Alma, so going back to a film shows it at once while it is read afresh behind (film.tsx,
// thread.tsx). A few films at most, the one left longest ago out first, and no more than a set size of state text in all.
import type { FilmState, TaskCard, ThreadEvent, ThreadInfo } from '@/server/types';
import type { ThreadFacts } from '@/lib/threadTail';
import type { AlmaModel } from '@/server/types';

const MAX_FILMS = 6;
/** The states' text in all (a delivered film's state is several MB): past it the oldest go, the newest always stays. */
const MAX_STATE_CHARS = 40_000_000;

/** `id`: the server's id of that state (its ETag and stream frame id), so a read can ask for it only when it changed. */
interface KeptState { state: FilmState; raw: string; id?: string }
/** A thread's end as last held (its last turns, threadPages.ts trimToTail), with what the readers need of the rest. */
export interface KeptThread {
  events: ThreadEvent[];
  more?: boolean;
  olderMessages?: number;
  older?: TaskCard[];
  facts?: ThreadFacts;
  model: { choice: AlmaModel; fallback?: string; why?: ThreadInfo['defaultWhy']; served?: string };
  reserve?: NonNullable<ThreadInfo['reserve']>;
}

const states = new Map<string, KeptState>();
const threads = new Map<string, KeptThread>();

/** Puts `key` last (the newest) and drops the oldest past the limits. */
function keep<T>(m: Map<string, T>, key: string, v: T, size?: (v: T) => number, maxSize = Infinity): void {
  m.delete(key);
  m.set(key, v);
  while (m.size > MAX_FILMS) m.delete(m.keys().next().value as string);
  if (!size) return;
  let total = 0;
  for (const x of m.values()) total += size(x);
  for (const [k, x] of m) {
    if (total <= maxSize || k === key) break;
    total -= size(x);
    m.delete(k);
  }
}

export const keptState = (film: string): KeptState | undefined => states.get(film);
export const keepState = (film: string, state: FilmState, raw: string, id?: string): void => keep(states, film, { state, raw, id }, (x) => x.raw.length, MAX_STATE_CHARS);

export const keptThread = (key: string): KeptThread | undefined => threads.get(key);
export const keepThread = (key: string, t: KeptThread): void => keep(threads, key, t);
