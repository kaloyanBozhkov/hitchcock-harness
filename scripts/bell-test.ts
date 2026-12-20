// npx tsx scripts/bell-test.ts
// The header bell's rules: a burst landing together is one event ("7 full-size takes
// landed"), a film's first state after the server starts is only the baseline, what waits for the user is listed and
// stays waiting until answered (read or not), the order (waiting first, then newest first), the unread count, the cap,
// and what Alma's own line may say (scripts/notify-add.ts).
import assert from 'node:assert/strict';
import {
  addEvent, agoWords, bellCounts, bellOrder, bellView, BELL_CAP, burstWords, byDay, capEvents, cleanAdd, cleanStore, clockWords, cursorOf, incidents, isUnread,
  landed, lineOf, markSeen, bellLabelWords, canMarkAll, filmUnread, plainWords, MERGE_MS, namesWords, openEvent, PAGE, pageOf, readAllEvents, SeenClock, SEEN_DWELL_MS, stamp, syncWaits, whenWords,
  type BellEvent, type StateLike,
} from '../src/lib/bell';

let n = 0;
const check = (name: string, fn: () => void) => { fn(); n++; console.log(`PASS ${name}`); };

const T0 = Date.parse('2026-12-15T10:00:00Z');
const at = (min: number) => new Date(T0 + min * 60_000).toISOString();
const base = (min: number) => ({ film: 'the-lighthouse', filmTitle: 'The Lighthouse', at: at(min) });
const take = (id: string, o: Partial<{ path: string; stopped: string; stoppedWhy: string; variants: string[] }> = {}) =>
  ({ id, ...(o.path ? { path: o.path } : {}), ...(o.stopped ? { stopped: o.stopped, stoppedWhy: o.stoppedWhy } : {}), more: { variants: o.variants ?? [] } });
const G = 'generations';
const v480 = (s: string, k: number) => `${G}/${s}/takes/take${k}/${s}-take${k}-480p.mp4`;
const v1080 = (s: string, k: number) => `${G}/${s}/takes/take${k}/${s}-take${k}-1080p-up.mp4`;
const state = (scenes: Record<string, ReturnType<typeof take>[]>, music = 0): StateLike => ({ scenes: Object.entries(scenes).map(([id, takes]) => ({ id, takes })), sound: { counts: { music } } });

check('the first state seen after a start is the baseline: nothing is news', () => {
  const s = state({ S3: [take('take1', { path: v480('S3', 1), variants: [v1080('S3', 1)] })] }, 4);
  const r = landed(undefined, s, base(0));
  assert.equal(r.events.length, 0);
  assert.deepEqual(r.marks.takes, ['S3/take1']);
  assert.equal(r.marks.music, 4);
});

check('a take, full-size takes, music and a refused take are each one event', () => {
  const first = landed(undefined, state({ S3: [take('take1', { path: v480('S3', 1) })] }, 2), base(0)).marks;
  const s = state({
    S3: [take('take1', { path: v480('S3', 1), variants: [v1080('S3', 1)] }), take('take2', { path: v480('S3', 2) })],
    S4: [take('take1', { path: v480('S4', 1), variants: [v1080('S4', 1)] }), take('take2', { stopped: 'blocked', stoppedWhy: 'refused: the balance is empty' })],
  }, 12);
  const r = landed(first, s, base(5));
  const by = Object.fromEntries(r.events.map((e) => [e.kind, e]));
  assert.equal(r.events.length, 4);
  assert.equal(by.takes.title, '2 takes landed in S3 and S4');
  assert.equal(by.takes.link, '/films/the-lighthouse/takes');
  assert.equal(by.full.title, '2 full-size takes landed for S3 and S4');
  assert.equal(by.full.link, '/films/the-lighthouse/edit');
  assert.equal(by.music.title, '10 music takes came in');
  assert.equal(by.stopped.title, 'S4 take 2 stopped: the balance is empty');
  assert.equal(by.stopped.pinned, true, 'a refused take is pinned until opened');
  assert.equal(by.stopped.reason, 'the balance is empty');
  assert.equal(by.stopped.link, '/films/the-lighthouse/scenes/S4');
});

check('a take that went missing for one read and came back is not news again', () => {
  const m0 = landed(undefined, state({ S3: [take('take1', { path: v480('S3', 1) })] }), base(0)).marks;
  const m1 = landed(m0, state({ S3: [] }), base(1));
  assert.equal(m1.events.length, 0);
  const m2 = landed(m1.marks, state({ S3: [take('take1', { path: v480('S3', 1) })] }), base(2));
  assert.equal(m2.events.length, 0);
});

check('seven full-size takes landing one after another within the window are one event', () => {
  let list: BellEvent[] = [];
  let marks = landed(undefined, state({}), base(0)).marks;
  const scenes: Record<string, ReturnType<typeof take>[]> = {};
  for (let k = 1; k <= 7; k++) {
    const s = `S${k}`;
    scenes[s] = [take('take1', { path: v480(s, 1), variants: [v1080(s, 1)] })];
    const r = landed(marks, state(scenes), base(k));
    marks = r.marks;
    for (const e of r.events) list = addEvent(list, e);
  }
  const full = list.filter((e) => e.kind === 'full');
  assert.equal(full.length, 1);
  assert.equal(full[0].count, 7);
  assert.equal(full[0].title, '7 full-size takes landed for S1, S2, S3, S4 and 3 more');
  assert.equal(full[0].at, at(7), 'the burst reads at its newest part');
  assert.equal(list.filter((e) => e.kind === 'takes').length, 1);
});

check('a part past the window starts a new event', () => {
  const ev = (min: number): BellEvent => ({ id: `cut:f:${min}`, kind: 'cut', film: 'f', title: burstWords('cut', 1, [`v${min}`]), at: at(min), group: 'cut:f', count: 1, items: [`v${min}`] });
  let list = addEvent(addEvent(addEvent([], ev(0)), ev(2)), ev(3));
  assert.equal(list.length, 1);
  assert.equal(list[0].title, 'Alma changed the cut 3 times, now cut v3');
  list = addEvent(list, ev(3 + MERGE_MS / 60_000 + 1));
  assert.equal(list.length, 2);
});

check('Alma\'s turns close together are one line with her last words', () => {
  const t = (min: number, said: string): BellEvent => ({ id: `turn:${min}`, kind: 'turn', film: 'f', title: `Alma replied: ${said}`, at: at(min), group: 'turn:f', count: 1 });
  const list = addEvent(addEvent([], t(0, 'the takes are in')), t(1, 'the cut is saved as v27'));
  assert.equal(list.length, 1);
  assert.equal(list[0].title, 'Alma replied 2 times. Last: the cut is saved as v27');
});

check('what waits is listed, stays waiting when read, and is answered when it leaves', () => {
  const describe = (k: string) => ({ title: `Pick one: ${k}`, link: '/films/f/sound' });
  let list = syncWaits([], 'f', 'F', ['card:music-s7', 'gate:pick:C01'], describe, at(0));
  assert.equal(list.length, 2);
  assert.ok(list.every((e) => e.waiting && e.kind === 'waits'));
  assert.equal(list[0].title, 'Pick one: card:music-s7');
  // read: still waiting, not unread
  const store = { events: list, readUpTo: at(1) };
  assert.deepEqual(bellCounts(store), { needs: 2, news: 0, waits: 2, stopped: 0 });
  // the same keys again: nothing new
  assert.deepEqual(syncWaits(list, 'f', 'F', ['card:music-s7', 'gate:pick:C01'], describe, at(2)), list);
  // one answered
  list = syncWaits(list, 'f', 'F', ['gate:pick:C01'], describe, at(3));
  assert.equal(list.filter((e) => e.waiting).length, 1);
  assert.equal(list.find((e) => e.key === 'card:music-s7')?.waiting, false);
  // another film's items are left alone
  list = syncWaits(list, 'g', 'G', [], describe, at(4));
  assert.equal(list.filter((e) => e.waiting).length, 1);
  // asked again: waits again, at the new time, unread
  list = syncWaits(list, 'f', 'F', ['gate:pick:C01', 'card:music-s7'], describe, at(5));
  const back = list.find((e) => e.key === 'card:music-s7')!;
  assert.ok(back.waiting && back.at === at(5) && isUnread(back, at(1)));
  assert.equal(list.filter((e) => e.kind === 'waits').length, 2, 'the same item is one event, not two');
});

check('Alma\'s own waits line (no card) is not answered by a film\'s count', () => {
  const mine: BellEvent = { id: 'info:f:1', kind: 'waits', film: 'f', title: 'Top up the balance', at: at(0), waiting: true };
  const list = syncWaits([mine], 'f', 'F', [], () => undefined, at(1));
  assert.equal(list[0].waiting, true);
});

check('the order: waiting first, then newest first; by day when long', () => {
  const e = (id: string, min: number, waiting = false): BellEvent => ({ id, kind: waiting ? 'waits' : 'info', title: id, at: at(min), ...(waiting ? { waiting } : {}) });
  const { waiting, rest } = bellOrder([e('a', 0), e('w1', 1, true), e('b', 5), e('w2', 3, true), e('c', 2)]);
  assert.deepEqual(waiting.map((x) => x.id), ['w2', 'w1']);
  assert.deepEqual(rest.map((x) => x.id), ['b', 'c', 'a']);
  const days = byDay([e('today', 0), e('yesterday', -24 * 60 - 1)], T0 + 60_000);
  assert.deepEqual(days.map((d) => d.day), ['Today', 'Yesterday']);
});

check('unread: after the read mark; no mark at all reads as all unread', () => {
  const list: BellEvent[] = [{ id: 'a', kind: 'info', title: 'a', at: at(0) }, { id: 'b', kind: 'info', title: 'b', at: at(10) }];
  assert.deepEqual(bellCounts({ events: list, readUpTo: at(5) }), { needs: 0, news: 1, waits: 0, stopped: 0 });
  assert.equal(bellCounts({ events: list }).news, 2);
  assert.equal(bellCounts({ events: list, readUpTo: at(10) }).news, 0);
});

check('the cap: the oldest go first, a card still waiting never', () => {
  const list: BellEvent[] = [{ id: 'w', kind: 'waits', title: 'w', at: at(0), waiting: true }];
  for (let i = 1; i <= BELL_CAP + 20; i++) list.push({ id: `e${i}`, kind: 'info', title: `e${i}`, at: at(i) });
  const capped = capEvents(list);
  assert.equal(capped.length, BELL_CAP);
  assert.equal(capped[0].id, 'w');
  assert.equal(capped[1].id, 'e22');
  assert.equal(capped[capped.length - 1].id, `e${BELL_CAP + 20}`);
});

check('the store file read back: what does not read as an event is left out', () => {
  const s = cleanStore({ readUpTo: at(0), events: [{ id: 'a', kind: 'takes', title: 'x', at: at(1), link: '/films/f/takes' }, { id: 'b', kind: 'nope', title: 'x', at: at(1) }, { id: 'c', kind: 'info', title: 'x', at: 'later', link: 'http://elsewhere' }], build: { id: 'b1', commit: 'abc1234' } });
  assert.equal(s.events.length, 1);
  assert.equal(s.readUpTo, at(0));
  assert.deepEqual(s.build, { id: 'b1', commit: 'abc1234' });
  assert.deepEqual(cleanStore(undefined), { events: [], rev: 0 });
});

check('Alma\'s own line: film, kind and one line; a link as chat links are written', () => {
  assert.deepEqual(cleanAdd({ film: 'the-lighthouse', kind: 'stopped', title: 'The upscale stopped: the balance is empty', link: 'page:edit' }),
    { film: 'the-lighthouse', kind: 'stopped', title: 'The upscale stopped: the balance is empty', link: 'page:edit' });
  assert.match(String(cleanAdd({ film: 'The Lighthouse', kind: 'info', title: 'x' })), /^--film/);
  assert.match(String(cleanAdd({ film: 'f', kind: 'turn', title: 'x' })), /^--kind/);
  assert.match(String(cleanAdd({ film: 'f', kind: 'info', title: '  ' })), /^--title/);
  assert.match(String(cleanAdd({ film: 'f', kind: 'info', title: 'x', link: 'https://example.com' })), /^--link/);
});

check('words: names and times', () => {
  assert.equal(namesWords(['S1']), 'S1');
  assert.equal(namesWords(['S1', 'S2', 'S3']), 'S1, S2 and S3');
  assert.equal(burstWords('takes', 1, ['S3']), '1 take landed in S3');
  assert.equal(burstWords('cut', 1, []), 'Alma changed the cut');
  assert.equal(agoWords(at(0), T0 + 20_000), 'just now');
  assert.equal(agoWords(at(0), T0 + 4 * 60_000), '4 min ago');
  assert.equal(agoWords(at(0), T0 + 3 * 3600_000), '3 h ago');
});

// ---- round 2: stops pinned, read only what was seen, one incident one row, the badge, films, times, pages

const stop = (id: string, min: number, o: Partial<BellEvent> = {}): BellEvent => ({ id, kind: 'stopped', film: 'f', filmTitle: 'F', title: `${o.subject ?? 'Upscale of S3 to S9'} stopped: the balance is empty`, subject: 'Upscale of S3 to S9', reason: 'the balance is empty', at: at(min), pinned: true, ...o });
const card = (id: string, min: number, o: Partial<BellEvent> = {}): BellEvent => ({ id, kind: 'waits', film: 'f', filmTitle: 'F', title: `Card ${id}`, at: at(min), waiting: true, ...o });
const info = (id: string, min: number, o: Partial<BellEvent> = {}): BellEvent => ({ id, kind: 'info', film: 'f', title: id, at: at(min), ...o });

check('a stop is pinned until opened: its own section, counted with the cards, kept by the cap, read or not', () => {
  let list: BellEvent[] = [info('a', 0), stop('s', -600), info('b', 5)];
  let v = bellView(list, at(10));
  assert.deepEqual(v.stopped.map((e) => e.id), ['s']);
  assert.ok(!v.rest.some((e) => e.id === 's'), 'not in the dated list while pinned');
  assert.equal(v.needs, 1);
  // seen on screen: read, still pinned, still counted
  list = markSeen(list, [{ id: 's', at: at(-600) }]);
  assert.ok(!isUnread(list[1], undefined) && list[1].pinned);
  assert.equal(bellView(list, at(10)).needs, 1);
  // the cap never drops it, however old
  const many: BellEvent[] = [stop('old', -9999), ...Array.from({ length: BELL_CAP + 5 }, (_, i) => info(`e${i}`, i))];
  assert.equal(capEvents(many)[0].id, 'old');
  // opened: let go, read, in the dated list
  list = openEvent(list, 's');
  v = bellView(list, at(10));
  assert.equal(v.stopped.length, 0);
  assert.equal(v.needs, 0);
  assert.ok(v.rest.some((e) => e.id === 's'));
  // "Mark all read" lets every stop go
  assert.equal(bellView(readAllEvents([stop('x', 0), stop('y', 1, { subject: 'S4 take 2' })])).stopped.length, 0);
  // a new stop in the same burst pins it again
  const burst = addEvent([{ ...stop('t1', 0, { group: 'stopped:f', count: 1, items: ['S4 take 2'] }), pinned: undefined }], stop('t2', 2, { group: 'stopped:f', count: 1, items: ['S5 take 1'] }));
  assert.equal(burst.length, 1);
  assert.equal(burst[0].pinned, true);
  assert.equal(burst[0].title, '2 takes stopped: S4 take 2 and S5 take 1');
});

check('read only what was seen: the rows on screen at the time shown, nothing else', () => {
  const list: BellEvent[] = [info('a', 0), info('b', 5), info('c', 9)];
  const after = markSeen(list, [{ id: 'b', at: at(5) }, { id: 'nope', at: at(1) }]);
  assert.deepEqual(after.map((e) => isUnread(e, undefined)), [true, false, true]);
  assert.equal(after[0], list[0], 'untouched rows are the same objects (no change number)');
  // a burst that grew after it was seen is new again
  const grown = addEvent(after.map((e) => (e.id === 'b' ? { ...e, group: 'g', count: 1 } : e)), { id: 'b2', kind: 'info', title: 'x', at: at(7), group: 'g', count: 1 });
  assert.ok(isUnread(grown.find((e) => e.id === 'b')!, undefined));
  // seen at an older time than the event has now: not read
  assert.ok(isUnread(markSeen([info('d', 9)], [{ id: 'd', at: at(8) }])[0], undefined));
  // the dwell: on screen long enough, once; gone before it, never
  const c = new SeenClock();
  c.enter('a', at(0), 0); c.enter('b', at(5), 0);
  assert.deepEqual(c.due(SEEN_DWELL_MS - 1), []);
  c.leave('b', at(5));
  assert.deepEqual(c.due(SEEN_DWELL_MS + 1), [{ id: 'a', at: at(0) }]);
  c.enter('a', at(0), 2000);
  assert.deepEqual(c.due(9000), [], 'a row is seen once per time it showed');
  c.enter('a', at(3), 9000);
  assert.deepEqual(c.due(9000 + SEEN_DWELL_MS), [{ id: 'a', at: at(3) }], '…and again when it grew');
  c.enter('z', at(0), 0); c.prune(() => false);
  assert.deepEqual(c.due(99999), [], 'a row no longer drawn is not seen');
});

check('one incident, one row: the card that came with a stop carries its reason; doubt leaves two rows', () => {
  // the card arrived 2 min after the stop, same film
  let v = bellView([stop('s', 0), card('c', 2)]);
  assert.equal(v.stopped.length, 0);
  assert.equal(v.waiting.length, 1);
  assert.deepEqual(v.waiting[0].cause, { id: 's', reason: 'the balance is empty', line: 'Upscale of S3 to S9 stopped: the balance is empty' });
  assert.equal(v.needs, 1, 'one incident counts once');
  // another film, or too late without naming it: two rows
  assert.equal(bellView([stop('s', 0), card('c', 2, { film: 'g' })]).stopped.length, 1);
  assert.equal(bellView([stop('s', 0), card('c', 12)]).stopped.length, 1);
  // a card that names it, later: one row
  assert.equal(incidents([card('c', 40, { title: 'Say go for the upscale of S3 again' })], [stop('s', 0)]).get('c')?.id, 's');
  assert.equal(incidents([card('c', 40, { title: 'S4 take 2 needs a new prompt' })], [stop('s', 0, { subject: 'S4 take 2' })]).get('c')?.id, 's');
  // two cards close by and neither names it: doubt, two rows each
  v = bellView([stop('s', 0), card('c1', 1), card('c2', 3)]);
  assert.equal(v.stopped.length, 1);
  assert.equal(v.needs, 3);
  // two stops fit one card: doubt
  assert.equal(incidents([card('c', 2)], [stop('s1', 0), stop('s2', 1, { subject: 'S4 take 2' })]).size, 0);
  // a stop written by the first version (its line only) is understood from its words
  assert.equal(incidents([card('c', 30, { title: 'Top up, then the upscale of S3 runs again' })], [{ id: 'old', kind: 'stopped', film: 'f', title: 'upscale · S3 to S9 failed: refused, the balance is empty', at: at(0), pinned: true }]).size, 1);
});

check('the badge: an amber count of what needs the user, the rest only as a number for the dot', () => {
  const list = [card('c1', 0), card('c2', 1), stop('s', -100), info('i1', 5), info('i2', 6), { ...info('old', -5) }];
  assert.deepEqual(bellCounts({ events: list, readUpTo: at(0) }), { needs: 3, news: 2, waits: 2, stopped: 1 });
  assert.deepEqual(bellCounts({ events: [info('i1', 5)], readUpTo: at(0) }), { needs: 0, news: 1, waits: 0, stopped: 0 });
  assert.deepEqual(bellCounts({ events: [card('c1', 0)], readUpTo: at(9) }), { needs: 1, news: 0, waits: 1, stopped: 0 }, 'a card read still needs the user');
});

check('cards grouped by film, the film with the newest card first', () => {
  const v = bellView([card('a1', 0, { film: 'a', filmTitle: 'A' }), card('b1', 5, { film: 'b', filmTitle: 'B' }), card('a2', 9, { film: 'a', filmTitle: 'A' }), card('a3', 2, { film: 'a', filmTitle: 'A' })]);
  assert.deepEqual(v.films.map((f) => [f.film, f.cards.length]), [['a', 3], ['b', 1]]);
  assert.deepEqual(v.films[0].cards.map((c) => c.id), ['a2', 'a3', 'a1']);
  assert.equal(v.films[0].at, at(9));
});

check('times: "x ago" under Today, the clock under any other day, the day and clock with no heading', () => {
  const noon = new Date(2026, 11, 15, 12, 0).getTime();
  const lastNight = new Date(2026, 11, 14, 23, 40).toISOString();
  assert.equal(whenWords(new Date(noon - 4 * 60_000).toISOString(), 'Today', noon), '4 min ago');
  assert.equal(whenWords(lastNight, 'Yesterday', noon), '23:40');
  assert.equal(whenWords(new Date(2026, 11, 12, 9, 5).toISOString(), 'Sat 12 Dec', noon), '09:05');
  assert.equal(whenWords(lastNight, undefined, noon), 'Yesterday 23:40');
  assert.equal(whenWords(new Date(noon - 3 * 3600_000).toISOString(), undefined, noon), '3 h ago');
  assert.equal(clockWords(lastNight), '23:40');
  assert.deepEqual(byDay([info('t', 0), { ...info('y', 0), at: lastNight }], noon).map((d) => d.day).slice(-1), ['Yesterday']);
});

check('pages: the pinned and the newest 40, "Show earlier" the next, while open only what changed', () => {
  const rest = Array.from({ length: 100 }, (_, i) => info(`e${String(i).padStart(3, '0')}`, i));
  const s0 = stamp([], [...rest, card('c', 50), stop('s', 3)], 0);
  const store = { events: s0.events, rev: s0.rev };
  const p1 = pageOf(store, {});
  assert.equal(p1.events.length, PAGE);
  assert.deepEqual(p1.pinned.map((e) => e.id).sort(), ['c', 's']);
  assert.equal(p1.events[0].id, 'e099');
  assert.ok(p1.more);
  const p2 = pageOf(store, { before: cursorOf(p1.events[p1.events.length - 1]) });
  assert.equal(p2.pinned.length, 0);
  assert.equal(p2.events[0].id, 'e059');
  const p3 = pageOf(store, { before: cursorOf(p2.events[p2.events.length - 1]) });
  assert.equal(p3.events.length, 20);
  assert.ok(!p3.more);
  // a change: only it comes back
  const s1 = stamp(store.events, addEvent(markSeen(store.events, [{ id: 'e010', at: at(10) }]), info('new', 200)), store.rev);
  const d = pageOf({ events: s1.events, rev: s1.rev }, { since: store.rev });
  assert.deepEqual(d.events.map((e) => e.id), ['new', 'e010']);
  assert.equal(d.rev, store.rev + 2);
  assert.deepEqual(pageOf({ events: s1.events, rev: s1.rev }, { since: s1.rev }).events, []);
});

check('the file the first version wrote is read as it is: every event kept, nothing pinned, its lines in the new words', () => {
  const v1 = {
    events: [
      { id: 'stopped:sample-1', kind: 'stopped', film: 'f', filmTitle: 'F', title: 'upscale · S3 to S9 failed: refused, the balance is empty', at: at(0), link: '/films/f#thread' },
      { id: 'takes:1', kind: 'takes', film: 'f', title: '2 takes landed (S2)', at: at(1), group: 'takes:f', count: 2, items: ['S2'] },
      { id: 'waits:f:gate:pick:C01', kind: 'waits', film: 'f', key: 'gate:pick:C01', title: 'Pick one: C01 · Maren face', at: at(2), waiting: true },
      { id: 'cut:1', kind: 'cut', film: 'f', title: 'Alma changed the cut 3 times (v24, v25 and v26)', at: at(3), group: 'cut:f', count: 3, items: ['v24', 'v25', 'v26'] },
      { id: 'task:1', kind: 'task', film: 'f', title: 'music · S7 round 2 finished: eight takes, on cards', at: at(4) },
    ],
    readUpTo: at(2), build: { id: 'b1' },
  };
  const s = cleanStore(JSON.parse(JSON.stringify(v1)));
  assert.equal(s.events.length, 5);
  assert.equal(s.rev, 0);
  assert.ok(!s.events.some((e) => e.pinned));
  assert.deepEqual(bellCounts(s), { needs: 1, news: 2, waits: 1, stopped: 0 });
  assert.deepEqual(s.events.map(lineOf), [
    'Upscale of S3 to S9 stopped: the balance is empty',
    '2 takes landed in S2',
    'Pick one: C01, Maren face',
    'Alma changed the cut 3 times, now cut v26',
    'Music for S7 round 2 finished: 8 takes',
  ]);
  // and round 2's own fields come back as written
  const back = cleanStore(JSON.parse(JSON.stringify({ events: [stop('s', 0, { readAt: at(0), rev: 7 })], rev: 7 })));
  assert.deepEqual([back.events[0].pinned, back.events[0].readAt, back.events[0].rev, back.rev], [true, at(0), 7, 7]);
});

// ---- round 3: "Mark all seen", the group's mark, the badge's words, plain figures

check('"Mark all seen": every row read and the stops let go; the cards stay until answered; nothing to do, no button', () => {
  const mine = card('mine', 0); // Alma's own line (no key)
  const keyed = card('k', 1, { key: 'gate:pick:C01' });
  const after = readAllEvents([mine, keyed, stop('s', 2), info('i', 3)]);
  assert.ok(after.filter((e) => e.kind === 'waits').every((e) => e.waiting), 'every card still waits, Alma\'s own line too');
  assert.ok(!after.some((e) => e.pinned));
  const store = { events: after, readUpTo: at(10) };
  assert.equal(bellCounts(store).needs, 2, 'the amber count keeps the cards');
  assert.equal(bellCounts(store).news, 0);
  // enabled by a row unread or a stop pinned, never by cards waiting that are read
  assert.equal(canMarkAll(after, at(10)), false);
  assert.equal(canMarkAll([stop('s', -5)], at(10)), true, 'a stop pinned, read or not');
  assert.equal(canMarkAll([info('i', 11)], at(10)), true);
  assert.equal(canMarkAll([card('c', 11)], at(10)), true, 'a card not seen yet');
});

check('a film\'s group row is marked unread when any of its cards is', () => {
  const v = bellView([card('a1', 0, { film: 'a' }), card('a2', 9, { film: 'a', readAt: at(9) })], at(5));
  assert.equal(filmUnread(v.films[0], at(5)), false);
  assert.equal(filmUnread(v.films[0], at(-1)), true);
});

check('the badge\'s words break the number down', () => {
  assert.equal(bellLabelWords({ waits: 10, stopped: 1, news: 4 }), 'Notifications: 10 waiting, 1 stopped, 4 new');
  assert.equal(bellLabelWords({ waits: 0, stopped: 0, news: 3 }), 'Notifications: 3 new');
  assert.equal(bellLabelWords({ news: 0 }), 'Notifications');
});

check('plain figures, no "on cards"', () => {
  assert.equal(plainWords('Pick the S7 music: ten takes on cards'), 'Pick the S7 music: 10 takes');
  assert.equal(lineOf({ kind: 'task', title: 'faces · C03 round 1 finished: twenty faces landed, on cards' }), 'Faces for C03 round 1 finished: 20 faces landed');
  assert.equal(lineOf({ kind: 'turn', title: 'Alma replied: the three faces for C02 are on the Character page' }), 'Alma replied: the 3 faces for C02 are on the Character page');
  assert.equal(lineOf({ kind: 'info', title: 'one more thing' }), 'One more thing', 'a figure only before a plural');
});

check('a film whose card carries a stop not opened yet comes first among the waiting', () => {
  const v = bellView([
    card('new', 30, { film: 'a', filmTitle: 'A' }),
    stop('s', 0, { film: 'b', filmTitle: 'B' }), card('b1', 2, { film: 'b', filmTitle: 'B' }),
    card('c1', 20, { film: 'c', filmTitle: 'C' }),
  ]);
  assert.deepEqual(v.films.map((f) => f.film), ['b', 'a', 'c']);
  // once the stop is opened, the film goes back to its place by time
  const w = bellView(openEvent([card('new', 30, { film: 'a' }), stop('s', 0, { film: 'b' }), card('b1', 2, { film: 'b' })], 's'));
  assert.deepEqual(w.films.map((f) => f.film), ['a', 'b']);
});

console.log(`\n${n} checks passed`);
