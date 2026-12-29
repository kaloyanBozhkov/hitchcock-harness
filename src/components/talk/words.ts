// How far a talk is written down, in the page's words. No React, so that each is tested (scripts/talk-test.ts).
import type { TalkPart, TalkView } from '@/lib/talk';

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

/** Once the owner is done: how many parts are written down, or what to do now that all are. */
export function writtenSoFar({ done, complete, parts, coming }: Pick<TalkView, 'done' | 'complete' | 'parts' | 'coming'>): string {
  if (!done) return '';
  if (complete) return 'All written down. Go back to the chat and say you’re done.';
  const counts = parts.filter((p) => !p.out);
  const there = counts.filter((p) => p.state === 'written' || p.state === 'nothing').length;
  if (counts.some((p) => p.state === 'waits' || p.state === 'writing') || coming.length) return `Your Mac is writing it down: ${there} of ${counts.length} parts.`;
  // kept: this Mac writes nothing down; failed: it said so at the part
  return counts.length ? 'Everything is on your Mac. Go back to the chat and say you’re done.' : '';
}
