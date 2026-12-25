// Whether the run that makes a Blender take (studio/tools/blender/take.py) is still there. The run marks its own take when it
// fails, and a second process marks it when the run is killed; when both are gone (a log out, the Mac turned off) nobody is
// left to, and the take would read as rendering for ever. Its -run.json says who makes it: {started, host, platform, pid,
// pid_start}.
import { execFile } from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
import type { FilmState } from '../../types';
import { asRecord, readText } from '../util';
import { BLENDER_LOCAL } from './spend';

/** When a process started (ps's `lstart`, UTC): null when there is no such process, undefined when ps cannot say. */
const startOf = (pid: number): Promise<number | null | undefined> => new Promise((done) => {
  execFile('/bin/ps', ['-o', 'lstart=', '-p', String(pid)], { env: { ...process.env, LC_ALL: 'C', TZ: 'UTC' }, timeout: 5000 }, (err, out) => {
    const at = Date.parse(`${out.trim()} UTC`);
    done(!Number.isNaN(at) ? at : err && (err as { code?: unknown }).code === 1 ? null : undefined);
  });
});

/** Why the run of this -run.json is over without a word, or undefined: it is still there, or nobody here can tell (another
 *  computer's). On this computer its process alone decides; one that has the run's old number is told by when it started (a
 *  second's difference is ps's own). The Mac's last start decides only for a run with no process on record, and for one
 *  under another host name on the same platform: a Mac's name can change with its network. */
export async function runGone(file: string): Promise<string | undefined> {
  const text = await readText(file);
  let run: Record<string, unknown> | undefined;
  try { run = asRecord(JSON.parse(text ?? '')); } catch { return undefined; }
  if (typeof run?.pid !== 'number' || typeof run.pid_start !== 'string' || !run.pid_start || run.host !== os.hostname()) {
    const ours = run?.pid === undefined || run.host === os.hostname() || run.platform === process.platform;
    return ours && typeof run?.started === 'string' && Date.parse(run.started) < Date.now() - os.uptime() * 1000 ? 'the Mac restarted before the take was done' : undefined;
  }
  const at = await startOf(run.pid), was = Date.parse(`${run.pid_start} UTC`);
  if (at === undefined || Number.isNaN(was)) return undefined;
  return at === null || Math.abs(at - was) > 2000 ? 'the run that made it ended before the take was done' : undefined;
}

/** True when a take this state shows as rendering on Blender has lost its run since: no file changed, so the watcher asks. */
export async function lostRun(s: Pick<FilmState, 'film' | 'scenes'>): Promise<boolean> {
  const files = s.scenes.flatMap((sc) => sc.takes.filter((t) => t.flight?.on === BLENDER_LOCAL && t.kind === 'take')
    .map((t) => path.join(s.film.folder, sc.folder ?? '', 'takes', t.id, `${sc.id}-${t.id}-run.json`)));
  return (await Promise.all(files.map(runGone))).some(Boolean);
}
