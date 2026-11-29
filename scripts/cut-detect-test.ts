// npm run cutdetect:test
// A take's cuts checked against its plan (server/edit/cutChoose.ts, takePlan.ts, shots.ts, edit/shotCount.ts).
// On the per-frame measures of six takes (scripts/fixtures/cut-scores.json, no video): the hard cuts are the old
// reading's; a take short of its plan gets the missed cut (film A S1 take 2 at 2.24 s, film B S4 take 1's blur
// at 19.36 s, S2 take 2's dissolve at 20.4 s), good takes keep their cuts, a frame that is no cut stays out when the
// count fits. Dissolves on drawn frames: a cross-fade is one, a light coming up, a hard cut and a pan are not. The plan
// read from a prompt, a shots file and a stands record. The mark and what Alma is told. And on a small film made here
// (ffmpeg draws its takes in a temporary folder): hand corrections win, no plan is today's reading, a short take is
// marked and Alma is told once.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { chooseCuts, dissolves, hardCuts, missingAt, softCuts, type Added, type FrameScores, type TakePlan } from '../src/server/edit/cutChoose';
import { promptPlan, readTakePlan, shotsFilePlan } from '../src/server/edit/takePlan';
import { filmShots, readAgain } from '../src/server/edit/shots';
import { COUNT_LINE, countNote, countTitle, countWords, shotCount } from '../src/components/edit/shotCount';
import { accountLinesFromPrompt } from '../src/server/claude/accounts';
import { FFMPEG } from '../src/server/edit/probe';
import fixture from './fixtures/cut-scores.json';

let bad = 0, n = 0;
const ok = (name: string, cond: boolean, got?: unknown): void => { n++; if (!cond) { bad++; console.error(`✗ ${name}${got === undefined ? '' : `: ${JSON.stringify(got)}`}`); } };
const near = (a: number[], b: number[], tol = 0.045) => a.length === b.length && a.every((x, i) => Math.abs(x - b[i]) <= tol);

interface Fx { film: string; rel: string; plan: TakePlan | null; stored: number[]; hand: number[] | null; frames: { start: number; step: number; n: number }; s: number[]; diffs: number[]; dissolves: Added[] }
const takes = fixture.takes as unknown as Fx[];
const fx = (part: string) => takes.find((t) => `${t.film}/${t.rel}`.includes(part))!;
const scores = (t: Fx): FrameScores => ({ t: Array.from({ length: t.frames.n }, (_, i) => Math.round((t.frames.start + i * t.frames.step) * 1e6) / 1e6), s: t.s });
const end = (t: Fx) => t.frames.start + t.frames.step * t.frames.n;
const choose = (t: Fx, plan: TakePlan | null = t.plan) => chooseCuts({ scores: scores(t), soft: { diffs: t.diffs, dissolves: t.dissolves }, plan: plan ?? undefined, seconds: end(t) });

// ---- the hard cuts are the old reading's, on every take
for (const t of takes) ok(`hard cuts as stored: ${t.rel}`, near(hardCuts(scores(t), end(t)), t.stored, 0.001), { got: hardCuts(scores(t), end(t)), stored: t.stored });

// ---- no plan: exactly the hard cuts
for (const t of takes) ok(`no plan, the hard cuts alone: ${t.rel}`, near(choose(t, null).cuts, t.stored, 0.001));

// ---- film A S1 take 2: 7 found, 8 planned; the cut at 2.24 s (a soft change over 2.24-2.32 s) is found, on its middle frame
{
  const t = fx('film-a/generations/S1/takes/take2');
  const c = choose(t);
  ok('film A S1 take 2: 8 shots', c.cuts.length + 1 === 8, c.cuts);
  ok('film A S1 take 2: the added cut is the soft one at 2.28 s (the middle of 2.24-2.32)', c.added.length === 1 && c.added[0].kind === 'soft' && Math.abs(c.added[0].t - 2.28) < 0.001, c.added);
  ok('film A S1 take 2: as Alma corrected it, within a frame', near(c.cuts, t.hand!), c.cuts);
}
// ---- film B S4 take 1: the blur at 19.32-19.40 s splits at about 19.36 s
{
  const t = fx('S4/takes/take1');
  const c = choose(t);
  ok('film B S4 take 1: 6 shots', c.cuts.length + 1 === 6, c.cuts);
  ok('film B S4 take 1: split at about 19.36 s', c.added.length === 1 && Math.abs(c.added[0].t - 19.36) < 0.03, c.added);
  ok('film B S4 take 1: as the hand correction, within a frame', near(c.cuts, t.hand!), c.cuts);
}
// ---- film B S2 take 2: a dissolve of about a second, scored under 0.01 a frame, splits on its middle
{
  const t = fx('S2/takes/take2');
  const c = choose(t);
  ok('film B S2 take 2: 7 shots', c.cuts.length + 1 === 7, c.cuts);
  ok('film B S2 take 2: the dissolve at 20.4 s', c.added.length === 1 && c.added[0].kind === 'dissolve' && Math.abs(c.added[0].t - 20.4167) < 0.05, c.added);
  ok('film B S2 take 2: the soft frame one frame before the cut at 17.2 s is not added', !c.cuts.some((x) => Math.abs(x - 17.12) < 0.01), c.cuts);
}
// ---- good takes keep their cuts, plan or not
for (const p of ['film-c/generations/S3/takes/take1', 'film-b/generations/S19/takes/take2']) {
  const t = fx(p);
  const c = choose(t);
  ok(`good take keeps its cuts: ${t.rel}`, near(c.cuts, t.stored, 0.001) && !c.added.length, c);
  ok(`good take, no mark: ${t.rel}`, !shotCount(c.cuts, t.plan ?? undefined));
}
// ---- a frame that is no cut (FIX-step-S11 take 2, 0.147 at 2.000 s) is a candidate, and stays out when the count fits
{
  const t = fx('FIX-step-S11');
  ok('FIX-step-S11: the jump at 2.000 s scores as a soft candidate', softCuts(scores(t), t.diffs).some((x) => Math.abs(x.t - 2) < 0.01));
  ok('FIX-step-S11: one shot planned, none added', choose(t).cuts.length === 0, choose(t).cuts);
}
// ---- more shots than planned keep every cut, and are marked
{
  const t = fx('film-a/generations/S1/takes/take2');
  const c = choose(t, { shots: 6, from: 'the prompt it was sent with' });
  ok('more found than planned: the cuts stay', near(c.cuts, t.stored, 0.001));
  const m = shotCount(c.cuts, { shots: 6, from: 'the prompt it was sent with' });
  ok('more found than planned: marked', m?.found === 7 && m.planned === 6, m);
}
// ---- the fill stops at the plan, and adds no more than it has; still short: marked
{
  const t = fx('film-a/generations/S1/takes/take2');
  const c = choose(t, { shots: 12, from: 'x' });
  ok('a plan of 12: only the candidates there are', c.cuts.length + 1 < 12 && c.cuts.length + 1 >= 8, c.cuts.length + 1);
  ok('a plan of 12: still marked', shotCount(c.cuts, { shots: 12, from: 'x' })?.found === c.cuts.length + 1);
}

// ---- candidates near where the plan expects its missing cut come first
{
  const N = 250, step = 0.04;
  const sc: FrameScores = { t: Array.from({ length: N }, (_, i) => +(i * step).toFixed(2)), s: new Array(N).fill(0.001) };
  sc.s[50] = 0.6; sc.s[100] = 0.6;                  // hard cuts at 2 and 4 s
  sc.s[150] = 0.16; sc.s[220] = 0.17;               // two soft candidates, at 6 and 8.8 s
  const c = chooseCuts({ scores: sc, plan: { shots: 4, cuts: [2, 4, 6.2], from: 'x' }, seconds: 10 });
  ok('the soft cut nearer the planned one wins, though weaker', near(c.cuts, [2, 4, 6], 0.001), c.cuts);
  const d = chooseCuts({ scores: sc, plan: { shots: 4, from: 'x' }, seconds: 10 });
  ok('no planned times: the stronger', near(d.cuts, [2, 4, 8.8], 0.001), d.cuts);
  ok('missingAt: the planned cut no found cut answers', near(missingAt([2, 4], { shots: 4, cuts: [2.3, 4.1, 6.2], from: 'x' }), [6.2]));
  ok('missingAt: planned times stretched to the take', near(missingAt([], { shots: 2, cuts: [5], seconds: 10, from: 'x' }, 20), [10]));
  sc.s[60] = 0.2;                                    // 0.4 s from the hard cut at 2 s: too near, never added
  const e = chooseCuts({ scores: sc, plan: { shots: 6, from: 'x' }, seconds: 10 });
  ok('no cut nearer than 0.4 s to another', !e.cuts.includes(2.4), e.cuts);
}

// ---- dissolves on drawn frames
{
  const W = 32, H = 56, PX = W * H;
  let seed = 7;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const img = () => Array.from({ length: PX }, () => Math.floor(rnd() * 200) + 20);
  const smooth = (a: number[]) => a.map((_, k) => { const x = k % W, y = Math.floor(k / W); let s = 0, c = 0; for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) { const xx = x + dx, yy = y + dy; if (xx >= 0 && xx < W && yy >= 0 && yy < H) { s += a[yy * W + xx]; c++; } } return s / c; });
  const A = smooth(img()), B = smooth(img());
  const film = (f: (i: number) => number[], len = 100) => { const d = new Uint8Array(len * PX); for (let i = 0; i < len; i++) d.set(f(i).map((v) => Math.max(0, Math.min(255, Math.round(v)))), i * PX); return { tiny: { w: W, h: H, data: d }, t: Array.from({ length: len }, (_, i) => i * 0.04) }; };
  const mix = (i: number, a0: number, a1: number) => { const k = Math.max(0, Math.min(1, (i - a0) / (a1 - a0))); return A.map((v, j) => v * (1 - k) + B[j] * k); };
  const x = film((i) => mix(i, 40, 60));
  const dx = dissolves(x.tiny, x.t);
  ok('a cross-fade over 20 frames is one dissolve', dx.length === 1, dx);
  ok('it stands on its middle frame (2.0 s)', dx.length === 1 && Math.abs(dx[0].t - 2.0) <= 0.08, dx);
  const light = film((i) => A.map((v) => v * (0.7 + 0.006 * Math.max(0, Math.min(50, i - 25)))));
  ok('a light coming up in one shot is no dissolve', dissolves(light.tiny, light.t).length === 0, dissolves(light.tiny, light.t));
  const cut = film((i) => (i < 50 ? A : B));
  ok('a hard cut is no dissolve', dissolves(cut.tiny, cut.t).length === 0, dissolves(cut.tiny, cut.t));
  const pan = film((i) => A.map((_, k) => { const xx = (k % W + Math.floor(i / 3)) % W; return A[Math.floor(k / W) * W + xx]; }));
  ok('a pan is no dissolve', dissolves(pan.tiny, pan.t).length === 0, dissolves(pan.tiny, pan.t));
}

// ---- the plan, read
{
  ok('prompt: numbered SHOT headings, once each', promptPlan('SCENE\nSHOT 1: A\nx\nSHOT 2: B\nSHOT 4A: C\nSHOT 4B (CAM)\nSHOT 2 again\n')?.shots === 4);
  ok('prompt: a pick-up\'s unnumbered heading is one shot, with its length', JSON.stringify(promptPlan('SHOT (one shot, 5 s): a close-up')) === '{"shots":1,"lengths":[5]}');
  ok('prompt: every heading\'s length', JSON.stringify(promptPlan('SHOT 1 (4 s), down\nSHOT 2 (2.5 s), up\n')) === '{"shots":2,"lengths":[4,2.5]}');
  ok('prompt: a heading inside a line is not one', promptPlan('see SHOT 3 below\nSHOT 1: A\n')?.shots === 1);
  ok('prompt: none', promptPlan('no shots here') === undefined);
  ok('shots file: shots, planned cuts, length', JSON.stringify(shotsFilePlan({ shots: [{ id: '1', t0: 0, t1: 2.6 }, { id: '2', t0: 2.6, t1: 9.2 }, { id: '3', t0: 9.2, t1: 12 }] })) === '{"shots":3,"cuts":[2.6,9.2],"seconds":12}');
  ok('shots file: without times, the count alone', JSON.stringify(shotsFilePlan({ shots: [{ id: '1' }, { id: '2' }] })) === '{"shots":2}');
}

// ---- the mark and what Alma is told
{
  const c = shotCount([6.72, 8.72, 11.04, 14.48, 16.48, 22.48], { shots: 8, from: 'the prompt it was sent with' })!;
  ok('the mark: 7 shots found, 8 planned', countWords(c) === '7 shots found, 8 planned', countWords(c));
  ok('one shot: "1 shot found, 2 planned"', countWords(shotCount([], { shots: 2, from: 'x' })!) === '1 shot found, 2 planned');
  ok('the count fits: no mark', shotCount([1, 2], { shots: 3, from: 'x' }) === undefined);
  ok('no plan: no mark', shotCount([1, 2], undefined) === undefined);
  ok('the tooltip says where the plan is from and what to do', /the prompt it was sent with plans 8/.test(countTitle(c)) && /cuts\.json/.test(countTitle(c)));
  const { line, note } = countNote('S1 · take 2', 'generations/S1/takes/take2/S1-take2-480p.mp4', c);
  ok('Alma\'s line', line === 'S1 · take 2 · 7 shots found, 8 planned', line);
  ok('Alma\'s note names the file, the counts and cuts.json', note.startsWith(`${line}\n`) && /generations\/S1\/takes\/take2\/S1-take2-480p\.mp4/.test(note) && /write cuts\.json in its folder/.test(note) && /plans 8/.test(note), note);
  ok('the thread knows the line again', COUNT_LINE.test(line));
  ok('…from a stored message\'s note', JSON.stringify(accountLinesFromPrompt(`<harness-note>${note}</harness-note>\n\nhello`)) === JSON.stringify([line]), accountLinesFromPrompt(`<harness-note>${note}</harness-note>`));
  const more = countNote('S7 · take 1', 'x.mp4', { found: 5, planned: 4, from: 'x' });
  ok('more than planned: every cut kept, said so', /Every cut found is kept/.test(more.note));
}

// ---- read again once
{
  const plan: TakePlan = { shots: 8, from: 'x' };
  const k = (cuts: number[], v?: number, planned?: number) => ({ size: 1, mtime: 1, cuts, ...(v ? { v } : {}), ...(planned ? { planned } : {}) });
  ok('stored by the earlier reading and short of its plan: read again', readAgain(k([1, 2, 3, 4, 5, 6]), plan));
  ok('read with the soft cuts for this plan: not again', !readAgain(k([1, 2, 3, 4, 5, 6], 2, 8), plan));
  ok('read with the soft cuts for another plan: again', readAgain(k([1, 2, 3, 4, 5, 6], 2, 7), plan));
  ok('as many as planned: never', !readAgain(k([1, 2, 3, 4, 5, 6, 7]), plan));
  ok('more than planned: never', !readAgain(k([1, 2, 3, 4, 5, 6, 7, 8]), plan));
  ok('no plan: never', !readAgain(k([1]), undefined));
}

// ---- a small film made here: hand corrections win, no plan is today's, a short take is marked and Alma is told
(async () => {
  const dir = mkdtempSync(path.join(os.tmpdir(), 'cutfilm-'));
  try {
    const film = path.join(dir, 'films', 'cut-test');
    // a take of three shots: grey, a different grey (a cut too soft for 0.25), then a hard cut to a bright pattern
    const take = (gen: string, k: number, opts: { sent?: number; hand?: number[] }) => {
      const td = path.join(film, 'generations', gen, 'takes', `take${k}`);
      mkdirSync(td, { recursive: true });
      const f = path.join(td, `${gen}-take${k}-480p.mp4`);
      execFileSync(FFMPEG, ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x606060:s=180x320:r=25:d=2', '-f', 'lavfi', '-i', 'color=c=0x707070:s=180x320:r=25:d=2', '-f', 'lavfi', '-i', 'testsrc=s=180x320:r=25:d=2',
        '-filter_complex', '[0][1][2]concat=n=3:v=1:a=0', '-pix_fmt', 'yuv420p', f]);
      if (opts.sent) writeFileSync(path.join(td, `${gen}-take${k}-sent.json`), JSON.stringify({ prompt: { text: Array.from({ length: opts.sent }, (_, i) => `SHOT ${i + 1}: part ${i + 1}`).join('\n') } }));
      if (opts.hand) writeFileSync(path.join(td, 'cuts.json'), JSON.stringify({ cuts: opts.hand }));
      return f;
    };
    take('S1', 1, { sent: 4 });                       // planned 4: the take has 3 at best, marked
    take('S1', 2, { sent: 4, hand: [2, 4] });          // its cuts by hand: they win, no mark
    take('S2', 1, {});                                  // no plan: today's reading
    mkdirSync(path.join(film, 'harness'), { recursive: true });
    const target = { slug: `cut-test-${process.pid}`, repo: dir, dir: film, title: 'Cut test', show: (a: string) => `assets/films/cut-test/${path.relative(film, a)}` } as Parameters<typeof filmShots>[0];
    ok('the plan of a take from its sent prompt', (await readTakePlan(film, path.join(film, 'generations/S1/takes/take1/S1-take1-480p.mp4')))?.shots === 4);
    let done!: () => void;
    const finished = new Promise<void>((r) => { done = r; });
    const first = await filmShots(target, () => done());
    ok('every take waits for its first reading', first.waiting === 3, first.waiting);
    await finished;
    const { takes: got } = await filmShots(target);
    const by = (s: string) => got.find((t) => t.src.includes(s))!;
    const t1 = by('S1/takes/take1'), t2 = by('S1/takes/take2'), t3 = by('S2/takes/take1');
    ok('short of its plan: marked', t1.count?.planned === 4 && t1.count.found === (t1.cuts?.length ?? 0) + 1, t1);
    ok('hand corrections win: its cuts', JSON.stringify(t2.cuts) === '[2,4]', t2.cuts);
    ok('hand corrections win: no mark', !t2.count, t2.count);
    ok('no plan: no mark, the hard cuts', !t3.count && t3.cuts?.length === 1 && Math.abs(t3.cuts[0] - 4) < 0.05, t3);
    const { getAlma } = await import('../src/server/claude/process');
    const told = (getAlma(target.slug) as unknown as { harnessNotes: string[] }).harnessNotes;
    ok('Alma is told once, of the short take only', told.length === 1 && told[0].startsWith('S1 · take 1 · '), told);
    // listed again: nothing more is read or told
    const again = await filmShots(target);
    ok('listed again: nothing waits', again.waiting === 0, again.waiting);
    ok('listed again: Alma is not told twice', (getAlma(target.slug) as unknown as { harnessNotes: string[] }).harnessNotes.length === 1);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
  console.log(bad ? `${bad} of ${n} checks failed` : `all ${n} checks passed`);
  process.exit(bad ? 1 : 0);
})();
