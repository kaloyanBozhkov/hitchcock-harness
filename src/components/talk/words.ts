// How far a part of a talk is written down, in the page's words. No React, so that it is tested (scripts/talk-test.ts).
import type { TalkPart } from '@/lib/talk';

/** How far a part's words are, in one sentence; nothing when they are there, or nobody writes them down. */
export function wordsState({ state, percent, why, unwritten }: Pick<TalkPart, 'state' | 'percent' | 'why' | 'unwritten'>): string {
  switch (state) {
    case 'waits': return 'Your Mac writes it down soon.';
    case 'writing': return why ?? `Your Mac is writing it down: ${percent ?? 0} %`;
    // what was heard and not written has its own words
    case 'nothing': return unwritten?.length ? '' : 'No words were heard in it.';
    case 'failed': return `Not written down yet.${why ? ` ${why}` : ''} The recording is safe.`;
    default: return '';
  }
}

export const clock = (s: number): string => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
/** Something was said there, and nobody would know: Whisper leaves out speech now and then. */
export const unwrittenWords = ({ at, to }: { at: number; to: number }): string =>
  `From ${clock(at)} to ${clock(to)} your Mac heard a voice but wrote no words. Listen, and say it again if it matters.`;
