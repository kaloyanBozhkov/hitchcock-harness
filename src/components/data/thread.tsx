'use client';
// The film's thread with Alma: history from GET, then live ThreadEvents from the stream.
// Events with the same id replace each other (partial assistant text, task updates).
// The stream can go quiet without an error (a tunnel that buffers it), so GET is polled as a backstop:
// every 2 s after a send until the turn's result arrives (3 min at most), and every 10 s whenever the
// stream has delivered nothing for 20 s.
// Alma's turn (workingSince) opens for every message to her, whoever sent it (almaOutbox.ts): this thread's own send,
// a card's answer, Done picking, a pick, the Story page's settle, the script's lock, a <harness-action>; it is read
// off the user messages the thread sees arrive, and closes with as many results (or an error).
// A message sent with `send` shows in the thread at the tap, before the server has it (pendingSends.ts): marked as
// sending, then replaced by the thread's own copy under the same key, or kept as "Not sent" with a retry.
// A `hide` event takes a turn out of the chat (a turn Alma started on her own schedule that changed nothing):
// its rows on screen fade out first (`leaving`), then go; its ids never come back from a later read or the stream.
// The thread of a film visited lately is kept in this browser's memory (keptStates.ts): going back shows it at once,
// `stale` until the fresh read has come back; that read replaces what was kept from the start of its last turn on.
// Only the end of the thread is read (the whole thread was 1.7 to 5.9 MB a film switch): the last turns,
// then on every later read only what follows the start of the last turn held (threadPages.ts, src/lib/threadTail.ts);
// older turns come when the column scrolls up (`loadOlder`). What the readers need from the whole thread comes with
// the tail as facts: the cards spawned earlier (`tasks` has them all), the messages before (`olderMessages`), the last
// balance and the "Release texts" asks (`facts`). The stream opens after the first read, from the place that read
// stood at (?after=), so its replay does not send the thread's end a second time.
import { createContext, startTransition, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { HIDEABLE_KINDS, type AlmaModel, type HarnessContext, type SpendLine, type TaskCard, type ThreadEvent, type ThreadInfo } from '@/server/types';
import { latestTasks } from '@/components/lib/derive';
import { headerModel, type HeaderModel } from '@/components/lib/almaModel';
import { cardCost, lineKey } from '@/components/shell/TaskCardCost';
import { useFilm } from './film';
import { almaFetch, arrived, onPosted, outbound, subscribeOutbox } from './almaOutbox';
import { pendingKey, settle, userIds, type PendingSend } from './pendingSends';
import { keepThread, keptThread } from './keptStates';
import { anchorOf, applyFrom, beforeHeld, fromTail, prependOlder, trimToTail, type Held } from './threadPages';
import { whileShown } from './whileShown';
import { TAIL_TURNS, type ThreadFacts, type ThreadPage } from '@/lib/threadTail';

interface ThreadValue {
  events: ThreadEvent[];
  /** False until the first read of the thread has come back (or a kept copy of it is shown), so a count is not shown as 0 meanwhile. */
  loaded: boolean;
  /** The events shown are the copy kept from an earlier visit; the fresh read has not come back yet. */
  stale?: boolean;
  tasks: TaskCard[];
  error?: string;
  sending: boolean;
  /** A message to Alma from anywhere in the app is on its way (almaOutbox.ts): the POST is out, not answered yet. */
  toAlma: boolean;
  /** When the oldest unanswered message was sent (ms), until its turn's result or an error arrives. */
  workingSince?: number;
  /** Shows the message in the thread at once and sends it; true once the server took it. Sends go out in order. */
  send: (text: string, context: HarnessContext) => Promise<boolean>;
  /** The model this film's Alma runs on: the choice ('' = the default), what the default is and why, and what the CLI last reported. */
  model: HeaderModel;
  setModel: (m: AlmaModel) => Promise<boolean>;
  /** The reserve switch, as the server last told it; undefined until it has. */
  reserve?: NonNullable<ThreadInfo['reserve']>;
  /** Turns the reserve on (the offer under a usage-limit message); false with the reason when the server refused. */
  turnOnReserve: () => Promise<{ ok: boolean; error?: string }>;
  /** Interrupts Alma's current turn (DELETE on the thread route); the server also drops the messages queued behind it. */
  stop: () => Promise<boolean>;
  /** Ids of events leaving the chat now (a hidden turn's rows fade out, then go). */
  leaving: ReadonlySet<string>;
  /** `events` is the end of the thread: older turns exist on the server. */
  more: boolean;
  /** Reads the turns before `events[0]` and puts them in front; false when there was nothing to read. */
  loadOlder: () => Promise<boolean>;
  /** Reads older turns until `found(events)` holds or the thread's start is reached (a card opened from the tray). */
  loadUntil: (found: (events: ThreadEvent[]) => boolean) => Promise<boolean>;
  /** The user's and Alma's messages before `events[0]` (the column's count adds the ones held). */
  olderMessages: number;
  /** What the readers need from the whole thread (the last balance, the "Release texts" asks). */
  facts?: ThreadFacts;
}
const NONE: ReadonlySet<string> = new Set();
const Ctx = createContext<ThreadValue>({ events: [], loaded: false, tasks: [], sending: false, toAlma: false, send: async () => false, stop: async () => false, model: { choice: '' }, setModel: async () => false, turnOnReserve: async () => ({ ok: false }), leaving: NONE,
  more: false, loadOlder: async () => false, loadUntil: async () => false, olderMessages: 0 });

/** The messages sent from here that the thread has not got back yet, in a context of their own: a tap redraws the
 *  thread column, not every reader of the thread (the sidebar, the pages). */
interface PendingValue {
  /** Messages sent here whose copy is not on the thread yet: on their way, taken, or not sent (pendingSends.ts). */
  pending: PendingSend[];
  /** The key a thread event is drawn under: a message sent here keeps the key its pending bubble had. */
  keyOf: ReadonlyMap<string, string>;
  /** Sends a message that did not go again. */
  retry: (key: string) => void;
}
const PendingCtx = createContext<PendingValue>({ pending: [], keyOf: new Map(), retry: () => {} });

const FAST_POLL_MS = 2000;
const FAST_POLL_FOR_MS = 180_000;
const SILENT_AFTER_MS = 20_000;
const SLOW_POLL_MS = 10_000;
/** After a POST to Alma is answered, how long it still reads as on its way while her message is not on the thread. */
const LANDING_MS = 2000;
/** An unanswered message younger than this, found on load or arriving, counts as Alma's turn in progress. */
const WORKING_WINDOW_MS = 5 * 60_000;
/** How long a hidden turn's rows take to fade and fold away (ThreadColumn's Leaving) before they go from the list. */
const LEAVE_MS = 320;

function merge(list: ThreadEvent[], e: ThreadEvent): ThreadEvent[] {
  const i = list.findIndex((x) => x.id === e.id);
  if (i < 0) return [...list, e];
  if (list[i] === e) return list;
  const next = list.slice();
  next[i] = e;
  return next;
}
function mergeAll(list: ThreadEvent[], incoming: ThreadEvent[]): ThreadEvent[] {
  // by an index of ids, not a search per event: a long film's thread is 3,500 events, and a search of the list for each
  // of them was 12 million steps on every read of the thread
  const at = new Map<string, number>();
  list.forEach((x, i) => { if (!at.has(x.id)) at.set(x.id, i); });
  let out = list;
  const own = () => { if (out === list) out = list.slice(); };
  for (const e of incoming) {
    const i = at.get(e.id);
    if (i === undefined) { own(); at.set(e.id, out.length); out.push(e); continue; }
    const cur = out[i];
    // a final text from history replaces a live partial; a stale partial never replaces a final
    if (cur.kind === 'assistant_text' && !cur.partial && e.kind === 'assistant_text' && e.partial) continue;
    if (cur === e || JSON.stringify(cur) === JSON.stringify(e)) continue;
    own();
    out[i] = e;
  }
  return out;
}
const NO_ANSWER = 'The harness server is not answering';
const ends = (e: ThreadEvent) => e.kind === 'result' || e.kind === 'error';

/** A card seen within this long of its start is "seen starting": the spend rows already there are not its. */
const SEEN_STARTING_MS = 15_000;

/** Cards (the ones spawned before the thread held) with their credits from spend.md, as withCosts does for events. */
function costCards(cards: TaskCard[], lines: SpendLine[] | undefined, baselines: Map<string, Set<string>>): TaskCard[] {
  if (!lines?.length) return cards;
  return cards.map((t) => { if (t.cost) return t; const cost = cardCost(t, lines, baselines.get(t.id)); return cost ? { ...t, cost } : t; });
}

const EMPTY: Held = { events: [], more: false, olderMessages: 0, older: new Map() };

/** Every task card gets its credits from spend.md (TaskCardCost.ts); a card already carrying a cost keeps it. */
function withCosts(events: ThreadEvent[], lines: SpendLine[] | undefined, baselines: Map<string, Set<string>>): ThreadEvent[] {
  if (!lines?.length) return events;
  let changed = false;
  const out = events.map((e) => {
    if (e.kind !== 'task' || e.task.cost) return e;
    const cost = cardCost(e.task, lines, baselines.get(e.task.id));
    if (!cost) return e;
    changed = true;
    return { ...e, task: { ...e.task, cost } };
  });
  return changed ? out : events;
}

export function ThreadProvider({ film, children }: { film: string; children: React.ReactNode }) {
  // the kept copy of this thread (keptStates.ts), shown until the fresh read replaces it
  const [kept0] = useState(() => keptThread(film));
  const [held, setHeld] = useState<Held>(() => (kept0 ? { events: kept0.events, more: kept0.more ?? false, olderMessages: kept0.olderMessages ?? 0, older: new Map((kept0.older ?? []).map((t) => [t.id, t])) } : EMPTY));
  const events = held.events;
  const setEvents = useCallback((f: (l: ThreadEvent[]) => ThreadEvent[]) => setHeld((h) => { const ev = f(h.events); return ev === h.events ? h : { ...h, events: ev }; }), []);
  const heldNow = useRef(held);
  useEffect(() => { heldNow.current = held; }, [held]);
  const [facts, setFacts] = useState<ThreadFacts | undefined>(() => kept0?.facts);
  const [loaded, setLoaded] = useState(!!kept0);
  const [freshRead, setFresh] = useState(false);
  const [model, setModelState] = useState<ThreadValue['model']>(() => kept0?.model ?? { choice: '' });
  const [reserve, setReserve] = useState<ThreadValue['reserve']>(() => kept0?.reserve);
  // the kept copy holds the thread's end only (the last turns), as the first read gives it
  useEffect(() => {
    if (!loaded) return;
    const t = trimToTail(held, TAIL_TURNS);
    keepThread(film, { events: t.events, more: t.more, olderMessages: t.olderMessages, older: [...t.older.values()], facts, model, reserve });
  }, [film, loaded, held, facts, model, reserve]);
  const [error, setError] = useState<string>();
  const [queue, setQueue] = useState<PendingSend[]>([]);
  // event id → the key of the pending bubble it replaced, kept after the pending one is gone
  const [kept, setKept] = useState<ReadonlyMap<string, string>>(() => new Map());
  const [workingSince, setWorkingSince] = useState<number>();
  // a POST the server took, its message not on the thread yet (2 s at most: a route that sent her nothing)
  const [landing, setLanding] = useState<number>();

  const lastHeard = useRef(0); // when the stream last opened or delivered anything
  const fastUntil = useRef(0); // poll every 2 s until then (after a send)
  const lastPoll = useRef(0);
  const pending = useRef(0); // messages to Alma seen arrive and not yet answered by a result
  const endsAtSend = useRef<Set<string>>(new Set()); // result/error ids known when the first of them arrived
  const seenUsers = useRef<Set<string>>(new Set()); // user messages already looked at (almaOutbox.arrived)
  const postedAt = useRef(0); // when a POST to Alma from elsewhere in the app was last answered
  const hiddenIds = useRef<Set<string>>(new Set()); // events taken out of the chat by a `hide` event
  const [leaving, setLeaving] = useState<ReadonlySet<string>>(NONE);

  /** Reads the `hide` events out of what came in (their rows on screen fade, then go) and drops what they hid. */
  const take = useCallback((list: ThreadEvent[]): ThreadEvent[] => {
    const hidden = hiddenIds.current;
    const fresh: string[] = [];
    const rest: ThreadEvent[] = [];
    for (const e of list) {
      if (e.kind === 'hide') { for (const id of e.ids) if (!hidden.has(id)) { hidden.add(id); fresh.push(id); } continue; }
      if (hidden.size && HIDEABLE_KINDS.has(e.kind) && hidden.has(e.id)) continue;
      rest.push(e);
    }
    if (fresh.length) {
      setLeaving((s) => new Set([...s, ...fresh]));
      setTimeout(() => {
        const gone = new Set(fresh);
        setEvents((l) => { const out = l.filter((e) => !(HIDEABLE_KINDS.has(e.kind) && gone.has(e.id))); return out.length === l.length ? l : out; });
        setLeaving((s) => { const next = new Set(s); for (const id of fresh) next.delete(id); return next; });
      }, LEAVE_MS);
    }
    return rest;
  }, []);

  /** Reads the thread's end: from the start of the last turn held, or the tail when nothing is held. The events held
   *  before that start stay; the ones that came on the stream after the server's read stay too. */
  const read = useCallback(async (signal?: AbortSignal): Promise<{ ok: true; seq?: number } | { ok: false; error: string }> => {
    const anchor = anchorOf(heldNow.current.events);
    const r = await fetch(`/api/films/${film}/thread?view=tail${anchor ? `&from=${encodeURIComponent(anchor)}` : ''}`, { cache: 'no-store', signal });
    if (!r.ok) return { ok: false, error: ((await r.json().catch(() => ({}))) as { error?: string }).error ?? `thread: ${r.status}` };
    const page = (await r.json()) as ThreadPage & { seq?: number };
    page.events = take(page.events);
    setHeld((h) => {
      const next = anchor && !page.reset && h.events.some((e) => e.id === anchor) ? applyFrom(h, anchor, page) : fromTail(page);
      const last = next.events.length ? Date.parse(next.events[next.events.length - 1].at) : -Infinity;
      const ids = new Set(next.events.map((e) => e.id));
      const extra = h.events.filter((e) => !ids.has(e.id) && Date.parse(e.at) >= last && !(e.kind === 'assistant_text' && e.partial && page.events.some((x) => x.id === e.id)));
      return extra.length ? { ...next, events: mergeAll(next.events, extra) } : next;
    });
    if (page.facts) setFacts(page.facts);
    setError((e) => (e === NO_ANSWER ? undefined : e));   // it answers again
    return { ok: true, seq: page.seq };
  }, [film, take]);

  const refresh = useCallback(async () => {
    lastPoll.current = Date.now();
    try { await read(); } catch { /* the next poll tries again */ }
  }, [read]);

  // older turns, read when the column scrolls up (one read at a time)
  const olderRead = useRef<Promise<boolean> | null>(null);
  const loadOlder = useCallback((): Promise<boolean> => {
    if (olderRead.current) return olderRead.current;
    const h = heldNow.current;
    if (!h.more || !h.events.length) return Promise.resolve(false);
    const first = h.events[0].id;
    const p = (async () => {
      try {
        const r = await fetch(`/api/films/${film}/thread?view=tail&before=${encodeURIComponent(first)}`, { cache: 'no-store' });
        if (!r.ok) return false;
        const page = (await r.json()) as ThreadPage;
        page.events = take(page.events);
        setHeld((cur) => (cur.events[0]?.id === first ? prependOlder(cur, page) : cur));
        return page.events.length > 0;
      } catch {
        return false;
      } finally {
        olderRead.current = null;
      }
    })();
    olderRead.current = p;
    return p;
  }, [film, take]);
  const loadUntil = useCallback(async (found: (events: ThreadEvent[]) => boolean): Promise<boolean> => {
    for (let i = 0; i < 100; i++) {
      if (found(heldNow.current.events)) return true;
      if (!heldNow.current.more) return false;
      if (!(await loadOlder())) return found(heldNow.current.events);
      // the older turns drawn (the ref follows the render)
      await new Promise((r) => setTimeout(r, 30));
    }
    return found(heldNow.current.events);
  }, [loadOlder]);

  useEffect(() => {
    let live = true;
    hiddenIds.current = new Set();
    const ac = new AbortController();
    let es: EventSource | undefined;
    // the first read: the kept copy's end read again from the start of its last turn, or the tail; the stream opens
    // when it is back, from the place the read stood at. The same when the Back button brings the page back
    const connect = () => {
      lastHeard.current = Date.now();
      read(ac.signal)
        .then((r) => {
          if (!live) return;
          if (r.ok) { setLoaded(true); setFresh(true); }
          else { setError(r.error); setFresh(true); }
          openStream(r.ok ? r.seq : undefined);
        })
        .catch(() => { if (live) { setError(NO_ANSWER); setFresh(true); openStream(undefined); } });
    };
    const heard = () => { lastHeard.current = Date.now(); };
    const modelIn = headerModel();
    const takeInfo = (i: ThreadInfo, from: 'answer' | 'stream') => { const m = live && modelIn(i, from); if (m) setModelState(m); };
    const takeReserve = (i: ThreadInfo) => { if (live && i.reserve) setReserve(i.reserve); };
    fetch(`/api/films/${film}/thread?info=1`, { cache: 'no-store' }).then(async (r) => { if (r.ok) { const i = (await r.json()) as ThreadInfo; takeInfo(i, 'answer'); takeReserve(i); } }).catch(() => undefined);
    const onInfo = (m: Event) => {
      heard();
      try { const i = JSON.parse((m as MessageEvent<string>).data) as ThreadInfo; takeInfo(i, 'stream'); takeReserve(i); } catch { /* a partial frame */ }
    };
    // Events are applied in batches, a few hundredths of a second apart: on connect the stream replays up to 500
    // events, which were 500 renders of the whole thread, and a task replayed as running and then as finished
    // lit the running tray for a moment.
    let queue: ThreadEvent[] = [];
    let flushAt: ReturnType<typeof setTimeout> | undefined;
    const flush = () => {
      flushAt = undefined;
      const batch = live ? take(queue) : [];
      queue = [];
      if (!batch.length) return;
      setHeld((h) => {
        // a replayed event of a turn before the ones held is left for the older read; a card goes aside for `tasks`
        const known = new Set(h.events.map((e) => e.id));
        let older = h.older;
        const keep: ThreadEvent[] = [];
        for (const e of batch) {
          if (!beforeHeld(h, e, (id) => known.has(id))) { keep.push(e); continue; }
          if (e.kind === 'task') { if (older === h.older) older = new Map(older); (older as Map<string, TaskCard>).set(e.task.id, e.task); }
        }
        const ev = keep.length ? mergeAll(h.events, keep) : h.events;
        return ev === h.events && older === h.older ? h : { ...h, events: ev, older };
      });
    };
    const openStream = (after: number | undefined) => {
      if (!live || es) return;
      es = new EventSource(`/api/films/${film}/thread/stream${after ? `?after=${after}` : ''}`);
      es.onopen = heard;
      es.addEventListener('ping', heard);
      es.addEventListener('info', onInfo);
      es.onmessage = (m) => {
        heard();
        try { queue.push(JSON.parse(m.data) as ThreadEvent); } catch { return; /* a partial frame */ }
        flushAt ??= setTimeout(flush, 30);
      };
    };
    const stop = whileShown(connect, () => { es?.close(); es = undefined; });
    const timer = setInterval(() => {
      const now = Date.now();
      const fast = now < fastUntil.current && (pending.current > 0 || now - postedAt.current < 15_000);
      const silent = now - lastHeard.current > SILENT_AFTER_MS;
      if ((fast && now - lastPoll.current >= FAST_POLL_MS) || (silent && now - lastPoll.current >= SLOW_POLL_MS)) void refresh();
    }, 1000);
    // a POST to Alma from a page or a card: poll fast for her message and answer, in case the stream is held up
    const offPosted = onPosted((f, ok) => {
      if (f !== film) return;
      // the answer can come a moment before her message does on the stream: it still reads as on its way till then
      if (ok) setLanding(Date.now());
      postedAt.current = Date.now();
      fastUntil.current = Date.now() + FAST_POLL_FOR_MS;
      void refresh();
    });
    return () => { live = false; ac.abort(); stop(); clearInterval(timer); clearTimeout(flushAt); offPosted(); };
  }, [film, read, refresh]);

  const out = useSyncExternalStore(subscribeOutbox, () => outbound(film) > 0, () => false);
  useEffect(() => {
    if (landing === undefined) return;
    const t = setTimeout(() => setLanding(undefined), LANDING_MS);
    return () => clearTimeout(t);
  }, [landing]);
  const toAlma = out || landing !== undefined;

  // Every message to her that arrives opens her turn (or queues behind it); the turn is over when as many new
  // results (or an error) have arrived as messages did.
  useEffect(() => {
    // not on a kept copy: a message there may have been answered since; the fresh read says
    if (!loaded || !freshRead) return;
    const found = arrived(events, seenUsers.current, Date.now(), WORKING_WINDOW_MS);
    if (found.length) {
      if (!pending.current) endsAtSend.current = new Set(events.filter(ends).map((e) => e.id));
      pending.current += found.length;
      fastUntil.current = Date.now() + FAST_POLL_FOR_MS;
      setWorkingSince((w) => w ?? Date.parse(found[0].at));
      setLanding(undefined);
    }
    if (!pending.current) return;
    const fresh = events.filter((e) => ends(e) && !endsAtSend.current.has(e.id));
    if (fresh.some((e) => e.kind === 'error') || fresh.filter((e) => e.kind === 'result').length >= pending.current) {
      pending.current = 0;
      fastUntil.current = 0;
      setWorkingSince(undefined);
    }
  }, [events, loaded, freshRead]);

  // the thread's copy of a pending message is matched in the same render it arrives in: never drawn twice
  const settled = useMemo(() => settle(queue, events, new Set(kept.keys())), [queue, events, kept]);
  const keyOf = useMemo(() => (settled.matched.size ? new Map([...kept, ...settled.matched]) : kept), [kept, settled]);
  useEffect(() => {
    if (!settled.matched.size) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the matched ones leave the queue; their keys stay
    setKept((m) => new Map([...m, ...settled.matched]));
    const gone = new Set(settled.matched.values());
    setQueue((q) => q.filter((p) => !gone.has(p.key)));
  }, [settled]);
  const unsettled = settled.rest;

  const eventsNow = useRef(events);
  useEffect(() => { eventsNow.current = events; }, [events]);
  // one POST at a time, in the order of the taps: the server queues them for Alma in the order they arrive
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const patch = (key: string, p: Partial<PendingSend>) => setQueue((q) => q.map((x) => (x.key === key ? { ...x, ...p } : x)));

  const post = useCallback((p: PendingSend): Promise<boolean> => {
    const run = async (): Promise<boolean> => {
      let why = '';
      try {
        const r = await almaFetch(film, `/api/films/${film}/thread`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: p.text, context: p.context, key: p.key }) });
        if (r.ok) {
          const body = (await r.json().catch(() => undefined)) as { event?: ThreadEvent } | undefined;
          patch(p.key, { state: 'sent', serverId: body?.event?.id });
          if (body?.event) setEvents((l) => merge(l, body.event!));
          fastUntil.current = Date.now() + FAST_POLL_FOR_MS;
          lastPoll.current = Date.now();
          return true;
        }
        why = ((await r.json().catch(() => ({}))) as { error?: string }).error ?? `The harness answered ${r.status}`;
      } catch {
        why = 'The harness server is not answering';
      }
      patch(p.key, { state: 'failed', why });
      // the message did not go out
      if (!pending.current) setWorkingSince(undefined);
      return false;
    };
    const next = line.current.then(run, run);
    line.current = next;
    return next;
  }, [film]);

  const send = useCallback((text: string, context: HarnessContext) => {
    const p: PendingSend = { key: pendingKey(), text, context, at: Date.now(), state: 'sending', before: userIds(eventsNow.current) };
    setQueue((q) => [...q, p]);
    // working from the tap; the turn itself opens when the message comes back on the thread. Drawn just after the
    // bubble: the readers of the thread (the sidebar, the page) do not hold up the tap's first frame
    const now = Date.now();
    startTransition(() => setWorkingSince((w) => w ?? now));
    return post(p);
  }, [post]);

  const retry = useCallback((key: string) => {
    const p = queue.find((x) => x.key === key && x.state === 'failed');
    if (!p) return;
    const again: PendingSend = { ...p, at: Date.now(), state: 'sending', why: undefined, before: userIds(eventsNow.current) };
    patch(key, again);
    const now = Date.now();
    startTransition(() => setWorkingSince((w) => w ?? now));
    void post(again);
  }, [queue, post]);
  const sending = out;
  const pendingValue = useMemo<PendingValue>(() => ({ pending: unsettled, keyOf, retry }), [unsettled, keyOf, retry]);

  const stop = useCallback(async () => {
    try {
      const r = await fetch(`/api/films/${film}/thread`, { method: 'DELETE' });
      if (!r.ok) {
        setError(((await r.json().catch(() => ({}))) as { error?: string }).error ?? `stop: ${r.status}`);
        return false;
      }
    } catch {
      setError(NO_ANSWER);
      return false;
    }
    // the turn and everything queued behind it are gone: stop waiting for their results
    pending.current = 0;
    fastUntil.current = 0;
    setWorkingSince(undefined);
    void refresh();
    return true;
  }, [film, refresh]);

  // credits: spend.md rows naming the card's target; for a card seen starting, only rows added after that
  const lines = useFilm().state?.spend.lines;
  const [baselines, setBaselines] = useState<Map<string, Set<string>>>(() => new Map());
  useEffect(() => {
    if (!lines) return;
    const fresh = events.filter((e): e is Extract<ThreadEvent, { kind: 'task' }> => e.kind === 'task' && e.task.state === 'running'
      && !baselines.has(e.task.id) && Date.now() - Date.parse(e.task.startedAt) <= SEEN_STARTING_MS);
    if (!fresh.length) return;
    const keys = new Set(lines.map(lineKey));
    // eslint-disable-next-line react-hooks/set-state-in-effect -- a card seen starting takes the spend rows of that moment as its baseline
    setBaselines((m) => { const next = new Map(m); for (const e of fresh) if (!next.has(e.task.id)) next.set(e.task.id, keys); return next; });
  }, [events, lines, baselines]);
  const costed = useMemo(() => withCosts(events, lines, baselines), [events, lines, baselines]);
  const olderCards = useMemo(() => costCards([...held.older.values()], lines, baselines), [held.older, lines, baselines]);

  // every card of the thread: the ones spawned before the turns held (from the server's list), then the ones held
  const tasks = useMemo(() => {
    const held = latestTasks(costed);
    if (!olderCards.length) return held;
    const m = new Map<string, TaskCard>();
    for (const t of olderCards) m.set(t.id, t);
    for (const t of held) m.set(t.id, t);
    return [...m.values()];
  }, [costed, olderCards]);
  const setModel = useCallback(async (m: AlmaModel): Promise<boolean> => {
    const before = model;
    setModelState((x) => ({ ...x, choice: m, served: undefined }));
    try {
      const r = await fetch(`/api/films/${film}/thread`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ model: m }) });
      if (r.ok) return true;
    } catch { /* below */ }
    setModelState(before);
    return false;
  }, [film, model]);
  const turnOnReserve = useCallback(async (): Promise<{ ok: boolean; error?: string }> => {
    try {
      const r = await fetch('/api/settings/reserve', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on: true }) });
      const j = (await r.json().catch(() => ({}))) as { error?: string; on?: boolean; hasKey?: boolean };
      if (!r.ok) return { ok: false, error: j.error ?? `The harness answered ${r.status}` };
      // the server's info frame follows with what this Alma runs on; meanwhile it reads as from her next turn
      setReserve((x) => ({ on: true, hasKey: j.hasKey ?? true, onKey: x?.onKey ?? false }));
      return { ok: true };
    } catch {
      return { ok: false, error: NO_ANSWER };
    }
  }, []);
  const stale = loaded && !freshRead;
  const more = held.more;
  const olderMessages = held.olderMessages;
  const value = useMemo(() => ({ events: costed, loaded, stale, tasks, error, sending, toAlma, workingSince, send, stop, model, setModel, reserve, turnOnReserve, leaving, more, loadOlder, loadUntil, olderMessages, facts }),
    [costed, loaded, stale, tasks, error, sending, toAlma, workingSince, send, stop, model, setModel, reserve, turnOnReserve, leaving, more, loadOlder, loadUntil, olderMessages, facts]);
  return <Ctx.Provider value={value}><PendingCtx.Provider value={pendingValue}>{children}</PendingCtx.Provider></Ctx.Provider>;
}

export const useThread = () => useContext(Ctx);
export const usePendingSends = () => useContext(PendingCtx);
