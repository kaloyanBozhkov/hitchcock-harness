// Whether the phone's cut stream plays (useCutStream.ts): a stream that was prepared but does not PLAY on the
// phone must never leave the user without a player. The stream player (Viewer.tsx FileViewer with a stream) looks at its
// <video> four times a second while asked to play and asks this; any answer ends the stream for the page visit and the
// phone goes back to the 480p file's way, with one quiet line. Pure.

/** A play press the stream has not answered with something playable in this long: it did not start. */
export const START_MS = 6000;
/** Asked to play, its clock standing still this long with nothing loaded ahead of it: it stalled. */
export const STALL_MS = 5000;

export interface WatchSample {
  /** The element reported an error (MediaError code), or undefined. */
  error?: number;
  /** ms since the first play press of this stream (undefined: never pressed). */
  sincePlay?: number;
  /** HTMLMediaElement.readyState (3 = HAVE_FUTURE_DATA: can play). */
  readyState: number;
  /** Has it ever reached a playable state since the press? */
  everPlayable: boolean;
  /** ms its clock has stood still while asked to play (0 when it moves or it is not asked to play). */
  stuckMs: number;
  /** Seconds loaded ahead of its clock. */
  aheadS: number;
  ended: boolean;
}

/** Why the stream did not play, or undefined while it is fine. */
export function streamTrouble(s: WatchSample): string | undefined {
  if (s.error !== undefined) return `the phone could not read the stream (error ${s.error})`;
  if (s.ended) return undefined;
  if (s.sincePlay !== undefined && !s.everPlayable && s.readyState < 3 && s.sincePlay >= START_MS) return `the stream did not start within ${START_MS / 1000} s`;
  if (s.stuckMs >= STALL_MS && s.aheadS < 0.5) return `the stream stalled for ${Math.round(s.stuckMs / 1000)} s with nothing loaded`;
  return undefined;
}
