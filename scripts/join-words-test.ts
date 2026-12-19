// npm run join-words:test
// Words at the joins (src/components/edit/joinWords.ts). On small made-up cuts and word times (no film
// file is read): a right join; a chopped word; a chopped word carried by a clip of the same take on another track
// (right); a line heard twice, with the speaker on screen kept by the first fix; a missing line and the fix that lays
// it from another take; two stretches of speech at once; a trimmed clip whose words are gone; a muted clip and a
// silenced one; a same-take join that runs on (never flagged, its straddling word whole); a line reworded between
// takes matched to its script line; "I know, I keep" put with its own line; the words of a take's pieces. Each fix
// the check offers first is applied to a copy and the check run again finds the join right. One line per check.
import assert from 'node:assert/strict';
import { alignWords, applyFix, checkSceneJoins, pieceWords, type JoinInput, type ScriptLine } from '../src/components/edit/joinWords';
import type { TimelineClip, TimelineTrack } from '../src/server/types';

let n = 0;
const ok = (what: string, f: () => void) => { f(); n++; console.log(`ok · ${what}`); };

const FPS = 24;
const F = 'assets/films/synth';
const dirOf = (t: number) => `generations/S1/takes/take${t}`;
const srcOf = (t: number) => `${F}/${dirOf(t)}/S1-take${t}-480p.mp4`;
type W = { text: string; start: number; end: number };
/** Words from "text@start-end" items. */
const ws = (s: string): W[] => s.split(' ').map((x) => { const m = /^(.+)@([\d.]+)-([\d.]+)$/.exec(x)!; return { text: m[1], start: Number(m[2]), end: Number(m[3]) }; });

const LINES: ScriptLine[] = [
  { scene: 'S1', n: 1, who: 'MASTER', text: 'Are you ready to receive it?' },
  { scene: 'S1', n: 2, who: 'TOM', text: "Wait, what's the fine print? Any downsides?" },
  { scene: 'S1', n: 3, who: 'SEEKER', text: 'Shh!' },
];
// take 1: all three lines; take 2: all three, later; take 3: only line 2
const WORDS: Record<string, W[]> = {
  [dirOf(1)]: ws("Are@0.50-0.60 you@0.65-0.75 ready@0.80-1.00 to@1.05-1.12 receive@1.20-1.60 it?@1.65-1.90 Wait,@3.00-3.20 what's@3.25-3.45 the@3.50-3.55 fine@3.60-3.80 print?@3.85-4.10 Any@4.40-4.55 downsides?@4.60-5.10 Shh.@6.00-6.30"),
  [dirOf(2)]: ws("Are@1.50-1.60 you@1.65-1.75 ready@1.80-2.00 to@2.05-2.12 receive@2.20-2.60 it?@2.65-2.90 Wait,@4.00-4.20 what's@4.25-4.45 the@4.50-4.55 fine@4.60-4.80 print?@4.85-5.10 Any@5.40-5.55 downsides?@5.60-6.10 Shh.@7.00-7.30"),
  [dirOf(3)]: ws("Wait,@0.40-0.60 what's@0.65-0.85 the@0.90-0.95 fine@1.00-1.20 print?@1.25-1.50 Any@1.70-1.85 downsides?@1.90-2.40"),
};
const wordsOf = (d: string) => WORDS[d];

let k = 0;
const clip = (take: number, inn: number, out: number, at: number, more: Partial<TimelineClip> = {}): TimelineClip =>
  ({ id: more.id ?? `c${++k}`, src: srcOf(take), in: inn, out, at, takeRef: { scene: 'S1', take: `take ${take}` }, ...more });
const cut = (a1: TimelineClip[], a2: TimelineClip[] = [], v1?: TimelineClip[]): TimelineTrack[] => [
  { id: 'V1', kind: 'video', name: 'Picture', clips: v1 ?? a1.map((c) => ({ ...c, id: `${c.id}v`, muted: undefined, gain: undefined })) },
  { id: 'A1', kind: 'audio', name: 'Dialogue', clips: a1 },
  ...(a2.length ? [{ id: 'A2', kind: 'audio' as const, name: 'Dialogue 2', clips: a2 }] : []),
  { id: 'A4', kind: 'audio', name: 'Music', clips: [{ id: 'm', src: `${F}/audio/music/x.mp3`, in: 0, out: 30, at: 0 }] },
];
const input = (tracks: TimelineTrack[], more: Partial<JoinInput> = {}): JoinInput => ({
  fps: FPS, tracks, lines: LINES, wordsOf,
  takes: [1, 2, 3].map((t) => ({ dir: dirOf(t), src: srcOf(t), label: `S1 take ${t}`, takeRef: { scene: 'S1', take: `take ${t}` } })),
  ...more,
});
const judged = (tracks: TimelineTrack[], more: Partial<JoinInput> = {}) => checkSceneJoins(input(tracks, more), 'S1').joins.filter((j) => !j.continuous);
const firstFix = (j: ReturnType<typeof judged>[number]) => { const f = j.problems[0].fixes.find((x) => x.preferred); assert.ok(f, 'a fix is offered first'); assert.ok(f.safe, `the first fix is safe: ${f.why}`); return f; };

ok('right: line 1 from take 1, then lines 2 and 3 from take 2', () => {
  const t = cut([clip(1, 0, 2.5, 0), clip(2, 3.5, 8, 2.5)]);
  const js = judged(t);
  assert.equal(js.length, 1);
  assert.equal(js[0].result, 'right');
  const h = checkSceneJoins(input(t), 'S1').heard;
  assert.equal(h.map((x) => x.text).join(' '), "Are you ready to receive it? Wait, what's the fine print? Any downsides? Shh.");
  assert.ok(h.every((x) => !x.chopped));
  assert.equal(h.find((x) => x.text === 'Wait,')!.line, 'S1:2');
  assert.equal(h.find((x) => x.text === 'Wait,')!.s.toFixed(2), '3.00');   // 2.5 + (4.0 − 3.5)
});

ok('chopped: take 1 cut inside “receive”, take 2 after it; carrying the line on is the first fix', () => {
  const t = cut([clip(1, 0, 1.4, 0, { id: 'a' }), clip(2, 3.0, 8, 1.4, { id: 'b' })]);
  const [j] = judged(t);
  assert.equal(j.result, 'chopped');
  assert.match(j.problems[0].words, /“receive”/);
  const f = firstFix(j);
  assert.match(f.label, /Carry the end of “receive it\?”/);
  const add = f.changes.find((c) => c.op === 'add');
  assert.ok(add && add.op === 'add' && add.clip.in === 1.4 && add.clip.at === 1.4 && add.clip.out > 1.9 && add.newTrack?.name === 'Dialogue 2');
  assert.equal(judged(applyFix(t, f))[0].result, 'right');
  // the other fix: end the clip before the word
  assert.ok(j.problems[0].fixes.some((x) => /before “receive”/.test(x.label) && x.changes.some((c) => c.op === 'set' && c.set.out !== undefined && c.set.out < 1.2)));
});

ok('chopped but carried: the same take on A2 carries “receive it?” across the join (right)', () => {
  const t = cut([clip(1, 0, 1.4, 0), clip(2, 3.0, 8, 1.4)], [clip(1, 1.4, 2.0, 1.4)]);
  const [j] = judged(t);
  assert.equal(j.result, 'right');
  assert.match(j.note ?? '', /“receive” runs past/);
  const h = checkSceneJoins(input(t), 'S1').heard.find((x) => x.text === 'receive')!;
  assert.ok(!h.chopped && h.also?.length === 1);
});

ok('chopped, the carry not safe: the next clip speaks where the rest of the line would go', () => {
  const t = cut([clip(1, 0, 1.4, 0), clip(3, 0.3, 2.5, 1.4)]);
  const [j] = judged(t);
  assert.equal(j.result, 'chopped');
  const carry = j.problems[0].fixes.find((x) => /Carry/.test(x.label))!;
  assert.equal(carry.safe, false);
  assert.match(carry.why!, /“Wait,/);
});

ok('twice: “Any downsides?” at the end of take 1 and the start of take 2; the speaker on screen is kept', () => {
  const a = clip(1, 2.8, 5.3, 0, { id: 'a' }), b = clip(2, 5.3, 7.5, 2.5, { id: 'b' });
  const t = cut([a, b]);
  const [j] = judged(t);
  assert.equal(j.result, 'twice');
  assert.equal(j.problems[0].line?.id, 'S1:2');
  // no shot list: the first stays, take 2's words go (its in moves past “downsides?”)
  let f = firstFix(j);
  assert.match(f.label, /^Keep S1 take 1's/);
  const set = f.changes.find((c) => c.op === 'set' && c.clip === 'b' && c.set.in !== undefined);
  assert.ok(set && set.op === 'set' && set.set.in! > 6.1 && set.set.in! < 7.0);
  assert.equal(judged(applyFix(t, f))[0].result, 'right');
  // Tom is in frame in take 2's shot only: take 2's are kept
  const shots: Record<string, string> = { a: '3', b: '4' };
  const withShots = { shotAt: (p: TimelineClip) => ({ scene: 'S1', shot: shots[p.id.replace(/v$/, '')] }), inFrame: (_s: string, shot: string) => (shot === '4' ? ['TOM'] : ['SEEKER']) };
  const [j2] = judged(t, withShots);
  f = firstFix(j2);
  assert.match(f.label, /^Keep S1 take 2's “Any downsides\?” \(TOM on screen\)/);
  assert.equal(judged(applyFix(t, f), withShots)[0].result, 'right');
});

ok('missing: line 2 never heard between lines 1 and 3; laying it from take 3 is the first fix', () => {
  const t = cut([clip(1, 0, 2.5, 0), clip(2, 6.8, 7.6, 5.5)]);
  const [j] = judged(t);
  assert.equal(j.result, 'missing');
  assert.equal(j.problems[0].line?.id, 'S1:2');
  const f = firstFix(j);
  assert.match(f.label, /^Lay “Wait, what's the fine print\? Any downsides\?” from S1 take/);
  assert.equal(judged(applyFix(t, f))[0].result, 'right');
  // no room: the clip after starts right away
  const tight = cut([clip(1, 0, 2.5, 0), clip(2, 6.9, 7.6, 2.5)]);
  const [j3] = judged(tight);
  assert.equal(j3.result, 'missing');
  assert.ok(j3.problems[0].fixes.length > 0 && j3.problems[0].fixes.every((x) => !x.safe && /needs|heard there/.test(x.why!)));
});

ok('overlap: take 3 laid on A2 over take 2 speaking; silence either side or move it to the next silence', () => {
  const t = cut([clip(1, 0, 2.5, 0), clip(2, 3.5, 8, 2.5)], [clip(3, 0.3, 2.5, 3.0, { id: 'lay' })]);
  const js = judged(t);
  assert.equal(js[0].result, 'overlap');
  const fx = js[0].problems.find((p) => p.kind === 'overlap')!.fixes;
  assert.ok(fx.some((x) => /^Move S1 take 3's/.test(x.label) && x.safe));
  assert.ok(fx.some((x) => /silence S1 take 3's|Silence S1 take 3's/.test(x.label)));
  const mv = fx.find((x) => /^Move/.test(x.label))!;
  const after = checkSceneJoins(input(applyFix(t, mv)), 'S1');
  assert.ok(!after.joins.some((j) => j.problems.some((p) => p.kind === 'overlap')));
});

ok('a trimmed clip: the words outside its in and out are not heard', () => {
  const t = cut([clip(1, 0, 2.5, 0), clip(2, 6.5, 8, 2.5)]);
  const h = checkSceneJoins(input(t), 'S1').heard.map((x) => x.text);
  assert.ok(!h.includes('Wait,') && !h.includes('downsides?'));
  assert.ok(h.includes('Shh.'));
});

ok('a muted clip and a silenced one let nothing be heard', () => {
  for (const more of [{ muted: true }, { gain: -96 }]) {
    const t = cut([clip(1, 0, 2.5, 0), clip(2, 3.5, 8, 2.5, more)]);
    const s = checkSceneJoins(input(t), 'S1');
    assert.ok(!s.heard.some((x) => x.dir === dirOf(2)));
  }
  // a muted track too
  const t = cut([clip(1, 0, 2.5, 0)], [clip(2, 3.5, 8, 2.5)]);
  t.find((x) => x.id === 'A2')!.muted = true;
  assert.ok(!checkSceneJoins(input(t), 'S1').heard.some((x) => x.dir === dirOf(2)));
});

ok('the same take running on across a clip edge is never judged, its word is whole', () => {
  const t = cut([clip(1, 0, 1.4, 0), clip(1, 1.4, 6.5, 1.4)]);
  const s = checkSceneJoins(input(t), 'S1');
  assert.equal(s.joins.length, 1);
  assert.ok(s.joins[0].continuous && s.joins[0].result === 'right' && !s.joins[0].problems.length);
  assert.ok(!s.heard.find((x) => x.text === 'receive')!.chopped);
  // the same at another speed from the edge on
  const t2 = cut([clip(1, 0, 1.4, 0), clip(1, 1.4, 6.5, 1.4, { speed: 1.25 })]);
  const s2 = checkSceneJoins(input(t2), 'S1');
  assert.ok(s2.joins[0].continuous && !s2.heard.find((x) => x.text === 'receive')!.chopped);
});

ok('a line reworded between takes is matched to its script line', () => {
  const lines = [{ text: "You lose all understanding of family ties." }, { text: "Ahm, yes! Wait, does that mean that I won't be with my partner?" }];
  for (const said of ["Um,@0.1-0.2 yes.@0.3-0.5 Wait,@1.0-1.1 does@1.2-1.3 that@1.3-1.4 mean@1.4-1.5 that@1.5-1.6 I@1.6-1.65 won't@1.7-1.8 be@1.8-1.9 with@1.9-2.0 my@2.0-2.1 partner?@2.1-2.4",
    "ties.@0.0-0.05 Oh,@0.3-0.35 okay.@0.4-0.5 Wait,@1.0-1.1 does@1.2-1.3 that@1.3-1.4 mean@1.4-1.5 that@1.5-1.6 I@1.6-1.65 won't@1.7-1.8 get@1.8-1.85 to@1.85-1.9 be@1.9-2.0 with@2.0-2.05 my@2.05-2.1 partner@2.1-2.2 anymore?@2.2-2.4"]) {
    const w = ws(said);
    const a = alignWords(w, lines);
    const from = w[0].text === 'ties.' ? 1 : 0;
    assert.ok(a.line.slice(from).every((l) => l === 1), `${said}: ${a.line.join(',')}`);
  }
});

ok('“I know, I keep wondering” goes with its own line, not an “I” and a “know” of the line before', () => {
  const lines = [{ text: "Three months Chloe has been married, and I still don't know who to thank." }, { text: 'I know, I keep wondering who would give away so much money?' }];
  const a = alignWords(ws('I@0.1-0.2 know.@0.2-0.4 I@0.6-0.7 keep@0.7-0.9 wondering@0.9-1.2'), lines);
  assert.deepEqual(a.line, [1, 1, 1, 1, 1]);
});

ok('the words of a take\'s pieces and their lines', () => {
  const p = pieceWords([{ k: 1, from: 0, to: 2.5 }, { k: 2, from: 2.5, to: 5.5 }, { k: 3, from: 5.5, to: 8 }], WORDS[dirOf(1)], LINES);
  assert.equal(p[0].words, 'Are you ready to receive it?');
  assert.deepEqual(p[1].lines.map((l) => l.id), ['S1:2']);
  assert.deepEqual(p[2].lines.map((l) => `${l.who} ${l.text}`), ['SEEKER Shh!']);
});

console.log(`\n${n} passed`);
