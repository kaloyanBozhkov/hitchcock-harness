// npx tsx scripts/state-wire-test.ts
// The state sent to the browser leaves out what it carried twice, and the page gets back what its readers read
// (src/lib/stateWire.ts). On every sample film with QC rounds or spend rows, and on a made-up film with
// three QC rounds, checks after toWire → JSON → fromWire:
// - every QC entry's `latest` is its last round again (the same object), with the same misses, score, round and words
// - every round is there, in order, with its round and score (the score track) and the entry's key, stage, target
// - spend rows are the same but for `more` (no page reads it); everything else in the state is the same
// - the copy is made once per state, and the server's state is not changed
import { fromWire, toWire } from '../src/lib/stateWire';
import { mockFilms, mockState } from '../src/fixtures/mock';
import type { FilmState, QCMiss, QCReport } from '../src/server/types';

let checks = 0;
function check(what: string, ok: boolean, got?: unknown): void {
  checks++;
  if (!ok) { console.log(`FAIL · ${what}${got === undefined ? '' : ` · ${JSON.stringify(got).slice(0, 400)}`}`); process.exit(1); }
  console.log(`ok · ${what}`);
}
const strip = (r: QCReport) => { const { inputs: _i, ...rest } = r; return rest; };
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

function roundTrip(name: string, s: FilmState): void {
  const before = JSON.stringify(s);
  const wire = toWire(s);
  check(`${name}: one copy per state`, toWire(s) === wire);
  const back = fromWire(JSON.parse(JSON.stringify(wire)) as FilmState);
  check(`${name}: the server's state is unchanged`, JSON.stringify(s) === before);
  for (const [k, e] of Object.entries(s.qc ?? {})) {
    const b = back.qc![k];
    check(`${name} · qc ${k}: latest is the last round, the same object`, b.latest === b.history[b.history.length - 1]);
    check(`${name} · qc ${k}: latest as it was (but the input list)`, same(strip(b.latest), strip(e.latest)), [strip(b.latest), strip(e.latest)]);
    check(`${name} · qc ${k}: every round, its round and score`, same(b.history.map((r) => [r.round, r.score, r.at, r.label]), e.history.map((r) => [r.round, r.score, r.at, r.label])) && b.key === e.key && b.stage === e.stage && b.target === e.target);
  }
  if (s.spend?.lines?.length) {
    const noMore = s.spend.lines.map((l) => { const { more: _m, ...rest } = l as typeof l & { more?: unknown }; return rest; });
    check(`${name}: spend rows the same but for more`, same(back.spend.lines, noMore) && same(back.spend.total, s.spend.total));
  }
  const { qc: _q1, spend: _s1, ...restA } = s;
  const { qc: _q2, spend: _s2, ...restB } = back;
  // (the wire puts the time first: the same keys in the state's own order)
  const a = JSON.parse(JSON.stringify(restA)) as Record<string, unknown>;
  check(`${name}: the rest of the state the same`, same(a, Object.fromEntries(Object.keys(a).map((k) => [k, (restB as Record<string, unknown>)[k]]))) && Object.keys(a).length === Object.keys(restB).length);
  check(`${name}: the wire JSON starts with the time`, JSON.stringify(wire).startsWith(`{"updatedAt":${JSON.stringify(s.updatedAt)},`));
}

function main(): void {
  let n = 0;
  for (const f of mockFilms()) {
    const s = mockState(f.slug) as FilmState | undefined;
    if (!s || (!s.qc && !s.spend?.lines?.length)) continue;
    roundTrip(f.slug, s);
    n++;
  }
  check(`sample films with QC or spend: ${n}`, n > 3);

  // a made-up film with three rounds carrying their misses forward, and spend rows with their side channel
  const miss = (id: string, fixedIn?: string): QCMiss => ({ id, category: 'prop', sub: 'continuity', finding: `finding ${id} `.repeat(20), fix: 'fix '.repeat(40), fixedIn, open: !fixedIn });
  const round = (n: number, misses: QCMiss[]): QCReport => ({ stage: 'previz', target: 'S1', round: n, score: 5 + n, model: 'm', at: `2026-11-2${n}T10:00:00Z`, inputs: Array.from({ length: 40 }, (_, i) => ({ path: `boards/S1/p${i}.png`, sha1: 'a'.repeat(40) })), misses, next: 'go on', file: `qc/previz-S1-r${n}.json` });
  const history = [round(1, [miss('m1'), miss('m2')]), round(2, [miss('m1', 'r2'), miss('m2'), miss('m3')]), round(3, [miss('m1', 'r2'), miss('m2', 'r3'), miss('m3')])];
  const made = {
    ...(mockState(mockFilms()[0].slug) as FilmState),
    qc: { 'previz-S1': { key: 'previz-S1', stage: 'previz', target: 'S1', latest: history[2], history } },
    spend: { lines: [{ date: '2026-11-20', what: 'S1 take 1', service: 'seedance', cost: { credits: 10 }, details: { stage: '7 Takes', label: 'S1 take 1' }, more: { stage: '7 Takes', label: 'S1 take 1', costText: '10 credits', line: 4 } }], total: { credits: 10 } },
  } as unknown as FilmState;
  roundTrip('made-up film', made);
  const whole = JSON.stringify(made.qc).length;
  const sent = JSON.stringify(toWire(made).qc).length;
  check(`QC sent is a fraction of what it was (${sent} of ${whole} characters)`, sent < whole / 2);

  console.log(`\n${checks} checks passed`);
}
main();
