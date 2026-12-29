// What this phone does when its screen goes dark while it records, learnt from its own recordings (lib/talk.ts Seen) and kept in the browser.
// The page tells the owner that a dark screen is fine only where it was so.
import type { Seen } from '@/lib/talk';

/** Out of sight for less, a recording proves nothing. */
const LONG = 20;
const total = (spans: Seen['hidden'], end: number): number => spans.reduce((s, [a, b]) => s + (b ?? end) - a, 0);

/** Whether the sound went on in the dark; undefined when this recording can't tell. */
export function darkWorks({ seconds, hidden, muted, still, dark, bytes }: Seen): boolean | undefined {
  const away = total(hidden, seconds);
  const during = (spans: Seen['hidden']) => spans.some(([a, b]) => hidden.some(([x, y]) => a < (y ?? seconds) + 1 && (b ?? seconds) > x - 1));
  if (!hidden.length) return undefined;
  if (during(muted)) return false;
  if (away < LONG || !bytes) return undefined;
  // as much sound a second as altogether, but for what lay in the recorder when the page was seen again
  return dark.bytes >= (bytes / seconds) * (away - 12) * 0.6 && total(still, seconds) < away / 2;
}
/** Whether the phone gave the screen lock at all; undefined when it was not asked. */
export const lockGiven = ({ lock }: Seen): boolean | undefined => (lock.length ? lock.some(([, what]) => what === 'on') : undefined);

/** Going on without a tap is for the one who was just talking: within so long after the microphone was taken away, and so many times since the
 *  last tap. Later nobody knows who is in the room. */
const ALONE_MS = 2 * 60 * 1000;
const ALONE_TIMES = 3;
export const goesOnAlone = (takenAt: number, now: number, starts: number): boolean => now >= takenAt && now - takenAt <= ALONE_MS && starts < ALONE_TIMES;

const KEY = 'talk-dark';
export interface Learnt { /** A dark screen is fine. */ dark?: boolean; /** The screen can be kept on. */ lock?: boolean }
const NOTHING: Learnt = {};
let known: Learnt | undefined;
const watching = new Set<() => void>();
export function learnt(): Learnt {
  if (known) return known;
  try { known = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Learnt; } catch { known = {}; }
  return known;
}
export const nothingLearnt = (): Learnt => NOTHING;
export const watchLearnt = (f: () => void): (() => void) => { watching.add(f); return () => { watching.delete(f); }; };
export function learn(seen: Seen): void {
  const next = { dark: darkWorks(seen) ?? learnt().dark, lock: lockGiven(seen) ?? learnt().lock };
  if (next.dark === learnt().dark && next.lock === learnt().lock) return;
  known = next;
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* known for as long as the page is open */ }
  watching.forEach((f) => f());
}
