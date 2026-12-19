// What the chest command writes: the cache of the last build, <HARNESS_DIR>/chest.json (output, never
// read back as input), and, with --film, one line per opening in the film's harness/chest-log.jsonl. A write that fails
// (a read-only folder, a missing studio) never fails the command: it says why.
import { appendFileSync, existsSync, mkdirSync, renameSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import type { Chest } from './build';

export const cacheFile = (harnessDir: string): string => path.join(harnessDir, 'chest.json');

/** Writes the cache whole or not at all; the reason when it could not. */
export function writeCache(harnessDir: string, c: Chest): string | undefined {
  const file = cacheFile(harnessDir);
  try {
    mkdirSync(harnessDir, { recursive: true });
    const tmp = `${file}.${process.pid}.tmp`;
    writeFileSync(tmp, JSON.stringify(c, null, 1) + '\n');
    renameSync(tmp, file);
    return undefined;
  } catch (e) {
    return `${(e as NodeJS.ErrnoException).code ?? 'error'}: ${(e as Error).message}`;
  }
}

/** The film's folder: the first repo that has assets/films/<slug> (the film repo, then the others). */
export function filmDirOf(slug: string, repos: string[]): string | undefined {
  for (const r of repos) {
    const d = path.join(r, 'assets', 'films', slug);
    try { if (existsSync(d) && statSync(d).isDirectory()) return d; } catch { /* not this one */ }
  }
  return undefined;
}

export const chestLogFile = (filmDir: string): string => path.join(filmDir, 'harness', 'chest-log.jsonl');
export interface ChestLogLine { at: string; drawer: string | null; tool: string | null }

/** Appends one line to the film's chest log; the reason when it could not. */
export function logOpening(filmDir: string, line: ChestLogLine): string | undefined {
  const file = chestLogFile(filmDir);
  try {
    mkdirSync(path.dirname(file), { recursive: true });
    appendFileSync(file, JSON.stringify(line) + '\n');
    return undefined;
  } catch (e) {
    return `${(e as NodeJS.ErrnoException).code ?? 'error'}: ${(e as Error).message}`;
  }
}
