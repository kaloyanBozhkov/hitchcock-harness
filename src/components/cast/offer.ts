// What "Cast from the Workshop" offers, in which order and in which words (FromWorkshop.tsx). A film in a universe has that one's characters
// first; those of nobody's or another's are `others`, behind one closed line, but for whoever is in this film already: they stand
// above, wherever they belong. Pure, so it can be read without a browser.
import type { Castables, CastModel } from '@/server/workshop/cast';

export interface CastOffer { ready: CastModel[]; notReady: CastModel[]; others: CastModel[]; line: string }

export const inFilm = (data: Pick<Castables, 'people'>, id: string): boolean => data.people.some((p) => p.now?.id === id);

export function castOffer(data: Castables): CastOffer {
  const others = data.models.filter((m) => m.outside && !inFilm(data, m.id));
  const above = data.models.filter((m) => !others.includes(m));
  const its = data.models.filter((m) => !m.outside);
  const n = its.filter((m) => !m.cannot).length;
  const u = data.universe?.name;
  const line = !data.models.length ? 'There are no characters in the Workshop yet.'
    : u && !its.length ? `${u} has no characters yet. Put some in, in the Workshop, or look at the others below.`
      : n ? `${n === 1 ? '1 character' : `${n} characters`} of ${u ?? 'the Workshop'} ${n === 1 ? 'is' : 'are'} ready for this film.`
        : `None ${u ? `of ${u}’s characters ` : ''}is ready for this film yet. See why below.`;
  return { ready: above.filter((m) => !m.cannot), notReady: above.filter((m) => m.cannot), others, line };
}
