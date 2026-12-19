// The app tells Alma when a render she asked for is over. She used to wait for a master in one foreground
// command (scripts/render-wait.ts, up to nine minutes), and the user's messages waited with her. Now she asks (the
// marker file, or the render route with curl), ends her turn, and the app sends her one short <harness-note> when the
// render is done or failed: the film, the version, the kind, the file and ok or the failure line. It is a message of its
// own, so it wakes her when she is idle and queues behind her turn when she is in one, like any message; it never
// interrupts. One render is told once (takeTell). A render the user started from the page is not told: the notes about
// the user's own actions ride along only when they change what she has to do (a card settled), and a render does not.
import type { RenderKind, RenderState } from '../types';

/** How a render ended, as the note says it. `already`: the ask was answered at once, no render ran for it (the file was
 *  there, or the render had failed before and a marker does not retry it). */
export interface RenderEnd {
  film: string;
  version: string;
  kind: RenderKind;
  tag?: string;
  state: RenderState['state'];
  path?: string;
  outputs?: { path: string }[];
  error?: string;
  log?: string;
  seconds?: number;
  already?: boolean;
}

const kindWords = (kind: RenderKind, tag?: string): string => `${kind === 'proxy' ? '480p' : 'master'}${tag ? ` (${tag})` : ''}`;

/** The first line of a failure, short (the whole of it is in the log). */
export function failureLine(error: string | undefined): string {
  const first = (error ?? '').split('\n').map((l) => l.trim()).find(Boolean) ?? 'no reason given';
  return first.length > 200 ? `${first.slice(0, 199).trimEnd()}…` : first;
}

/** The files it made: every output when it lists them, else its one file. */
function files(e: RenderEnd): string[] {
  const out = (e.outputs ?? []).map((o) => o.path).filter((p) => p.endsWith('.mp4'));
  return out.length ? out : e.path ? [e.path] : [];
}

const ok = (e: RenderEnd): boolean => e.state === 'done';

/** The line the thread shows: "Render done · v12 master · cut/renders/v12-master.mp4", "Render failed · v12 480p · …".
 *  accounts.ts reads it back from a stored prompt with RENDER_LINE, so the history shows it too. */
export function renderLine(e: RenderEnd): string {
  if (ok(e)) return `Render done · ${e.version} ${kindWords(e.kind, e.tag)} · ${files(e)[0] ?? 'no file named'}`;
  if (e.state === 'cancelled') return `Render cancelled · ${e.version} ${kindWords(e.kind, e.tag)}`;
  return `Render failed · ${e.version} ${kindWords(e.kind, e.tag)} · ${failureLine(e.error)}`;
}
export const RENDER_LINE = /^Render (done|failed|cancelled) · v\d+ (480p|master)\b/;

/** What Alma is told: the line, then the film, the files or the failure, the log, and that nothing waits. */
export function renderNote(e: RenderEnd): string {
  const what = `the ${kindWords(e.kind, e.tag)} of ${e.version} of ${e.film}`;
  const log = e.log ? ` Its log: ${e.log}.` : '';
  let body: string;
  if (ok(e)) {
    const f = files(e);
    body = e.already
      ? `You asked for ${what}; it was already made, so nothing new was rendered: ${f.join(' and ') || 'its file'}.`
      : `${what[0].toUpperCase()}${what.slice(1)} you asked for is done${e.seconds !== undefined ? ` in ${Math.round(e.seconds)} s` : ''}: ${f.join(' and ') || 'its file'}.${log}`;
  } else if (e.state === 'cancelled') {
    body = `${what[0].toUpperCase()}${what.slice(1)} you asked for was cancelled; nothing was written.`;
  } else {
    body = e.already
      ? `You asked for ${what}; it had failed before and a marker does not try it again: ${failureLine(e.error)}.${log} Fix the cause and ask again (a failed render is retried with "retry": true on the render route).`
      : `${what[0].toUpperCase()}${what.slice(1)} you asked for failed: ${failureLine(e.error)}.${log}`;
  }
  return `${renderLine(e)}\n${body} The harness sends this once, when the render is over; nothing is left to wait for or check.`;
}

/** Once only: true the first time for a render that was asked by Alma, false after (and for every other render). */
export function takeTell(job: { tellAlma?: boolean }): boolean {
  if (!job.tellAlma) return false;
  job.tellAlma = false;
  return true;
}
