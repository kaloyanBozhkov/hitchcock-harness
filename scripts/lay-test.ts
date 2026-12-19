// npm run lay:test — where a later take lands in the cut (components/edit/shots.ts putTake and putShot, takeIn.ts,
// the placement check layCheck.ts, the edit memory editMemory.ts), on a made-up cut: S1 (one take of two shots), S2 (take
// 1 of three shots, trimmed by the user), S3 (one take of two shots), and S2's later takes. The rules: only the clips
// showing the same moment are replaced; nothing plays twice; nothing of a take replaced whole is left; the film's length
// changes only by what the step says; clips before the place are untouched; a take numbered on its own goes in whole,
// never shot by shot by number; --in-place-of lays a shot exactly where it is named; and the user's edit of a take comes
// back when the take is put back. Pure: nothing on disk.
import assert from 'node:assert/strict';
import type { Timeline, TimelineClip } from '../src/server/types';
import { mainTracks, putShot, putTake, shotOf, shotTimeline, shotsOf, takeNames, withPicks, type BySrc, type TakeShots } from '../src/components/edit/shots';
import { takeIn, type TakeInDone } from '../src/components/edit/takeIn';
import { withUnderPlan } from '../src/components/edit/shotPlan';
import { endF, speedOf, startF, totalF, trimClip } from '../src/components/edit/model';
import { layCheck, layNoteTail } from '../src/components/edit/layCheck';

const F = 'assets/films/lay-sample';
const G = `${F}/generations`;
const src = (scene: string, k: number) => `${G}/${scene}/takes/take${k}/${scene}-take${k}-480p.mp4`;
const takes: TakeShots[] = [
  { src: src('S1', 1), scene: 'S1', name: 'take 1', seconds: 6, cuts: [3], state: 'ready' },
  { src: src('S2', 1), scene: 'S2', name: 'take 1', seconds: 9, cuts: [3, 6], state: 'ready' },
  // take 2: the same three moments, a little longer each (numbered as take 1)
  { src: src('S2', 2), scene: 'S2', name: 'take 2', seconds: 10, cuts: [4, 7], state: 'ready' },
  // take 3: cut into two shots, numbered on its own (nothing pairs it with take 1)
  { src: src('S2', 3), scene: 'S2', name: 'take 3', seconds: 8, cuts: [5], state: 'ready' },
  // take 4: two shots whose under.json pairs them with take 1's shots 2 and 3
  { src: src('S2', 4), scene: 'S2', name: 'take 4', seconds: 7, cuts: [3.5], state: 'ready', under: ['2', '3'] },
  { src: src('S3', 1), scene: 'S3', name: 'take 1', seconds: 4, cuts: [2], state: 'ready' },
];
const by: BySrc = new Map(takes.map((t) => [t.src, t]));
const T = (s: string, k: number) => by.get(src(s, k))!;
const clip = (id: string, scene: string, s: string, from: number, to: number, at: number, label: string): TimelineClip => ({ id, src: s, in: from, out: to, at, label, takeRef: { scene, take: label.split(' · ')[1] } });
const cut = (): Timeline => {
  const pic: TimelineClip[] = [
    clip('a1', 'S1', src('S1', 1), 0, 3, 0, 'S1 · take 1 · shot 1'), clip('a2', 'S1', src('S1', 1), 3, 6, 3, 'S1 · take 1 · shot 2'),
    clip('b1', 'S2', src('S2', 1), 0, 3, 6, 'S2 · take 1 · shot 1'), clip('b2', 'S2', src('S2', 1), 3, 6, 9, 'S2 · take 1 · shot 2'), clip('b3', 'S2', src('S2', 1), 6, 9, 12, 'S2 · take 1 · shot 3'),
    clip('d1', 'S3', src('S3', 1), 0, 2, 15, 'S3 · take 1 · shot 1'), clip('d2', 'S3', src('S3', 1), 2, 4, 17, 'S3 · take 1 · shot 2'),
  ];
  return {
    version: 'v1', fps: 24, width: 1080, height: 1920, at: '2026-12-01T00:00:00Z', markers: [],
    tracks: [
      { id: 'V1', kind: 'video', name: 'Picture', clips: pic.map((c) => ({ ...c })) },
      { id: 'A1', kind: 'audio', name: 'Dialogue', clips: pic.map((c) => ({ ...c, id: `${c.id}a` })) },
    ],
  } as Timeline;
};
const order = ['S1', 'S2', 'S3'];
const V = (tl: Timeline) => mainTracks(tl).v!.clips;
const scene = (tl: Timeline, s: string) => V(tl).filter((c) => c.takeRef?.scene === s).sort((a, b) => a.at - b.at);
const shape = (tl: Timeline, s: string) => scene(tl, s).map((c) => [c.src, c.in, c.out, speedOf(c), startF(c, tl.fps) - startF(scene(tl, s)[0], tl.fps)]);
const before = (tl: Timeline, f: number) => JSON.stringify(tl.tracks.map((t) => t.clips.filter((c) => endF(c, tl.fps) <= f).map((c) => [c.id, c.src, c.in, c.out, c.at])));
const done = (r: TakeInDone | { error: string }): TakeInDone => { if ('error' in r) throw new Error(`refused: ${r.error}`); return r; };
const kinds = (b: Timeline, a: Timeline) => layCheck(b, a, by).map((x) => x.kind);

let n = 0;
const failed: string[] = [];
const ok = (what: string, f: () => void) => {
  try { f(); n++; console.log(`ok · ${what}`); } catch (e) { failed.push(what); console.log(`FAIL · ${what}\n  ${(e as Error).message.split('\n').slice(0, 6).join('\n  ')}`); }
};

const tl = shotTimeline(cut(), by);
const names = takeNames(takes, tl);

ok('a take numbered as the film\'s goes in shot by shot: the same three moments, nothing twice, S1 untouched, the length by the difference', () => {
  const r = done(takeIn(tl, by, names, order, { scene: 'S2', take: T('S2', 2), name: 'take 2' }));
  assert.deepEqual(scene(r.tl!, 'S2').map((c) => [c.src, c.in, c.out]), [[src('S2', 2), 0, 4], [src('S2', 2), 4, 7], [src('S2', 2), 7, 10]]);
  assert.ok(!scene(r.tl!, 'S2').some((c) => c.src === src('S2', 1)), 'nothing of take 1 left');
  assert.equal(before(r.tl!, 6 * 24), before(tl, 6 * 24));
  assert.equal(totalF(r.tl!) - totalF(tl), 24);
  assert.equal(r.delta, 24);
  assert.deepEqual(kinds(tl, r.tl!), []);
  assert.equal(layNoteTail(tl, r.tl!, by), '');
});

ok('a take numbered on its own (two shots over take 1\'s three) goes in whole, in the scene\'s place, never shot by shot by number', () => {
  const r = done(takeIn(tl, by, names, order, { scene: 'S2', take: T('S2', 3), name: 'take 3' }));
  assert.deepEqual(scene(r.tl!, 'S2').map((c) => [c.src, c.in, c.out]), [[src('S2', 3), 0, 5], [src('S2', 3), 5, 8]]);
  assert.equal(totalF(r.tl!) - totalF(tl), -24);
  assert.deepEqual(kinds(tl, r.tl!), []);
  // the whole take over the scene: S3 moved up by the difference, its clips as they were
  assert.deepEqual(shape(r.tl!, 'S3'), shape(tl, 'S3'));
});

ok('a take whose under.json pairs its shots with take 1\'s 2 and 3 replaces those two moments only; take 1\'s shot 1 stays first', () => {
  const byU: BySrc = new Map(withUnderPlan(takes, tl).map((t) => [t.src, t]));
  const t4 = byU.get(src('S2', 4))!;
  const e = withPicks(tl, shotsOf(t4).map((x) => ({ scene: 'S2', n: x.n, src: t4.src })), byU, names, undefined, order)!;
  assert.ok(e);
  const r = { tl: e.tl };
  const s2 = scene(r.tl, 'S2');
  assert.deepEqual(s2.map((c) => c.src), [src('S2', 1), src('S2', 4), src('S2', 4)]);
  assert.deepEqual([s2[0].in, s2[0].out], [0, 3]);
  assert.deepEqual(kinds(tl, r.tl).filter((k) => k !== 'sound-step'), []);
});

ok('--in-place-of lays one shot exactly where it is named (take 3\'s shot 1 in place of take 1\'s shot 2), the length by the difference', () => {
  const e = putShot(tl, 'S2', 1, T('S2', 3), 'take 3', by, undefined, order, undefined, undefined, undefined, { inPlaceOf: ['b2'] });
  assert.ok(e, 'laid');
  const s2 = scene(e!.tl, 'S2');
  assert.deepEqual(s2.map((c) => [c.src, c.in, c.out]), [[src('S2', 1), 0, 3], [src('S2', 3), 0, 5], [src('S2', 1), 6, 9]]);
  assert.equal(totalF(e!.tl) - totalF(tl), 48);
});

ok('the user\'s edit comes back with its take: take 1 trimmed, take 2 put in, take 1 put back plays as the user had it, said in the step', () => {
  const v = mainTracks(tl).v!;
  const tr = trimClip(tl, { trackId: v.id, clipId: scene(tl, 'S2')[1].id }, 'head', 12, true)!;
  const edited = shape(tr.tl, 'S2');
  const swapped = putTake(tr.tl, 'S2', T('S2', 2), 'take 2', by, undefined, order)!;
  assert.deepEqual(shape(swapped.tl, 'S2').map((x) => [x[1], x[2]]), shotsOf(T('S2', 2), 24).map((s) => [s.in, s.out]), 'take 2 comes in as its own, whole');
  const back = putTake(swapped.tl, 'S2', T('S2', 1), 'take 1', by, undefined, order)!;
  assert.deepEqual(shape(back.tl, 'S2'), edited);
  assert.match(back.note, /with your earlier edit put back/);
  assert.equal(totalF(back.tl), totalF(tr.tl));
  // the memory survives a save (the cut written and read back as JSON)
  const rt = JSON.parse(JSON.stringify(swapped.tl)) as Timeline;
  assert.deepEqual(shape(putTake(rt, 'S2', T('S2', 1), 'take 1', by, undefined, order)!.tl, 'S2'), edited);
});

ok('one shot of take 1 put back alone comes back with its own trim', () => {
  const v = mainTracks(tl).v!;
  const tr = trimClip(tl, { trackId: v.id, clipId: scene(tl, 'S2')[1].id }, 'head', 12, true)!;
  const was = scene(tr.tl, 'S2')[1];
  const swapped = putTake(tr.tl, 'S2', T('S2', 2), 'take 2', by, undefined, order)!;
  const s2 = shotOf(T('S2', 1), 2, undefined, 24)!;
  assert.ok(s2);
  const e = putShot(swapped.tl, 'S2', 2, T('S2', 1), 'take 1', by, undefined, order)!;
  assert.ok(e, 'laid');
  const c = V(e.tl).find((x) => x.id === e.clipId)!;
  assert.deepEqual([c.in, c.out], [was.in, was.out]);
  assert.match(e.note, /with your earlier edit put back/);
});

ok('the placement check: a hand-made lay that plays a moment of a take twice is said', () => {
  const bad = JSON.parse(JSON.stringify(tl)) as Timeline;
  const v = mainTracks(bad).v!;
  const b2 = v.clips.find((c) => c.id === 'b2')!;
  // take 1's shot 1 laid again in place of shot 2
  Object.assign(b2, { in: 0, out: 3, label: 'S2 · take 1 · shot 1' });
  assert.ok(kinds(tl, bad).includes('twice'), JSON.stringify(layCheck(tl, bad, by)));
  assert.match(layNoteTail(tl, bad, by), /^ · check: /);
});

ok('the placement check: a later take laid beside the shot it remakes (both kept) is said', () => {
  const r = done(takeIn(tl, by, names, order, { scene: 'S2', take: T('S2', 2), name: 'take 2' }));
  const both = JSON.parse(JSON.stringify(r.tl)) as Timeline;
  const v = mainTracks(both).v!;
  // take 1's three clips put back after take 2's, nothing removed
  const end = Math.max(...scene(both, 'S2').map((c) => c.at + c.out - c.in));
  v.clips.push(...scene(tl, 'S2').map((c, k) => ({ ...c, id: `x${k}`, at: end + (c.at - 6) })));
  assert.ok(layCheck(r.tl!, both, by).length > 0, 'something said');
});

if (failed.length) { console.log(`lay-test: ${failed.length} of ${n + failed.length} failed`); process.exit(1); }
console.log(`lay-test: ${n} checks passed`);
