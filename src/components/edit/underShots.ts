// A take cut differently, its shots under the film's take's shots. Without a list such a take is drawn as one strip
// in its own order (shotPlan.ts). When Alma writes `under.json` in the take's
// folder (beside its video, like cuts.json), `{"under":[1,2,2,3,4,5]}` or the bare list, each of the take's shots is
// drawn under the scene's shot column it names: one entry a shot, in the take's order; a number (2, "2") or a number
// with a letter ("2b", a shot of that column with that id); null for a moment no column shows. The take is still tried
// whole (ShotViews.tsx), unless the list is one to one (underOneToOne). Pure: scripts/under-shots-test.ts.
import { parseShotId } from './shotCols';
import type { Shot } from './shots';

/** `under.json` read leniently: each entry as a shot id ("2", "2b") or null (null, or anything that is no shot id).
 *  Undefined when the file holds no list or an empty one. */
export function readUnder(v: unknown): (string | null)[] | undefined {
  const list = Array.isArray(v) ? v : v && typeof v === 'object' && Array.isArray((v as { under?: unknown }).under) ? (v as { under: unknown[] }).under : undefined;
  if (!list || !list.length) return undefined;
  return list.map((x) => (x === null ? null : parseShotId(x)?.tag ?? null));
}

/** Where each shot of the take is drawn: `cells[c]`, the take's shots (0-based, in the take's order) under column c + 1;
 *  `none`, the shots that match no column, each drawn in the cell of the shot before it, after it (the join after that
 *  column), or at the start of the first column when nothing comes before. */
export interface UnderLayout { cells: number[][]; none: Set<number> }

/** The layout of `under` over `cols` columns for a take of `shots` shots. `tags`: the lettered shot ids the columns'
 *  takes have ("2b"); a lettered entry names a column only through one of them. An entry naming no column is null.
 *  Undefined (the take drawn as one strip, as before) when there is no list, its count is not the take's, there are no
 *  columns, or no entry names a column. */
export function underLayout(under: (string | null)[] | undefined, shots: number, cols: number, tags: Set<string> = new Set()): UnderLayout | undefined {
  if (!under || !shots || under.length !== shots || cols < 1) return undefined;
  const colOf = under.map((x) => {
    const p = x === null ? undefined : parseShotId(x);
    if (!p || p.n > cols) return 0;
    if (p.tag !== String(p.n) && !tags.has(p.tag)) return 0;
    return p.n;
  });
  if (!colOf.some((c) => c > 0)) return undefined;
  const cells: number[][] = Array.from({ length: cols }, () => []);
  const none = new Set<number>();
  let last = 1;
  colOf.forEach((c, k) => {
    if (c) last = c; else none.add(k);
    cells[(c || last) - 1].push(k);
  });
  return { cells, none };
}

// One to one (a take 2 with under.json [1,2,3,4,5] under take 1's five shots, which must be chosen shot by shot, not
// all at once). When the list names shots of
// the other take, each once, in its order, and nothing else, the take is of that take's shot plan after all: its shots
// pair with that take's by the list (shot k of the take in the place of the shot `under[k]` names, whatever the take's
// own numbers), drawn in the columns and tried shot by shot (shotPlan.ts samePlan, withUnderPlan), never whole.
// Gaps allowed (a take 2 with under.json [3,4,5,6,7] under take 1's seven shots, each to be chosen on its own): a shot of the other take the
// list does not name is an empty cell in the take's row, as a pick-up's columns before its shots are.

/** The id a shot is known by in its column: "7b" for a lettered one, else its number. */
const idOf = (s: Shot): string => (s.tag && s.tag !== String(s.n) ? s.tag : String(s.n));

/** Where each shot of the take pairs in `onto` (the index of the shot of `onto` its entry names), when `under` (a take of
 *  `count` shots) maps it onto `onto`: one entry a shot of the take, every entry a shot of `onto`, none named twice, in
 *  their order (no null, no unknown label, none out of order; shots of `onto` left out are allowed).
 *  Undefined otherwise. */
export function underPairs(under: (string | null)[] | undefined, count: number, onto: Shot[]): number[] | undefined {
  if (!under || !count || under.length !== count || !onto.length) return undefined;
  const out: number[] = [];
  let last = -1;
  for (const x of under) {
    if (x === null) return undefined;
    const j = onto.findIndex((s) => idOf(s) === x);
    if (j <= last) return undefined;
    out.push(j);
    last = j;
  }
  return out;
}

/** `under` maps the take's shots onto `onto` (underPairs; gaps allowed). */
export const underOneToOne = (under: (string | null)[] | undefined, count: number, onto: Shot[]): boolean => !!underPairs(under, count, onto);

/** The numbers (and letters, when one has a letter) the take's shots take on when they pair with `onto` by `under`:
 *  the numbers of the shots of `onto` its entries name, shot for shot; without `under`, all of `onto`'s. */
export function pairedIds(onto: Shot[], under?: (string | null)[]): { ids: number[]; tags?: string[] } {
  const pairs = under ? underPairs(under, under.length, onto) : undefined;
  const named = pairs ? pairs.map((j) => onto[j]) : onto;
  const lettered = named.some((s) => idOf(s) !== String(s.n));
  return { ids: named.map((s) => s.n), ...(lettered ? { tags: named.map(idOf) } : {}) };
}
