// npx tsx scripts/shown-number-test.ts
// a made-up S4 as it stands: take 1, the planned take, seven shots with an idle under.json
// [1..7]; take 2, in the film, five shots with [3,4,5,6,7]; the lamp pick-ups standing for "6"; the working cut with
// take 2's clips labelled by its own numbers 1–5 and FIX-S4-lamp take 2 after the scene. Then the numbers the Edit page
// shows (components/edit/filmNumbers.ts).
import assert from 'node:assert/strict';
import type { Timeline } from '../src/server/types';
import { bothSaid, filmNumbers, headTitle, sceneNumbers, shotSaid, shownId, shownIds, shownName, shownNo } from '../src/components/edit/filmNumbers';
import { otherKey, pickupView } from '../src/components/edit/pickupRows';
import { inFilm, putShot, shotNo, shotsOf, shotTimeline, takeNames, type TakeShots } from '../src/components/edit/shots';
import { cutDifferently, filmTakeOf, idleUnder } from '../src/components/edit/shotPlan';
import type { GenPlan } from '../src/components/shots/places';
const F = 'assets/films/the-lighthouse/generations';
const T1 = `${F}/S4/takes/take1/S4-take1-480p.mp4`, T2 = `${F}/S4/takes/take2/S4-take2-480p.mp4`;
const W1 = `${F}/FIX-S4-lamp/takes/take1/FIX-S4-lamp-take1-480p.mp4`, W2 = `${F}/FIX-S4-lamp/takes/take2/FIX-S4-lamp-take2-480p.mp4`;
const takes: TakeShots[] = [
  { src: T1, scene: 'S4', name: 'take 1', cuts: [1.8, 3.8, 5.5, 7.7, 9.7, 11.5], seconds: 14, state: 'ready', plan: 'previz/S4/S4-previz-take-7.json', under: ['1', '2', '3', '4', '5', '6', '7'] },
  { src: T2, scene: 'S4', name: 'take 2', cuts: [5, 6, 9.75, 18.75], seconds: 23.042, state: 'ready', plan: '', under: ['3', '4', '5', '6', '7'] },
  { src: W1, scene: 'S4', name: 'FIX S4 lamp · take 1', cuts: [], seconds: 9, state: 'ready' },
  { src: W2, scene: 'S4', name: 'FIX S4 lamp · take 2', cuts: [], seconds: 9.042, state: 'ready' },
] as TakeShots[];
const gens: GenPlan[] = [
  { name: 'S4', scene: 'S4', plan: Array.from({ length: 7 }, (_, i) => ({ id: String(i + 1) })) },
  { name: 'FIX-S4-lamp', scene: 'S4', plan: [{ id: '6' }], prompt: ['6'], stands: { schema: 1, scene: 'S4', shots: [{ places: ['6'] }] } as never },
];
const clip = (id: string, src: string, i: number, o: number, at: number, label: string) => ({ id, src, in: i, out: o, at, label, takeRef: { scene: 'S4', take: label.split(' · ').slice(1, -1).join(' · ') } });
const v = [
  clip('a', T1, 2.417, 3.875, 56.75, 'S4 · take 1 · shot 2'),
  clip('b', T2, 0.767, 5, 58, 'S4 · take 2 · shot 1'), clip('c', T2, 5, 6, 61.667, 'S4 · take 2 · shot 2'),
  clip('d', T2, 6, 8.8125, 62.667, 'S4 · take 2 · shot 3'), clip('e', T2, 8.8125, 9.75, 64.917, 'S4 · take 2 · shot 3'),
  clip('f', T2, 9.75, 18.75, 65.875, 'S4 · take 2 · shot 4'), clip('g', T2, 18.75, 23.042, 74.875, 'S4 · take 2 · shot 5'),
  clip('h', W2, 0.875, 9.042, 79.167, 'S4 · FIX-S4-lamp · take 2 · shot 6'),
];
const cut = { fps: 24, width: 1080, height: 1920, markers: [], tracks: [
  { id: 'V1', name: 'Picture', kind: 'video', clips: v },
  { id: 'A1', name: 'Dialogue', kind: 'audio', clips: v.map((c) => ({ ...c, id: `${c.id}a` })) },
] } as unknown as Timeline;

let n = 0;
const check = (name: string, fn: () => void) => { fn(); n++; console.log(`PASS ${name}`); };
const pv = pickupView({ takes, scenes: [{ id: 'S4', shots: 7 }], gens, cut });
const get = (src: string) => pv.takes.find((t) => t.src === src)!;
const ids = (src: string) => shotsOf(get(src)).map((s) => s.tag ?? String(s.n));

check('S4: take 1\'s idle list [1..7] is harmless: take 1 keeps 1–7, take 2 is placed at 3–7 by its list', () => {
  assert.deepEqual(ids(T1), ['1', '2', '3', '4', '5', '6', '7']);
  assert.deepEqual(ids(T2), ['3', '4', '5', '6', '7']);
  assert.equal(idleUnder(takes[0]), true);
  assert.equal(idleUnder(takes[1]), false);
});
check('S4: every film clip of take 2 is in the column its list names, whatever its label says; the stray pick-up under 6', () => {
  const tl = shotTimeline(cut, pv.by);
  const col = Object.fromEntries(tl.tracks[0].clips.map((c) => [c.id, shotNo(c, pv.by)]));
  assert.deepEqual(col, { a: 2, b: 3, c: 4, d: 5, e: 5, f: 6, g: 7, h: 6 });
  const used = inFilm(tl, pv.by);
  const ready = pv.takes.filter((t) => t.state === 'ready');
  assert.equal(filmTakeOf('S4', ready, used, pv.by)?.src, T2);
  assert.equal(cutDifferently('S4', ready, used, pv.by).size, 0);
});
check('S4: the lamp pick-ups stand for 6 (no "6–7"); the stray one in the cut says where it sits', () => {
  assert.deepEqual(ids(W1), ['6']);
  assert.deepEqual(ids(W2), ['6']);
  const st = pv.stands.get(otherKey(W2, 1));
  assert.equal(st?.label, undefined);
  assert.match(st?.conflict ?? '', /stands record says place 6; in the cut it sits after place 7/);
});
check('S4: a lamp take not in the film goes in place of take 2\'s fourth shot (9.75–18.75), not after the scene', () => {
  const noStray = { ...cut, tracks: cut.tracks.map((t) => ({ ...t, clips: t.clips.filter((c) => c.id !== 'h' && c.id !== 'ha') })) } as Timeline;
  const e = putShot(noStray, 'S4', 6, get(W1), 'FIX-S4-lamp · take 1', pv.by, 'w1');
  const v = e!.tl.tracks[0].clips;
  assert.equal(v.find((c) => c.id === 'f'), undefined);
  const w = v.find((c) => c.id === 'w1')!;
  assert.equal(w.at, 65.875);
  assert.equal(v.find((c) => c.id === 'g')!.at, 74.875);
});
check('S4 today: with the stray lamp take 2 in the cut, lamp take 1 takes the stray\'s place (the pick-up rule)', () => {
  const e = putShot(cut, 'S4', 6, get(W1), 'FIX-S4-lamp · take 1', pv.by, 'w1');
  const v = e!.tl.tracks[0].clips;
  assert.ok(v.find((c) => c.id === 'f'));
  assert.equal(v.find((c) => c.id === 'w1')!.at, 79.166667);
});

// ---- the numbers the page shows
const names = takeNames(pv.takes, cut);
const fn = filmNumbers(pv.takes, cut, pv.by, names);
const s4 = fn.get('S4');
check('S4: columns 1–7 show –, –, 1, 2, 3, 4, 5 (take 2\'s places), the headings say the plan\'s number', () => {
  assert.ok(s4);
  assert.deepEqual([1, 2, 3, 4, 5, 6, 7].map((k) => shownNo(s4, k)), [null, null, 1, 2, 3, 4, 5]);
  assert.equal(headTitle(s4, 1), "Not in take 2 · the plan's shot 1");
  assert.equal(headTitle(s4, 6), "Shot 4 · the plan's shot 6");
});
check('S4: the lamp pick-up standing for "6" reads shot 4, on the page and for Alma', () => {
  const w = shotsOf(get(W2))[0];
  assert.equal(shownId(s4, w.tag ?? w.n), '4');
  assert.equal(shownName('S4 · FIX-S4-lamp · take 2 · shot 6', s4, 6), 'S4 · FIX-S4-lamp · take 2 · shot 4');
  assert.equal(shownName('S4 · FIX-S4-lamp · take 2 · shot 6 (to confirm)', s4, 6), 'S4 · FIX-S4-lamp · take 2 · shot 4 (to confirm)');
  assert.equal(shownName('S4 · FIX-S4-lamp · take 2 · shot 6', s4, 6, true), "S4 · FIX-S4-lamp · take 2 · shot 4 of take 2 (the plan's shot 6)");
  assert.equal(bothSaid(s4, 6), "shot 4 of take 2 (the plan's shot 6)");
  assert.equal(shownIds(s4, '6–7'), '4–5');
});
check('S4: take 2\'s clips, labelled by its own numbers, read the shot they show (by the clip, not the label)', () => {
  assert.equal(shownName('S4 · take 2 · shot 4', s4, 6), 'S4 · take 2 · shot 4');
  assert.equal(shownName('S4 · take 2 · shot 1', s4, 3), 'S4 · take 2 · shot 1');
  assert.equal(shownName('S4 · take 2', s4, 3), 'S4 · take 2');
});
check('S4: take 1\'s shots 3–7 read 1–5; its shots 1 and 2 read as not in the film\'s take', () => {
  assert.deepEqual(shotsOf(get(T1)).map((x) => shownId(s4, x.n)), [null, null, '1', '2', '3', '4', '5']);
  assert.equal(shotSaid(s4, 2), "the plan's shot 2");
  assert.equal(bothSaid(s4, 2), "the plan's shot 2 (not in take 2)");
  assert.equal(shownName('S4 · take 1 · shot 2', s4, 2), "S4 · take 1 · the plan's shot 2");
});
check('the film plays the planned take: nothing changes', () => {
  const only1 = { ...cut, tracks: cut.tracks.map((t) => ({ ...t, clips: [{ id: 'p', src: T1, in: 0, out: 14, at: 0, label: 'S4 · take 1', takeRef: { scene: 'S4', take: 'take 1' } }] })) } as unknown as Timeline;
  const v = pickupView({ takes, scenes: [{ id: 'S4', shots: 7 }], gens, cut: only1 });
  assert.equal(filmNumbers(v.takes, only1, v.by).size, 0);
  assert.equal(shownId(undefined, '6'), '6');
  assert.equal(headTitle(undefined, 6), undefined);
  assert.equal(shownName('S4 · x · shot 6', undefined, 6, true), 'S4 · x · shot 6');
});
check('no take of the scene in the film: nothing changes', () => {
  const none = { ...cut, tracks: cut.tracks.map((t) => ({ ...t, clips: [] })) } as unknown as Timeline;
  const v = pickupView({ takes, scenes: [{ id: 'S4', shots: 7 }], gens, cut: none });
  assert.equal(filmNumbers(v.takes, none, v.by).size, 0);
});
check('a one-to-one list [1..5] over five shots: nothing changes', () => {
  const A: TakeShots = { src: 'x/S9/takes/take1/a.mp4', scene: 'S9', name: 'take 1', cuts: [1, 2, 3, 4], seconds: 5, state: 'ready' };
  const B: TakeShots = { src: 'x/S9/takes/take2/b.mp4', scene: 'S9', name: 'take 2', cuts: [2, 4, 6, 8], seconds: 10, state: 'ready', under: ['1', '2', '3', '4', '5'] };
  const c = { fps: 24, width: 1080, height: 1920, markers: [], tracks: [{ id: 'V1', name: 'Picture', kind: 'video', clips: [{ id: 'b', src: B.src, in: 0, out: 10, at: 0 }] }] } as unknown as Timeline;
  const v = pickupView({ takes: [A, B], scenes: [{ id: 'S9' }], cut: c });
  assert.equal(filmNumbers(v.takes, c, v.by).size, 0);
});
check('lettered shots keep their letter on the new number', () => {
  const Q: TakeShots = { src: 'x/S8/takes/take2/q.mp4', scene: 'S8', name: 'take 2', cuts: [1, 2], seconds: 3, state: 'ready', under: ['2', '3a', '3b'], ids: [2, 3, 3], tags: ['2', '3a', '3b'] };
  const sn = sceneNumbers('S8', Q);
  assert.deepEqual([1, 2, 3].map((k) => shownNo(sn, k)), [null, 1, 2]);
  assert.equal(shownId(sn, '3b'), '2b');
  assert.equal(shownName('S8 · take 2 · shot 3b', sn, '3b'), 'S8 · take 2 · shot 2b');
});

// ---- cut v31: take 1 with no under.json; the lamp pick-up in the place of take 2's fourth shot
check('v31: the lamp pick-up in the film and its other take sit in one column, the one of take 2\'s fourth shot; it reads shot 4', () => {
  const t31 = takes.map((t) => (t.src === T1 ? { ...t, under: undefined } : t));
  const v31 = [
    clip('a', T1, 2.417, 3.875, 56.792, 'S4 · take 1 · shot 2'),
    clip('b', T2, 0.767, 5, 58.042, 'S4 · take 2 · shot 1'), clip('c', T2, 5, 6, 61.708, 'S4 · take 2 · shot 2'),
    clip('d', T2, 6, 8.8125, 62.708, 'S4 · take 2 · shot 3'), clip('e', T2, 8.8125, 9.75, 64.958, 'S4 · take 2 · shot 3'),
    clip('h', W2, 0.875, 9.042, 65.917, 'S4 · FIX-S4-lamp · take 2 · shot 6'),
    clip('g', T2, 18.75, 23.042, 74.083, 'S4 · take 2 · shot 5'),
  ];
  const c31 = { ...cut, tracks: [{ id: 'V1', name: 'Picture', kind: 'video', clips: v31 }, { id: 'A1', name: 'Dialogue', kind: 'audio', clips: v31.map((c) => ({ ...c, id: `${c.id}a` })) }] } as unknown as Timeline;
  const v = pickupView({ takes: t31, scenes: [{ id: 'S4', shots: 7 }], gens, cut: c31 });
  const tl = shotTimeline(c31, v.by);
  const col = Object.fromEntries(tl.tracks[0].clips.map((c) => [c.id, shotNo(c, v.by)]));
  assert.deepEqual(col, { a: 2, b: 3, c: 4, d: 5, e: 5, h: 6, g: 7 });
  const ids2 = (src: string) => shotsOf(v.takes.find((t) => t.src === src)).map((x) => x.tag ?? String(x.n));
  assert.deepEqual(ids2(W1), ['6']);
  assert.deepEqual(ids2(W2), ['6']);
  assert.equal(v.stands.get(otherKey(W2, 1))?.conflict, undefined);
  const f = filmNumbers(v.takes, c31, v.by, takeNames(v.takes, c31)).get('S4');
  assert.equal(shownName('S4 · FIX-S4-lamp · take 2 · shot 6', f, col.h!), 'S4 · FIX-S4-lamp · take 2 · shot 4');
  assert.equal(headTitle(f, 6), "Shot 4 · the plan's shot 6");
  // trying the other lamp take: in place of the one in the film, in the same place
  const e = putShot(c31, 'S4', 6, v.takes.find((t) => t.src === W1)!, 'FIX-S4-lamp · take 1', v.by, 'w1');
  const w = e!.tl.tracks[0].clips.find((c) => c.id === 'w1')!;
  assert.ok(Math.abs(w.at - 65.917) < 1 / 24);
  assert.equal(e!.tl.tracks[0].clips.some((c) => c.id === 'h'), false);
});

console.log(`${n} checks passed`);
