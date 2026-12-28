// The script's words and the owner's, side by side: which words are not the same in both. For the eye only; whether a line was
// said right is the studio's word (tools/voices/film.py canon), which also knows that "40" is forty.
export interface Piece { text: string; differs: boolean }

export const plain = (w: string): string => w.toLowerCase().normalize('NFKD').replace(/[^\p{L}\p{N}]+/gu, '');

/** The words of both, and the pairs that are the same in both, in the same order: [the place in A, the place in B]. */
export function matches(a: string, b: string): { A: string[]; B: string[]; pairs: [number, number][] } {
  const [A, B] = [a, b].map((t) => t.split(/\s+/).filter(Boolean));
  const [x, y] = [A, B].map((ws) => ws.map(plain));
  const best = Array.from({ length: A.length + 1 }, () => new Array<number>(B.length + 1).fill(0));
  for (let i = A.length - 1; i >= 0; i--) for (let j = B.length - 1; j >= 0; j--) best[i][j] = x[i] === y[j] ? best[i + 1][j + 1] + 1 : Math.max(best[i + 1][j], best[i][j + 1]);
  const pairs: [number, number][] = [];
  for (let i = 0, j = 0; i < A.length && j < B.length;) {
    if (x[i] === y[j]) pairs.push([i++, j++]); else if (best[i + 1][j] >= best[i][j + 1]) i++; else j++;
  }
  return { A, B, pairs };
}

/** Both texts cut into runs of words that are in the other one, in the same order, and runs that are not. */
export function differ(a: string, b: string): [Piece[], Piece[]] {
  const { A, B, pairs } = matches(a, b);
  const pieces = (words: string[], in_: Set<number>): Piece[] => words.reduce<Piece[]>((out, w, i) => {
    // a dash or a dot alone is no word of either
    const differs = !in_.has(i) && plain(w) !== '';
    const last = out.at(-1);
    return last?.differs === differs ? [...out.slice(0, -1), { text: `${last.text} ${w}`, differs }] : [...out, { text: w, differs }];
  }, []);
  return [pieces(A, new Set(pairs.map(([i]) => i))), pieces(B, new Set(pairs.map(([, j]) => j)))];
}
