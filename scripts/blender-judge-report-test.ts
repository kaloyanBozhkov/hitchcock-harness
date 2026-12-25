// npx tsx scripts/blender-judge-report-test.ts
// A judged Blender take, from the tool to the page (#155). First studio/tools/blender/test_judge_report.py with the studio's
// Python: the fault list, what is refused, the grade. Then the two reports it is held to (fixtures/judge-report/) as the app
// reads them from a film's qc/, whole sentences for each state of a scene: no take, not looked at, each grade, a newer take than the
// one judged, an older one judged later, a report that can't be read, the judge at work; the panel's own markup for each grade;
// and an older report, which reads and shows as before.
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createElement, type ComponentProps, type ReactElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { faultBadge, faultCount, judging, lookAsk, lookedAt, lookFirst, lookFooter, lookNext, lookOf, lookRequest, looksTogether, onTake, partWords, runningWords } from '../src/components/lib/judge';
import { markOf, qcSpec, qcStatus } from '../src/components/lib/qc';
import { UIProvider } from '../src/components/data/ui';
import { JudgeView } from '../src/components/qc/JudgePanel';
import { targetMark, targetStatus, type QCTarget } from '../src/components/qc/QCPanel';
import { qcTargets, sceneCheck } from '../src/components/qc/targets';
import { CheckPanel, QCChip } from '../src/components/shell/QCChip';
import { fromWire, toWire } from '../src/lib/stateWire';
import { readQC } from '../src/server/films/read/qc';
import type { FilmCtx } from '../src/server/films/util';
import type { FilmState, QCReport, TaskCard } from '../src/server/types';

const STUDIO = path.resolve('studio');
const FIXTURES = path.join(STUDIO, 'tools', 'blender', 'fixtures', 'judge-report');
let bad = 0;
const ok = (what: string, cond: boolean, got?: unknown): void => { console.log(`${cond ? 'ok' : 'FAIL'} · ${what}${cond || got === undefined ? '' : `: ${JSON.stringify(got).slice(0, 500)}`}`); if (!cond) bad++; };

async function main(): Promise<void> {
  const { pythonBin } = await import('../src/server/config');
  const r = spawnSync(pythonBin(), [path.join(STUDIO, 'tools', 'blender', 'test_judge_report.py'), '-v'], { cwd: STUDIO, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8' });
  const out = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  for (const m of out.matchAll(/^(test_\S+) \(.*?\) \.\.\. (.+)$/gm)) console.log(`${m[2] === 'ok' ? 'ok' : 'FAIL'} · ${m[1]}`);
  if (r.status !== 0) { console.log(out.slice(-4000)); throw new Error(`test_judge_report.py failed (exit ${r.status})`); }

  const dir = mkdtempSync(path.join(os.tmpdir(), 'judge-report-'));
  try {
    mkdirSync(path.join(dir, 'qc'));
    const warned: string[] = [];
    const ctx = { dir, warn: { add: (f: string, w: string) => { warned.push(`${f}: ${w}`); } } } as unknown as FilmCtx;
    // the scene's takes as they land, one after the other, and what its check says each time
    const scene = (id: string, takes: number[], more: object[] = []) => ({ id, takes: [...takes.map((n) => ({ id: `take${n}`, kind: 'take', path: `x${n}.mp4` })), ...more], promptVersions: [] });
    const state = async (...scenes: object[]): Promise<FilmState> => fromWire(JSON.parse(JSON.stringify(toWire({ updatedAt: 'x', video: { backend: 'blender', scenes: { S9: { backend: 'higgsfield' } } }, scenes, qc: (await readQC(ctx, (id) => id !== 'S9')) ?? {} } as unknown as FilmState))) as FilmState);
    const at = async (takes: number[], more: object[] = []) => { const s = await state(scene('S1', takes, more)); return { t: qcTargets(s, 'take')[0], s }; };
    const says = (t: QCTarget, running?: number) => [t.label, targetStatus(t), lookFirst(t.look!) ?? '', lookAsk(t.look!, running) ?? '', lookFooter(t.look!)].join(' | ');
    const put = (n: number, change: Partial<QCReport> | string, from = 'take-S1-r1.json') => writeFileSync(path.join(dir, 'qc', `take-S1-r${n}.json`), typeof change === 'string' ? change : JSON.stringify({ ...(JSON.parse(readFileSync(path.join(FIXTURES, from), 'utf8')) as QCReport), round: n, ...change }));
    const FIRST = 'Alma’s judge can check this take for the faults on the studio’s list. It costs no credits and changes nothing.';
    const COSTS = 'A look costs no credits and changes nothing.';

    let t = (await at([])).t;
    ok('no take yet', says(t) === `S1 take check | waits for the first take | Alma’s judge looks at finished takes. There is none yet. |  | `, says(t));
    t = (await at([1], [{ id: 'take2', kind: 'take', stopped: 'failed' }])).t;
    ok('a take nobody looked at (a failed one is no newer take)', says(t) === `S1 take 1 | not looked at yet | Not looked at yet. ${FIRST} | Ask Alma to look at it | `, says(t));
    ok('…while the judge looks: no second button', says(t, 1).endsWith('nothing. |  | '), says(t, 1));
    ok('…the words for Alma', lookRequest('/r/qc-critic.md', t.look!) === 'Look at S1 take 1 with the judge: the part “A Blender take” of the recipe at /r/qc-critic.md.', lookRequest('/r', t.look!));

    put(1, {});
    let now = await at([1]); t = now.t;
    ok('really bad', says(t) === 'S1 take 1 | really bad |  |  | Nothing changes until you say so.', says(t));
    ok('…its small line', `${lookOf(t.look!.report!)} · ${faultCount(t.look!.report!)}` === 'look 1 of 3 · 2 faults', faultCount(t.look!.report!));
    ok('…each fault with how bad it is', t.look!.report!.misses.map((m) => `${faultBadge(m)}/${partWords(m)}`).join() === 'really bad/movement,small/framing', t.look!.report!.misses);
    ok('…under its take on the page', onTake(t.look, 'take1') === 'The judge found 2 faults' && onTake(t.look, 'FIX-a-S1 · take 1') === undefined, onTake(t.look, 'take1'));

    // a newer take has landed: the old grade is never the scene's
    t = (await at([1, 2])).t;
    ok('an older take’s grade doesn’t stand for the newest', says(t) === `S1 take 2 | not looked at yet | Take 2 hasn’t been looked at yet. Below is what the judge said about take 1. | Ask Alma to look at take 2 | ${COSTS}`, says(t));
    ok('…nor on the page', onTake(t.look, 'take2') === 'The judge hasn’t looked at this take yet' && onTake(t.look, 'take1') === 'The judge found 2 faults', onTake(t.look, 'take2'));
    ok('…nor among the scenes', looksTogether([t.look!]) === 'none looked at yet' && !lookedAt(t.look), looksTogether([t.look!]));

    put(2, {}, 'take-S1-r2.json');
    now = await at([1, 2]); t = now.t;
    ok('small things, after a redo', says(t) === 'S1 take 2 | small things |  |  | Nothing changes until you say so.' && lookOf(t.look!.report!) === 'look 2 of 3' && faultCount(t.look!.report!) === '1 fault · 1 fixed since the last take', [says(t), faultCount(t.look!.report!)]);
    ok('…the fixed one says where, and every fault has its answer', faultBadge(t.look!.report!.misses[1]) === 'S1 take 2' && t.look!.report!.answers?.length === 5 && t.look!.report!.answers[0].name === 'Nobody moves', t.look!.report!.misses[1]);
    ok('…sent whole: the last look at each take', now.s.qc!['take-S1'].history.map((h) => h.answers?.length ?? 0).join() === '5,5', now.s.qc!['take-S1'].history.map((h) => h.answers?.length));
    ok('…one it couldn’t check this time', faultBadge({ ...t.look!.report!.misses[0], severity: undefined, unchecked: true }) === 'not checked this time' && partWords({ ...t.look!.report!.misses[0], part: 'the owner' }) === 'yours to decide');

    put(4, { take: 4, label: 'S1 take 4', grade: 'fine', score: 9.5, misses: [], redo: 0 });
    now = await at([1, 2, 4]); t = now.t;
    ok('fine, on a take the user asked for: look 1 again', says(t) === 'S1 take 4 | fine |  |  | Nothing to do. Use this take if you like it.' && lookOf(t.look!.report!) === 'look 1 of 3' && faultCount(t.look!.report!) === 'No faults found' && onTake(t.look, 'take4') === 'The judge found no faults', says(t));
    ok('…never more than three looks', lookOf({ ...t.look!.report!, redo: 7 }) === 'look 3 of 3');
    // the older take looked at once more, in a newer file: part of the record, never the verdict
    put(5, { take: 1, label: 'S1 take 1' });
    now = await at([1, 2, 4]); t = now.t;
    ok('an older take looked at later is not the verdict', says(t).startsWith('S1 take 4 | fine') && now.s.qc!['take-S1'].history.map((h) => `${h.take}/${h.round}`).join() === '1/1,1/5,2/2,4/4', now.s.qc!['take-S1'].history.map((h) => [h.take, h.round]));
    // the newest report can't be read
    put(6, '{"stage": "take", "gra');
    t = (await at([1, 2, 4])).t;
    ok('a report that can’t be read is said, and no older grade stands for it', says(t) === `S1 take 4 | the report can’t be read | The newest report can’t be read (qc/take-S1-r6.json). Below is what the judge said about take 4. | Ask Alma to look again | ${COSTS}` && warned.some((w) => w.startsWith('qc/take-S1-r6.json')), [says(t), warned]);
    put(4, { take: 4, label: 'S1 take 4' });
    ok('…and what the one before it found is still there', (await at([1, 2, 4])).t.look!.report!.misses.length === 2 && (await at([1, 2, 4])).t.look!.report!.answers?.length === 5);
    put(4, { take: 4, label: 'S1 take 4', grade: 'fine', score: 9.5, misses: [], redo: 0 });
    rmSync(path.join(dir, 'qc', 'take-S1-r6.json'));
    t = (await at([1, 2, 4])).t;

    // only a report about the newest take is the scene's: the judged take can be gone, and the newest looked at in an older file
    t = (await at([1, 2])).t;
    ok('a judged take that is gone', says(t) === 'S1 take 2 | small things |  |  | Nothing changes until you say so.', says(t));
    t = (await at([1, 2, 3])).t;
    ok('…and nobody looked at the newest', says(t) === `S1 take 3 | not looked at yet | Take 3 hasn’t been looked at yet. Below is what the judge said about take 4, which is no longer here. | Ask Alma to look at take 3 | ${COSTS}` && targetMark(t) === '·', says(t));
    t = (await at([])).t;
    ok('…and no take is left', says(t) === `S1 take check | waits for the first take | There is no finished take now. Below is what the judge said about take 4, which is no longer here. |  | ${COSTS}`, says(t));
    t = (await at([1, 2, 4])).t;

    // several scenes, one of them on Higgsfield
    const film = qcTargets(await state(scene('S1', [1, 2, 4]), scene('S2', [1]), scene('S9', [1])), 'take');
    ok('several scenes in a line', looksTogether([film[0].look!, film[1].look!]) === '1 of 2 looked at · worst: S1 take 4, fine' && markOf(film[0].entry!.latest) === 'fine', looksTogether([film[0].look!, film[1].look!]));
    ok('a scene on Higgsfield keeps its take check', film[2].look === undefined && film[2].label === 'S9 take check' && targetStatus(film[2]) === 'not run', film[2]);

    // a Higgsfield take reads as it always did, also when its newest report can't be read
    writeFileSync(path.join(dir, 'qc', 'take-S9-r1.json'), JSON.stringify({ score: 7.4, misses: [{ id: 'm1', category: 'lines', finding: 'Late.', fix: 'Trim.', open: true }] }));
    writeFileSync(path.join(dir, 'qc', 'take-S9-r2.json'), '{"sco');
    const nine = qcTargets(await state(scene('S9', [1])), 'take')[0];
    ok('a Higgsfield take’s broken report is passed over', targetStatus(nine) === '7.4 · round 1 of 3' && nine.entry!.history.length === 1 && targetMark(nine) === '7.4', targetStatus(nine));
    rmSync(path.join(dir, 'qc', 'take-S9-r1.json'));
    ok('…and alone it is none', targetStatus(qcTargets(await state(scene('S9', [1])), 'take')[0]) === 'not run');

    // the scene page: what the review cards say comes in only where the judge doesn't look
    const cards = [{ category: 'prop', text: 'A cup too many.' }], both = await state(scene('S1', [1, 2, 4]), scene('S8', [1]), scene('S9', [1]));
    ok('the review cards never go before the judge', both.scenes.map((sc) => sceneCheck(both, sc, cards).source ?? targetStatus(sceneCheck(both, sc, cards))).join() === 'fine,not looked at yet,the review cards', both.scenes.map((sc) => sceneCheck(both, sc, cards).source));

    // whose judge is at work: only a task that names a take of this scene
    const task = (title: string, st = 'running') => ({ title, state: st }) as TaskCard;
    ok('the judge at work, from its name', judging([task('Alma › qc · S1 previz'), task('Alma › qc · S10 take 7'), task('Alma › fix · S1 take 5'), task('Alma › qc · S1 take 3', 'done'), task('Alma › qc · S1 take 2')], 'S1') === 2 && judging([task('Alma › qc · S1 take 12 again')], 'S1') === 12 && judging([task('Alma › qc · S1 previz')], 'S1') === undefined && runningWords(2) === 'Alma’s judge is looking at take 2 now.');

    const next = (misses: number, words = '') => lookNext({ ...t.look!.report!, next: words, misses: (JSON.parse(readFileSync(path.join(FIXTURES, 'take-S1-r1.json'), 'utf8')) as QCReport).misses.slice(0, misses) });
    ok('what comes next, for a report that says nothing', next(1) === 'Tell Alma what you want changed.' && next(0) === 'Nothing to change.' && next(1, 'Next: a gesture.') === 'a gesture.', [next(1), next(0)]);

    // the panel itself, for each grade: the words above, the grade before what comes next, and nothing that happens by itself
    const html = (el: ReactElement): string => renderToStaticMarkup(createElement(UIProvider, { film: 'x' } as ComponentProps<typeof UIProvider>, el));
    const page = (x: QCTarget, running?: number): string => html(createElement(JudgeView, { spec: qcSpec('take'), t: x, look: x.look!, running }));
    for (const [grade, misses] of [['really bad', 2], ['small things', 2], ['fine', 0]] as const) {
      const report = { ...t.look!.report!, grade, misses: (JSON.parse(readFileSync(path.join(FIXTURES, 'take-S1-r1.json'), 'utf8')) as QCReport).misses.slice(0, misses), next: 'Alma proposes one thing.' };
      const x: QCTarget = { ...t, look: { ...t.look!, unread: undefined, report } };
      const text = page(x);
      ok(`the panel of "${grade}"`, text.includes(`>${grade}<`) && text.indexOf(`>${grade}<`) < text.indexOf('Alma proposes one thing.') && text.includes(lookFooter(x.look!)) && text.includes('Tell Alma what to do') === (misses > 0) && text.includes('Filter by category') === (misses > 1) && text.includes('>small</span>') === (misses > 1), text.slice(0, 300));
      ok('…promises nothing by itself, and has no lock', !/\b(by herself|by itself|round|lock|critic)\b/i.test(text.replace(/<[^>]*>/g, ' ')), /.{40}\b(by herself|by itself|round|Lock|critic)\b.{20}/i.exec(text.replace(/<[^>]*>/g, ' '))?.[0]);
      const old = page({ ...x, label: 'S1 take 5', look: { ...x.look!, newest: 5, stale: true } });
      ok('…about an older take: said first, with the button', old.indexOf('Take 5 hasn’t been looked at yet.') > 0 && old.indexOf('Take 5 hasn’t been looked at yet.') < old.indexOf(`>${grade}<`) && old.includes('>Ask Alma to look at take 5<') && !old.includes('Tell Alma what to do'), old.slice(0, 300));
      const chip = (y: QCTarget): string => html(createElement(QCChip, { spec: qcSpec('take'), targets: y }));
      ok('…its chip: a green dot for "fine" on the newest take alone', chip(x).includes('bg-ok') === (grade === 'fine') && !chip({ ...x, look: { ...x.look!, newest: 5, stale: true } }).includes('bg-ok'), chip(x));
    }
    const waiting: QCTarget = { ...t, label: 'S1 take 5', look: { ...t.look!, newest: 5, stale: true } };
    ok('while the judge looks: said, and no button', page(waiting, 5).includes(runningWords(5)) && !page(waiting, 5).includes('Ask Alma') && page(waiting, 1).includes(runningWords(1)) && page(waiting, 1).includes('Ask Alma to look at take 5') && !page(waiting).includes('is looking at'));
    ok('its footer is there on a phone too', new RegExp(`<span class="(?![^"]*max-\\[760px\\]:hidden)[^"]*">${lookFooter(waiting.look!)}</span>`).test(page(waiting)), page(waiting).slice(-600));
    ok('the chip opens the judge’s panel for a take of his, the critic’s for any other', html(createElement(CheckPanel, { spec: qcSpec('take'), t: waiting })).includes('Alma’s judge (Opus)') && html(createElement(CheckPanel, { spec: qcSpec('take'), t: film[2] })).includes('Alma’s critic (Opus)'));

    // an older report, and one whose grade is no word of ours
    const old = { stage: 'take', target: 'S2', round: 2, score: 8.6, misses: [{ id: 'm1', category: 'lines', sub: 'timing', finding: 'Late.', fix: 'Trim.', open: true }], next: 'Next: x', grade: 'B+' };
    writeFileSync(path.join(dir, 'qc', 'take-S2-r2.json'), JSON.stringify(old));
    const o = (await readQC(ctx))!['take-S2'];
    ok('an older report shows as before', qcStatus(o) === '8.6 · 1 open flag' && markOf(o.latest) === '8.6', qcStatus(o));
    ok('…and holds nothing new', JSON.stringify(Object.keys(o.latest)) === JSON.stringify(['stage', 'target', 'label', 'round', 'score', 'model', 'at', 'inputs', 'misses', 'next', 'locked', 'file']) && !('part' in o.latest.misses[0]), Object.keys(o.latest));
  } finally { rmSync(dir, { recursive: true, force: true }); }
  if (bad) throw new Error(`${bad} failed`);
  console.log('\nblender-judge-report-test: all passed');
}

main().catch((e: unknown) => { console.error(e); process.exit(1); });
