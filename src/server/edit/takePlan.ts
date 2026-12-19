// How many shots a take was planned to have, and where its cuts were planned when that is known, so the
// cuts found in it can be checked against it (cutChoose.ts). Read only, every file optional; the first that answers:
//  1. the prompt the take was sent with: its sent record (`<take>/<G>-take<N>-sent.json`, record_sent.py) holds the text,
//     whose SHOT headings are its shots ("SHOT 4A: …", or "SHOT (one shot, 5 s): …" in a pick-up), with their lengths
//     when every heading gives one ("(4 s)");
//  2. the pick-up's stands record (`<G>/<G>-stands.json`, docs/places.md): its list for the take, or the pick-up's;
//  3. for a scene's own take (generations/S4, not a variation): the scene's shots file (`<G>-shots.json`, with t0 and
//     t1), else the take's check (`check.json` planned_cuts), else the SHOT headings of the newest prompt.
// A variation has a plan only from its own sent record (it may be the whole take with one shot changed, or a copy of
// another take). Nothing found: no plan, and the take is cut exactly as before.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { readStands, standsOfTake } from '@/components/shots/stands';
import type { TakePlan } from './cutChoose';

const readJson = (f: string): Promise<unknown> => fs.readFile(f, 'utf8').then((x) => JSON.parse(x) as unknown, () => undefined);
const rec = (v: unknown): Record<string, unknown> | undefined => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, unknown>) : undefined);
const num = (v: unknown): number | undefined => (typeof v === 'number' && Number.isFinite(v) ? v : undefined);
const names = async (dir: string): Promise<string[]> => (await fs.readdir(dir).catch(() => [] as string[])).filter((n) => !n.startsWith('.'));

/** A prompt's shots from its SHOT headings: each numbered one once ("SHOT 4", "SHOT 4A"), each unnumbered one
 *  ("SHOT (one shot, 5 s)") as one more; with every shot's length when each heading gives one in brackets. */
export function promptPlan(text: string): { shots: number; lengths?: number[] } | undefined {
  const ids = new Set<string>();
  let loose = 0;
  const lengths: (number | undefined)[] = [];
  for (const m of text.matchAll(/^[ \t]*SHOT\b[ \t]*(\d+[A-Za-z]?)?([^\n]*)$/gm)) {
    const id = m[1]?.toUpperCase();
    if (id) { if (ids.has(id)) continue; ids.add(id); } else loose++;
    // the length in the heading's first brackets: "(4 s)", "(one shot, 5 s)", "(2.5 sec)"
    const br = /^[^(\n]*\(([^)\n]*)\)/.exec(m[2] ?? '')?.[1];
    const len = br ? /(\d+(?:\.\d+)?)\s*s(?:ec(?:onds?)?)?\b/.exec(br)?.[1] : undefined;
    lengths.push(len ? Number(len) : undefined);
  }
  const shots = ids.size + loose;
  if (!shots) return undefined;
  return lengths.every((x): x is number => x !== undefined && x > 0) ? { shots, lengths: lengths as number[] } : { shots };
}

/** The cuts a list of lengths makes, and the whole length. */
function fromLengths(lengths: number[]): { cuts: number[]; seconds: number } {
  const cuts: number[] = [];
  let at = 0;
  for (const l of lengths.slice(0, -1)) { at += l; cuts.push(Math.round(at * 1000) / 1000); }
  return { cuts, seconds: lengths.reduce((a, b) => a + b, 0) };
}

/** A shots file's plan: its shots, their planned cuts (each shot's t0 after the first) and length (the last t1). */
export function shotsFilePlan(v: unknown): Omit<TakePlan, 'from'> | undefined {
  const list = Array.isArray(v) ? v : rec(v)?.shots;
  if (!Array.isArray(list) || !list.length) return undefined;
  const t0 = list.map((x) => num(rec(x)?.t0));
  const t1 = num(rec(list[list.length - 1])?.t1) ?? num(rec(v)?.duration);
  const timed = t0.slice(1).every((x): x is number => x !== undefined);
  return { shots: list.length, ...(timed && list.length > 1 ? { cuts: t0.slice(1) as number[] } : {}), ...(timed && t1 ? { seconds: t1 } : {}) };
}

const memo = new Map<string, { sig: string; plan?: TakePlan }>();

/** The plan of the take whose file is `abs` (`<root>/…/<G>/takes/<take>/<file>`), or undefined when nothing says it. */
export async function readTakePlan(filmDir: string, abs: string): Promise<TakePlan | undefined> {
  const takeDir = path.dirname(abs);
  const takesDir = path.dirname(takeDir);
  if (path.basename(takesDir) !== 'takes') return undefined;
  const genDir = path.dirname(takesDir);
  const gen = path.basename(genDir);
  const take = path.basename(takeDir);
  const own = await names(takeDir);
  const sent = own.find((n) => /-sent\.json$/i.test(n));
  const variation = own.includes('variation.json');
  const files = [sent && path.join(takeDir, sent), path.join(genDir, `${gen}-stands.json`), path.join(genDir, `${gen}-shots.json`), path.join(takeDir, 'check.json'), path.join(genDir, 'prompt')]
    .filter((f): f is string => !!f);
  // read again only when one of its files changed
  const sig = (await Promise.all(files.map((f) => fs.stat(f).then((s) => `${s.size}:${Math.floor(s.mtimeMs)}`, () => '-')))).join('|') + (variation ? '|v' : '');
  const hit = memo.get(abs);
  if (hit?.sig === sig) return hit.plan;
  const plan = await read();
  memo.set(abs, { sig, plan });
  return plan;

  async function read(): Promise<TakePlan | undefined> {
    // 1. the prompt it was sent with
    if (sent) {
      const text = rec(rec(await readJson(path.join(takeDir, sent)))?.prompt)?.text;
      const p = typeof text === 'string' ? promptPlan(text) : undefined;
      if (p) return { shots: p.shots, ...(p.lengths && p.shots > 1 ? fromLengths(p.lengths) : {}), from: 'the prompt it was sent with' };
    }
    if (variation) return undefined;
    // 2. the pick-up's stands record
    const stands = readStands(await readJson(path.join(genDir, `${gen}-stands.json`)));
    if (stands) {
      const list = standsOfTake(stands, take);
      const t0 = list.map((s) => s.t0);
      const timed = list.length > 1 && t0.slice(1).every((x): x is number => x !== undefined);
      return { shots: list.length, ...(timed ? { cuts: t0.slice(1) as number[] } : {}), from: 'its stands record' };
    }
    // 3. a scene's own take: the scene's shots file, the take's check, the newest prompt
    const rel = path.relative(filmDir, genDir).split(path.sep);
    if (rel[0] !== 'generations' || rel.length !== 2 || !/^S\d+(?:\.\d+)?[A-Z]?$/.test(gen)) return undefined;
    const file = shotsFilePlan(await readJson(path.join(genDir, `${gen}-shots.json`)));
    if (file) return { ...file, from: 'the scene\'s shot list' };
    const check = rec(await readJson(path.join(takeDir, 'check.json')))?.planned_cuts;
    const planned = Array.isArray(check) ? check.filter((x): x is number => typeof x === 'number' && Number.isFinite(x) && x > 0) : [];
    if (planned.length) return { shots: planned.length + 1, cuts: planned, from: 'its check' };
    const prompts = (await names(path.join(genDir, 'prompt'))).map((n) => ({ n, v: new RegExp(`^${gen}-prompt-v(\\d+)\\.txt$`).exec(n)?.[1] }))
      .filter((x): x is { n: string; v: string } => !!x.v).sort((a, b) => Number(a.v) - Number(b.v));
    const newest = prompts[prompts.length - 1];
    const p = newest ? promptPlan(await fs.readFile(path.join(genDir, 'prompt', newest.n), 'utf8').catch(() => '')) : undefined;
    return p ? { shots: p.shots, ...(p.lengths && p.shots > 1 ? fromLengths(p.lengths) : {}), from: 'the scene\'s newest prompt' } : undefined;
  }
}
