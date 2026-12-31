// The bell in the header: the latest events of every film in one list, newest first, with what
// waits for the user on top, wherever the user is in the app (a paid job that stopped an hour earlier would otherwise
// sit unseen while takes, music and Alma's cuts come in).
// Pure: the event's shape, how a burst is merged into one event, how a film's state is compared with the last one seen
// (the first one is only the baseline), the waits rule, the unread rule, the order and the cap. The server keeps the
// list (src/server/bell.ts); the panel draws it (src/components/notify/Bell.tsx); scripts/bell-test.ts checks this.
// A stop is pinned until opened, rows are read one by one as they
// were on screen (SeenClock, markSeen), a stop and the card that came with it are one row (incidents), the panel's
// sections and the badge's two numbers (bellView, bellCounts), the lines in plain words (lineOf), the times (whenWords)
// and the pages (pageOf, stamp).

/** What happened, by its kind. `waits`: a card or a pick waits for the user (the strongest); `stopped`: a job stopped or
 *  failed, or a take was refused; `task`: a background job finished; `takes`, `full`, `music`: files landed; `cut`: Alma
 *  changed the cut; `turn`: Alma finished a turn while the user was elsewhere; `app`: the app was updated; `info`: a line
 *  Alma added herself (scripts/notify-add.ts). */
export type BellKind = 'waits' | 'stopped' | 'task' | 'takes' | 'full' | 'music' | 'cut' | 'turn' | 'app' | 'info';
export const BELL_KINDS: readonly BellKind[] = ['waits', 'stopped', 'task', 'takes', 'full', 'music', 'cut', 'turn', 'app', 'info'];

export interface BellEvent {
  /** Stable: a card's `waits:<film>:<key>`, a job's `task:<id>`, a burst's `<group>:<first ms>`. */
  id: string;
  kind: BellKind;
  /** The film's slug ("library" for the Library's Alma); none for the app's own events. */
  film?: string;
  /** The film's short name, as the sidebar's notices say it ("The Lighthouse"). */
  filmTitle?: string;
  /** What happened, in one plain line. */
  title: string;
  /** When it happened (ISO); a burst: its newest part. */
  at: string;
  /** The app's own address of where it lives ("/films/the-lighthouse/edit"), opened by a click on the row. */
  link?: string;
  /** Events merged into this one while they came close together (bursts): their group, count and what they named. */
  group?: string;
  count?: number;
  items?: string[];
  /** A waits event whose card is not answered yet (stays so when read). */
  waiting?: boolean;
  /** For `waits`: the key of the item in the film's "Waiting for you" (derive.ts waitingKeys). Absent on one Alma added. */
  key?: string;
  /** For `stopped` (round 2): not opened yet, so it is pinned in the panel's "Stopped" section and counts for the amber
   *  number, until its row is clicked or "Mark all seen" is pressed. Absent on the events written before (not pinned). */
  pinned?: boolean;
  /** For `stopped`: what stopped ("Upscale of S3 to S9", "S4 take 2") and why ("the balance is empty"), as said. */
  subject?: string;
  reason?: string;
  /** Read one by one (round 2): the `at` the user saw it at, on screen. A burst that grows later (a newer `at`) is new
   *  again. */
  readAt?: string;
  /** The store's change number when this event was last added or changed: the panel asks only for what changed since
   *  the last one it has (GET ?since=). Absent on events written before (0). */
  rev?: number;
}

/** What the server keeps: the events (oldest first), the read mark and the build the app last ran. */
export interface BellStore {
  events: BellEvent[];
  /** Every event at or before this time is read (one mark, for every browser): "Mark all seen", and the mark the first
   *  version kept. Events after it are read one by one (`readAt`). */
  readUpTo?: string;
  build?: { id: string; commit?: string };
  /** The last change number given (`BellEvent.rev`). */
  rev?: number;
}

/** At most this many events are kept; the oldest go first, a card still waiting or a pinned stop never. */
export const BELL_CAP = 300;
/** Parts of a burst this close to its newest part are one event ("7 full-size takes landed"). */
export const MERGE_MS = 10 * 60_000;
/** How many names a merged event keeps for its line ("S3, S4, S9"). */
const ITEMS_KEPT = 12;
/** The panel's page: the newest this many events (besides what is pinned), "Show earlier" the next as many. */
export const PAGE = 40;

const ms = (iso: string | undefined): number => (iso ? Date.parse(iso) || 0 : 0);
const plural = (n: number, one: string, many = `${one}s`): string => `${n} ${n === 1 ? one : many}`;
const cap = (s: string): string => (s ? s[0].toUpperCase() + s.slice(1) : s);

/** "S3, S4 and S9"; past five names, "S3, S4, S9 and 4 more". */
export function namesWords(items: string[] | undefined): string {
  const xs = [...new Set(items ?? [])];
  if (!xs.length) return '';
  const shown = xs.length > 5 ? xs.slice(0, 4) : xs;
  const rest = xs.length - shown.length;
  if (rest) return `${shown.join(', ')} and ${rest} more`;
  return shown.length === 1 ? shown[0] : `${shown.slice(0, -1).join(', ')} and ${shown[shown.length - 1]}`;
}

/** The line of a merged event, from its kind, count and names. `last`: the newest part's own line (a turn's words). */
export function burstWords(kind: BellKind, n: number, items: string[] | undefined, last?: string): string {
  const of = namesWords(items);
  switch (kind) {
    case 'takes': return `${cap(plural(n, 'take'))} landed${of ? ` in ${of}` : ''}`;
    case 'full': return `${cap(plural(n, 'full-size take'))} landed${of ? ` for ${of}` : ''}`;
    case 'music': return `${cap(plural(n, 'music take'))} came in`;
    case 'cut': {
      const now = items?.length ? items[items.length - 1] : '';
      return `${n === 1 ? 'Alma changed the cut' : `Alma changed the cut ${n} times`}${now ? `, now cut ${now}` : ''}`;
    }
    case 'stopped': return n === 1 && last ? last : `${cap(plural(n, 'take'))} stopped${of ? `: ${of}` : ''}`;
    case 'turn': return n === 1 ? last ?? 'Alma replied' : `Alma replied ${n} times${last ? `. Last: ${last.replace(/^Alma replied:\s*/, '')}` : ''}`;
    default: return last ?? '';
  }
}

/** How a job's kind joins what it worked on: "Upscale of S3 to S9", "Faces for C01 round 2". */
const JOIN: Record<string, string> = { upscale: 'of', render: 'of', master: 'of', '1080p': 'of', upscaled: 'of', subtitles: 'of', mix: 'of' };

/** A background job's name in plain words: "upscale · S3 to S9" → "Upscale of S3 to S9". */
export function jobWords(job: string): string {
  const m = /^([a-z0-9][\w-]*) · (.+)$/i.exec(job.trim());
  if (!m) return cap(job.trim().replace(/ · /g, ', '));
  return `${cap(m[1])} ${JOIN[m[1].toLowerCase()] ?? 'for'} ${m[2].replace(/ · /g, ', ')}`;
}

/** A stop's reason without the tool's own label ("refused, the balance is empty" → "the balance is empty"). */
export const reasonWords = (why: string): string => why.trim().replace(/^(?:refused|error|failed)\s*[,:]\s*/i, '');

const NUMBER: Record<string, number> = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, fifteen: 15, twenty: 20 };

/** Plain figures and no tool talk: "ten takes" → "10 takes", ", on cards" dropped (where they are is the row's link). */
export function plainWords(t: string): string {
  return t
    .replace(/\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty)\b(?= [a-z0-9-]+s\b)/gi, (w) => String(NUMBER[w.toLowerCase()]))
    .replace(/[,;:]?\s*(?:now\s+)?on (?:the )?cards\b\.?/gi, '')
    .replace(/\s+$/, '');
}

/** A line as the panel says it: a capital first letter, no bare tool labels. A burst's line is said again from its
 *  count and names (so the lines written by the first version read the same way); a job's line written as
 *  "<kind> · <what> failed: refused, <why>" becomes "<Kind> of/for <what> stopped: <why>". */
export function lineOf(e: Pick<BellEvent, 'kind' | 'title' | 'count' | 'items' | 'group'>): string {
  if (e.group && e.count && (e.kind === 'takes' || e.kind === 'full' || e.kind === 'music' || e.kind === 'cut')) return burstWords(e.kind, e.count, e.items);
  const t = plainWords(e.title.trim());
  const job = /^([a-z0-9][\w-]* · .+?) (failed|was stopped|stopped|finished)(?::\s*(.*))?$/i.exec(t);
  if (job) {
    const [, what, how, why] = job;
    const said = why ? (how === 'finished' ? why : reasonWords(why)) : '';
    return `${jobWords(what)} ${how === 'failed' && said ? 'stopped' : how}${said ? `: ${said}` : ''}`;
  }
  const stop = /^(.+?) (stopped|failed|was stopped): (.*)$/i.exec(t);
  if (stop) return cap(`${stop[1]} ${stop[2]}: ${reasonWords(stop[3])}`).replace(/ · /g, ', ');
  return cap(t.replace(/ · /g, ', '));
}

/** What a stop is about and why, from its fields or (an event written before) its line. */
export function stopParts(e: Pick<BellEvent, 'kind' | 'title' | 'subject' | 'reason'>): { subject?: string; reason?: string } {
  if (e.kind !== 'stopped') return {};
  if (e.subject || e.reason) return { subject: e.subject, reason: e.reason };
  const line = lineOf({ kind: e.kind, title: e.title });
  const m = /^(.+?) (?:stopped|failed|was stopped)(?::\s*(.*))?$/i.exec(line);
  return m ? { subject: m[1], ...(m[2] ? { reason: m[2] } : {}) } : {};
}

/** A new event, or more of a burst: an event of the same `group` whose newest part is within MERGE_MS of this one takes
 *  it in (its count grows, its names join, its time moves to now, so it reads as unread again; a stop in it pins it
 *  again); otherwise it is added. An event with an `id` already in the list replaces that one (a card's waits event
 *  coming back). Returns a new list. */
export function addEvent(list: BellEvent[], ev: BellEvent): BellEvent[] {
  if (ev.group) {
    const i = findLast(list, (e) => e.group === ev.group);
    const prev = i >= 0 ? list[i] : undefined;
    if (prev && ms(ev.at) - ms(prev.at) <= MERGE_MS && ms(ev.at) >= ms(prev.at) - MERGE_MS) {
      const count = (prev.count ?? 1) + (ev.count ?? 1);
      const items = [...new Set([...(prev.items ?? []), ...(ev.items ?? [])])].slice(0, ITEMS_KEPT);
      const merged: BellEvent = { ...prev, at: ms(ev.at) > ms(prev.at) ? ev.at : prev.at, count, ...(items.length ? { items } : {}),
        title: burstWords(ev.kind, count, items, ev.title), link: ev.link ?? prev.link,
        ...(ev.pinned ? { pinned: true } : {}), ...(ev.reason ? { reason: ev.reason } : {}), ...(count > 1 && ev.kind === 'stopped' ? { subject: undefined } : {}) };
      if (merged.subject === undefined) delete merged.subject;
      return [...list.slice(0, i), ...list.slice(i + 1), merged];
    }
  }
  const at = list.findIndex((e) => e.id === ev.id);
  const rest = at >= 0 ? [...list.slice(0, at), ...list.slice(at + 1)] : list;
  return [...rest, ev];
}

function findLast<T>(xs: T[], f: (x: T) => boolean): number {
  for (let i = xs.length - 1; i >= 0; i--) if (f(xs[i])) return i;
  return -1;
}

/** Held whatever the cap: a card still waiting, a stop not opened yet. */
const held = (e: BellEvent): boolean => !!e.waiting || !!e.pinned;

/** The cap: past BELL_CAP the oldest events go, a card still waiting or a pinned stop never. */
export function capEvents(list: BellEvent[], max = BELL_CAP): BellEvent[] {
  if (list.length <= max) return list;
  let drop = list.length - max;
  return list.filter((e) => {
    if (drop > 0 && !held(e)) { drop--; return false; }
    return true;
  });
}

/** Every event of `next` that is not the very object it was in `prev` (added or changed) gets the next change number. */
export function stamp(prev: BellEvent[], next: BellEvent[], rev: number): { events: BellEvent[]; rev: number } {
  const was = new Set(prev);
  let r = rev;
  const events = next.map((e) => (was.has(e) ? e : { ...e, rev: ++r }));
  return { events, rev: r };
}

/** Read: at or before the store's read mark, or seen on screen at its time (`readAt`). */
export const isUnread = (e: BellEvent, readUpTo: string | undefined): boolean =>
  (!readUpTo || ms(e.at) > ms(readUpTo)) && !(e.readAt && ms(e.at) <= ms(e.readAt));

/** The rows the panel says were on screen, `{id, at}` (the `at` it showed): each read at that time. A row whose event
 *  has grown since (a newer `at`) stays unread. Unknown ids are left out; at most PAGE * 3 at once. */
export function markSeen(list: BellEvent[], seen: { id: string; at: string }[]): BellEvent[] {
  const want = new Map<string, number>();
  for (const s of seen.slice(0, PAGE * 3)) if (s && typeof s.id === 'string' && Number.isFinite(Date.parse(s.at))) want.set(s.id, Date.parse(s.at));
  if (!want.size) return list;
  return list.map((e) => {
    const t = want.get(e.id);
    if (t === undefined || ms(e.at) > t || (e.readAt && ms(e.readAt) >= ms(e.at))) return e;
    return { ...e, readAt: e.at };
  });
}

const unpin = (e: BellEvent): BellEvent => { const c = { ...e }; delete c.pinned; return c; };

/** The user opened the event's place: a stop is no longer pinned (and is read), Alma's own waits line (no card) stops
 *  waiting. */
export function openEvent(list: BellEvent[], id: string): BellEvent[] {
  return list.map((e) => {
    if (e.id !== id) return e;
    if (e.pinned) return { ...unpin(e), readAt: e.at };
    if (e.waiting && !e.key) return { ...e, waiting: false, readAt: e.at };
    return e;
  });
}

/** "Mark all seen" (round 3): every row read (the store's read mark moves to the server's now) and the pinned stops let
 *  go. A card still waits until it is answered (or, Alma's own line, opened): the amber count keeps it. */
export function readAllEvents(list: BellEvent[]): BellEvent[] {
  return list.map((e) => (e.pinned ? unpin(e) : e));
}

/** "Mark all seen" has something to do: a row not read yet, or a stop pinned. A card waiting and read does not count. */
export const canMarkAll = (list: BellEvent[], readUpTo: string | undefined): boolean =>
  list.some((e) => e.pinned || isUnread(e, readUpTo));

// ---- One incident, one row

/** A card that arrives this soon after a job stopped, on the same film, is about that stop. */
export const INCIDENT_MS = 5 * 60_000;
/** …and one a little before it (the clocks of the hub and the job's end are not the same tick). */
const INCIDENT_BEFORE_MS = 60_000;

const norm = (s: string): string => s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

/** Does the card name the stop? Its whole subject ("S4 take 2", "Upscale of S3 to S9"), or the job's kind word with one
 *  of the ids it worked on ("upscale" and "S3"). */
function names(card: BellEvent, subject: string | undefined): boolean {
  if (!subject) return false;
  const c = ` ${norm(lineOf(card))} `;
  const s = norm(subject);
  if (s.length >= 4 && c.includes(` ${s} `)) return true;
  const words = s.split(' ');
  const kind = words[0];
  const ids = words.filter((w) => /^(?:s|c|l|v|p)\d+[a-z]?$/.test(w));
  return kind.length >= 4 && !/^\d/.test(kind) && c.includes(` ${kind} `) && ids.some((x) => c.includes(` ${x} `));
}

/** Which pinned stop each waiting card is about: same film, and the card names the stop or came within INCIDENT_MS of
 *  it. Only a pairing with no doubt is made: a stop that fits two cards equally, or a card that two stops fit, is left
 *  as two rows. Returns card id → stop. */
export function incidents(waiting: BellEvent[], stops: BellEvent[]): Map<string, BellEvent> {
  const pairs: [string, BellEvent][] = [];
  for (const st of stops) {
    if (!st.film) continue;
    const { subject } = stopParts(st);
    const same = waiting.filter((c) => c.film === st.film);
    const named = same.filter((c) => names(c, subject));
    const near = same.filter((c) => ms(c.at) >= ms(st.at) - INCIDENT_BEFORE_MS && ms(c.at) - ms(st.at) <= INCIDENT_MS);
    const pick = named.length === 1 ? named[0] : named.length === 0 && near.length === 1 ? near[0] : undefined;
    if (pick) pairs.push([pick.id, st]);
  }
  const byCard = new Map<string, BellEvent[]>();
  for (const [c, st] of pairs) byCard.set(c, [...(byCard.get(c) ?? []), st]);
  const out = new Map<string, BellEvent>();
  for (const [c, sts] of byCard) if (sts.length === 1) out.set(c, sts[0]);
  return out;
}

// ---- What the panel shows, and the bell's numbers

/** A waiting card with the stop it is about (its reason is the card's second line). */
export type BellRow = BellEvent & { cause?: { id: string; reason?: string; line: string } };

/** A film's cards waiting: shown as one row ("The Lighthouse · 4 waiting") that opens to its cards, or the one card. */
export interface FilmWaits { film: string; filmTitle: string; at: string; cards: BellRow[] }

export interface BellView {
  /** Cards waiting, newest first (a card about a stop carries it as `cause`). */
  waiting: BellRow[];
  /** …grouped by film: a film whose card carries a pinned stop first, then the film with the newest card first. */
  films: FilmWaits[];
  /** Stops not opened yet and not said by a card, newest first. */
  stopped: BellEvent[];
  /** Everything else, newest first. */
  rest: BellEvent[];
  /** What needs the user: cards waiting and stops not opened (one incident counted once). */
  needs: number;
  /** Other events not read yet. */
  news: number;
}

const newest = (a: BellEvent, b: BellEvent) => ms(b.at) - ms(a.at) || (a.id < b.id ? 1 : -1);

/** The panel's sections from the events: "Waiting for you" (by film), "Stopped", then the rest. */
export function bellView(list: BellEvent[], readUpTo?: string): BellView {
  const cards = list.filter((e) => e.waiting).sort(newest);
  const stops = list.filter((e) => e.pinned && !e.waiting).sort(newest);
  const pairs = incidents(cards, stops);
  const merged = new Set([...pairs.values()].map((s) => s.id));
  const waiting: BellRow[] = cards.map((c) => {
    const st = pairs.get(c.id);
    if (!st) return c;
    const { reason } = stopParts(st);
    return { ...c, cause: { id: st.id, ...(reason ? { reason } : {}), line: lineOf(st) } };
  });
  const films = new Map<string, FilmWaits>();
  for (const c of waiting) {
    const k = c.film ?? '';
    const f = films.get(k);
    if (f) f.cards.push(c);
    else films.set(k, { film: k, filmTitle: c.filmTitle ?? c.film ?? 'The app', at: c.at, cards: [c] });
  }
  const stopped = stops.filter((s) => !merged.has(s.id));
  const rest = list.filter((e) => !e.waiting && !e.pinned).sort(newest);
  // a film whose card carries a stop not opened yet goes first (the stop is in sight), the rest by their newest card
  const byFilm = [...films.values()];
  const order = [...byFilm.filter((f) => f.cards.some((c) => c.cause)), ...byFilm.filter((f) => !f.cards.some((c) => c.cause))];
  return { waiting, films: order, stopped, rest, needs: waiting.length + stopped.length, news: rest.filter((e) => isUnread(e, readUpTo)).length };
}

/** The bell's numbers: what needs the user (the amber count) and the other new events (a plain dot). */
export function bellCounts(store: Pick<BellStore, 'events' | 'readUpTo'>): { needs: number; news: number; waits: number; stopped: number } {
  const v = bellView(store.events, store.readUpTo);
  return { needs: v.needs, news: v.news, waits: v.waiting.length, stopped: v.stopped.length };
}

/** The bell's label (its title and aria-label): "Notifications: 10 waiting, 1 stopped, 4 new". */
export function bellLabelWords(c: { waits?: number; stopped?: number; news: number }): string {
  const parts = [c.waits ? `${c.waits} waiting` : '', c.stopped ? `${c.stopped} stopped` : '', c.news ? `${c.news} new` : ''].filter(Boolean);
  return `Notifications${parts.length ? `: ${parts.join(', ')}` : ''}`;
}

/** A film's group row has the unread mark when any of its cards is unread. */
export const filmUnread = (f: Pick<FilmWaits, 'cards'>, readUpTo: string | undefined): boolean => f.cards.some((c) => isUnread(c, readUpTo));

/** The order the panel shows (kept for the callers of the first version): what still waits first, then the rest. */
export function bellOrder(list: BellEvent[]): { waiting: BellEvent[]; rest: BellEvent[] } {
  return { waiting: list.filter((e) => e.waiting).sort(newest), rest: list.filter((e) => !e.waiting).sort(newest) };
}

// ---- Pages

/** Where a page ends: the last row's time and id (the list is newest first, ties by id). */
export const cursorOf = (e: Pick<BellEvent, 'at' | 'id'>): string => `${e.at}|${e.id}`;

/** One page of the panel: every pinned event (waiting or stopped), and of the rest the newest PAGE older than `before`
 *  (a cursor); `since` (a change number) instead: only the events added or changed after it, pinned or not. */
export function pageOf(store: BellStore, q: { before?: string; since?: number; limit?: number }): { pinned: BellEvent[]; events: BellEvent[]; more: boolean; rev: number } {
  const rev = store.rev ?? 0;
  if (typeof q.since === 'number' && Number.isFinite(q.since)) {
    const changed = store.events.filter((e) => (e.rev ?? 0) > q.since!).sort(newest);
    return { pinned: changed.filter(held), events: changed.filter((e) => !held(e)), more: false, rev };
  }
  const limit = Math.max(1, Math.min(PAGE * 3, q.limit ?? PAGE));
  const rest = store.events.filter((e) => !held(e)).sort(newest);
  let from = 0;
  if (q.before) {
    const [t, ...idp] = q.before.split('|');
    const id = idp.join('|');
    const bt = ms(t);
    from = rest.findIndex((e) => ms(e.at) < bt || (ms(e.at) === bt && e.id < id));
    if (from < 0) from = rest.length;
  }
  const page = rest.slice(from, from + limit);
  return { pinned: q.before ? [] : store.events.filter(held).sort(newest), events: page, more: from + limit < rest.length, rev };
}

// ---- Times

const dayStart = (t: number) => { const d = new Date(t); d.setHours(0, 0, 0, 0); return d.getTime(); };
const DAY = 86_400_000;

/** The rest grouped by day: "Today", "Yesterday", else "Mon 14 Dec". `now` for the tests. */
export function byDay(list: BellEvent[], now = Date.now()): { day: string; events: BellEvent[] }[] {
  const out: { day: string; events: BellEvent[] }[] = [];
  for (const e of list) {
    const day = dayWord(ms(e.at), now);
    const last = out[out.length - 1];
    if (last?.day === day) last.events.push(e);
    else out.push({ day, events: [e] });
  }
  return out;
}

function dayWord(t: number, now: number): string {
  const d = dayStart(t), today = dayStart(now);
  return d === today ? 'Today' : d === dayStart(today - DAY / 2) ? 'Yesterday'
    : new Date(d).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
}

/** "just now", "4 min ago", "3 h ago", "2 days ago". */
export function agoWords(iso: string, now = Date.now()): string {
  const s = Math.max(0, (now - ms(iso)) / 1000);
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86_400) return `${Math.floor(s / 3600)} h ago`;
  const d = Math.floor(s / 86_400);
  return d === 1 ? 'yesterday' : `${d} days ago`;
}

/** "23:40", the clock time. */
export const clockWords = (iso: string): string => new Date(ms(iso)).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', hour12: false });

/** A row's time: under "Today" (or no heading, today) how long ago; under any other day its clock time ("23:40"); with
 *  no heading and not today, the day and the clock ("Yesterday 23:40", "Mon 14 Dec 23:40"). */
export function whenWords(iso: string, day: string | undefined, now = Date.now()): string {
  if (day === 'Today') return agoWords(iso, now);
  if (day) return clockWords(iso);
  const t = ms(iso);
  return dayStart(t) === dayStart(now) ? agoWords(iso, now) : `${dayWord(t, now)} ${clockWords(iso)}`;
}

// ---- Seen on screen (the panel)

/** How long a row must stay on screen before it counts as seen. */
export const SEEN_DWELL_MS = 600;

/** Which rows were on screen long enough: a row enters (on screen) and leaves; `due` gives each one on screen for
 *  SEEN_DWELL_MS, once per time it showed (`<id>@<at>`: a burst that grows is seen again). */
export class SeenClock {
  private since = new Map<string, number>();
  private done = new Set<string>();
  constructor(private dwell = SEEN_DWELL_MS) {}
  enter(id: string, at: string, t: number): void {
    const k = `${id}@${at}`;
    if (!this.done.has(k) && !this.since.has(k)) this.since.set(k, t);
  }
  leave(id: string, at: string): void { this.since.delete(`${id}@${at}`); }
  /** A row no longer drawn is no longer on screen. */
  prune(alive: (id: string, at: string) => boolean): void {
    for (const k of [...this.since.keys()]) {
      const i = k.lastIndexOf('@');
      if (!alive(k.slice(0, i), k.slice(i + 1))) this.since.delete(k);
    }
  }
  /** Everything on screen now goes (the panel closed): nothing is seen by being open behind something else. */
  clear(): void { this.since.clear(); }
  due(t: number): { id: string; at: string }[] {
    const out: { id: string; at: string }[] = [];
    for (const [k, t0] of this.since) {
      if (t - t0 < this.dwell) continue;
      this.since.delete(k);
      this.done.add(k);
      const i = k.lastIndexOf('@');
      out.push({ id: k.slice(0, i), at: k.slice(i + 1) });
    }
    return out;
  }
}

// ---- What waits for the user

/** One item of a film's "Waiting for you", in the words the panel uses. */
export interface WaitDetail { title: string; link?: string }

/** The waits events of one film brought in line with its "Waiting for you" now (`keys`, derive.ts waitingKeys): an item
 *  new to the list is added (unread, waiting); one listed and no longer waiting is answered (kept, no longer waiting);
 *  one answered before and waiting again waits again, at `now`. Alma's own waits events (no key) are left alone. */
export function syncWaits(list: BellEvent[], film: string, filmTitle: string, keys: string[], describe: (key: string) => WaitDetail | undefined, now: string): BellEvent[] {
  const want = new Set(keys);
  let out = list.map((e) => (e.kind === 'waits' && e.film === film && e.key && e.waiting && !want.has(e.key) ? { ...e, waiting: false } : e));
  for (const key of keys) {
    const id = `waits:${film}:${key}`;
    const had = out.find((e) => e.id === id);
    if (had?.waiting) continue;
    const d = describe(key);
    out = addEvent(out, { id, kind: 'waits', film, filmTitle, key, waiting: true, at: now, title: d?.title ?? had?.title ?? 'Something waits for your answer', ...(d?.link ?? had?.link ? { link: d?.link ?? had?.link } : {}) });
  }
  return out;
}

// ---- What landed: a film's state compared with the last one seen

/** What the bell keeps of a film's state to compare the next one with: names only, never media. Grows only, so a take
 *  that went missing for one read (the drive slow to answer) and came back is not news twice. */
export interface FilmMarks {
  /** "<scene>/<take id>" of takes with their video. */
  takes: string[];
  /** Full-size files seen beside the takes (relative paths). */
  full: string[];
  /** "<scene>/<take id>" of takes that were refused or failed. */
  stopped: string[];
  /** The most music files seen at once. */
  music: number;
}

/** A take as the comparison needs it (FilmStateX's scenes; TakeRefX's `more.variants` hold the full-size files). */
export interface TakeLike { id: string; path?: string; stopped?: string; stoppedWhy?: string; more?: { variants?: string[] } }
export interface StateLike { scenes: { id: string; takes: TakeLike[] }[]; sound?: { counts?: Record<string, number> } }

/** The take's name as the user reads it: "S3 take 4", "S3 FIX sword · take 2". */
export function takeName(scene: string, id: string): string {
  return id.startsWith(scene) ? id.replace(/take(\d)/, 'take $1') : `${scene} ${id.replace(/take(\d)/, 'take $1')}`;
}

/** A take's full-size files: `…-1080p.mp4` and `…-1080p-up.mp4` beside its 480p (server/edit/fullsize.ts). */
export const FULL_RE = /-1080p(?:-up)?\.mp4$/i;

/** The marks of a state. */
export function marksOf(s: StateLike): FilmMarks {
  const takes: string[] = [], full: string[] = [], stopped: string[] = [];
  for (const sc of s.scenes ?? []) {
    for (const t of sc.takes ?? []) {
      const k = `${sc.id}/${t.id}`;
      if (t.path) takes.push(k);
      if (t.stopped) stopped.push(k);
      for (const v of t.more?.variants ?? []) if (FULL_RE.test(v)) full.push(v);
      if (t.path && FULL_RE.test(t.path)) full.push(t.path);
    }
  }
  return { takes, full, stopped, music: s.sound?.counts?.music ?? 0 };
}

/** What landed between two reads of a film, as events to add (not merged yet: addEvent merges bursts). With no earlier
 *  marks (the first read since the server started) nothing is news: the state is the baseline. Returns the marks to
 *  keep (the union, so nothing is news twice). */
export function landed(prev: FilmMarks | undefined, s: StateLike, base: { film: string; filmTitle: string; at: string }): { marks: FilmMarks; events: BellEvent[] } {
  const now = marksOf(s);
  if (!prev) return { marks: now, events: [] };
  const { film, filmTitle, at } = base;
  const root = `/films/${film}`;
  const events: BellEvent[] = [];
  const seen = { takes: new Set(prev.takes), full: new Set(prev.full), stopped: new Set(prev.stopped) };
  const scenes = (keys: string[]) => [...new Set(keys.map((k) => k.split('/')[0]))];
  const newTakes = now.takes.filter((k) => !seen.takes.has(k));
  if (newTakes.length) {
    events.push({ id: `takes:${film}:${ms(at)}`, kind: 'takes', film, filmTitle, at, group: `takes:${film}`, count: newTakes.length, items: scenes(newTakes),
      title: burstWords('takes', newTakes.length, scenes(newTakes)), link: `${root}/takes` });
  }
  const newFull = now.full.filter((p) => !seen.full.has(p));
  if (newFull.length) {
    const sc = [...new Set(newFull.map((p) => /\/(S\d+(?:\.\d+)?[A-Za-z]?|FIX-[^/]+)\//.exec(p)?.[1]).filter((x): x is string => !!x))];
    events.push({ id: `full:${film}:${ms(at)}`, kind: 'full', film, filmTitle, at, group: `full:${film}`, count: newFull.length, items: sc,
      title: burstWords('full', newFull.length, sc), link: `${root}/edit` });
  }
  const why = new Map<string, string | undefined>();
  for (const sc of s.scenes) for (const t of sc.takes) if (t.stopped) why.set(`${sc.id}/${t.id}`, t.stoppedWhy);
  const newStopped = now.stopped.filter((k) => !seen.stopped.has(k));
  for (const k of newStopped) {
    const [scene, ...rest] = k.split('/');
    const name = takeName(scene, rest.join('/'));
    const reason = why.get(k);
    const said = reason ? reasonWords(reason) : '';
    const line = `${name} stopped${said ? `: ${said}` : ''}`;
    events.push({ id: `stopped:${film}:${k}:${ms(at)}`, kind: 'stopped', film, filmTitle, at, group: `stopped:${film}`, count: 1, items: [name], title: line,
      pinned: true, subject: name, ...(said ? { reason: said } : {}), link: `${root}/scenes/${encodeURIComponent(scene)}` });
  }
  if (now.music > prev.music) {
    const n = now.music - prev.music;
    events.push({ id: `music:${film}:${ms(at)}`, kind: 'music', film, filmTitle, at, group: `music:${film}`, count: n, title: burstWords('music', n, undefined), link: `${root}/sound` });
  }
  const marks: FilmMarks = {
    takes: [...new Set([...prev.takes, ...now.takes])],
    full: [...new Set([...prev.full, ...now.full])],
    stopped: [...new Set([...prev.stopped, ...now.stopped])],
    music: Math.max(prev.music, now.music),
  };
  return { marks, events };
}

// ---- Checking what comes from outside (the store file, Alma's inbox, the panel's requests)

const str = (v: unknown, max: number): string | undefined => (typeof v === 'string' && v.trim() ? v.trim().replace(/\s+/g, ' ').slice(0, max) : undefined);
const iso = (v: unknown): string | undefined => (typeof v === 'string' && Number.isFinite(Date.parse(v)) ? new Date(Date.parse(v)).toISOString() : undefined);

/** A stored event as it was written, or undefined when it does not read as one. */
export function cleanEvent(raw: unknown): BellEvent | undefined {
  if (!raw || typeof raw !== 'object') return undefined;
  const r = raw as Record<string, unknown>;
  const id = str(r.id, 300), title = str(r.title, 300), at = iso(r.at);
  const kind = BELL_KINDS.find((k) => k === r.kind);
  if (!id || !title || !at || !kind) return undefined;
  const link = str(r.link, 400);
  return {
    id, kind, title, at,
    ...(str(r.film, 120) ? { film: str(r.film, 120) } : {}),
    ...(str(r.filmTitle, 120) ? { filmTitle: str(r.filmTitle, 120) } : {}),
    ...(link && link.startsWith('/') ? { link } : {}),
    ...(str(r.group, 200) ? { group: str(r.group, 200) } : {}),
    ...(typeof r.count === 'number' && r.count > 0 ? { count: Math.floor(r.count) } : {}),
    ...(Array.isArray(r.items) ? { items: r.items.filter((x): x is string => typeof x === 'string').slice(0, ITEMS_KEPT) } : {}),
    ...(r.waiting === true ? { waiting: true } : {}),
    ...(str(r.key, 300) ? { key: str(r.key, 300) } : {}),
    ...(r.pinned === true ? { pinned: true } : {}),
    ...(str(r.subject, 200) ? { subject: str(r.subject, 200) } : {}),
    ...(str(r.reason, 300) ? { reason: str(r.reason, 300) } : {}),
    ...(iso(r.readAt) ? { readAt: iso(r.readAt) } : {}),
    ...(typeof r.rev === 'number' && Number.isFinite(r.rev) && r.rev > 0 ? { rev: Math.floor(r.rev) } : {}),
  };
}

/** The store file as it was written; anything that does not read is left out. */
export function cleanStore(raw: unknown): BellStore {
  const r = (raw && typeof raw === 'object' ? raw : {}) as Record<string, unknown>;
  const events = Array.isArray(r.events) ? r.events.map(cleanEvent).filter((e): e is BellEvent => !!e) : [];
  const b = r.build as Record<string, unknown> | undefined;
  return {
    events: capEvents(events),
    ...(iso(r.readUpTo) ? { readUpTo: iso(r.readUpTo) } : {}),
    // the change number: the store's, else the highest an event carries (a file written by the first version: 0)
    rev: Math.max(typeof r.rev === 'number' && Number.isFinite(r.rev) ? Math.floor(r.rev) : 0, ...events.map((e) => e.rev ?? 0)),
    ...(b && typeof b.id === 'string' ? { build: { id: b.id, ...(typeof b.commit === 'string' ? { commit: b.commit } : {}) } } : {}),
  };
}

/** A line Alma added (scripts/notify-add.ts → the inbox): `{film, kind: info|stopped|waits, title, link?}`. The link is
 *  written as chat links are ("page:edit", "page:scenes/S3", or an app path), turned into a path by `toPath`. */
export const ADD_KINDS = ['info', 'stopped', 'waits'] as const;
export type AddKind = (typeof ADD_KINDS)[number];
export interface BellAdd { film: string; kind: AddKind; title: string; link?: string; at?: string }

export function cleanAdd(raw: unknown): BellAdd | string {
  if (!raw || typeof raw !== 'object') return 'not an object';
  const r = raw as Record<string, unknown>;
  const film = str(r.film, 120);
  if (!film || !/^[a-z0-9][a-z0-9-]*$/.test(film)) return '--film: a film slug (lower case, digits and dashes)';
  const kind = ADD_KINDS.find((k) => k === r.kind);
  if (!kind) return `--kind: one of ${ADD_KINDS.join(', ')}`;
  const title = str(r.title, 200);
  if (!title) return '--title: one line saying what happened';
  const link = str(r.link, 300);
  if (link && !/^(page:|\/films\/|\/library|\/workshop|\/settings)/.test(link)) return '--link: a page link as chat links are written (page:edit, page:scenes/S3) or an app path';
  return { film, kind, title, ...(link ? { link } : {}), ...(iso(r.at) ? { at: iso(r.at) } : {}) };
}
