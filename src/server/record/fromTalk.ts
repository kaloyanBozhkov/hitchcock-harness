// A film made from the owner's talk (src/server/talks/): the lines they said there already, word for word, are on the record page as
// recorded (#253). The studio's list says where each one is (record_page.py make --talk); its talk_lines.py cuts it out into
// audio/own/V05-talk-1.wav. That reads the talk only, and never loads voices/spec.py, so no press is needed: it goes on behind a look at
// the page (state.ts cutFromTalk), one line at a time.
// One that can't be cut out cleanly (it runs on into the next word there, say) is to be recorded: the list or the tool says why, and so does the
// page, with that place to hear. One that did not work is tried again at a later look, TRIES times.
// A cut never takes the place of something the owner recorded, on this page or in the chat, and it counts only while the list still has its place.
import type { FilmTarget } from '../actions/film';
import { asNumber, asRecord, asString } from '../films/util';
import { inQueue, voiceTool } from './queue';
import { shared } from './shared';
import type { InTalk, List, ListLine } from './sheet';

const TOOL_MS = 120_000;
const TRIES = 3;
const againMs = (): number => Number(process.env.HARNESS_TALK_AGAIN_MS) || 60_000;
/** Why a line that is in the talk is to be recorded all the same: the studio's words for it (sheet.ts InTalk) · gone: the talk changed since the
 *  list was made · failed: it did not work, TRIES times. */
export type NotTaken = NonNullable<InTalk['why']> | 'gone' | 'failed';
/** `known`: what became of a place in a talk, until the app starts again; `busy`: films whose lines are being cut. */
const now = shared('__hhRecordTalk', 1, { known: new Map<string, { why?: NotTaken; tries: number; at: number }>(), busy: new Set<string>() });
/** A line's place in the talk, as one word. */
export const placeOf = (list: List, l: ListLine): string | undefined => l.talk && `${list.talk} ${l.talk.recording} ${l.talk.words}`;
const keyOf = (film: FilmTarget, list: List, l: ListLine): string => `${film.dir} ${l.id} ${placeOf(list, l)} ${l.fold}`;
/** Whether a recording in audio/own/ was cut out of a talk, and not made by the owner for the film. */
export const isCut = (file: string): boolean => /^audio\/own\/V\d+[A-Za-z]?-talk-\d+\.wav$/.test(file);

export const whyNot = (film: FilmTarget, list: List, l: ListLine): NotTaken | undefined => (l.talk ? l.talk.why ?? now.known.get(keyOf(film, list, l))?.why : undefined);

/** Whether a line is still to be cut out of the talk. `take`: what it has on the page; `built`: the recording the film's line was made from. */
export function toCome(film: FilmTarget, list: List, l: ListLine, take: { from?: 'talk'; words: string; fold: string } | undefined, built: string | undefined): boolean {
  if (!list.talk || !l.talk || !l.words || whyNot(film, list, l)) return false;
  const had = now.known.get(keyOf(film, list, l));
  if (had && Date.now() - had.at < againMs()) return false;
  if (built !== undefined && !isCut(built)) return false;
  return !take || (take.from === 'talk' && take.fold !== l.fold && take.words !== l.words);
}

async function cut(film: FilmTarget, list: List, line: ListLine): Promise<{ file: string; seconds: number } | undefined> {
  const key = keyOf(film, list, line);
  const tries = (now.known.get(key)?.tries ?? 0) + 1;
  const got = await voiceTool(film, 'talk_lines.py', ['cut', '--film', film.dir, '--line', line.id], TOOL_MS);
  let made: Record<string, unknown> | undefined;
  try { made = 'out' in got ? asRecord(JSON.parse(got.out.trim().split('\n').at(-1) ?? '')) : undefined; } catch { /* said below */ }
  const [file, seconds] = [asString(made?.file), asNumber(made?.seconds)];
  if (made?.state === 'cut' && file && isCut(file) && seconds && made.fold === line.fold) { now.known.delete(key); return { file, seconds }; }
  const why = made?.state === 'gone' || made?.state === 'cut' ? 'gone' : made?.state === 'record' && (made.why === 'runs on' || made.why === 'unwritten' || made.why === 'pause') ? made.why : undefined;
  now.known.set(key, { tries, at: Date.now(), ...(why ? { why } : tries >= TRIES ? { why: 'failed' as const } : {}) });
  console.warn(`[record page] ${film.slug}, ${line.id} did not come out of the talk: ${why ?? ('why' in got ? got.why : 'its answer does not read')}`);
  return undefined;
}

/** Cuts line after line, each in its turn, while `first` names one; `keep` writes the cut down. One run a film. */
export function cutEach(film: FilmTarget, first: () => Promise<{ list: List; line: ListLine } | undefined>, keep: (list: List, line: ListLine, made: { file: string; seconds: number }) => Promise<void>): void {
  if (now.busy.has(film.slug)) return;
  now.busy.add(film.slug);
  const next = async (): Promise<void> => {
    let at: { list: List; line: ListLine } | undefined;
    try {
      at = await first();
      if (at) { const made = await cut(film, at.list, at.line); if (made) await keep(at.list, at.line, made); }
    } catch (e) {
      console.error(`[record page] ${film.slug}, its talk:`, e);
      at = undefined;                                                       // at the next look
    }
    if (at) inQueue(next); else now.busy.delete(film.slug);
  };
  inQueue(next);
}
