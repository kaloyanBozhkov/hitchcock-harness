// Finding a moment by what it says (#moments): the same few lines as the studio's tools/blender/moment.py, and one list of cases tests both
// (studio/moments/search-cases.json, scripts/moments-page-test.ts). No AI: six to ten phrases on a card are enough.
export interface Findable { id: string; name: string; means: string; says: string[]; when: string }

const SMALL = new Set(('a an and are as at be but by for from has have i in is it its me my of on one or she he so some somebody someone something that the their them '
  + 'then there they thing things this to too up us was we what when who will with you your').split(' '));

/** A word without its ending, so that "messages pouring" finds "a message pours". */
function stem(w: string): string {
  const cut = (s: string): string => (/([b-df-hj-np-tv-z])\1$/.test(s) ? s.slice(0, -1) : s);
  const bare = w.length >= 6 && w.endsWith('ing') ? cut(w.slice(0, -3))
    : w.length >= 5 && w.endsWith('ed') ? cut(w.slice(0, -2))
      : /(?:[sxz]|ch|sh)es$/.test(w) ? w.slice(0, -2)
        : w.length >= 4 && /[^s]s$/.test(w) ? w.slice(0, -1) : w;
  return bare.replace(/e$/, '');
}
const plainOf = (text: string): string => text.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase();
const splitOf = (plain: string): string[] => plain.split(/[^\p{L}\p{N}]+/u).filter(Boolean);
/** The words that count, each once. */
export const wordsOf = (text: string): string[] => [...new Set(splitOf(plainOf(text)).filter((w) => w.length > 1 && !SMALL.has(w)).map(stem))];

const byId = (a: Findable, b: Findable): number => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
/** Whether a text of a card has the word that is asked for. */
type Has = (text: string) => boolean;
const whole = (word: string): Has => (text) => wordsOf(text).includes(word);

/** Those that have half of the words or more, the best first. */
function rank<T extends Findable>(all: readonly T[], asked: Has[]): T[] {
  return all.map((m) => {
    const points = asked.map((has): number => (has([m.means, ...m.says].join(' ')) ? 3 : has(m.name) ? 2 : has(m.when) ? 1 : 0));
    return { m, found: points.filter(Boolean).length, points: points.reduce((a, b) => a + b, 0) };
  }).filter((x) => x.found > 0 && x.found * 2 >= asked.length).sort((a, b) => b.points - a.points || byId(a.m, b.m)).map((x) => x.m);
}

/** The moments that say it, the best first; every one of them, by its id, while nothing is asked. Whole words, as moment.py finds them. */
export const findMoments = <T extends Findable>(all: readonly T[], asked: string): T[] => (asked.trim() ? rank(all, wordsOf(asked).map(whole)) : [...all].sort(byId));

const LEAST = 3;
/** The same while somebody types, for the page alone: from three letters on the last word counts as a beginning, until a space comes after it.
 *  As long as nothing is typed that could be found (two letters, "something "), all of them stay. */
export function findTyped<T extends Findable>(all: readonly T[], asked: string): T[] {
  const plain = plainOf(asked);
  const last = /[\p{L}\p{N}]+$/u.exec(plain)?.[0] ?? '';
  const done = wordsOf(plain.slice(0, plain.length - last.length)).map(whole);
  const begins: Has[] = last.length < LEAST ? [] : [(text) => splitOf(plainOf(text)).some((w) => w.startsWith(last)) || whole(stem(last))(text)];
  const words = [...done, ...begins];
  return words.length ? rank(all, words) : [...all].sort(byId);
}

/** What was found as the page shows it, in two shelves: the one with the best find comes first; the effects do while nothing is asked and all are there. */
export function shelvesOf<T extends { kind: 'effect' | 'story' }>(found: readonly T[], all: readonly T[]): { kind: 'effect' | 'story'; moments: T[] }[] {
  const kinds = found.length < all.length && found[0]?.kind === 'story' ? (['story', 'effect'] as const) : (['effect', 'story'] as const);
  return kinds.map((kind) => ({ kind, moments: found.filter((m) => m.kind === kind) })).filter((s) => s.moments.length > 0);
}
