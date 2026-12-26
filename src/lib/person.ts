// One character's name in its many spellings, as the studio's tools compare them (studio/tools/lib/person.py, where the why is;
// scripts/names-test.ts holds the two together): "lil bobby bob-bob" in the ID table, LIL BOBBY BOB-BOB in the script and the tag
// LIL_BOBBY_BOB_BOB in a previz take are one person, and "Bob" is another.
import { latin } from './latin';

const alike = (s: string): string => s.normalize('NFKC').replace(/[‐‑‒–—−]/g, '-').replace(/[‘’ʼ′`´]/g, "'").replace(/_/g, ' ');

/** A name as it is written, but for capitals, spaces and the shape of a hyphen or an apostrophe: one name's key. */
export const spelt = (s: string): string => alike(s).trim().split(/\s+/).join(' ').toUpperCase().toLowerCase();

/** Its Latin letters and digits, in words; '' when a letter of it has none (小明), which only the name as written tells. */
const letters = (s: string): string => {
  const l = latin(alike(s)).toLowerCase();
  return /[^\x00-\x7f]/.test(l.replace(/[^\p{L}\p{N}]/gu, '')) ? '' : (l.match(/[a-z0-9]+/g) ?? []).join(' ');
};

/** Whether two spellings can be one name. Whom one means in a film, findPerson says: Zoe and Zoë can be two people. */
export const samePerson = (a: string, b: string): boolean => !!spelt(a) && (spelt(a) === spelt(b) || (!!letters(a) && letters(a) === letters(b)));

/** Whom a name means among these: the one written so, else the only one with the same letters. Several with one name (a character's
 *  looks: C01 Ines, C01a Ines) are one speaker: the first. */
export function findPerson<T>(who: string, people: readonly T[], nameOf: (p: T) => string): T | undefined {
  for (const by of [spelt, letters]) {
    const w = by(who);
    const got = w ? people.filter((p) => by(nameOf(p)) === w) : [];
    if (got.length) return new Set(got.map((p) => spelt(nameOf(p)))).size === 1 ? got[0] : undefined;
  }
  return undefined;
}
