// One character's name in its many spellings, as the studio's tools compare them (studio/tools/lib/person.py, where the why is;
// scripts/names-test.ts holds the two together): "lil bobby bob-bob" in the ID table, LIL BOBBY BOB-BOB in the script and the tag
// LIL_BOBBY_BOB_BOB in a previz take are one person, and "Bob" is another.
import { latin } from './latin';

const alike = (s: string): string => s.normalize('NFKC').replace(/[‐‑‒–—−]/g, '-').replace(/[‘’ʼ′`´]/g, "'").replace(/_/g, ' ');

/** As it is written, but for capitals, spaces and the shape of a hyphen or an apostrophe. */
const written = (s: string): string => alike(s).trim().split(/\s+/).join(' ').toUpperCase().toLowerCase();

/** Its Latin letters and digits, in words; '' when a letter of it has none (小明), which only the name as written tells. */
const letters = (s: string): string => {
  const l = latin(alike(s)).toLowerCase();
  return /[^\x00-\x7f]/.test(l.replace(/[^\p{L}\p{N}]/gu, '')) ? '' : (l.match(/[a-z0-9]+/g) ?? []).join(' ');
};

/** One spelling for all of a name's: what two are compared by. */
export const personKey = (s: string): string => letters(s) || written(s);

export const samePerson = (a: string, b: string): boolean => !!written(a) && (written(a) === written(b) || personKey(a) === personKey(b));

/** Whom a name means among these: the one written so, else the only one with the same letters. */
export function findPerson<T>(who: string, people: readonly T[], nameOf: (p: T) => string): T | undefined {
  for (const spelt of [written, letters]) {
    const w = spelt(who);
    const got = w ? people.filter((p) => spelt(nameOf(p)) === w) : [];
    if (got.length) return got.length === 1 ? got[0] : undefined;
  }
  return undefined;
}
