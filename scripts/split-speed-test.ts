// npx tsx scripts/split-speed-test.ts
// Two pieces split off one take and sped up each began before the piece before them ended in a real film's v52, so 1.5 source frames played twice in the render. The cut's history showed the
// step: "moved the join … −11 f" (a roll, model.ts rollEdit) between a piece at 100% and the next piece of the same
// file at 115%. The roll moved the left piece's out by d × its speed and the right piece's in by d × the other speed,
// so the two source points parted. This script replays the real numbers and checks that a split, a speed change and a
// roll, in any order, on V1 and its A1 twin, keep the two pieces of one take meeting exactly in the file.
import assert from 'node:assert/strict';
import type { Timeline, TimelineClip, TimelineTrack } from '../src/server/types';
import { clampRoll, endF, findClip, lenF, retimeClips, rollEdit, splitClip, startF } from '../src/components/edit/model';
import { sourceOverlaps } from '../src/server/edit/timeline';

const F = 'assets/films/x/generations/S1/takes/take1/';
const clip = (id: string, src: string, at: number, inn: number, out: number, extra: Partial<TimelineClip> = {}): TimelineClip => ({ id, src: `${F}${src}`, in: inn, out, at, ...extra });
const track = (id: string, kind: TimelineTrack['kind'], name: string, clips: TimelineClip[]): TimelineTrack => ({ id, kind, name, clips });
const R = (trackId: string, clipId: string) => ({ trackId, clipId });
const c = (tl: Timeline, t: string, id: string) => findClip(tl, R(t, id))!.clip;
const secs = () => ({ seconds: 4 } as never);   // the take is 4 s long; no shot list
const FPS = 24;
const Y = 'FIX-S1-yesface-take1-480p.mp4';

/** The "Yes?" shot as the cut held it at step 277 (harness/cut-history.json), V1 and A1, the real numbers: the third
 *  piece just sped to 115%, the one before it at 100%, all four pieces meeting exactly in the file. */
const step277 = (): Timeline => ({
  version: 'v51', fps: FPS, width: 1920, height: 1080, at: '2026-12-09T17:29:30Z', markers: [{ at: 21, text: 'after' }],
  tracks: [
    track('V1', 'video', 'Picture', [
      clip('s1yes.mxgejkhb4', Y, 18.333333, 0.541667, 1.208334, { speed: 1.25 }),
      clip('s1yes.mxgejlk06', Y, 18.875, 1.208334, 2.375),
      clip('s1yes.mxgekike8', Y, 20.041667, 2.375, 2.708333, { speed: 1.15 }),
      clip('s1yes.mxgeklz9a', Y, 20.333333, 2.708333, 4),
      clip('next', 'S2-take1.mp4', 21.625, 0, 2),
    ]),
    track('A1', 'audio', 'Dialogue', [
      clip('s1yesa.mxgejkhb5', Y, 18.333333, 0.541667, 1.208334, { speed: 1.25 }),
      clip('s1yesa.mxgejlk07', Y, 18.875, 1.208334, 2.375),
      clip('s1yesa.mxgekike9', Y, 20.041667, 2.375, 2.708333, { speed: 1.15 }),
      clip('s1yesa.mxgeklz9b', Y, 20.333333, 2.708333, 4),
      clip('nexta', 'S2-take1.mp4', 21.625, 0, 2),
    ]),
    track('A2', 'audio', 'Music', [clip('m', 'music.wav', 21.625, 0, 2)]),
  ],
} as Timeline);

/** Every pair of touching pieces of one file on a track, and how far the second's in lies from the first's out, in
 *  source frames (0 = they meet; negative = frames played twice). */
const joins = (tl: Timeline, t: string) => {
  const cs = [...findClip(tl, R(t, tl.tracks.find((x) => x.id === t)!.clips[0].id))!.track.clips].sort((a, b) => a.at - b.at);
  const out: { a: string; b: string; gap: number }[] = [];
  for (let i = 1; i < cs.length; i++) if (cs[i].src === cs[i - 1].src && endF(cs[i - 1], FPS) === startF(cs[i], FPS)) out.push({ a: cs[i - 1].id, b: cs[i].id, gap: Math.round((cs[i].in - cs[i - 1].out) * FPS * 1000) / 1000 });
  return out;
};
const meets = (tl: Timeline, what: string) => {
  for (const t of ['V1', 'A1']) for (const j of joins(tl, t)) assert.ok(Math.abs(j.gap) < 1e-3, `${what}: ${t} ${j.a} → ${j.b} ${j.gap} source frames apart`);
};

let n = 0;
const ok = (what: string, f: () => void) => { f(); n++; console.log(`ok · ${what}`); };

ok('the real roll, step 278 (−11 f between 100% and 115%): the right piece starts where the left one stops', () => {
  const tl = step277();
  meets(tl, 'before');
  const e = rollEdit(tl, R('V1', 's1yes.mxgejlk06'), R('V1', 's1yes.mxgekike8'), -11, secs)!;
  assert.ok(e, 'the roll is made');
  for (const [t, a, b] of [['V1', 's1yes.mxgejlk06', 's1yes.mxgekike8'], ['A1', 's1yesa.mxgejlk07', 's1yesa.mxgekike9']]) {
    // before the fix: out 1.916667, in 1.847917 (1.65 source frames twice)
    assert.equal(c(e.tl, t, a).out, 1.916667, `${t} left out moved 11 frames at 100%`);
    assert.equal(c(e.tl, t, b).in, c(e.tl, t, a).out, `${t} right in = left out`);
    assert.equal(c(e.tl, t, b).out, 2.708333, `${t} right out kept`);
    assert.equal(startF(c(e.tl, t, b), FPS), startF(c(tl, t, b), FPS) - 11, `${t} the join moved 11 frames`);
  }
  meets(e.tl, 'after the roll');
  // the 115% piece now holds the frames the 100% one gave up, faster: it is 11 × 0.15/1.15 = 1.43 f shorter than the
  // 11 frames, so what follows moved 1 frame back on every track, the markers too, and nothing overlaps
  const end = endF(c(e.tl, 'V1', 's1yes.mxgekike8'), FPS);
  assert.equal(startF(c(e.tl, 'V1', 's1yes.mxgeklz9a'), FPS), end, 'the piece after follows on');
  assert.equal(startF(c(e.tl, 'V1', 'next'), FPS), startF(c(tl, 'V1', 'next'), FPS) - 1);
  assert.equal(startF(c(e.tl, 'A1', 'nexta'), FPS), startF(c(tl, 'A1', 'nexta'), FPS) - 1);
  assert.equal(startF(c(e.tl, 'A2', 'm'), FPS), startF(c(tl, 'A2', 'm'), FPS) - 1, 'music follows');
  assert.equal(e.tl.markers[0].at, Math.round((21 - 1 / FPS) * 1e6) / 1e6);
  assert.match(e.note, /moved the join .* −11 f/);
});

ok('the real S7 roll, step 283 (−3 f between 100% and 150%), then the speed set to 123% and 130%', () => {
  const S = 'FIX-S7-long-take1-480p.mp4';
  const tl: Timeline = { ...step277(), tracks: [
    track('V1', 'video', 'Picture', [clip('s7l~2', S, 50.083333, 4.541667, 6.416667), clip('s7l~2.mxfncqx15', S, 51.958333, 6.416667, 6.666667, { speed: 1.5 }), clip('s7l~2.mxfncypg7', S, 52.125, 6.666667, 8.416667)]),
    track('A1', 'audio', 'Dialogue', [clip('a7', S, 50.083333, 4.541667, 6.416667), clip('a7b', S, 51.958333, 6.416667, 6.666667, { speed: 1.5 }), clip('a7c', S, 52.125, 6.666667, 8.416667)]),
  ] } as Timeline;
  const long = () => ({ seconds: 10 } as never);
  meets(tl, 'before');
  let e = rollEdit(tl, R('V1', 's7l~2'), R('V1', 's7l~2.mxfncqx15'), -3, long)!;
  // before the fix: in 6.229167 against out 6.291667 (1.5 source frames twice)
  assert.equal(c(e.tl, 'V1', 's7l~2').out, 6.291667);
  assert.equal(c(e.tl, 'V1', 's7l~2.mxfncqx15').in, 6.291667);
  meets(e.tl, 'after the roll');
  e = retimeClips(e.tl, [R('V1', 's7l~2.mxfncqx15')], 1.23)!;
  e = retimeClips(e.tl, [R('V1', 's7l~2.mxfncqx15')], 1.3)!;
  meets(e.tl, 'after the speed changes');
  assert.equal(c(e.tl, 'A1', 'a7b').speed, 1.3, 'the twin took the speed');
});

ok('split then speed, speed then split, on V1 and A1: the two pieces meet exactly, the speed keeps the in-point', () => {
  const one = (): Timeline => ({ ...step277(), tracks: [
    track('V1', 'video', 'Picture', [clip('p', Y, 18.875, 1.208334, 2.708333)]),
    track('A1', 'audio', 'Dialogue', [clip('pa', Y, 18.875, 1.208334, 2.708333)]),
  ] } as Timeline);
  // split then speed on the second piece
  let e = splitClip(one(), R('V1', 'p'), 481)!;
  meets(e.tl, 'after the split');
  const second = e.tl.tracks[0].clips.find((x) => x.id !== 'p')!;
  const inBefore = second.in;
  e = retimeClips(e.tl, [R('V1', second.id)], 1.1)!;
  assert.equal(c(e.tl, 'V1', second.id).in, inBefore, 'the speed never moves the in-point');
  meets(e.tl, 'split then speed');
  // speed then split
  e = retimeClips(one(), [R('V1', 'p')], 1.15)!;
  e = splitClip(e.tl, R('V1', 'p'), 470)!;
  meets(e.tl, 'speed then split');
  // a speed on the piece before a split neighbour
  e = retimeClips(e.tl, [R('V1', 'p')], 1.3)!;
  meets(e.tl, 'speed on the neighbour');
});

ok('rolls both ways between pieces of one take at different speeds, every pair of speeds: always meeting', () => {
  let later = 0, earlier = 0;
  for (const [sl, sr] of [[1, 1.15], [1.15, 1], [1.25, 1.1], [0.8, 1.3], [1.3, 0.8], [1.1, 1.1]]) {
    for (const d of [-11, -3, -1, 1, 3, 7]) {
      const tl = step277();
      const L = c(tl, 'V1', 's1yes.mxgejlk06'), La = c(tl, 'A1', 's1yesa.mxgejlk07');
      const Rr = c(tl, 'V1', 's1yes.mxgekike8'), Ra = c(tl, 'A1', 's1yesa.mxgekike9');
      for (const x of [L, La]) x.speed = sl === 1 ? undefined : sl;
      for (const x of [Rr, Ra]) x.speed = sr === 1 ? undefined : sr;
      // the pieces after placed where those speeds end them (the cut as retimeClips leaves it)
      Rr.at = Ra.at = Math.round((L.at + (L.out - L.in) / sl) * FPS) / FPS;
      const after = Math.round(((Rr.at + (Rr.out - Rr.in) / sr) * FPS)) / FPS;
      for (const id of ['s1yes.mxgeklz9a', 's1yesa.mxgeklz9b']) c(tl, id.startsWith('s1yesa') ? 'A1' : 'V1', id).at = after;
      for (const [t, id] of [['V1', 'next'], ['A1', 'nexta'], ['A2', 'm']]) c(tl, t, id).at = after + (4 - 2.708333);
      const lim = clampRoll(tl, R('V1', L.id), R('V1', Rr.id), d, secs).d;
      const e = rollEdit(tl, R('V1', L.id), R('V1', Rr.id), d, secs);
      if (!lim) { assert.equal(e, undefined); continue; }
      assert.ok(e, `${sl}/${sr} ${d}`);
      meets(e!.tl, `${sl}/${sr} roll ${d}`);
      if (d > 0) later++; else earlier++;
      assert.ok(lenF(c(e!.tl, 'V1', Rr.id), FPS) >= 1);
      // nothing overlaps on V1 or A1
      for (const t of ['V1', 'A1']) {
        const cs = [...e!.tl.tracks.find((x) => x.id === t)!.clips].sort((a, b) => a.at - b.at);
        for (let i = 1; i < cs.length; i++) assert.ok(startF(cs[i], FPS) >= endF(cs[i - 1], FPS), `${sl}/${sr} ${d}: ${t} ${cs[i - 1].id} runs into ${cs[i].id}`);
      }
    }
  }
  assert.ok(later >= 15 && earlier >= 15, `rolls made: ${later} later, ${earlier} earlier`);
});

ok('a roll between two different takes still moves each by its own speed (nothing to keep meeting)', () => {
  const tl = step277();
  c(tl, 'V1', 's1yes.mxgekike8').src = c(tl, 'A1', 's1yesa.mxgekike9').src = `${F}other.mp4`;
  const e = rollEdit(tl, R('V1', 's1yes.mxgejlk06'), R('V1', 's1yes.mxgekike8'), -2, secs)!;
  assert.equal(c(e.tl, 'V1', 's1yes.mxgekike8').in, Math.round((2.375 - (2 * 1.15) / FPS) * 1e6) / 1e6);
  assert.equal(startF(c(e.tl, 'V1', 's1yes.mxgeklz9a'), FPS), startF(c(tl, 'V1', 's1yes.mxgeklz9a'), FPS), 'what follows stays');
});

ok('the save finds a piece that starts before the piece of the same file before it ends (v52\'s two)', () => {
  const tl = step277();
  c(tl, 'V1', 's1yes.mxgejlk06').out = c(tl, 'A1', 's1yesa.mxgejlk07').out = 1.916667;
  c(tl, 'V1', 's1yes.mxgekike8').in = c(tl, 'A1', 's1yesa.mxgekike9').in = 1.847917;
  c(tl, 'V1', 's1yes.mxgekike8').at = c(tl, 'A1', 's1yesa.mxgekike9').at = 19.583333;
  const w = sourceOverlaps(tl);
  assert.equal(w.length, 2, JSON.stringify(w));
  assert.equal(w[0].track, 'V1');
  assert.equal(w[0].clip, 's1yes.mxgekike8');
  assert.equal(w[0].frames, 1.65);
  assert.match(w[0].words, /1\.65 frames .* twice/);
  assert.deepEqual(sourceOverlaps(step277()), [], 'pieces that meet: nothing');
});

console.log(`${n} passed`);
