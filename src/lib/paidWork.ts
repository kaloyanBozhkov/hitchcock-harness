// Which take a page may offer paid video work for: the 1080p in Seedance 2.5, the upscale on Higgsfield. The one rule the
// Finish page, the Edit page, What's next and every message they put in Alma's box ask (#27).
// A film with no sign of Blender has no `Makers`, and everything is offered as it always was. A sign is the brief's
// Video line naming Blender (namesBlender), or any take of it that Blender made. What made a take is what the first of
// these that says so says: its record, its job's spend row, the card that shows it. On such a film paid work is offered
// only for a take that way known to be Higgsfield's or Seedance's. A take Blender rendered is rendered
// again in Blender, at no credits; a take with nothing on record is asked about; anything else (a planned clip, a
// storyboard picture, a title card, a previz clip, a file the page has no facts on yet) is offered nothing.
// The facts are server/films/read/takeMakers.ts's. Client-safe: no node imports.
import { namesBlender } from './video';

/** What made a take; `unknown`: a take with nothing on record. */
export type Maker = 'blender' | 'higgsfield' | 'unknown';
/** Of a film with a sign of Blender: each take's file, and each clip's file made from one, by what made it. */
export type Makers = Record<string, Maker>;
/** `paid`: the paid 1080p and upscale; `blender`: render it again there; `ask`: ask Alma what made it; `none`: nothing. */
export type Offer = 'paid' | 'blender' | 'ask' | 'none';

/** Said beside a take nothing on record says what made. */
export const UNKNOWN_MAKER = 'We don’t know if Blender or Seedance made this';

const OFFERS: Record<Maker, Offer> = { blender: 'blender', higgsfield: 'paid', unknown: 'ask' };
/** What a page may offer for a file. */
export const offerOf = (makers: Makers | undefined, src: string | undefined): Offer =>
  !makers ? 'paid' : src && Object.hasOwn(makers, src) ? OFFERS[makers[src]] : 'none';

/** What the page itself knows before (or without) the server's facts: the brief as it reads now, and the takes it
 *  lists with what made them. */
export interface PageSigns { brief?: string; takes: { src: string; madeBy?: { model?: string } }[] }
const blenderTakes = (p: PageSigns): string[] => p.takes.filter((t) => /^\s*blender/i.test(t.madeBy?.model ?? '')).map((t) => t.src);
export const hasSigns = (p: PageSigns): boolean => namesBlender(p.brief ?? '') || blenderTakes(p).length > 0;
/** The server's answer with those signs in it, so an answer read before a take landed (or one that failed since) never
 *  offers paid work for it; what the answer does say of a take stays. The same object when they add nothing. */
export function withSigns<T extends { makers?: Makers }>(info: T | undefined, p: PageSigns): T | undefined {
  if (!info || !hasSigns(p)) return info;
  const more = blenderTakes(p).filter((src) => (info.makers?.[src] ?? 'unknown') === 'unknown');
  return info.makers && !more.length ? info : { ...info, makers: { ...info.makers, ...Object.fromEntries(more.map((src) => [src, 'blender' as const])) } };
}
