// How the page puts the thread's pieces together (src/lib/threadTail.ts gives them): the tail first, a read "from" the
// start of the last turn it holds on every later read (polls, a film opened again from the kept copy), and older turns
// put in front when the user scrolls up. Cards spawned before what the page holds are kept aside (`older`) for the
// readers of the tasks. Pure: no React, no fetch (scripts/thread-tail-test.ts).
import type { TaskCard, ThreadEvent } from '@/server/types';
import type { ThreadPage } from '@/lib/threadTail';

export interface Held {
  events: ThreadEvent[];
  /** Older events exist on the server before events[0]. */
  more: boolean;
  /** Messages (the user's and Alma's) before events[0]. */
  olderMessages: number;
  /** Cards spawned before events[0], by id. */
  older: ReadonlyMap<string, TaskCard>;
}

const isMessage = (e: ThreadEvent) => e.kind === 'user' || e.kind === 'assistant_text';
const ended = (t: TaskCard) => t.state === 'done' || t.state === 'failed';

/** The event a later read starts from: the start of the last turn held, and never after a partial text (a live text
 *  still being written is read again whole). Undefined when the page holds nothing to start from. */
export function anchorOf(events: readonly ThreadEvent[]): string | undefined {
  let limit = events.length - 1;
  const p = events.findIndex((e) => e.kind === 'assistant_text' && e.partial);
  if (p >= 0) limit = p;
  for (let i = limit; i >= 0; i--) if (events[i].kind === 'user') return events[i].id;
  return undefined;
}

/** A card from the server over the one held: a brief one never replaces a whole one; a later state wins. */
function newer(held: TaskCard | undefined, got: TaskCard): boolean {
  if (!held) return true;
  if (got.brief && !held.brief) return false;
  if (ended(held) && !ended(got)) return false;
  return true;
}

/** Puts the server's cards spawned before `upTo` (an index in `events`) where they belong: over the card events held,
 *  or aside in `older` for the ones before what the page holds. */
function placeTasks(events: ThreadEvent[], older: Map<string, TaskCard>, tasks: TaskCard[] | undefined): ThreadEvent[] {
  if (!tasks?.length) return events;
  const at = new Map<string, number>();
  events.forEach((e, i) => { if (e.kind === 'task') at.set(e.task.id, i); });
  let out = events;
  for (const t of tasks) {
    const i = at.get(t.id);
    if (i === undefined) { if (newer(older.get(t.id), t)) older.set(t.id, t); continue; }
    const e = out[i] as Extract<ThreadEvent, { kind: 'task' }>;
    if (t.brief || !newer(e.task, t) || JSON.stringify(e.task) === JSON.stringify(t)) continue;
    if (out === events) out = events.slice();
    out[i] = { ...e, task: t };
  }
  return out;
}

/** The first read with nothing held, or a read whose `from` the server no longer had (`reset`). */
export function fromTail(page: ThreadPage): Held {
  const older = new Map<string, TaskCard>();
  const events = placeTasks(page.events, older, page.tasks);
  return { events, more: page.more, olderMessages: page.olderMessages, older };
}

/** A read from `anchor` (an event held): what is held before it stays, the server's events from it on replace the rest. */
export function applyFrom(held: Held, anchor: string, page: ThreadPage): Held {
  if (page.reset) return fromTail(page);
  const i = held.events.findIndex((e) => e.id === anchor);
  if (i < 0) return fromTail(page);
  const before = held.events.slice(0, i);
  const older = new Map(held.older);
  const keptBefore = placeTasks(before, older, page.tasks);
  let msgs = 0;
  for (const e of before) if (isMessage(e)) msgs++;
  return { events: [...keptBefore, ...page.events], more: held.more, olderMessages: Math.max(0, page.olderMessages - msgs), older };
}

/** Older turns (a read `before` events[0]) put in front. Cards now held leave `older` (a whole one kept aside from the
 *  stream is newer than the page's copy and takes its place). */
export function prependOlder(held: Held, page: ThreadPage): Held {
  if (page.missing) return { ...held, more: false };
  const have = new Set(held.events.map((e) => e.id));
  const older = new Map(held.older);
  const front = page.events.filter((e) => !have.has(e.id)).map((e) => {
    if (e.kind !== 'task') return e;
    const aside = older.get(e.task.id);
    older.delete(e.task.id);
    return aside && !aside.brief && newer(e.task, aside) ? { ...e, task: aside } : e;
  });
  return { events: [...front, ...held.events], more: page.more, olderMessages: page.olderMessages, older };
}

/** A copy that keeps only the last `turns` turns (the browser's kept copy of a film's thread). */
export function trimToTail(held: Held, turns: number): Held {
  let n = 0;
  let start = 0;
  for (let k = held.events.length - 1; k >= 0; k--) if (held.events[k].kind === 'user' && ++n >= turns) { start = k; break; }
  if (start <= 0) return held;
  const cut = held.events.slice(0, start);
  const older = new Map(held.older);
  let msgs = 0;
  for (const e of cut) {
    if (isMessage(e)) msgs++;
    if (e.kind === 'task' && newer(older.get(e.task.id), e.task)) older.set(e.task.id, e.task);
  }
  return { events: held.events.slice(start), more: true, olderMessages: held.olderMessages + msgs, older };
}

/** A stream event for a turn before what the page holds (the stream's replay reaches further back than the tail): a
 *  card goes aside, anything else is left for the older read that brings it, in its place. */
export function beforeHeld(held: Pick<Held, 'events' | 'more'>, e: ThreadEvent, known: (id: string) => boolean): boolean {
  if (!held.more || !held.events.length || known(e.id)) return false;
  const first = Date.parse(held.events[0].at);
  return Number.isFinite(first) && Date.parse(e.at) < first;
}
