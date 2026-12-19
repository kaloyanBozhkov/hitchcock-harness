// The Takes view by the placing engine's record: each piece under the scene and shot it shows. Pure: EditPage.tsx applies it to the
// takes before the pick-ups are placed (pickupRows.ts), scripts/take-place-wire-test.ts checks it.
//
// Only for a take whose answer from GET …/shots carries `place` (the engine is on for the film, server/edit/placeRun.ts); every
// other take comes back as it was, the same object. For such a take:
//   - a piece is numbered by the scene and planned shot the record names: under that shot's column; a piece of another
//     scene carries the scene in its id ("S7:1", as a pick-up over two scenes does), so it is drawn in that
//     scene's Takes view with a small "from S2 take 4", and its own scene says "in S7 shot 1" under the row, a link;
//   - a continuous piece over several planned shots is divided at its moment marks into parts, each under its own shot's
//     column, drawn with a dotted edge where two parts meet (`marks`: those times are no picture cut; laid into the cut a
//     part is a trim of the same take, and the cut is never split there: components/edit/shots.ts);
//   - a piece the engine is not sure of stays where the take's own numbers put it (its place in the take), marked "?", the
//     engine's two candidates in its tooltip, and is never laid by its number (`unplaced`);
//   - a take with a hand record (its under.json, a pick-up's stands record or shots file, or a record by hand) keeps it:
//     nothing is renumbered, and a piece the engine would file elsewhere is marked amber with the sentence why.
import { parseShotId, plainTag, sceneTag } from './shotCols';
import { shotsOf, type TakeShots } from './shots';
import { genOf, type GenPlan } from '@/components/shots/places';

export interface PlaceMark { t: number; place: string }
export interface PlacePieceView {
  k: number; from: number; to: number;
  /** Qualified ("S7:1"); empty when the engine files it under no planned shot. */
  places: string[];
  kind: 'one' | 'span' | 'beat' | 'none';
  after?: string; before?: string;
  confidence: number;
  unsure?: [string, string];
  why: string;
  marks: PlaceMark[];
  flags: string[];
  /** The take's hand record says otherwise: the sentence (the record is kept). */
  disagree?: string;
}
/** A take's engine record as GET …/shots sends it (server/edit/placeRecord.ts viewOf). */
export interface TakePlace { by: string; hand?: string; pieces: PlacePieceView[] }

/** What a cell says beyond its column (ShotViews.tsx reads it as it reads a pick-up's): a small label, a tooltip, amber. */
export interface CellNote { label?: string; note?: string; conflict?: string; kind?: 'from' | 'unsure' | 'conflict' | 'engine' }
/** Where a part meets another part of the same continuous piece: on its left, its right, or both. */
export type Join = 'l' | 'r' | 'lr';
/** A part of a take filed in another scene, as its own scene's row names it: "in S7 shot 1". */
export interface Away { scene: string; words: string; key: string }

export interface PlacedView {
  takes: TakeShots[];
  /** By `otherKey` (pickupRows.ts: "<src>|<i>"). */
  notes: Map<string, CellNote>;
  joins: Map<string, Join>;
  /** By take src: its parts filed in other scenes. */
  away: Map<string, Away[]>;
}

const key = (src: string, i: number) => `${src}|${i}`;
const sceneOfQ = (g: string) => g.slice(0, g.indexOf(':'));
const idOfQ = (g: string) => g.slice(g.indexOf(':') + 1);
const plainQ = (g: string) => `${sceneOfQ(g)} shot ${idOfQ(g)}`;
const secs = (t: number) => `${t.toFixed(2)} s`;
const fits = (t: TakeShots, p: TakePlace): boolean => {
  const b = [0, ...(t.cuts ?? []), t.seconds ?? 0];
  return p.pieces.length === b.length - 1 && p.pieces.every((x, i) => Math.abs(x.from - b[i]) < 0.01 && Math.abs(x.to - b[i + 1]) < 0.01);
};

interface Part { from: number; to: number; tag: string; k: number; unsure?: boolean; joinL?: boolean; joinR?: boolean; mark?: number; place?: string }

/** A pick-up's hand record the page knows of from the shot lists (GET …/shotlist `gens`): its stands record, or a shots
 *  file with as many shots as the take has pieces. The Edit page and the take tool (scripts/take-tool.ts) pass it to
 *  placedView, so both keep the same takes' hand numbering. */
export function handRecordOf(gens: GenPlan[] | undefined): (t: TakeShots) => boolean {
  return (t) => { const g = gens?.find((x) => x.name === genOf(t.src)); return !!g && genOf(t.src) !== t.scene && (!!g.stands || (g.plan?.length ?? 0) === (t.cuts?.length ?? -2) + 1); };
}

/** The takes as the Takes view draws them by their records (see the head). `hand(t)`: the take has a hand record the page
 *  knows of (a pick-up's stands record or shots file, from the shot lists), beside what the record says. */
export function placedView(takes: TakeShots[], hand: (t: TakeShots) => boolean = () => false): PlacedView {
  const notes = new Map<string, CellNote>();
  const joins = new Map<string, Join>();
  const away = new Map<string, Away[]>();
  const out = takes.map((t) => {
    const p = t.place;
    if (!p || t.state !== 'ready' || !t.cuts || !t.seconds || !fits(t, p)) return t;
    const own = shotsOf(t);
    const idle = !!t.under && t.under.every((x, k) => x === String(k + 1));
    // a hand record wins: the take as it is, a piece the engine would file elsewhere marked amber
    if (p.hand || (t.under && !idle) || hand(t)) {
      for (const x of p.pieces) if (x.disagree) notes.set(key(t.src, x.k), { label: own[x.k - 1] ? plainTag(own[x.k - 1].tag ?? String(own[x.k - 1].n)) : String(x.k), conflict: x.disagree, note: x.disagree, kind: 'conflict' });
      return t;
    }
    const parts: Part[] = [];
    for (const x of p.pieces) {
      const today = own[x.k - 1];
      const todayTag = today ? (today.tag ?? String(today.n)) : String(x.k);
      const placed = !x.unsure && x.places.length > 0 && (x.kind === 'one' || x.kind === 'span');
      if (!placed) { parts.push({ from: x.from, to: x.to, tag: todayTag, k: x.k, unsure: !!x.unsure }); continue; }
      const tagOf = (g: string) => (sceneOfQ(g) === t.scene ? idOfQ(g) : g);
      // a continuous piece: one part a planned shot, from its moment marks (one a shot after the first)
      const ms = x.kind === 'span' && x.marks.length === x.places.length - 1 && x.marks.every((m, j) => m.place === x.places[j + 1] && m.t > x.from && m.t < x.to) ? x.marks : undefined;
      if (!ms) { parts.push({ from: x.from, to: x.to, tag: tagOf(x.places[0]), k: x.k, place: x.places[0] }); continue; }
      const b = [x.from, ...ms.map((m) => m.t), x.to];
      x.places.forEach((g, j) => parts.push({ from: b[j], to: b[j + 1], tag: tagOf(g), k: x.k, place: g, joinL: j > 0, joinR: j < x.places.length - 1, ...(j > 0 ? { mark: b[j] } : {}) }));
    }
    // two parts under one place: told apart by a letter, side by side in its cell (as two shots of one take)
    const count = new Map<string, number>();
    for (const x of parts) count.set(x.tag, (count.get(x.tag) ?? 0) + 1);
    const seen = new Map<string, number>();
    for (const x of parts) {
      if ((count.get(x.tag) ?? 0) < 2) continue;
      const j = seen.get(x.tag) ?? 0;
      seen.set(x.tag, j + 1);
      if (/[a-z]$/.test(plainTag(x.tag))) return t;
      x.tag = `${x.tag}${String.fromCharCode(97 + j)}`;
    }
    const ids = parts.map((x) => parseShotId(plainTag(x.tag))?.n);
    if (ids.some((n) => n === undefined) || new Set(parts.map((x) => x.tag)).size !== parts.length) return t;
    const name = t.name;
    const from = `from ${t.scene} ${name}`;
    const awayList: Away[] = [];
    parts.forEach((x, k) => {
      const i = k + 1;
      const pv = p.pieces.find((y) => y.k === x.k)!;
      const other = !!sceneTag(x.tag);
      const lines: string[] = [];
      if (x.unsure) lines.push(`Not sure (the place engine): ${pv.unsure![0]} or ${pv.unsure![1]}. It stays where the take's own order puts it.`);
      else lines.push(`The place engine: ${pv.why}`);
      if (x.joinL) lines.push(`One continuous shot with the part before: a moment mark at ${secs(x.mark!)}, where it passes into ${plainQ(x.place!)}; not a picture cut.`);
      if (x.joinR) lines.push('It goes on into the next part with no picture cut.');
      for (const f of pv.flags) if (!/moment marks at/.test(f)) lines.push(f);
      notes.set(key(t.src, i), { ...(other ? { label: from } : x.unsure ? { label: `${plainTag(x.tag)}?` } : {}), note: lines.join('\n'), kind: other ? 'from' : x.unsure ? 'unsure' : 'engine' });
      if (x.joinL || x.joinR) joins.set(key(t.src, i), x.joinL && x.joinR ? 'lr' : x.joinL ? 'l' : 'r');
      if (other) awayList.push({ scene: sceneTag(x.tag)!.scene, words: `in ${sceneTag(x.tag)!.scene} shot ${sceneTag(x.tag)!.id}`, key: key(t.src, i) });
    });
    if (awayList.length) away.set(t.src, awayList);
    const cuts = parts.slice(1).map((x) => x.from);
    const marks = parts.filter((x) => x.joinL).map((x) => x.from);
    const unplaced = parts.flatMap((x, k) => (x.unsure ? [k + 1] : []));
    const { ids: _i, tags: _t, unplaced: _u, ...rest } = t;
    void _i; void _t; void _u;
    return { ...rest, cuts, ids: ids as number[], tags: parts.map((x) => x.tag), ...(marks.length ? { marks } : {}), ...(unplaced.length ? { unplaced } : {}), placed: 'engine' as const };
  });
  return { takes: out, notes, joins, away };
}
