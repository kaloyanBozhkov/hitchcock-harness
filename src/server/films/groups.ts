// The sidebar's grouping of each film (In progress or Delivered: types.ts releaseFinished, from `status` and
// `releasing`) told to every open page the moment it changes, on the notices' stream (GET /api/notify, `event: groups`),
// so a tick of "Publish on every platform" in What's next, or a platform marked posted, moves the film between the
// groups without a reload (once all of the items are done, the sidebar refreshes by itself). No poll: the registry tells this module when it patches a film or builds itself again, and the sample films
// when one changes in memory. A film seen for the first time is only the baseline; a change after it is told.
import type { FilmRef } from '../types';

/** What the sidebar needs to place a film: its status and its release under way (null when none). */
export interface FilmGroup { status: FilmRef['status']; releasing: NonNullable<FilmRef['releasing']> | null }
type Listener = (changed: Record<string, FilmGroup>) => void;

const g = globalThis as unknown as { __hhFilmGroups?: { known: Map<string, string>; told: Map<string, FilmGroup>; listeners: Set<Listener> } };
const s = (g.__hhFilmGroups ??= { known: new Map(), told: new Map(), listeners: new Set() });

export const groupOf = (f: { status: FilmRef['status']; releasing?: FilmRef['releasing'] }): FilmGroup =>
  ({ status: f.status, releasing: f.releasing ? { platforms: f.releasing.platforms, posted: f.releasing.posted } : null });

/** Notes each film's group: one known before and now different is told to the listeners (one message for the lot). */
export function tellFilmGroups(films: { slug: string; status: FilmRef['status']; releasing?: FilmRef['releasing'] }[]): void {
  const changed: Record<string, FilmGroup> = {};
  for (const f of films) {
    const v = groupOf(f);
    const key = JSON.stringify(v);
    const was = s.known.get(f.slug);
    s.known.set(f.slug, key);
    if (was === undefined || was === key) continue;
    s.told.set(f.slug, v);
    changed[f.slug] = v;
  }
  if (!Object.keys(changed).length) return;
  for (const fn of s.listeners) {
    try { fn(changed); } catch { /* a closed stream */ }
  }
}

/** Notes the baseline only (the films list a page just read): nothing is told. */
export function noteFilmGroups(films: { slug: string; status: FilmRef['status']; releasing?: FilmRef['releasing'] }[]): void {
  for (const f of films) if (!s.known.has(f.slug)) s.known.set(f.slug, JSON.stringify(groupOf(f)));
}

/** Every film whose group changed since the server started, as it is now: a page that (re)connects gets them, so a
 *  change told while its stream was down is not lost. */
export function filmGroupsNow(): Record<string, FilmGroup> {
  return Object.fromEntries(s.told);
}

export function onFilmGroups(fn: Listener): () => void {
  s.listeners.add(fn);
  return () => { s.listeners.delete(fn); };
}
