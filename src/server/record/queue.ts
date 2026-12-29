// The work the record page gives this Mac behind the owner's back: listening to a recording (check.ts), making its sound to
// hear and building a line again (hear.ts); and writing a talk down (talks/write.ts). One thing at a time for the whole app, under `nice`, since the computer renders and
// films meanwhile. A tool that takes longer than its limit is stopped by its own process group, whose number we have from
// starting it: Python, ffmpeg, uv and Whisper go together.
import { spawn } from 'node:child_process';
import path from 'node:path';
import { childEnv } from '../childEnv';
import { pythonBin } from '../config';
import { shared } from './shared';

const queue = shared('__hhRecordQueue', 1, { waiting: [] as { run: () => Promise<void>; rank: number }[], busy: false });

/** What runs now, when something does; beside the queue, whose shape would change with it (shared.ts). */
const running = shared('__hhRecordRunning', 1, { talk: false });
/** Whether what waits, waits for a part of a talk: that takes minutes where the others take seconds. */
export const isTalking = (): boolean => running.talk;

/** What goes first: the sound of a recording that has just come up, whose owner waits to hear it; then other sounds, which take
 *  seconds; then the rest; what the voice box says, one line a job, as each can take a minute; and last a talk's part, which takes some minutes. */
export const RANK = { talk: -2, voice: -1, rest: 0, sound: 1, newest: 2 } as const;

/** Does this in its turn. */
export function inQueue(run: () => Promise<void>, rank: number = RANK.rest): void {
  queue.waiting.push({ run, rank });
  void next();
}

async function next(): Promise<void> {
  if (queue.busy) return;
  const i = queue.waiting.reduce((best, j, at) => (j.rank > queue.waiting[best].rank ? at : best), 0);
  const [job] = queue.waiting.splice(i, 1);
  if (!job) return;
  queue.busy = true;
  running.talk = job.rank === RANK.talk;
  try { await job.run(); }
  catch (e) { console.error('[record page]', e); }
  finally { queue.busy = false; running.talk = false; }
  void next();
}

/** One run of a voice tool of the studio, in its folder (`repo`): what it printed, or why it came to nothing, with its exit code. `stop`: ends it, when
 *  nobody wants what it makes any more. */
export function voiceTool({ repo }: { repo: string }, tool: string, args: string[], limitMs: number, stop?: AbortSignal): Promise<{ out: string } | { why: string; code?: number }> {
  return new Promise((resolve) => {
    let out = '';
    let err = '';
    const child = spawn('nice', ['-n', '10', pythonBin(), path.join(repo, 'tools', 'voices', tool), ...args],
      { cwd: repo, env: childEnv({ PYTHONDONTWRITEBYTECODE: '1' }), stdio: ['ignore', 'pipe', 'pipe'], detached: true });
    let late = false;
    const end = () => { try { if (child.pid) process.kill(-child.pid, 'SIGKILL'); } catch { /* it has just ended */ } };
    const timer = setTimeout(() => { late = true; end(); }, limitMs);
    if (stop?.aborted) end(); else stop?.addEventListener('abort', end, { once: true });
    child.stdout.on('data', (b: Buffer) => { if (out.length < 1 << 16) out += b.toString(); });
    child.stderr.on('data', (b: Buffer) => { if (err.length < 4000) err += b.toString(); });
    child.on('error', (e) => { clearTimeout(timer); resolve({ why: e.message }); });
    child.on('close', (code) => {
      clearTimeout(timer);
      stop?.removeEventListener('abort', end);
      resolve(stop?.aborted ? { why: 'nobody wants it any more' } : late ? { why: `it took longer than ${limitMs / 1000} s` } : code !== 0 ? { why: err.trim().split('\n').at(-1) || `exit ${code}`, code: code ?? undefined } : { out });
    });
  });
}
