// What a talk's page says about how things stand, in words. Plain functions (scripts/talk-page-test.ts).
import type { TalkPart, TalkView } from '@/lib/talk';
import { clock, plural } from '@/components/record/parts';
import type { RecorderState } from '@/components/record/recorder';
import type { Sending } from './sending';
import type { Last } from './useTalk';

/** "P02" → "part 2". */
export const partWords = (part: string): string => `part ${Number(part.slice(1))}`;
export const big = (s: string): string => s.replace(/^./, (c) => c.toUpperCase());

/** "3 parts, 8:40": of what counts, with what is on its way. */
export function countWords(view: TalkView, sending: readonly Sending[]): string {
  const lengths = [...view.parts.filter((p) => !p.out), ...sending.flatMap((s) => (s.ended && !s.part && !view.parts.some((p) => p.take === s.take) ? [s.ended] : []))].map((x) => x.seconds);
  return lengths.length ? `${plural(lengths.length, 'part')}, ${clock(lengths.reduce((a, b) => a + b, 0))}` : 'Nothing recorded yet';
}

/** What keeps the sound from the Mac, and what to do. `runs`: it records now. */
export function troubleWords(sending: readonly Sending[], runs: boolean): string | undefined {
  const s = sending.find((x) => x.trouble && x.trouble !== 'refused');
  const go = runs ? 'Recording goes on. ' : '';
  if (s?.trouble === 'away') return `${go}Your Mac doesn’t answer: keep this page open.${runs ? '' : ' The rest goes up by itself.'}`;
  if (s?.trouble === 'room') return `${go}Your Mac has no room for it. Free some space there, and keep this page open.`;
  return s && `${go}${s.why ?? 'Your Mac can’t take it now.'} Keep this page open.`;
}

/** What came of the last recording. `bad`: it isn't what the owner asked for. */
export function lastWords(last: Last | undefined, mic: RecorderState, view: TalkView): { text: string; bad?: true } | undefined {
  if (!last) {
    if (mic.problem === 'silent') return { text: 'That was too short to keep.', bad: true };
    return mic.problem === 'cut' ? { text: 'It stopped before anything was recorded. Try again.', bad: true } : undefined;
  }
  const counts = view.parts.find((p) => p.take === last.take);
  const beside = view.parts.find((p) => p.others?.some((o) => o.take === last.take));
  if (last.how === 'cut') return { text: `Your phone stopped the recording at ${clock(last.seconds)}. ${beside ? `It is kept under ${partWords(beside.part)}, where the longer one still counts.` : 'Everything up to there is kept.'}`, bad: true };
  if (last.how === 'full') return { text: 'This part is full, and kept.' };
  // a part that has less of it is not what was recorded last: the rest came as a part of its own (sending.ts)
  return counts && counts.seconds > last.seconds - 2 ? { text: `${big(partWords(counts.part))} is saved, ${clock(last.seconds)}.` } : undefined;
}

/** After "I'm done". A text is promised only where somebody writes it. */
export function doneWords(view: TalkView): string {
  const back = 'Go back to the chat and say you’re done.';
  if (view.complete) return `All written down. ${back}`;
  const mine = view.parts.filter((p) => !p.out);
  const is = (...states: TalkPart['state'][]) => mine.filter((p) => states.includes(p.state)).length;
  if (!is('waits', 'writing')) return `It’s all safe on your Mac. ${back}`;
  return `Your Mac is writing it down: ${is('written', 'nothing')} of ${plural(mine.length, 'part')}.`;
}
