// Right after a recording came up: does it say its line? The studio's record_page.py check listens (Whisper, on this Mac) and
// looks for the line among the list's words. It never loads voices/spec.py, so this is no press's work.
// One recording at a time for the whole app, under `nice`, since the computer renders and films meanwhile. A check that takes
// longer than LIMIT_MS is stopped by its own process group, whose number we have from starting it: Python, uv and Whisper go
// together. A check that could not be made holds nothing up: the line is checked when it is filed, as without any of this.
import { spawn } from 'node:child_process';
import path from 'node:path';
import type { FilmTarget } from '../actions/film';
import { childEnv } from '../childEnv';
import { pythonBin } from '../config';
import { asRecord, asString } from '../films/util';

/** right: it says the line · words: said otherwise (`heard`, and `fold`, as the studio compares words; `another`: it says some
 *  other line, so it cannot have been heard wrong) · nothing: nobody speaks in it · failed: it could not be listened to. */
export interface Check { state: 'right' | 'words' | 'nothing' | 'failed'; heard?: string; fold?: string; another?: true }

const limitMs = (): number => Number(process.env.HARNESS_RECORD_CHECK_MS) || 180_000;
/** On globalThis: every route bundle that loads this module has to see the same queue. */
const G = globalThis as unknown as { __hhRecordChecks?: { tail: Promise<unknown>; files: Set<string> } };
const queue = (G.__hhRecordChecks ??= { tail: Promise.resolve(), files: new Set() });

/** Whether a recording waits for its check, or is being listened to. */
export const hearing = (film: FilmTarget, file: string): boolean => queue.files.has(path.join(film.dir, file));

function run(film: FilmTarget, line: string, file: string): Promise<Check> {
  return new Promise((resolve) => {
    let out = '';
    let err = '';
    const failed = (why: string) => { console.warn(`[record page] ${film.slug}, ${file} was not checked: ${why}`); resolve({ state: 'failed' }); };
    const child = spawn('nice', ['-n', '10', pythonBin(), path.join(film.repo, 'tools', 'voices', 'record_page.py'), 'check', '--film', film.dir, '--take', file, '--line', line],
      { cwd: film.repo, env: childEnv({ PYTHONDONTWRITEBYTECODE: '1' }), stdio: ['ignore', 'pipe', 'pipe'], detached: true });
    let late = false;
    const timer = setTimeout(() => { late = true; try { if (child.pid) process.kill(-child.pid, 'SIGKILL'); } catch { /* it has just ended */ } }, limitMs());
    child.stdout.on('data', (b: Buffer) => { if (out.length < 1 << 16) out += b.toString(); });
    child.stderr.on('data', (b: Buffer) => { if (err.length < 4000) err += b.toString(); });
    child.on('error', (e) => { clearTimeout(timer); failed(e.message); });
    child.on('close', (code) => {
      clearTimeout(timer);
      if (late) { failed(`it took longer than ${limitMs() / 1000} s`); return; }
      if (code !== 0) { failed(err.trim().split('\n').at(-1) || `exit ${code}`); return; }
      let got: Record<string, unknown> | undefined;
      try { got = asRecord(JSON.parse(out.trim().split('\n').at(-1) ?? '')); } catch { /* said below */ }
      const [state, heard, fold] = [got?.state, asString(got?.heard), asString(got?.fold)];
      if (state === 'right' || state === 'nothing') resolve({ state });
      else if (state === 'words' && heard && fold !== undefined) resolve({ state, heard, fold, ...(got?.another === true ? { another: true as const } : {}) });
      else failed('its answer does not read');
    });
  });
}

/** Has a recording listened to in its turn; `keep` writes the answer down, and only then is it no longer being listened to. */
export function listenTo(film: FilmTarget, line: string, file: string, keep: (c: Check) => Promise<void>): void {
  const key = path.join(film.dir, file);
  queue.files.add(key);
  queue.tail = queue.tail.catch(() => undefined).then(async () => {
    try { await keep(await run(film, line, file)); }
    catch (e) { console.error(`[record page] ${film.slug}, ${file}:`, e); }
    finally { queue.files.delete(key); }
  });
}
