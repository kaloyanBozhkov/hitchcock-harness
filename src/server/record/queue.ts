// The work the record page gives this Mac behind the owner's back: listening to a recording (check.ts), making its sound to
// hear and building a line again (hear.ts). One thing at a time for the whole app, under `nice`, since the computer renders and
// films meanwhile. A tool that takes longer than its limit is stopped by its own process group, whose number we have from
// starting it: Python, ffmpeg, uv and Whisper go together.
import { spawn } from 'node:child_process';
import path from 'node:path';
import type { FilmTarget } from '../actions/film';
import { childEnv } from '../childEnv';
import { pythonBin } from '../config';

/** On globalThis: every route bundle that loads this module has to see the same queue. */
const G = globalThis as unknown as { __hhRecordQueue?: { waiting: { run: () => Promise<void>; rank: number }[]; busy: boolean } };
const queue = (G.__hhRecordQueue ??= { waiting: [], busy: false });

/** What goes first: the sound of a recording that has just come up, whose owner waits to hear it; then other sounds, which take
 *  seconds; then the rest. */
export const RANK = { rest: 0, sound: 1, newest: 2 } as const;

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
  try { await job.run(); }
  catch (e) { console.error('[record page]', e); }
  finally { queue.busy = false; }
  void next();
}

/** One run of a voice tool of the studio on a film: what it printed, or why it came to nothing, with its exit code. */
export function voiceTool(film: FilmTarget, tool: string, args: string[], limitMs: number): Promise<{ out: string } | { why: string; code?: number }> {
  return new Promise((resolve) => {
    let out = '';
    let err = '';
    const child = spawn('nice', ['-n', '10', pythonBin(), path.join(film.repo, 'tools', 'voices', tool), ...args],
      { cwd: film.repo, env: childEnv({ PYTHONDONTWRITEBYTECODE: '1' }), stdio: ['ignore', 'pipe', 'pipe'], detached: true });
    let late = false;
    const timer = setTimeout(() => { late = true; try { if (child.pid) process.kill(-child.pid, 'SIGKILL'); } catch { /* it has just ended */ } }, limitMs);
    child.stdout.on('data', (b: Buffer) => { if (out.length < 1 << 16) out += b.toString(); });
    child.stderr.on('data', (b: Buffer) => { if (err.length < 4000) err += b.toString(); });
    child.on('error', (e) => { clearTimeout(timer); resolve({ why: e.message }); });
    child.on('close', (code) => {
      clearTimeout(timer);
      resolve(late ? { why: `it took longer than ${limitMs / 1000} s` } : code !== 0 ? { why: err.trim().split('\n').at(-1) || `exit ${code}`, code: code ?? undefined } : { out });
    });
  });
}
