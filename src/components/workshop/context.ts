// What Alma is told about the Workshop's pages with every message, as on the Experiments pages: one short pinned line and
// one chip the page keeps in "Alma sees". Pure, so it can be read without a browser.
import type { Chip } from '@/server/types';
import type { WorkshopList, WorkshopView } from '@/server/workshop/view';
import type { Universe } from '@/lib/universe';
import { verdict } from '@/lib/workshop';

export const WORKSHOP_CHIP = 'keep:workshop';
/** The list's rows told to Alma at most; the rest are counted. */
const LIST_MAX = 12;
/** A text on one line, and no longer than `n`. */
export const one = (s: string, n = 90): string => { const t = s.replace(/\s+/g, ' ').trim(); return t.length > n ? `${t.slice(0, n - 1)}…` : t; };

export interface WorkshopContext { pinned: string; chip?: Chip }

/** What the picked universe is, before its models: all Alma needs to ask for the rest, and to know that others are left out. */
const universeLine = (u: Universe, others: number): string =>
  `Universe: ${one(u.name)} (${u.id}) · ${u.style ? `usual style ${u.style}` : 'no usual style yet'}. The user looks at its characters only${others ? `; ${others === 1 ? '1 other is' : `${others} others are`} not listed` : ''}. All of it: .venv/bin/python tools/blender/universe.py show ${u.id}. Its brand is changed with .venv/bin/python tools/blender/universe.py brand ${u.id}: only what is given of --web <address>, --colour "crust=#C98B3C" (all of them at once), --logo <file>, --outro <moment>, --note <words>; none takes a part away`;

/** `picked`: the universe the page shows, when it does not show them all. */
export function listContext(data: WorkshopList | undefined, picked?: Universe): WorkshopContext {
  if (!data) return { pinned: 'Workshop' };
  const models = picked ? data.models.filter((m) => picked.characters.includes(m.id)) : data.models;
  const n = models.length;
  const rows = models.slice(0, LIST_MAX).map((m) => `- ${m.id}: ${one(m.name)} · ${m.style} · ${m.status} · round ${m.rounds}${m.v ? ` · v${m.v}: ${verdict(m.gates).words}` : ''}${m.approved ? ` · approved v${m.approved}` : ''}`);
  if (n > LIST_MAX) rows.push(`- and ${n - LIST_MAX} older`);
  return { pinned: `Workshop · ${picked ? `${one(picked.name, 40)} · ` : ''}${n === 1 ? '1 model' : `${n} models`}`, chip: { id: WORKSHOP_CHIP, label: `Models in the Workshop · ${n}`, ref: [...(picked ? [universeLine(picked, data.models.length - n)] : []), `Folder: ${data.root}`, ...(rows.length ? rows : ['No models yet.'])].join('\n') } };
}

export function modelContext(view: WorkshopView | undefined, id: string): WorkshopContext {
  if (!view) return { pinned: `Workshop · ${id}` };
  const lines = [
    `Folder: ${view.dir}`,
    `Model: ${view.id} (${one(view.name)}) · ${view.type} · style ${view.style} · ${view.discarded ? 'discarded' : view.status}`,
    view.universes.length ? `In the universe${view.universes.length === 1 ? '' : 's'}: ${view.universes.map((u) => one(u, 60)).join(', ')}` : '',
    ...view.versions.map((v) => `- v${v.v}${v.current ? ` (approved${v.forYou ? ` for the user by their own assistant, ${one(v.forYou.name, 40)}` : ''}, the one films get)` : v.approved ? ' (approved before)' : ''}: ${verdict(v.gates).words}${v.noSheet ? ` · no review sheet: ${one(v.noSheet)}` : ''} · asked: ${one(v.asked)}`),
    view.voice ? `Default voice: ${view.voice.now ? `${view.voice.now.name}, ${view.voice.now.service}${view.voice.now.use ? '' : ` (not used: ${view.voice.now.why ?? ''})`}` : 'none yet'}${view.voice.rounds.length ? ` · voices made for it: ${view.voice.rounds.map((r) => `${r.round} (${r.options.length})`).join(', ')}` : ''}` : '',
    view.open ? `Being made: v${view.open.v}, round ${view.open.round} · asked: ${one(view.open.asked)}` : '',
    ...view.jobs.prices.map((j) => `Waits for the user's press on this page, nothing paid yet: ${j.quote}, ${j.service}, €${j.eur}`),
    ...view.jobs.answered.map((j) => `Paid job ${j.quote}, ${j.service}: ${j.state}${j.why ? ` · ${one(j.why)}` : ''}`),
    `Spent on fal.ai: €${view.jobs.spent.toFixed(2)} of €${view.jobs.cap}`,
    view.capped ? `${view.rounds} rounds are made: the page asks the user how to go on before another one` : '',
  ].filter(Boolean);
  return { pinned: `Workshop · ${one(view.name, 40)} · ${view.discarded ? 'discarded' : view.status}`, chip: { id: WORKSHOP_CHIP, label: `Model ${view.id}`, ref: lines.join('\n') } };
}
