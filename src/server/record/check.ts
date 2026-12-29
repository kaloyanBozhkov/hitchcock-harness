// Right after a recording came up: does it say its line? The studio's record_page.py check listens (Whisper, on this Mac) and
// looks for the line among the list's words. It never loads voices/spec.py, so this is no press's work.
// One recording at a time (queue.ts). A check that takes longer than its limit is stopped. One that could not be made holds
// nothing up: the line is checked when it is filed, as without any of this.
import path from 'node:path';
import type { FilmTarget } from '../actions/film';
import { asRecord, asString } from '../films/util';
import { inQueue, voiceTool } from './queue';
import { shared } from './shared';

/** right: it says the line · words: said otherwise (`heard`, and `fold`, as the studio compares words; `another`: it says some
 *  other line, so it cannot have been heard wrong) · nothing: nobody speaks in it · failed: it could not be listened to. */
export interface Check { state: 'right' | 'words' | 'nothing' | 'failed'; heard?: string; fold?: string; another?: true }

const limitMs = (): number => Number(process.env.HARNESS_RECORD_CHECK_MS) || 180_000;
const files = shared('__hhRecordChecks', 1, new Set<string>());

/** Which recordings of a film wait for their check, or are being listened to, as it is now: asked before the page is read, so that one whose
 *  answer is written meanwhile is looked at once more, and not taken for one that nobody checks. */
export function hearing(film: FilmTarget): (file: string) => boolean {
  const now = new Set(files);
  return (file) => now.has(path.join(film.dir, file));
}

async function run(film: FilmTarget, line: string, file: string): Promise<Check> {
  const got = await voiceTool(film, 'record_page.py', ['check', '--film', film.dir, '--take', file, '--line', line], limitMs());
  let why = 'why' in got ? got.why : '';
  if ('out' in got) {
    let said: Record<string, unknown> | undefined;
    try { said = asRecord(JSON.parse(got.out.trim().split('\n').at(-1) ?? '')); } catch { /* said below */ }
    const [state, heard, fold] = [said?.state, asString(said?.heard), asString(said?.fold)];
    if (state === 'right' || state === 'nothing') return { state };
    if (state === 'words' && heard && fold !== undefined) return { state, heard, fold, ...(said?.another === true ? { another: true as const } : {}) };
    why = 'its answer does not read';
  }
  console.warn(`[record page] ${film.slug}, ${file} was not checked: ${why}`);
  return { state: 'failed' };
}

/** Has a recording listened to in its turn; `keep` writes the answer down, and only then is it no longer being listened to. */
export function listenTo(film: FilmTarget, line: string, file: string, keep: (c: Check) => Promise<void>): void {
  const key = path.join(film.dir, file);
  files.add(key);
  inQueue(async () => {
    try { await keep(await run(film, line, file)); }
    catch (e) { console.error(`[record page] ${film.slug}, ${file}:`, e); }
    finally { files.delete(key); }
  });
}
