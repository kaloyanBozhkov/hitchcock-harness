// What the cut render queue holds right now, in this server process, for scripts/swap-live.sh and stop-live.sh
// (docs/built-app.md). A swap stops the web server, and a render goes with it: its queue lives only in this process's
// memory and its ffmpeg children belong to this process. The scripts ask GET /api/renders first and refuse to stop a
// server that is rendering unless told to (FORCE=1).
// It reads the queue render.ts keeps on globalThis (__cutRenderQueue) and never loads render.ts itself: a server that
// never rendered has no queue, which means nothing to lose.

export interface QueueItem { film: string; version: string; kind: string; tag?: string; percent?: number; startedAt?: string }
export interface RenderQueueNow { busy: boolean; pid: number; running?: QueueItem; waiting: QueueItem[] }

interface JobLike { film?: string; version?: string; kind?: string; tag?: string; percent?: number; startedAt?: string; state?: string }
interface QueueLike { jobs?: Map<string, JobLike>; waiting?: string[]; running?: string }

const item = (key: string, j: JobLike | undefined): QueueItem => {
  const [film = '', version = '', kind = '', tag] = key.split('/');
  const out: QueueItem = { film: j?.film ?? film, version: j?.version ?? version, kind: j?.kind ?? kind };
  if (j?.tag ?? tag) out.tag = j?.tag ?? tag;
  if (typeof j?.percent === 'number') out.percent = Math.round(j.percent);
  if (j?.startedAt) out.startedAt = j.startedAt;
  return out;
};

export function renderQueueNow(): RenderQueueNow {
  const q = (globalThis as unknown as { __cutRenderQueue?: QueueLike }).__cutRenderQueue;
  const jobs = q?.jobs ?? new Map<string, JobLike>();
  const running = q?.running ? item(q.running, jobs.get(q.running)) : undefined;
  // a key can stay in the list after a cancel (the pump skips it): only jobs still queued count
  const waiting = (q?.waiting ?? []).filter((k) => jobs.get(k)?.state === 'queued').map((k) => item(k, jobs.get(k)));
  return { busy: !!running || waiting.length > 0, pid: process.pid, ...(running ? { running } : {}), waiting };
}

/** One line for a person: "rendering the master of v12 (synth, 40%); 1 more queued". */
export function saidOf(q: RenderQueueNow): string {
  const name = (i: QueueItem): string => `the ${i.kind === 'proxy' ? '480p' : i.kind}${i.tag ? ` (${i.tag})` : ''} of ${i.version} (${i.film}${typeof i.percent === 'number' ? `, ${i.percent}%` : ''})`;
  if (!q.busy) return 'no render queued or running';
  const parts: string[] = [];
  if (q.running) parts.push(`rendering ${name(q.running)}`);
  if (q.waiting.length) parts.push(`${q.waiting.length} more queued: ${q.waiting.map(name).join(', ')}`);
  return parts.join('; ');
}
