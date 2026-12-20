// npx tsx scripts/newer-take-test.ts
// A newer take of a scene waiting outside the film (components/edit/newerTake.ts): which clips of a hand-made
// cut say so, and with what: the long-take redo (whole take), the redo whose shots line up (its shot), a take partly
// in the film, a take turned down or used, kept for later, pick-ups and one-shot fixes, tests, variations, copies,
// processed copies, another series of the scene, and the words.
import assert from 'node:assert/strict';
import type { Timeline, TimelineClip } from '../src/server/types';
import { dayOf, later, linesUp, newerTakes, newerTryTitle, newerWords, sceneTake, takeNumber } from '../src/components/edit/newerTake';
import { shotTimeline, type BySrc, type TakeShots } from '../src/components/edit/shots';

let n = 0;
const check = (name: string, fn: () => void) => { fn(); n++; console.log(`PASS ${name}`); };

const F = 'assets/films/f/generations';
const src = (gen: string, k: number) => `${F}/${gen}/takes/take${k}/${gen}-take${k}-480p.mp4`;
const DAY = (d: number) => new Date(2026, 11, d, 18, 0).getTime();
const take = (scene: string, gen: string, k: number, cuts: number[], seconds: number, o: Partial<TakeShots> = {}): TakeShots =>
  ({ src: src(gen, k), scene, name: gen === scene ? `take ${k}` : `${gen} · take ${k}`, cuts, seconds, state: 'ready', made: DAY(k + 5), ...o });

// S3 take 1: five shots; take 2 a long take, six shots of other lengths (a real film's shape)
const s3t1 = take('S3', 'S3', 1, [5.17, 9.79, 15.33, 16.96], 20.04);
const s3t2 = take('S3', 'S3', 2, [4.17, 9.21, 11.25, 16.46, 20.25], 25.04);
// S4 take 1 and a take 2 whose shots line up with it (each a little longer)
const s4t1 = take('S4', 'S4', 1, [2, 5], 8);
const s4t2 = take('S4', 'S4', 2, [2.2, 5.4], 8.6);
// S5: take 1 in the film, take 2 partly in the film, take 3 waiting
const s5t1 = take('S5', 'S5', 1, [3, 6], 9);
const s5t2 = take('S5', 'S5', 2, [3, 6], 9);
// S6: take 1 in the film; take 2 rejected on the New takes page; a pick-up (FIX) landed after; a test's take; a variation
const s6t1 = take('S6', 'S6', 1, [4], 8);
const s6t2 = take('S6', 'S6', 2, [4], 8);
const s6fix = take('S6', 'FIX-door-S6', 1, [], 3, { made: DAY(20) });
const s6test = take('S6', 'S6', 7, [4], 8, { group: 'prompt-length', src: `assets/films/f/tests/prompt-length/S6/takes/take7/x.mp4` });
const s6var = take('S6', 'S6', 1, [4], 8, { src: `${F}/S6/takes/take1-variation1/v.mp4`, variation: { from: src('S6', 1), note: 'warmer', startedAt: '2026-12-09T10:00:00Z' }, made: DAY(21) });
// S7: the clip is a pick-up's shot; the scene has a take 2 not in the film
const s7t1 = take('S7', 'S7', 1, [4], 8);
const s7fix = take('S7', 'FIX-cup-S7', 1, [], 3);
const s7t2 = take('S7', 'S7', 2, [4], 8);
// S8: take 1 played as a processed copy (madeFrom); take 2 kept for later
const s8t1 = take('S8', 'S8', 1, [], 6);
const s8t2 = take('S8', 'S8', 2, [], 6);
// S9: take 1 in the film; a take of another generation of the scene ("S9-long"), landed later
const s9t1 = take('S9', 'S9', 1, [3], 6);
const s9long = take('S9', 'S9-long', 1, [], 12, { made: DAY(30) });
// S10: take 1 in the film; take 2 is in the film as a copy kept by hand (its copyOf)
const s10t1 = take('S10', 'S10', 1, [3], 6);
const s10t2 = take('S10', 'S10', 2, [3], 6);
const s10copy = take('S10', 'S10', 2, [3], 6, { src: `${F}/S10/takes/take2-copy/c.mp4`, variation: { from: src('S10', 1), note: 'copy', startedAt: '2026-12-09T10:00:00Z', copyOf: src('S10', 2) } });
// S11: take 1 in the film, takes 2 and 3 waiting
const s11t1 = take('S11', 'S11', 1, [3], 6);
const s11t2 = take('S11', 'S11', 2, [2], 7);
const s11t3 = take('S11', 'S11', 3, [5], 9);

const takes = [s3t1, s3t2, s4t1, s4t2, s5t1, s5t2, take('S5', 'S5', 3, [3, 6], 9), s6t1, s6t2, s6fix, s6test, s6var, s7t1, s7fix, s7t2, s8t1, s8t2, s9t1, s9long, s10t1, s10t2, s10copy, s11t1, s11t2, s11t3];
const by: BySrc = new Map(takes.map((t) => [t.src, t]));
const COPY = `${F}/S8/takes/take1/S8-take1-cropped.mp4`;
by.set(COPY, { ...s8t1, src: COPY });

let at = 0;
const clip = (id: string, t: TakeShots, a: number, b: number, o: Partial<TimelineClip> = {}): TimelineClip => {
  const c: TimelineClip = { id, src: t.src, in: a, out: b, at, takeRef: { scene: t.scene, take: t.name }, ...o };
  at += b - a;
  return c;
};
const v: TimelineClip[] = [
  clip('s3a', s3t1, 0, 9.79), clip('s3b', s3t1, 9.79, 20.04),         // one clip over two shots, one over three: split below
  clip('s4', s4t1, 0, 8),
  clip('s5a', s5t1, 0, 3), clip('s5b', s5t2, 3, 6), clip('s5c', s5t1, 6, 9),
  clip('s6', s6t1, 0, 8),
  clip('s7a', s7t1, 0, 4), clip('s7fix', s7fix, 0, 3),
  clip('s8', s8t1, 0, 6, { src: COPY, madeFrom: s8t1.src }),
  clip('s9', s9t1, 0, 6),
  clip('s10a', s10t1, 0, 3), clip('s10b', s10copy, 3, 6),
  clip('s11', s11t1, 0, 6),
  clip('s11m', s11t1, 0, 3, { muted: true }),
];
const raw: Timeline = { version: 'v1', at: '2026-12-10T00:00:00Z', fps: 24, width: 1080, height: 1920, markers: [], tracks: [
  { id: 'V1', name: 'Picture', kind: 'video', clips: v },
  { id: 'A1', name: 'Dialogue', kind: 'audio', clips: v.map((c) => ({ ...c, id: `${c.id}a` })) },
] } as Timeline;
const tl = shotTimeline(raw, by);
const alias = new Map([[s10copy.src, s10t2.src]]);
const decided = { [s6t2.src]: { d: 'rejected' as const, at: 1 }, [s8t2.src]: { d: 'later' as const, at: 1 } };
const got = newerTakes(tl, by, takes, { decided, alias });
const ids = (scene: string) => [...got.values()].filter((x) => x.scene === scene).map((x) => x.clipId).sort();

check('takeNumber reads the take folder, or a loose file\'s name', () => {
  assert.deepEqual(takeNumber(src('S3', 2)), { series: 'S3|', n: 2 });
  assert.deepEqual(takeNumber('assets/films/f/blocks/S5/takes/S5-grey-take3-480p.mp4'), { series: 'S5|s5-grey', n: 3 });
  assert.equal(takeNumber('assets/films/f/blocks/S3/takes/S3-sample-takeA-480p.mp4'), undefined);
});
check('sceneTake: a scene\'s own take, not a pick-up, a test, a variation or a new beat', () => {
  assert.ok(sceneTake(s3t2, 'S3'));
  assert.ok(!sceneTake(s3t2, 'S4'));
  assert.ok(!sceneTake(s6fix, 'S6') && !sceneTake(s6test, 'S6') && !sceneTake(s6var, 'S6') && !sceneTake({ ...s6t2, newBeat: true }, 'S6'));
});
check('later: the number in one series, else the day it landed; never when neither says', () => {
  assert.ok(later(s3t2, s3t1) && !later(s3t1, s3t2));
  assert.ok(later(s9long, s9t1));
  assert.ok(!later({ ...s9long, made: undefined }, s9t1));
});
check('linesUp: one to one only when as many shots of like length', () => {
  assert.ok(linesUp(s4t1, s4t2));
  assert.ok(!linesUp(s3t1, s3t2), 'S3 take 2 is a long take of six shots against five');
  // a real film's S10: six shots each, of very different lengths
  const a = take('S10', 'S10', 1, [3.75, 5.08, 7.79, 10.17, 13.29], 17.04), b = take('S10', 'S10', 2, [0.83, 2, 3.42, 7.21, 9.67], 20.04);
  assert.ok(!linesUp(a, b), 'as many shots, but they do not map one to one');
});
check('the long-take redo: every clip of take 1 (each piece of a split clip) names take 2, the whole take', () => {
  assert.deepEqual(ids('S3'), ['s3a', 's3a~2', 's3b', 's3b~2', 's3b~3']);
  const x = got.get('s3b~2')!;
  assert.equal(x.take.src, s3t2.src);
  assert.equal(x.count, 1);
  assert.equal(x.shot, undefined, 'no shot: the take goes whole');
});
check('a redo whose shots line up: the clip\'s shot of it', () => {
  assert.deepEqual(ids('S4'), ['s4', 's4~2', 's4~3']);
  assert.deepEqual(got.get('s4~2')!.shot, { scene: 'S4', n: 2, src: s4t2.src });
});
check('a later take partly in the film: in the film, so nothing (take 3 of S5 still names itself)', () => {
  // take 2 is used in s5b; take 3 waits: take 1's clips and take 2's clip name take 3
  assert.deepEqual(ids('S5'), ['s5a', 's5b', 's5c']);
  assert.ok([...got.values()].filter((x) => x.scene === 'S5').every((x) => x.take.src === src('S5', 3)));
  const only2 = newerTakes(tl, by, takes.filter((t) => t.src !== src('S5', 3)), { decided, alias });
  assert.ok(![...only2.values()].some((x) => x.scene === 'S5'), 'with take 3 gone, take 2 is partly in the film: no sign');
});
check('turned down on the New takes page: rejected never shows; nor a pick-up, a test or a variation landed later', () => {
  assert.deepEqual(ids('S6'), []);
  const unrejected = newerTakes(tl, by, takes, { alias });
  assert.equal(unrejected.get('s6')?.take.src, s6t2.src, 'not rejected: it shows');
  const used = newerTakes(tl, by, takes, { alias, decided: { [s6t2.src]: { d: 'used', at: 1 } } });
  assert.equal(used.get('s6'), undefined, 'used once, then taken out: a choice too');
});
check('a pick-up\'s clip is never marked; the scene\'s own clips are', () => {
  assert.deepEqual(ids('S7'), ['s7a']);
});
check('a processed copy is its take; kept for later still shows', () => {
  assert.equal(got.get('s8')?.take.src, s8t2.src);
});
check('another series of the scene, landed later, counts', () => {
  assert.equal(got.get('s9')?.take.src, s9long.src);
  assert.equal(got.get('s9~2')?.take.src, s9long.src);
});
check('a take in the film as a copy is in the film', () => {
  assert.deepEqual(ids('S10'), []);
});
check('several later takes: the newest named, the count of all; a muted clip is not marked', () => {
  const x = got.get('s11')!;
  assert.equal(x.take.src, s11t3.src);
  assert.equal(x.count, 2);
  assert.ok(![...got.keys()].some((k) => k.startsWith('s11m')));
});
check('the words', () => {
  const x = got.get('s3a')!;
  assert.equal(dayOf(DAY(7)), '7 Dec');
  assert.equal(newerWords(x, 'take 2'), 'S3 · take 2 · 7 Dec, not in the film');
  assert.equal(newerWords({ ...x, take: { ...x.take, made: undefined } }, 'take 2'), 'S3 · take 2, not in the film');
  assert.match(newerTryTitle(x, 'take 2'), /^Shows take 2 in the place of S3, its shots in order, not in the film yet: Use in the film keeps it, Back to the film drops it\.$/);
  assert.match(newerTryTitle(got.get('s4~2')!, 'take 2'), /^Shows shot 2 of take 2 in this shot's place/);
  assert.match(newerTryTitle(got.get('s11')!, 'take 3'), /One more later take waits too, in the Takes view\.$/);
});
check('no picture track, no takes: nothing', () => {
  assert.equal(newerTakes({ ...tl, tracks: [] }, by, takes).size, 0);
  assert.equal(newerTakes(tl, by, []).size, 0);
});

console.log(`\n${n} checks passed`);
