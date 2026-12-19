// The generations in flight the thread panel's running tray shows (so it never says "nothing running" while takes are being
// made). Read from the film state only:
// a take whose job id has no video beside it yet (TakeRef.flight, server/films/read/scenes.ts), and a take's full-size
// job whose file has not landed (TakeRef.fullFlights). Nothing asks a service.
//
// A job id left behind for a take that failed or was dropped must not read as rendering forever:
//   - a blocked.txt / failed.txt beside it, or a refund or "failed" spend row for its job: not in flight (the reader);
//   - sent under 3 h ago: "rendering on Higgsfield" (a MAGI-2 take takes 30 to 45 minutes, a Seedance one minutes);
//   - 3 h to 24 h: a quiet row, "no video yet", not counted as running;
//   - older than 24 h: not shown (the take stays on its scene's page as one with no video).
import type { FilmState } from '@/server/types';
import { clockWords } from './phoneBar';
import { fullPassWords } from '@/components/takes/fullJob';

export const STALE_MS = 3 * 3600_000;
export const GONE_MS = 24 * 3600_000;

export interface FlightRow {
  key: string;                  // the scene and take id, steady while it is in flight
  label: string;                // "S3 take 3", "FIX-sword-S9 · take 2"
  model?: string;               // "MAGI-2"
  on?: string;                  // "Higgsfield"
  at: string;                   // ISO, when it was sent
  stale: boolean;               // sent 3 h or more ago and still no video
}

/** "take3" → "take 3", "grey-take2" → "grey take 2"; a pick-up's id is already in words. */
const takeWords = (id: string): string => id.replace(/take(\d)/, 'take $1').replace(/-/g, ' ');

/** The takes in flight in the state, newest sent first. */
export function flightRows(state: Pick<FilmState, 'scenes'> | undefined, now = Date.now()): FlightRow[] {
  const out: FlightRow[] = [];
  for (const sc of state?.scenes ?? []) {
    for (const t of sc.takes) {
      // a take's full-size job still being made: "S2 take 1 · full size, Seedance"; one whose file landed is
      // not in fullFlights (the reader), so it is never listed
      for (const ff of t.fullFlights ?? []) {
        const age = now - Date.parse(ff.at);
        if (Number.isNaN(age) || age >= GONE_MS) continue;
        out.push({ key: `${sc.id}:${t.id}:full-${ff.pass}`, label: t.kind === 'pickup' ? t.id : `${sc.id} ${takeWords(t.id)}`, model: fullPassWords(ff.pass), at: ff.at, stale: age >= STALE_MS });
      }
      const f = t.flight;
      if (!f || t.path || t.stopped) continue;
      const age = now - Date.parse(f.at);
      if (Number.isNaN(age) || age >= GONE_MS) continue;
      out.push({
        key: `${sc.id}:${t.id}`,
        label: t.kind === 'pickup' ? t.id : `${sc.id} ${takeWords(t.id)}`,
        ...(f.model ? { model: f.model } : {}), ...(f.on ? { on: f.on } : {}),
        at: f.at, stale: age >= STALE_MS,
      });
    }
  }
  return out.sort((a, b) => b.at.localeCompare(a.at));
}

/** "12 min", "1 h 5 min", "just now". */
export function ageWords(at: string, now = Date.now()): string {
  const m = Math.max(0, Math.floor((now - Date.parse(at)) / 60_000));
  if (m < 1) return 'just now';
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  return m % 60 && h < 3 ? `${h} h ${m % 60} min` : `${h} h`;
}

/** The row's words: what, on what, and what it is doing; then when it went out. */
export function flightWords(r: FlightRow, now = Date.now()): { what: string; when: string } {
  const doing = r.stale ? 'no video yet' : `rendering${r.on ? ` on ${r.on}` : ''}`;
  const age = ageWords(r.at, now);
  return {
    what: [r.label, r.model, doing].filter(Boolean).join(' · '),
    when: r.stale ? `sent ${age} ago` : `sent ${clockWords(r.at, now)} · ${age === 'just now' ? age : `${age} ago`}`,
  };
}

/** The tray's heading: the sub-agents and the takes rendering together; quiet rows named apart, never as running. */
export function trayWords(running: number, queued: number, rendering: number, quiet: number): string {
  const n = running + rendering;
  const parts = [
    n ? `${n} running` : '',
    queued ? `${queued} queued` : '',
    quiet ? `${quiet} ${quiet === 1 ? 'take' : 'takes'} with no video yet` : '',
  ].filter(Boolean);
  return parts.length ? parts.join(' · ') : 'Nothing running';
}
