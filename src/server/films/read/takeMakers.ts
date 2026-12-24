// What made each take of a film with a sign of Blender (lib/paidWork.ts says what a sign is and what follows from it), so
// no page offers a paid full-size job for a take that is not known to be Higgsfield's. The first source that says it is
// believed: the take's record of what was sent (also one that is cut off or misses its prompt), then its job's spend row,
// then the card that shows it, so a card that only mentions Blender never overrules a record. A hand copy (variation.json
// `copyOf`) with no record or row of its own is what the take it copies is. Read only.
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
import { rowsByJob } from './takeMade';
import { Warnings } from '../util';

/** What a source says: Blender, Higgsfield, or a service that is neither (it is then not known to be Higgsfield's). */
type Said = 'blender' | 'higgsfield' | 'other';

/** A take's own video, by its place in the film ("generations/S1/takes/take1/S1-take1-480p.mp4"). */
export const isTakeFile = (src: string | undefined): src is string => !!src && src.includes('/takes/');

/** What a spend row's service or a card's line says: the service it names, else a video model it names. */
function saidBy(text: string | undefined): Said | undefined {
  if (!text) return undefined;
  const service = serviceOf(text);
  if (service) return service === BLENDER_LOCAL ? 'blender' : service === 'Higgsfield' ? 'higgsfield' : 'other';
  return modelOf(text).model ? 'higgsfield' : undefined;
}
/** What a card says: its line ("Blender · 12.0 s"), else its title's last brackets ("S1 take 1 (Seedance draft)"). */
const saidByCard = (c: { title?: string; sub?: string } | undefined): Said | undefined => saidBy(c?.sub) ?? saidBy(/\(([^()]*)\)\s*$/.exec(c?.title ?? '')?.[1]);
/** What a record's model says: every model but one named for Blender ("blender", "blender_cycles") runs on Higgsfield. */
const saidByModel = (model: string): Said => (/^\s*blender/i.test(model) ? 'blender' : saidBy(model) ?? 'higgsfield');

const kept = new Map<string, { mtime: number; said?: Said }>();   // a record is read again only when its file changed
/** What a take's record says, off its text, so one cut off or without its prompt still says Blender; anything else is
 *  taken from a whole record only. */
async function saidByRecord(file: string): Promise<Said | undefined> {
  const st = await fs.stat(file).catch(() => undefined);
  if (!st) return undefined;
  const had = kept.get(file);
  if (had?.mtime === st.mtimeMs) return had.said;
  const text = await fs.readFile(file, 'utf8').catch(() => '');
  const model = /"model"\s*:\s*"([^"]+)"/.exec(text)?.[1];
  let whole = true;
  try { JSON.parse(text); } catch { whole = false; }
  const by = model ? saidByModel(model) : undefined;
  const said = whole || by === 'blender' ? by : undefined;
  kept.set(file, { mtime: st.mtimeMs, said });
  return said;
}
/** The records beside a take: its folder's, or its own by name where takes lie side by side in `takes/`. */
async function recordOf(repo: string, src: string): Promise<Said | undefined> {
  const dir = path.posix.dirname(src);
  const own = path.posix.basename(src).replace(/(-\d+p)?(-up)?\.[^.]+$/, '');
  const names = (await fs.readdir(path.join(repo, dir)).catch(() => [] as string[])).filter((n) => /-sent\.json$/.test(n) && !n.startsWith('.'));
  const mine = path.posix.basename(dir) === 'takes' ? names.filter((n) => n === `${own}-sent.json`) : names;
  const said = await Promise.all(mine.map((n) => saidByRecord(path.join(repo, dir, n))));
  return said.includes('blender') ? 'blender' : said.find((x) => !!x);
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
  const records = await Promise.all(takes.map((t) => recordOf(film.repo, t.src)));
  const named = namesBlender(brief?.markdown ?? '');
  // no word of Blender anywhere: nothing more is read
  if (!named && !records.includes('blender') && !(spend?.lines ?? []).some((l) => saidBy(l.service) === 'blender')
    && !(feed?.cards ?? []).some((c) => saidByCard(c) === 'blender')) return undefined;

  const landed = await readLanded(film);
  const rows = rowsByJob(spend?.lines ?? []);
  const cardOf = (src: string) => landed[path.posix.dirname(src)]?.card;
  // the record, then the job's spend row
  const firm = new Map(takes.map((t, i) => {
    const job = landed[path.posix.dirname(t.src)]?.job;
    return [t.src, records[i] ?? saidBy((job ? rows.get(job) ?? rows.get(job.slice(0, 8)) : undefined)?.service)];
  }));
  const copies = copiesOf(takes);
  const by = new Map(takes.map(({ src }) => {
    const orig = copies.get(src);
    return [src, firm.get(src) ?? (orig ? firm.get(orig) : undefined) ?? saidByCard(cardOf(src)) ?? (orig ? saidByCard(cardOf(orig)) : undefined)];
  }));
  if (!named && ![...by.values()].includes('blender')) return undefined;
  const makerOf = (said: Said | undefined): Maker => (said === 'blender' || said === 'higgsfield' ? said : 'unknown');
  const out: Makers = Object.fromEntries([...by].map(([src, said]) => [src, makerOf(said)]));
  // a processed copy of a take in the cut is that take's
  for (const c of clips) { const m = out[takeFile(c as TimelineClip) ?? '']; if (c.src && m) out[c.src] = m; }
  return out;
}
