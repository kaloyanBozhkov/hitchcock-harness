// The phone's folded thread bar: what Alma is doing, read from the same thread stream and tasks the open thread shows. And the phone's
// Enter key: a new line on a touch-first device, Send on the desktop.
import type { TaskCard, ThreadEvent } from '@/server/types';

export type BarState =
  | { kind: 'idle' }
  | { kind: 'sending' }                                  // the message is on its way to the harness
  | { kind: 'unsent' }                                   // a message from the box did not go: a tap sends it again
  | { kind: 'working'; step: string }                    // her turn runs, or her sub-agents do; step: what she does now
  | { kind: 'done'; at: string }                         // her last turn ended well, at
  | { kind: 'failed'; at: string }                       // her last turn failed, at
  | { kind: 'rendering'; what: string };                 // her turn is over and a take she sent renders

const short = (s: string, n = 48): string => {
  const t = s.replace(/\s+/g, ' ').trim();
  return t.length > n ? `${t.slice(0, n - 1).trimEnd()}…` : t;
};

/** The step a running turn is on: the sub-agents running, else the newest step since the last message, else that the
 *  message reached her. */
export function stepOf(events: ThreadEvent[], running: TaskCard[], queued = 0): string {
  if (running.length === 1) return short(running[0].title.replace(/^Alma\s*›\s*/, ''));
  if (running.length > 1) return `${running.length} sub-agents running`;
  if (queued) return `${queued} queued`;
  for (let i = events.length - 1; i >= 0; i--) {
    const e = events[i];
    if (e.kind === 'user') break;
    if (e.kind === 'tool_use' && e.name !== 'Agent') return short(e.summary.startsWith(e.name) ? e.summary : `${e.name} · ${e.summary}`);
    if (e.kind === 'assistant_text') return 'writing to you';
  }
  return 'got your message';
}

/** A tool call of Alma's own turn still running past this long gets one quiet line under "Alma is working…". Her Bash calls move to the background at one minute of running (server/claude/foreground.ts), a few seconds
 *  after the call shows in the thread; 70 s keeps the line from flashing up for each of those. */
export const LONG_WAIT_MS = 70_000;

/** "45 s", "1 min 5 s", "12 min". */
export function waitWords(ms: number): string {
  const secs = Math.max(0, Math.floor(ms / 1000));
  if (secs < 60) return `${secs} s`;
  const m = Math.floor(secs / 60);
  const s = secs % 60;
  return m >= 10 || !s ? `${m} min` : `${m} min ${s} s`;
}

/** The tool call her turn has been in for longer than `threshold`: the oldest one of this turn with no result yet (a
 *  sub-agent's own calls are on its card, not here). `what` is the call's own description ("Render master v12"). */
export function longWait(events: ThreadEvent[], now: number, threshold = LONG_WAIT_MS): { what: string; ms: number } | undefined {
  const done = new Set<string>();
  let open: Extract<ThreadEvent, { kind: 'tool_use' }> | undefined;
  for (let i = events.length - 1; i >= 0; i--) {
    const e = events[i];
    if (e.kind === 'user' || e.kind === 'result') break; // this turn only
    if (e.kind === 'tool_result') done.add(e.toolUseId);
    else if (e.kind === 'tool_use' && !done.has(e.id)) open = e;
  }
  if (!open) return undefined;
  const ms = now - Date.parse(open.at);
  if (!(ms > threshold)) return undefined;
  const what = open.name === 'Bash' ? open.summary.replace(/^Bash · /, '') : open.summary;
  return { what: short(what, 72), ms };
}

/** The line, the time first so a narrow column cuts only the words: "Waiting 2 min 5 s on “Render master v12”". */
export const longWaitWords = (w: { what: string; ms: number }): string => `Waiting ${waitWords(w.ms)} on “${w.what}”`;

/** What the folded bar shows. `workingSince` and `sending` are the thread's own (useThread); `unsent`: a message from
 *  the box did not go (its bubble, in the folded thread, cannot be seen); `rendering`: the takes in flight in words
 *  ("S3 take 3 rendering"), shown once her turn is over and it did not fail. */
export function barState(events: ThreadEvent[], tasks: TaskCard[], o: { sending: boolean; workingSince?: number; unsent?: boolean; rendering?: string }): BarState {
  if (o.unsent) return { kind: 'unsent' };
  const running = tasks.filter((t) => t.state === 'running');
  if (o.sending && o.workingSince === undefined) return { kind: 'sending' };
  const queued = tasks.filter((t) => t.state === 'queued').length;
  if (o.workingSince !== undefined || running.length || queued) {
    // a send still in flight with nothing back yet reads as on its way
    if (o.sending && !events.some((e) => e.kind === 'user' && Date.parse(e.at) >= (o.workingSince ?? 0) - 2000)) return { kind: 'sending' };
    return { kind: 'working', step: stepOf(events, running, o.workingSince === undefined ? queued : 0) };
  }
  // the end of the last turn, after the last message
  for (let i = events.length - 1; i >= 0; i--) {
    const e = events[i];
    if (e.kind === 'user') break;
    if (e.kind === 'result') return e.ok ? (o.rendering ? { kind: 'rendering', what: o.rendering } : { kind: 'done', at: e.at }) : { kind: 'failed', at: e.at };
    if (e.kind === 'error') return { kind: 'failed', at: e.at };
  }
  return o.rendering ? { kind: 'rendering', what: o.rendering } : { kind: 'idle' };
}

/** "14:32" today, "20 Nov 14:32" another day. */
export function clockWords(at: string, now = Date.now()): string {
  const d = new Date(at);
  if (Number.isNaN(d.getTime())) return '';
  const hm = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
  const today = new Date(now);
  if (d.toDateString() === today.toDateString()) return hm;
  return `${d.getDate()} ${d.toLocaleString('en-GB', { month: 'short' })} ${hm}`;
}

/** What Enter does in the message box: on a touch-first device a new line (only the button sends); elsewhere Enter
 *  sends and Shift+Enter is a new line. Composing (an IME) is never a send. */
export function enterAction(e: { key: string; shiftKey: boolean; isComposing: boolean }, coarse: boolean): 'send' | 'newline' | 'other' {
  if (e.key !== 'Enter') return 'other';
  if (e.isComposing || e.shiftKey || coarse) return 'newline';
  return 'send';
}

/** The tallest the phone's box grows by itself: a few lines, so the page above stays put. */
export const PHONE_BOX_LINES = 5;
