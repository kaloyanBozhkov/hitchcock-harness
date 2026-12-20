// Do two takes of a scene share one shot plan. Drawn by number under the scene's shot columns, a take 2 made as a long
// take without the storyboard (five or six shots of its own lengths and content) would sit shot by shot under take 1's
// six unrelated shots, and trying one of them would put it where it does not belong. Now a scene's own take whose plan is not the film's take's is drawn as one strip in its own
// order and tried whole (ShotViews.tsx, openAt.ts, shots.ts putTake). Pure: scripts/shot-plan-test.ts.
//
// The rule (samePlan):
//   1. what each take was made from, as its record of what was sent says (`plan`: the previz take, else the storyboard,
//      its `layout` names; '' when the record says none, a long take made from words alone): one names a plan and the
//      other says none → not the same; both name the same plan → the same;
//   2. anything else (no record, two different plans named, two long takes): the shots decide (linesUp): as many shots,
//      the same numbers and letters, each pair within 1 s or 40% of each other's length.
//   before both: one take's under.json maps its shots one to one onto the other's (underShots.ts
//      underOneToOne; shots of the other take it leaves out are allowed) → the same, paired by that list
//      (withUnderPlan).
import type { Timeline } from '@/server/types';
import { genOf } from '@/components/shots/places';
import { inFilm, pickupOf, shotKey, shotsOf, shotTimeline, subTag, type BySrc, type TakeShots } from './shots';
import { pairedIds, underOneToOne } from './underShots';

/** A scene's own take: not a pick-up (FIX-…), a test's, a variation or a new beat. */
export function sceneTake(t: TakeShots | undefined, scene: string): boolean {
  if (!t || t.scene !== scene || t.group || t.variation || t.newBeat) return false;
  return !pickupOf(t.src, t, scene) && !/^FIX-/i.test(genOf(t.src));
}

/** The two takes' shots line up one to one: as many, the same numbers (and letters), each pair within 1 s or 40%. */
export function linesUp(a: TakeShots, b: TakeShots): boolean {
  const sa = shotsOf(a), sb = shotsOf(b);
  if (!sa.length || sa.length !== sb.length) return false;
  return sa.every((x, i) => {
    const y = sb[i];
    const la = x.out - x.in, lb = y.out - y.in;
    return x.n === y.n && (subTag(x) ?? '') === (subTag(y) ?? '') && Math.abs(la - lb) <= Math.max(1, 0.4 * Math.max(la, lb));
  });
}

/** The two takes share one shot plan, so their shots pair by number (see the head). */
export function samePlan(a: TakeShots, b: TakeShots): boolean {
  if (a.src === b.src) return true;
  if (underOnto(a, b) || underOnto(b, a)) return true;
  const pa = a.plan, pb = b.plan;
  if (pa !== undefined && pb !== undefined) {
    if ((pa === '') !== (pb === '')) return false;
    if (pa && pa === pb) return true;
  }
  return linesUp(a, b);
}

/** The take of a scene the film plays: of the scene's own takes, the one with the most shots in the film, a copy's or a
 *  variation's shots counted for the take it was made from. Undefined when none is in the film. */
export function filmTakeOf(scene: string, takes: TakeShots[], used: Set<string>, by: BySrc): TakeShots | undefined {
  const own = takes.filter((t) => t.state === 'ready' && sceneTake(t, scene));
  if (!own.length) return undefined;
  const score = new Map<string, number>();
  const credit = (src: string, k: number) => score.set(src, (score.get(src) ?? 0) + k);
  const ownOf = (t: TakeShots): string | undefined => {
    if (own.some((o) => o.src === t.src)) return t.src;
    const v = t.variation;
    const from = v?.copyOf ?? v?.from;
    if (!from) return undefined;
    const f = from.replace(/\/+$/, '');
    return own.find((o) => o.src === f || o.src.slice(0, o.src.lastIndexOf('/')) === f)?.src;
  };
  const seen = new Set<string>();
  for (const t of [...takes, ...by.values()]) {
    if (t.scene !== scene || seen.has(t.src)) continue;
    seen.add(t.src);
    const k = shotsOf(t).filter((s) => used.has(shotKey(t.src, s))).length;
    const o = k ? ownOf(t) : undefined;
    if (o) credit(o, k);
  }
  let best: TakeShots | undefined, most = 0;
  for (const t of own) { const k = score.get(t.src) ?? 0; if (k > most) { most = k; best = t; } }
  return best;
}

/** `t`'s under.json maps its shots one to one onto `onto`'s. */
export const underOnto = (t: TakeShots, onto: TakeShots): boolean => !!t.under && underOneToOne(t.under, shotsOf(t).length, shotsOf(onto));

/** A take's under.json that names its own shots, in order (a take 1 with [1..7]): it says nothing and is read
 *  as none. */
export function idleUnder(t: TakeShots): boolean {
  if (!t.under) return false;
  const own = shotsOf(t).map((s) => subTag(s) ?? String(s.n));
  return t.under.length === own.length && t.under.every((x, k) => x === own[k]);
}

/** A take another take's list may map onto: one with no list of its own, an idle one (idleUnder), or one made from a plan
 *  (its record names a previz take or a storyboard): a list on the planned take never stops the others from pairing
 *  with it. A take with any other list is itself placed by it, never the one mapped onto. */
const pointable = (o: TakeShots): boolean => !o.under || idleUnder(o) || !!o.plan;

/** The takes with each scene's own take whose under.json maps it one to one onto another of the scene's own takes
 *  numbered as that take's shots, shot for shot (pairedIds), so every shot-by-shot way of the Takes view and
 *  the cut (columns, putShot, a newer take's shot) puts shot k of it in the place `under[k]` names. The take it maps
 *  onto: the film's take of the scene (from `cut`, the cut as saved), else the first other own take it maps onto, so it
 *  stays paired when it becomes the film's take itself. A take with an under.json is never the one mapped onto, unless
 *  the list is idle or the take was made from a plan (pointable); an idle list renumbers nothing. */
export function withUnderPlan(takes: TakeShots[], cut: Timeline | undefined): TakeShots[] {
  if (!takes.some((t) => t.under)) return takes;
  const by: BySrc = new Map(takes.filter((t) => t.state === 'ready').map((t) => [t.src, t]));
  const used = cut ? inFilm(shotTimeline(cut, by), by) : new Set<string>();
  const film = new Map<string, TakeShots | undefined>();
  return takes.map((t) => {
    if (!t.under || idleUnder(t) || t.state !== 'ready' || !sceneTake(t, t.scene)) return t;
    if (!film.has(t.scene)) film.set(t.scene, filmTakeOf(t.scene, takes, used, by));
    const f = film.get(t.scene);
    const onto = [...(f ? [f] : []), ...takes.filter((o) => o !== f)]
      .find((o) => o.src !== t.src && pointable(o) && o.state === 'ready' && sceneTake(o, t.scene) && underOnto(t, o));
    if (!onto) return t;
    const { ids: _i, tags: _t, ...rest } = t;
    void _i; void _t;
    return { ...rest, ...pairedIds(shotsOf(onto), t.under) };
  });
}

/** The scene's own takes cut differently from the film's take (their src), each to be drawn as one strip and tried
 *  whole. Empty when the film plays no take of the scene. */
export function cutDifferently(scene: string, takes: TakeShots[], used: Set<string>, by: BySrc): Set<string> {
  const ref = filmTakeOf(scene, takes, used, by);
  const out = new Set<string>();
  if (!ref) return out;
  for (const t of takes) if (t.state === 'ready' && t.src !== ref.src && t.placed !== 'engine' && sceneTake(t, scene) && shotsOf(t).length && !samePlan(ref, t)) out.add(t.src);
  return out;
}

/** Is `t` a take of its scene cut differently from the film's take of it (cutDifferently, for one take). */
export function takeCutDifferently(t: TakeShots, tl: Parameters<typeof inFilm>[0], takes: TakeShots[], by: BySrc): boolean {
  return cutDifferently(t.scene, takes, inFilm(tl, by), by).has(t.src);
}

const secs = (n: number) => `${(Math.round(n * 10) / 10).toFixed(1)} s`;
/** "Take 2 is cut differently: 5 shots, 20.1 s." `name`: the take's name as the page says it. */
export function differentWords(t: TakeShots, name: string): string {
  const shots = shotsOf(t);
  const len = shots.length ? shots[shots.length - 1].out - shots[0].in : t.seconds ?? 0;
  return `${name.charAt(0).toUpperCase()}${name.slice(1)} is cut differently: ${shots.length} ${shots.length === 1 ? 'shot' : 'shots'}, ${secs(len)}.`;
}
