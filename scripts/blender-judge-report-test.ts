// npx tsx scripts/blender-judge-report-test.ts
// A judged Blender take, from the tool to the page (#155). First studio/tools/blender/test_judge_report.py with the studio's
// Python: the fault list, what is refused, the grade. Then the two reports it is held to (fixtures/judge-report/) as the app
// reads them from a film's qc/: the grade in words, the take's number, which look it is (counted from the takes, not the
// files), the state sent to the browser; and an older report, which reads and shows as before.
import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { lookOf, markOf, nextSentence, qcStatus } from '../src/components/lib/qc';
import { qcTargets } from '../src/components/qc/targets';
import { fromWire, toWire } from '../src/lib/stateWire';
import { readQC } from '../src/server/films/read/qc';
import type { FilmCtx } from '../src/server/films/util';
import type { FilmState, QCReport } from '../src/server/types';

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
    const read = async () => (await readQC({ dir, warn: { add: (f: string, w: string) => { throw new Error(`${f}: ${w}`); } } } as unknown as FilmCtx))!;
    copyFileSync(path.join(FIXTURES, 'take-S1-r1.json'), path.join(dir, 'qc', 'take-S1-r1.json'));
    let e = (await read())['take-S1'];
    ok('the first look in words', qcStatus(e) === 'really bad · look 1 of 3', qcStatus(e));
    copyFileSync(path.join(FIXTURES, 'take-S1-r2.json'), path.join(dir, 'qc', 'take-S1-r2.json'));
    e = (await read())['take-S1'];
    ok('after a redo: the second look', qcStatus(e) === 'small things · look 2 of 3' && markOf(e.latest) === 'small things', qcStatus(e));
    ok('its fault, part and severity', e.latest.misses.map((m) => [m.id, m.part, m.severity, m.open, m.fixedIn].join()).join(' ') === 'cut-off,framing,small,true, frozen,movement,really bad,false,S1 take 2', e.latest.misses);
    ok('an answer for every fault of the list, by its name', e.latest.answers?.length === 5 && e.latest.answers[0].name === 'Nobody moves' && e.latest.answers[1].grade === 'small', e.latest.answers);

    // a take the user asked for, looked at in the fourth file: look 1 again
    const four = { ...(JSON.parse(readFileSync(path.join(FIXTURES, 'take-S1-r1.json'), 'utf8')) as QCReport), round: 4, take: 4, label: 'S1 take 4', grade: 'fine', score: 9.5, misses: [], redo: 0 };
    writeFileSync(path.join(dir, 'qc', 'take-S1-r4.json'), JSON.stringify(four));
    e = (await read())['take-S1'];
    ok('a take the user asked for starts again', qcStatus(e) === 'fine · look 1 of 3' && lookOf({ ...e.latest, redo: 7 }) === 'look 3 of 3', qcStatus(e));
    ok('no page says that Alma applies anything', !/applies|round/i.test((['fine', 'small things', 'really bad'] as const).map((grade) => nextSentence({ ...e.latest, grade })).join(' ')));

    // as the pages get it: the label is the take, the latest answers are there, the older ones are not sent
    const state = { updatedAt: 'x', scenes: [{ id: 'S1', takes: [{}], promptVersions: [] }, { id: 'S2', takes: [], promptVersions: [] }], qc: { 'take-S1': e } } as unknown as FilmState;
    const back = fromWire(JSON.parse(JSON.stringify(toWire(state))) as FilmState).qc!['take-S1'];
    ok('sent once: the latest answers alone', back.latest.answers?.length === 5 && back.history.slice(0, -1).every((h) => !h.answers?.length && !!h.grade && !!h.take), back.history.map((h) => h.answers?.length));
    const t = qcTargets(state, 'take');
    ok('the chip names the take', t[0].label === 'S1 take 4' && t[1].label === 'S2 take check', t.map((x) => x.label));

    // an older report, and one whose grade is no word of ours
    const old = { stage: 'take', target: 'S2', round: 2, score: 8.6, misses: [{ id: 'm1', category: 'lines', sub: 'timing', finding: 'Late.', fix: 'Trim.', open: true }], next: 'Next: x', grade: 'B+' };
    writeFileSync(path.join(dir, 'qc', 'take-S2-r2.json'), JSON.stringify(old));
    const o = (await read())['take-S2'];
    ok('an older report shows as before', qcStatus(o) === '8.6 · 1 open flag' && markOf(o.latest) === '8.6', qcStatus(o));
    ok('…and holds nothing new', JSON.stringify(Object.keys(o.latest)) === JSON.stringify(['stage', 'target', 'label', 'round', 'score', 'model', 'at', 'inputs', 'misses', 'next', 'locked', 'file']) && !('part' in o.latest.misses[0]), Object.keys(o.latest));
  } finally { rmSync(dir, { recursive: true, force: true }); }
  if (bad) throw new Error(`${bad} failed`);
  console.log('\nblender-judge-report-test: all passed');
}

main().catch((e: unknown) => { console.error(e); process.exit(1); });
