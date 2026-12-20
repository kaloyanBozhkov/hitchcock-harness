// npx tsx scripts/shot-plan-test.ts
// A take cut differently from the film's take of its scene (components/edit/shotPlan.ts): the rule for "the
// same shot plan", the film's take of a scene, which takes are drawn as one strip, the whole take put in the scene's
// place (shots.ts putTake, through withPicks as the Takes view's selection), the words, and a link to the take
// (openAt.ts) trying it whole. A real film's S10 is the shape: take 1 from the storyboard, six shots; take 2 a long take
// made from words alone, six shots of other lengths.
import assert from 'node:assert/strict';
import type { Timeline, TimelineClip } from '../src/server/types';
import { cutDifferently, differentWords, filmTakeOf, linesUp, samePlan } from '../src/components/edit/shotPlan';
import { inFilm, picksCountWords, picksWords, putTake, samePlace, shotTimeline, withPicks, type BySrc, type Pick, type TakeShots } from '../src/components/edit/shots';
import { resolveOpenAt } from '../src/components/edit/openAt';
import { planOfSent } from '../src/server/films/read/takeMade';
import { newerTakes } from '../src/components/edit/newerTake';
import type { SentRecord } from '../src/server/types';

let n = 0;
const check = (name: string, fn: () => void) => { fn(); n++; console.log(`PASS ${name}`); };

const F = 'assets/films/f/generations';
const src = (gen: string, k: number) => `${F}/${gen}/takes/take${k}/${gen}-take${k}-480p.mp4`;
const take = (scene: string, k: number, cuts: number[], seconds: number, o: Partial<TakeShots> = {}): TakeShots =>
  ({ src: src(scene, k), scene, name: `take ${k}`, cuts, seconds, state: 'ready', made: k, ...o });
const PV = 'previz/S10/S10-previz-take-6.json';

// S10 as a real film has it: take 1 (3.8, 1.3, 2.7, 2.4, 3.1, 3.8 s) from the previz; take 2 a long take (0.8, 1.2, 1.4, 3.8, 2.5, 10.4 s)
const s10t1 = take('S10', 1, [3.8, 5.1, 7.8, 10.2, 13.3], 17.1, { plan: PV });
const s10t2 = take('S10', 2, [0.8, 2.0, 3.4, 7.2, 9.7], 20.1, { plan: '' });
// S4: take 2 from the same previz as take 1, its lengths far off (the plan says: the same)
const s4t1 = take('S4', 1, [2, 5], 8, { plan: 'previz/S4/p1.json' });
const s4t2 = take('S4', 2, [4, 5], 12, { plan: 'previz/S4/p1.json' });
// S5: no records; take 2 lines up with take 1, take 3 has another count
const s5t1 = take('S5', 1, [3, 6], 9);
const s5t2 = take('S5', 2, [3.2, 6.4], 9.5);
const s5t3 = take('S5', 3, [9.5], 21);
// S6: no plan known on take 2; its shots line up
const s6t1 = take('S6', 1, [4], 8, { plan: 'previz/S6/a.json' });
const s6t2 = take('S6', 2, [4.2], 8.1);
// S7: two long takes ('' both): the shots decide
const s7t1 = take('S7', 1, [5], 10, { plan: '' });
const s7t2 = take('S7', 2, [2], 14, { plan: '' });
// S8: two different previz takes named, the shots line up: the shots decide (the same)
const s8t1 = take('S8', 1, [3], 6, { plan: 'previz/S8/a.json' });
const s8t2 = take('S8', 2, [3.1], 6.1, { plan: 'previz/S8/b.json' });

const takes = [s10t1, s10t2, s4t1, s4t2, s5t1, s5t2, s5t3, s6t1, s6t2, s7t1, s7t2, s8t1, s8t2];
const by: BySrc = new Map(takes.map((t) => [t.src, t]));
const names = new Map(takes.map((t) => [t.src, t.name]));

check('samePlan: a plan named against none is never the same, whatever the shots', () => {
  assert.equal(samePlan(s10t1, s10t2), false);
  // even when the shots would line up
  assert.equal(samePlan({ ...s10t1 }, { ...s10t1, src: 'x', plan: '' }), false);
});
check('samePlan: the same plan named is the same, whatever the lengths', () => {
  assert.equal(linesUp(s4t1, s4t2), false);
  assert.equal(samePlan(s4t1, s4t2), true);
});
check('samePlan: no record, two long takes or two plans: the shot count and lengths decide', () => {
  assert.equal(samePlan(s5t1, s5t2), true);
  assert.equal(samePlan(s5t1, s5t3), false);
  assert.equal(samePlan(s6t1, s6t2), true);
  assert.equal(samePlan(s7t1, s7t2), false);
  assert.equal(samePlan(s8t1, s8t2), true);
  assert.equal(samePlan(s10t2, s10t2), true);
});
check('planOfSent: the previz take, else the storyboard, else \'\'; no layout or no record: unknown', () => {
  const rec = (layout: SentRecord['layout']) => ({ path: 'p', take: 't', settings: { more: [] }, prompt: { text: 'x', chars: 1 }, refs: [], differences: [], layout }) as SentRecord;
  assert.equal(planOfSent(rec({ previzTake: PV, storyboard: 'previz/S10/storyboard/v5' })), PV);
  assert.equal(planOfSent(rec({ storyboard: 'previz/S10/storyboard/v5' })), 'previz/S10/storyboard/v5');
  assert.equal(planOfSent(rec({})), '');
  assert.equal(planOfSent(rec(undefined)), undefined);
  assert.equal(planOfSent(undefined), undefined);
});

// the cut: S4, S10 (take 1, its six shots), S5 (take 1), then a closing clip of S11; a sound under each picture
let at = 0;
const clip = (id: string, t: TakeShots, a: number, b: number, o: Partial<TimelineClip> = {}): TimelineClip => {
  const c: TimelineClip = { id, src: t.src, in: a, out: b, at, takeRef: { scene: t.scene, take: t.name }, ...o };
  at += b - a;
  return c;
};
const end = take('S11', 1, [], 4);
by.set(end.src, end);
const v: TimelineClip[] = [clip('s4', s4t1, 0, 8), clip('s10', s10t1, 0, 17.1), clip('s5', s5t1, 0, 9), clip('s11', end, 0, 4)];
const raw: Timeline = { version: 'v1', at: '2026-12-14T00:00:00Z', fps: 24, width: 1080, height: 1920, tracks: [
  { id: 'V1', name: 'Picture', kind: 'video', clips: v },
  { id: 'A1', name: 'Dialogue', kind: 'audio', clips: v.map((c) => ({ ...c, id: `${c.id}a` })) },
], markers: [{ id: 'm1', at: 40, text: 'after S10' }] } as unknown as Timeline;
const tl = shotTimeline(raw, by);
const used = inFilm(tl, by);

check('filmTakeOf: the take with the most shots in the film; none when the scene is out', () => {
  assert.equal(filmTakeOf('S10', takes, used, by)?.src, s10t1.src);
  assert.equal(filmTakeOf('S5', takes, used, by)?.src, s5t1.src);
  assert.equal(filmTakeOf('S7', takes, used, by), undefined);
  // a variation of take 2 in the film counts for take 2
  const v2: TakeShots = { ...s10t2, src: `${F}/S10/takes/take2-variation1/v.mp4`, variation: { from: s10t2.src, note: 'x', startedAt: '2026-12-14' } };
  const by2: BySrc = new Map([...by, [v2.src, v2]]);
  const u2 = new Set([...v2.cuts!.map((_, i) => `${v2.src}#${i + 1}`), `${v2.src}#6`]);
  assert.equal(filmTakeOf('S10', [...takes, v2], u2, by2)?.src, s10t2.src);
});
check('cutDifferently: S10 take 2 and S5 take 3 are strips; take 2 of S4 and S5 pair shot by shot; a scene out: none', () => {
  assert.deepEqual([...cutDifferently('S10', takes, used, by)], [s10t2.src]);
  assert.deepEqual([...cutDifferently('S5', takes, used, by)], [s5t3.src]);
  assert.equal(cutDifferently('S4', takes, used, by).size, 0);
  assert.equal(cutDifferently('S7', takes, used, by).size, 0);
});

const shotsIn = (t: Timeline, scene: string) => t.tracks[0].clips.filter((c) => c.takeRef?.scene === scene);
check('putTake: the scene\'s clips go, the take\'s six shots in its own order take their place, its sound with them', () => {
  const e = putTake(tl, 'S10', s10t2, 'take 2', by, 'w');
  assert.ok(e);
  const s10 = shotsIn(e.tl, 'S10');
  assert.equal(s10.length, 6);
  assert.ok(s10.every((c) => c.src === s10t2.src));
  assert.deepEqual(s10.map((c) => c.in), [0, 0.791667, 2, 3.416667, 7.208333, 9.708333]);
  // one after the other, from where the scene began
  const fps = 24;
  for (let i = 1; i < s10.length; i++) assert.equal(Math.round(s10[i].at * fps), Math.round((s10[i - 1].at + s10[i - 1].out - s10[i - 1].in) * fps));
  assert.equal(Math.round(s10[0].at * fps), 8 * fps);
  assert.deepEqual(e.placed.map((x) => x.n), [1, 2, 3, 4, 5, 6]);
  // the sound under the old take went, the new one's came
  const a = e.tl.tracks[1].clips.filter((c) => c.takeRef?.scene === 'S10');
  assert.equal(a.length, 6);
  assert.ok(a.every((c) => c.src === s10t2.src));
  assert.match(e.note, /^S10: the whole of take 2 \(6 shots\) in place of take 1, 72 f longer$/);
});
check('putTake: what follows moves by the difference, markers too', () => {
  const e = putTake(tl, 'S10', s10t2, 'take 2', by, 'w')!;
  const s5 = e.tl.tracks[0].clips.find((c) => c.id.startsWith('s5'))!;
  assert.equal(Math.round(s5.at * 24), 8 * 24 + 482);
  assert.equal(Math.round(e.tl.markers[0].at * 24), 40 * 24 + 72);
});
check('putTake: refused when another clip sits among the scene\'s, or a track is locked; nothing when it is there already', () => {
  const split = JSON.parse(JSON.stringify(tl)) as Timeline;
  const s10 = split.tracks[0].clips.filter((c) => c.takeRef?.scene === 'S10');
  // a clip of S11 laid over the middle of the scene
  split.tracks[0].clips.push({ id: 'mid', src: end.src, in: 0, out: 1, at: s10[2].at, takeRef: { scene: 'S11', take: 'take 1' } });
  assert.equal(putTake(split, 'S10', s10t2, 'take 2', by), undefined);
  const locked = JSON.parse(JSON.stringify(tl)) as Timeline;
  locked.tracks[1].locked = true;
  assert.equal(putTake(locked, 'S10', s10t2, 'take 2', by), undefined);
  const once = putTake(tl, 'S10', s10t2, 'take 2', by, 'w')!;
  assert.equal(putTake(once.tl, 'S10', s10t2, 'take 2', by, 'v'), undefined);
});

const whole = (t: TakeShots): Pick[] => (t.cuts ?? []).concat([0]).map((_, i) => ({ scene: t.scene, n: i + 1, src: t.src, whole: true }));
check('withPicks: a take chosen whole goes in once, as putTake; with a shot of another scene beside it', () => {
  const ps: Pick[] = [...whole(s10t2), { scene: 'S5', n: 2, src: s5t2.src }];
  const e = withPicks(tl, ps, by, names, 'try');
  assert.ok(e);
  assert.equal(e.placed.filter((x) => x.whole).length, 6);
  assert.equal(shotsIn(e.tl, 'S10').length, 6);
  assert.equal(e.tl.tracks[0].clips.filter((c) => c.src === s5t2.src).length, 1);
  assert.equal(e.note, '1 whole take and 1 shot from other takes put in the film: S5 shot 2, S10 whole take');
  const one = withPicks(tl, whole(s10t2), by, names);
  assert.match(one!.note, /^S10: the whole of take 2/);
});
check('samePlace: a take tried whole fills its scene; its own shots stand together', () => {
  const [a, b] = whole(s10t2);
  assert.equal(samePlace(a, b), false);
  assert.equal(samePlace(a, a), true);
  assert.equal(samePlace(a, { scene: 'S10', n: 4, src: s10t1.src }), true);
  assert.equal(samePlace({ scene: 'S10', n: 4, src: s10t1.src }, a), true);
  assert.equal(samePlace(a, { scene: 'S5', n: 1, src: s5t2.src }), false);
});
check('the words: the count of what is chosen, the scene said once, the strip\'s line', () => {
  assert.equal(picksCountWords(whole(s10t2)), '1 whole take');
  assert.equal(picksCountWords([...whole(s10t2), { src: s5t2.src }, { src: s4t2.src }]), '1 whole take and 2 shots');
  assert.equal(picksCountWords([{ src: s5t2.src }]), '1 shot');
  assert.equal(picksCountWords([]), '0 shots');
  assert.equal(picksWords(whole(s10t2)), 'S10 whole take');
  assert.equal(differentWords(s10t2, 'take 2'), 'Take 2 is cut differently: 6 shots, 20.1 s.');
});
check('a link to the take (the Try in place and the New takes stepper): whole when cut differently, shot by shot when not', () => {
  const ctx = { tl, by, takes, names, options: new Map(), final: true };
  const r = resolveOpenAt({ take: s10t2.src }, ctx);
  assert.equal(r.kind, 'take');
  if (r.kind !== 'take') return;
  assert.equal(r.picks.length, 6);
  assert.ok(r.picks.every((p) => p.whole));
  assert.match(r.say ?? '', /^The whole of take 2 is in place, not in the film yet: its 6 shots in their own order, in S10's place\./);
  const same = resolveOpenAt({ take: s5t2.src }, ctx);
  assert.ok(same.kind === 'take' && same.picks.every((p) => !p.whole));
});
check('the Newer take row: S10 take 2 is tried whole, never its shot in take 1\'s shot\'s place', () => {
  const got = newerTakes(tl, by, takes);
  const x = [...got.values()].find((y) => y.scene === 'S10');
  assert.ok(x && x.take.src === s10t2.src && !x.shot);
  const y = [...got.values()].find((k) => k.scene === 'S4');
  assert.ok(y?.shot, 'S4 take 2 shares the plan: its shot alone');
});

console.log(`\n${n} checks passed`);
