// What the page plays of a line, and a scene's lines one after the other. No React, and the player is handed in, so that which
// file is chosen and the order and pauses are tested without a browser (scripts/record-send-test.ts, scripts/record-mic-test.ts).
import type { RecordLine, RecordScene, Spoken } from '@/server/record/state';
import type { Pending } from './useRecord';

export type Which = 'before' | 'after';
/** What Listen plays of a line of the owner's, and how long it is: the one place that says so. The recording before or after its
 *  edit, equally loud and equally long, once the Mac has made them; until then, or without them, as it came. A higher voice (#223)
 *  would be in `after`, too. */
export const heardOf = (line: RecordLine, pending: Pending | undefined, which: Which): Spoken | undefined => {
  if (pending) return { path: pending.url, seconds: pending.seconds };
  return line.sound?.state === 'ready' ? { path: line.sound[which], seconds: line.sound.seconds } : line.recording;
};

/** What a line sounds like now, whoever speaks it; undefined for one without a sound. The owner's: their newest recording as the film
 *  gets it, else what the film has of theirs. Anybody else's: what the film has, else a recording of the owner's from before the
 *  character went to an AI voice. */
export function soundOfLine(line: RecordLine, own: boolean, pending: Pending | undefined): Spoken | undefined {
  if (!own) return line.spoken ?? line.recording;
  if (pending?.state === 'refused' || (!pending && line.step === 'nothing')) return line.spoken;
  return heardOf(line, pending, 'after') ?? line.spoken;
}

/** The silence a line's file begins and ends with when nobody measured it: what the studio's trim leaves (film.py). */
const LEAD = 0.1;
const TAIL = 0.35;
export interface Turn { line: string; path: string; /** Seconds of silence before it starts. */ wait: number }
/** A scene's lines that have a sound, in order, with the script's pauses: from the last word of one to the first of the next. One
 *  that is to cut in comes right after the other, since one player plays them. */
export function turnsOf(scene: Pick<RecordScene, 'lines'>, soundOf: (line: RecordLine) => Spoken | undefined): Turn[] {
  const heard = scene.lines.flatMap((l) => { const s = soundOf(l); return s ? [{ l, s }] : []; });
  return heard.map(({ l, s }, i) => ({ line: l.id, path: s.path, wait: i ? Math.max(0, Math.round((l.gap - (heard[i - 1].s.tail ?? TAIL) - (s.lead ?? LEAD)) * 100) / 100) : 0 }));
}

export interface Player {
  /** Starts a file; false when it does not play. */
  start: (path: string) => Promise<boolean>;
  /** Everything else on the page goes quiet. */
  hush: () => void;
  /** Calls back when the file has come to its end. */
  ended: (f: () => void) => () => void;
  /** Calls back when something else starts to play or to record. */
  taken: (f: () => void) => () => void;
}
export interface Playing { scene: string; line: string }

/** Plays a scene through, one at a time on the page. It stops at its end, by stop(), and when anything else wants to be heard. */
export function createRow(player: Player) {
  let now: Playing | undefined;
  let end = (): void => undefined;
  const listeners = new Set<() => void>();
  const set = (p: Playing | undefined) => { now = p; listeners.forEach((f) => f()); };

  function play(scene: string, turns: Turn[]): void {
    player.hush();                                         // a scene that plays is stopped by it, too
    let at = -1;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const undo = [player.ended(() => next()), player.taken(() => over())];
    const over = () => { if (end !== over) return; end = () => undefined; clearTimeout(timer); undo.forEach((f) => f()); set(undefined); };
    const start = async (t: Turn) => {
      set({ scene, line: t.line });
      // a file that does not play is passed over; where the first does not, the browser lets nothing play
      if (!(await player.start(t.path)) && end === over && now?.line === t.line) { if (at) next(); else over(); }
    };
    const next = () => {
      if (end !== over) return;
      const t = turns[++at];
      if (!t) over();
      else if (t.wait) timer = setTimeout(() => void start(t), t.wait * 1000);
      else void start(t);
    };
    end = over;
    next();
  }
  return { play, stop: () => { end(); player.hush(); }, get: () => now, subscribe: (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; } };
}
export type Row = ReturnType<typeof createRow>;
