// What Alma is told about the Experiments pages, so the user can talk to her about what is on them. As on a film's pages: one short pinned line (where the user is) and one chip the page keeps
// in "Alma sees" (a "keep:" chip: it goes with every message and stays), whose content is a few plain lines.
// Pure, so it can be read without a browser.
import type { ExperimentList, ExperimentView, Variant } from '@/server/experiments';
import type { Chip } from '@/server/types';
import { variantName } from '@/lib/experiment-name';

export const LIST_CHIP = 'keep:experiments';
export const EXPERIMENT_CHIP = 'keep:experiment';
/** The list's rows told to Alma at most; the rest are counted. */
const LIST_MAX = 12;

const one = (s: string | undefined): string => (s ?? '').replace(/\s+/g, ' ').trim();
const cut = (s: string | undefined, n: number): string => { const t = one(s); return t.length > n ? `${t.slice(0, n - 1)}…` : t; };

/** What one experiments page tells Alma: the pinned line and the chip it keeps. */
export interface ExperimentsContext { pinned: string; chip?: Chip; kind: 'list' | 'experiment' }

/** The Experiments list: how many, then one line per experiment (newest first, as the list shows them). */
export function listContext(data: ExperimentList | undefined, filmTitle: (slug?: string) => string | undefined): ExperimentsContext {
  if (!data) return { pinned: 'Experiments · the list', kind: 'list' };
  const n = data.items.length;
  const pinned = `Experiments · the list · ${n === 1 ? '1 experiment' : `${n} experiments`}`;
  const rows = data.items.slice(0, LIST_MAX).map((e) => {
    if (e.broken) return `- ${e.id}: could not be read (${e.broken})`;
    const where = [e.film ? filmTitle(e.film) ?? e.film : '', e.shot ?? ''].filter(Boolean).join(' ');
    const bits = [e.status, where, e.winnerName ? `winner ${e.winnerName}` : '', e.cost ? (e.made ? e.cost : `${e.cost} expected`) : '', e.waiting ? `${e.waiting === 1 ? 'a card waits' : `${e.waiting} cards wait`} for the user` : ''].filter(Boolean);
    return `- ${e.id}: ${cut(e.title, 80)}${bits.length ? ` · ${bits.join(' · ')}` : ''}`;
  });
  if (n > LIST_MAX) rows.push(`- and ${n - LIST_MAX} older`);
  const ref = [`Folder: ${data.root}`, ...(n ? rows : [data.note ?? 'No experiments yet.'])].join('\n');
  return { pinned, kind: 'list', chip: { id: LIST_CHIP, label: `Experiments on the list · ${n}`, ref } };
}

function wayLine(v: Variant): string {
  return `- ${v.key} · ${cut(variantName(v), 70)} · ${v.result ? 'made' : 'not made yet'}${v.cost ? ` · ${v.cost}` : ''}`;
}

/** What is playing on an experiment's page: "Play all together" on, and which clip is heard (its key: "original",
 *  "v-<key>"). */
export interface Playing { together: boolean; heard?: string }

/** One experiment's page: where its file is, its question, film and shot, status, ways, winner and verdict. */
export function experimentContext(view: ExperimentView | undefined, id: string, known: (slug?: string) => boolean, playing?: Playing): ExperimentsContext {
  const e = view?.experiment;
  if (!view || !e) return { pinned: `Experiment · ${view?.broken ? `${id} (could not be read)` : id}`, kind: 'experiment' };
  const nameOf = (k?: string): string | undefined => {
    if (!k) return undefined;
    if (k === 'original') return 'the original';
    const v = e.variants.find((x) => `v-${x.key}` === k || x.key === k);
    return v ? variantName(v) : k;
  };
  const play = playing?.together ? ` · playing all together, ${playing.heard ? `hearing ${nameOf(playing.heard)}` : 'all silent'}` : '';
  const pinned = `Experiment · ${cut(e.title, 60)}${e.status ? ` · ${e.status}` : ''}${play}`;
  const film = e.film ? `${e.film}${known(e.film) ? '' : ' (not a film the harness knows)'}` : 'none';
  const winner = e.winner ? `${e.winner}${nameOf(e.winner) && nameOf(e.winner) !== e.winner ? ` (${nameOf(e.winner)})` : ''}` : 'not chosen yet';
  const lines = [
    `File: ${view.root}/${e.id}/experiment.json`,
    `Title: ${one(e.title)}`,
    e.question ? `Question: ${one(e.question)}` : '',
    `Film: ${film}${e.shot ? ` · shot: ${one(e.shot)}` : ''}`,
    `Status: ${e.status ?? 'not written'}`,
    e.variants.length ? `Ways:\n${e.variants.map(wayLine).join('\n')}` : 'Ways: none written yet',
    view.total || view.expected ? `Cost: ${[view.total, view.expected ? `${view.expected} more expected` : ''].filter(Boolean).join(' · ')}` : '',
    `Winner: ${winner}`,
    e.verdict ? `Verdict: ${one(e.verdict)}` : '',
  ].filter(Boolean);
  return { pinned, kind: 'experiment', chip: { id: EXPERIMENT_CHIP, label: `Experiment ${e.id}`, ref: lines.join('\n') } };
}
