// The judge of a finished Blender take on the pages (recipes/qc-critic.md, "A Blender take"; studio/tools/blender/judge_report.py
// writes its report). What a scene's check says is worked out here, in words: which take is the newest, whether it is the one the
// judge looked at, and what the user is told. An older take's grade never stands for a newer take, and nothing here says that
// something happens by itself: a new take is made on the user's word. Pure, for the chip, the panel, the scene page and the test.
import type { FilmState, QCAnswer, QCEntry, QCMiss, QCReport, SceneRef, TaskCard } from '@/server/types';
import { videoOf } from '@/lib/video';
import { openOf, qcEntry } from './qc';

/** Where the judge stands with a scene on Blender. */
export interface TakeLook {
  scene: string;
  newest?: number;              // the number of the newest take with a clip
  report?: QCReport;            // the look at the newest take, else at the newest one that was looked at
  stale: boolean;               // the report is about another take than the newest: its grade isn't the scene's
  gone?: boolean;               // …and that take isn't here any more
  unread?: string;              // the newest report's file, when it can't be read
  other?: string;               // the file of a check that isn't the judge's (from before it): not shown as a grade
}

const LOOKS = 3;                // the first look, and one after each of the two redos the judge may ask for
const takeNumber = (id: string): number | undefined => { const m = /^take(\d+)$/.exec(id); return m ? Number(m[1]) : undefined; };

/** The judge's side of a scene: undefined for a scene that isn't on Blender and was never judged (the critic's check). */
export function takeLook(s: FilmState, sc: SceneRef): TakeLook | undefined {
  const entry: QCEntry | undefined = qcEntry(s, 'take', sc.id);
  const looks = entry?.history.filter((r) => r.grade) ?? [];
  if (!looks.length && videoOf(s, sc.id).backend !== 'blender') return undefined;
  const landed = sc.takes.flatMap((t) => (t.path && t.kind === 'take' ? takeNumber(t.id) ?? [] : []));
  const newest = landed.length ? Math.max(...landed) : undefined;
  const report = looks.findLast((r) => r.take === newest) ?? looks.at(-1);
  const last = entry?.latest;
  return {
    scene: sc.id, newest, report, stale: !!report && report.take !== newest,
    ...(report && !landed.includes(report.take ?? 0) ? { gone: true } : {}),
    ...(last?.unread ? { unread: last.file } : {}), ...(last && !report && !last.unread ? { other: last.file } : {}),
  };
}

/** The report is about the scene's newest take, and it is the newest report: its grade is the scene's. */
export const lookedAt = (l: TakeLook | undefined): l is TakeLook & { report: QCReport } => !!l?.report && !l.stale && !l.unread;
/** The take the check is about: "S6 take 2", "S4 take check" before the first one. */
export const lookLabel = (l: TakeLook): string => { const n = l.newest; return n === undefined ? `${l.scene} take check` : `${l.scene} take ${n}`; };
/** After the label: the grade in words, or why there is none. */
export const lookStatus = (l: TakeLook): string =>
  l.unread ? 'the report can’t be read' : lookedAt(l) ? l.report.grade! : l.newest === undefined ? 'waits for the first take' : 'not looked at yet';
/** "look 2 of 3": counted from the takes, not from the files; a take the user asked for starts again at 1. */
export const lookOf = (r: QCReport): string => `look ${Math.min(r.redo ?? 0, LOOKS - 1) + 1} of ${LOOKS}`;

/** The take a running judge is looking at, from its name ("qc · S1 take 2", with more words after it or not); no other task counts. */
export function judging(tasks: Pick<TaskCard, 'title' | 'state'>[], scene: string): number | undefined {
  const name = new RegExp(`^(?:Alma › )?qc · ${scene.replace(/[.]/g, '\\.')} take (\\d+)(?:\\s.*)?$`, 'i');
  const t = tasks.find((k) => (k.state === 'running' || k.state === 'queued') && name.test(k.title.trim()));
  return t ? Number(name.exec(t.title.trim())![1]) : undefined;
}

/** The first line of the panel, when there is something to say before the grade. */
export function lookFirst(l: TakeLook): string | undefined {
  const about = l.report ? ` Below is what the judge said about take ${l.report.take}${l.gone ? ', which is no longer here' : ''}.` : '';
  if (l.unread) return `The newest report can’t be read (${l.unread}).${about}`;
  if (l.newest === undefined) return l.report ? `There is no finished take now.${about}` : 'Alma’s judge looks at finished takes. There is none yet.';
  if (l.stale) return `Take ${l.newest} hasn’t been looked at yet.${about}`;
  if (l.report) return undefined;
  return `Not looked at yet. Alma’s judge can check this take for the faults on the studio’s list. It costs no credits and changes nothing.${l.other ? ` An older check of this scene isn’t the judge’s: ${l.other}.` : ''}`;
}
/** The button that asks for a look, when one is missing and none is running. */
export function lookAsk(l: TakeLook, running: number | undefined): string | undefined {
  if (l.newest === undefined || lookedAt(l) || running === l.newest) return undefined;
  return l.unread ? 'Ask Alma to look again' : l.report ? `Ask Alma to look at take ${l.newest}` : 'Ask Alma to look at it';
}
/** What that button puts in Alma's box. */
export const lookRequest = (recipe: string, l: TakeLook): string =>
  `Look at ${l.scene} take ${l.newest} with the judge: the part “A Blender take” of the recipe at ${recipe}.`;

export const runningWords = (take: number): string => `Alma’s judge is looking at take ${take} now.`;
/** The footer under a look. */
export function lookFooter(l: TakeLook): string {
  if (!lookedAt(l)) return l.report ? 'A look costs no credits and changes nothing.' : '';                 // (without a report the first line says so)
  return openOf(l.report).length ? 'Nothing changes until you say so.' : 'Nothing to do. Use this take if you like it.';
}
/** "4 faults · 1 fixed since the last take"; the second half only when something is. */
export function faultCount(r: QCReport): string {
  const open = openOf(r).length;
  const fixed = r.misses.length - open;
  return `${open ? `${open} ${open === 1 ? 'fault' : 'faults'}` : 'No faults found'}${fixed ? ` · ${fixed} fixed since the last take` : ''}`;
}
/** What the report asks, for one that gives no sentence of its own. */
export const lookNext = (r: QCReport): string => (r.next.replace(/^Next:\s*/, '').trim() || (openOf(r).length ? 'Tell Alma what you want changed.' : 'Nothing to change.'));
/** A fault's badge. */
export const faultBadge = (m: QCMiss): string => (!m.open ? m.fixedIn ?? 'fixed' : m.unchecked ? 'not checked this time' : m.severity ?? 'open');
/** What a new take would change, as a label: the model's faults are the user's to decide. */
export const partWords = (m: QCMiss): string => { const p = m.part ?? m.sub; return p === 'the owner' ? 'yours to decide' : p; };
export const answersLine = (list: QCAnswer[]): { looked: string; skipped: string } => {
  const n = list.filter((a) => a.grade === 'not checked').length;
  return { looked: `Looked for ${list.length} faults`, skipped: n ? ` · ${n} not checked` : '' };
};

/** Under the shown take on its scene's page: what the judge found on it. */
export function onTake(l: TakeLook | undefined, takeId: string): string | undefined {
  const n = takeNumber(takeId);
  if (!l || n === undefined) return undefined;
  if (l.report?.take === n) {
    const open = openOf(l.report).length;
    return open ? `The judge found ${open} ${open === 1 ? 'fault' : 'faults'}` : 'The judge found no faults';
  }
  return n === l.newest ? 'The judge hasn’t looked at this take yet' : undefined;
}

/** Several scenes on one chip: "7 of 10 looked at · worst: S1 take 3, really bad". */
export function looksTogether(looks: TakeLook[]): string {
  const done = looks.filter(lookedAt);
  const worst = [...done].sort((a, b) => (a.report.score ?? 10) - (b.report.score ?? 10))[0];
  return done.length ? `${done.length} of ${looks.length} looked at · worst: ${lookLabel(worst)}, ${worst.report.grade}` : 'none looked at yet';
}
