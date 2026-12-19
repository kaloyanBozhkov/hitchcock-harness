// The pick-ups in the Takes view: listed with the takes under the layout, so one can be switched for another. Pure: the Edit page (EditPage.tsx) and
// scripts/pickuprows-test.ts use it.
//
// A pick-up's take is a row of its scene, as the scene's own takes are. Each of its shots sits in the column of the
// place it stands for, as the Shots page places it (components/shots/places.ts, the one mapping, never a second): a
// one-shot pick-up of place 1 in Shot 1's column, FIX-tight-S6 (which calls its shot "10") in the column the cut has it
// in. Its numbers are the take's for the whole page, so a click tries it in that place, the cut's clip of it is "in the
// film" there, and a drag puts it there, as with every other take. A shot whose place is not known is shown in an "Other
// shots" column at the end, with why; a click on it still tries it where its own number says. A shot that stands for
// several places (FIX-tide-S1 take 2 for 5 and 6) sits under the first and is named "5–6" (`stands`). Where a place
// comes from, and in what order the evidence counts, is places.ts's alone (docs/places.md).
//
// Copies: before this, pick-up takes were copied by hand under their scene's take 1 as variations (their
// variation.json says `copyOf`, the pick-up take's file). Once that take is listed in its own right the copy is left
// out of the rows and of every count of takes ("new" tags, the strip's dots); a clip of the copy in the cut marks the
// pick-up's own shot as in the film. Nothing on disk is changed.
import type { Timeline } from '@/server/types';
import { genOf, placeTag, shotPlaces, takeFolder, takeLabel, type GenPlan, type Made } from '@/components/shots/places';
import { parseShotId, plainTag, sceneTag } from './shotCols';
import { madeFromOf, shotsOf, withMadeFrom, type BySrc, type TakeShots } from './shots';
import { withUnderPlan } from './shotPlan';

/** A shot shown in the "Other shots" column: its take's file and its place in the take (1, 2, 3 …). */
export const otherKey = (src: string, i: number): string => `${src}|${i}`;

/** How a take's shots are numbered here: `ids`/`tags` as TakeShots carries them, and the shots (by `i`) whose place is
 *  not known. */
export interface Placed { ids: number[]; tags?: string[]; other: number[] }

export interface PickupView {
  /** The takes the page lists: a copy of a listed take left out; each pick-up take numbered by the places it stands for. */
  takes: TakeShots[];
  /** Every ready take by its file, the copies too (the cut may play one), a copy numbered as the take it copies. */
  by: BySrc;
  /** The shots shown under "Other shots" (otherKey). */
  other: Set<string>;
  /** A copy's file → the file of the take it copies, for the takes listed in their own right. */
  alias: Map<string, string>;
  /** Each pick-up take's numbers, for `keep` the next time (a place the cut gave stays when the cut changes). */
  placed: Map<string, Placed>;
  /** What the shots of pick-ups stand for, by otherKey, where the column alone does not say it: `label` "5–6" for a shot
   *  that stands for several places, and `note`, how its place was known or why it has none (places.ts says). */
  stands: Map<string, { label?: string; note?: string; conflict?: string }>;
}

const lower = (s: string) => s.charAt(0).toLowerCase() + s.slice(1);
const norm = (p: string) => p.trim().replace(/\\/g, '/').replace(/^\.\//, '');

/** The copies among the takes: a variation whose `copyOf` names another take listed here (by its file, or by the same
 *  path under the film), → that take's file. */
export function copiesOf(takes: TakeShots[]): Map<string, string> {
  const out = new Map<string, string>();
  const real = takes.filter((t) => !t.variation?.copyOf);
  for (const t of takes) {
    const c = t.variation?.copyOf;
    if (!c) continue;
    const want = norm(c);
    const orig = real.find((x) => x.src === want || x.src.endsWith(`/${want}`) || want.endsWith(`/${x.src}`));
    if (orig && orig.src !== t.src) out.set(t.src, orig.src);
  }
  return out;
}

/** A pick-up take: a take of another generation folder than its scene's own (generations/FIX-shell-S2 for S2). Tests and
 *  blocks keep their own ways (a take with a `group` is a test). */
export const isPickup = (t: TakeShots): boolean => !t.group && !t.variation && genOf(t.src) !== t.scene && /^FIX-/i.test(genOf(t.src));

/** A pick-up's take that is a new beat put into its scene, not a redo of any of its shots (FIX-settled-S1, two
 *  close-ups that go after S1 shot 1): nothing on record says which shots it redoes. A pick-up redoes shots when its
 *  folder has a stands record (`<G>-stands.json`); when the server numbered its shots by its scene's (`ids`/`tags`: its
 *  shots file or its previz says "5", "4B", "3, 4"); when its shots file or newest prompt names any shot other than 1, 2,
 *  3 … in order; or when it is the whole scene again (as many shots as the scene's own shots file, or more). A shots
 *  file of "1", "2" alone cannot tell a redo of the scene's shots 1 and 2 from two new shots, and is read as new shots:
 *  the take then goes in place of its own pick-up's clips, else at the playhead, never over a shot of the scene by guess.
 *  Without its folder's shot list (not read yet, or none) it is not called new. */
export function newBeatOf(t: TakeShots, gens: GenPlan[]): boolean {
  if (!isPickup(t) || t.ids || t.tags) return false;
  const g = gens.find((x) => x.name === genOf(t.src));
  if (!g || g.stands) return false;
  const lists = [g.plan?.map((p) => p.id), g.prompt].filter((x): x is string[] => !!x?.length);
  if (!lists.length || !lists.every((ids) => ids.every((x, k) => placeTag(x) === String(k + 1)))) return false;
  const whole = gens.find((x) => x.name === t.scene)?.plan?.length;
  return !!whole && Math.max(...lists.map((x) => x.length)) < whole;
}

/** The cut with every clip of a copy played from the take it copies, and every clip of a processed copy (`madeFrom`,
 * ) from the take it was made from. */
export function unCopied(cut: Timeline | undefined, alias: Map<string, string>): Timeline | undefined {
  if (!cut) return cut;
  const made = madeFromOf(cut);
  if (!alias.size && !made.size) return cut;
  const orig = (src: string) => alias.get(made.get(src) ?? src) ?? made.get(src);
  return { ...cut, tracks: cut.tracks.map((t) => ({ ...t, clips: t.clips.map((c) => { const o = c.src ? orig(c.src) : undefined; return o ? { ...c, src: o } : c; }) })) };
}

/** The numbers a take's shots get from their places, or undefined when they do not make a whole set (two shots of one
 *  number with nothing telling them apart). Unknown places keep the shot's own number. */
function numbersOf(own: { n: number; i: number; tag?: string }[], place: (i: number) => string | undefined): { ids: number[]; tags?: string[] } | undefined {
  const parts = own.map((s) => {
    const p = place(s.i);
    const id = p !== undefined ? parseShotId(p) : undefined;
    return id ?? { n: s.n, tag: s.tag ?? String(s.n) };
  });
  // two shots that stand for one place (a shot the take was cut in two that its list calls one): told apart by
  // a letter in the take's numbers, side by side in the place's cell; the page names them by what they stand for
  if (parts.every((x) => x.tag === String(x.n)) && new Set(parts.map((x) => x.n)).size !== parts.length) {
    const seen = new Map<number, number>();
    const many = (n: number) => parts.filter((x) => x.n === n).length > 1;
    parts.forEach((x, k) => { if (many(x.n)) { const j = seen.get(x.n) ?? 0; seen.set(x.n, j + 1); parts[k] = { n: x.n, tag: `${x.n}${String.fromCharCode(97 + j)}` }; } });
  }
  const lettered = parts.some((x) => x.tag !== String(x.n));
  const keys = parts.map((x) => (lettered ? x.tag : String(x.n)));
  if (new Set(keys).size !== keys.length) return undefined;
  if (lettered && !parts.every((x) => parseShotId(x.tag)?.n === x.n)) return undefined;
  return { ids: parts.map((x) => x.n), ...(lettered ? { tags: parts.map((x) => x.tag) } : {}) };
}

/** The numbers of a take whose shots stand in more than one scene: `ids` each shot's place number in its own
 *  scene, `tags` every shot's id, a shot of another scene than `home` named with it ("S3:4"; shotCols.ts sceneTag).
 *  Undefined when two shots of one scene stand for one place. */
function splitNumbers(own: { n: number; i: number; tag?: string }[], place: (i: number) => string | undefined, scenes: string[], home: string): { ids: number[]; tags: string[] } | undefined {
  const parts = own.map((s, k) => {
    const p = place(s.i);
    const id = p !== undefined ? parseShotId(plainTag(p)) : undefined;
    const x = id ?? { n: s.n, tag: plainTag(s.tag ?? String(s.n)) };
    return { n: x.n, tag: scenes[k] !== home ? `${scenes[k]}:${x.tag}` : x.tag };
  });
  if (new Set(parts.map((x) => x.tag)).size !== parts.length) return undefined;
  return { ids: parts.map((x) => x.n), tags: parts.map((x) => x.tag) };
}

/** The takes as the Takes view lists them (see the head of this file). `gens` and `checks` are the Shots page's
 *  (GET …/shotlist); without them the pick-ups keep the numbers the server gave. `keep`: the last answer's `placed`. */
export function pickupView(input: {
  takes: TakeShots[]; scenes: { id: string; title?: string; shots?: number }[];
  gens?: GenPlan[]; checks?: Record<string, number[]>; cut?: Timeline; keep?: Map<string, Placed>;
}): PickupView {
  const alias = copiesOf(input.takes);
  // a pick-up's take named as the cut names it: "FIX-close-S6 · take 2" (the server says "FIX close S6 · take 2")
  // a pick-up's scene is its stands record's when it names one ("FIX-S34-fluid" is no scene "S34"; its record
  // says S4, the scene of most of its shots)
  const recScene = (t: TakeShots) => input.gens?.find((g) => g.name === genOf(t.src))?.stands?.scene;
  const listed = input.takes.filter((t) => !alias.has(t.src)).map((t) => (isPickup(t) ? { ...t, ...(recScene(t) && recScene(t) !== t.scene ? { scene: recScene(t)! } : {}), name: `${genOf(t.src)} · ${lower(takeLabel(t.name, genOf(t.src)))}` } : t));
  const placed = new Map<string, Placed>();
  const other = new Set<string>();
  const stands = new Map<string, { label?: string; note?: string; conflict?: string }>();
  let takes = listed;
  if (input.gens) {
    const checks = input.checks ?? {};
    const list = shotPlaces({
      scenes: input.scenes.map((s) => ({ id: s.id, title: s.title ?? s.id, ...(s.shots ? { shots: s.shots } : {}) })),
      gens: input.gens,
      // a take its under.json places among another's shots is placed by its numbers there (a scene's
      // take 2 that is shots 3–7 of take 1's plan, so a pick-up after it in the cut does not stand for "6–7")
      takes: withUnderPlan(listed, input.cut).map((t) => ({ ...t, ...(checks[takeFolder(t.src)] ? { planned: checks[takeFolder(t.src)] } : {}) })),
      cut: unCopied(input.cut, alias),
    });
    // every shot of every take: the place it stands for, or none (with whether the film uses it)
    const where = new Map<string, { place?: string; scene?: string; inFilm: boolean }>();
    let sceneNow = '';
    const put = (m: Made, place?: string) => {
      const k = otherKey(m.src, m.i);
      if (!where.has(k) || (place && !where.get(k)!.place)) where.set(k, { ...(place ? { place, scene: sceneNow } : {}), inFilm: m.inFilm });
      if (m.label || m.note || m.conflict) stands.set(k, { ...(m.label ? { label: m.label } : {}), ...(m.note ? { note: m.note } : {}), ...(m.conflict ? { conflict: m.conflict } : {}) });
    };
    for (const s of list.scenes) {
      sceneNow = s.id;
      for (const v of s.versions) for (const p of v.places) for (const m of p.versions) put(m, p.id);
      for (const m of s.other) put(m);
      for (const x of s.extras) put(x.v);
    }
    takes = listed.map((t) => {
      // a take the placing engine numbered (placeView.ts) keeps its numbers
      if (!isPickup(t) || t.state !== 'ready' || t.placed === 'engine') return t;
      const own = shotsOf(t);
      if (!own.length) return t;
      const was = input.keep?.get(t.src);
      const kept = was && was.ids.length === own.length ? was : undefined;
      const unknown: number[] = [];
      const place = (i: number): string | undefined => {
        const w = where.get(otherKey(t.src, i));
        if (w?.place) return w.place;
        // a place the cut gave before stays when the cut no longer says (the shot was swapped out)
        if (kept && !kept.other.includes(i)) return kept.tags?.[i - 1] ?? String(kept.ids[i - 1]);
        // nothing says which place it stands for, the cut included: it is one of the other shots, in the film or not
        // (never under its own number, even when it is in the film)
        if (!unknown.includes(i)) unknown.push(i);
        return undefined;
      };
      // a pick-up whose shots stand in more than one scene: each shot keeps its own scene's place, and the shots
      // of a scene other than the take's carry it in their id ("S3:4"), so S3's place 4 and S4's place 4 stay two shots
      // (a place the cut gave before and keeps, "S3:4", keeps its scene too)
      const scenes = own.map((s) => where.get(otherKey(t.src, s.i))?.scene ?? (kept && !kept.other.includes(s.i) ? sceneTag(kept.tags?.[s.i - 1])?.scene : undefined) ?? t.scene);
      if (scenes.some((x) => x !== t.scene)) {
        const split = splitNumbers(own, place, scenes, t.scene);
        if (split) {
          placed.set(t.src, { ...split, other: unknown });
          for (const i of unknown) other.add(otherKey(t.src, i));
          const { ids: _i, tags: _t, ...rest } = t;
          void _i; void _t;
          return { ...rest, ...split, ...(unknown.length ? { unplaced: unknown } : {}) };
        }
      }
      const nums = numbersOf(own, place);
      const p: Placed = { ...(nums ?? { ids: own.map((s) => s.n), ...(own.some((s) => s.tag) ? { tags: own.map((s) => s.tag ?? String(s.n)) } : {}) }), other: unknown };
      placed.set(t.src, p);
      for (const i of unknown) other.add(otherKey(t.src, i));
      const { ids: _i, tags: _t, ...rest } = t;
      void _i; void _t;
      return { ...rest, ids: p.ids, ...(p.tags ? { tags: p.tags } : {}), ...(unknown.length ? { unplaced: unknown } : {}), ...(newBeatOf(t, input.gens!) ? { newBeat: true } : {}) };
    });
  }
  // a take whose under.json maps it one to one onto another of its scene's takes is numbered as that take
  // (shotPlan.ts withUnderPlan): its shots pair with that take's shot by shot
  takes = withUnderPlan(takes, input.cut);
  // a copy carries the numbers of the take it copies, so its clip in the cut stands in the same place
  const bySrc = new Map(takes.map((t) => [t.src, t]));
  const copies = input.takes.filter((t) => alias.has(t.src)).map((t) => {
    const o = bySrc.get(alias.get(t.src)!);
    if (!o || shotsOf(o).length !== shotsOf(t).length || o.state !== 'ready' || t.state !== 'ready') return t;
    const { ids: _i, tags: _t, ...rest } = t;
    void _i; void _t;
    return { ...rest, ...(o.ids ? { ids: o.ids } : {}), ...(o.tags ? { tags: o.tags } : {}), ...(o.newBeat ? { newBeat: true } : {}) };
  });
  // each take knows how many shots its scene's plan has (its shots file, else the film's list), so a lay can tell which of
  // two takes cut into different counts is numbered as the plan (shots.ts ownNumbersSure)
  const planOf = new Map<string, number>();
  for (const sc of input.scenes) { const g = input.gens?.find((x) => x.name === sc.id)?.plan?.length; const n = g ?? sc.shots; if (n) planOf.set(sc.id, n); }
  if (planOf.size) takes = takes.map((t) => (planOf.has(t.scene) ? { ...t, scenePlan: planOf.get(t.scene) } : t));
  // a processed copy the cut plays (cropped, a colour pass: `madeFrom`) is known as the take it was made from,
  // as a copy is: its clips are that take's shots, and the Takes view marks them in the film under that take
  const by: BySrc = withMadeFrom(new Map([...takes, ...copies].filter((t) => t.state === 'ready').map((t) => [t.src, t])), input.cut);
  for (const [copy, take] of madeFromOf(input.cut)) if (by.has(copy) && !alias.has(copy)) alias.set(copy, alias.get(take) ?? take);
  return { takes, by, other, alias, placed, stands };
}

/** The shots the film uses ("<src>#<n>", components/edit/shots.ts inFilm), each copy's also said as the take it copies. */
export function withAliases(used: Set<string>, alias: Map<string, string> | undefined): Set<string> {
  if (!alias?.size) return used;
  const out = new Set(used);
  for (const k of used) {
    const h = k.lastIndexOf('#');
    const src = k.slice(0, h);
    const o = alias.get(src);
    if (o) out.add(`${o}${k.slice(h)}`);
  }
  return out;
}
