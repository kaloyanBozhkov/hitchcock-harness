import { capital, word } from '@/components/lib/format';
import type { Round } from '@/server/types';

/** A place's line on a Blender film: "2 pictures of the place. You picked r1-2: it stands behind the characters." */
export function backgroundLine(r: Round | undefined, rounds: number, picked: boolean, making: boolean): string {
  if (!r) return making ? 'The picture of the place is being made. It appears here when it lands, for you to pick.' : 'No picture of the place yet.';
  const have = `${rounds > 1 ? `Round ${/^r(\d+)/.exec(r.id)?.[1] ?? r.id} of ${rounds}: ` : ''}${r.candidates.length === 1 ? 'one picture' : `${word(r.candidates.length)} pictures`} of the place.`;
  return `${capital(have)} ${picked ? `${r.pick ? `You picked ${r.pick}: it` : 'Your pick'} stands behind the characters.` : 'The one you pick stands behind the characters.'}`;
}
