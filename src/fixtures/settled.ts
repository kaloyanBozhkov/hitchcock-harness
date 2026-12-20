// MOCK=boards: on sample-master-unchanged, two cards that ask at Scenes: one that truly waits, and one the
// user's own edit probably settled (its take put in the film 40 minutes before the state was read), for "Probably
// settled by your edits" and the counts that leave it out. Times are relative to the read. Nothing is written.
import type { FeedCard, FilmState } from '@/server/types';
import { INFLIGHT_SAMPLE } from './inflight';

export function withMockSettled<T extends FilmState | undefined>(slug: string, s: T, now = Date.now()): T {
  if (!s || slug !== INFLIGHT_SAMPLE || !s.scenes.length) return s;
  const ago = (min: number) => new Date(now - min * 60_000).toISOString();
  const sc = s.scenes[0];
  const files = sc.takes.filter((t) => t.path).slice(0, 2).map((t) => t.path!);
  const base = (key: string, title: string, min: number): FeedCard => ({
    key, id: key, title, section: 'Scenes', place: 'scenes', ids: [sc.id], placed: 'card', date: ago(min),
    media: files.map((p, i) => ({ kind: 'video', path: p, label: `take ${i + 1}` })),
    ask: { kind: 'pick', options: [{ id: 'first', label: 'The first' }, { id: 'second', label: 'The second' }] },
  });
  const waits = base('ASK-sample-still-waits', `${sc.id}: which take, by your eye?`, 30);
  const settled: FeedCard = { ...base('ASK-sample-settled', `${sc.id}: which take goes in?`, 120), settledBy: { take: `${sc.id}/take1`, label: `${sc.id} take 1`, at: ago(40), how: 'in' } };
  const asks = [...(s.feed?.asks ?? []), waits, settled];
  return { ...s, feed: { ...(s.feed ?? { counts: {} }), asks, counts: { ...(s.feed?.counts ?? {}), scenes: (s.feed?.counts?.scenes ?? 0) + 2 } } };
}
