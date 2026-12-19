// MOCK=boards: a sample film with takes in flight, for the thread panel's running tray. On
// sample-master-unchanged: S2 take 3 went to MAGI-2 on Higgsfield 12 minutes before the state was read (rendering), and
// S1 take 4 five hours before with no video since (the quiet row). Times are relative to the read, so the sample
// stays in flight whenever it is opened. Nothing is written.
import type { FilmState } from '@/server/types';

export const INFLIGHT_SAMPLE = 'sample-master-unchanged';

export function withMockInFlight<T extends FilmState | undefined>(slug: string, s: T, now = Date.now()): T {
  if (!s || slug !== INFLIGHT_SAMPLE || !s.scenes.length) return s;
  const ago = (min: number) => new Date(now - min * 60_000).toISOString();
  const add: Record<string, FilmState['scenes'][number]['takes'][number]> = {
    [s.scenes[Math.min(1, s.scenes.length - 1)].id]: { id: 'take3', kind: 'take', jobId: '8ef75584-0000-4000-8000-000000000003', flight: { at: ago(12), model: 'MAGI-2', on: 'Higgsfield' } },
    [s.scenes[0].id]: { id: 'take4', kind: 'take', jobId: '1c0ffee0-0000-4000-8000-000000000004', flight: { at: ago(300), model: 'Seedance 2.5', on: 'Higgsfield' } },
  };
  return { ...s, scenes: s.scenes.map((sc) => (add[sc.id] ? { ...sc, takes: [...sc.takes, add[sc.id]] } : sc)) };
}
