// How far a part of a talk is written down, in the page's words. No React, so that it is tested (scripts/talk-test.ts).
import type { TalkPart } from '@/lib/talk';

/** How far a part's words are, in one sentence; nothing when they are there, or nobody writes them down. */
export function wordsState({ state, percent, why }: Pick<TalkPart, 'state' | 'percent' | 'why'>): string {
  switch (state) {
    case 'waits': return 'Your Mac writes it down soon.';
    case 'writing': return why ?? `Your Mac is writing it down: ${percent ?? 0} %`;
    case 'nothing': return 'No words were heard in it.';
    case 'failed': return `Not written down yet.${why ? ` ${why}` : ''} The recording is safe.`;
    default: return '';
  }
}
