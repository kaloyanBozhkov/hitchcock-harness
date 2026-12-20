// Notes at a stop, on the phone: the moment the user stops at is the moment they can leave a note about; the notes
// collect as markers on the timeline and go to Alma together when the pass is done. A note is one of the cut's markers (Timeline.markers, the ones the
// desktop's "Marker here" and M make), by the user, with `forAlma: true`: it waits on the cut until "Send notes to Alma"
// sends every waiting note in one message, in timeline order, and then carries `sent` (when it went), so it is shown
// as sent and never sent twice. Pure: no React (scripts/notesforalma-test.ts).
import type { TimelineMarker } from '@/server/types';
import { smpte } from '@/components/lib/format';
import { sameCut, type CutLike } from './sameCut';

const toS = (f: number, fps: number) => Math.round((Math.max(0, f) / fps) * 1e6) / 1e6;
const toF = (s: number, fps: number) => Math.round(s * fps);

/** A note left for Alma that has not gone to her yet. */
export const waitingNote = (m: TimelineMarker): boolean => !!m.forAlma && !m.sent && !!m.text.trim();
/** A note left for Alma that went. */
export const sentNote = (m: TimelineMarker): boolean => !!m.forAlma && !!m.sent;

/** The markers with a note for Alma at frame `f` (whole frames), after the ones already at that time. */
export function withNote(markers: TimelineMarker[], f: number, fps: number, text: string): TimelineMarker[] {
  const t = text.trim().replace(/\s+/g, ' ');
  if (!t) return markers;
  const m: TimelineMarker = { at: toS(Math.round(f), fps), text: t, by: 'user', forAlma: true };
  return [...markers, m].map((x, k) => ({ x, k })).sort((a, b) => a.x.at - b.x.at || a.k - b.k).map((y) => y.x);
}

/** How a waiting note is known across a reload and a step of the cut: its time and its words. */
export const noteKey = (m: Pick<TimelineMarker, 'at' | 'text'>): string => `${m.at}|${m.text}`;

/** The notes waiting, in timeline order (the order they had at the same time kept). */
export function waitingNotes(markers: TimelineMarker[]): TimelineMarker[] {
  return markers.map((m, k) => ({ m, k })).filter((x) => waitingNote(x.m)).sort((a, b) => a.m.at - b.m.at || a.k - b.k).map((x) => x.m);
}

/** The markers with the waiting notes named by `keys` marked sent at `at`; the rest as they were. */
export function markSent(markers: TimelineMarker[], keys: ReadonlySet<string>, at: string): TimelineMarker[] {
  return markers.map((m) => (waitingNote(m) && keys.has(noteKey(m)) ? { ...m, sent: at } : m));
}

/** One id for one set of notes sent together (the chip's, so the thread's "Not sent" copy of it is found again). */
export function passId(notes: Pick<TimelineMarker, 'at' | 'text'>[]): string {
  let h = 5381;
  for (const c of notes.map(noteKey).join('\n')) h = ((h << 5) + h + c.charCodeAt(0)) >>> 0;
  return `phone-notes:${notes.length}-${h.toString(36)}`;
}

/** The chip the message goes with, as the thread shows it. */
export const passLabel = (n: number): string => `${n === 1 ? 'A note' : `${n} notes`} at timecodes`;

/**
 * What Alma reads when the pass is sent: every note with its timecode (SMPTE at the film's fps) and what is under the
 * playhead there, in timeline order, the way the one note at a timecode names its moment ("the moment 00:00:12:05 in
 * cut v12 (S2 shot 3 · Short C · take 1)").
 *
 *   Notes on cut v12, left on the phone while watching, in timeline order (3):
 *   1. 00:00:12:05 (S2 shot 3 · Short C · take 1): hold this a beat longer
 *   2. …
 *   Each is the user's own note about that moment. They are markers on the cut ("forAlma": true, "sent" now set); answer them together.
 */
export function passText(notes: Pick<TimelineMarker, 'at' | 'text'>[], o: { fps: number; cut: string; where: (f: number) => string | undefined }): string {
  const lines = notes.map((m, i) => {
    const f = toF(m.at, o.fps);
    const w = o.where(f);
    return `${i + 1}. ${smpte(f / o.fps, o.fps)}${w ? ` (${w})` : ''}: ${m.text.trim().replace(/\s+/g, ' ')}`;
  });
  const head = notes.length === 1
    ? `A note on cut ${o.cut}, left on the phone while watching:`
    : `Notes on cut ${o.cut}, left on the phone while watching, in timeline order (${notes.length}):`;
  const tail = notes.length === 1
    ? 'It is the user\'s own note about that moment. It is a marker on the cut ("forAlma": true, "sent" now set).'
    : 'Each is the user\'s own note about that moment. They are markers on the cut ("forAlma": true, "sent" now set); answer them together.';
  return [head, ...lines, tail].join('\n');
}

/**
 * The version whose files the phone may play for the cut now: the one it equals, else the one it stands on when the
 * two render the same (only markers, names or notes differ, sameCut.ts). A note saved on the phone is a step of the cut
 * (a marker), and must not take the 480p away from the page it was made on.
 */
export function pictureEquals(c: { equals?: string; ref?: string; refTimeline?: (CutLike & { version: string }) | undefined; current?: CutLike }): string | undefined {
  if (c.equals) return c.equals;
  if (!c.ref || !c.refTimeline || c.refTimeline.version !== c.ref || !c.current) return undefined;
  return sameCut(c.refTimeline, c.current) ? c.ref : undefined;
}
