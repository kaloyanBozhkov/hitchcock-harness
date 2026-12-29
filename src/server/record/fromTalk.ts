// A film made from the owner's talk (src/server/talks/): the lines they said there already, word for word, are on the record page as
// recorded (#253). The studio's list says where each one is (record_page.py make --talk); its talk_lines.py cuts it out into
// audio/own/V05-talk-1.wav. That reads the talk only, and never loads voices/spec.py, so no press is needed: it goes on behind a look at
// the page (state.ts cutFromTalk), one line at a time.
// One that runs on into the next word there can't be cut out cleanly: the list says so, and the page asks for it, with that place to hear.
// It never takes the place of something the owner recorded, on this page or in the chat. One of its own is made anew only when the line's
// words changed.
import type { FilmTarget } from '../actions/film';
import { asNumber, asRecord, asString } from '../films/util';
import { inQueue, voiceTool } from './queue';
import { shared } from './shared';
import type { List, ListLine } from './sheet';

const TOOL_MS = 120_000;
/** `gone`: places in a talk that gave nothing, until the app starts again or the list has another; `busy`: films whose lines are being cut. */
const now = shared('__hhRecordTalk', 1, { gone: new Set<string>(), busy: new Set<string>() });
const keyOf = (film: FilmTarget, list: List, l: ListLine): string => `${film.dir} ${l.id} ${list.talk} ${l.talk?.recording} ${l.talk?.words} ${l.fold}`;
const isCut = (file: string): boolean => /^audio\/own\/V\d+[A-Za-z]?-talk-\d+\.wav$/.test(file);

/** Whether a line is still to be cut out of the talk. `take`: what it has on the page; `built`: the recording the film's line was made from. */
export function inTalk(film: FilmTarget, list: List, l: ListLine, take: { from?: 'talk'; fold: string } | undefined, built: string | undefined): boolean {
  if (!list.talk || !l.talk || l.talk.runsOn || !l.words || now.gone.has(keyOf(film, list, l))) return false;
  return take ? take.from === 'talk' && take.fold !== l.fold : built === undefined || isCut(built);
}

async function cut(film: FilmTarget, list: List, line: ListLine): Promise<{ file: string; seconds: number } | undefined> {
  const got = await voiceTool(film, 'talk_lines.py', ['cut', '--film', film.dir, '--line', line.id], TOOL_MS);
  let made: Record<string, unknown> | undefined;
  try { made = 'out' in got ? asRecord(JSON.parse(got.out.trim().split('\n').at(-1) ?? '')) : undefined; } catch { /* said below */ }
  const [file, seconds] = [asString(made?.file), asNumber(made?.seconds)];
  if (made?.state === 'cut' && file && isCut(file) && seconds && made.fold === line.fold) return { file, seconds };
  now.gone.add(keyOf(film, list, line));                                     // it is recorded on the page, as any line
  console.warn(`[record page] ${film.slug}, ${line.id} did not come out of the talk: ${'why' in got ? got.why : made?.state === 'gone' ? 'it is not there any more' : 'its answer does not read'}`);
  return undefined;
}

/** Cuts line after line, each in its turn, while `first` names one; `keep` writes the cut down. One run a film. */
export function cutEach(film: FilmTarget, first: () => Promise<{ list: List; line: ListLine } | undefined>, keep: (line: ListLine, made: { file: string; seconds: number }) => Promise<void>): void {
  if (now.busy.has(film.slug)) return;
  now.busy.add(film.slug);
  const next = async (): Promise<void> => {
    let at: { list: List; line: ListLine } | undefined;
    try {
      at = await first();
      if (at) { const made = await cut(film, at.list, at.line); if (made) await keep(at.line, made); }
    } catch (e) {
      console.error(`[record page] ${film.slug}, its talk:`, e);
      if (at) now.gone.add(keyOf(film, at.list, at.line));
    }
    if (at) inQueue(next); else now.busy.delete(film.slug);
  };
  inQueue(next);
}
