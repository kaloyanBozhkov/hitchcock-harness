// npx tsx scripts/drag-take-test.ts
// A shot of a take, or a whole take, dragged from the Takes view onto the timeline
// (src/components/edit/dragTake.ts): the clips it becomes (labels, takeRef, in and out inside the take's file, places),
// its sound with it, where it is refused, and that nothing else in the cut moves. Pure, on a tiny made-up cut.
// One line per check; exits non-zero on the first failure.
import type { Timeline } from '../src/server/types';
import { dropAim, dropTake, joinZone, placeTake, takePieces, type DropAim } from '../src/components/edit/dragTake';
import { labelShot, shotNo, type BySrc, type TakeShots } from '../src/components/edit/shots';
import { layCheck } from '../src/components/edit/layCheck';
import { placedView } from '../src/components/edit/placeView';

let checks = 0;
function check(what: string, ok: boolean, got: unknown): void {
  checks++;
  console.log(`${ok ? 'ok' : 'FAIL'} · ${what} · ${typeof got === 'string' ? got : JSON.stringify(got)}`);
  if (!ok) { process.exitCode = 1; throw new Error(`failed: ${what}`); }
}

const fps = 24;
const take: TakeShots = { src: 'assets/films/f/S6/take1.mp4', scene: 'S6', name: 'take 1', seconds: 6, cuts: [2, 3.5], state: 'ready' };
const tagged: TakeShots = { src: 'assets/films/f/S7/take2.mp4', scene: 'S7', name: 'take 2', seconds: 4, cuts: [1.5], ids: [7, 7], tags: ['7a', '7b'], state: 'ready' };
const uncut: TakeShots = { src: 'assets/films/f/S8/take1.mp4', scene: 'S8', name: 'take 1', seconds: 5.5, state: 'waiting' };
const by = new Map([[take.src, take], [tagged.src, tagged]]);
const tl: Timeline = {
  version: 'v1', fps, width: 1080, height: 1920,
  tracks: [
    { id: 'V2', kind: 'video', name: 'Inserts', clips: [] },
    { id: 'V1', kind: 'video', name: 'Main', clips: [{ id: 'a', src: 'assets/films/f/S1/take1.mp4', in: 0, out: 4, at: 0, label: 'S1 · take 1 · shot 1' }] },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [{ id: 'aa', src: 'assets/films/f/S1/take1.mp4', in: 0, out: 4, at: 0 }] },
    { id: 'A2', kind: 'audio', name: 'Effects', clips: [] },
  ],
  markers: [],
} as unknown as Timeline;
const snap = JSON.stringify(tl);

// the pieces
const one = takePieces({ t: take, n: 2 }, 'FIX S6b · take 1', fps);
check('a shot is one clip of its in and out', !('error' in one) && one.clips.length === 1 && one.clips[0].in === 2 && one.clips[0].out === 3.5 && one.frames === 36, one);
check('labelled as putShot labels it', !('error' in one) && one.clips[0].label === 'S6 · FIX S6b · take 1 · shot 2' && one.clips[0].takeRef?.take === 'FIX S6b · take 1' && one.clips[0].takeRef?.scene === 'S6', !('error' in one) ? one.clips[0].label : one);
const whole = takePieces({ t: take }, 'take 1', fps);
check('a whole take is one clip a shot, back to back', !('error' in whole) && whole.clips.map((c) => `${c.in}-${c.out}@${c.f}`).join(',') === '0-2@0,2-3.5@48,3.5-6@84' && whole.frames === 144, !('error' in whole) ? whole.clips.map((c) => `${c.in}-${c.out}@${c.f}`) : whole);
const b7 = takePieces({ t: tagged, n: 7, tag: '7b' }, 'take 2', fps);
check('a shot with a letter is named by it', !('error' in b7) && b7.clips[0].label === 'S7 · take 2 · shot 7b' && b7.clips[0].in === 1.5, !('error' in b7) ? b7.clips[0].label : b7);
const raw = takePieces({ t: uncut }, 'take 1', fps);
check('a take with no cuts read yet is one clip of its whole file', !('error' in raw) && raw.clips.length === 1 && raw.clips[0].in === 0 && raw.clips[0].out === 5.5 && raw.clips[0].label === 'S8 · take 1' && raw.frames === 132, raw);
check('a take of no known length is refused', 'error' in takePieces({ t: { ...uncut, seconds: undefined } }, 'take 1', fps), 'refused');

// placed on V1 after the film
const r = placeTake(tl, { t: take, n: 2 }, 'FIX S6b · take 1', 'V1', 120);
const e = r.edit!;
const v1 = e.tl.tracks.find((t) => t.id === 'V1')!, a1 = e.tl.tracks.find((t) => t.id === 'A1')!;
const c = v1.clips.find((k) => k.id === e.ref.clipId)!;
check('placed at the line on V1', !!c && Math.round(c.at * fps) === 120 && c.in === 2 && c.out === 3.5, c);
check('its sound is the same clip on A1 (the dialogue)', a1.clips.some((k) => k.id === `${c.id}a` && k.at === c.at && k.in === c.in && k.out === c.out && k.src === c.src), a1.clips.map((k) => k.id));
check('the shot menus read it as the shot', labelShot(c) === '2' && shotNo(c, by) === 2, `${labelShot(c)} / ${shotNo(c, by)}`);
check('the note says what and where', e.note === 'S6 · FIX S6b · take 1 · shot 2 placed at 00:00:05:00 on V1, its sound on A1', e.note);
check('nothing else changed', JSON.stringify({ ...e.tl, tracks: e.tl.tracks.map((t) => ({ ...t, clips: t.clips.filter((k) => !k.id.startsWith('d')) })) }) === snap, 'same');
check('the cut given is left as it was', JSON.stringify(tl) === snap, 'same');

// the whole take
const w = placeTake(tl, { t: take }, 'take 1', 'V1', 96).edit!;
const wv = w.tl.tracks.find((t) => t.id === 'V1')!.clips.filter((k) => k.id.startsWith('d'));
check('a whole take lands one clip a shot, back to back', wv.length === 3 && wv.map((k) => Math.round(k.at * fps)).join(',') === '96,144,180' && wv.map((k) => labelShot(k)).join(',') === '1,2,3', wv.map((k) => [k.at, k.label]));
check('with a sound for each on A1', w.tl.tracks.find((t) => t.id === 'A1')!.clips.filter((k) => k.id.startsWith('d')).length === 3, w.note);
check('its note counts the shots', w.note === 'S6 · take 1 (3 shots) placed at 00:00:04:00 on V1, its sound on A1', w.note);

// on the inserts track: the sound goes on the effects track
const i = placeTake(tl, { t: take, n: 1 }, 'take 1', 'V2', 0).edit!;
check('on V2 its sound goes on the effects track', i.note.endsWith('on V2, its sound on A2') && i.tl.tracks.find((t) => t.id === 'A2')!.clips.length === 1, i.note);

// refused
check('over a picture already there: refused', !!placeTake(tl, { t: take, n: 1 }, 'take 1', 'V1', 50).error, placeTake(tl, { t: take, n: 1 }, 'take 1', 'V1', 50).error ?? '');
check('on a sound track: refused', !!placeTake(tl, { t: take, n: 1 }, 'take 1', 'A2', 200).error, 'refused');
const locked = { ...tl, tracks: tl.tracks.map((t) => (t.id === 'V1' ? { ...t, locked: true } : t)) } as Timeline;
check('on a locked track: refused', !!placeTake(locked, { t: take, n: 1 }, 'take 1', 'V1', 200).error, placeTake(locked, { t: take, n: 1 }, 'take 1', 'V1', 200).error ?? '');
// a sound already on the dialogue track there: beside it
const busyA = { ...tl, tracks: tl.tracks.map((t) => (t.id === 'A1' ? { ...t, clips: [...t.clips, { id: 'm', src: 'x.wav', in: 0, out: 10, at: 5 }] } : t)) } as Timeline;
const bs = placeTake(busyA, { t: take, n: 2 }, 'take 1', 'V1', 120).edit!;
check('a sound already on A1 there: its sound goes beside it', /beside Dialogue/.test(bs.note), bs.note);


// ---- dropped on the main picture track's shots: on a clip's body it replaces it, near a join it goes between
// (the Takes view's drag, dragTake.ts dropAim and dropTake)

// the join zone: 12 px into each clip; a quarter of a narrow clip, never under 4 px; never over a third of it
check('the join zone: 12 px on a wide clip', joinZone(200) === 12 && joinZone(48) === 12, [joinZone(200), joinZone(48)]);
check('a quarter of a narrower clip, at least 4 px, at most a third', joinZone(30) === 7.5 && joinZone(16) === 4 && joinZone(12) === 4 && joinZone(6) === 2, [joinZone(30), joinZone(16), joinZone(12), joinZone(6)]);
check('a short clip keeps a body', [3, 6, 9, 12, 20, 40].every((w) => w - 2 * joinZone(w) >= w / 3 - 1e-9), 'every width');

// a cut of three shots of other takes: a (S1, 0–96 f), b (S2's take 2, trimmed to 0.5–3 s: 60 f, at 96 f), c (S3, 48 f
// at 156 f), each with its sound on A1; take 2 of S2 cut at 3 s; S6's take 1 (shots of 48, 36 and 60 f) is dragged
const t2: TakeShots = { src: 'assets/films/f/S2/take2.mp4', scene: 'S2', name: 'take 2', seconds: 5, cuts: [3], state: 'ready' };
const s3: TakeShots = { src: 'assets/films/f/S3/take1.mp4', scene: 'S3', name: 'take 1', seconds: 4, cuts: [2], state: 'ready' };
const s1: TakeShots = { src: 'assets/films/f/S1/take1.mp4', scene: 'S1', name: 'take 1', seconds: 4, cuts: [], state: 'ready' };
const by2: BySrc = new Map([[take.src, take], [t2.src, t2], [s3.src, s3], [s1.src, s1]]);
const pic = (id: string, src: string, inS: number, outS: number, atF: number, label: string, scene: string, take: string, x: object = {}) => ({ id, src, in: inS, out: outS, at: atF / fps, label, takeRef: { scene, take }, ...x });
const cut: Timeline = {
  version: 'v1', fps, width: 1080, height: 1920,
  tracks: [
    { id: 'V1', kind: 'video', name: 'Main', clips: [
      pic('a', s1.src, 0, 4, 0, 'S1 · take 1 · shot 1', 'S1', 'take 1'),
      pic('b', t2.src, 0.5, 3, 96, 'S2 · take 2 · shot 1', 'S2', 'take 2'),
      pic('c', s3.src, 0, 2, 156, 'S3 · take 1 · shot 1', 'S3', 'take 1'),
    ] },
    { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [
      { id: 'aa', src: s1.src, in: 0, out: 4, at: 0 },
      { id: 'ba', src: t2.src, in: 0.5, out: 3, at: 4 },
      { id: 'ca', src: s3.src, in: 0, out: 2, at: 6.5 },
    ] },
    { id: 'A2', kind: 'audio', name: 'Music', clips: [{ id: 'm', src: 'assets/music/bed.wav', in: 0, out: 20, at: 0 }] },
  ],
  markers: [{ at: 7, text: 'after b' }],
} as unknown as Timeline;
const cutSnap = JSON.stringify(cut);
const V = (x: Timeline) => x.tracks.find((t) => t.id === 'V1')!.clips;
const A = (x: Timeline, id = 'A1') => x.tracks.find((t) => t.id === id)!.clips;
const F = (sec: number) => Math.round(sec * fps);
const z = 2;   // pixels a frame

// the meaning of a point
const aimAt = (px: number): DropAim | undefined => dropAim(cut, 'V1', px / z, z);
check('the middle of a clip: replace it', JSON.stringify(aimAt(96)) === JSON.stringify({ kind: 'replace', clipId: 'a', from: 0, to: 96 }), aimAt(96));
check('near the start of the first clip: before it', JSON.stringify(aimAt(4)) === JSON.stringify({ kind: 'insert', f: 0, right: 'a' }), aimAt(4));
check('12 px either side of the join a|b: between them', JSON.stringify(aimAt(192 - 11)) === JSON.stringify({ kind: 'insert', f: 96, left: 'a', right: 'b' }) && JSON.stringify(aimAt(192 + 11)) === JSON.stringify({ kind: 'insert', f: 96, left: 'a', right: 'b' }), [aimAt(181), aimAt(203)]);
check('13 px from the join: the body again', aimAt(192 + 13)?.kind === 'replace' && aimAt(192 - 13)?.kind === 'replace', [aimAt(205), aimAt(179)]);
check('near the end of the last clip: after it', JSON.stringify(aimAt(204 * 2 - 3)) === JSON.stringify({ kind: 'insert', f: 204, left: 'c' }), aimAt(405));
check('past the film\'s end, and on another track: no meaning (a drop at the line, as before)', aimAt(204 * 2 + 5) === undefined && dropAim(cut, 'A1', 48, z) === undefined && dropAim(cut, 'V2', 48, z) === undefined, 'undefined');

// replaced: S6 take 1 shot 2 (36 f) on b's body (60 f)
const r1 = dropTake(cut, { t: take, n: 2 }, 'take 1', by2, { kind: 'replace', clipId: 'b', from: 96, to: 156 });
const e1 = r1.edit!;
check('replace: one edit, no error', !!e1 && !r1.error, r1.error ?? '');
const n1 = V(e1.tl).find((k) => k.src === take.src)!;
check('b is gone and the shot is in its place, whole', !V(e1.tl).some((k) => k.id === 'b') && !!n1 && F(n1.at) === 96 && n1.in === 2 && n1.out === 3.5 && n1.label === 'S6 · take 1 · shot 2', n1);
check('b\'s sound gone, the shot\'s own sound under it on A1', !A(e1.tl).some((k) => k.id === 'ba') && A(e1.tl).some((k) => k.src === take.src && k.at === n1.at && k.in === 2), A(e1.tl).map((k) => k.id));
check('what follows moved by the difference (36 − 60 = −24 f), the marker too', F(V(e1.tl).find((k) => k.id === 'c')!.at) === 132 && F(A(e1.tl).find((k) => k.id === 'ca')!.at) === 132 && F(e1.tl.markers[0].at) === 168 - 24 && F(V(e1.tl).find((k) => k.id === 'a')!.at) === 0, [V(e1.tl).map((k) => [k.id, F(k.at)]), F(e1.tl.markers[0].at)]);
check('the music bed across the place did not move, and the check says so', A(e1.tl, 'A2')[0].at === 0 && layCheck(cut, e1.tl, by2).some((f) => f.kind === 'sound-step' && f.clip === 'm'), layCheck(cut, e1.tl, by2).map((f) => f.kind));
check('said as "replaced … with …"', e1.note === 'replaced “S2 · take 2 · shot 1” at 00:00:04:00 on V1 with S6 · take 1 · shot 2, 24 f shorter', e1.note);
check('b\'s edit is remembered on the new clip (its trim, its sound)', n1.was?.[0]?.src === t2.src && n1.was[0].pics[0].clip.in === 0.5 && n1.was[0].pics[0].clip.out === 3 && n1.was[0].sounds.length === 1, n1.was?.[0]);
check('the cut given is left as it was', JSON.stringify(cut) === cutSnap, 'same');

// take 2 of S2 dragged back onto the new clip: it comes back as the user had cut it (0.5–3 s), not whole (0–3 s)
const r2 = dropTake(e1.tl, { t: t2, n: 1 }, 'take 2', by2, { kind: 'replace', clipId: n1.id, from: 96, to: 132 });
const e2 = r2.edit!;
const back = V(e2?.tl ?? cut).find((k) => k.src === t2.src);
check('a take that played there before comes back with its earlier edit', !!back && back.in === 0.5 && back.out === 3 && F(back.at) === 96 && /^replaced “S6 · take 1 · shot 2” at 00:00:04:00 on V1 with S2 · take 2 · shot 1, 24 f longer, with your earlier edit put back/.test(e2?.note ?? ''), [back, e2?.note ?? r2.error]);
check('and the film is as it was (c and its sound back at 156 f)', F(V(e2.tl).find((k) => k.id === 'c')!.at) === 156 && F(A(e2.tl).find((k) => k.id === 'ca')!.at) === 156 && A(e2.tl).some((k) => k.src === t2.src && k.in === 0.5 && F(k.at) === 96), V(e2.tl).map((k) => [k.id, F(k.at)]));
check('the S6 shot\'s edit is remembered in turn', back?.was?.[0]?.src === take.src, back?.was?.map((w) => w.src));

// a clip whose sound is linked on another track (dragged over its neighbour): that sound goes with it
const linked = JSON.parse(cutSnap) as Timeline;
V(linked).find((k) => k.id === 'b')!.link = 'Lb';
linked.tracks.find((t) => t.id === 'A1')!.clips = A(linked).filter((k) => k.id !== 'ba');
linked.tracks.push({ id: 'A3', kind: 'audio', name: 'Dialogue 2', clips: [{ id: 'ba2', src: t2.src, in: 0.5, out: 3, at: 4, link: 'Lb' }] } as never);
const e3 = dropTake(linked, { t: take, n: 2 }, 'take 1', by2, { kind: 'replace', clipId: 'b', from: 96, to: 156 }).edit!;
check('its linked sound on Dialogue 2 goes with it', !A(e3.tl, 'A3').length && !layCheck(linked, e3.tl, by2).some((f) => f.kind === 'sound-left'), A(e3.tl, 'A3'));

// a split clip: one piece replaced, the other stays
const split = JSON.parse(cutSnap) as Timeline;
const va = V(split);
va.splice(0, 1, pic('a', s1.src, 0, 2, 0, 'S1 · take 1 · shot 1', 'S1', 'take 1') as never, pic('a~2', s1.src, 2, 4, 48, 'S1 · take 1 · shot 1', 'S1', 'take 1') as never);
split.tracks.find((t) => t.id === 'A1')!.clips.splice(0, 1, { id: 'aa', src: s1.src, in: 0, out: 2, at: 0 } as never, { id: 'aa~2', src: s1.src, in: 2, out: 4, at: 2 } as never);
check('the split pieces are bodies of their own, the split a join', dropAim(split, 'V1', 24, z)?.kind === 'replace' && JSON.stringify(dropAim(split, 'V1', 48 - 2, z)) === JSON.stringify({ kind: 'insert', f: 48, left: 'a', right: 'a~2' }), dropAim(split, 'V1', 46, z));
const e4 = dropTake(split, { t: take, n: 1 }, 'take 1', by2, { kind: 'replace', clipId: 'a~2', from: 48, to: 96 }).edit!;
check('the second piece replaced, the first stays, its sound with it', V(e4.tl).some((k) => k.id === 'a' && k.out === 2) && !V(e4.tl).some((k) => k.id === 'a~2') && A(e4.tl).some((k) => k.id === 'aa') && !A(e4.tl).some((k) => k.id === 'aa~2') && F(V(e4.tl).find((k) => k.src === take.src)!.at) === 48, V(e4.tl).map((k) => [k.id, F(k.at)]));

// a speed-changed clip replaced: its 200% is remembered and comes back
const fast = JSON.parse(cutSnap) as Timeline;
Object.assign(V(fast).find((k) => k.id === 'b')!, { speed: 2 });
Object.assign(A(fast).find((k) => k.id === 'ba')!, { speed: 2 });
const e5 = dropTake(fast, { t: take, n: 2 }, 'take 1', by2, { kind: 'replace', clipId: 'b', from: 96, to: 126 }).edit!;
check('a 200% clip (30 f) replaced by a 36 f shot: 6 f longer, its sound gone', /, 6 f longer$/.test(e5.note) && !A(e5.tl).some((k) => k.id === 'ba') && F(V(e5.tl).find((k) => k.id === 'c')!.at) === 126 + 6 + 30, [e5.note, V(e5.tl).map((k) => [k.id, F(k.at)])]);
const n5 = V(e5.tl).find((k) => k.src === take.src)!;
const e6 = dropTake(e5.tl, { t: t2, n: 1 }, 'take 2', by2, { kind: 'replace', clipId: n5.id, from: 96, to: 132 }).edit!;
const b6 = V(e6.tl).find((k) => k.src === t2.src)!;
check('take 2 back: at 200% again, as it was', b6.speed === 2 && b6.in === 0.5 && /200%/.test(e6.note) && A(e6.tl).some((k) => k.src === t2.src && k.speed === 2), [b6, e6.note]);

// a shot that plays elsewhere already: laid all the same, the words say it plays twice
const dup = JSON.parse(cutSnap) as Timeline;
V(dup).push(pic('d', take.src, 2, 3.5, 204, 'S6 · take 1 · shot 2', 'S6', 'take 1') as never);
const r7 = dropTake(dup, { t: take, n: 2 }, 'take 1', by2, { kind: 'replace', clipId: 'b', from: 96, to: 156 });
check('a shot already in the film: laid, not refused, "it plays twice now"', !!r7.edit && r7.edit.twice === true && /; it plays twice now \(also at 00:00:07:12\)$/.test(r7.edit.note), r7.edit?.note ?? r7.error);

// the same shot dropped on itself: nothing to do, said
const r8 = dropTake(e1.tl, { t: take, n: 2 }, 'take 1', by2, { kind: 'replace', clipId: n1.id, from: 96, to: 132 });
check('a shot dropped on the very clip it is: nothing changes, said', !r8.edit && /already plays there/.test(r8.error ?? ''), r8.error);

// a whole take on a body: its first shot in the clip's place, the rest after it
const e9 = dropTake(cut, { t: take }, 'take 1', by2, { kind: 'replace', clipId: 'b', from: 96, to: 156 }).edit!;
const w9 = V(e9.tl).filter((k) => k.src === take.src);
check('a whole take on b: its 3 shots from b\'s place, back to back, what follows later by 144 − 60', w9.length === 3 && w9.map((k) => F(k.at)).join(',') === '96,144,180' && F(V(e9.tl).find((k) => k.id === 'c')!.at) === 156 + 84 && e9.note === 'replaced “S2 · take 2 · shot 1” at 00:00:04:00 on V1 with S6 · take 1 (3 shots), 84 f longer', [w9.map((k) => F(k.at)), e9.note]);
check('with a sound for each', w9.every((k) => e9.tl.tracks.some((t) => t.kind === 'audio' && t.clips.some((x) => x.src === k.src && x.at === k.at && x.in === k.in))), 'each');

// put between a and b at the join
const e10 = dropTake(cut, { t: take, n: 2 }, 'take 1', by2, { kind: 'insert', f: 96, left: 'a', right: 'b' }).edit!;
const n10 = V(e10.tl).find((k) => k.src === take.src)!;
check('insert: the shot at the join, b and c later by 36 f, a where it was', F(n10.at) === 96 && F(V(e10.tl).find((k) => k.id === 'b')!.at) === 132 && F(V(e10.tl).find((k) => k.id === 'c')!.at) === 192 && V(e10.tl).find((k) => k.id === 'a')!.at === 0, V(e10.tl).map((k) => [k.id, F(k.at)]));
check('b\'s and c\'s sounds moved with them, the shot\'s sound on A1 linked to it, the marker later', F(A(e10.tl).find((k) => k.id === 'ba')!.at) === 132 && A(e10.tl).some((k) => k.src === take.src && k.link === n10.link && k.at === n10.at) && F(e10.tl.markers[0].at) === 168 + 36, A(e10.tl).map((k) => [k.id, F(k.at)]));
check('said as "put … between … and …"', e10.note === 'put S6 · take 1 · shot 2 between “S1 · take 1 · shot 1” and “S2 · take 2 · shot 1” at 00:00:04:00 on V1, its sound on A1; what follows moved 36 f later', e10.note);
check('nothing removed', V(e10.tl).length === 4 && A(e10.tl).length === 4, [V(e10.tl).length, A(e10.tl).length]);
check('the check finds the music bed out of step', layCheck(cut, e10.tl, by2).some((f) => f.kind === 'sound-step' && f.clip === 'm'), layCheck(cut, e10.tl, by2).map((f) => f.kind));

// before the first clip, after the last
const e11 = dropTake(cut, { t: take, n: 1 }, 'take 1', by2, { kind: 'insert', f: 0, right: 'a' }).edit!;
check('before the first clip: at 0, everything 48 f later', F(V(e11.tl).find((k) => k.src === take.src)!.at) === 0 && V(e11.tl).filter((k) => k.src !== take.src).map((k) => F(k.at)).join(',') === '48,144,204' && /^put S6 · take 1 · shot 1 before “S1 · take 1 · shot 1” at 00:00:00:00/.test(e11.note), [V(e11.tl).map((k) => [k.id, F(k.at)]), e11.note]);
const e12 = dropTake(cut, { t: take, n: 1 }, 'take 1', by2, { kind: 'insert', f: 204, left: 'c' }).edit!;
check('after the last clip: at its end, nothing else moves', F(V(e12.tl).find((k) => k.src === take.src)!.at) === 204 && V(e12.tl).filter((k) => k.src !== take.src).map((k) => F(k.at)).join(',') === '0,96,156' && e12.note === 'put S6 · take 1 · shot 1 after “S3 · take 1 · shot 1” at 00:00:08:12 on V1, its sound on A1', [V(e12.tl).map((k) => [k.id, F(k.at)]), e12.note]);

// a whole take between two clips
const e13 = dropTake(cut, { t: take }, 'take 1', by2, { kind: 'insert', f: 96, left: 'a', right: 'b' }).edit!;
check('a whole take between a and b: 3 clips, b later by 144 f', V(e13.tl).filter((k) => k.src === take.src).length === 3 && F(V(e13.tl).find((k) => k.id === 'b')!.at) === 240 && /\(3 shots\) between/.test(e13.note), e13.note);

// refused on a lock, said
const lockedA = JSON.parse(cutSnap) as Timeline;
lockedA.tracks.find((t) => t.id === 'A2')!.locked = true;
lockedA.tracks.find((t) => t.id === 'A2')!.clips = [{ id: 'm', src: 'assets/music/bed.wav', in: 0, out: 2, at: 8 } as never];
check('insert with a locked track that has clips after the place: refused, why', /A2 Music is locked/.test(dropTake(lockedA, { t: take, n: 1 }, 'take 1', by2, { kind: 'insert', f: 96, left: 'a', right: 'b' }).error ?? ''), dropTake(lockedA, { t: take, n: 1 }, 'take 1', by2, { kind: 'insert', f: 96, left: 'a', right: 'b' }).error);
const lockedV = JSON.parse(cutSnap) as Timeline;
lockedV.tracks.find((t) => t.id === 'V1')!.locked = true;
check('replace on a locked picture track: refused, why', /V1 Main is locked/.test(dropTake(lockedV, { t: take, n: 1 }, 'take 1', by2, { kind: 'replace', clipId: 'b', from: 96, to: 156 }).error ?? ''), dropTake(lockedV, { t: take, n: 1 }, 'take 1', by2, { kind: 'replace', clipId: 'b', from: 96, to: 156 }).error);
check('a take whose shots are not read yet: refused on a body, laid at a join', /not read yet/.test(dropTake(cut, { t: uncut }, 'take 1', by2, { kind: 'replace', clipId: 'b', from: 96, to: 156 }).error ?? '') && !!dropTake(cut, { t: uncut }, 'take 1', by2, { kind: 'insert', f: 96, left: 'a', right: 'b' }).edit, 'ok');

// a part of a continuous piece the placing engine filed under another scene's shot (placeView.ts) is dragged as
// a trim of its take between its moment mark and the piece's end
{
  const z = placedView([{ src: 'assets/films/f/generations/S2/takes/take4/S2-take4-480p.mp4', scene: 'S2', name: 'take 4', seconds: 10, cuts: [4], state: 'ready', place: { by: 'place engine', pieces: [
    { k: 1, from: 0, to: 4, places: ['S2:1'], kind: 'one', confidence: 0.9, why: '', marks: [], flags: [] },
    { k: 2, from: 4, to: 10, places: ['S7:1', 'S7:2'], kind: 'span', confidence: 0.9, why: '', marks: [{ t: 7, place: 'S7:2' }], flags: [] },
  ] } }]).takes[0];
  const p1 = takePieces({ t: z, n: 1, tag: 'S7:1' }, 'take 4', fps);
  check('a cross-scene part drags as its own trim (4–7 s)', !('error' in p1) && p1.clips[0].in === 4 && p1.clips[0].out === 7 && p1.frames === 72, p1);
  const p2 = takePieces({ t: z, n: 2, tag: 'S7:2' }, 'take 4', fps);
  check('the part after the moment mark drags from the mark to the piece\'s end (7–10 s)', !('error' in p2) && p2.clips[0].in === 7 && p2.clips[0].out === 10, p2);
  const wz = takePieces({ t: z }, 'take 4', fps);
  check('the whole take lays one clip a part, back to back', !('error' in wz) && wz.clips.map((c) => `${c.in}-${c.out}`).join(',') === '0-4,4-7,7-10', !('error' in wz) ? wz.clips.map((c) => `${c.in}-${c.out}`) : wz);
}

console.log(`${checks} checks passed`);
