// npx tsx scripts/thread-tail-test.ts
// The thread is read from its end (src/lib/threadTail.ts, src/components/data/threadPages.ts). On made-up
// threads (turns with texts, tool lines, sub-agent cards updated later, a hidden turn's `hide`, lines before the first
// message), checks:
// - the tail is the last TAIL_TURNS turns, starting at a user message, with `more` and the messages before it counted
// - the tail plus every older page, put in front one by one, is the whole thread: in order, nothing lost or doubled,
//   and nothing left aside; the same from a kept copy trimmed to its tail
// - every card of the thread is in `tasks` (held or aside) at its latest state, from the first read on
// - a read "from" the start of the last turn held brings the new turns and the cards that changed before it (a card
//   aside and a card held), and the whole equals the server's thread; a `from` the server lost gives the tail (reset)
// - a stream event of a turn before the ones held is told apart; the facts: last balance, "Release texts" asks
import { TAIL_TURNS, threadFacts, threadPage } from '../src/lib/threadTail';
import { anchorOf, applyFrom, beforeHeld, fromTail, prependOlder, trimToTail, type Held } from '../src/components/data/threadPages';
import { textsAsked } from '../src/components/release/alma';
import type { TaskCard, ThreadEvent } from '../src/server/types';

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 400)}`}`); process.exit(1); }
  console.log(`ok · ${what}`);
}

let clock = Date.parse('2026-11-01T09:00:00Z');
const at = () => new Date((clock += 7_000)).toISOString();
let n = 0;
const id = (p: string) => `${p}-${++n}`;
const card = (tid: string, state: TaskCard['state'], steps = 3): TaskCard => ({
  id: tid, title: `Alma › faces · C0${tid.length % 9} round ${tid.slice(-2)}`, state, startedAt: new Date(clock).toISOString(),
  ...(state === 'done' || state === 'failed' ? { endedAt: new Date(clock + 60_000).toISOString() } : {}),
  steps: Array.from({ length: steps }, (_, i) => ({ at: new Date(clock + i).toISOString(), text: `step ${i} ${'x'.repeat(40)}` })),
  result: state === 'done' ? { text: 'long result '.repeat(30), opens: { page: 'faces', target: 'C01' } } : undefined,
});

/** A thread of `turns` turns; every 7th spawns a card (left running when `running` says so). */
function makeThread(turns: number, opts: { texts?: number; running?: number[] } = {}): ThreadEvent[] {
  const out: ThreadEvent[] = [{ kind: 'system', id: id('sys'), at: at(), text: 'MCP not connected: a' }, { kind: 'compaction', id: id('cmp'), at: at(), summary: 'earlier' }];
  for (let t = 0; t < turns; t++) {
    const selected = opts.texts === t ? [{ id: 'release:texts', label: 'Release texts · cut v9' }] : [];
    out.push({ kind: 'user', id: id('u'), at: at(), text: `message ${t}`, context: { film: 'f', page: '/', pinned: '', selected } });
    out.push({ kind: 'assistant_text', id: id('a'), at: at(), text: `answer ${t}` + (t === 5 ? ' — the balance is 1,234 credits.' : '') });
    for (let k = 0; k < (t % 4); k++) {
      const u = id('tu');
      out.push({ kind: 'tool_use', id: u, at: at(), name: 'Bash', summary: `ls ${k}` });
      out.push({ kind: 'tool_result', id: id('tr'), at: at(), toolUseId: u, summary: 'ok', ok: true });
    }
    if (t % 7 === 3) { const tid = `task-${t}`; out.push({ kind: 'task', id: tid, at: at(), task: card(tid, opts.running?.includes(t) ? 'running' : 'done') }); }
    if (t % 11 === 10) out.push({ kind: 'hide', id: id('h'), at: at(), ids: ['gone-1'] });
    out.push({ kind: 'result', id: id('r'), at: at(), ok: true, sessionId: 's' });
  }
  return out;
}

const ids = (l: ThreadEvent[]) => l.map((e) => e.id);
const same = (a: ThreadEvent[], b: ThreadEvent[]) => JSON.stringify(a) === JSON.stringify(b);
const latest = (l: ThreadEvent[]) => { const m = new Map<string, TaskCard>(); for (const e of l) if (e.kind === 'task') m.set(e.task.id, e.task); return m; };
const allTasks = (h: Held) => { const m = new Map(h.older); for (const [k, v] of latest(h.events)) m.set(k, v); return m; };
const msgs = (l: ThreadEvent[]) => l.filter((e) => e.kind === 'user' || e.kind === 'assistant_text').length;

function pageAll(all: ThreadEvent[], start: Held): { held: Held; reads: number } {
  let held = start;
  let reads = 0;
  while (held.more && reads < 1000) {
    held = prependOlder(held, threadPage(all, { before: held.events[0].id }));
    reads++;
  }
  return { held, reads };
}

function main(): void {
  const all = makeThread(97, { running: [94], texts: 30 });

  // the tail
  const tail = threadPage(all);
  const users = all.filter((e) => e.kind === 'user');
  check(`the tail starts at a user message, the ${TAIL_TURNS}th from the end`, tail.events[0].id === users[users.length - TAIL_TURNS].id);
  check('the tail is the thread\'s end, in order', same(tail.events, all.slice(all.length - tail.events.length)));
  check('more, and the messages before it counted', tail.more && tail.olderMessages === msgs(all) - msgs(tail.events));
  check('the tail is much smaller than the thread', JSON.stringify(tail).length < JSON.stringify(all).length / 3, [JSON.stringify(tail).length, JSON.stringify(all).length]);

  // every card from the first read on
  const first = fromTail(tail);
  const every = latest(all);
  const got = allTasks(first);
  check('every card of the thread is in the tasks from the first read', [...every.keys()].every((k) => got.has(k)) && got.size === every.size, [every.size, got.size]);
  check('…at its latest state', [...every].every(([k, t]) => got.get(k)!.state === t.state));
  check('cards aside are brief (no steps, no result text), a link to what they open kept', [...first.older.values()].every((t) => t.brief && t.steps.length === 0 && (!t.result || (t.result.text === '' && !!t.result.opens))));

  // paging to the start
  const { held: whole, reads } = pageAll(all, first);
  check(`tail + ${reads} older pages = the whole thread, in order`, same(whole.events, all), [ids(whole.events).length, all.length]);
  check('nothing doubled', new Set(ids(whole.events)).size === whole.events.length);
  check('at the start: no more, no messages before, nothing aside', !whole.more && whole.olderMessages === 0 && whole.older.size === 0, [whole.more, whole.olderMessages, whole.older.size]);
  check('a page of 1 turn at a time also adds up', same(((): Held => { let h = fromTail(threadPage(all, { turns: 1 })); while (h.more) h = prependOlder(h, threadPage(all, { before: h.events[0].id, turns: 1 })); return h; })().events, all));

  // a kept copy trimmed to its tail, paged back to the start
  const trimmed = trimToTail(whole, TAIL_TURNS);
  check('the kept copy holds the tail only', same(trimmed.events, tail.events) && trimmed.more && trimmed.olderMessages === tail.olderMessages);
  check('…its cards cut away are kept aside', [...every.keys()].every((k) => allTasks(trimmed).has(k)));
  check('…and paged back it is the whole thread', same(pageAll(all, trimmed).held.events, all));

  // a later read "from" the start of the last turn held
  const anchor = anchorOf(first.events)!;
  check('the read starts at the last user message held', anchor === users[users.length - 1].id);
  const later = all.map((e) => (e.kind === 'task' && e.id === 'task-3' ? { ...e, task: card('task-3', 'failed', 5) } : e.kind === 'task' && e.id === 'task-94' ? { ...e, task: card('task-94', 'done', 9) } : e));
  clock += 3_600_000;
  const grown = [...later, ...makeThread(2)];
  const fromPage = threadPage(grown, { from: anchor });
  check('the read brings only what follows the anchor', fromPage.events.length === grown.length - grown.findIndex((e) => e.id === anchor), fromPage.events.length);
  const after = applyFrom(first, anchor, fromPage);
  check('held + the read = the server\'s end from the first event held', same(after.events.filter((e) => e.kind !== 'task'), grown.slice(grown.findIndex((e) => e.id === first.events[0].id)).filter((e) => e.kind !== 'task')));
  const t3 = allTasks(after).get('task-3')!;
  const t94 = allTasks(after).get('task-94')!;
  check('a card aside that ended since: its new state', t3.state === 'failed', t3);
  check('a card held that ended since: replaced whole, in its place', t94.state === 'done' && t94.steps.length === 9 && after.events.findIndex((e) => e.id === 'task-94') === first.events.findIndex((e) => e.id === 'task-94'), t94);
  check('…and paged back to the start it is the server\'s whole thread', same(pageAll(grown, after).held.events, grown));
  check('a brief card never replaces a whole one held', (() => {
    const p = threadPage(grown, { from: anchor });
    const h = applyFrom(after, anchor, { ...p, tasks: (p.tasks ?? []).map((t) => (t.id === 'task-94' ? { ...t, brief: true, steps: [] } : t)) });
    return (allTasks(h).get('task-94')!.steps.length === 9);
  })());

  const lost = threadPage(grown, { from: 'not-there' });
  check('a from the server no longer has: the tail, with reset', !!lost.reset && same(lost.events, threadPage(grown).events));
  check('…which the page takes whole', same(applyFrom(first, 'not-there', lost).events, lost.events));
  check('a before the server no longer has: missing, no more', (() => { const p = threadPage(grown, { before: 'nope' }); return !!p.missing && !prependOlder(first, p).more; })());

  // a partial text: the read starts at its turn
  const partial: ThreadEvent[] = [...first.events.slice(0, -3), { kind: 'assistant_text', id: 'p1', at: at(), text: 'wri', partial: true }, ...first.events.slice(-3)];
  const lastUserBefore = [...partial.slice(0, partial.findIndex((e) => e.id === 'p1'))].reverse().find((e) => e.kind === 'user')!.id;
  check('never from after a partial text', anchorOf(partial) === lastUserBefore);

  // the stream's replay of older turns
  check('a stream event older than the turns held is told apart', beforeHeld(first, all[5], () => false) && !beforeHeld(first, all[all.length - 1], () => false) && !beforeHeld(first, all[5], () => true) && !beforeHeld(whole, all[5], () => false));

  // facts
  const f = threadFacts(all);
  check('the last balance, from an old turn', f.balance?.credits === 1234, f.balance);
  check('a "Release texts" ask answered long ago: facts say so', f.textsAsks['Release texts · cut v9'] === true);
  const rel = { final: { version: 'v9' }, platforms: 0 };
  const tasksNow = [...allTasks(first).values()];
  check('…and textsAsked on the tail with the facts says not drafting', !textsAsked(first.events, tasksNow.filter((t) => t.state !== 'running'), rel, f.textsAsks));
  check('…but drafting while a release task runs (as on the whole thread)', textsAsked(first.events, [{ ...card('x', 'running'), title: 'Alma › release · texts' }], rel, f.textsAsks) === textsAsked(all, [{ ...card('x', 'running'), title: 'Alma › release · texts' }], rel));
  const open = makeThread(25, { texts: 24 });
  open.pop(); // her turn after the ask has no result yet
  check('an ask in the last turn, no result yet: drafting', textsAsked(threadPage(open).events, [], rel, threadFacts(open).textsAsks) && threadFacts(open).textsAsks['Release texts · cut v9'] === false);

  // a short thread: all of it, no more
  const short = makeThread(4);
  const sp = threadPage(short);
  check('a thread shorter than the tail comes whole', same(sp.events, short) && !sp.more && sp.olderMessages === 0);

  console.log(`\n${checks} checks passed`);
}
main();
