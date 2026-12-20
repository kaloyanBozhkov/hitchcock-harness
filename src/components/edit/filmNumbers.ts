// The numbers the Edit page shows follow the take in the film, counting the shots as the film plays them. Say S4's take
// 2, in the film, is five shots with an under.json [3,4,5,6,7] over take 1's seven: it is renumbered by its list
// (shotPlan.ts withUnderPlan), so the columns are take 1's 1–7 and a pick-up standing for take 1's shot 6 sits under
// "Shot 6", while the film plays it as its fourth shot.
//
// Every id, record, pairing and file keeps the plan's numbers. Only what the page shows changes: when the film's take of a
// scene (shotPlan.ts filmTakeOf) is renumbered by its list (it does not hold the plan's shots 1..n as its own 1..n), a
// column is shown by the place of its shot in the film's take (S4: the plan's 3..7 are shown 1..5); a column the film's
// take has no shot for shows no number. Lettered shots keep their letter ("7b" → "5b"). When the film's take is the
// planned take, or no take of the scene is in the film, nothing changes. Pure: scripts/shown-number-test.ts.
import type { Timeline } from '@/server/types';
import { inFilm, labelShot, shotsOf, shotTimeline, subTag, type BySrc, type Shot, type TakeShots } from './shots';
import { filmTakeOf } from './shotPlan';
import { parseShotId, plainTag } from './shotCols';

/** A scene whose film's take is renumbered by its list: that take, its name, and each plan column's shown number. */
export interface SceneNumbers { scene: string; take: TakeShots; name: string; cols: Map<number, number> }
/** Per scene, only for the scenes whose numbers are shown otherwise; a scene not in it shows the plan's numbers. */
export type FilmNumbers = Map<string, SceneNumbers>;

const idOf = (s: Shot): string => subTag(s) ?? String(s.n);
const same = (a: string[], b: string[]) => a.length === b.length && a.every((x, k) => x === b[k]);

/** The shown numbers of a scene whose film's take is `take`, or undefined (the plan's own) when it holds the plan's
 *  shots 1..n as its own 1..n, or it was not renumbered by an under.json of its own. */
export function sceneNumbers(scene: string, take: TakeShots | undefined, name?: string): SceneNumbers | undefined {
  // (not idleUnder: once renumbered, the take's ids are its list's)
  if (!take?.under) return undefined;
  const shots = shotsOf(take);
  const ids = shots.map(idOf);
  // renumbered by its list: its shots carry the ids the list names (withUnderPlan, pairedIds)
  if (!shots.length || !same(ids, take.under.map((x) => x ?? ''))) return undefined;
  if (shots.every((s, k) => s.n === k + 1)) return undefined;
  const cols = new Map<number, number>();
  for (const s of shots) if (!cols.has(s.n)) cols.set(s.n, cols.size + 1);
  return { scene, take, name: name ?? take.name, cols };
}

/** Every scene's shown numbers: the film's take of each scene as the cut `cut` plays it (the cut as saved, as
 *  withUnderPlan reads it). `names`: the takes' names as the page says them. */
export function filmNumbers(takes: TakeShots[], cut: Timeline | undefined, by: BySrc, names?: Map<string, string>): FilmNumbers {
  const out: FilmNumbers = new Map();
  if (!cut || !takes.some((t) => t.under)) return out;
  const used = inFilm(shotTimeline(cut, by), by);
  for (const scene of new Set(takes.filter((t) => t.under).map((t) => t.scene))) {
    const f = filmTakeOf(scene, takes, used, by);
    const sn = sceneNumbers(scene, f, f ? names?.get(f.src) : undefined);
    if (sn) out.set(scene, sn);
  }
  return out;
}

/** The number shown for the plan's column `n`: its place in the film's take, null when the film's take has no shot
 *  there; `n` itself without `sn`. */
export const shownNo = (sn: SceneNumbers | undefined, n: number): number | null => (sn ? sn.cols.get(n) ?? null : n);

/** The id shown for the plan's shot id ("6" → "4", "7b" → "5b"); null when the film's take has no shot in its column;
 *  the id itself without `sn` (or when it is no shot id). */
export function shownId(sn: SceneNumbers | undefined, id: string | number): string | null {
  // (a shot named with its scene, "S3:4", is shot 4 of that scene:)
  if (typeof id === 'string') id = plainTag(id);
  const p = parseShotId(id);
  if (!sn || !p) return String(id);
  const m = shownNo(sn, p.n);
  return m === null ? null : `${m}${p.tag.slice(String(p.n).length)}`;
}

/** A shown range or list of ids ("5–6", stands.ts placesLabel): each number in it shown; a number not in the film's
 *  take keeps the plan's. */
export function shownIds(sn: SceneNumbers | undefined, label: string): string {
  if (!sn) return label;
  return label.replace(/\d+[a-z]?/gi, (x) => shownId(sn, x) ?? x);
}

const tn = (sn: SceneNumbers) => sn.name.replace(/^.*·\s*/, '');

/** The heading's title of a renumbered column ("Shot 4 · the plan's shot 6"), or of a column the film's take has no
 *  shot for ("Not in take 2 · the plan's shot 1"). Undefined without `sn`. */
export function headTitle(sn: SceneNumbers | undefined, n: number): string | undefined {
  if (!sn) return undefined;
  const m = shownNo(sn, n);
  return m === null ? `Not in ${tn(sn)} · the plan's shot ${n}` : `Shot ${m} · the plan's shot ${n}`;
}

/** "shot 4" as the page shows it; "the plan's shot 1" for a shot the film's take has no place for. */
export function shotSaid(sn: SceneNumbers | undefined, id: string | number): string {
  if (typeof id === 'string') id = plainTag(id);
  const m = shownId(sn, id);
  return m === null ? `the plan's shot ${id}` : `shot ${m}`;
}

/** The words for Alma, both numberings: "shot 4 of take 2 (the plan's shot 6)"; "the plan's shot 1 (not in take 2)";
 *  "shot 6" without `sn`. */
export function bothSaid(sn: SceneNumbers | undefined, id: string | number): string {
  if (typeof id === 'string') id = plainTag(id);
  if (!sn) return `shot ${id}`;
  const m = shownId(sn, id);
  return m === null ? `the plan's shot ${id} (not in ${tn(sn)})` : `shot ${m} of ${tn(sn)} (the plan's shot ${id})`;
}

/** A clip's name with the shot its label names ("S4 · FIX-S4-lamp · take 2 · shot 6") shown by the film's take
 *  ("… · shot 4"); `alma`: both numberings ("… · shot 4 of take 2 (the plan's shot 6)"). `id`: the plan's id of the
 *  shot the clip shows, when known (else the one its label names). The name as it was without `sn`. */
export function shownName(name: string, sn: SceneNumbers | undefined, id?: string | number, alma = false): string {
  if (!sn) return name;
  const m = /(·\s*)shot\s+(\d+[a-z]?)(?=\s*(?:\(|$))/i.exec(name);
  if (!m) return name;
  const plan = id ?? labelShot({ label: name } as Parameters<typeof labelShot>[0]) ?? m[2];
  const words = alma ? bothSaid(sn, plan) : shotSaid(sn, plan);
  return `${name.slice(0, m.index)}${m[1]}${words}${name.slice(m.index + m[0].length)}`;
}

/** A shot's id in a list of shots of a scene ("S4 shots 1 and 4", shots.ts picksWords): the shown one ("4"), "1 of the
 *  plan" for one not in the film's take; `alma`: "4 of take 2 (the plan's shot 6)". The id itself without `sn`. */
export function idWord(sn: SceneNumbers | undefined, id: string, alma = false): string {
  if (typeof id === 'string') id = plainTag(id);
  if (!sn) return id;
  const m = shownId(sn, id);
  if (m === null) return alma ? `${id} of the plan (not in ${tn(sn)})` : `${id} of the plan`;
  return alma ? `${m} of ${tn(sn)} (the plan's shot ${id})` : m;
}
