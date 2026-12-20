// What made each take: its model and size, read from the take's record of what was sent, then its job file
// and spend row, then the card that shows it (components/edit/takeMade.ts madeOf, the one order). The Edit page gets it
// on each take of GET /api/films/[film]/shots (`madeBy`), the read it already makes, so scrubbing asks nothing more;
// scripts/film-status.ts reads the same way, so the page and the status command say the same. Read only.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { FilmTarget } from '../../actions/film';
import type { SentRecord } from '../../types';
import type { LandedMap } from '@/components/takes/landed';
import { madeOf, type MadeRow, type TakeMade } from '@/components/edit/takeMade';
import { copiesOf } from '@/components/edit/pickupRows';
import type { TakeShots } from '../../edit/shots';
import { parseSent } from './sent';
import { readSpend } from './spend';
import { readLanded } from './landed';
import { Warnings } from '../util';

// a parsed record, by its file and modification time: a prompt runs to 25,000 characters, read once
const g = globalThis as unknown as { __sentKept?: Map<string, { mtime: number; rec?: SentRecord }> };
const kept = (g.__sentKept ??= new Map());

/** The record of what was sent in a take's folder (`<G>-take<N>-sent.json`), parsed; undefined without one. `rel`: the
 *  folder as the app names it ("assets/films/<film>/generations/S1/takes/take1"). */
export async function sentIn(abs: string, rel: string): Promise<SentRecord | undefined> {
  const name = (await fs.readdir(abs).catch(() => [] as string[])).find((n) => /-sent\.json$/.test(n) && !n.startsWith('.'));
  if (!name) return undefined;
  const file = path.join(abs, name);
  const st = await fs.stat(file).catch(() => undefined);
  if (!st) return undefined;
  const k = kept.get(file);
  if (k && k.mtime === st.mtimeMs) return k.rec;
  const rec = parseSent(await fs.readFile(file, 'utf8').then((x) => JSON.parse(x) as unknown).catch(() => undefined), `${rel}/${name}`);
  kept.set(file, { mtime: st.mtimeMs, rec });
  return rec;
}

/** spend.md's rows by job id (refunds left out), as the New takes page matches them. */
export function rowsByJob<R extends MadeRow & { jobId?: string; more: { refund?: boolean } }>(lines: R[]): Map<string, R> {
  const out = new Map<string, R>();
  for (const l of lines) if (l.jobId && !l.more.refund) out.set(l.jobId, l);
  return out;
}

/** The take folder of a take's file ("…/takes/take1/S1-take1-480p.mp4" → "…/takes/take1"); a take being made is its folder. */
export const takeFolderOf = (t: Pick<TakeShots, 'src' | 'state'>): string => (t.state === 'making' ? t.src : t.src.split('/').slice(0, -1).join('/'));

/** Every take's model and size, by its file. A take with none on record is absent. Its record is read first; the job
 *  files, spend.md and the cards only when some take has no record that names its model or size. A hand copy of a take
 *  (variation.json `copyOf`) with nothing of its own says what made the take it copies. */
export async function filmMadeBy(film: FilmTarget, takes: TakeShots[]): Promise<Map<string, TakeMade>> {
  const ready = takes.filter((t) => t.state !== 'making');
  const sents = await Promise.all(ready.map((t) => { const f = takeFolderOf(t); return sentIn(path.join(film.repo, f), f); }));
  const full = (s: SentRecord | undefined) => !!s && (!!s.model || !!s.settings.resolution);
  let landed: LandedMap = {};
  let byJob = new Map<string, MadeRow>();
  if (sents.some((s) => !full(s))) {
    const [l, spend] = await Promise.all([readLanded(film).catch(() => ({}) as LandedMap), readSpend({ dir: film.dir, warn: new Warnings() }).catch(() => undefined)]);
    landed = l;
    byJob = rowsByJob(spend?.lines ?? []);
  }
  const out = new Map<string, TakeMade>();
  ready.forEach((t, i) => {
    const m = madeOf(sents[i], landed[takeFolderOf(t)], byJob);
    if (m && (m.model || m.size)) out.set(t.src, { ...(m.model ? { model: m.model } : {}), ...(m.size ? { size: m.size } : {}), ...(m.draft ? { draft: true } : {}), from: m.from });
  });
  for (const [copy, orig] of copiesOf(takes)) { const m = out.get(orig); if (m && !out.has(copy)) out.set(copy, m); }
  return out;
}

/** The shot plan a record of what was sent names: its previz take, else its
 *  storyboard; '' when its layout names neither (a long take made from words alone); undefined without a record or a
 *  layout in it. */
export function planOfSent(s: SentRecord | undefined): string | undefined {
  if (!s?.layout) return undefined;
  return s.layout.previzTake ?? s.layout.storyboard ?? '';
}

/** Every take's shot plan, by its file (planOfSent); a take with no record is absent. A hand copy says its take's. */
export async function filmPlans(film: FilmTarget, takes: TakeShots[]): Promise<Map<string, string>> {
  const ready = takes.filter((t) => t.state !== 'making');
  const sents = await Promise.all(ready.map((t) => { const f = takeFolderOf(t); return sentIn(path.join(film.repo, f), f); }));
  const out = new Map<string, string>();
  ready.forEach((t, i) => { const p = planOfSent(sents[i]); if (p !== undefined) out.set(t.src, p); });
  for (const [copy, orig] of copiesOf(takes)) { const p = out.get(orig); if (p !== undefined && !out.has(copy)) out.set(copy, p); }
  return out;
}

/** The takes with `madeBy` on each one that has it on record, and the shot plan its record names (`plan`). */
export async function withMadeBy(film: FilmTarget, takes: TakeShots[]): Promise<TakeShots[]> {
  const [made, plans] = await Promise.all([
    filmMadeBy(film, takes).catch(() => new Map<string, TakeMade>()),
    filmPlans(film, takes).catch(() => new Map<string, string>()),
  ]);
  return takes.map((t) => {
    const m = made.get(t.src), p = plans.get(t.src);
    return m || p !== undefined ? { ...t, ...(m ? { madeBy: m } : {}), ...(p !== undefined ? { plan: p } : {}) } : t;
  });
}
