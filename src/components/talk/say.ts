// What a talk's page says about how things stand, in words. Plain functions (scripts/talk-page-test.ts).
import type { TalkPart, TalkView } from '@/lib/talk';
import { clock, plural } from '@/components/record/parts';
import type { Hole, RecorderState } from '@/components/record/recorder';
import type { Sending } from './sending';
import type { Learnt } from './dark';
import type { Gap, Last } from './useTalk';

/** "part 2", by the number the view gives it (`n`), never by its id. */
export const partWords = (n: number): string => `part ${n}`;
export const big = (s: string): string => s.replace(/^./, (c) => c.toUpperCase());

/** "3 parts, 8:40": of what counts, with what is on its way. */
export function countWords(view: TalkView, sending: readonly Sending[]): string {
  const lengths = [...view.parts.filter((p) => !p.out), ...sending.flatMap((s) => (s.ended && !s.part && !view.parts.some((p) => p.take === s.take) ? [s.ended] : []))].map((x) => x.seconds);
  return lengths.length ? `${plural(lengths.length, 'part')}, ${clock(lengths.reduce((a, b) => a + b, 0))}` : 'Nothing recorded yet';
}

/** Of sound that is in the page alone. */
export const STAY = 'Keep this page open until it’s saved.';

/** What keeps the sound from the Mac, and what to do. `runs`: it records now. */
export function troubleWords(sending: readonly Sending[], runs: boolean): string | undefined {
  const s = sending.find((x) => x.trouble && x.trouble !== 'refused' && x.trouble !== 'gone');
  const go = runs ? 'Recording goes on. ' : '';
  if (runs && sending.some((x) => x.trouble === 'gone')) return `${go}This talk is not on your Mac any more. ${sending.some((x) => x.loose) ? 'Keep this page open afterwards.' : 'What you say is kept on this phone.'}`;
  const loose = sending.some((x) => x.loose);
  if (!s) return loose ? STAY : undefined;
  const why = s.trouble === 'away' ? 'Your Mac doesn’t answer.' : s.trouble === 'room' ? 'Your Mac has no room for it: free some space there.' : s.why ?? 'Your Mac can’t take it now.';
  return `${go}${why} ${loose ? STAY : runs ? 'What you say is kept on this phone.' : 'It’s kept on this phone, and goes up when this page is open and your Mac takes it.'}`;
}

/** Whether all that was recorded on this page is on the Mac, or all of one recording. Whatever says safe, saved, kept or done asks this. */
export const onMac = (sending: readonly Sending[], take?: string): boolean => !sending.some((s) => take === undefined || s.take === take);
/** Whether everything of this talk is on the Mac: nothing is held here, and nothing in another tab of this phone (`elsewhere`, unknown until the
 *  first look). */
export const allOnMac = (sending: readonly Sending[], elsewhere: number | undefined): boolean => onMac(sending) && elsewhere === 0;
const ELSEWHERE = 'A recording is still in another tab of this page. Open that tab, or close it.';
/** The Mac can't use it and the phone has no more of it, or its talk is gone: only the owner can do something about it now. */
export const givenUp = (s: Sending): boolean => (s.trouble === 'refused' && !!s.last) || s.trouble === 'gone';
/** A recording's own length is this near to the time it took, when nothing of it is missing: two clocks are never quite in step. */
const near = (seconds: number): number => 1 + seconds * 0.005;

const FEW = 3;
/** What the phone kept from us: nobody would know from the sound alone. `has`: how long it is on the Mac, which counts the sound itself; a
 *  guess that this proves wrong is not said. `took`: how long it is by the page's count. */
export function holeWords(holes: readonly Hole[] | undefined, took?: number, has?: number): string | undefined {
  const missing = (holes ?? []).reduce((s, h) => s + h.seconds, 0);
  const real = (holes ?? []).filter((h) => !h.guess || has === undefined || took === undefined || has < took + missing / 2);
  if (!real.length) return undefined;
  const sure = real.every((h) => !h.guess);
  // of many short ones the longest, in their order
  const least = [...real].sort((a, b) => b.seconds - a.seconds)[FEW - 1]?.seconds ?? 0;
  const named = real.filter((h) => h.seconds >= least).slice(0, FEW);
  return `Your phone ${sure ? 'switched' : 'seems to have switched'} the microphone off ${named.map((h) => `at ${clock(h.at)}, for ${h.guess ? 'about ' : ''}${clock(Math.max(1, h.seconds))}`).join(', and ')}${real.length > named.length ? `, and ${plural(real.length - named.length, 'more time')}` : ''}. Say that ${real.length > 1 ? 'again' : 'bit again'}.`;
}
/** The microphone was taken away in the middle, and the talk went on by itself. */
export const gapWords = ({ seconds }: Gap): string => `Your phone took the microphone away for ${clock(Math.max(1, seconds))}. This is a new part, and it records. Say again what you said meanwhile.`;
const AUTO_LOCK = 'To keep the screen on: Settings, Display & Brightness, Auto-Lock, Never.';
/** What the owner needs to know of the screen. `dims`: it can't be kept on now, undefined when nobody has asked yet (then nothing is said but
 *  what this phone has shown before). */
export function screenWords({ dark, lock }: Learnt, dims: boolean | undefined, canLock = true): { text: string; bad?: true } | undefined {
  if (dims === undefined) return dark || (lock !== false && canLock) ? undefined : { text: `Your screen may go dark while you talk. ${AUTO_LOCK}`, bad: true };
  if (dark) return { text: dims ? 'Your screen may go dark. That’s fine: the recording goes on.' : 'You can let the screen go dark: the recording goes on.' };
  return dims ? { text: `Your screen may go dark while you talk. ${AUTO_LOCK}`, bad: true } : { text: 'The screen stays on by itself. Don’t lock your phone while you talk.' };
}

/** "42 minutes", "1 hour and 5 minutes". */
const long = (seconds: number): string => {
  const [h, m] = [Math.floor(Math.round(seconds / 60) / 60), Math.round(seconds / 60) % 60];
  return [h && plural(h, 'hour'), (!h || m) && plural(m, 'minute')].filter(Boolean).join(' and ');
};

/** What came of the last recording. `bad`: it isn't what the owner asked for. Kept is said when the Mac has it, and only up to where it has it. */
export function lastWords(last: Last | undefined, mic: RecorderState, view: TalkView, sending: readonly Sending[]): { text: string; bad?: true } | undefined {
  if (!last) {
    if (mic.problem === 'silent') return { text: 'That was too short to keep.', bad: true };
    return mic.problem === 'cut' ? { text: 'It stopped before anything could be kept. Say it again.', bad: true } : undefined;
  }
  const { take, how, old, never, file, away } = last;
  const part = onMac(sending, take) ? view.parts.find((p) => p.take === take || p.others?.some((o) => o.take === take)) : undefined;
  const beside = part?.others?.find((o) => o.take === take);
  const has = part && (beside ?? part).seconds;
  // of a file the Mac has checked every byte
  const seconds = file ? has ?? last.seconds : last.seconds;
  const whole = has !== undefined && has > seconds - near(seconds);
  const where = part && beside && `${how === 'cut' ? 'It' : 'The new one'} is kept under ${partWords(part.n)}${whole ? '' : `, up to ${clock(has!)}`}, where the other one still counts.`;
  if (never) return { text: `${old ? big(partWords(view.parts.find((p) => p.part === old.part)?.n ?? old.n)) : 'The old one'} stays as it was.${beside ? ` The new one, ${clock(has!)}, is kept under it.` : ''}` };
  if (how === 'cut') return { text: [away ? `Your phone switched the microphone off at ${clock(seconds)}, for ${long(away)}, so the recording ended there.` : `Your phone stopped the recording at ${clock(seconds)}.`, where ?? (part && (whole ? 'Everything up to there is kept.' : `It is kept up to ${clock(has!)}.`)), away && 'Press Go on to talk on.'].filter(Boolean).join(' '), bad: true };
  if (part && !whole) return { text: where ?? `${big(partWords(part.n))} is saved, but only ${clock(has!)} of ${clock(seconds)} is in it. Listen to it.`, bad: true };
  if (how === 'full') return { text: part ? 'This part is full, and kept.' : 'This part is full.' };
  return part && { text: where ?? `${big(partWords(part.n))} is saved, ${clock(seconds)}.` };

}

/** How far one that ended is on its way, in a hundred: said of a file from elsewhere, which begins from nothing. */
export const farOf = ({ file, saved, ended }: Sending): string => (file && ended?.seconds && saved ? ` ${Math.min(99, Math.floor((100 * saved) / ended.seconds))}%` : '');

/** The new recording of a part is much shorter than the old one: the question, and the new one's id once it can be answered. */
export function askWhich(last: Last | undefined, view: TalkView, sending: readonly Sending[]): { text: string; id?: string } | undefined {
  if (!last?.ask || !last.old) return undefined;
  const id = onMac(sending, last.take) ? view.parts.find((p) => p.part === last.old?.part)?.others?.find((o) => o.take === last.take)?.id : undefined;
  return { text: `The new one is ${clock(last.seconds)}, and the old one ${clock(last.old.seconds)}. ${id ? 'Which one do you want?' : 'The old one counts until the new one is on your Mac.'}`, id };
}

/** On the list of talks: what of this one is only here. */
export function unsentWords(sending: readonly Sending[]): string | undefined {
  if (!sending.length) return undefined;
  const long = sending.reduce((s, x) => s + (x.ended?.seconds ?? 0), 0);
  if (sending.every(givenUp)) return 'A recording of it is not on your Mac. Open the talk to try it again.';
  return `${long >= 1 ? clock(long) : 'Something'} of it is not on your Mac yet. ${sending.some((s) => s.loose) ? STAY : 'It’s kept on this phone, and goes up from here.'}`;
}

/** Under "I'm done", before it is pressed. */
export function beforeDone(sending: readonly Sending[], elsewhere: number | undefined): string {
  if (allOnMac(sending, elsewhere)) return 'You can still add a part afterwards.';
  if (onMac(sending) && elsewhere) return ELSEWHERE;
  return sending.every(givenUp) ? 'A recording above is not on your Mac. Try it again, or remove it.' : 'First, everything has to be on your Mac.';
}

/** After "I'm done". A text is promised only where somebody writes it, and nothing is safe that is only in this page. */
export function doneWords(view: TalkView, sending: readonly Sending[], elsewhere: number | undefined): string {
  const back = 'Go back to the chat and say you’re done.';
  if (!onMac(sending)) return `Not everything is on your Mac yet. ${sending.every(givenUp) ? 'Try the recording above again, or remove it.' : sending.some((s) => s.loose) ? STAY : 'The rest goes up while this page is open.'}`;
  if (elsewhere === undefined) return 'Looking for sound that is still on this phone…';
  if (elsewhere) return ELSEWHERE;
  if (view.coming.length) return 'A part is still on its way to your Mac.';
  if (view.complete) return `All written down. ${back}`;
  const mine = view.parts.filter((p) => !p.out);
  const is = (...states: TalkPart['state'][]) => mine.filter((p) => states.includes(p.state)).length;
  if (!is('waits', 'writing')) return `It’s all safe on your Mac. ${is('failed') ? 'Not all of it is written down: press Try again at that part.' : back}`;
  return `Your Mac is writing it down: ${is('written', 'nothing')} of ${plural(mine.length, 'part')}.`;
}

/** After "Use the new one", until the Mac has heard of it. `loose`: only this page knows. */
export const wishWords = (loose?: boolean): string => `The new one counts as soon as this page reaches your Mac.${loose ? ' Keep it open until then.' : ''}`;
