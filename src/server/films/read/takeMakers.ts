// What made each take of a film with a sign of Blender (lib/paidWork.ts says what a sign is and what follows from it), so
// no page offers a paid full-size job for a take that is not known to be Higgsfield's. Everything on record about a take
// is asked: its record of what was sent (also one that is cut off or misses its prompt), its job's spend row and the card
// that shows it. One word of Blender makes it Blender's; else one naming Higgsfield or a model of its; else it is
// unknown. A hand copy (variation.json `copyOf`) is what the take it copies is. Read only.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import type { FilmTarget } from '../../actions/film';
import type { TimelineClip } from '../../types';
import { findTakes, type TakeShots } from '../../edit/shots';
import { copiesOf } from '@/components/edit/pickupRows';
import { takeFile } from '@/components/edit/shots';
import { modelOf } from '@/components/takes/landed';
import type { Maker, Makers } from '@/lib/paidWork';
import { namesBlender } from '@/lib/video';
import { readBrief } from './brief';
import { readFeed } from './feed';
import { readLanded } from './landed';
import { BLENDER_LOCAL, readSpend, serviceOf } from './spend';
import { filmMadeBy, rowsByJob } from './takeMade';
import { Warnings } from '../util';

type Known = Exclude<Maker, 'unknown'>;

/** A take's own video, by its place in the film ("generations/S1/takes/take1/S1-take1-480p.mp4"). */
export const isTakeFile = (src: string | undefined): src is string => !!src && src.includes('/takes/');

/** What a spend row's service or a card's line says: a service named (fal.ai's is neither), else a video model named. */
function saidBy(text: string | undefined): Known | undefined {
  if (!text) return undefined;
  const service = serviceOf(text);
  if (service) return service === BLENDER_LOCAL ? 'blender' : service === 'Higgsfield' ? 'higgsfield' : undefined;
  return modelOf(text).model ? 'higgsfield' : undefined;
}
/** What a card says: its line ("Blender · 12.0 s"), and its title's last brackets ("S1 take 1 (Seedance draft)"). */
const saidByCard = (c: { title?: string; sub?: string }): (Known | undefined)[] => [saidBy(c.sub), saidBy(/\(([^()]*)\)\s*$/.exec(c.title ?? '')?.[1])];

const kept = new Map<string, { mtime: number; said?: Known }>();   // a record is read again only when its file changed
/** What a take's record says, off its text, so one cut off or without its prompt still says Blender. Higgsfield is taken
 *  from a whole record only (every model but Blender's runs there). */
async function saidByRecord(file: string): Promise<Known | undefined> {
  const st = await fs.stat(file).catch(() => undefined);
  if (!st) return undefined;
  const had = kept.get(file);
  if (had?.mtime === st.mtimeMs) return had.said;
  const text = await fs.readFile(file, 'utf8').catch(() => '');
  const model = /"model"\s*:\s*"([^"]+)"/.exec(text)?.[1];
  let whole = true;
  try { JSON.parse(text); } catch { whole = false; }
  const said = !model ? undefined : saidBy(model) === 'blender' ? 'blender' : whole && (saidBy(model) || !serviceOf(model)) ? 'higgsfield' : undefined;
  kept.set(file, { mtime: st.mtimeMs, said });
  return said;
}
/** The records beside a take: its folder's, or its own by name where takes lie side by side in `takes/`. */
async function recordsOf(repo: string, src: string): Promise<(Known | undefined)[]> {
  const dir = path.posix.dirname(src);
  const own = path.posix.basename(src).replace(/(-\d+p)?(-up)?\.[^.]+$/, '');
  const names = (await fs.readdir(path.join(repo, dir)).catch(() => [] as string[])).filter((n) => /-sent\.json$/.test(n) && !n.startsWith('.'));
  const mine = path.posix.basename(dir) === 'takes' ? names.filter((n) => n === `${own}-sent.json`) : names;
  return Promise.all(mine.map((n) => saidByRecord(path.join(repo, dir, n))));
}

/** The film's takes, and the takes these clips play, by what made them; undefined on a film with no sign of Blender. */
export async function filmMakers(film: FilmTarget, clips: Pick<TimelineClip, 'src' | 'madeFrom'>[] = []): Promise<Makers | undefined> {
  const ctx = { dir: film.dir, warn: new Warnings() };
  const [brief, spend, feed, found] = await Promise.all([readBrief(ctx), readSpend(ctx).catch(() => undefined), readFeed(ctx, film.slug).catch(() => undefined), findTakes(film)]);
  const takes: TakeShots[] = found.filter((t) => !t.making).map((t) => ({ src: film.show(t.abs), scene: t.scene, name: t.name, state: 'ready', ...(t.variation ? { variation: t.variation } : {}) }));
  // a clip can play another file of a take's folder: it is that take's
  const files = new Set(takes.map((t) => t.src));
  for (const src of new Set(clips.map((c) => takeFile(c as TimelineClip)).filter(isTakeFile))) {
    if (files.has(src)) continue;
    const dir = path.posix.dirname(src);
    const same = path.posix.basename(dir) === 'takes' ? undefined : takes.find((t) => path.posix.dirname(t.src) === dir);
    takes.push({ src, scene: same?.scene ?? '', name: same?.name ?? '', state: 'ready', ...(same?.variation ? { variation: same.variation } : {}) });
  }
  const records = await Promise.all(takes.map((t) => recordsOf(film.repo, t.src)));
  const named = namesBlender(brief?.markdown ?? '');
  // no word of Blender anywhere: nothing more is read
  if (!named && !records.flat().includes('blender') && !(spend?.lines ?? []).some((l) => saidBy(l.service) === 'blender')
    && !(feed?.cards ?? []).some((c) => saidByCard(c).includes('blender'))) return undefined;

  const [landed, made] = await Promise.all([readLanded(film), filmMadeBy(film, takes)]);
  const rows = rowsByJob(spend?.lines ?? []);
  const own = new Map<string, Known>();
  takes.forEach((t, i) => {
    const l = landed[path.posix.dirname(t.src)];
    const row = l?.job ? rows.get(l.job) ?? rows.get(l.job.slice(0, 8)) : undefined;
    const said = [...records[i], saidBy(row?.service), ...(l?.card ? saidByCard(l.card) : []), made.get(t.src)?.model === 'Blender' ? 'blender' as const : undefined];
    const by = said.includes('blender') ? 'blender' : said.includes('higgsfield') ? 'higgsfield' : undefined;
    if (by) own.set(t.src, by);
  });
  for (const [copy, orig] of copiesOf(takes)) { const by = own.get(orig); if (by && own.get(copy) !== 'blender') own.set(copy, by); }
  if (!named && ![...own.values()].includes('blender')) return undefined;
  const out: Makers = Object.fromEntries(takes.map((t) => [t.src, own.get(t.src) ?? 'unknown']));
  // a processed copy of a take in the cut is that take's
  for (const c of clips) { const by = out[takeFile(c as TimelineClip) ?? '']; if (c.src && by) out[c.src] = by; }
  return out;
}
