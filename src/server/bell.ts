// The bell's events: kept by the server so every browser and the phone agree and a reload loses
// nothing. One list for every film, in the harness's own data folder (HARNESS_DIR/bell.json; never in a film folder),
// written a temp file then a rename; in sample-data mode (MOCK=boards) kept in memory, seeded with one event of each kind.
// Every event is derived by the server from what it already watches, so none depends on Alma remembering to write it:
//   - a card or a pick that waits for the user: the notify hub's count of each film's "Waiting for you" (notify.ts apply);
//   - a background job (sub-agent) finished, stopped or failed: the hub's task events;
//   - takes, full-size takes and music takes landed, a take refused: each film state built afresh (the folder watcher,
//     the hub's count after Alma's turns and jobs), compared with the last one seen (lib/bell.ts landed; the first one
//     after the server starts is only the baseline);
//   - Alma changed the cut: her drop or her hand-written version taken in by the cut watcher (server/edit/watch.ts);
//   - Alma finished a turn while the user was elsewhere: the hub's turn notices, held a moment so a page watching that
//     film can say it saw it (POST /api/notify/bell {seen});
//   - the app was updated: the running build (HARNESS_DIST/HARNESS_BUILD.json, written by scripts/build-live.sh) is not
//     the one the list last saw, with the commits between them;
//   - a line Alma adds herself (scripts/notify-add.ts): a file in HARNESS_DIR/bell-inbox/, taken in and removed.
// The bell's two numbers (`needs`: cards waiting and stops not opened yet; `news`: the other events not read) reach every
// open page on GET /api/notify (`event: bell`); the list itself is read a page at a time when the panel opens (GET
// /api/notify/bell), and while it is open only what changed since (?since=<rev>). Round 2: a stop is
// pinned until opened, rows are read one by one as they were on screen, every change gets a change number (`rev`).
// The file written by the first version is read as it is (no pins, no change numbers: lib/bell.ts cleanStore).
import { execFile } from 'node:child_process';
import { promises as fsp, mkdirSync, readFileSync, renameSync, watch, type FSWatcher } from 'node:fs';
import path from 'node:path';
import {
  addEvent, bellCounts, burstWords, capEvents, cleanAdd, cleanStore, jobWords, landed, markSeen, openEvent, pageOf, readAllEvents, reasonWords, stamp, syncWaits,
  type BellEvent, type BellStore, type FilmMarks, type StateLike, type WaitDetail,
} from '@/lib/bell';
import { isMock, mockFilms } from '@/fixtures/mock';
import { harnessConfig } from './config';
import { findFilm } from './films/registry';
import type { TaskCard } from './types';
import { childEnv } from './childEnv';

export type BellNumbers = { needs: number; news: number; waits: number; stopped: number };
export type BellCountsListener = (c: BellNumbers) => void;

/** How long a finished turn waits for a page watching its film to say it saw it, before it goes in the list. */
const TURN_HOLD_MS = 4000;
const WRITE_MS = 250;
const FILE = 'bell.json';
const INBOX = 'bell-inbox';

const firstLine = (text: string | undefined, max = 120): string => {
  const line = (text ?? '').split('\n').map((l) => l.replace(/^(?:[#>*-]+\s+|\d+[.)]\s+)/, '').replace(/[*_`]/g, '').trim()).find(Boolean) ?? '';
  return line.length > max ? `${line.slice(0, max - 1)}…` : line;
};

/** Where a film's thread is: the film's page with Alma's column open (on the phone too: NotifyToggle reads #thread). */
export const threadLink = (film: string): string => (film === 'library' ? '/library#thread' : film === 'settings' ? '/settings' : `/films/${film}#thread`);

class Bell {
  private store: BellStore = { events: [] };
  private started = false;
  private listeners = new Set<BellCountsListener>();
  private marks = new Map<string, FilmMarks>();
  private titles = new Map<string, string>();
  private held = new Map<string, { ev: BellEvent; timer: ReturnType<typeof setTimeout> }>();
  private writeTimer: ReturnType<typeof setTimeout> | null = null;
  private inbox: FSWatcher | null = null;
  private drainTimer: ReturnType<typeof setTimeout> | null = null;

  private file(): string { return path.join(harnessConfig().harnessDir, FILE); }

  /** Reads the list once (or seeds the samples), checks the build, opens Alma's inbox. */
  start(): void {
    if (this.started) return;
    this.started = true;
    if (isMock()) this.store = seedSamples();
    else {
      let text: string | undefined;
      try { text = readFileSync(this.file(), 'utf8'); } catch { /* no list yet */ }
      if (text === undefined) { this.store = { events: [], readUpTo: new Date().toISOString() }; this.save(); }
      else {
        // the file as it is, whichever version wrote it (lib/bell.ts cleanStore); one that does not read at all is kept
        // aside (bell.json.unread-<time>), never written over
        try { this.store = cleanStore(JSON.parse(text)); }
        catch {
          try { renameSync(this.file(), `${this.file()}.unread-${Date.now()}`); } catch { /* left where it is */ }
          this.store = { events: [], readUpTo: new Date().toISOString() };
          this.save();
        }
      }
      void this.checkBuild();
    }
    this.openInbox();
  }

  dispose(): void {
    this.inbox?.close();
    this.inbox = null;
    for (const h of this.held.values()) clearTimeout(h.timer);
    if (this.writeTimer) { clearTimeout(this.writeTimer); void this.writeNow(); }
  }

  /** Takes over an older bell's list and listeners (a dev hot reload). */
  adopt(old: unknown): void {
    const o = old as Partial<{ store: BellStore; listeners: Set<BellCountsListener>; marks: Map<string, FilmMarks>; started: boolean }>;
    if (o.store) this.store = o.store;
    if (o.listeners) for (const fn of o.listeners) this.listeners.add(fn);
    if (o.marks instanceof Map) this.marks = new Map(o.marks);
    if (o.started) { this.started = true; this.openInbox(); }
  }

  subscribe(fn: BellCountsListener): () => void {
    this.start();
    this.listeners.add(fn);
    return () => { this.listeners.delete(fn); };
  }

  counts(): BellNumbers { this.start(); return bellCounts(this.store); }

  /** A page of the list for the panel (lib/bell.ts pageOf): every pinned event and the newest PAGE of the rest older
   *  than `before`, or only what changed after `since`; with the read mark and the numbers. */
  list(q: { before?: string; since?: number; limit?: number } = {}): ReturnType<typeof pageOf> & { readUpTo?: string } & BellNumbers {
    this.start();
    return { ...pageOf(this.store, q), ...(this.store.readUpTo ? { readUpTo: this.store.readUpTo } : {}), ...bellCounts(this.store) };
  }

  /** Everything at or before `at` is read (never moves back); no `at`: everything now. (The first version's panel.) */
  read(at?: string): void {
    this.start();
    const t = at && Number.isFinite(Date.parse(at)) ? Math.min(Date.parse(at), Date.now()) : Date.now();
    if (this.store.readUpTo && Date.parse(this.store.readUpTo) >= t) return;
    this.store = { ...this.store, readUpTo: new Date(t).toISOString() };
    this.changed();
  }

  /** The rows the panel had on screen (`{id, at}` as it showed them): each read, nothing else. */
  readSeen(seen: { id: string; at: string }[]): void {
    this.start();
    this.setEvents(markSeen(this.store.events, seen));
  }

  /** "Mark all seen": every row read up to the server's now (returned: the panel takes its time from it), the pinned
   *  stops let go; the cards still wait. */
  readAll(): string {
    this.start();
    const now = new Date().toISOString();
    this.store = { ...this.store, readUpTo: now };
    if (!this.setEvents(readAllEvents(this.store.events))) this.changed();
    return now;
  }

  /** The user opened an event's place from the panel: a stop is let go (and read), a waits line Alma added herself (no
   *  card) stops waiting. */
  opened(id: string): void {
    this.start();
    this.setEvents(openEvent(this.store.events, id));
  }

  /** A page that was looking at the film when Alma's turn ended saw it: it does not go in the list. */
  seen(id: string): void {
    const h = this.held.get(id);
    if (!h) return;
    clearTimeout(h.timer);
    this.held.delete(id);
  }

  // ---- what the server derives

  /** A film's "Waiting for you" as the hub counted it (keys: derive.ts waitingKeys). */
  async waits(film: string, keys: string[], describe?: (key: string) => WaitDetail | undefined): Promise<void> {
    this.start();
    const title = await this.titleOf(film);
    this.setEvents(syncWaits(this.store.events, film, title, keys, describe ?? (() => undefined), new Date().toISOString()));
  }

  /** A film state built afresh: what landed since the last one (the first is the baseline). */
  async fromState(film: string, s: StateLike): Promise<void> {
    this.start();
    const prev = this.marks.get(film);
    if (!prev) { this.marks.set(film, landed(undefined, s, { film, filmTitle: film, at: '' }).marks); return; }
    const title = await this.titleOf(film);
    const { marks, events } = landed(prev, s, { film, filmTitle: title, at: new Date().toISOString() });
    this.marks.set(film, marks);
    for (const ev of events) this.add(ev);
  }

  /** A sub-agent ended: finished (with its first line), or stopped or failed (with its reason when it gave one). */
  async task(film: string, t: TaskCard): Promise<void> {
    this.start();
    const raw = t.title.replace(/^Alma\s*›\s*/, '').trim();
    const job = raw ? jobWords(raw) : 'A background job';
    const said = firstLine(t.result?.text, 110);
    const failed = t.state === 'failed';
    const stopped = failed && t.liveLine === 'stopped';
    const why = failed && !stopped ? reasonWords(said || (t.liveLine && t.liveLine !== 'stopped' ? firstLine(t.liveLine, 110) : '')) : '';
    const title = failed ? `${job} ${stopped ? 'was stopped' : why ? 'stopped' : 'failed'}${why ? `: ${why}` : ''}` : `${job} finished${said ? `: ${said}` : ''}`;
    this.add({ id: `task:${t.id}`, kind: failed ? 'stopped' : 'task', film, filmTitle: await this.titleOf(film), title, at: t.endedAt ?? new Date().toISOString(), link: threadLink(film),
      ...(failed ? { pinned: true, subject: job, ...(why ? { reason: why } : {}) } : {}) });
  }

  /** Alma finished a turn (`id`: the notice's, "turn:<event id>"): in the list unless a page watching the film says it
   *  saw it within a moment. Turns close together merge ("Alma replied 3 times"). */
  async turn(film: string, id: string, ok: boolean, said: string): Promise<void> {
    this.start();
    const line = ok ? `Alma replied${said && said !== 'finished' ? `: ${said}` : ''}` : 'Alma’s turn failed';
    const ev: BellEvent = { id, kind: 'turn', film, filmTitle: await this.titleOf(film), title: line, at: new Date().toISOString(), group: `turn:${film}`, count: 1, link: threadLink(film) };
    const timer = setTimeout(() => { this.held.delete(id); this.add(ev); }, TURN_HOLD_MS);
    timer.unref?.();
    this.held.set(id, { ev, timer });
  }

  /** Alma's change taken into the cut (the cut watcher: her drop, or a version she wrote by hand). */
  async cut(film: string, version: string | undefined): Promise<void> {
    this.start();
    const items = version ? [version] : [];
    this.add({ id: `cut:${film}:${Date.now()}`, kind: 'cut', film, filmTitle: await this.titleOf(film), title: burstWords('cut', 1, items), at: new Date().toISOString(),
      group: `cut:${film}`, count: 1, ...(items.length ? { items } : {}), link: `/films/${film}/edit` });
  }

  /** Adds an event (merging a burst) and tells the pages. */
  add(ev: BellEvent): void {
    this.start();
    this.setEvents(addEvent(this.store.events, ev));
  }

  /** The events changed: capped, each added or changed one given the next change number, saved, the pages told.
   *  False when nothing changed. */
  private setEvents(next: BellEvent[]): boolean {
    if (sameList(next, this.store.events)) return false;
    const { events, rev } = stamp(this.store.events, capEvents(next), this.store.rev ?? 0);
    this.store = { ...this.store, events, rev };
    this.changed();
    return true;
  }

  /** Sample data only: the samples again (the browser test starts from them); `quiet`: only what needs nobody (no card
   *  waiting, no stop pinned), for the bell's plain dot. */
  reseed(quiet = false): void {
    if (!isMock()) return;
    // the change numbers go on from the list's, so an open panel takes the samples in as changes
    const s = seedSamples(), from = this.store.rev ?? 0;
    const events = (quiet ? s.events.filter((e) => !e.waiting && !e.pinned) : s.events).map((e) => ({ ...e, rev: from + (e.rev ?? 0) }));
    this.store = { ...s, events, rev: from + (s.rev ?? 0) };
    this.changed();
  }

  // ---- the app's build

  /** The running build (HARNESS_DIST, set by scripts/start-live.sh) against the one the list last saw: another one is
   *  "The app was updated", with the commit subjects between the two when git answers quickly. Nothing under `next dev`. */
  private async checkBuild(): Promise<void> {
    const dist = process.env.HARNESS_DIST;
    if (!dist) return;
    let now: { id?: unknown; commit?: unknown };
    try { now = JSON.parse(await fsp.readFile(path.resolve(/*turbopackIgnore: true*/ process.cwd(), dist, 'HARNESS_BUILD.json'), 'utf8')) as typeof now; } catch { return; }
    if (typeof now.id !== 'string') return;
    const was = this.store.build;
    const build = { id: now.id, ...(typeof now.commit === 'string' ? { commit: now.commit } : {}) };
    this.store = { ...this.store, build };
    if (!was || was.id === build.id) { this.save(); return; }
    const subjects = was.commit && build.commit && was.commit !== build.commit ? await commitSubjects(was.commit, build.commit) : [];
    const short = subjects.slice(0, 2).map((x) => (x.length > 70 ? `${x.slice(0, 69)}…` : x));
    const title = short.length ? `The app was updated: ${short.join('; ')}${subjects.length > 2 ? `; and ${subjects.length - 2} more` : ''}` : 'The app was updated';
    this.add({ id: `app:${build.id}`, kind: 'app', title: title.length > 280 ? `${title.slice(0, 279)}…` : title, at: new Date().toISOString() });
  }

  // ---- Alma's inbox (scripts/notify-add.ts)

  private openInbox(): void {
    if (this.inbox) return;
    const dir = path.join(harnessConfig().harnessDir, INBOX);
    try {
      mkdirSync(dir, { recursive: true });
      this.inbox = watch(dir, { persistent: false }, () => this.drainSoon());
      this.inbox.on('error', () => { this.inbox?.close(); this.inbox = null; });
    } catch { return; }
    this.drainSoon();
  }

  private drainSoon(): void {
    if (this.drainTimer) return;
    this.drainTimer = setTimeout(() => { this.drainTimer = null; void this.drain(); }, 150);
    this.drainTimer.unref?.();
  }

  private async drain(): Promise<void> {
    const dir = path.join(harnessConfig().harnessDir, INBOX);
    const names = (await fsp.readdir(dir).catch(() => [] as string[])).filter((n) => n.endsWith('.json')).sort();
    for (const name of names) {
      const f = path.join(dir, name);
      let raw: unknown;
      try { raw = JSON.parse(await fsp.readFile(f, 'utf8')); } catch { raw = undefined; }
      await fsp.unlink(f).catch(() => undefined);
      const a = cleanAdd(raw);
      if (typeof a === 'string') continue;
      const link = a.link && a.link.startsWith('/') ? a.link : undefined;
      this.add({ id: `info:${a.film}:${name.replace(/\.json$/, '')}`, kind: a.kind, film: a.film, filmTitle: await this.titleOf(a.film), title: a.title, at: a.at ?? new Date().toISOString(),
        ...(link ? { link } : {}), ...(a.kind === 'waits' ? { waiting: true } : {}), ...(a.kind === 'stopped' ? { pinned: true } : {}) });
    }
  }

  // ---- inside

  /** The film's name as the films list has it ("The Lighthouse"); the slug when it cannot be read. */
  private async titleOf(film: string): Promise<string> {
    const hit = this.titles.get(film);
    if (hit) return hit;
    let t = film === 'library' ? 'Library' : film === 'settings' ? 'Settings' : film;
    try {
      const ref = isMock() ? mockFilms().find((f) => f.slug === film) : film === 'library' || film === 'settings' ? undefined : await findFilm(film);
      if (ref?.title) t = ref.title;
    } catch { /* the slug stands in */ }
    this.titles.set(film, t);
    return t;
  }

  private changed(): void {
    this.save();
    // the pages are told every change of the list (an open panel reads it again), the numbers with it
    const c = bellCounts(this.store);
    for (const fn of this.listeners) {
      try { fn(c); } catch { /* a closed stream */ }
    }
  }

  private save(): void {
    if (isMock() || this.writeTimer) return;
    this.writeTimer = setTimeout(() => { this.writeTimer = null; void this.writeNow(); }, WRITE_MS);
    this.writeTimer.unref?.();
  }

  private async writeNow(): Promise<void> {
    if (isMock()) return;
    const f = this.file();
    const tmp = `${f}.${process.pid}.tmp`;
    try {
      await fsp.mkdir(path.dirname(f), { recursive: true });
      await fsp.writeFile(tmp, `${JSON.stringify(this.store)}\n`);
      await fsp.rename(tmp, f);
    } catch { /* the list stays in memory; the next change writes again */ }
  }
}

const sameList = (a: BellEvent[], b: BellEvent[]): boolean => a.length === b.length && a.every((e, i) => e === b[i]);

/** The subjects of the commits from `from` to `to` (newest first), when git answers within two seconds. */
function commitSubjects(from: string, to: string): Promise<string[]> {
  if (!/^[0-9a-f]{7,40}$/.test(from) || !/^[0-9a-f]{7,40}$/.test(to)) return Promise.resolve([]);
  return new Promise((resolve) => {
    execFile('git', ['log', '--no-merges', '--format=%s', '-n', '20', `${from}..${to}`], { env: childEnv(), cwd: process.cwd(), timeout: 2000 }, (err, out) => {
      resolve(err ? [] : String(out).split('\n').map((l) => l.replace(/\s*\(ASKS \d+\)\s*$/, '').trim()).filter(Boolean));
    });
  });
}

/** The samples (MOCK=boards): one event of each kind, and what round 2 shows: cards waiting on five films (four on one,
 *  one alone on another), a stop said again by the card that came with it (one row), a stop from last night far down by
 *  time (pinned), and a day and a half of history (the older ones read) so the list scrolls. */
function seedSamples(): BellStore {
  const now = Date.now();
  const ago = (min: number) => new Date(now - min * 60_000).toISOString();
  // last night at 23:40, local time: under "Yesterday" it reads as its clock time
  const lastNight = new Date(now); lastNight.setDate(lastNight.getDate() - 1); lastNight.setHours(23, 40, 0, 0);
  const films = mockFilms();
  const t = (slug: string) => films.find((f) => f.slug === slug)?.title ?? slug;
  const A = 'sample-left-1080', B = 'the-lighthouse', C = 'sample-cast', M = 'sample-day1-takes', H = 'sample-story-asks', T = 'sample-sound-picks', R = 'sample-release-open';
  const ev = (e: Omit<BellEvent, 'filmTitle'>): BellEvent => (e.film ? { ...e, filmTitle: t(e.film) } : e);
  const card = (film: string, n: number, title: string, min: number, link: string): BellEvent => ev({ id: `info:${film}:card-${n}`, kind: 'waits', film, title, at: ago(min), waiting: true, link });
  const events: BellEvent[] = [
    // two days ago and yesterday (read)
    ev({ id: 'takes:sample-0', kind: 'takes', film: H, title: '', at: ago(60 * 50), group: `takes:${H}`, count: 6, items: ['S1', 'S2', 'S4'], link: `/films/${H}/takes` }),
    ev({ id: 'task:sample-0', kind: 'task', film: H, title: 'voices · C02 finished: three voices designed', at: ago(60 * 49), link: threadLink(H) }),
    ev({ id: 'stopped:sample-0', kind: 'stopped', film: T, title: 'S2 take 3 stopped: the prompt was refused', subject: 'S2 take 3', reason: 'the prompt was refused', at: ago(60 * 47), link: `/films/${T}/scenes/S2` }),
    ev({ id: 'cut:sample-0', kind: 'cut', film: H, title: '', at: ago(60 * 46), group: `cut:${H}`, count: 2, items: ['v8', 'v9'], link: `/films/${H}/edit` }),
    ev({ id: 'app:sample', kind: 'app', title: 'The app was updated: the bell in the header lists the latest events of every film', at: ago(60 * 26) }),
    ev({ id: 'task:sample-1', kind: 'task', film: B, title: 'music · S7 round 2 finished: eight takes from the string seed', at: ago(60 * 25), link: threadLink(B) }),
    ev({ id: 'full:sample-0', kind: 'full', film: R, title: '', at: ago(60 * 24.5), group: `full:${R}`, count: 4, items: ['S1', 'S2', 'S3', 'S5'], link: `/films/${R}/edit` }),
    ev({ id: 'turn:sample-0', kind: 'turn', film: R, title: 'Alma replied: the four full-size takes are in the cut as v14', at: ago(60 * 24), group: `turn:${R}`, count: 1, link: threadLink(R) }),
    // last night: a paid job stopped and nobody opened it (pinned, far down by time)
    ev({ id: 'task:sample-night', kind: 'stopped', film: R, title: 'Upscale of S1 to S6 stopped: the balance is empty', subject: 'Upscale of S1 to S6', reason: 'the balance is empty', pinned: true, at: lastNight.toISOString(), link: threadLink(R) }),
    ev({ id: 'music:sample-0', kind: 'music', film: T, title: '', at: ago(60 * 20), group: `music:${T}`, count: 4, link: `/films/${T}/sound` }),
    ev({ id: 'takes:sample-2', kind: 'takes', film: M, title: '', at: ago(60 * 6), group: `takes:${M}`, count: 3, items: ['S5'], link: `/films/${M}/takes` }),
    ev({ id: 'task:sample-2', kind: 'task', film: M, title: 'faces · C03 round 1 finished: twenty faces landed', at: ago(60 * 3), link: threadLink(M) }),
    ev({ id: 'turn:sample-1', kind: 'turn', film: C, title: 'Alma replied: the three faces for C02 are on the Character page', at: ago(95), group: `turn:${C}`, count: 1, link: threadLink(C) }),
    ev({ id: 'cut:sample-1', kind: 'cut', film: A, title: '', at: ago(70), group: `cut:${A}`, count: 3, items: ['v24', 'v25', 'v26'], link: `/films/${A}/edit` }),
    // one incident: the upscale stopped, and the card that came with it says what to do (one row, the card)
    ev({ id: 'stopped:sample-1', kind: 'stopped', film: A, title: 'upscale · S3 to S9 failed: refused, the balance is empty', pinned: true, at: ago(62), link: threadLink(A) }),
    card(A, 1, 'Top up the credits, then say go: the upscale runs again', 60, `/films/${A}/edit`),
    // the unread ones
    ev({ id: 'music:sample-1', kind: 'music', film: B, title: '', at: ago(31), group: `music:${B}`, count: 10, link: `/films/${B}/sound` }),
    ev({ id: 'full:sample-1', kind: 'full', film: A, title: '', at: ago(12), group: `full:${A}`, count: 7, items: ['S3', 'S4', 'S5', 'S7', 'S8', 'S9', 'S10'], link: `/films/${A}/edit` }),
    ev({ id: 'takes:sample-1', kind: 'takes', film: C, title: '', at: ago(6), group: `takes:${C}`, count: 2, items: ['S2'], link: `/films/${C}/takes` }),
    ev({ id: 'info:sample-2', kind: 'info', film: B, title: 'The 1080p master of cut v12 is rendering; about 20 minutes', at: ago(2), link: `/films/${B}/finish` }),
    // cards waiting on five films
    card(M, 1, 'Pick one: C03, the Professor face', 3, `/films/${M}/character/C03`),
    card(M, 2, 'Pick one: C04, the Student face', 9, `/films/${M}/character/C04`),
    card(M, 3, 'Pick a voice for C02, the Mother', 26, `/films/${M}/character/C02`),
    card(M, 4, 'Say yes to the S5 takes before the 1080p', 41, `/films/${M}/takes`),
    card(B, 1, 'Pick one: C01, Maren face', 40, `/films/${B}/character/C01`),
    card(B, 2, 'Pick the S7 music from 10 takes', 30, `/films/${B}/sound`),
    card(H, 1, 'Pick the location for L02, the lamp room', 55, `/films/${H}/locations`),
    card(H, 2, 'Lock the script: two lines changed', 80, `/films/${H}/story`),
    // one card of the film's own "Waiting for you" (a key): read or not, it waits until answered
    ev({ id: `waits:${T}:card:s2-reshoot`, kind: 'waits', film: T, key: 'card:s2-reshoot', title: 'Say go for the S2 reshoot (96 credits)', at: ago(15), waiting: true, link: `/films/${T}/scenes/S2` }),
  ];
  // the bursts say their line from their count and names, as the server writes them
  const said = events.map((e) => (e.title ? e : { ...e, title: burstWords(e.kind, e.count ?? 1, e.items) }));
  const sorted = said.sort((a, b) => Date.parse(a.at) - Date.parse(b.at)).map((e, i) => ({ ...e, rev: i + 1 }));
  return { events: sorted, readUpTo: ago(50), rev: sorted.length };
}

// one bell per process; a dev hot reload replaces it and takes over the list
const BELL_VERSION = 2;
const g = globalThis as unknown as { __bell?: { bell: Bell; version: number } };

export function bell(): Bell {
  const cur = g.__bell;
  if (cur && cur.version === BELL_VERSION && cur.bell instanceof Bell) return cur.bell;
  try { (cur?.bell as { dispose?: () => void } | undefined)?.dispose?.(); } catch { /* an older bell */ }
  const b = new Bell();
  if (cur) b.adopt(cur.bell);
  g.__bell = { bell: b, version: BELL_VERSION };
  return b;
}

/** The cut watcher's word that Alma's change was taken in (server/edit/watch.ts): her drop (`takeIn`'s answer) or a
 *  version she wrote by hand (`takeInVersion`'s, a step whose words start "Alma: "). The user's own changes never come
 *  here. */
type Dropped = { taken?: boolean; same?: boolean; version?: string };
export function noteAlmaCut(film: string, r: { answer?: Dropped; already?: boolean } | { version: string; took?: string; words?: string } | undefined): void {
  if (!r) return;
  if ('answer' in r || 'already' in r) {
    const a = (r as { answer?: Dropped; already?: boolean });
    if (!a.already && a.answer?.taken === true && !a.answer.same) void bell().cut(film, a.answer.version).catch(() => undefined);
    return;
  }
  const v = r as { version: string; took?: string; words?: string };
  if (v.took === 'step' && (v.words ?? '').startsWith('Alma: ')) void bell().cut(film, v.version).catch(() => undefined);
}
