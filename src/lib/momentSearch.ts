// Finding a moment by what it says (#moments): the same few lines as the studio's tools/blender/moment.py, and one list of cases tests both
// (studio/moments/search-cases.json, scripts/moments-test.ts). No AI: six to ten phrases on a card are enough.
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
/** The words that count, each once. */
export const wordsOf = (text: string): string[] => [...new Set(text.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().split(/[^\p{L}\p{N}]+/u).filter((w) => w.length > 1 && !SMALL.has(w)).map(stem))];

/** The moments that say it, the best first; every one of them, by its id, while nothing is asked. */
export function findMoments<T extends Findable>(all: readonly T[], asked: string): T[] {
  const byId = (a: T, b: T) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  if (!asked.trim()) return [...all].sort(byId);
  const words = wordsOf(asked);
  return all.map((m) => {
    const [says, name, when] = [[m.means, ...m.says].join(' '), m.name, m.when].map((t) => new Set(wordsOf(t)));
    const points = words.map((w) => (says.has(w) ? 3 : name.has(w) ? 2 : when.has(w) ? 1 : 0));
    return { m, found: points.filter(Boolean).length, points: points.reduce<number>((a, b) => a + b, 0) };
  }).filter((x) => x.found > 0 && x.found * 2 >= words.length).sort((a, b) => b.points - a.points || byId(a.m, b.m)).map((x) => x.m);
}
