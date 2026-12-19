// Alma is told, with her next message from the user, of a card the user's own edit probably settled (the rule:
// components/feed/settled.ts). Once per card and edit: what was told is kept in the harness's own data folder
// (HARNESS_DIR/settled-told.json, never in a film folder), by film, card, take and the edit's time, so a film read again
// tells nothing twice, and a later edit of the same card (the take taken out again, another take put in) is told anew.
// The thread shows the line now; the note rides on her next message (process.ts tellNext). Nothing on a card is changed.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { FeedCard } from '../types';
import { harnessConfig } from '../config';
import { settledNote, settledThreadLine } from '@/components/feed/settled';
import { clockWords } from '@/components/shell/phoneBar';

const FILE = 'settled-told.json';
/** Kept this many per film: the oldest go first (a card closed long ago never comes back as the same edit). */
const KEEP = 200;
const g = globalThis as unknown as { __settledTold?: Map<string, Set<string>>; __settledQueue?: Promise<unknown> };

const told = async (): Promise<Map<string, Set<string>>> => {
  if (g.__settledTold) return g.__settledTold;
  const raw = await fs.readFile(path.join(harnessConfig().harnessDir, FILE), 'utf8').catch(() => undefined);
  let j: Record<string, string[]> = {};
  try { j = raw ? (JSON.parse(raw) as Record<string, string[]>) : {}; } catch { j = {}; }
  return (g.__settledTold = new Map(Object.entries(j).filter(([, v]) => Array.isArray(v)).map(([k, v]) => [k, new Set(v.map(String))])));
};
async function save(m: Map<string, Set<string>>): Promise<void> {
  const f = path.join(harnessConfig().harnessDir, FILE);
  await fs.mkdir(path.dirname(f), { recursive: true });
  const tmp = `${f}.${process.pid}.tmp`;
  await fs.writeFile(tmp, `${JSON.stringify(Object.fromEntries([...m].map(([k, v]) => [k, [...v].slice(-KEEP)])), null, 1)}\n`);
  await fs.rename(tmp, f);
}

/** Tells the film's Alma of each card newly marked probably settled. `tell` is the film's Alma's tellNext (a test
 *  passes its own). */
export function tellSettled(film: string, cards: FeedCard[], tell?: (line: string, note: string) => void): Promise<void> {
  const marked = cards.filter((c) => c.settledBy);
  if (!marked.length) return Promise.resolve();
  // one at a time: two reads of the same film at once must not tell twice
  const run = (g.__settledQueue ?? Promise.resolve()).then(async () => {
    const m = await told();
    const seen = m.get(film) ?? new Set<string>();
    const fresh = marked.filter((c) => !seen.has(`${c.key}|${c.settledBy!.take}|${c.settledBy!.how}|${c.settledBy!.at}`));
    if (!fresh.length) return;
    const to = tell ?? (await (async () => { const { alma } = await import('../claude/almas'); const a = alma(film); return (l: string, n: string) => a.tellNext(l, n); })());
    for (const c of fresh) {
      const line = settledThreadLine(c, c.settledBy!);
      to(line, `${line}\n${settledNote(c, c.settledBy!, (at) => clockWords(at))} (recipes/show.md, "Cards the user's edit probably settled")`);
      seen.add(`${c.key}|${c.settledBy!.take}|${c.settledBy!.how}|${c.settledBy!.at}`);
    }
    m.set(film, seen);
    await save(m).catch(() => undefined);
  });
  g.__settledQueue = run.catch(() => undefined);
  return run;
}
