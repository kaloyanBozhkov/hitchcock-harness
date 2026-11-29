// The end of a film's thread with Alma, and older pieces of it on request (the whole thread was 1.7 to
// 5.9 MB per film switch). Pure: the thread route, the sample-data shim and scripts/thread-tail-test.ts use it.
// A piece is whole turns: it starts at one of the user's messages (or at the thread's start). With it go the facts the
// page needs from the whole thread and does not hold: every sub-agent card spawned before the piece (short, unless it
// is still running or ended lately), how many messages are before it, the last Higgsfield balance the thread named, and
// whether each "Release texts" ask was answered.
import type { TaskCard, ThreadEvent } from '@/server/types';

/** Turns in the first read: a screen and a good scroll on every real thread (20 turns were 44 to 87 rows, 78 to 295 kB
 *  on four long threads; the column shows 40 rows before "Show earlier"). */
export const TAIL_TURNS = 20;
/** A read "from" an event the page holds that would bring more than this many events gives the tail instead. */
const FROM_MAX = 1500;

export interface ThreadFacts {
  /** The last Higgsfield balance the thread names (the Go page's fallback). */
  balance?: { credits: number; date?: string; source: string };
  /** Each "Release texts · cut <v>" ask (by its chip's label): true when a result came after its last asking. */
  textsAsks: Record<string, boolean>;
}

export interface ThreadPage {
  events: ThreadEvent[];
  /** Older events exist before the first one here. */
  more: boolean;
  /** The user's and Alma's messages before the first event here (the column's count). */
  olderMessages: number;
  /** `from` was not in the thread (a new session, a compaction): these are the tail, and replace what the page holds. */
  reset?: boolean;
  /** `before` was not in the thread: nothing older can be given from there. */
  missing?: boolean;
  /** Cards spawned before the first event here (before `from` on such a read): whole while queued or running, or when
   *  they ended after the event the page read from; otherwise `brief` (no steps, no result text). */
  tasks?: TaskCard[];
  facts?: ThreadFacts;
}

const isMessage = (e: ThreadEvent) => e.kind === 'user' || e.kind === 'assistant_text';
const ended = (t: TaskCard) => t.state === 'done' || t.state === 'failed';

/** A card without what only its open view in the thread shows. */
export function briefTask(t: TaskCard): TaskCard {
  const out: TaskCard = { id: t.id, title: t.title, state: t.state, startedAt: t.startedAt, steps: [], brief: true };
  if (t.endedAt) out.endedAt = t.endedAt;
  if (t.cost) out.cost = t.cost;
  if (t.result?.opens) out.result = { text: '', opens: t.result.opens };
  return out;
}

/** The latest card of every sub-agent spawned in `events[0, end)`: whole when live or ended at or after `since`. */
function tasksBefore(events: ThreadEvent[], end: number, since?: string): TaskCard[] {
  const latest = new Map<string, TaskCard>();
  for (let i = 0; i < end; i++) { const e = events[i]; if (e.kind === 'task') latest.set(e.task.id, e.task); }
  const sinceMs = since ? Date.parse(since) : NaN;
  return [...latest.values()].map((t) => (!ended(t) || (Number.isFinite(sinceMs) && t.endedAt && Date.parse(t.endedAt) >= sinceMs) ? t : briefTask(t)));
}

const BALANCE = /\bbalance\b[^\n.]{0,40}?\b(\d[\d,]*(?:\.\d+)?)\s*(?:cr|credits)\b|\b(\d[\d,]*(?:\.\d+)?)\s*(?:cr|credits)\s+(?:left|remaining|in the balance)\b/i;

/** The last Higgsfield balance the events mention (Alma's text or a tool line), with its date. */
export function threadBalance(events: ThreadEvent[]): ThreadFacts['balance'] {
  for (let i = events.length - 1; i >= 0; i--) {
    const e = events[i];
    const text = e.kind === 'assistant_text' && !e.partial ? e.text : e.kind === 'tool_result' || e.kind === 'system' ? ('summary' in e ? e.summary : e.text) : '';
    const m = text ? BALANCE.exec(text) : null;
    if (m) return { credits: Number((m[1] ?? m[2]).replace(/,/g, '')), date: e.at, source: 'the thread' };
  }
  return undefined;
}

/** The chip a "Release texts" ask carries (release/alma.ts TEXTS_CHIP_ID). */
export const TEXTS_CHIP = 'release:texts';

export function threadFacts(events: ThreadEvent[]): ThreadFacts {
  const textsAsks: Record<string, boolean> = {};
  for (const e of events) {
    if (e.kind === 'result') { for (const k of Object.keys(textsAsks)) textsAsks[k] = true; continue; }
    if (e.kind !== 'user') continue;
    for (const c of e.context?.selected ?? []) if (c.id === TEXTS_CHIP) textsAsks[c.label] = false;
  }
  return { balance: threadBalance(events), textsAsks };
}

/** The start of the `turns` turns ending before `end`. */
function startOf(events: ThreadEvent[], end: number, turns: number): number {
  let n = 0;
  for (let k = end - 1; k >= 0; k--) {
    if (events[k].kind === 'user' && ++n >= turns) return k;
  }
  return 0;
}

const countMessages = (events: ThreadEvent[], end: number): number => {
  let n = 0;
  for (let i = 0; i < end; i++) if (isMessage(events[i])) n++;
  return n;
};

/** The piece of the thread a read asks for:
 *  - nothing: the last `turns` turns, with the facts and the earlier cards;
 *  - `from` (an event the page holds, the start of its last turn): every event from it on, with the facts and the cards
 *    spawned before it (the page merges these over what it holds); the tail with `reset` when it is not there;
 *  - `before` (the first event the page holds): the `turns` turns before it. */
export function threadPage(all: ThreadEvent[], opts: { turns?: number; from?: string; before?: string } = {}): ThreadPage {
  const turns = Math.max(1, opts.turns ?? TAIL_TURNS);
  if (opts.before) {
    const end = all.findIndex((e) => e.id === opts.before);
    if (end < 0) return { events: [], more: false, olderMessages: 0, missing: true };
    const start = startOf(all, end, turns);
    return { events: all.slice(start, end), more: start > 0, olderMessages: countMessages(all, start) };
  }
  let reset = false;
  if (opts.from) {
    const at = all.findIndex((e) => e.id === opts.from);
    if (at >= 0 && all.length - at <= FROM_MAX) {
      const start = at;
      return { events: all.slice(start), more: start > 0, olderMessages: countMessages(all, start), tasks: tasksBefore(all, start, all[start].at), facts: threadFacts(all) };
    }
    reset = true;
  }
  const start = all.some((e) => e.kind === 'user') ? startOf(all, all.length, turns) : 0;
  return { events: all.slice(start), more: start > 0, olderMessages: countMessages(all, start), tasks: tasksBefore(all, start), facts: threadFacts(all), ...(reset ? { reset } : {}) };
}
