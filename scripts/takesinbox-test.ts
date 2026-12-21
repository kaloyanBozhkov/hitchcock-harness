// npx tsx scripts/takesinbox-test.ts
// New takes (components/takes/inbox.ts, landed.ts, decisions.ts, server/edit/takeDecisions.ts): which takes
// came back and are listed, in what order, what a decision does to the list and the count; the model, the cost and
// Alma's check read from the film's files, each optional; what "Use in the film" would take out and put in, on the
// sample film's cut.
import assert from 'node:assert/strict';
import type { Looked } from '../src/components/edit/seenTakes';
import { shotTimeline, takeNames, type TakeShots } from '../src/components/edit/shots';
import { pickupView } from '../src/components/edit/pickupRows';
import { cameBack, countWords, cutSrcs, deltaWords, inboxCount, inboxRows, inFilmOf, landedWords, placesLine, replaceOf, takeTitle, askUseText } from '../src/components/takes/inbox';
import { creditsOf, modelChip, modelOf, readCheck, readFindings, readFindingsNote, readReadme, readVerdict, verdictOf, type TakeSpend } from '../src/components/takes/landed';
import { cleanDecision, readDecidedMap, type DecidedMap } from '../src/components/takes/decisions';
import { applyDecision } from '../src/server/edit/takeDecisions';
import { mockShots } from '../src/fixtures/shots';
import { mockShotList } from '../src/fixtures/shotlist';
import { leftSampleCut, leftSampleState } from '../src/fixtures/left';
import { mockLanded } from '../src/fixtures/takesinbox';
import { INBOX_SAMPLE } from '../src/fixtures/takesinbox-takes';
import { aloneTimeline, barScale, fOf, inCutPlan, partAt, shotBefore, xOf } from '../src/components/takes/incut';
import { endF, startF, totalF } from '../src/components/edit/model';
import { mainTracks } from '../src/components/edit/shots';
import { takeFolder } from '../src/components/shots/places';

let n = 0;
const check = (name: string, fn: () => void) => { fn(); n++; console.log(`PASS ${name}`); };

const SINCE = Date.UTC(2026, 10, 26, 6);
const look = (seen: string[] = [], keep: string[] = []): Looked => ({ ready: true, since: SINCE, seen: new Set(seen), keep: new Set(keep), old: new Set() });
const tk = (src: string, made: number | undefined, o: Partial<TakeShots> = {}): TakeShots => ({ src, scene: 'S1', name: 'take 1', seconds: 6, cuts: [], state: 'ready', made, ...o });
const H = 3600000;
const A = tk('g/FIX-a-S1/takes/take1/a.mp4', SINCE + 1 * H);
const B = tk('g/FIX-b-S2/takes/take1/b.mp4', SINCE + 3 * H, { scene: 'S2' });
const C = tk('g/S3/takes/take2/c.mp4', SINCE + 2 * H, { scene: 'S3', name: 'take 2' });
const OLD = tk('g/S4/takes/take1/old.mp4', SINCE - H, { scene: 'S4' });
const KEPT = tk('g/S5/takes/take1/kept.mp4', SINCE - 2 * H, { scene: 'S5' });
const WAIT = tk('g/S6/takes/take1/w.mp4', SINCE + 4 * H, { scene: 'S6', state: 'waiting' });
const TAKES = [A, B, C, OLD, KEPT, WAIT];
const srcs = (rows: { take: TakeShots }[]) => rows.map((r) => r.take.src.split('/').pop());

// ---- which takes, in what order
check('came back: ready and landed after the list began, or kept new when it began', () => {
  const l = look([], [KEPT.src]);
  assert.deepEqual(TAKES.filter((t) => cameBack(t, l)).map((t) => t.src.split('/').pop()), ['a.mp4', 'b.mp4', 'c.mp4', 'kept.mp4']);
  assert.equal(cameBack(A, { ...l, since: null }), false, 'the list not begun: none');
  assert.equal(cameBack(A, { ...l, ready: false }), false, 'not answered yet: none');
});
check('the list: new ones newest first; a seen one leaves it unless the page holds it', () => {
  assert.deepEqual(srcs(inboxRows(TAKES, look(), {})), ['b.mp4', 'c.mp4', 'a.mp4']);
  assert.deepEqual(srcs(inboxRows(TAKES, look([C.src]), {})), ['b.mp4', 'a.mp4']);
  assert.deepEqual(srcs(inboxRows(TAKES, look([C.src]), {}, { hold: new Set([C.src]) })), ['b.mp4', 'c.mp4', 'a.mp4']);
  const held = inboxRows(TAKES, look([C.src]), {}, { hold: new Set([C.src]) });
  assert.equal(held.find((r) => r.take === C)!.isNew, false, 'held, but its new dot is gone');
});
check('decisions: used and rejected leave the list; kept for later stays, after the rest; "all" shows every one', () => {
  const d: DecidedMap = { [B.src]: { d: 'later', at: 1 }, [C.src]: { d: 'rejected', at: 2 } };
  assert.deepEqual(srcs(inboxRows(TAKES, look(), d)), ['a.mp4', 'b.mp4'], 'B kept for later moves down; C rejected is out');
  assert.equal(inboxRows(TAKES, look([B.src]), d).some((r) => r.take === B), true, 'kept for later stays though looked at');
  const used: DecidedMap = { [A.src]: { d: 'used', at: 3 } };
  assert.deepEqual(srcs(inboxRows(TAKES, look(), used)), ['b.mp4', 'c.mp4']);
  const all = inboxRows(TAKES, look(), { ...d, ...used }, { all: true });
  assert.deepEqual(srcs(all), ['b.mp4', 'c.mp4', 'a.mp4'], 'all: newest first, decided included, none moved down');
  assert.equal(all.find((r) => r.take === C)!.decided?.d, 'rejected');
  assert.equal(all.find((r) => r.take === C)!.isNew, false, 'a decided take is never new');
});
check('a take the cut plays already stays one to look at until looked at (Alma put it in); "all" shows it', () => {
  const inCut = new Set([C.src]);
  assert.deepEqual(srcs(inboxRows(TAKES, look(), {}, { inCut })), ['b.mp4', 'c.mp4', 'a.mp4']);
  assert.deepEqual(srcs(inboxRows(TAKES, look([C.src]), {}, { inCut })), ['b.mp4', 'a.mp4'], 'looked at: it leaves the list');
  assert.equal(inboxRows(TAKES, look(), {}, { inCut, all: true }).length, 3);
  assert.equal(countWords(TAKES, look(), {}, inCut), '3 new takes');
});
check('the count is the list as the page opens it', () => {
  assert.equal(inboxCount(TAKES, look(), {}), 3);
  assert.equal(countWords(TAKES, look(), {}), '3 new takes');
  assert.equal(countWords(TAKES, look([A.src, C.src]), {}), '1 new take');
  assert.equal(countWords(TAKES, look(), { [B.src]: { d: 'later', at: 1 } }), '3 takes to look at, 1 kept for later');
  assert.equal(countWords(TAKES, look([A.src, B.src, C.src]), {}), '');
});

// ---- the words
check('takeTitle, placesLine, landedWords, deltaWords', () => {
  assert.equal(takeTitle(tk('assets/films/f/generations/FIX-tide-S1/takes/take2/x.mp4', 1, { name: 'FIX tide S1 · take 2' })), 'FIX-tide-S1 · take 2');
  assert.equal(takeTitle(tk('assets/films/f/generations/S19/takes/take2/x.mp4', 1, { scene: 'S19', name: 'take 2' })), 'S19 · take 2');
  assert.equal(placesLine('S1', [{ place: '5', label: '5–6' }]), 'S1 · places 5–6');
  assert.equal(placesLine('S4', [{ place: '4' }]), 'S4 · place 4');
  assert.equal(placesLine('S8', [{ place: '3' }, { place: '4' }]), 'S8 · places 3–4');
  assert.equal(placesLine('S1', [{ place: '1' }, { place: '2' }, { place: '3' }, { place: '4' }]), 'S1 · places 1–4', 'a whole scene\'s retake');
  assert.equal(placesLine('S9', [{ place: '2' }, { place: '5' }]), 'S9 · places 2, 5');
  assert.equal(placesLine('S2', [{}]), 'S2 · place not known');
  const now = new Date(2026, 10, 26, 15, 0).getTime();
  assert.equal(landedWords(new Date(2026, 10, 26, 10, 42).getTime(), now), '10:42');
  assert.equal(landedWords(new Date(2026, 10, 25, 18, 10).getTime(), now), 'yesterday 18:10');
  assert.equal(landedWords(new Date(2026, 10, 20, 9, 5).getTime(), now), '20 Nov, 09:05');
  assert.equal(deltaWords(-29, 24), '1.2 s shorter');
  assert.equal(deltaWords(0, 24), 'the same length');
});

// ---- what is known: the model, the cost, Alma's check
check('modelOf reads the spend row\'s service cell and a card\'s sub line', () => {
  assert.deepEqual(modelOf('Higgsfield seedance_2_5 omni_reference, 480p draft, 16:9, 5 s'), { model: 'Seedance 2.5', res: '480p', draft: true, seconds: 5 });
  assert.deepEqual(modelOf('Higgsfield seedance_2_5 omni_reference, 480p, 16:9, 7 s'), { model: 'Seedance 2.5', res: '480p', draft: true, seconds: 7 }, 'Seedance at 480p is a draft');
  assert.deepEqual(modelOf('Higgsfield magi_2, 1080p, 16:9, 10 s'), { model: 'MAGI-2', res: '1080p', draft: false, seconds: 10 });
  assert.deepEqual(modelOf('Higgsfield muse_video_2_0, 720p, 9:16, 10 s'), { model: 'Muse Video 2', res: '720p', draft: false, seconds: 10 }, 'a Muse Video 2 take: 720p, no draft');
  assert.deepEqual(modelOf('Higgsfield happy_wan video_edit, 480p, 9:16, 17 s'), { model: 'Happy Wan', res: '480p', draft: false, seconds: 17 }, 'a Happy Wan take at 480p is no draft');
  assert.deepEqual(modelOf('job 6790fd21 · 20 credits · 8.1 s · 1920x1080 draft'), { res: '1080p', draft: false, seconds: 8.1 }, 'a 1080p card line is no draft');
  assert.deepEqual(modelOf('job 8d192a90 · 21 credits · 7.0 s · 854x480 draft'), { res: '480p', draft: true, seconds: 7 });
  assert.equal(creditsOf('15 credits (made)'), 15);
  assert.equal(creditsOf('0 credits (MAGI-2 failed, not charged)'), 0);
  assert.equal(creditsOf('on the plan'), undefined);
  assert.equal(modelChip({ model: 'Seedance 2.5', res: '480p', draft: true, from: 'spend.md' }), 'Seedance draft · 480p');
  assert.equal(modelChip({ model: 'MAGI-2', res: '1080p', draft: false, from: 'spend.md' }), 'MAGI-2 · 1080p');
  assert.equal(modelChip(undefined), undefined);
  assert.deepEqual(modelOf('Blender (local) · EEVEE 480p'), { model: 'Blender', res: '480p', draft: false }, 'a Blender take: never a draft');
  assert.equal(modelChip(modelOf('Blender (local) · EEVEE 480p') as TakeSpend), 'Blender · 480p');
  assert.equal(modelOf('Higgsfield seedance_2_5, 480p draft, for the Blender previz').model, 'Seedance 2.5', 'a Higgsfield row that mentions Blender keeps its model');
  assert.deepEqual(modelOf('Higgsfield sora_2, 480p, from the Blender previz'), { res: '480p', draft: false }, 'a model not known, "from the Blender previz": not a Blender take');
});
check('the sample\'s Blender take: its chip on the New takes page, 0 credits', () => {
  const b = mockLanded(INBOX_SAMPLE)[`assets/films/${INBOX_SAMPLE}/blocks/S1/takes/S1-sample-takeB-480p.mp4`];
  assert.equal(modelChip(b?.spend), 'Blender · 480p');
  assert.equal(b?.spend?.credits, 0);
});
check('Alma\'s findings record: schema 1, one take\'s entry, read leniently', () => {
  const rec = { schema: 1, by: 'alma', at: '2026-11-26T10:00:00Z', takes: { take2: { summary: 'Good.', verdict: 'use', lines: [{ said: 'Eleven years.', heard: 'Eleven years.', ok: true }, { heard: 'x' }], findings: ['6 s', 3] } } };
  const f = readFindings(rec, 'take2')!;
  assert.equal(f.verdict, 'use');
  assert.equal(f.lines.length, 1, 'a line without what was said is dropped');
  assert.deepEqual(f.findings, ['6 s']);
  assert.equal(f.at, '2026-11-26T10:00:00Z');
  assert.equal(readFindings(rec, 'take1'), undefined, 'another take: none');
  assert.equal(readFindings({ ...rec, schema: 2 }, 'take2'), undefined, 'an unknown schema: none');
  assert.equal(readFindings({ schema: 1, takes: { take1: {} } }, 'take1'), undefined, 'an empty entry: none');
  assert.equal(readVerdict('Not usable'), 'reject');
  assert.equal(readVerdict('good — both lines'), 'use');
  assert.equal(readVerdict('redo'), 'fix');
  assert.equal(readVerdict('nice'), undefined);
});
check('check.json, findings.md and README.md, as the films write them', () => {
  const c = readCheck({ transcript: 'Eleven years. Every night.', missing: ['eleven years'], extra: ['every'], words_match: false, tail_ok: true, seconds: 6.04 })!;
  assert.equal(c.heard, 'Eleven years. Every night.');
  assert.equal(c.wordsMatch, false);
  assert.deepEqual(c.missing, ['eleven years']);
  assert.equal(readCheck({ gen: 'S1' }), undefined);
  const n2 = readFindingsNote('# S8 take 1: findings\n\nVerdict: good — both lines word for word.\n\n- 18.0 s, 1920x1080.\n- Lines: all word for word.\n')!;
  assert.equal(n2.verdict, 'good — both lines word for word.');
  assert.equal(n2.points.length, 2);
  const r = readReadme('# FIX-rope-S4 · S4 shot 4b\nThe user: "Hold the rope longer" …\n\nSame line, run together.\n## Later\nmore')!;
  assert.equal(r.title, 'FIX-rope-S4 · S4 shot 4b');
  assert.deepEqual(r.lines, ['The user: "Hold the rope longer" …', 'Same line, run together.']);
});
check('verdictOf: her record, else findings.md, else the card\'s first word', () => {
  const base = { folder: 'f', gen: 'G', take: 'take1' };
  assert.equal(verdictOf({ ...base, alma: { verdict: 'watch', lines: [], findings: [] }, card: { title: 't', text: ['Good: fine'] } })?.v, 'watch');
  assert.equal(verdictOf({ ...base, note: { verdict: 'good — fine', points: [] } })?.v, 'use');
  const c = verdictOf({ ...base, card: { title: 't', text: ['Not usable: she says "2026".'] } })!;
  assert.deepEqual([c.v, c.from, c.words], ['reject', 'card', 'she says "2026".']);
  assert.equal(verdictOf({ ...base, card: { title: 't', text: ['Checks running; this text gets the findings.'] } }), undefined);
  assert.equal(verdictOf(undefined), undefined);
});

// ---- decisions
check('a decision checked, kept, taken back; a hand-edited store read leniently', () => {
  assert.deepEqual(cleanDecision({ src: 'a.mp4', d: 'later' }), { src: 'a.mp4', d: 'later' });
  assert.deepEqual(cleanDecision({ src: 'a.mp4', d: null }), { src: 'a.mp4', d: null });
  assert.equal(cleanDecision({ src: 'a.mp4', d: 'maybe' }), undefined);
  assert.equal(cleanDecision({ d: 'used' }), undefined);
  const m1 = applyDecision(undefined, { src: 'a', d: 'used' }, 5);
  assert.deepEqual(m1, { a: { d: 'used', at: 5 } });
  assert.deepEqual(applyDecision(m1, { src: 'a', d: null }, 6), {});
  assert.deepEqual(readDecidedMap({ a: { d: 'used', at: 1 }, b: { d: 'nope' }, c: 3 }), { a: { d: 'used', at: 1 } });
});

// ---- what a Use does, on the sample film (fixtures: sample-takes-inbox)
check('the sample: six takes came back, the pick-up newest; Use puts FIX-cork-S2 in place 2 of S2, one clip out, one in', () => {
  const { takes } = mockShots(INBOX_SAMPLE);
  const state = leftSampleState(INBOX_SAMPLE)!;
  const cut = leftSampleCut(INBOX_SAMPLE)!.current;
  const sl = mockShotList(INBOX_SAMPLE);
  const pv = pickupView({ takes, scenes: state.scenes, gens: sl.gens, checks: sl.checks, cut });
  const l: Looked = { ready: true, since: Date.UTC(2026, 10, 10, 12), seen: new Set(), keep: new Set(), old: new Set() };
  const rows = inboxRows(pv.takes, l, {});
  assert.deepEqual(rows.map((r) => r.take.name), ['FIX-cork-S2 · take 1', 'sample take A', 'sample take A', 'sample take A variation 1', 'sample take B', 'sample take B']);
  assert.deepEqual(rows.map((r) => r.take.scene), ['S2', 'S1', 'S2', 'S3', 'S3', 'S1']);
  const landed = mockLanded(INBOX_SAMPLE);
  assert.equal(Object.keys(landed).length, 5, 'what is known of five of them; S3 take B has nothing');
  assert.equal(modelChip(landed[takeFolder(rows[5].take.src)]?.spend), 'Blender · 480p', 'the last to land, S1 take B, rendered on Blender: its chip');
  assert.equal(inboxRows(pv.takes, l, {}, { inCut: cutSrcs(cut) }).length, 6, 'none of the six is in the sample\'s cut');
  const tl = shotTimeline(cut, pv.by);
  const pick = rows[0].take;
  assert.equal(inFilmOf(tl, pick), undefined);
  const r = replaceOf(tl, pick, pv.by, takeNames(pv.takes, cut), state.scenes.map((s) => s.id), new Set());
  assert.ok(r.after, 'a change');
  assert.equal(r.in.length, 1);
  assert.equal(r.in[0].src, pick.src);
  assert.equal(r.out.length, 1, 'the clip of S2 at place 2');
  assert.match(r.out[0].src, /S2-grey-take1/);
  assert.equal(r.delta, Math.round(13.5 * 24) - r.out[0].frames, 'the film changes by the difference');
  assert.equal(inFilmOf(r.after, pick), 'in', 'after: in the film');
  // the same Use on the cut after it changes nothing
  assert.equal(replaceOf(shotTimeline(r.after!, pv.by), pick, pv.by, takeNames(pv.takes, r.after), undefined, new Set()).after, undefined);
});

// ---- the touch screen's "Ask Alma to use it": the whole ask, sent at the tap, nothing for the user to add
check('"Ask Alma to use it" names the take, its file, what it replaces and its scene and places', () => {
  const src = 'assets/films/f/generations/FIX-bell-S5/takes/take3/a.mp4';
  const title = takeTitle(tk(src, 1, { scene: 'S5', name: 'FIX bell S5 · take 3' }));
  const line = placesLine('S5', [{ place: '3' }, { place: '4' }]);
  assert.equal(askUseText(title, src, line, [{ label: 'S5 shot 3' }, { label: 'S5 shot 4' }]),
    `Put FIX-bell-S5 · take 3 (${src}) in the film in place of S5 shot 3 and S5 shot 4, as one step of the cut (S5 · places 3–4).`);
  assert.equal(askUseText(title, src, line), `Put FIX-bell-S5 · take 3 (${src}) in the film, as one step of the cut (S5 · places 3–4).`, 'nothing known to replace: no "in place of"');
  // the sample's pick-up, as the page reads it
  const { takes } = mockShots(INBOX_SAMPLE);
  const state = leftSampleState(INBOX_SAMPLE)!;
  const cut = leftSampleCut(INBOX_SAMPLE)!.current;
  const sl = mockShotList(INBOX_SAMPLE);
  const pv = pickupView({ takes, scenes: state.scenes, gens: sl.gens, checks: sl.checks, cut });
  const pick = inboxRows(pv.takes, { ready: true, since: Date.UTC(2026, 10, 10, 12), seen: new Set(), keep: new Set(), old: new Set() }, {})[0].take;
  const r = replaceOf(shotTimeline(cut, pv.by), pick, pv.by, takeNames(pv.takes, cut), state.scenes.map((s) => s.id), new Set());
  const text = askUseText(takeTitle(pick), pick.src, placesLine(pick.scene, [{ place: '2' }]), r.out);
  assert.match(text, /^Put FIX-cork-S2 · take 1 \(.+\) in the film in place of .+, as one step of the cut \(S2 · place 2\)\.$/, text);
  assert.ok(text.includes(pick.src) && text.includes(r.out[0].label), text);
});

// ---- played in the cut: the cut as the Use would leave it, from the shot before on
{
  const { takes } = mockShots(INBOX_SAMPLE);
  const state = leftSampleState(INBOX_SAMPLE)!;
  const cut = leftSampleCut(INBOX_SAMPLE)!.current;
  const sl = mockShotList(INBOX_SAMPLE);
  const pv = pickupView({ takes, scenes: state.scenes, gens: sl.gens, checks: sl.checks, cut });
  const tl = shotTimeline(cut, pv.by);
  const names = takeNames(pv.takes, cut);
  const order = state.scenes.map((s) => s.id);
  const l: Looked = { ready: true, since: Date.UTC(2026, 10, 10, 12), seen: new Set(), keep: new Set(), old: new Set() };
  const rows = inboxRows(pv.takes, l, {});
  const take = (scene: string, name: string) => rows.find((r) => r.take.scene === scene && r.take.name === name)!.take;
  const planOf = (t: TakeShots) => { const r = replaceOf(tl, t, pv.by, names, order, new Set()); return { r, p: inCutPlan(tl, t, r, inFilmOf(tl, t), pv.by) }; };
  const V = (x: typeof tl) => mainTracks(x).v!.clips;
  check('in the cut, one shot (FIX-cork-S2, longer than its place): the shot before, the take at the Use\'s in/out, the film on straight from its end', () => {
    const before = JSON.stringify(tl);
    const { r, p } = planOf(take('S2', 'FIX-cork-S2 · take 1'));
    assert.ok(p, 'it has a place');
    assert.equal(JSON.stringify(tl), before, 'the working cut is not changed: the Use is played on a copy');
    assert.equal(p.tl, r.after, 'it plays exactly the cut the Use would make');
    assert.deepEqual(p.pieces, [{ from: 928, to: 928 + 324 }]);
    assert.deepEqual([p.before?.from, p.before?.to], [615, 928], 'the whole shot before');
    assert.equal(p.start, 615);
    const next = V(p.tl).find((c) => startF(c, 24) >= p.take.to)!;
    assert.equal(startF(next, 24), p.take.to, 'the shot after starts where the take ends');
    assert.equal(p.after, true);
    assert.equal(p.end, totalF(p.tl), 'it plays on to the film\'s end');
    assert.equal(p.end, totalF(tl) + r.delta);
    // the other tracks: as the Use moves them, by the take's difference after it, untouched before it
    const a2 = (x: typeof tl) => x.tracks.find((t) => t.id === 'A2')!.clips;
    a2(tl).forEach((c, i) => { const d = startF(c, 24) >= p.take.to - r.delta ? r.delta : 0; assert.equal(startF(a2(p.tl)[i], 24), startF(c, 24) + d); });
    const own = p.tl.tracks.find((t) => t.id === 'A1')!.clips.find((c) => c.src === take('S2', 'FIX-cork-S2 · take 1').src)!;
    assert.deepEqual([startF(own, 24), endF(own, 24)], [928, 928 + 324], 'the take\'s own sound under the take');
    assert.deepEqual([partAt(p, 615), partAt(p, 928), partAt(p, p.take.to)], ['before', 'take', 'after']);
  });
  check('in the cut, several shots and longer (S2 take A, 4.8 s longer): before the first, the pieces, on from the last', () => {
    const { r, p } = planOf(take('S2', 'sample take A'));
    assert.ok(p && r.delta > 0);
    assert.equal(p.pieces.length, 5);
    assert.deepEqual(p.take, { from: 615, to: 1216 });
    assert.ok(p.before && p.before.to <= p.take.from, 'the shot before the first one');
    const next = V(p.tl).find((c) => startF(c, 24) >= p.take.to)!;
    assert.equal(startF(next, 24), p.take.to, 'the film on straight from where the longer take ends');
  });
  check('in the cut, the film\'s first shot: nothing before, it starts on the take', () => {
    const { p } = planOf(take('S1', 'sample take A'));
    assert.ok(p);
    assert.equal(p.before, undefined);
    assert.equal(p.start, 0);
    assert.equal(p.start, p.take.from);
    assert.equal(partAt(p, 0), 'take');
  });
  check('in the cut, the film\'s last shot: nothing after, it ends with the take', () => {
    const last = V(tl)[V(tl).length - 1];
    const t: TakeShots = { src: last.src!, scene: 'S3', name: 'grey 1', seconds: last.out - last.in, cuts: [], state: 'ready' };
    const p = inCutPlan(tl, t, undefined, 'in', pv.by)!;
    assert.ok(p, 'in the film already: plays in the cut as it is');
    assert.equal(p.tl, tl);
    assert.equal(p.after, false);
    assert.equal(p.end, p.take.to);
    assert.equal(p.take.to, endF(last, 24));
    assert.equal(p.before?.to, startF(last, 24));
    assert.equal(partAt(p, p.take.to), 'take', 'at the end and past it: never "the film after"');
    assert.equal(partAt(p, p.take.to - 1), 'take');
  });
  check('no place in the cut: no plan, it plays alone (its picture and its own sound)', () => {
    const t: TakeShots = { src: 'g/FIX-x-S99/takes/take1/x.mp4', scene: 'S99', name: 'take 1', seconds: 5, cuts: [], state: 'ready' };
    const r = replaceOf(tl, t, pv.by, names, order, new Set());
    assert.equal(r.after, undefined);
    assert.equal(inCutPlan(tl, t, r, undefined, pv.by), undefined);
    assert.equal(inCutPlan(undefined, t, undefined, undefined, pv.by), undefined, 'the cut not read yet: none either');
    const a = aloneTimeline(t, 24, 1280, 720);
    assert.deepEqual(a.tracks.map((x) => [x.id, x.clips[0].src, x.clips[0].out]), [['V1', t.src, 5], ['A1', t.src, 5]]);
    assert.equal(totalF(a), 120);
  });
  check('the shot before keeps a place split in two together; the bar maps frames both ways', () => {
    const fake = { ...tl, tracks: tl.tracks.map((x) => x.id === 'V1' ? { ...x, clips: [
      { id: 'p1', src: 'assets/films/f/generations/S2/takes/take1/a.mp4', in: 0, out: 2, at: 0, scene: 'S2' },
      { id: 'p2', src: 'assets/films/f/generations/S2/takes/take1/a.mp4', in: 2, out: 3, at: 2, scene: 'S2' },
    ] } : x) };
    assert.deepEqual([shotBefore(fake, 72, new Map())?.from, shotBefore(fake, 72, new Map())?.to], [48, 72], 'its shot not known: the last clip alone');
    const by = new Map([[fake.tracks.find((x) => x.id === 'V1')!.clips[0].src!, { src: 'a', scene: 'S2', name: 'take 1', seconds: 3, cuts: [], state: 'ready' as const }]]);
    assert.deepEqual([shotBefore(fake, 72, by)?.from, shotBefore(fake, 72, by)?.to], [0, 72], 'two pieces of one place: the whole shot');
    const { p } = planOf(take('S2', 'FIX-cork-S2 · take 1'));
    const s = barScale(p!);
    assert.equal(xOf(s, p!.start), 0);
    assert.equal(xOf(s, p!.end), 1);
    for (const f of [p!.start, p!.take.from, p!.take.from + 100, p!.take.to, p!.end]) assert.ok(Math.abs(fOf(s, xOf(s, f)) - f) <= 1, `frame ${f}`);
    assert.ok(xOf(s, p!.take.to) - xOf(s, p!.take.from) > 0.2, 'the take is never a sliver of the bar');
  });
}

console.log(`\n${n} passed`);
