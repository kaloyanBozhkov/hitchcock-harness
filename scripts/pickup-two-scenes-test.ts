// npx tsx scripts/pickup-two-scenes-test.ts
// A pick-up that is itself a six-shot take over two scenes, on a made-up film: FIX-S34-reel remakes the plan's S3
// shots 4 and 5 and S4 shots 2 to 5 as one generation. Its folder name alone would call its scene "S34", a scene the
// film does not have, so no Takes view would list it and its places would read "out". Its stands record says the
// scene of each shot ("scene": "S3" on the first two): the take is a row of S3 with its shots 1–2 under places 4–5
// and of S4 with its shots 3–6 under places 2–5, each shot tried and used in its own scene. Pure: nothing on disk.
import assert from 'node:assert/strict';
import type { Timeline, TimelineClip } from '../src/server/types';
import type { GenPlan } from '../src/components/shots/places';
import { otherKey, pickupView, withAliases } from '../src/components/edit/pickupRows';
import { inFilm, mainTracks, sceneOf, shotKey, shotScene, shotsOf, shotTimeline, takeInScene, takeNames, withPicks, type Pick, type TakeShots } from '../src/components/edit/shots';
import { cutDifferently } from '../src/components/edit/shotPlan';
import { columnsOf } from '../src/components/edit/shotCols';
import { readStands, standsScenes } from '../src/components/shots/stands';
import { picksOf, placesLine } from '../src/components/takes/inbox';

let n = 0;
const ok = (what: string, f: () => void) => { f(); n++; console.log(`ok · ${what}`); };

// ---- the made-up film: S3 (5 planned shots) and S4 (7), one take each, and the pick-up's two takes
const F = 'assets/films/sample-two-scenes/generations';
const S3T1 = `${F}/S3/takes/take1/S3-take1-480p.mp4`, S4T1 = `${F}/S4/takes/take1/S4-take1-480p.mp4`;
const P = `${F}/FIX-S34-reel/takes`;
const FL1 = `${P}/take1/FIX-S34-reel-take1-480p.mp4`, FL2 = `${P}/take2/FIX-S34-reel-take2-480p.mp4`;
const scenes = [{ id: 'S3', title: 'S3', shots: 5 }, { id: 'S4', title: 'S4', shots: 7 }];
const takes: TakeShots[] = [
  { src: S3T1, scene: 'S3', name: 'take 1', seconds: 20, cuts: [6, 11, 17, 18.5], state: 'ready', made: 1 },
  { src: S4T1, scene: 'S4', name: 'take 1', seconds: 14, cuts: [1, 2.5, 4, 5.5, 7, 9.5], state: 'ready', made: 2 },
  { src: FL1, scene: 'S34', name: 'FIX S34 reel · take 1', seconds: 14, cuts: [2, 4, 6, 9, 11], state: 'ready', made: 3 },
  { src: FL2, scene: 'S34', name: 'FIX S34 reel · take 2', seconds: 14, cuts: [2, 4, 6, 9, 11], state: 'ready', made: 4 },
];
const plan = (ts: number[]) => ts.slice(0, -1).map((t0, i) => ({ id: String(i + 1), t0, t1: ts[i + 1] }));
const RAW = { schema: 1, scene: 'S4', by: 'alma', shots: [
  { stands_for: ['4'], scene: 'S3', t0: 0, t1: 2 }, { stands_for: ['5'], scene: 'S3', t0: 2, t1: 4 },
  { stands_for: ['2'], scene: 'S4', t0: 4, t1: 6 }, { stands_for: ['3'], scene: 'S4', t0: 6, t1: 9 },
  { stands_for: ['4'], scene: 'S4', t0: 9, t1: 11 }, { stands_for: ['5'], scene: 'S4', t0: 11, t1: 14 }] };
const RECORD = readStands(RAW)!;
const gensBase: GenPlan[] = [
  { name: 'S3', scene: 'S3', plan: plan([0, 6, 11, 17, 18.5, 20]) },
  { name: 'S4', scene: 'S4', plan: plan([0, 1, 2.5, 4, 5.5, 7, 9.5, 14]) },
];
const withRecord: GenPlan[] = [...gensBase, { name: 'FIX-S34-reel', scene: 'S4', stands: RECORD }];
const noRecord: GenPlan[] = [...gensBase, { name: 'FIX-S34-reel', scene: 'S34' }];
const checks = { [`${F}/S3/takes/take1`]: [6, 11, 17, 18.5], [`${F}/S4/takes/take1`]: [1, 2.5, 4, 5.5, 7, 9.5] };

const clip = (id: string, src: string, scene: string, take: string, shot: number, from: number, to: number, at: number): TimelineClip =>
  ({ id, src, in: from, out: to, at, label: `${scene} · ${take} · shot ${shot}`, takeRef: { scene, take } });
/** The cut with the pick-up's take 2 in the film: S3 take 1's shots 1–3, the pick-up's six clips (labelled as laid,
 *  all "S4 · … · shot n"), S4 take 1's shots 6 and 7. */
function cutWithPickup(): Timeline {
  const pt = 'FIX-S34-reel · take 2';
  const pic: TimelineClip[] = [
    clip('a1', S3T1, 'S3', 'take 1', 1, 0, 6, 0), clip('a2', S3T1, 'S3', 'take 1', 2, 6, 11, 6), clip('a3', S3T1, 'S3', 'take 1', 3, 11, 17, 11),
    ...[[0, 2], [2, 4], [4, 6], [6, 9], [9, 11], [11, 14]].map(([a, b], i) => clip(`p${i + 1}`, FL2, 'S4', pt, i + 1, a, b, 17 + a)),
    clip('b6', S4T1, 'S4', 'take 1', 6, 7, 9.5, 31), clip('b7', S4T1, 'S4', 'take 1', 7, 9.5, 14, 33.5),
  ];
  return { version: 'v1', fps: 24, width: 1080, height: 1920, markers: [], tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: pic },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: pic.map((c) => ({ ...c, id: `${c.id}a` })) },
  ] } as unknown as Timeline;
}
const cut = cutWithPickup();

/** What the Takes view draws for a scene (ShotViews.tsx: rows, columns, "out", cells, the "more shots in" note). */
function grid(gens: GenPlan[], sid: string) {
  const v = pickupView({ takes, scenes, gens, checks, cut });
  const tl = shotTimeline(cut, v.by);
  const names = takeNames(v.takes, tl);
  const used = withAliases(inFilm(tl, v.by), v.alias);
  const all = v.takes.map((t) => takeInScene(t, sid)).filter((t): t is TakeShots => !!t && t.state === 'ready');
  const strips = cutDifferently(sid, all, used, v.by);
  const mine = all.filter((t) => !strips.has(t.src));
  const here = (t: TakeShots) => shotsOf(t).filter((s) => shotScene(t, s) === sid);
  const lists = mine.map((t) => here(t).filter((s) => !v.other.has(otherKey(t.src, s.i))));
  const cols = columnsOf(lists);
  const out = Array.from({ length: cols }, (_, i) => i + 1).filter((c) => !mine.some((t, k) => lists[k].some((s) => s.n === c && used.has(shotKey(t.src, s)))));
  const cells = new Map(all.map((t) => [t.src, here(t).map((s) => ({ i: s.i, col: v.other.has(otherKey(t.src, s.i)) ? 'other' : s.n, in: used.has(shotKey(t.src, s)) }))]));
  const away = new Map(all.map((t) => [t.src, shotsOf(t).filter((s) => shotScene(t, s) !== sid).length]));
  return { v, tl, names, all, out, cells, away };
}
/** The clips a step takes out of the picture and the one it puts in. */
function step(p: Pick) {
  const { v, names } = grid(withRecord, p.scene);
  const e = withPicks(cut, [p], v.by, names);
  assert.ok(e, `the step ${JSON.stringify(p)} is made`);
  const ids = (tl: Timeline) => new Set((mainTracks(tl).v?.clips ?? []).map((c) => c.id));
  const before = ids(cut), after = ids(e.tl);
  return { gone: [...before].filter((x) => !after.has(x)), put: (mainTracks(e.tl).v?.clips ?? []).find((c) => c.id === e.ids[0])! };
}

ok('the record: six shots, a scene on each, read as written', () => {
  assert.equal(RECORD.scene, 'S4');
  assert.deepEqual(RECORD.shots.map((s) => `${s.scene}:${s.places.join('')}`), ['S3:4', 'S3:5', 'S4:2', 'S4:3', 'S4:4', 'S4:5']);
  assert.deepEqual(standsScenes(RECORD), ['S4', 'S3']);
  // an ordinary record has one scene
  assert.deepEqual(standsScenes(readStands({ schema: 1, scene: 'S4', shots: [{ stands_for: '6' }] })!), ['S4']);
});

ok('without the record: the pick-up is scene "S34", a row of neither S3 nor S4', () => {
  const s3 = grid(noRecord, 'S3'), s4 = grid(noRecord, 'S4');
  assert.ok(!s3.all.some((t) => t.src.includes('FIX-S34')) && !s4.all.some((t) => t.src.includes('FIX-S34')));
});

ok('with the record: S3 places 4–5 and S4 places 2–5 each hold one shot of take 2, in the film; the rest noted as in the other scene', () => {
  const s3 = grid(withRecord, 'S3'), s4 = grid(withRecord, 'S4');
  for (const g of [s3, s4]) assert.ok(g.all.some((t) => t.src === FL1) && g.all.some((t) => t.src === FL2), 'both takes are rows');
  assert.deepEqual(s3.cells.get(FL2), [{ i: 1, col: 4, in: true }, { i: 2, col: 5, in: true }]);
  assert.deepEqual(s4.cells.get(FL2)!.map((c) => [c.i, c.col, c.in]), [[3, 2, true], [4, 3, true], [5, 4, true], [6, 5, true]]);
  assert.deepEqual(s3.cells.get(FL1)!.map((c) => [c.i, c.col, c.in]), [[1, 4, false], [2, 5, false]]);
  assert.deepEqual(s3.out, []);
  assert.deepEqual(s4.out, [1]);
  assert.equal(s3.away.get(FL2), 4);
  assert.equal(s4.away.get(FL2), 2);
  // each of the six clips is of the scene its shot stands in, whatever its label says ("S4 · … · shot 1")
  const sc = (mainTracks(cut).v?.clips ?? []).filter((c) => c.id.startsWith('p')).map((c) => sceneOf(c, s4.v.by));
  assert.deepEqual(sc, ['S3', 'S3', 'S4', 'S4', 'S4', 'S4']);
});

ok('trying a scene\'s own take shot by shot replaces exactly the matching clip of the pick-up', () => {
  assert.deepEqual(step({ scene: 'S3', n: 4, src: S3T1 }).gone, ['p1']);
  assert.deepEqual(step({ scene: 'S3', n: 5, src: S3T1 }).gone, ['p2']);
  for (const [k, id] of [[2, 'p3'], [3, 'p4'], [4, 'p5'], [5, 'p6']] as const) {
    assert.deepEqual(step({ scene: 'S4', n: k, src: S4T1 }).gone, [id], `S4 take 1 shot ${k}`);
  }
  // the pick-up's other take, shot by shot, over its own clips, in either scene
  const a = step({ scene: 'S3', n: 5, src: FL1, tag: 'S3:5' });
  assert.deepEqual(a.gone, ['p2']);
  assert.equal(a.put.label, 'S3 · FIX-S34-reel · take 1 · shot 5');
  assert.equal(a.put.takeRef?.scene, 'S3');
  assert.deepEqual(step({ scene: 'S4', n: 5, src: FL1 }).gone, ['p6']);
});

ok('the Use from New takes: each shot goes to its own scene, and its line names each scene\'s places', () => {
  const { v } = grid(withRecord, 'S4');
  const t = v.takes.find((x) => x.src === FL2)!;
  assert.deepEqual(picksOf(t, new Set()).picks.map((p) => `${p.scene}:${p.n}`), ['S3:4', 'S3:5', 'S4:2', 'S4:3', 'S4:4', 'S4:5']);
  assert.equal(placesLine(t.scene, shotsOf(t).map((s) => ({ place: s.tag ?? String(s.n) }))), 'S3 · places 4–5 · S4 · places 2–5');
});

ok('asked again with the last answer kept (the page does it on every change of the cut): the same numbers', () => {
  const a = pickupView({ takes, scenes, gens: withRecord, checks, cut });
  const b = pickupView({ takes, scenes, gens: withRecord, checks, cut, keep: a.placed });
  assert.deepEqual(b.takes.find((t) => t.src === FL2)!.tags, ['S3:4', 'S3:5', '2', '3', '4', '5']);
});

ok('a single-scene multi-shot pick-up is unchanged: numbered by its places, no scene in its ids, one row', () => {
  const X = 'assets/films/x/generations';
  const S = `${X}/S2/takes/take1/S2-take1-480p.mp4`, Q = `${X}/FIX-two-S2/takes/take1/FIX-two-S2-take1-480p.mp4`;
  const ts: TakeShots[] = [
    { src: S, scene: 'S2', name: 'take 1', seconds: 12, cuts: [3, 6, 9], state: 'ready', made: 1 },
    { src: Q, scene: 'S2', name: 'FIX two S2 · take 1', seconds: 6, cuts: [3], state: 'ready', made: 2 },
  ];
  const gens: GenPlan[] = [{ name: 'S2', scene: 'S2', plan: [{ id: '1' }, { id: '2' }, { id: '3' }, { id: '4' }] },
    { name: 'FIX-two-S2', scene: 'S2', stands: readStands({ schema: 1, scene: 'S2', shots: [{ stands_for: '2' }, { stands_for: '3' }] })! }];
  const v = pickupView({ takes: ts, scenes: [{ id: 'S2', shots: 4 }], gens });
  const p = v.takes.find((t) => t.src === Q)!;
  assert.deepEqual(p.ids, [2, 3]);
  assert.equal(p.tags, undefined);
  assert.equal(takeInScene(p, 'S2'), p);
  assert.equal(takeInScene(p, 'S3'), undefined);
});

console.log(`\n${n} checks passed`);
