// npx tsx scripts/move-shot-test.ts — a clip of the main picture track dragged along it onto the film's other shots
// (moveShot.ts): on another clip's body it replaces that clip,
// keeping its own edit, the replaced clip remembered, its old place closing up; near a join it goes between the two; on
// its own join nothing; over no other clip the plain move as before. Each branch on a small made-up cut. Pure.
import assert from 'node:assert/strict';
import type { Timeline, TimelineClip } from '../src/server/types';
import { endF, lenF, moveClip, startF, takeRefusal, totalF } from '../src/components/edit/model';
import { groupRun, moveAim, moveOnto } from '../src/components/edit/moveShot';
import { putShot, type BySrc, type TakeShots } from '../src/components/edit/shots';

let n = 0;
const failed: string[] = [];
const ok = (what: string, f: () => void) => {
  try { f(); n++; console.log(`ok · ${what}`); } catch (e) { failed.push(what); console.log(`FAIL · ${what}\n  ${(e as Error).message.split('\n').slice(0, 8).join('\n  ')}`); }
};
const F = 'assets/films/x/generations';
const src = (s: string, k: number) => `${F}/${s}/takes/take${k}/${s}-take${k}.mp4`;
const pic = (id: string, file: string, at: number, inS: number, outS: number, x: Partial<TimelineClip> = {}): TimelineClip => ({ id, src: file, in: inS, out: outS, at, label: `${id} · shot`, takeRef: { scene: file.split('/')[3], take: `take ${file.split('take').pop()![0]}` }, ...x });
/** V1 a b c d (2 s, 2 s, 3 s, 2 s), each with its sound on A1; a music bed on A2 over all; a subtitle line over c. */
function cut(): Timeline {
  const A = src('S1', 1), B = src('S2', 1), C = src('S3', 1), D = src('S4', 1);
  const v = [pic('a', A, 0, 0, 2), pic('b', B, 2, 0, 2), pic('c', C, 4, 1, 4, { fadeOut: 0.25, label: 'S3 · take 1 · shot 2' }), pic('d', D, 7, 0, 2)];
  return { fps: 24, width: 1920, height: 1080, markers: [{ at: 5, text: 'on c' }, { at: 8, text: 'on d' }], tracks: [
    { id: 'V1', kind: 'video', name: 'Picture', clips: v },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: v.map((c) => ({ ...c, id: `${c.id}a` })) },
    { id: 'A2', kind: 'audio', name: 'Music', clips: [{ id: 'bed', src: 'assets/films/x/audio/music/bed.wav', in: 0, out: 9, at: 0 }] },
    { id: 'C1', kind: 'captions', name: 'Subtitles', clips: [{ id: 'l1', text: 'Three seconds of c.', in: 0, out: 2, at: 4.5 }] },
  ] } as unknown as Timeline;
}
const V = (tl: Timeline) => tl.tracks.find((t) => t.id === 'V1')!.clips;
const T = (tl: Timeline, id: string) => tl.tracks.find((t) => t.id === id)!.clips;
const order = (tl: Timeline) => V(tl).map((c) => `${c.id}@${startF(c, 24)}`).join(' ');
const Z = 4;                // 4 px a frame: a join's zone is 12 px, 3 frames
const mid = (tl: Timeline, id: string) => { const c = V(tl).find((k) => k.id === id)!; return (startF(c, 24) + endF(c, 24)) / 2; };

ok('zones: over another clip\'s body replace, near a join insert, on its own joins stay, over its own place or past the film nothing', () => {
  const tl = cut();
  assert.deepEqual(moveAim(tl, ['c'], mid(tl, 'a'), Z), { kind: 'replace', clipId: 'a', from: 0, to: 48 });
  assert.deepEqual(moveAim(tl, ['c'], 47, Z), { kind: 'insert', f: 48, left: 'a', right: 'b' });
  assert.deepEqual(moveAim(tl, ['c'], 49, Z), { kind: 'insert', f: 48, left: 'a', right: 'b' });
  assert.deepEqual(moveAim(tl, ['c'], 95, Z), { kind: 'stay' }, 'the end of b is where c starts');
  assert.deepEqual(moveAim(tl, ['c'], 169, Z), { kind: 'stay' }, 'the start of d is where c ends');
  assert.equal(moveAim(tl, ['c'], 130, Z), undefined, 'over its own place');
  assert.equal(moveAim(tl, ['c'], 400, Z), undefined, 'past the film');
});
ok('replace: c in a\'s place exactly as it was (in, out, fade, label, sound), a and its sound gone, c\'s place closed, the line with it', () => {
  const tl = cut();
  const e = moveOnto(tl, ['c'], moveAim(tl, ['c'], mid(tl, 'a'), Z)!)!;
  assert.equal(order(e.tl), 'c@0 b@72 d@120');
  const c0 = V(tl).find((k) => k.id === 'c')!, c1 = V(e.tl).find((k) => k.id === 'c')!;
  const { at: _a, was: _w, ...k0 } = c0; const { at: _b, was: _x, ...k1 } = c1; void _a; void _b; void _w; void _x;
  assert.deepEqual(k1, k0);
  assert.deepEqual(T(e.tl, 'A1').map((k) => `${k.id}@${startF(k, 24)}`), ['ca@0', 'ba@72', 'da@120']);
  assert.ok(!V(e.tl).some((k) => k.id === 'a'));
  assert.equal(totalF(e.tl), 216, 'the bed still runs 9 s');
  assert.equal(endF(V(e.tl).at(-1)!, 24), 168, 'the picture lost a\'s 48 frames, no black');
  assert.deepEqual(T(e.tl, 'C1').map((k) => startF(k, 24)), [12], 'the line moved with c');
  assert.deepEqual(e.tl.markers.map((m) => Math.round(m.at * 24)), [24, 144], 'c\'s bookmark went with it, d\'s moved with the picture');
  assert.match(e.note, /^moved “S3 · take 1 · shot 2” in place of “a · shot” at 00:00:00:00 on V1; its old place closed, the film 48 f shorter$/);
  assert.deepEqual(e.ref, { trackId: 'V1', clipId: 'c' });
  assert.deepEqual(V(tl).map((k) => k.id), ['a', 'b', 'c', 'd'], 'the cut handed in is untouched');
});
ok('replace: the replaced clip is remembered on the clip that took its place; its take put back there comes back as it was', () => {
  const tl = cut();
  // a trimmed and sped-up a, so its memory is the user's edit, not the whole shot
  const a = V(tl)[0]; a.in = 0.5; a.speed = 1.5; T(tl, 'A1')[0].in = 0.5; T(tl, 'A1')[0].speed = 1.5;
  const e = moveOnto(tl, ['c'], { kind: 'replace', clipId: 'a', from: 0, to: lenF(a, 24) })!;
  const w = V(e.tl).find((k) => k.id === 'c')!.was!;
  assert.equal(w[0].src, a.src);
  const take: TakeShots = { src: a.src!, scene: 'S1', name: 'take 1', seconds: 4, cuts: [], state: 'ready' };
  const by: BySrc = new Map([[take.src, take]]);
  const back = putShot(e.tl, 'S1', 1, take, 'take 1', by, 'back', undefined, undefined, undefined, undefined, { inPlaceOf: ['c'], here: true })!;
  const b = V(back.tl).find((k) => k.src === a.src)!;
  assert.deepEqual([b.in, b.out, b.speed], [0.5, 2, 1.5]);
  assert.match(back.note, /with your earlier edit put back/);
});
ok('insert: d between a and b, what lies between moves later, d\'s old place closed, the film as long as before', () => {
  const tl = cut();
  const e = moveOnto(tl, ['d'], moveAim(tl, ['d'], 47, Z)!)!;
  assert.equal(order(e.tl), 'a@0 d@48 b@96 c@144');
  assert.deepEqual(T(e.tl, 'A1').map((k) => `${k.id}@${startF(k, 24)}`), ['aa@0', 'da@48', 'ba@96', 'ca@144']);
  assert.equal(endF(V(e.tl).at(-1)!, 24), 216);
  assert.deepEqual(T(e.tl, 'C1').map((k) => startF(k, 24)), [156], 'c\'s line moved later with c');
  assert.match(e.note, /^moved “d · shot” between “a · shot” and “b · shot” at 00:00:02:00 on V1; its old place closed$/);
  // earlier: b to the end, after d
  const e2 = moveOnto(tl, ['b'], moveAim(tl, ['b'], 215, Z)!)!;
  assert.equal(order(e2.tl), 'a@0 c@48 d@120 b@168');
});
ok('the join it sits at, and the places that are not one run, change nothing', () => {
  const tl = cut();
  assert.equal(moveOnto(tl, ['c'], { kind: 'stay' }), undefined);
  assert.equal(moveOnto(tl, ['c'], { kind: 'insert', f: 96, left: 'b' }), undefined);
  assert.equal(moveOnto(tl, ['a', 'c'], { kind: 'insert', f: 168, left: 'd' }), undefined);
});
ok('a run of touching clips selected with their sounds goes as one piece; a group that is not one run is left as before', () => {
  const tl = cut();
  const refs = [{ trackId: 'V1', clipId: 'b' }, { trackId: 'V1', clipId: 'c' }, { trackId: 'A1', clipId: 'ba' }];
  assert.deepEqual(groupRun(tl, refs), ['b', 'c']);
  assert.deepEqual(groupRun(tl, [{ trackId: 'V1', clipId: 'c' }, ...refs]), ['c', 'b'], 'the clip in hand named twice (the page hands it and the selection)');
  assert.equal(groupRun(tl, [{ trackId: 'V1', clipId: 'a' }, { trackId: 'V1', clipId: 'c' }]), undefined);
  assert.equal(groupRun(tl, [...refs, { trackId: 'A2', clipId: 'bed' }]), undefined);
  const e = moveOnto(tl, ['b', 'c'], moveAim(tl, ['b', 'c'], mid(tl, 'd'), Z)!)!;
  assert.equal(order(e.tl), 'a@0 b@48 c@96');
  assert.match(e.note, /^moved 2 clips \(“b · shot” to “S3 · take 1 · shot 2”\) in place of “d · shot”/);
});
ok('over no other clip the plain move is the one before (and with ⌥ the old way: over the neighbour onto the track above)', () => {
  const tl = cut();
  const m = moveClip(tl, { trackId: 'V1', clipId: 'd' }, 48, false)!;
  assert.equal(order(m.tl), 'a@0 b@48 c@96 d@216', 'past the film\'s end: a plain move, the gap open');
  const over = moveClip(tl, { trackId: 'V1', clipId: 'c' }, -24, false)!;
  assert.match(over.note, /now over its neighbour on V2 Over 1/);
});
ok('a lock refuses, in words; a locked bed that starts before the place does not', () => {
  const tl = cut();
  tl.tracks[1].locked = true;
  takeRefusal();
  assert.equal(moveOnto(tl, ['d'], { kind: 'insert', f: 48, left: 'a', right: 'b' }), undefined);
  assert.match(takeRefusal() ?? '', /A1 Dialogue is locked and has clips after this place/);
  const t2 = cut();
  t2.tracks[2].locked = true;
  assert.equal(order(moveOnto(t2, ['d'], { kind: 'insert', f: 48, left: 'a', right: 'b' })!.tl), 'a@0 d@48 b@96 c@144');
});

console.log(failed.length ? `\n${failed.length} of ${n + failed.length} move checks FAILED:\n  ${failed.join('\n  ')}` : `\n${n} move checks passed`);
process.exit(failed.length ? 1 : 0);
