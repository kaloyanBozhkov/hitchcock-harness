// The Locations page's words about a place's picture. On a Blender film it is the background the characters stand before,
// picked as it is; on a Higgsfield film the pick becomes the place's master, with a plan and views to follow. The page asks
// `placeWords` and nothing else, so scripts/board-test.ts holds what it says. Pure.
import { capital, word } from '@/components/lib/format';
import { filmVideo, type FilmVideo } from '@/lib/video';
import type { LocationRef, Round } from '@/server/types';

/** A place's line on a Blender film: "2 pictures of the place. You picked r1-2: it stands behind the characters." */
export function backgroundLine(r: Round | undefined, rounds: number, picked: boolean, making: boolean): string {
  if (!r) return making ? 'The picture of the place is being made. It appears here when it lands, for you to pick.' : 'No picture of the place yet.';
  const have = `${rounds > 1 ? `Round ${/^r(\d+)/.exec(r.id)?.[1] ?? r.id} of ${rounds}: ` : ''}${r.candidates.length === 1 ? 'one picture' : `${word(r.candidates.length)} pictures`} of the place.`;
  return `${capital(have)} ${picked ? `${r.pick ? `You picked ${r.pick}: it` : 'Your pick'} stands behind the characters.` : 'The one you pick stands behind the characters.'}`;
}

export interface PlaceWords {
  /** The words under the title; undefined on a Higgsfield film, whose page has its own. */
  sub?: (l: LocationRef, r: Round | undefined, rounds: number, picked: boolean, making: boolean) => string;
  picked: string;
  /** "Pick r1-1", "Pick r1-1 as master": the button; and what Alma is told by it. */
  pick: (candidate: string) => string;
  ask: (candidate: string, place: string) => string;
  /** Under the picked picture, before its path; `path`: whether the path is said. */
  under: string;
  path: boolean;
  feed: string;
  /** The picture shown whole, not cut to 16:9. */
  whole: boolean;
  /** Whether plans, views and props follow from the pick. */
  more: boolean;
}

export function placeWords(s: { video?: FilmVideo }): PlaceWords {
  if (filmVideo(s).backend === 'blender') {
    return {
      sub: (l, r, rounds, picked, making) => (l.unused ? 'Not used: the script names no such place. Its pictures stay here.' : backgroundLine(r, rounds, picked, making)),
      picked: 'picked', pick: (c) => `Pick ${c}`, ask: (c, place) => `Pick ${c} for ${place}`, under: 'This stands behind the characters', path: false,
      feed: 'the pictures of each place, round by round', whole: true, more: false,
    };
  }
  return {
    picked: 'master picked', pick: (c) => `Pick ${c} as master`, ask: (c, place) => `Pick ${c} as the master for ${place}`, under: 'Master picked', path: true,
    feed: 'masters, views and props, round by round', whole: false, more: true,
  };
}
