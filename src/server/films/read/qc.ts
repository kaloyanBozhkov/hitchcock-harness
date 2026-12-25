// qc/ → every QC report the critic wrote (recipes/qc-critic.md), one file per round:
// qc/<stage>-<target>-r<n>.json. Grouped per (stage, target), rounds in order; the latest is the one the chip reads.
// Tolerant: a broken file is a warning, a missing field gets a safe default, an unknown category falls back
// to the group its sub-category names.
import { QC_GRADES, type QCAnswer, type QCEntry, type QCMiss, type QCReport } from '../../types';
import { qcCategoryOf } from '../../../lib/qc';
import { abs, asNumber, asRecord, asString, list, readJson, type FilmCtx } from '../util';

const FILE = /^([a-z]+)-(.+)-r(\d+)\.json$/;

function toMiss(v: unknown, i: number): QCMiss | undefined {
  const m = asRecord(v);
  if (!m) return undefined;
  const finding = asString(m.finding);
  if (!finding) return undefined;
  const sub = asString(m.sub) ?? asString(m.category) ?? '';
  const evidence = Array.isArray(m.evidence)
    ? m.evidence.map(asRecord).filter((e): e is Record<string, unknown> => !!e && typeof e.path === 'string')
      .map((e) => ({ path: e.path as string, note: asString(e.note) ?? '' }))
    : undefined;
  const fixedIn = asString(m.fixedIn);
  return {
    id: asString(m.id) ?? `m${i + 1}`,
    category: qcCategoryOf(asString(m.category) ?? sub),
    sub,
    finding,
    fix: asString(m.fix) ?? '',
    fixedIn,
    open: typeof m.open === 'boolean' ? m.open : !fixedIn,
    evidence,
    where: asString(m.where),
    title: asString(m.title),
    risk: asString(m.risk),
    ...(asString(m.fault) ? { fault: asString(m.fault) } : {}),
    ...(asString(m.part) ? { part: asString(m.part) } : {}),
    ...(m.severity === 'small' || m.severity === 'really bad' ? { severity: m.severity } : {}),
    ...(m.unchecked === true ? { unchecked: true } : {}),
  };
}

/** The fields of a judged Blender take (judge_report.py); none on every other report. */
function judged(r: Record<string, unknown>): Pick<QCReport, 'grade' | 'take' | 'redo' | 'faults' | 'answers'> {
  const grade = QC_GRADES.find((g) => g === r.grade);
  if (!grade) return {};
  const answers = (Array.isArray(r.answers) ? r.answers : []).map(asRecord).flatMap((a): QCAnswer[] => {
    const fault = asString(a?.fault);
    const g = (['fine', 'small', 'really bad', 'not checked'] as const).find((x) => x === a?.grade);
    if (!a || !fault || !g) return [];
    const note = asString(a.note);
    return [{ fault, name: asString(a.name) ?? fault, grade: g, frames: (Array.isArray(a.frames) ? a.frames : []).filter((f): f is number => typeof f === 'number'), ...(note ? { note } : {}) }];
  });
  return { grade, take: asNumber(r.take), redo: asNumber(r.redo) ?? 0, faults: asString(r.faults), answers };
}

function toReport(v: unknown, file: string, fromName: { stage: string; target: string; round: number }): QCReport | undefined {
  const r = asRecord(v);
  if (!r) return undefined;
  const score = asNumber(r.score);
  const inputs = Array.isArray(r.inputs)
    ? r.inputs.map(asRecord).filter((x): x is Record<string, unknown> => !!x && typeof x.path === 'string')
      .map((x) => ({ path: x.path as string, sha1: asString(x.sha1) ?? '' }))
    : [];
  return {
    stage: asString(r.stage) ?? fromName.stage,
    target: asString(r.target) ?? fromName.target,
    label: asString(r.label),
    round: asNumber(r.round) ?? fromName.round,
    score: score === undefined ? null : Math.max(0, Math.min(10, score)),
    model: asString(r.model) ?? '',
    at: asString(r.at) ?? '',
    inputs,
    misses: (Array.isArray(r.misses) ? r.misses : []).map(toMiss).filter((m): m is QCMiss => !!m),
    next: asString(r.next) ?? '',
    locked: typeof r.locked === 'boolean' ? r.locked : undefined,
    ...judged(r),
    file,
  };
}

/** The rounds in order, the last one the scene's verdict. Judged takes go by the take, then the round: a look at an older take, later,
 *  is part of the record and never the verdict. */
function inOrder(reports: QCReport[]): QCReport[] {
  const rounds = [...reports].sort((a, b) => a.round - b.round || a.at.localeCompare(b.at));
  const judgedOnes = rounds.filter((r) => r.grade).sort((a, b) => (a.take ?? 0) - (b.take ?? 0) || a.round - b.round);
  return rounds.map((r) => (r.grade ? judgedOnes.shift()! : r));
}

export const qcKey = (stage: string, target: string): string => `${stage}-${target}`;

/** Every report in qc/, grouped per (stage, target) with the rounds in order. onBlender: whether a scene is made in Blender, so that a take
 *  report of it that can't be read is said; the critic's own checks pass over one, as they always did. */
export async function readQC(ctx: FilmCtx, onBlender: (scene: string) => boolean = () => false): Promise<Record<string, QCEntry> | undefined> {
  const files = (await list(abs(ctx, 'qc'))).filter((e) => !e.dir && FILE.test(e.name));
  if (!files.length) return undefined;
  const groups = new Map<string, QCReport[]>();
  await Promise.all(files.map(async (e) => {
    const m = FILE.exec(e.name)!;
    const rel = `qc/${e.name}`;
    const json = await readJson(ctx, rel);
    const from = { stage: m[1], target: m[2], round: Number(m[3]) };
    const report = (json === undefined ? undefined : toReport(json, rel, from))
      // a take's report that can't be read keeps its place: an older grade must not stand for it in silence
      ?? (from.stage === 'take' ? { ...from, score: null, model: '', at: '', inputs: [], misses: [], next: `This report can’t be read: ${rel}.`, file: rel, unread: true } satisfies QCReport : undefined);
    if (json !== undefined && (!report || report.unread)) ctx.warn.add(rel, 'not a QC report'); // (readJson has warned of the others)
    if (!report) return;
    const k = qcKey(report.stage, report.target);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k)!.push(report);
  }));
  const out: Record<string, QCEntry> = {};
  for (const [key, all] of [...groups.entries()].sort(([a], [b]) => a.localeCompare(b))) {
    const reports = onBlender(all[0].target) || all.some((r) => r.grade) ? all : all.filter((r) => !r.unread);
    if (!reports.length) continue;
    const history = inOrder(reports);
    const latest = history[history.length - 1];
    out[key] = { key, stage: latest.stage, target: latest.target, latest, history };
  }
  return out;
}
