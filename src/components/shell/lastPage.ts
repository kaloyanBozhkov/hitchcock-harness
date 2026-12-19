// Where the user was last in each film, per browser (switching to another film opens the
// page of it they were on before, not its board). Every page of a film (/films/<slug>…, its query with it) is noted
// in localStorage as it opens; the sidebar's film rows (and the phone's films list, the same rows) go there. Only the
// film switch uses it: every other link names its page and goes there. Per browser on purpose: a computer and a phone
// each keep their own. Nothing here may throw: blocked storage simply means the board, as before.
import type { FilmState } from '@/server/types';

export const LAST_PAGE_PREFIX = 'hh-last-page:';
/** Said on the window when a film's last page was written, so a list already drawn picks it up. */
export const LAST_PAGE_EVENT = 'hh:last-page';
/** No address worth keeping is longer than this; anything longer is not kept (and not followed). */
const MAX_HREF = 1500;

export const lastPageKey = (slug: string): string => `${LAST_PAGE_PREFIX}${slug}`;
export const filmHome = (slug: string): string => `/films/${slug}`;

/** The film a path belongs to: /films/<slug> and every page under it. The Idea page (/films/new) is no film. */
export function filmOfPath(path: string | null | undefined): string | undefined {
  const m = /^\/films\/([^/?#]+)(?:[/?#]|$)/.exec(path ?? '');
  if (!m || m[1] === 'new') return undefined;
  return m[1];
}

/** What to keep of the page open now (its path and query), and for which film; nothing outside a film. */
export function keepable(path: string | null | undefined, search: string | null | undefined): { slug: string; href: string } | undefined {
  const slug = filmOfPath(path);
  if (!slug || !path) return undefined;
  const q = (search ?? '').replace(/^\?/, '');
  const href = q ? `${path}?${q}` : path;
  return href.length > MAX_HREF ? undefined : { slug, href };
}

/** Whether a kept address can still be opened: it is a page of that same film, and, when this browser holds the film's
 *  state, the scene or character it names is still in it. Unknown views (?open=) and places (?at=) need no check: the
 *  board then shows its usual step. */
export function stillThere(slug: string, href: string, state?: FilmState, raw?: string): boolean {
  if (!href || href.length > MAX_HREF || filmOfPath(href) !== slug) return false;
  let url: URL;
  try { url = new URL(href, 'http://x'); } catch { return false; }
  if (url.origin !== 'http://x') return false;
  if (!state) return true;
  const rest = url.pathname.slice(filmHome(slug).length).split('/').filter(Boolean).map((s) => { try { return decodeURIComponent(s); } catch { return s; } });
  if (rest[0] === 'scenes' && rest[1]) return state.scenes.some((s) => s.id === rest[1]);
  if (rest[0] === 'character' && rest[1] && rest[1] !== 'elements' && rest[1] !== 'voices') {
    // a person's id, or a look's or an object's (the cast reads those from the state too): named somewhere in it
    return state.characters.some((c) => c.id === rest[1]) || (raw ?? '').includes(JSON.stringify(rest[1]));
  }
  return true;
}

/** Where a film's row in the sidebar goes: the film open now goes to its board (one click back to it, as before);
 *  another film to its kept page while that is still there, else its board. */
export function switchHref(slug: string, current: string | undefined, kept: string | undefined, state?: FilmState, raw?: string): string {
  if (slug === current || !kept) return filmHome(slug);
  return stillThere(slug, kept, state, raw) ? kept : filmHome(slug);
}

type Store = Pick<Storage, 'getItem' | 'setItem' | 'key' | 'length'>;
const store = (): Store | undefined => { try { return globalThis.localStorage; } catch { return undefined; } };

/** Notes the page open now as its film's last page (nothing outside a film). */
export function keepLastPage(path: string | null | undefined, search: string | null | undefined, s: Store | undefined = store()): void {
  const k = keepable(path, search);
  if (!k || !s) return;
  try {
    if (s.getItem(lastPageKey(k.slug)) === k.href) return;
    s.setItem(lastPageKey(k.slug), k.href);
  } catch { return; /* storage blocked or full: the board, as before */ }
  try { globalThis.dispatchEvent?.(new Event(LAST_PAGE_EVENT)); } catch { /* no window */ }
}

/** Every film's last page this browser kept, by slug. */
export function readLastPages(s: Store | undefined = store()): Record<string, string> {
  const out: Record<string, string> = {};
  if (!s) return out;
  try {
    for (let i = 0; i < s.length; i++) {
      const key = s.key(i);
      if (!key?.startsWith(LAST_PAGE_PREFIX)) continue;
      const v = s.getItem(key);
      if (v) out[key.slice(LAST_PAGE_PREFIX.length)] = v;
    }
  } catch { /* storage blocked: nothing kept */ }
  return out;
}

// The film the user last had open in this browser: the Experiments pages are outside any film,
// and Alma's column there is that film's Alma unless the experiment names a film of its own. Written by every page of
// a film as it opens (Shell's useLastPage) and by the film chosen in the Experiments pages' thread header.
export const LAST_FILM_KEY = 'hh-last-film';
/** Said on the window when the last film changed. */
export const LAST_FILM_EVENT = 'hh:last-film';

/** Notes `slug` as the film last open. */
export function keepLastFilm(slug: string, s: Store | undefined = store()): void {
  if (!slug || !s) return;
  try {
    if (s.getItem(LAST_FILM_KEY) === slug) return;
    s.setItem(LAST_FILM_KEY, slug);
  } catch { return; /* storage blocked: the Experiments pages ask for a film */ }
  try { globalThis.dispatchEvent?.(new Event(LAST_FILM_EVENT)); } catch { /* no window */ }
}

/** The film last open in this browser, if one was noted. */
export function readLastFilm(s: Store | undefined = store()): string | undefined {
  try { return s?.getItem(LAST_FILM_KEY) || undefined; } catch { return undefined; }
}
