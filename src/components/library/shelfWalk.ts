// The way from the shelf of moments into one, on to others from there, and back: each one opened is a step in the browser's history, so that the
// phone's back button goes one back and "All moments" all of them. The number of steps stands in the history itself: a reload keeps it.
const STEPS = 'moments';

/** What it needs of the browser: `window` has it. */
export interface Browser { history: Pick<History, 'state' | 'pushState' | 'replaceState' | 'go'>; location: { search: string } }

/** The shelf's address, or one moment's. */
export const momentAddress = (id?: string): string => `/library?tab=moments${id ? `&m=${id}` : ''}`;

export function shelfWalk(b: Browser): { to: (id: string) => void; toShelf: () => boolean; arrived: () => string | undefined } {
  let closing = false;
  const steps = (): number => Number((b.history.state as Record<string, unknown> | null)?.[STEPS]) || 0;
  const shelf = (): void => b.history.replaceState(null, '', momentAddress());
  return {
    /** Opens one. */
    to: (id) => b.history.pushState({ [STEPS]: steps() + 1 }, '', momentAddress(id)),
    /** All moments: true when it is there at once; else the browser goes back, and `arrived` says where to. A second tap meanwhile does nothing: it
     *  would leave the library. */
    toShelf: () => {
      if (closing) return false;
      if (!steps()) { shelf(); return true; }
      closing = true;
      b.history.go(-steps());
      return false;
    },
    /** After the browser went back or forth: the moment that is open now. The first one may have been a link: then the shelf takes its place. */
    arrived: () => {
      const id = new URLSearchParams(b.location.search).get('m') ?? undefined;
      const wanted = closing;
      closing = false;
      if (!wanted || !id) return id;
      shelf();
      return undefined;
    },
  };
}
