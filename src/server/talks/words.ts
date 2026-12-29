// Where each recording's words stand, by the files of the studio's talk.py (its docstring has them): transcript.json, and
// recordings/P02-1.hearing.json while one is written down or when that did not work. Read only: write.ts has it done.
import path from 'node:path';
import type { TalkPart, TalkWord } from '@/lib/talk';
import { harnessConfig } from '../config';
import { asNumber, asRecord, asString, exists } from '../films/util';
import { alive, sinceStart } from '../record/alive';
import { shared } from '../record/shared';
import { readText } from './files';
import type { PageFile, Recording, Talk } from './store';

/** What this app is about to do: `wanted`: has its turn coming · `again`: also when its words are there · `broken`: the tool did not even begin ·
 *  `writing`, `next`: the transcript that is made, and the one after it · `tried`: when one last did not work. */
export const now = shared('__hhTalkWords', 2, { wanted: new Set<string>(), again: new Set<string>(), broken: new Map<string, string>(), writing: new Map<string, Promise<void>>(), next: new Map<string, Promise<void>>(), tried: new Map<string, number>() });
export const keyOf = (t: Pick<Talk, 'slug'>, r: Pick<Recording, 'id' | 'language'>): string => `${t.slug}/${r.id}/${r.language}`;

type Json = Record<string, unknown>;
/** One that is a link is not followed (files.ts), and is as if it were not there: the studio's tool refuses it, too, and says so. */
const json = async (t: Talk, rel: string): Promise<Json | undefined> => { try { return asRecord(JSON.parse((await readText(t.dir, rel)) ?? '')); } catch { return undefined; } };
const items = (x: unknown): Json[] => (Array.isArray(x) ? x : []).flatMap((i) => { const r = asRecord(i); return r ? [r] : []; });

export interface Transcript { /** What it was made from: which recordings, left out or not, the page's `rev`, and whether it is done. */ of: string; rev: number; complete: boolean; parts: Map<string, Json> }
export async function readTranscript(t: Talk): Promise<Transcript | undefined> {
  const T = await json(t, 'transcript.json');
  if (!T) return undefined;
  const [parts, out] = [items(T.parts), items(T.left_out)];
  const ids = (xs: Json[]) => xs.map((p) => asString(p.recording) ?? '').join();
  // one of an older talk.py is made again: the page needs what stands in this one
  return { of: `${String(T.version)}:${String(T.rev)}:${ids(parts)}:${ids(out)}:${String(T.done)}`, rev: asNumber(T.rev) ?? -1, complete: T.complete === true, parts: new Map([...parts, ...out].map((p) => [asString(p.recording) ?? '', p])) };
}
/** The same of the page now: a transcript that says something else is made again. */
export const pageOf = (page: PageFile): string => {
  const ids = (out: boolean) => page.parts.filter((p) => !!p.out === out).map((p) => p.counts).join();
  return `2:${page.rev}:${ids(false)}:${ids(true)}:${!!page.done}`;
};

/** Whether anybody can write one down here: the studio's tool is there. */
export const canWrite = (): Promise<boolean> => exists(path.join(harnessConfig().filmRepo, 'tools', 'voices', 'talk.py'));

interface Hearing { pid?: number; since?: string; until?: string; percent?: number; fetching?: number; failed?: string; tries: number }
export async function hearingOf(t: Talk, r: Recording): Promise<Hearing | undefined> {
  const h = await json(t, `recordings/${r.id}.hearing.json`);
  if (!h || h.language !== r.language) return undefined;
  return { pid: asNumber(h.pid), since: asString(h.since), until: asString(h.until), percent: asNumber(h.percent), fetching: asNumber(h.fetching), failed: asString(h.failed), tries: asNumber(h.tries) ?? 1 };
}
/** By its number, unless another process has that by now: it began before the Mac was started, or would have stopped itself long ago. */
const runs = (h: Hearing): boolean => h.pid !== undefined && sinceStart(h.since) < Infinity && Date.now() < Date.parse(h.until ?? '') + 60_000 && alive(h.pid);
/** It died this often: something in the recording kills it, and no look tries again by itself. */
const TRIES = 3;

/** Its paragraphs, each with its words; those of one mend are one place. */
function paragraphsOf(p: Json): NonNullable<TalkPart['text']> {
  const words = items(p.words);
  return items(p.text).map((x, i, all) => {
    const [first, end] = [asNumber(x.first), asNumber(all[i + 1]?.first) ?? words.length];
    const own = first === undefined ? undefined : words.slice(first, end).reduce<TalkWord[]>((out, w) => {
      const [n, text] = [asNumber(w.n) ?? 0, asString(w.text) ?? ''];
      const [last, heard] = [out.at(-1), asString(w.heard)];
      if (heard !== undefined && last?.heard !== undefined && last.n === n) return [...out.slice(0, -1), { ...last, text: `${last.text} ${text}` }];
      out.push({ n, to: asNumber(w.to) ?? n, text, ...(w.unsure === true ? { unsure: true as const } : {}), ...(heard !== undefined ? { heard } : {}) });
      return out;
    }, []);
    return { at: asNumber(x.at) ?? 0, text: asString(x.text) ?? '', ...(own ? { words: own } : {}) };
  });
}

const gapsOf = (p: Json): Pick<TalkPart, 'unwritten'> => {
  const gaps = items(p.without_words).map((x) => ({ at: asNumber(x.at) ?? 0, to: asNumber(x.to) ?? 0 }));
  return gaps.length ? { unwritten: gaps } : {};
};

export type Words = Pick<TalkPart, 'state' | 'percent' | 'why' | 'text' | 'unwritten'>;
export async function wordsOf(t: Talk, r: Recording, transcript: Transcript | undefined): Promise<Words> {
  const key = keyOf(t, r);
  const h = await hearingOf(t, r);
  if (h && runs(h)) return { state: 'writing', percent: h.percent ?? 0, ...(h.fetching ? { why: `A model of ${h.fetching} GB comes to your Mac first, this once.` } : {}) };
  if (now.again.has(key)) return { state: 'waits' };
  const p = transcript?.parts.get(r.id);
  if (p?.language === r.language && p.state === 'nothing') return { state: 'nothing', ...gapsOf(p) };
  if (p?.language === r.language && p.state === 'written') return { state: 'written', text: paragraphsOf(p), ...gapsOf(p) };
  if (h?.failed) return { state: 'failed', why: h.failed };
  if (h?.pid !== undefined && h.tries >= TRIES) return { state: 'failed', why: `It stopped ${TRIES} times before it was through.` };
  const broken = now.broken.get(key);
  return broken ? { state: 'failed', why: broken } : { state: 'waits' };
}
/** Whether any recording of a talk is being written down, by whoever began it. */
export async function writes(t: Talk, page: PageFile): Promise<boolean> {
  const hs = await Promise.all(page.parts.flatMap((p) => p.recordings).map((r) => hearingOf(t, r)));
  return hs.some((h) => h && runs(h));
}
