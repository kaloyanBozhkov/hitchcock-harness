// The script's words and the owner's, side by side: which words are not the same in both. For the eye only; whether a line was
// said right is the studio's word (tools/voices/film.py canon), which also knows that "40" is forty.
export interface Piece { text: string; differs: boolean }

const plain = (w: string): string => w.toLowerCase().normalize('NFKD').replace(/[^\p{L}\p{N}]+/gu, '');

/** Both texts cut into runs of words that are in the other one, in the same order, and runs that are not. */
export function differ(a: string, b: string): [Piece[], Piece[]] {
  const [A, B] = [a, b].map((t) => t.split(/\s+/).filter(Boolean));
  const [x, y] = [A, B].map((ws) => ws.map(plain));
  const best = Array.from({ length: A.length + 1 }, () => new Array<number>(B.length + 1).fill(0));
  for (let i = A.length - 1; i >= 0; i--) for (let j = B.length - 1; j >= 0; j--) best[i][j] = x[i] === y[j] ? best[i + 1][j + 1] + 1 : Math.max(best[i + 1][j], best[i][j + 1]);
  const same: [Set<number>, Set<number>] = [new Set(), new Set()];
  for (let i = 0, j = 0; i < A.length && j < B.length;) {
    if (x[i] === y[j]) { same[0].add(i++); same[1].add(j++); } else if (best[i + 1][j] >= best[i][j + 1]) i++; else j++;
  }
  const pieces = (words: string[], in_: Set<number>): Piece[] => words.reduce<Piece[]>((out, w, i) => {
    // a dash or a dot alone is no word of either
    const differs = !in_.has(i) && plain(w) !== '';
    const last = out.at(-1);
    return last?.differs === differs ? [...out.slice(0, -1), { text: `${last.text} ${w}`, differs }] : [...out, { text: w, differs }];
  }, []);
  return [pieces(A, same[0]), pieces(B, same[1])];
}
