// What made a take, shown for every take in the timeline: the model and the size it was asked for at, as the take's record of what was
// sent says (record_sent.py's <G>-take<N>-sent.json), else its job file and spend.md row, else the card that shows it.
// Never from the file's name: a take named -480p can be 1920x1080. Pure: the server's reader
// (server/films/read/takeMade.ts) and the Edit page share it, and scripts/film-status.ts prints the same.
import type { SentRecord } from '@/server/types';
import { modelOf, type LandedTake } from '@/components/takes/landed';

/** The model and size a take was made with. `from`: where it was read. */
export interface TakeMade {
  /** "Seedance 2.5", "Happy Wan", or the model's own name as written. */
  model?: string;
  /** "480p", "1080p": the size asked for. */
  size?: string;
  /** Sent as a draft. */
  draft?: boolean;
  from: 'sent' | 'spend.md' | 'card';
}

/** The parts of a spend.md row this needs (server/films/read/spend.ts SpendLineX). */
export interface MadeRow { service: string; more: { label?: string } }

/** Job id, model, size, draft and prompt version of one take, from the best source there is, in this order: the record
 *  of what was sent; the job file's spend row or card (readLanded's `spend`); the sent record's job's spend row. */
export function madeOf(sent: SentRecord | undefined, l: LandedTake | undefined, byJob: Map<string, MadeRow>): TakeMade & { job?: string; pv?: string } | undefined {
  const job = sent?.jobId ?? l?.job;
  const row = job ? byJob.get(job) ?? byJob.get(job.slice(0, 8)) : undefined;
  const fromRow = row ? modelOf(row.service) : undefined;
  const model = sent?.model ? modelOf(sent.model).model ?? sent.model : l?.spend?.model ?? fromRow?.model;
  const size = sent?.settings.resolution ?? l?.spend?.res ?? fromRow?.res;
  const draft = sent?.model || sent?.settings.resolution ? sent.settings.draft : l?.spend ? l.spend.draft : fromRow?.draft;
  const pv = sent?.prompt.version ?? /\bprompt\s+(v\d+[\w-]*)/i.exec(row?.more.label ?? '')?.[1];
  const from: TakeMade['from'] = sent?.model || sent?.settings.resolution ? 'sent' : l?.spend ? l.spend.from : 'spend.md';
  if (!model && !size) return job || pv ? { job, pv, from } : undefined;
  return { ...(job ? { job } : {}), ...(pv ? { pv } : {}), ...(model ? { model } : {}), ...(size ? { size } : {}), ...(draft ? { draft } : {}), from };
}

/** "Seedance 2.5 · 480p draft", "Happy Wan · 1080p", "Seedance 2.5". Undefined when neither is known. */
export function madeWords(m: TakeMade | undefined): string | undefined {
  if (!m || (!m.model && !m.size)) return undefined;
  const size = m.size ? `${m.size}${m.draft ? ' draft' : ''}` : m.draft ? 'draft' : undefined;
  return [m.model, size].filter(Boolean).join(' · ');
}

/** Where it was read, for the line's tooltip. */
export const MADE_FROM: Record<TakeMade['from'], string> = {
  sent: 'the take\'s record of what was sent',
  'spend.md': 'the take\'s spend.md row',
  card: 'the card that shows the take',
};
