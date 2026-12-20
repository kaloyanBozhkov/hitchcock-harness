// npx tsx scripts/take-tool-test.ts
// The take tool (components/edit/takeIn.ts, scripts/take-tool.ts), on hand-made cuts and one synthetic film in a
// temp folder (deleted after): a scene's later take put in shot by shot, the same cut as the Takes view's "Use in the
// film" makes; a take with fewer shots than the scene; places kept; a hand-written clip over several shots replaced
// cleanly; one shot swapped; cut points given (and refused past the end); trims; a processed copy (`madeFrom`) known to
// the page as its take's shots, and a put-back over it that does not double; a pick-up in its place only; the refusals
// (scene not in the cut, still boards, wrong scene, copy off the take's clock); the server's check of `madeFrom`; and the
// command itself: a dry run writes nothing, --out writes outside the film, --write sends one drop into cut/alma/ and the
// cut points as the take's cuts.json. Never touches a real film.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { Timeline, TimelineClip } from '../src/server/types';
import { inFilm, mainTracks, putShot, shotNo, shotTimeline, takeNames, type BySrc, type TakeShots } from '../src/components/edit/shots';
import { pickupView } from '../src/components/edit/pickupRows';
import { replaceOf, cutSrcs, inFilmOf } from '../src/components/takes/inbox';
import { takeIn, type TakeInDone } from '../src/components/edit/takeIn';
import { totalF } from '../src/components/edit/model';

const F = 'assets/films/x';
const G = `${F}/generations`;
const takes: TakeShots[] = [
  { src: `${G}/S1/takes/take1/S1-take1-480p.mp4`, scene: 'S1', name: 'take 1', seconds: 6, cuts: [3], state: 'ready' },
  { src: `${G}/S2/takes/take1/S2-take1-480p.mp4`, scene: 'S2', name: 'take 1', seconds: 9, cuts: [3, 6], state: 'ready' },
  { src: `${G}/S2/takes/take2/S2-take2-480p.mp4`, scene: 'S2', name: 'take 2', seconds: 10, cuts: [4, 7], state: 'ready' },
  { src: `${G}/S2/takes/take3/S2-take3-480p.mp4`, scene: 'S2', name: 'take 3', seconds: 8, cuts: [5], state: 'ready' },
  { src: `${G}/FIX-x-S2/takes/take1/FIX-x-S2-take1-480p.mp4`, scene: 'S2', name: 'FIX-x-S2 · take 1', seconds: 2, cuts: [], ids: [2], state: 'ready' },
  { src: `${G}/S3/takes/take1/S3-take1-480p.mp4`, scene: 'S3', name: 'take 1', seconds: 4, cuts: [2], state: 'ready' },
];
const by: BySrc = new Map(takes.map((t) => [t.src, t]));
const T = (src: string) => by.get(src)!;
const S2t1 = takes[1].src, S2t2 = takes[2].src, S2t3 = takes[3].src, FIX = takes[4].src;
const clip = (id: string, scene: string, src: string, from: number, to: number, at: number, label: string): TimelineClip => ({ id, src, in: from, out: to, at, label, takeRef: { scene, take: label.split(' · ')[1] } });
/** S1 (2 shots), S2 take 1 (3 shots), S3 (2 shots); an effect and music; markers after S2. */
const cut = (s2?: TimelineClip[]): Timeline => {
  const pic: TimelineClip[] = [
    clip('a1', 'S1', takes[0].src, 0, 3, 0, 'S1 · take 1 · shot 1'), clip('a2', 'S1', takes[0].src, 3, 6, 3, 'S1 · take 1 · shot 2'),
    ...(s2 ?? [clip('b1', 'S2', S2t1, 0, 3, 6, 'S2 · take 1 · shot 1'), clip('b2', 'S2', S2t1, 3, 6, 9, 'S2 · take 1 · shot 2'), clip('b3', 'S2', S2t1, 6, 9, 12, 'S2 · take 1 · shot 3')]),
  ];
  const end = Math.max(...pic.map((c) => c.at + c.out - c.in));
  pic.push(clip('d1', 'S3', takes[5].src, 0, 2, end, 'S3 · take 1 · shot 1'), clip('d2', 'S3', takes[5].src, 2, 4, end + 2, 'S3 · take 1 · shot 2'));
  return {
    version: 'v1', fps: 24, width: 1080, height: 1920, at: '2026-12-08T00:00:00Z',
    markers: [{ at: end + 1, text: 'in S3' }],
    tracks: [
      { id: 'V1', kind: 'video', name: 'Picture', clips: pic.map((c) => ({ ...c })) },
      { id: 'A1', kind: 'audio', name: 'Dialogue', clips: pic.map((c) => ({ ...c, id: `${c.id}a` })) },
      { id: 'A2', kind: 'audio', name: 'Effects', clips: [{ id: 'fx1', src: `${F}/fx.wav`, in: 0, out: 1, at: end + 0.5 }] },
    ],
  } as Timeline;
};
const names = (tl: Timeline) => takeNames(takes, tl);
const order = ['S1', 'S2', 'S3'];
const done = (r: TakeInDone | { error: string }): TakeInDone => { if ('error' in r) throw new Error(`refused: ${r.error}`); return r; };
const err = (r: TakeInDone | { error: string }): string => { assert.ok('error' in r, 'expected a refusal'); return (r as { error: string }).error; };
const V = (tl: Timeline) => mainTracks(tl).v!.clips;
const A = (tl: Timeline) => mainTracks(tl).a!.clips;
const scene = (tl: Timeline, s: string) => V(tl).filter((c) => c.takeRef?.scene === s);
/** What plays, without ids: each track's clips (file, stretch, place) and the markers. */
const plays = (tl: Timeline) => JSON.stringify({ t: tl.tracks.map((t) => [t.id, t.clips.map((c) => [c.src, c.in, c.out, c.at, c.label ?? '']).sort((a, b) => Number(a[3]) - Number(b[3]))]), m: tl.markers.map((m) => [m.at, m.text]) });

let n = 0;
const ok = (what: string, f: () => void | Promise<void>) => Promise.resolve(f()).then(() => { n++; console.log(`ok · ${what}`); });

(async () => {
  await ok('a later take of a scene goes in shot by shot: one clip a shot with its A1 twin, labels and takeRef in the page\'s form, what follows moved', () => {
    const tl = cut();
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2' }));
    const s2 = scene(r.tl!, 'S2');
    assert.deepEqual(s2.map((c) => c.label), ['S2 · take 2 · shot 1', 'S2 · take 2 · shot 2', 'S2 · take 2 · shot 3']);
    assert.deepEqual(s2.map((c) => [c.in, c.out, c.at]), [[0, 4, 6], [4, 7, 10], [7, 10, 13]]);
    assert.ok(s2.every((c) => c.src === S2t2 && c.takeRef?.scene === 'S2' && c.takeRef.take === 'take 2' && /^c[0-9a-z]+$/.test(c.id)));
    for (const c of s2) assert.ok(A(r.tl!).some((a) => a.id === `${c.id}a` && a.src === c.src && a.in === c.in && a.out === c.out && a.at === c.at), `twin of ${c.id}`);
    assert.equal(r.delta, 24);
    assert.equal(V(r.tl!).find((c) => c.id === 'd1')!.at, 16);
    assert.equal(r.tl!.tracks.find((t) => t.id === 'A2')!.clips[0].at, 16.5);
    assert.equal(r.tl!.markers[0].at, 17);
    assert.match(r.note, /^S2: take 2 put in, one clip per shot \(shots 1, 2 and 3\) in place of take 1, 24 f longer, at 00:00:06:00 \(take tool\)$/);
  });

  await ok('…the same cut as the Takes view\'s "Use in the film" of that take (inbox.ts replaceOf)', () => {
    const tl = cut();
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2' }));
    const page = replaceOf(shotTimeline(tl, by), T(S2t2), by, names(tl), order, new Set());
    assert.equal(plays(r.tl!), plays(page.after!));
  });

  // (a take cut into another count than the film's is never laid by its numbers; it goes in
  // whole, and --keep, which names places by number, is refused for it)
  await ok('a take with fewer shots than the scene goes in whole: the scene\'s old shot 3 goes too; --keep 3 is refused', () => {
    const tl = cut();
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t3), name: 'take 3' }));
    assert.deepEqual(scene(r.tl!, 'S2').map((c) => c.label), ['S2 · take 3 · shot 1', 'S2 · take 3 · shot 2']);
    assert.equal(A(r.tl!).filter((c) => c.takeRef?.scene === 'S2').length, 2);
    assert.equal(totalF(r.tl!), totalF(tl) - 24);
    assert.match(r.note, /^S2: the whole of take 3 \(2 shots\) in place of take 1, 24 f shorter/);
    assert.ok(r.said.some((x) => /not numbered as the film's take/.test(x)));
    assert.match(err(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t3), name: 'take 3', keep: ['3'] })), /--keep/);
    const lo = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', leaveOut: ['2'] }));
    assert.deepEqual(scene(lo.tl!, 'S2').map((c) => c.label), ['S2 · take 2 · shot 1', 'S2 · take 2 · shot 3']);
  });

  await ok('a hand-written clip over several shots ("S2 · take 1 · shots 1-3") is replaced cleanly, one clip a shot', () => {
    const tl = cut([clip('h', 'S2', S2t1, 0, 9, 6, 'S2 · take 1 · shots 1-3')]);
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2' }));
    assert.deepEqual(scene(r.tl!, 'S2').map((c) => c.label), ['S2 · take 2 · shot 1', 'S2 · take 2 · shot 2', 'S2 · take 2 · shot 3']);
    assert.ok(!V(r.tl!).some((c) => c.src === S2t1) && !A(r.tl!).some((c) => c.src === S2t1));
    assert.equal(V(r.tl!).length, 2 + 3 + 2);
    assert.equal(A(r.tl!).length, 2 + 3 + 2);
  });

  await ok('one shot swapped (--shot 2): only its place changes', () => {
    const tl = cut();
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', shots: ['2'] }));
    assert.deepEqual(scene(r.tl!, 'S2').map((c) => c.label), ['S2 · take 1 · shot 1', 'S2 · take 2 · shot 2', 'S2 · take 1 · shot 3']);
    assert.equal(r.out.length, 1);
    assert.equal(r.in.length, 1);
    assert.match(r.note, /^S2 shot 2: take 2 in place of take 1, at 00:00:09:00 \(take tool\)$/);
  });

  await ok('cut points given: the shots are cut there; one past the take\'s end, or a shot it does not have, is refused', () => {
    const tl = cut();
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', cuts: [2.5, 7] }));
    assert.deepEqual(scene(r.tl!, 'S2').map((c) => [c.in, c.out]), [[0, 2.5], [2.5, 7], [7, 10]]);
    assert.match(err(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', cuts: [2.5, 10.5] })), /The cut point 10\.5 s is at or past the end of take 2, which is 10\.000 s long/);
    assert.match(err(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', shots: ['5'] })), /take 2 has no shot 5 \(to put in\): its shots are 1, 2 and 3/);
  });

  await ok('trims: frames off a shot\'s head and tail, its sound with it, what follows closing up', () => {
    const tl = cut();
    const plain = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2' }));
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', trims: [{ shot: '2', head: 6, tail: 3 }] }));
    const s2 = scene(r.tl!, 'S2')[1];
    assert.deepEqual([s2.in, s2.out, s2.at], [4.25, 6.875, 10]);
    assert.ok(A(r.tl!).some((a) => a.id === `${s2.id}a` && a.in === 4.25 && a.out === 6.875));
    assert.equal(totalF(r.tl!), totalF(plain.tl!) - 9);
    assert.match(r.note, /trimmed: shot 2 head −6 f, tail −3 f/);
    assert.match(err(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', trims: [{ shot: '2', head: 50, tail: 30 }] })), /72 frames long: 80 frames cannot be taken off it/);
  });

  const COPY = `${F}/cut/derived/S2-take2-cropped.mp4`;
  await ok('a processed copy: the clips play it and name the take (madeFrom); the page knows them as the take\'s shots', () => {
    const tl = cut();
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', copy: { src: COPY, seconds: 10, what: 'cropped' } }));
    const s2 = scene(r.tl!, 'S2');
    assert.ok(s2.every((c) => c.src === COPY && c.madeFrom === S2t2));
    assert.deepEqual(s2.map((c) => c.label), ['S2 · take 2 · shot 1 (cropped)', 'S2 · take 2 · shot 2 (cropped)', 'S2 · take 2 · shot 3 (cropped)']);
    assert.ok(s2.every((c) => A(r.tl!).some((a) => a.id === `${c.id}a` && a.src === S2t2 && !a.madeFrom)), 'the sound keeps the take\'s own file');
    // the page's map: the copy's clips are shots 1, 2, 3 of take 2, in the film under take 2 in the Takes view
    const view = pickupView({ takes, scenes: [], cut: r.tl! });
    assert.deepEqual(s2.map((c) => shotNo(c, view.by)), [1, 2, 3]);
    assert.equal(view.alias.get(COPY), S2t2);
    assert.ok(inFilm(r.tl!, view.by).has(`${COPY}#2`));
    assert.equal(inFilmOf(r.tl!, T(S2t2)), 'in');
    assert.ok(cutSrcs(r.tl!)!.has(S2t2));
    // a put-back of take 1's shot 2 over it from the Takes view replaces it and its sound: nothing doubled
    const back = putShot(shotTimeline(r.tl!, view.by), 'S2', 2, T(S2t1), 'take 1', view.by)!;
    assert.deepEqual(scene(back.tl, 'S2').map((c) => c.label), ['S2 · take 2 · shot 1 (cropped)', 'S2 · take 1 · shot 2', 'S2 · take 2 · shot 3 (cropped)']);
    assert.equal(V(back.tl).length, V(r.tl!).length);
    assert.equal(A(back.tl).length, A(r.tl!).length);
    // with its sound from the copy too
    const snd = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', copy: { src: COPY, seconds: 10, sound: true } }));
    assert.ok(scene(snd.tl!, 'S2').every((c) => A(snd.tl!).some((a) => a.id === `${c.id}a` && a.src === COPY && a.madeFrom === S2t2)));
    assert.match(err(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', copy: { src: COPY, seconds: 9.5 } })), /must be on the take's own clock/);
  });

  await ok('a copy without madeFrom (as before) still has no shot: the case the tool prevents', () => {
    const tl = cut([clip('x', 'S2', COPY, 0, 10, 6, 'S2 · take 2 · cropped')]);
    const view = pickupView({ takes, scenes: [], cut: tl });
    assert.equal(shotNo(V(tl).find((c) => c.id === 'x')!, view.by), undefined);
    // the tool, given that cut, replaces the unnumbered copy with the take's shots and leaves nothing doubled
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', copy: { src: COPY, seconds: 10 } }));
    assert.equal(scene(r.tl!, 'S2').length, 3);
    assert.equal(A(r.tl!).filter((c) => c.takeRef?.scene === 'S2').length, 3);
  });

  await ok('a pick-up goes in its place only (FIX-x-S2 redoes shot 2); the scene\'s other shots stay', () => {
    const tl = cut();
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(FIX), name: 'FIX-x-S2 · take 1' }));
    assert.deepEqual(scene(r.tl!, 'S2').map((c) => c.label), ['S2 · take 1 · shot 1', 'S2 · FIX-x-S2 · take 1 · shot 2', 'S2 · take 1 · shot 3']);
    assert.equal(r.delta, -24);
  });

  await ok('a shot the film already shows from the same file stays as it is (its trims kept)', () => {
    const tl = cut([clip('b1', 'S2', S2t2, 0.5, 4, 6, 'S2 · take 2 · shot 1'), clip('b2', 'S2', S2t1, 3, 6, 9.5, 'S2 · take 1 · shot 2')]);
    const r = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2' }));
    const s2 = scene(r.tl!, 'S2');
    assert.deepEqual(s2.map((c) => [c.id, c.in, c.out]).slice(0, 1), [['b1', 0.5, 4]]);
    assert.deepEqual(s2.map((c) => c.label), ['S2 · take 2 · shot 1', 'S2 · take 2 · shot 2', 'S2 · take 2 · shot 3']);
    assert.ok(r.said.some((s) => /shot 1 of take 2: in the film already, left as it is \(trims kept\)/.test(s)));
    const again = done(takeIn(r.tl!, by, names(r.tl!), order, { scene: 'S2', take: T(S2t2), name: 'take 2' }));
    assert.equal(again.tl, undefined);
    assert.match(again.note, /nothing to change/);
  });

  await ok('refusals: a scene not in the cut (unless --new-scene), a scene still on boards, the wrong scene, a take not cut yet', () => {
    const tl = cut([]);
    assert.match(err(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2' })), /S2 has no clip in the cut/);
    const nw = done(takeIn(tl, by, names(tl), order, { scene: 'S2', take: T(S2t2), name: 'take 2', newScene: true }));
    assert.deepEqual(scene(nw.tl!, 'S2').map((c) => c.at), [6, 10, 13]);
    const boards = cut([{ id: 'p1', src: `${F}/boards/S2-1.png`, in: 0, out: 3, at: 6, plan: 'board', scene: 'S2', shot: 1 } as TimelineClip]);
    assert.match(err(takeIn(boards, by, names(boards), order, { scene: 'S2', take: T(S2t2), name: 'take 2' })), /still its boards on the timeline/);
    assert.match(err(takeIn(cut(), by, names(cut()), order, { scene: 'S3', take: T(S2t2), name: 'take 2' })), /is a take of S2, not S3/);
    const waiting = { ...T(S2t2), cuts: undefined, state: 'waiting' as const };
    assert.match(err(takeIn(cut(), by, names(cut()), order, { scene: 'S2', take: waiting, name: 'take 2' })), /still finding its cuts/);
  });

  await ok('two takes of one pick-up as two beats: the second laid with --at or --after is added after the first, nothing replaced; without a place it replaces the first, as before; --keep with a place takes nothing out', () => {
    // FIX-ext-S2: a chain of extensions after S2, both takes numbered as places 4 and 5 (as the placing engine filed a film's)
    const E1 = `${G}/FIX-ext-S2/takes/take1/FIX-ext-S2-take1-480p.mp4`, E2 = `${G}/FIX-ext-S2/takes/take2/FIX-ext-S2-take2-480p.mp4`;
    const byE: BySrc = new Map(by)
      .set(E1, { src: E1, scene: 'S2', name: 'FIX-ext-S2 · take 1', seconds: 4, cuts: [2], ids: [4, 5], state: 'ready' })
      .set(E2, { src: E2, scene: 'S2', name: 'FIX-ext-S2 · take 2', seconds: 3, cuts: [1.5], ids: [4, 5], state: 'ready' });
    const ext = (id: string, from: number, to: number, at: number, k: number): TimelineClip => ({ id, src: E1, in: from, out: to, at, label: `S2 · FIX-ext-S2 · take 1 · shot ${k}`, takeRef: { scene: 'S2', take: 'FIX-ext-S2 · take 1' } });
    const tl = cut([clip('b1', 'S2', S2t1, 0, 3, 6, 'S2 · take 1 · shot 1'), clip('b2', 'S2', S2t1, 3, 6, 9, 'S2 · take 1 · shot 2'), clip('b3', 'S2', S2t1, 6, 9, 12, 'S2 · take 1 · shot 3'), ext('e4', 0, 2, 15, 4), ext('e5', 2, 4, 17, 5)]);
    const nm = new Map(takeNames([...byE.values()], tl));
    const ask = { scene: 'S2', take: byE.get(E2)!, name: 'FIX-ext-S2 · take 2' };
    // without a place: in place of take 1, as before
    const rep = done(takeIn(tl, byE, nm, order, ask));
    assert.deepEqual(rep.out.map((p) => p.id).sort(), ['e4', 'e5']);
    assert.ok(!V(rep.tl!).some((c) => c.src === E1));
    assert.match(rep.note, /in place of FIX-ext-S2 · take 1/);
    for (const [how, extra] of [['--at', { at: 19 * 24 }], ['--after', { after: 'e5' }]] as const) {
      const r = done(takeIn(tl, byE, nm, order, { ...ask, ...extra }));
      assert.deepEqual(r.out, [], `${how}: nothing taken out`);
      const s2 = V(r.tl!).filter((c) => c.takeRef?.scene === 'S2');
      assert.deepEqual(s2.map((c) => [c.label, c.at]), [['S2 · take 1 · shot 1', 6], ['S2 · take 1 · shot 2', 9], ['S2 · take 1 · shot 3', 12],
        ['S2 · FIX-ext-S2 · take 1 · shot 4', 15], ['S2 · FIX-ext-S2 · take 1 · shot 5', 17], ['S2 · FIX-ext-S2 · take 2 · shot 4', 19], ['S2 · FIX-ext-S2 · take 2 · shot 5', 20.5]], how);
      assert.deepEqual(s2.slice(-2).map((c) => [c.src, c.in, c.out, c.takeRef?.take]), [[E2, 0, 1.5, 'FIX-ext-S2 · take 2'], [E2, 1.5, 3, 'FIX-ext-S2 · take 2']], how);
      for (const c of s2.slice(-2)) assert.ok(A(r.tl!).some((a) => a.id === `${c.id}a` && a.src === E2 && a.at === c.at), `${how}: twin of ${c.id}`);
      assert.equal(r.delta, 72, how);
      assert.equal(totalF(r.tl!), totalF(tl) + 72, how);
      assert.equal(V(r.tl!).find((c) => c.id === 'd1')!.at, 22, `${how}: S3 moved by the take's length`);
      assert.equal(r.tl!.markers[0].at, 23, how);
      assert.match(r.note, /^S2: FIX-ext-S2 · take 2 added after clip e5 \(“S2 · FIX-ext-S2 · take 1 · shot 5”\) at 00:00:19:00, nothing replaced, one clip per shot \(shots 4 and 5\), 72 f longer \(take tool\)/, how);
    }
    // --keep 4 --keep 5 with a place: the take's shots still go in (nothing is replaced anyway), said so
    const kept = done(takeIn(tl, byE, nm, order, { ...ask, at: 19 * 24, keep: ['4', '5'] }));
    assert.equal(kept.in.length, 2);
    assert.deepEqual(kept.out, []);
    assert.ok(kept.said.some((x) => /--keep: nothing is replaced when a place is named/.test(x)));
    // without a place, --keep 4 --keep 5 leaves nothing, as before
    assert.match(err(takeIn(tl, byE, nm, order, { ...ask, keep: ['4', '5'] })), /Nothing of FIX-ext-S2 · take 2 is left to put in/);
    // a place inside a clip goes to its nearer end; --at and --after together, --after for a scene's own take, and a clip not in the cut are refused
    const mid = done(takeIn(tl, byE, nm, order, { ...ask, at: Math.round(18.5 * 24) }));
    assert.equal(mid.in[0].at, 19 * 24);
    assert.ok(mid.said.some((x) => /inside “S2 · FIX-ext-S2 · take 1 · shot 5” \(e5\)/.test(x)));
    assert.match(err(takeIn(tl, byE, nm, order, { ...ask, at: 19 * 24, after: 'e5' })), /not both/);
    assert.match(err(takeIn(tl, byE, nm, order, { scene: 'S2', take: T(S2t2), name: 'take 2', after: 'b3' })), /--after places a pick-up's take/);
    assert.match(err(takeIn(tl, byE, nm, order, { ...ask, after: 'zz' })), /No clip zz on the picture track/);
  });

  await ok('the server checks madeFrom: a path in the film repo, not the clip\'s own file, not on a subtitle line', async () => {
    const { validateTimeline } = await import('../src/server/edit/timeline');
    const film = { slug: 'x', dir: '/r/assets/films/x', repo: '/r', title: 'x', show: (p: string) => p };
    const tl = (c: Partial<TimelineClip>) => ({ version: 'v2', fps: 24, width: 1080, height: 1920, at: '2026-12-08T00:00:00Z', markers: [], tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: [{ id: 'c1', src: COPY, in: 0, out: 1, at: 0, ...c }] }] });
    assert.deepEqual((await validateTimeline(tl({ madeFrom: S2t2 }), film, { files: false })).problems, []);
    assert.match((await validateTimeline(tl({ madeFrom: '/abs/x.mp4' }), film, { files: false })).problems.join(), /madeFrom is the path of the take/);
    assert.match((await validateTimeline(tl({ madeFrom: COPY }), film, { files: false })).problems.join(), /madeFrom is the path of the take/);
  });

  // ---- the command, on a synthetic film in a temp folder
  const root = mkdtempSync(path.join(os.tmpdir(), 'take-tool-test-'));
  try {
    await ok('the command: a dry run writes nothing; --out writes outside the film; --write sends one drop and the cut points as cuts.json', () => {
      const repo = path.join(root, 'repo');
      const dir = path.join(repo, 'assets', 'films', 'x');
      const mk = (rel: string, secs: number) => {
        const abs = path.join(dir, rel);
        mkdirSync(path.dirname(abs), { recursive: true });
        execFileSync('/opt/homebrew/bin/ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', `color=c=gray:s=64x112:r=24:d=${secs}`, '-pix_fmt', 'yuv420p', '-y', abs]);
        return abs;
      };
      const store: Record<string, unknown> = {};
      for (const t of takes.filter((k) => k.scene === 'S2' || k.scene === 'S1' || k.scene === 'S3')) {
        const rel = t.src.replace(`${F}/`, '');
        const abs = mk(rel, t.seconds!);
        const st = statSync(abs);
        store[rel] = { size: st.size, mtime: Math.floor(st.mtimeMs), seconds: t.seconds, cuts: t.cuts, v: 2 };
      }
      mk('cut/derived/S2-take2-cropped.mp4', 10);
      mkdirSync(path.join(dir, 'harness'), { recursive: true });
      writeFileSync(path.join(dir, 'harness', 'shots.json'), JSON.stringify(store));
      writeFileSync(path.join(dir, 'brief.md'), '# X\n');
      const tl = cut();
      writeFileSync(path.join(dir, 'cut', 'working.json'), JSON.stringify({ ...tl, rev: 7 }));
      const run = (...a: string[]) => {
        try { return { code: 0, out: execFileSync('node_modules/.bin/tsx', ['scripts/take-tool.ts', '--repo', repo, '--film', 'x', ...a], { encoding: 'utf8', env: { ...process.env, HARNESS_FILM_REPO: repo, HARNESS_DIR: path.join(root, 'harness') } }) }; }
        catch (e) { const x = e as { status: number; stdout: string }; return { code: x.status, out: x.stdout }; }
      };
      const snapshot = () => JSON.stringify(readdirSync(dir, { recursive: true }).sort());
      const before = snapshot();
      const dry = run('--scene', 'S2', '--take', 'take 2');
      assert.equal(dry.code, 0, dry.out);
      assert.match(dry.out, /Puts in \(3\)/);
      assert.match(dry.out, /Dry run: nothing written/);
      assert.equal(snapshot(), before);
      const outFile = path.join(root, 'drop.json');
      const o = run('--scene', 'S2', '--take', `${G}/S2/takes/take2/S2-take2-480p.mp4`, '--copy', 'cut/derived/S2-take2-cropped.mp4', '--copy-what', 'cropped', '--out', outFile);
      assert.equal(o.code, 0, o.out);
      const drop = JSON.parse(readFileSync(outFile, 'utf8')) as { basedOnRev: number; tracks: Timeline['tracks'] };
      assert.equal(drop.basedOnRev, 7);
      assert.equal(drop.tracks[0].clips.filter((c) => c.madeFrom === S2t2).length, 3);
      assert.equal(snapshot(), before);
      const bad = run('--scene', 'S2', '--take', 'take 2', '--cuts', '3,12');
      assert.equal(bad.code, 1);
      assert.match(bad.out, /^Refused: The cut point 12 s is at or past the end of take 2/m);
      const none = run('--scene', 'S2', '--take', 'take 9');
      assert.match(none.out, /no take of S2 is called "take 9"[\s\S]*"take 2" \(assets\/films\/x\/generations\/S2\/takes\/take2\/S2-take2-480p\.mp4\)/);
      const w = run('--scene', 'S2', '--take', 'take 2', '--cuts', '3,7', '--write', '--wait', '1');
      assert.equal(w.code, 3, w.out);
      const drops = readdirSync(path.join(dir, 'cut', 'alma'));
      assert.equal(drops.length, 1);
      assert.match(drops[0], /^\d{8}-\d{6}\.json$/);
      const sent = JSON.parse(readFileSync(path.join(dir, 'cut', 'alma', drops[0]), 'utf8')) as { basedOnRev: number; note: string; tracks: Timeline['tracks'] };
      assert.equal(sent.basedOnRev, 7);
      assert.match(sent.note, /^S2: take 2 put in, one clip per shot/);
      assert.deepEqual(JSON.parse(readFileSync(path.join(dir, 'generations', 'S2', 'takes', 'take2', 'cuts.json'), 'utf8')).cuts, [3, 7]);
      assert.deepEqual(JSON.parse(snapshot()).filter((p: string) => !JSON.parse(before).includes(p)).sort(), ['cut/alma', `cut/alma/${drops[0]}`, 'generations/S2/takes/take2/cuts.json']);
    });
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
  console.log(`\n${n} checks passed`);
})().catch((e) => { console.error(e); process.exit(1); });
