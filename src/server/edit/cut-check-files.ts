// The cut check's reading side: the takes' word times (`<take folder>/stt.json`, cached by the file's
// time and size so a drop's check costs a stat per take) and the length of each take file (`harness/shots.json`),
// and the check of a drop: what the cut after it has that the cut before did not. Reads only; never throws for a
// missing or broken file (that take has no word times, and the check says so).
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { checkCut, filmRel, wordDirs, type CutLike, type CutReport, type Word, type WordsOf } from './cut-check';
import { linesGone, wordsNeeded } from '@/components/edit/linesGone';
import type { Timeline } from '../types';

const cache = new Map<string, { sig: string; words: Word[] | undefined }>();

function parseWords(text: string): Word[] | undefined {
  const j = JSON.parse(text) as unknown;
  const list = Array.isArray(j) ? j : (j && typeof j === 'object' && Array.isArray((j as { words?: unknown }).words) ? (j as { words: unknown[] }).words : undefined);
  if (!list) return undefined;
  const out: Word[] = [];
  for (const x of list as Record<string, unknown>[]) {
    if (!x || typeof x !== 'object' || (x.type !== undefined && x.type !== 'word')) continue;
    const start = Number(x.start), end = Number(x.end);
    const text = String(x.text ?? '').trim();
    // "[door slams]", "(laughs)": a sound the speech-to-text names, not a word
    if (!Number.isFinite(start) || !Number.isFinite(end) || end < start || !text || /^[[(].*[\])]$/.test(text)) continue;
    out.push({ text, start, end });
  }
  return out.sort((a, b) => a.start - b.start);
}

/** The word times of the given take folders (relative to the film folder). */
export async function loadWords(filmDir: string, dirs: string[]): Promise<Map<string, Word[] | undefined>> {
  const out = new Map<string, Word[] | undefined>();
  await Promise.all(dirs.map(async (d) => {
    if (!d || d.split('/').includes('..') || path.isAbsolute(d)) return;
    const f = path.join(filmDir, d, 'stt.json');
    const st = await fs.stat(f).catch(() => undefined);
    if (!st?.isFile()) { out.set(d, undefined); return; }
    const sig = `${st.mtimeMs}:${st.size}`;
    const hit = cache.get(f);
    if (hit && hit.sig === sig) { out.set(d, hit.words); return; }
    let words: Word[] | undefined;
    try { words = parseWords(await fs.readFile(f, 'utf8')); } catch { words = undefined; }
    cache.set(f, { sig, words });
    out.set(d, words);
  }));
  return out;
}

export async function wordsFor(filmDir: string, cut: CutLike): Promise<WordsOf> {
  const m = await loadWords(filmDir, wordDirs(cut));
  return (d) => m.get(d);
}

/** The seconds of each take file the harness knows (harness/shots.json), by the clip's `src`. */
export async function fileSecondsFor(filmDir: string): Promise<(src: string) => number | undefined> {
  let shots: Record<string, { seconds?: number }> = {};
  try { shots = JSON.parse(await fs.readFile(path.join(filmDir, 'harness', 'shots.json'), 'utf8')) as typeof shots; } catch { /* none */ }
  return (src) => { const s = shots[filmRel(src)]?.seconds; return typeof s === 'number' && s > 0 ? s : undefined; };
}

export async function checkFilmCut(filmDir: string, cut: CutLike): Promise<{ report: CutReport; wordsOf: WordsOf }> {
  const wordsOf = await wordsFor(filmDir, cut);
  return { report: checkCut(cut, wordsOf), wordsOf };
}

const isWord = (k: string) => k === 'word-end' || k === 'word-start';

/** The chopped words of the cut after a drop that the cut before it did not have, in plain words for its answer
 *  (at most 8, then how many more). */
export async function dropWordFaults(filmDir: string, before: CutLike | undefined, after: CutLike): Promise<string[]> {
  const now = (await checkFilmCut(filmDir, after)).report.faults.filter((f) => isWord(f.kind));
  if (!now.length) return [];
  const was = before ? new Set((await checkFilmCut(filmDir, before)).report.faults.filter((f) => isWord(f.kind)).map((f) => f.key)) : new Set<string>();
  const fresh = now.filter((f) => !was.has(f.key));
  if (!fresh.length) return [];
  const MAX = 8;
  const out = fresh.slice(0, MAX).map((f) => `A word is chopped: ${f.words}`);
  if (fresh.length > MAX) out.push(`And ${fresh.length - MAX} more chopped words: run the cut check to see them all.`);
  return out;
}

/** The spoken lines a drop takes out of the film that what it put in does not speak (components/edit/linesGone.ts), as
 *  one sentence for its answer; none when no line leaves or a sound it changed has no word times. */
export async function dropLinesGone(filmDir: string, before: CutLike | undefined, after: CutLike): Promise<string[]> {
  if (!before) return [];
  const b = before as Timeline, a = after as Timeline;
  const m = await loadWords(filmDir, wordsNeeded(b, a));
  const g = linesGone(b, a, (d) => m.get(d));
  return g ? [`Spoken lines: ${g.words}. Tell the user, or put them back.`] : [];
}
