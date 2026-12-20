// npx tsx scripts/scene-way-in-test.ts (npm run scene-way-in:test)
// A scene of the plan with no clip in the cut (for example S7, the keeper's speech,
// split off S2 and played between S2 and S3, had left the cut): the film's order of scenes (components/edit/filmOrder.ts)
// is the script's "Play order:" sentence, else the cut's; the Edit page (sceneAnchor, putShot) and the take tool (takeIn
// --new-scene) put the scene back at its place in that order, between the scenes before and after it, even with a stray
// clip of another scene's label after the last scene; --at with --new-scene is honoured at a cut between clips and
// refused, in words, inside one. Pure; never touches a film.
import assert from 'node:assert/strict';
import type { Timeline, TimelineClip } from '../src/server/types';
import { cutSceneOrder, playOrder } from '../src/components/edit/filmOrder';
import { clipTag, inFilm, mainTracks, putShot, sceneAnchor, sceneOf, shotClips, shotGap, takeNames, withPicks, type BySrc, type TakeShots } from '../src/components/edit/shots';
import { takeIn, type TakeInDone } from '../src/components/edit/takeIn';
import { startF } from '../src/components/edit/model';
import { placedView, type PlacePieceView } from '../src/components/edit/placeView';
import { takeInScene } from '../src/components/edit/shots';
import { layCheck } from '../src/components/edit/layCheck';

let n = 0;
const ok = (what: string, f: () => void) => { f(); n++; console.log(`ok ${n} - ${what}`); };

const F = 'assets/films/x/generations';
const tk = (scene: string, take: number, seconds: number, cuts: number[]): TakeShots => ({ src: `${F}/${scene}/takes/take${take}/${scene}-take${take}-480p.mp4`, scene, name: `take ${take}`, seconds, cuts, state: 'ready' });
const takes = [tk('S1', 1, 4, [2]), tk('S2', 1, 4, [2]), tk('S3', 1, 4, [2]), tk('S3', 4, 6, [2, 4]), tk('S6', 1, 4, [2]), tk('S4', 1, 4, [2]), tk('S5', 1, 4, [2]), tk('S7', 1, 6, [2, 4])];
const by: BySrc = new Map(takes.map((t) => [t.src, t]));
const T = (scene: string, take = 1) => takes.find((t) => t.scene === scene && t.name === `take ${take}`)!;
const clip = (id: string, t: TakeShots, from: number, to: number, at: number, label?: string): TimelineClip => ({ id, src: t.src, in: from, out: to, at, label: label ?? `${t.scene} · ${t.name} · shot ${from / 2 + 1}`, takeRef: { scene: t.scene, take: t.name } });
/** As the film was at rev 126: S1, S2, S3, S6, then a moment of S3's take 4 under an S3 label (a film's
 *  e23), then S4 and S5; S7 nowhere. Two-second shots, 24 fps. */
function cut(): Timeline {
  const pic: TimelineClip[] = [];
  let at = 0;
  const put = (id: string, t: TakeShots, from: number, to: number, label?: string) => { pic.push(clip(id, t, from, to, at, label)); at += to - from; };
  put('a1', T('S1'), 0, 2); put('a2', T('S1'), 2, 4);
  put('b1', T('S2'), 0, 2); put('b2', T('S2'), 2, 4);
  put('c1', T('S3'), 0, 2); put('c2', T('S3', 4), 2, 4);
  put('f1', T('S6'), 0, 2); put('f2', T('S6'), 2, 4);
  put('e23', T('S3', 4), 4, 6, 'S3 · take 4 · shot 5 · Maren lights the lamp');
  put('d1', T('S4'), 0, 2); put('d2', T('S4'), 2, 4);
  put('g1', T('S5'), 0, 2); put('g2', T('S5'), 2, 4);
  return { version: 'v17', fps: 24, width: 1920, height: 1080, at: '2026-12-17T00:00:00Z', markers: [], tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: pic.map((c) => ({ ...c })) },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: pic.map((c) => ({ ...c, id: `${c.id}a` })) },
  ] } as Timeline;
}
const ids = ['S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7'];
const script = 'The boards settled … Play order: S1, S2, S7, S3, S6, S4, S5. About 2:10 in all.';
const S2end = 4 * 2 * 24; // S1 and S2: four shots of two seconds
const done = (r: TakeInDone | { error: string }): TakeInDone => { if ('error' in r) throw new Error(`refused: ${r.error}`); return r; };

ok('the order: the script\'s "Play order:" sentence', () => {
  assert.deepEqual(playOrder(script, ids, cutSceneOrder(cut())), ['S1', 'S2', 'S7', 'S3', 'S6', 'S4', 'S5']);
});
ok('the order without the sentence: the cut\'s, a missing scene after the scene of the id before it', () => {
  assert.deepEqual(cutSceneOrder(cut()), ['S1', 'S2', 'S3', 'S6', 'S4', 'S5']);
  assert.deepEqual(playOrder('', ids, cutSceneOrder(cut())), ['S1', 'S2', 'S3', 'S6', 'S7', 'S4', 'S5']);
  assert.deepEqual(playOrder('', ['S1', 'S2', 'S3', 'S4'], ['S1', 'S3', 'S4']), ['S1', 'S2', 'S3', 'S4']);
  assert.deepEqual(playOrder('Play order: S2.', ['S1', 'S2'], []), ['S1', 'S2'], 'one scene named is no order');
});
const order = playOrder(script, ids, cutSceneOrder(cut()));
ok('the page: the missing scene\'s mark and its shot put back sit between S2 and S3 (not after S6, not by the stray S3 clip)', () => {
  const tl = cut();
  assert.equal(sceneAnchor(tl, by, 'S7', order), S2end);
  assert.equal(sceneAnchor(tl, by, 'S7', ids), 16 * 24, 'by id it would sit after S6, before the stray S3 clip (the fault)');
  const e = putShot(tl, 'S7', 1, T('S7'), 'take 1', by, 'p', order);
  assert.ok(e);
  assert.equal(e.at, S2end);
  const v = mainTracks(e.tl).v!.clips.sort((x, y) => x.at - y.at).map((c) => c.id);
  assert.deepEqual(v.slice(3, 6), ['b2', 'p', 'c1']);
});
const names = takeNames(takes, cut());
ok('the take tool, --new-scene: S7 take 1 whole, after S2 and before S3', () => {
  const r = done(takeIn(cut(), by, names, order, { scene: 'S7', take: T('S7'), name: 'take 1', newScene: true }));
  assert.deepEqual(r.in.map((p) => p.at), [S2end, S2end + 48, S2end + 96]);
  const v = mainTracks(r.tl!).v!.clips.sort((x, y) => x.at - y.at);
  assert.equal(v[7].id, 'c1');
  assert.equal(startF(v[7], 24), S2end + 144);
  assert.deepEqual(r.check, []);
});
ok('the take tool, --new-scene --at a cut between clips: there', () => {
  const at = 2 * 2 * 24; // between S1 and S2
  const r = done(takeIn(cut(), by, names, order, { scene: 'S7', take: T('S7'), name: 'take 1', newScene: true, at }));
  assert.deepEqual(r.in.map((p) => p.at), [at, at + 48, at + 96]);
  const whole = done(takeIn(cut(), by, names, order, { scene: 'S7', take: T('S7'), name: 'take 1', newScene: true, at, wholeTake: true }));
  assert.equal(Math.min(...whole.in.map((p) => p.at)), at, '--whole-take honours it too');
});
ok('the take tool, --new-scene --at inside a clip: refused, the nearest cuts named', () => {
  const r = takeIn(cut(), by, names, order, { scene: 'S7', take: T('S7'), name: 'take 1', newScene: true, at: S2end + 10 });
  assert.ok('error' in r);
  assert.match(r.error, /inside a clip of the picture: a scene goes in between two clips\. The nearest cuts are 00:00:08:00 and 00:00:10:00/);
});
ok('without --new-scene, a scene with no clip is still refused, in words', () => {
  const r = takeIn(cut(), by, names, order, { scene: 'S7', take: T('S7'), name: 'take 1' });
  assert.ok('error' in r && /has no clip in the cut/.test(r.error));
});

// ---- a SHOT with no clip in a scene that has others (a film v18): S3 has no shot 1 (that
// moment was the tail of a hand-laid clip the S7 try replaces); its shot 2 from take 1, 3 to 7 from take 4, 8 from take 3,
// and a stray take 4 clip under an S3 label after S6 (e23). S3 take 3 shot 1 tried in place went beside its own take's shot
// 8 (the fault: "the take's own other shots" rule took any shot of the take, not only one of the same place); a missing
// shot with nothing of its take in the cut went after the highest lower shot anywhere, the stray e23 after S6 included.
const s3t = (take: number) => tk('S3', take, 16, [2, 4, 6, 8, 10, 12, 14]);
const takes18 = [tk('S1', 1, 4, [2]), tk('S2', 1, 4, [2]), tk('S7', 1, 6, [2, 4]), tk('S7', 2, 6, [2, 4]), s3t(1), s3t(2), s3t(3), s3t(4), tk('S6', 1, 4, [2]), tk('S4', 1, 4, [2]), tk('S5', 1, 4, [2])];
const by18: BySrc = new Map(takes18.map((t) => [t.src, t]));
const T18 = (scene: string, take = 1) => takes18.find((t) => t.scene === scene && t.name === `take ${take}`)!;
/** v18's shape, two-second shots: S1, S2, S7 (take 2), S3 shots 2 to 8 (no 1), S6, e23 (S3 take 4 shot 5), S4, S5.
 *  `without`: S3 shots left out. */
function cut18(without: number[] = []): Timeline {
  const pic: TimelineClip[] = [];
  let at = 0;
  const put = (id: string, t: TakeShots, k: number, label?: string) => { pic.push(clip(id, t, (k - 1) * 2, k * 2, at, label)); at += 2; };
  put('a1', T18('S1'), 1); put('a2', T18('S1'), 2);
  put('b1', T18('S2'), 1); put('b2', T18('S2'), 2);
  put('s1', T18('S7', 2), 1); put('s2', T18('S7', 2), 2); put('s3', T18('S7', 2), 3);
  if (!without.includes(2)) put('c2', T18('S3', 1), 2);
  for (const k of [3, 4, 5, 6, 7]) if (!without.includes(k)) put(`c${k}`, T18('S3', 4), k);
  if (!without.includes(8)) put('c8', T18('S3', 3), 8, 'S3 · take 3 · shot 8 · Tobias: Not tonight.');
  put('f1', T18('S6'), 1); put('f2', T18('S6'), 2);
  put('e23', T18('S3', 4), 5, 'S3 · take 4 · shot 5 · Maren lights the lamp');
  put('d1', T18('S4'), 1); put('d2', T18('S4'), 2);
  put('g1', T18('S5'), 1); put('g2', T18('S5'), 2);
  return { version: 'v18', fps: 24, width: 1920, height: 1080, at: '2026-12-17T00:00:00Z', markers: [], tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: pic.map((c) => ({ ...c })) },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: pic.map((c) => ({ ...c, id: `${c.id}a` })) },
  ] } as Timeline;
}
const names18 = takeNames(takes18, cut18());
const order18 = playOrder(script, ids, cutSceneOrder(cut18()));
const ids18 = (tl: Timeline) => mainTracks(tl).v!.clips.sort((x, y) => x.at - y.at).map((c) => c.id);
const S7in = 4 * 48; // S1 and S2
const s7Tries = [1, 2, 3].map((k) => ({ scene: 'S7', n: k, src: T18('S7').src }));
const s3One = { scene: 'S3', n: 1, src: T18('S3', 3).src };
ok('v18: S7 shots 1 to 3 and S3 shot 1 tried at once come out in story order: S7:1, S7:2, S7:3, S3:1, then S3 shot 2', () => {
  const e = withPicks(cut18(), [...s7Tries, s3One], by18, names18, 'try', order18)!;
  assert.deepEqual(e.placed.map((p) => `${p.scene}:${p.n}@${p.at}`), [`S7:1@${S7in}`, `S7:2@${S7in + 48}`, `S7:3@${S7in + 96}`, `S3:1@${S7in + 144}`]);
  assert.deepEqual(ids18(e.tl).slice(4, 9), ['try0', 'try1', 'try2', 'try3', 'c2']);
});
ok('v18: the same tries chosen the other way round (S3 shot 1 first) land the same', () => {
  const e = withPicks(cut18(), [s3One, ...s7Tries], by18, names18, 'try', order18)!;
  assert.deepEqual(ids18(e.tl).slice(4, 9), ['try1', 'try2', 'try3', 'try0', 'c2']);
  assert.equal(e.placed[0].at, S7in + 144);
});
ok('v18: S3 shot 1 alone goes right before S3 shot 2, never beside its own take\'s shot 8', () => {
  const e = putShot(cut18(), 'S3', 1, T18('S3', 3), 'take 3', by18, 'p', order18)!;
  assert.equal(e.at, S7in + 144);
  assert.deepEqual(ids18(e.tl).slice(6, 9), ['s3', 'p', 'c2']);
});
ok('v18: a missing shot goes after the nearest lower shot of the scene\'s main run, not after the stray e23 past S6', () => {
  const tl = cut18([6]);
  const e = putShot(tl, 'S3', 6, T18('S3', 2), 'take 2', by18, 'p', order18)!;
  assert.deepEqual(ids18(e.tl).slice(9, 13), ['c4', 'c5', 'p', 'c7']);
  assert.equal(shotGap(mainTracks(tl).v!.clips, shotClips(tl, by18, 'S3'), '6', by18, 24), startF(mainTracks(tl).v!.clips.find((c) => c.id === 'c7')!, 24));
});
ok('v18: with no lower shot in the main run, right before the nearest higher one; a scene with none, the scene rule', () => {
  const tl = cut18([2, 3]);
  const e = putShot(tl, 'S3', 2, T18('S3', 2), 'take 2', by18, 'p', order18)!;
  assert.deepEqual(ids18(e.tl).slice(6, 9), ['s3', 'p', 'c4']);
  assert.equal(shotGap(mainTracks(tl).v!.clips, [], '2', by18, 24), undefined);
});
ok('the take tool: S3 take 3 --shot 1 goes in right before S3 shot 2, as the page puts it', () => {
  const r = done(takeIn(cut18(), by18, names18, order18, { scene: 'S3', take: T18('S3', 3), name: 'take 3', shots: ['1'] }));
  assert.deepEqual(r.in.map((p) => p.at), [S7in + 144]);
  assert.deepEqual(r.out, []);
});
ok('shot ids with letters order naturally: 3b after 3a, before 4; 10 after 9', () => {
  const t9: TakeShots = { ...tk('S9', 1, 4, [1, 2, 3]), ids: [3, 4, 9, 11], tags: ['3a', '4', '9', '11'] };
  const by0: BySrc = new Map([[t9.src, t9]]);
  const run = [0, 1, 2, 3].map((k) => ({ id: `k${k}`, src: t9.src, in: k, out: k + 1, at: k, scene: 'S9' }) as TimelineClip);
  assert.equal(shotGap(run, run, '3b', by0, 24), 24);
  assert.equal(shotGap(run, run, '10', by0, 24), 72);
  assert.equal(shotGap(run, run, '2', by0, 24), 0);
});

// ---- a piece of another scene's take put in from this scene's Takes view (S2 take 4's parts put in from
// S3's view were written "S3 · take 4 · shot 2", takeRef S3 take 4, though S3 has a take 4 of its own)
const s2t4: TakeShots = { ...tk('S2', 4, 6, [2, 4]), ids: [1, 1, 2], tags: ['1', 'S3:1', 'S3:2'] };
const byA: BySrc = new Map([...by18, [s2t4.src, s2t4]]);
ok('a piece of S2 take 4 filed as S3 shot 2: label and takeRef name S2\'s take, `scene` the scene it stands in', () => {
  const e = putShot(cut18([2]), 'S3', 2, s2t4, 'take 4', byA, 'p', order18, undefined, 'S3:2')!;
  const c = mainTracks(e.tl).v!.clips.find((x) => x.id === 'p')!;
  assert.equal(c.label, 'S3 · shot 2 · from S2 take 4');
  assert.deepEqual(c.takeRef, { scene: 'S2', take: 'take 4' });
  assert.equal(c.scene, 'S3');
  assert.equal(sceneOf(c, byA), 'S3');
  assert.equal(mainTracks(e.tl).a!.clips.find((x) => x.id === 'pa')?.takeRef?.scene, 'S2', 'its sound says the same');
  assert.deepEqual(ids18(e.tl).slice(6, 9), ['s3', 'p', 'c3']);
  // a scene's own take keeps its plain label
  const own = putShot(cut18([2]), 'S3', 2, T18('S3', 2), 'take 2', byA, 'q', order18)!;
  assert.equal(mainTracks(own.tl).v!.clips.find((x) => x.id === 'q')!.label, 'S3 · take 2 · shot 2');
});
ok('a clip of the old shape (takeRef S3 take 4 on S2 take 4\'s file) is still read by its file and times: S3, shot S3:2', () => {
  const tl = cut18([2]);
  const v = mainTracks(tl).v!;
  const old: TimelineClip = { id: 'cmxqui0i49', src: s2t4.src, in: 4, out: 6, at: v.clips.find((x) => x.id === 'c3')!.at, label: 'S3 · take 4 · shot 2', takeRef: { scene: 'S3', take: 'take 4' } };
  assert.equal(sceneOf(old, byA), 'S3');
  assert.equal(clipTag(old, byA), 'S3:2');
});
ok('in the film: every part a clip plays whole or for at least half its length, not only the one its middle is in', () => {
  const tl = cut18();
  const v = mainTracks(tl).v!;
  v.clips.push({ id: 'long', src: s2t4.src, in: 1.2, out: 6, at: 999 });
  const used = inFilm(tl, byA);
  assert.ok(used.has(`${s2t4.src}#S3:1`) && used.has(`${s2t4.src}#S3:2`));
  assert.ok(!used.has(`${s2t4.src}#1`), 'part 1 played for 0.8 of its 2 s: not in the film');
  v.clips.find((c) => c.id === 'long')!.in = 1;
  assert.ok(inFilm(tl, byA).has(`${s2t4.src}#1`), 'half of it: in the film');
});
// ---- the placing engine on (a film v18): the cut held the speech (S7) as hand-laid clips of
// S2 take 4 labelled "S2 · take 4 · shot 2" and "· shot 3"; the engine files those pieces under S7 shots 1 to 3 (and the
// tail of the second under S3 shot 1). The take tool read them by their labels: "S7 has no clip", and with --new-scene it
// laid S7 take 1 right after them, the speech played twice, its own check silent. Now it reads the takes as the page does
// (placeView.ts placedView on the engine's record, shots.ts sceneOf): S7 has those two clips.
const piece = (k: number, from: number, to: number, places: string[], marks: number[] = []): PlacePieceView => ({ k, from, to, places, kind: places.length > 1 ? 'span' : 'one', confidence: 0.9, why: 'test', marks: marks.map((t, j) => ({ t, place: places[j + 1] })), flags: [] });
const s2t4raw: TakeShots = { ...tk('S2', 4, 10, [2, 6, 8]), place: { by: 'place engine', pieces: [
  piece(1, 0, 2, ['S2:3']), piece(2, 2, 6, ['S7:1', 'S7:2'], [4]), piece(3, 6, 8, ['S7:3', 'S3:1'], [7.5]), piece(4, 8, 10, ['S3:2']),
] } };
const takesE = [tk('S1', 1, 4, [2]), tk('S2', 1, 4, [2]), tk('S3', 1, 4, [2]), tk('S4', 1, 4, [2]), tk('S7', 1, 6, [2, 4]), s2t4raw];
const filedE = placedView(takesE).takes;
const byE: BySrc = new Map(filedE.map((t) => [t.src, t]));
const byLabels: BySrc = new Map(takesE.map((t) => [t.src, t]));
const TE = (scene: string, take = 1) => filedE.find((t) => t.scene === scene && t.name === `take ${take}`)!;
const S2T4 = TE('S2', 4);
/** S1, S2 (take 1), the speech as two clips of S2 take 4 labelled as S2's (sp1 2–6 s, sp2 6–8 s), S3 shot 2, S4. */
function cutE(speech = true): Timeline {
  const pic: TimelineClip[] = [];
  let at = 0;
  const put = (id: string, t: TakeShots, from: number, to: number, label?: string) => { pic.push(clip(id, t, from, to, at, label)); at += to - from; };
  put('a1', TE('S1'), 0, 2); put('a2', TE('S1'), 2, 4);
  put('b1', TE('S2'), 0, 2); put('b2', TE('S2'), 2, 4);
  if (speech) { put('sp1', S2T4, 2, 6, 'S2 · take 4 · shot 2'); put('sp2', S2T4, 6, 8, 'S2 · take 4 · shot 3'); }
  put('c2', TE('S3'), 2, 4);
  put('d1', TE('S4'), 0, 2); put('d2', TE('S4'), 2, 4);
  return { version: 'v18', fps: 24, width: 1920, height: 1080, at: '2026-12-17T00:00:00Z', markers: [], tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: pic.map((c) => ({ ...c })) },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: pic.map((c) => ({ ...c, id: `${c.id}a` })) },
  ] } as Timeline;
}
const namesE = takeNames(filedE, cutE());
const orderE = playOrder(script, ids, cutSceneOrder(cutE()));
ok('engine on: the clips of S2 take 4 labelled as S2\'s are S7\'s, as the page reads them; by their labels alone they were S2\'s', () => {
  const tl = cutE();
  assert.equal(S2T4.placed, 'engine');
  assert.deepEqual(shotClips(tl, byE, 'S7').map((c) => c.id), ['sp1', 'sp2']);
  assert.deepEqual(shotClips(tl, byLabels, 'S7').map((c) => c.id), [], 'the old reading: S7 has no clip');
  assert.equal(sceneOf(mainTracks(tl).v!.clips.find((c) => c.id === 'sp2')!, byE), 'S7');
});
ok('engine on, --new-scene S7 take 1: refused in a plain sentence, the speech would play twice', () => {
  const r = takeIn(cutE(), byE, namesE, orderE, { scene: 'S7', take: TE('S7'), name: 'take 1', newScene: true });
  assert.ok('error' in r, 'refused');
  assert.match(r.error, /^S7 is in the cut already: sp1 at .*S7 shots 1 and 2.* and sp2 at .*S7 shot 3/);
  assert.match(r.error, /play those moments twice\. Leave out --new-scene/);
});
ok('engine on, S7 take 1 without --new-scene: in place of the two speech clips, nothing played twice', () => {
  const r = done(takeIn(cutE(), byE, namesE, orderE, { scene: 'S7', take: TE('S7'), name: 'take 1' }));
  assert.deepEqual(r.out.map((p) => p.id).sort(), ['sp1', 'sp2']);
  assert.equal(r.in.length, 3);
  assert.ok(!r.check.some((x) => /twice/.test(x)), r.check.join('\n'));
});
ok('the after-check reads clips as the page does: the double speech the old reading laid is named, S7 shot by shot', () => {
  const before = cutE();
  const old = done(takeIn(before, byLabels, takeNames(takesE, before), orderE, { scene: 'S7', take: takesE.find((t) => t.scene === 'S7')!, name: 'take 1', newScene: true }));
  assert.deepEqual(old.check, [], 'by the labels the old check saw nothing');
  const f = layCheck(before, old.tl!, byE).filter((x) => x.kind === 'same-place');
  assert.deepEqual(f.map((x) => /S7 plays its shot (\d+)/.exec(x.words)?.[1]).sort(), ['1', '2', '3'], f.map((x) => x.words).join('\n'));
  assert.ok(f.some((x) => /^S7 plays its shot 1 \(the plan's numbering\) twice: “S2 · take 4 · shot 2” at 00:00:08:00 \(sp1\) and “S7 · take 1 · shot 1”/.test(x.words)), f.map((x) => x.words).join('\n'));
});
ok('engine on, the scene asked of a piece of another take: S7 shot 1 from S2 take 4, labelled truthfully', () => {
  const t = takeInScene(S2T4, 'S7')!;
  const r = done(takeIn(cutE(false), byE, namesE, orderE, { scene: 'S7', take: t, name: 'take 4', newScene: true, shots: ['1'] }));
  assert.equal(r.in.length, 1);
  const c = mainTracks(r.tl!).v!.clips.find((x) => x.id === r.in[0].id)!;
  assert.equal(c.label, 'S7 · shot 1 · from S2 take 4');
  assert.deepEqual(c.takeRef, { scene: 'S2', take: 'take 4' });
  assert.equal(c.scene, 'S7');
  assert.deepEqual([c.in, c.out], [2, 4]);
  assert.match(r.said.join(' '), /parts filed by the placing engine under S2 shot 3 and S3 shots 1 and 2 are not put in here \(S7\)/);
});
ok('engine on, S2 take 4 asked in S7 on the v18 cut: its S7 parts play already (one clip over two parts plays both)', () => {
  const r = done(takeIn(cutE(), byE, namesE, orderE, { scene: 'S7', take: takeInScene(S2T4, 'S7')!, name: 'take 4' }));
  assert.equal(r.tl, undefined);
  assert.match(r.said.join(' '), /S7 shots 1, 2 and 3 of take 4: in the film already/);
});
ok('engine on, S2 take 4 in S2: only its piece filed under S2 goes in; the others are said, with the scenes to lay them', () => {
  const r = done(takeIn(cutE(), byE, namesE, orderE, { scene: 'S2', take: S2T4, name: 'take 4', shots: ['3'] }));
  assert.deepEqual(r.shots.map((x) => x.tag ?? String(x.n)), ['3']);
  assert.match(r.said[0], /under S7 shots 1, 2 and 3 and S3 shots 1 and 2 are not put in here \(S2\); lay them with those scenes \(--scene S7, --scene S3\)/);
  const no = takeIn(cutE(), byE, namesE, orderE, { scene: 'S2', take: S2T4, name: 'take 4', wholeTake: true });
  assert.ok('error' in no && /cannot go in whole in S2: the placing engine files parts of it under S7/.test(no.error));
});
console.log(`\n${n} checks passed`);
