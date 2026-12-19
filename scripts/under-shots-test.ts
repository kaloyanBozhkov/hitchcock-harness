// npx tsx scripts/under-shots-test.ts
// A take cut differently, its shots under the film's take's shots (components/edit/underShots.ts): under.json
// read leniently, and where each shot is drawn. A real film's S3 is the shape: take 2, six shots (cuts at 4.17, 9.21,
// 11.25, 16.46, 20.25 s), {"under":[1,2,2,3,4,5]} over the film's take's five shot columns.
import assert from 'node:assert/strict';
import type { Timeline } from '../src/server/types';
import { pairedIds, readUnder, underLayout, underOneToOne, underPairs } from '../src/components/edit/underShots';
import { inFilm, putShot, shotsOf, shotTimeline, type TakeShots } from '../src/components/edit/shots';
import { cutDifferently, samePlan, withUnderPlan } from '../src/components/edit/shotPlan';
import { newerTakes } from '../src/components/edit/newerTake';

let n = 0;
const check = (name: string, fn: () => void) => { fn(); n++; console.log(`PASS ${name}`); };
const cells = (u: unknown, shots: number, cols: number, tags?: Set<string>) => underLayout(readUnder(u), shots, cols, tags);

check('S3: six shots over five columns, shots 2 and 3 side by side under Shot 2', () => {
  const t2: TakeShots = { src: 'assets/films/the-lighthouse/generations/S3/takes/take2/S3-take2-480p.mp4', scene: 'S3', name: 'take 2', cuts: [4.17, 9.21, 11.25, 16.46, 20.25], seconds: 24, state: 'ready' };
  const l = cells({ under: [1, 2, 2, 3, 4, 5] }, shotsOf(t2).length, 5);
  assert.deepEqual(l?.cells, [[0], [1, 2], [3], [4], [5]]);
  assert.equal(l?.none.size, 0);
});
check('a column no shot names is left empty (a gap)', () => {
  const l = cells({ under: [1, 2, 4] }, 3, 4);
  assert.deepEqual(l?.cells, [[0], [1], [], [2]]);
});
check('a null shot in the middle sits after the shot before it, in its column, marked', () => {
  const l = cells({ under: [1, 2, null, 3] }, 4, 3);
  assert.deepEqual(l?.cells, [[0], [1, 2], [3]]);
  assert.deepEqual([...l!.none], [2]);
});
check('a null shot first sits at the start of the first column, marked', () => {
  const l = cells({ under: [null, 1, 2] }, 3, 2);
  assert.deepEqual(l?.cells, [[0, 1], [2]]);
  assert.deepEqual([...l!.none], [0]);
});
check('a letter label names the column of its number when a take there has that shot; "2" is 2', () => {
  const l = cells({ under: ['1', '2b', 3] }, 3, 3, new Set(['2a', '2b']));
  assert.deepEqual(l?.cells, [[0], [1], [2]]);
  assert.equal(l?.none.size, 0);
  // no such lettered shot in the columns: null
  const m = cells({ under: [1, '2c', 3] }, 3, 3, new Set(['2a', '2b']));
  assert.deepEqual([...m!.none], [1]);
});
check('the wrong count is ignored: drawn as one strip', () => {
  assert.equal(cells({ under: [1, 2, 3] }, 4, 3), undefined);
  assert.equal(cells({ under: [1, 2, 3, 4, 5] }, 4, 3), undefined);
});
check('a label the scene does not have is treated as null', () => {
  const l = cells({ under: [1, 9, 2] }, 3, 2);
  assert.deepEqual(l?.cells, [[0, 1], [2]]);
  assert.deepEqual([...l!.none], [1]);
  // nonsense entries too
  assert.deepEqual(readUnder({ under: [1, 'x', {}, 0, '3'] }), ['1', null, null, null, '3']);
});
check('the bare list is read as the file with the key', () => {
  assert.deepEqual(readUnder([1, 2, 2]), ['1', '2', '2']);
  assert.deepEqual(cells([1, 2, 2], 3, 2)?.cells, [[0], [1, 2]]);
});
check('no list, an empty one, no columns or no entry that names a column: drawn as one strip', () => {
  assert.equal(readUnder(undefined), undefined);
  assert.equal(readUnder({ under: [] }), undefined);
  assert.equal(readUnder({ cuts: [1] }), undefined);
  assert.equal(readUnder('1,2'), undefined);
  assert.equal(cells([1, 2], 2, 0), undefined);
  assert.equal(cells([null, 7], 2, 3), undefined);
});

// a list that maps the take one to one onto the film's take makes it a take of that shot plan, shot by shot
const F = 'assets/films/f/generations/S3/takes';
const t1: TakeShots = { src: `${F}/take1/S3-take1-480p.mp4`, scene: 'S3', name: 'take 1', cuts: [4, 9, 12, 16], seconds: 20, state: 'ready', plan: 'previz/S3/a.json' };
const t2: TakeShots = { src: `${F}/take2/S3-take2-480p.mp4`, scene: 'S3', name: 'take 2', cuts: [4.17, 9.21, 16.46, 20.25], seconds: 24, state: 'ready', plan: '' };
const one = (u: unknown, t: TakeShots = t2, onto: TakeShots = t1) => underOneToOne(readUnder(u), shotsOf(t).length, shotsOf(onto));
check('one to one: every shot of the film\'s take named once, in order, by the take\'s five shots', () => {
  assert.equal(one({ under: [1, 2, 3, 4, 5] }), true);
  assert.equal(one(['1', '2', '3', '4', '5']), true);
});
check('not one to one: two under one, an unknown shot, a null, out of order, the wrong count', () => {
  assert.equal(one([1, 2, 2, 4, 5]), false);
  assert.equal(one([1, 2, 4, 5, 6]), false); // take 1 has no shot 6
  assert.equal(one([1, 2, null, 4, 5]), false);
  assert.equal(one([1, 3, 2, 4, 5]), false);
  assert.equal(one([1, 2, 3, 4]), false);
  assert.equal(one(undefined), false);
  // a lettered column must be named by its letter
  const lt: TakeShots = { ...t1, ids: [1, 2, 2, 3, 4], tags: ['1', '2a', '2b', '3', '4'] };
  assert.equal(one([1, '2a', '2b', 3, 4], t2, lt), true);
  assert.equal(one([1, 2, 2, 3, 4], t2, lt), false);
});
const cut: Timeline = { fps: 24, width: 1080, height: 1920, markers: [], tracks: [
  { id: 'V1', name: 'Picture', kind: 'video', clips: [{ id: 'k', src: t1.src, in: 0, out: 20, at: 0, label: 'S3 · take 1' }] },
  { id: 'A1', name: 'Dialogue', kind: 'audio', clips: [{ id: 'ka', src: t1.src, in: 0, out: 20, at: 0, label: 'S3 · take 1' }] },
] } as unknown as Timeline;
check('one to one: the same plan, not cut differently; an unknown shot, two under one or a null stays whole', () => {
  const ok = { ...t2, under: readUnder([1, 2, 3, 4, 5]) };
  assert.equal(samePlan(t1, ok), true);
  assert.equal(samePlan(ok, t1), true);
  const by = new Map([t1, ok].map((t) => [t.src, t]));
  const used = new Set(shotsOf(t1).map((s) => `${t1.src}#${s.n}`));
  assert.equal(cutDifferently('S3', [t1, ok], used, by).size, 0);
  for (const u of [[1, 2, 2, 4, 5], [1, 2, 4, 5, 6], [1, 2, null, 4, 5]]) {
    const bad = { ...t2, under: readUnder(u) };
    assert.deepEqual([...cutDifferently('S3', [t1, bad], used, new Map([t1, bad].map((t) => [t.src, t])))], [t2.src], JSON.stringify(u));
  }
});
check('a take numbered unlike the columns pairs by the list: its shot k goes in the place under[k] names', () => {
  // take 1's shots are numbered 2..6 (its shots file); take 2's own are 1..5; under.json names take 1's
  const a: TakeShots = { ...t1, ids: [2, 3, 4, 5, 6] };
  const b: TakeShots = { ...t2, under: readUnder([2, 3, 4, 5, 6]) };
  assert.deepEqual(shotsOf(b).map((s) => s.n), [1, 2, 3, 4, 5]);
  assert.deepEqual(pairedIds(shotsOf(a)), { ids: [2, 3, 4, 5, 6] });
  const cutA = JSON.parse(JSON.stringify(cut).split(t1.src).join(a.src)) as Timeline;
  const [, b2] = withUnderPlan([a, b], cutA);
  assert.deepEqual(shotsOf(b2).map((s) => s.n), [2, 3, 4, 5, 6]);
  // trying column 3 (take 2's own second shot, 4.17-9.21 s) puts that shot where take 1's shot 3 was, nothing else
  const by = new Map([a, b2].map((t) => [t.src, t]));
  const e = putShot(shotTimeline(cutA, by), 'S3', 3, b2, 'take 2', by, 'p');
  assert.ok(e);
  const v = e!.tl.tracks[0].clips.filter((c) => c.src === b.src);
  assert.equal(v.length, 1);
  assert.deepEqual([v[0].in, v[0].out, v[0].at], [4.166667, 9.208333, 4]); // 4.17-9.21 s on the 24 fps grid
  // lettered columns carry their letters over
  const l: TakeShots = { ...t1, ids: [1, 2, 2, 3, 4], tags: ['1', '2a', '2b', '3', '4'] };
  const [, c2] = withUnderPlan([l, { ...t2, under: readUnder([1, '2a', '2b', 3, 4]) }], cut);
  assert.deepEqual(shotsOf(c2).map((s) => s.tag ?? String(s.n)), ['1', '2a', '2b', '3', '4']);
  // not one to one: the take keeps its own numbers
  const [, d2] = withUnderPlan([a, { ...t2, under: readUnder([2, 3, 3, 5, 6]) }], cutA);
  assert.deepEqual(shotsOf(d2).map((s) => s.n), [1, 2, 3, 4, 5]);
});
check('it stays paired when it is the film\'s take itself', () => {
  const a: TakeShots = { ...t1, ids: [2, 3, 4, 5, 6] };
  const b: TakeShots = { ...t2, under: readUnder([2, 3, 4, 5, 6]) };
  const cutB = JSON.parse(JSON.stringify(cut).split(t1.src).join(b.src).split('"out":20').join('"out":24')) as Timeline;
  const [, b2] = withUnderPlan([a, b], cutB);
  assert.deepEqual(shotsOf(b2).map((s) => s.n), [2, 3, 4, 5, 6]);
});

// gaps allowed. A real film's S4: take 1 seven shots, take 2 five shots, under.json [3,4,5,6,7]; the film's S4
// has take 1's shot 1 deleted from the cut
const G = 'assets/films/f/generations/S4/takes';
const g1: TakeShots = { src: `${G}/take1/S4-take1-480p.mp4`, scene: 'S4', name: 'take 1', cuts: [2, 4, 6, 8, 10, 12], seconds: 14, state: 'ready', plan: 'previz/S4/a.json' };
const g2: TakeShots = { src: `${G}/take2/S4-take2-480p.mp4`, scene: 'S4', name: 'take 2', cuts: [3, 6, 9, 12], seconds: 15, state: 'ready', plan: '', under: readUnder([3, 4, 5, 6, 7]) };
// the cut: take 1's shots 2..7 (shot 1 deleted), each with its sound
const gcut: Timeline = { fps: 24, width: 1080, height: 1920, markers: [], tracks: [
  { id: 'V1', name: 'Picture', kind: 'video', clips: shotsOf(g1).slice(1).map((s, k) => ({ id: `v${s.n}`, src: g1.src, in: s.in, out: s.out, at: k * 2, label: `S4 · take 1 · shot ${s.n}` })) },
  { id: 'A1', name: 'Dialogue', kind: 'audio', clips: shotsOf(g1).slice(1).map((s, k) => ({ id: `a${s.n}`, src: g1.src, in: s.in, out: s.out, at: k * 2, label: `S4 · take 1 · shot ${s.n}` })) },
] } as unknown as Timeline;
check('gaps: [3,4,5,6,7] under seven shots pairs shot k with shot 3+k; a null, two under one, out of order, unknown, wrong count do not', () => {
  const o = (u: unknown, t: TakeShots = g2) => underOneToOne(readUnder(u), shotsOf(t).length, shotsOf(g1));
  assert.deepEqual(underPairs(g2.under, 5, shotsOf(g1)), [2, 3, 4, 5, 6]);
  assert.equal(o([3, 4, 5, 6, 7]), true);
  assert.equal(o([1, 2, 4, 6, 7]), true);
  assert.equal(o([3, 4, null, 6, 7]), false);
  assert.equal(o([3, 4, 4, 6, 7]), false);
  assert.equal(o([3, 5, 4, 6, 7]), false);
  assert.equal(o([3, 4, 5, 6, 8]), false);
  assert.equal(o([3, 4, 5, 6]), false);
  // one shot under one of many
  const single: TakeShots = { ...g2, cuts: [], seconds: 3 };
  assert.equal(o([4], single), true);
  assert.deepEqual(pairedIds(shotsOf(g1), readUnder([4])), { ids: [4] });
  // a lettered shot left out of the other take
  const lt: TakeShots = { ...t1, ids: [1, 2, 2, 3, 4], tags: ['1', '2a', '2b', '3', '4'] };
  assert.deepEqual(pairedIds(shotsOf(lt), readUnder([1, '2b', 3])), { ids: [1, 2, 3], tags: ['1', '2b', '3'] });
});
check('gaps: the same plan, numbered 3..7, never cut differently, with take 1\'s shot 1 out of the cut', () => {
  assert.equal(samePlan(g1, g2), true);
  const [, b] = withUnderPlan([g1, g2], gcut);
  assert.deepEqual(shotsOf(b).map((s) => s.n), [3, 4, 5, 6, 7]);
  const by = new Map([g1, b].map((t) => [t.src, t]));
  assert.equal(cutDifferently('S4', [g1, b], inFilm(shotTimeline(gcut, by), by), by).size, 0);
});
check('gaps: trying take 2\'s first shot puts only it in the place of the film\'s shot 3', () => {
  const [, b] = withUnderPlan([g1, g2], gcut);
  const by = new Map([g1, b].map((t) => [t.src, t]));
  const e = putShot(shotTimeline(gcut, by), 'S4', 3, b, 'take 2', by, 'p');
  assert.ok(e);
  const v = e!.tl.tracks[0].clips;
  assert.deepEqual(v.map((c) => c.id), ['v2', 'p', 'v4', 'v5', 'v6', 'v7']);
  const p = v.find((c) => c.id === 'p')!;
  assert.deepEqual([p.src, p.in, p.out, p.at], [g2.src, 0, 3, 2]);
  assert.deepEqual(e!.tl.tracks[1].clips.map((c) => c.id), ['a2', 'pa', 'a4', 'a5', 'a6', 'a7']);
});
check('gaps: a shot under a column whose film shot is out of the cut is added where that shot would be, as a same-plan take\'s is', () => {
  const h: TakeShots = { ...g2, under: readUnder([1, 4, 5, 6, 7]) };
  const [, b] = withUnderPlan([g1, h], gcut);
  assert.deepEqual(shotsOf(b).map((s) => s.n), [1, 4, 5, 6, 7]);
  const by = new Map([g1, b].map((t) => [t.src, t]));
  const e = putShot(shotTimeline(gcut, by), 'S4', 1, b, 'take 2', by, 'p');
  assert.ok(e);
  assert.deepEqual(e!.tl.tracks[0].clips.map((c) => c.id), ['p', 'v2', 'v3', 'v4', 'v5', 'v6', 'v7']);
  assert.match(e!.note, /added/);
});
check('gaps: the newer-take sign offers take 2\'s shot of the clip\'s number, and nothing for a column take 2 leaves out', () => {
  const [, b] = withUnderPlan([g1, g2], gcut);
  const by = new Map([g1, b].map((t) => [t.src, t]));
  const m = newerTakes(shotTimeline(gcut, by), by, [g1, b]);
  assert.equal(m.get('v2')?.shot, undefined);
  assert.equal(m.get('v2')?.take.src, g2.src);
  assert.deepEqual(m.get('v3')?.shot, { scene: 'S4', n: 3, src: g2.src });
  assert.deepEqual(m.get('v7')?.shot, { scene: 'S4', n: 7, src: g2.src });
});
console.log(`${n} checks passed`);
