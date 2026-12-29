// What the page plays of a line, and a scene's lines one after the other. No React, and the player is handed in, so that which
// file is chosen and the order and pauses are tested without a browser (scripts/record-send-test.ts, scripts/record-mic-test.ts).
import type { RecordLine, RecordScene, Spoken } from '@/server/record/state';
import type { Pending } from './useRecord';

export type Which = 'before' | 'after';
/** What Listen plays of a line of the owner's, and how long it is: the one place that says so. The recording before or after its
 *  edit, equally loud and equally long, once the Mac has made them; until then, or without them, as it came. `after` is in the
 *  character's other voice, where one is chosen (#223). */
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
export interface Turn { line: string; path: string; /** Seconds of silence before it starts, and at its file's end. */ wait: number; tail: number }
/** The next line of a scene that has a sound, after the one of `last`, with the script's pause: from the last word of one to the first
 *  of the next. One that is to cut in comes right after the other, since one player plays them. */
export function turnAfter(scene: Pick<RecordScene, 'lines'>, soundOf: (line: RecordLine) => Spoken | undefined, last?: Turn): Turn | undefined {
  const at = last ? scene.lines.findIndex((l) => l.id === last.line) : -1;
  if (last && at < 0) return undefined;
  for (const l of scene.lines.slice(at + 1)) {
    const s = soundOf(l);
    if (s) return { line: l.id, path: s.path, wait: last ? Math.max(0, Math.round((l.gap - last.tail - (s.lead ?? LEAD)) * 100) / 100) : 0, tail: s.tail ?? TAIL };
  }
  return undefined;
}

export interface Player {
  /** Starts a file. `dead`: this one does not play; `refused`: nothing may play now. */
  start: (path: string) => Promise<'plays' | 'dead' | 'refused'>;
  /** Everything else on the page goes quiet. */
  hush: () => void;
  /** Calls back when the file has come to its end, broken off or been paused, by whoever. */
  stopped: (f: (how: 'end' | 'broke' | 'paused') => void) => () => void;
  /** Calls back when something else starts to play or to record. */
  taken: (f: () => void) => () => void;
}
export interface Playing { scene: string; line: string; path: string }

type Look = (scene: string, last?: Turn) => Turn | undefined;
/** Plays a scene through, one at a time on the page. `sees` gives it the page as it is now: the line after one, or the first. It asks at
 *  each line's turn, since a file can get another address, or be there at last, while the scene plays. It stops at its end, by stop(), when the sound is paused from
 *  outside, and when anything else wants to be heard. */
export function createRow(player: Player) {
  let look: Look = () => undefined;
  let now: Playing | undefined;
  let end = (): void => undefined;
  const listeners = new Set<() => void>();
  const set = (p: Playing | undefined) => { now = p; listeners.forEach((f) => f()); };

  function play(scene: string): void {
    player.hush();                                         // a scene that plays is stopped by it, too
    let at: Turn | undefined;
    let plays = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    // a file that does not play at all is start's to say
    const undo = [player.stopped((how) => { if (how === 'end' || (how === 'broke' && plays)) next(); else if (how === 'paused') over(); }), player.taken(() => over())];
    const over = () => { if (end !== over) return; end = () => undefined; clearTimeout(timer); undo.forEach((f) => f()); set(undefined); };
    const start = async () => {
      const t = look(scene, at);
      if (!t) { over(); return; }
      at = t;
      set({ scene, line: t.line, path: t.path });
      const got = await player.start(t.path);
      if (end !== over || at !== t) return;
      if (got === 'plays') plays = true; else if (got === 'dead') next(); else over();
    };
    const next = () => {
      if (end !== over) return;
      plays = false;
      const wait = look(scene, at)?.wait;
      if (wait) timer = setTimeout(() => void start(), wait * 1000);
      else void start();
    };
    end = over;
    void start();
  }
  return { sees: (l: Look) => { look = l; }, play, stop: () => { end(); player.hush(); }, get: () => now, subscribe: (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; } };
}
export type Row = ReturnType<typeof createRow>;
