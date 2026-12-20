// The placing engine, version 4: one engine from the two before it, each part where it files best:
//   - the scene and shot of a spoken piece: version 3's way (placeEngineV3.ts): the take's words laid against each
//     scene's reference take, else the script's lines; version 2 (placeEngineV2.ts) for a piece with no words, or one
//     only the script knows, bounded by the dialogue either side;
//   - the changes of shot: version 3's pause-based timing; then each change is matched to the take's own picture cuts
//     as a whole: a picture cut in the same pause is that change (as in v3); a picture cut in a pause a few words away,
//     which no other change takes, is that change too: the take split the line at another word than the reference did,
//     and the cut, not the reference, says where the take's camera changed. A picture cut inside a word is trusted only
//     close by (1 s, 3 words). Otherwise the change is a moment mark (a change of moment inside one continuous piece,
//     never a cut);
//   - silent pieces: never filed back in play order; a silent piece after the last line behind a picture cut where the
//     reference does not change shot is marked unsure (it may be the next scene's silent first shot, or the same shot
//     going on: the words cannot tell).
// It files by the take's words and picture only; nothing is paid for.
// The standing rules hold: a picture cut is never moved or made; a hand record wins (placeRun.ts never places such a
// take); the packing list (`holds`, docs/take-holds.md) is the first evidence, every disagreement with it a flag.
// Pure: no file, no clock, no network.
import type { Placement } from './placeEngine';
import { holdLine, holdWords } from './takeHolds';
import { alignWords, cleanLines, placeOfQ, placeTakeV2, plainOfV2, q, sceneOfQ, type Mark, type PlacedV2, type PlaceResultV2, type Word } from './placeEngineV2';
import { alignStreams, attach, chain, chooseReference, DEFAULTS_V3, divisionChecks, listChecks, listUnits, segAt, takeName, wordChecks, wordToks, type Anchor, type CutCheck, type Division, type FilmInV3, type NewTakeV3, type PlaceOptionsV3, type Reference, type Seg } from './placeEngineV3';

export interface PlaceOptionsV4 extends PlaceOptionsV3 {
  /** A change of shot this many words or fewer from a picture cut in a pause, which no other change takes, is that cut. */
  matchWords: number;
  /** … and at most this far from it (s). */
  matchSeconds: number;
  /** What a change left as a moment mark costs in the matching, against the seconds each match is away (s). */
  markCost: number;
  /** Silent pieces kept in play order (never filed before the piece before them). */
  order: boolean;
  /** A silent piece after the last line (or before the first) behind a picture cut no change takes: unsure. */
  doubt: boolean;
  /** One or two words at the start of a longer piece that end the line of the piece before count as no words. */
  spill: boolean;
}
export const DEFAULTS_V4: PlaceOptionsV4 = { ...DEFAULTS_V3, matchWords: 5, matchSeconds: 2.5, markCost: 2, order: true, doubt: true, spill: true };

/** What filed each piece: its words against a reference ('words'), the script's lines only ('script'), the reference's
 *  timing with no words in it, between two lines ('silent') or before the first line or after the last ('edge'), the
 *  take's packing list ('list'), or version 2's laying ('v2'). */
export type Basis = 'words' | 'script' | 'silent' | 'edge' | 'list' | 'v2';
export interface PlaceResultV4 {
  scene: string;
  window: string[];
  how: 'v4' | 'v2: no word times' | 'v2: no dialogue' | 'v2: no reference';
  pieces: PlacedV2[];
  basis: Basis[];
  refs: Reference[];
  refsAll: Reference[];
  divisions: Division[];
  checks: CutCheck[];
  anchors: number;
  v2: PlaceResultV2;
}

const r3 = (x: number) => Math.round(x * 1000) / 1000;
const mid = (w: Word) => (w.s + w.e) / 2;
const plainQ = (g: string) => `${sceneOfQ(g)} shot ${placeOfQ(g)}`;
const short = (s: string, n = 6) => { const w = s.split(/\s+/); return w.length > n ? `${w.slice(0, n).join(' ')}…` : s; };

/** The changes of shot matched to the take's picture cuts as a whole (an assignment in play order: each cut takes one
 *  change at most, the changes stay in order), at the least total distance in seconds, a change left as a moment mark
 *  costing `markCost`. A change may take:
 *    - a picture cut in the same pause (or within `snap`): version 3's rule (the cut is in the right place);
 *    - a picture cut within `near` s and `nearWords` words (inside a word or not): version 3's rule, flagged;
 *    - (new) a picture cut in another pause (not inside a word), up to `matchWords` words and `matchSeconds` away, when the take split
 *      the line at another word than the reference: no word between is one the reference gives another shot,
 *      the shot changed into keeps a word of its line (it does not begin after all of it), and the shot left keeps a word
 *      or a whole piece of its own. Flagged.
 *    - a change the script places (no reference has the words either side): any picture cut in a pause between its two
 *      lines, at a quarter of the distance (the script says only that the change is between them).
 *  A cut is never moved, only taken; v3's greedy matching (the nearest cut in the pause) is the special case where no
 *  change competes for a cut. */
export function matchCuts(divs: Division[], cuts: number[], pieces: { from: number; to: number }[], words: Word[], seconds: number, anchorAt: Map<number, string>, o: PlaceOptionsV4, bounds = new Map<Division, { lo: number; hi: number }>()): void {
  if (!divs.length || !cuts.length) return;
  const pauseOf = (t: number) => ({ lo: words.filter((w) => w.e <= t + 0.005).pop()?.e ?? 0, hi: words.find((w) => w.s >= t - 0.005)?.s ?? seconds });
  const inWord = (c: number) => words.some((w) => c > w.s + 0.03 && c < w.e - 0.03);
  const own = (g: string) => [...anchorAt].filter(([, x]) => x === g).map(([wi]) => wi);
  type Opt = { k: number; t: number; cost: number; moved?: string; leftAll?: boolean };
  const opts: Opt[][] = divs.map((d) => {
    const p = pauseOf(d.t);
    const out: Opt[] = [{ k: -1, t: d.t, cost: o.markCost }];
    const b = bounds.get(d);
    cuts.forEach((c, k) => {
      const dt = Math.abs(c - d.t);
      if ((c >= p.lo - 0.08 && c <= p.hi + 0.08) || dt <= o.snap) { out.push({ k, t: c, cost: dt }); return; }
      const wordsIn = (x: number, y: number) => words.map((w, wi) => ({ w, wi })).filter((z) => mid(z.w) > Math.min(x, y) && mid(z.w) < Math.max(x, y));
      // a change the script places between two lines: any picture cut in a pause between them, at a quarter of the
      // distance; beyond them, measured from the nearer line
      if (b && c > b.lo - 0.08 && c < b.hi + 0.08) { if (!inWord(c)) out.push({ k, t: c, cost: dt / 4, moved: wordsIn(c, d.t).map((x) => x.w.w).join(' ') }); return; }
      const from = b ? (c > b.hi ? b.hi : b.lo) : d.t;
      const extra = b ? Math.abs(from - d.t) / 4 : 0;
      const dd = Math.abs(c - from);
      const between = wordsIn(c, from);
      const moved = wordsIn(c, d.t).map((x) => x.w.w).join(' ');
      // version 3's near rule, as it was (a cut inside a word, or in a pause, close by)
      if (dd <= o.near && between.length <= o.nearWords) { out.push({ k, t: c, cost: dd + extra, moved }); return; }
      if (inWord(c) || dd > o.matchSeconds || between.length > o.matchWords) return;
      if (between.some((x) => { const g = anchorAt.get(x.wi); return g !== undefined && g !== d.place && g !== d.from; })) return;
      const inside = new Set(between.map((x) => x.wi));
      if (c > d.t) { const mine = own(d.place); if (mine.length && mine.every((wi) => inside.has(wi))) return; out.push({ k, t: c, cost: dd + extra, moved }); return; }
      const mine = own(d.from);
      out.push({ k, t: c, cost: dd + extra, moved, leftAll: !mine.length || mine.every((wi) => inside.has(wi)) });
    });
    return out;
  });
  // the shot left keeps a word, else a whole piece from where it began (the change before) to the cut
  const keeps = (x: Opt, start: number) => !x.leftAll || pieces.some((p) => p.from >= start - 0.01 && p.to <= x.t + 0.01);
  const best: number[][] = opts.map((os) => os.map(() => Infinity));
  const from: number[][] = opts.map((os) => os.map(() => -1));
  opts[0].forEach((x, a) => { if (keeps(x, 0)) best[0][a] = x.cost; });
  for (let i = 1; i < divs.length; i++) opts[i].forEach((x, a) => {
    opts[i - 1].forEach((y, b) => {
      if (best[i - 1][b] === Infinity || y.t >= x.t - 0.02 || (x.k >= 0 && y.k >= 0 && y.k >= x.k) || !keeps(x, y.t)) return;
      const v = best[i - 1][b] + x.cost;
      if (v < best[i][a] - 1e-9) { best[i][a] = v; from[i][a] = b; }
    });
  });
  const L = divs.length - 1;
  let a = best[L].indexOf(Math.min(...best[L]));
  if (best[L][a] === Infinity) return;
  for (let i = L; i >= 0; i--) {
    const x = opts[i][a];
    if (x.k >= 0) { if (x.moved !== undefined) divs[i].moved = { t: r3(divs[i].t), words: x.moved }; divs[i].cut = cuts[x.k]; divs[i].t = cuts[x.k]; }
    a = from[i][a];
  }
}

/** Where each piece of the new take goes (see the head of this file). */
export function placeTakeV4(film: FilmInV3, take: NewTakeV3, opt: Partial<PlaceOptionsV4> = {}): PlaceResultV4 {
  const o: PlaceOptionsV4 = { ...DEFAULTS_V4, ...opt };
  const v2 = placeTakeV2(film, take, o.v2);
  const scenes = film.scenes.map((s) => ({ ...s, places: cleanLines(s.places) }));
  const G = scenes.flatMap((s) => s.places.map((p) => q(s.id, p.id)));
  const gi = new Map(G.map((g, i) => [g, i]));
  const others = film.takes.filter((t) => t.id !== take.id);
  const refsAll = scenes.map((s) => chooseReference(s, others)).filter((r): r is Reference => !!r);
  const words = [...(take.words ?? [])].sort((a, b) => a.s - b.s);
  const cuts = take.pieces.slice(1).map((p) => p.from);
  const copy = (p: PlacedV2): PlacedV2 => ({ ...p, marks: [...p.marks], flags: [...p.flags] });
  const base = { scene: take.scene, refsAll };
  const onList = (ps: string[]) => !take.holds?.length || ps.every((g) => take.holds!.some((h) => h.shots.some((x) => q(h.scene, x) === g)));
  const fallback = (how: PlaceResultV4['how']): PlaceResultV4 => {
    let pieces = v2.pieces.map(copy);
    let basis: Basis[] = pieces.map(() => 'v2');
    const checks = wordChecks(cuts, words);
    // with a list and nothing heard: its stretches in order, when they are as many as the pieces
    const units = listUnits(take.holds ?? []);
    if (units.length && units.length === pieces.length) {
      pieces = pieces.map((p, i) => ({ ...p, ...units[i].at, unsure: undefined, other: units[i].at.places.some((g) => sceneOfQ(g) !== take.scene) || (!!units[i].at.after && sceneOfQ(units[i].at.after!) !== take.scene), confidence: 0.6, why: `${plainOfV2(units[i].at)}: by the take's list (${units[i].words}), nothing heard to check it`, marks: [] }));
      basis = pieces.map(() => 'list');
    } else if (units.length) pieces.forEach((p) => { if (!p.unsure && p.places.length && !onList(p.places)) p.flags.push(`filed by version 2 under ${p.places.map(plainQ).join(', ')}, which the take's list does not name`); });
    attach(pieces, take, checks);
    return { ...base, window: v2.window, how, pieces, basis, refs: [], divisions: [], checks, anchors: 0, v2 };
  };
  if (!take.words) return fallback('v2: no word times');
  if (!words.length) return fallback('v2: no dialogue');

  // 1. the words against the references' words (every scene's, in play order), else the list's lines, else the script
  const F: { t: string; ref: number; rw: number; g: string }[] = [];
  refsAll.forEach((R, ri) => R.words.forEach((w, wi) => { const g = segAt(R.segs, mid(w))?.place; if (!g || !gi.has(g) || R.segs.some((x) => x.from > w.s + 0.03 && x.from < w.e - 0.03)) return; for (const t of wordToks(w.w)) F.push({ t, ref: ri, rw: wi, g }); }));
  const T: { t: string; i: number }[] = [];
  words.forEach((w, i) => { for (const t of wordToks(w.w)) T.push({ t, i }); });
  const map = alignStreams(T.map((x) => x.t), F.map((x) => x.t));
  const byRef = new Map<number, { ref: number; rw: number; g: string }>();
  T.forEach((x, k) => { if (map[k] >= 0 && !byRef.has(x.i)) byRef.set(x.i, F[map[k]]); });
  const script = alignWords(scenes, [{ k: 1, from: 0, to: take.seconds, said: words }]);
  const holds = take.holds ?? [];
  const L: { t: string; g?: string; nw?: number }[] = [];
  holds.forEach((h, k) => h.lines.forEach((l, j) => {
    const g = h.shots.length ? q(h.scene, h.shots[Math.min(h.shots.length - 1, Math.floor((j * h.shots.length) / Math.max(1, h.lines.length)))]) : undefined;
    for (const t of wordToks(holdLine(l))) L.push(g && gi.has(g) ? { t, g } : { t, nw: k });
  }));
  const byList = new Map<number, { g?: string; nw?: number }>();
  if (L.length) { const lm = alignStreams(T.map((x) => x.t), L.map((x) => x.t)); T.forEach((x, k) => { if (lm[k] >= 0 && !byList.has(x.i)) byList.set(x.i, L[lm[k]]); }); }
  const newWords = new Map<number, number>();
  const cand: (Anchor & { w: number })[] = [];
  words.forEach((_, i) => {
    const r = byRef.get(i), l = byList.get(i);
    if (l?.nw !== undefined && !r) { newWords.set(i, l.nw); return; }
    if (r) cand.push({ i, g: r.g, gi: gi.get(r.g)!, src: 'reference', ref: r.ref, rw: r.rw, w: 1 });
    else if (l?.g) cand.push({ i, g: l.g, gi: gi.get(l.g)!, src: 'list', w: 0.8 });
    else { const g = script[i]?.g; if (g && gi.has(g)) cand.push({ i, g, gi: gi.get(g)!, src: 'script', w: o.scriptWeight }); }
  });
  let anchors = chain(cand);
  const per = new Map<string, number>();
  for (const a of anchors) per.set(sceneOfQ(a.g), (per.get(sceneOfQ(a.g)) ?? 0) + 1);
  const listed = new Set(holds.map((h) => h.scene));
  anchors = anchors.filter((a) => sceneOfQ(a.g) === take.scene || listed.has(sceneOfQ(a.g)) || (per.get(sceneOfQ(a.g)) ?? 0) >= o.otherMin);
  if (anchors.length < o.minAnchors) return fallback('v2: no dialogue');
  if (!anchors.some((a) => a.src === 'reference') && !holds.length) return fallback('v2: no reference');

  // 2. the changes of shot (version 3's timing)
  const secOf = (g: string) => scenes.find((s) => s.id === sceneOfQ(g))?.places.find((p) => p.id === placeOfQ(g))?.seconds ?? 2;
  const divs: Division[] = [];
  const bounds = new Map<Division, { lo: number; hi: number }>();
  const quote = (w?: Word) => (w ? `"${w.w}"` : '');
  const byScript = (A: Anchor, B: Anchor) => {
    const lo = words[A.i].e, hi = words[B.i].s;
    let pLo = lo, pHi = hi;
    const inner = words.filter((w) => w.s >= lo - 0.001 && w.e <= hi + 0.001);
    const edges = [lo, ...inner.flatMap((w) => [w.s, w.e]), hi];
    let wide = -1;
    for (let k = 0; k + 1 < edges.length; k += 2) if (edges[k + 1] - edges[k] > wide) { wide = edges[k + 1] - edges[k]; pLo = edges[k]; pHi = edges[k + 1]; }
    const sa = sceneOfQ(A.g), sb = sceneOfQ(B.g);
    const between = G.slice(A.gi + 1, B.gi + 1).filter((g) => sceneOfQ(g) === sa || sceneOfQ(g) === sb);
    const silent = between.slice(0, -1);
    const total = silent.reduce((s, g) => s + secOf(g), 0) || 1;
    const edgeIn = Math.min(0.15, (pHi - pLo) / 4);
    let cum = 0, from = A.g;
    between.forEach((g, k) => {
      const t = !silent.length ? (pLo + pHi) / 2 : k === 0 ? pLo + edgeIn : k === between.length - 1 ? pHi - edgeIn : pLo + edgeIn + ((pHi - pLo - 2 * edgeIn) * cum) / total;
      const d: Division = { t, place: g, from, by: 'script', why: `between ${quote(words[A.i])} and ${quote(words[B.i])}, by the script's lines` };
      // the script knows only that the change is between the two lines: any picture cut between them may be it
      if (between.length === 1) bounds.set(d, { lo, hi });
      divs.push(d);
      if (k < silent.length) cum += secOf(silent[k]);
      from = g;
    });
  };
  for (let a = 0; a + 1 < anchors.length; a++) {
    const A = anchors[a], B = anchors[a + 1];
    if (A.gi === B.gi) continue;
    const lo = words[A.i].e, hi = words[B.i].s;
    if (A.src === 'reference' && B.src === 'reference' && A.ref === B.ref) {
      const R = refsAll[A.ref!];
      const ra = R.words[A.rw!], rb = R.words[B.rw!];
      const bs: { c: number; place: string; from: string }[] = [];
      for (let k = 1; k < R.segs.length; k++) { const c = R.segs[k].from; if (c > mid(ra) && c < mid(rb) && R.segs[k].place && R.segs[k].place !== R.segs[k - 1].place) bs.push({ c, place: R.segs[k].place, from: R.segs[k - 1].place }); }
      if (bs.length && bs[bs.length - 1].place === B.g && bs.every((x) => gi.has(x.place))) {
        const rlo = ra.e, rhi = rb.s;
        let from = A.g;
        for (const x of bs) {
          const f = rhi > rlo ? Math.max(0, Math.min(1, (x.c - rlo) / (rhi - rlo))) : 0.5;
          divs.push({ t: lo + (hi - lo) * f, place: x.place, from, by: 'reference', why: `${takeName(R.take)} changes to ${plainQ(x.place)} at ${x.c.toFixed(2)} s, between ${quote(ra)} (${ra.e.toFixed(2)} s) and ${quote(rb)} (${rb.s.toFixed(2)} s); here they end ${lo.toFixed(2)} s and start ${hi.toFixed(2)} s` });
          from = x.place;
        }
        continue;
      }
    }
    byScript(A, B);
  }
  const first = anchors[0], last = anchors[anchors.length - 1];
  const refOfA = (a: Anchor) => (a.src === 'reference' ? refsAll[a.ref!] : undefined);
  const headTimed = !!refOfA(first) && !take.pickup && words[first.i].s <= refOfA(first)!.words[first.rw!].s + 1.5;
  const tailTimed = !!refOfA(last) && !take.pickup && take.seconds - words[last.i].e <= (refOfA(last)!.segs[refOfA(last)!.segs.length - 1]?.to ?? 0) - refOfA(last)!.words[last.rw!].e + 1.5;
  if (first.src === 'reference' && !take.pickup) {
    const R = refsAll[first.ref!], rw = R.words[first.rw!], before = R.words[first.rw! - 1];
    const lo = before && sceneOfQ(segAt(R.segs, mid(before))?.place ?? '') === sceneOfQ(first.g) ? before.e : -1;
    const head: Division[] = [];
    for (let k = R.segs.length - 1; k >= 1; k--) {
      const c = R.segs[k].from;
      if (c >= mid(rw) || c <= lo) continue;
      const p = R.segs[k - 1].place;
      if (!p || !gi.has(p) || sceneOfQ(p) !== sceneOfQ(first.g)) break;
      const t = words[first.i].s - (rw.s - c);
      if (t < 0.2) break;
      head.unshift({ t, place: R.segs[k].place, from: p, by: 'edge', why: `${(rw.s - c).toFixed(2)} s before ${quote(words[first.i])}, as ${takeName(R.take)} changes to ${plainQ(R.segs[k].place)} that long before it` });
    }
    if (head.length) divs.unshift(...head);
  }
  if (last.src === 'reference' && !take.pickup) {
    const R = refsAll[last.ref!], rw = R.words[last.rw!], after = R.words[last.rw! + 1];
    const hi = after && sceneOfQ(segAt(R.segs, mid(after))?.place ?? '') === sceneOfQ(last.g) ? after.s : Infinity;
    let from = last.g;
    for (let k = 1; k < R.segs.length; k++) {
      const c = R.segs[k].from;
      if (c <= mid(rw) || c >= hi) continue;
      const p = R.segs[k].place;
      if (!p || !gi.has(p) || sceneOfQ(p) !== sceneOfQ(last.g) || R.segs[k - 1].place !== from) break;
      const t = words[last.i].e + (c - rw.e);
      if (t > take.seconds - 0.2) break;
      divs.push({ t, place: p, from, by: 'edge', why: `${(c - rw.e).toFixed(2)} s after ${quote(words[last.i])}, as ${takeName(R.take)} changes to ${plainQ(p)} that long after it` });
      from = p;
    }
  }
  const inWord = (t: number) => words.find((w) => t > w.s + 0.005 && t < w.e - 0.005);
  for (const d of divs) { const w = inWord(d.t); if (w) d.t = d.t - w.s < w.e - d.t ? w.s - 0.02 : w.e + 0.02; }
  divs.sort((a, b) => (gi.get(a.place)! - gi.get(b.place)!) || a.t - b.t);
  for (let k = 1; k < divs.length; k++) if (divs[k].t < divs[k - 1].t + 0.04) divs[k].t = divs[k - 1].t + 0.04;

  // 3. the changes matched to the take's picture cuts as a whole (matchCuts)
  const anchorAt = new Map(anchors.map((a) => [a.i, a.g]));
  matchCuts(divs, cuts, take.pieces, words, take.seconds, anchorAt, o, bounds);
  divs.sort((a, b) => a.t - b.t);
  for (const d of divs) d.t = r3(d.t);
  const claimed = new Set(divs.filter((d) => d.cut !== undefined).map((d) => r3(d.cut!)));

  // 4. the stretches, and each piece under the shots of its stretch
  const segs: Seg[] = [];
  let cur = divs.length ? divs[0].from : first.g, at = 0;
  for (const d of divs) { if (d.t > at) segs.push({ place: cur, from: at, to: d.t }); cur = d.place; at = d.t; }
  segs.push({ place: cur, from: at, to: take.seconds });
  const anchorTimes = anchors.map((a) => ({ t: mid(words[a.i]), gi: a.gi, g: a.g, src: a.src }));
  const reached = new Set(segs.map((s) => sceneOfQ(s.place)));
  const window = scenes.map((s) => s.id).filter((s) => reached.has(s) || s === take.scene);
  const basis: Basis[] = [];
  const silentOf: boolean[] = [];
  const pieces: PlacedV2[] = take.pieces.map((piece, i) => {
    const len = piece.to - piece.from;
    const parts = segs.map((s) => ({ s, ov: Math.min(s.to, piece.to) - Math.max(s.from, piece.from) })).filter((x) => x.ov > 0);
    let keep = parts.filter((x) => x.ov >= Math.min(o.minPart, len / 2 - 0.001));
    if (!keep.length) keep = [parts.sort((a, b) => b.ov - a.ov)[0]];
    const places = [...new Set(keep.map((x) => x.s.place))];
    let inside = anchorTimes.filter((a) => a.t >= piece.from && a.t < piece.to);
    // a line running on over the cut: one or two words at the very start of a longer piece, under the shot the piece
    // before ends on, with nothing said after them, say where the line was, not where this piece is (its picture does)
    const prevEnd = anchorTimes.filter((a) => a.t < piece.from).pop();
    if (o.spill && i > 0 && inside.length && inside.length <= 2 && len >= 2 && prevEnd && inside.every((a) => a.g === prevEnd.g && a.t < piece.from + 0.8)) inside = [];
    const before = anchorTimes.filter((a) => a.t < piece.from).pop(), after = anchorTimes.find((a) => a.t >= piece.to);
    const edge = !before || !after;
    const v2p = v2.pieces[i];
    silentOf[i] = !inside.length;
    const timed = !inside.length && ((!!before && !!after && before.gi === after.gi) || (divs.filter((d) => d.t > (before?.t ?? -1) && d.t < (after?.t ?? Infinity)).every((d) => d.by !== 'script')
      && (!!before || headTimed) && (!!after || tailTimed)));
    if (!inside.length && (((edge ? o.edges : o.silent) === 'v2') || !timed) && v2p && !v2p.unsure && (v2p.kind === 'one' || v2p.kind === 'span')) {
      const ok = v2p.places.every((g) => gi.has(g) && (!before || gi.get(g)! >= before.gi) && (!after || gi.get(g)! <= after.gi)) && onList(v2p.places);
      if (ok) { basis[i] = 'v2'; return { ...copy(v2p), why: `${v2p.why}; no words in it, between the dialogue ${before ? `of ${plainQ(before.g)}` : 'start'} and ${after ? `of ${plainQ(after.g)}` : 'the end'}` }; }
    }
    if (inside.length && inside.every((a) => a.src === 'script') && v2p && !v2p.unsure && v2p.confidence >= 0.35 && (v2p.kind === 'one' || v2p.kind === 'span') && onList(v2p.places)) { basis[i] = 'v2'; return { ...copy(v2p), why: `${v2p.why}; no reference has its words` }; }
    const inWords = words.map((w, wi) => ({ w, wi })).filter((x) => mid(x.w) >= piece.from && mid(x.w) < piece.to);
    const nw = inWords.filter((x) => newWords.has(x.wi));
    if (nw.length >= 2 && nw.length * 2 >= inWords.length) {
      const h = holds[newWords.get(nw[0].wi)!];
      const prev = anchorTimes.filter((a) => a.t < piece.from).pop();
      const at3: Placement = { kind: 'beat', places: [], ...(prev ? { after: prev.g } : {}), ...(after ? { before: after.g } : {}) };
      basis[i] = 'list';
      return { k: piece.k, ...at3, other: h.scene !== take.scene, confidence: 0.8, why: `${plainOfV2(at3)}: says "${short(nw.map((x) => x.w.w).join(' '))}", the line of the take's list for ${holdWords(h)}`, marks: [], flags: [] };
    }
    const kind: Placement['kind'] = places.length > 1 ? 'span' : 'one';
    const marks: Mark[] = places.length > 1 ? divs.filter((d) => d.t > piece.from + 0.001 && d.t < piece.to - 0.001 && places.includes(d.place) && d.place !== places[0]).map((d) => ({ t: d.t, place: d.place })) : [];
    const other = places.some((g) => sceneOfQ(g) !== take.scene);
    const refW = inside.filter((a) => a.src === 'reference').length;
    basis[i] = inside.length ? (refW ? 'words' : 'script') : before && after ? 'silent' : 'edge';
    const said = words.filter((w) => mid(w) >= piece.from && mid(w) < piece.to).map((w) => w.w).join(' ');
    const refOf = (g: string) => refsAll.find((r) => r.scene === sceneOfQ(g));
    const reasons: string[] = [];
    if (inside.length) reasons.push(refW ? `says "${short(said)}", which ${takeName(refOf(places[0])?.take ?? '')} has under ${places.map(plainQ).join(' then ')}` : `says "${short(said)}", the script's line${places.length > 1 ? 's' : ''} of ${places.map(plainQ).join(' then ')}`);
    else reasons.push(`no words in it; ${before ? `after the dialogue of ${plainQ(before.g)}` : 'before the first line'}${after ? `, before that of ${plainQ(after.g)}` : ', after the last line'}, where the reference ${places.length > 1 ? 'changes shot' : `holds ${plainQ(places[0])}`}`);
    if (marks.length) reasons.push(`moment marks at ${marks.map((m) => `${m.t.toFixed(2)} s`).join(', ')} where the reference changes shot`);
    const moved = divs.filter((d) => d.moved && d.cut !== undefined && Math.abs(d.cut - piece.from) < 0.002);
    if (moved.length) reasons.push(`its picture cut at ${piece.from.toFixed(2)} s taken as the change to ${plainQ(moved[0].place)} (the reference changes ${moved[0].moved!.words ? `across "${short(moved[0].moved!.words, 5)}"` : 'a little away'})`);
    const confidence = inside.length ? (refW ? 0.9 : 0.75) : 0.6;
    const at2: Placement = { kind, places };
    const head = `${plainOfV2(at2)}${other ? ` (belongs to ${[...new Set(places.map(sceneOfQ))].filter((s) => s !== take.scene).join(', ')}, not ${take.scene})` : ''}`;
    const flags: string[] = [];
    if (marks.length) flags.push(`one continuous piece over ${places.length} shots of the plan: moment marks at ${marks.map((m) => `${m.t.toFixed(2)} s`).join(', ')}, not picture cuts`);
    if (len < 0.6) flags.push(`a piece of ${len.toFixed(2)} s: a soft or extra cut?`);
    return { k: piece.k, ...at2, other, confidence, why: `${head}: ${reasons.join('; ')}`, marks, flags };
  });

  // 5. silent pieces: in play order; unsure behind a picture cut no change takes at the take's ends
  const lo = (p: PlacedV2) => (p.places.length ? Math.min(...p.places.map((g) => gi.get(g) ?? -1)) : -1);
  const hi = (p: PlacedV2) => (p.places.length ? Math.max(...p.places.map((g) => gi.get(g) ?? -1)) : -1);
  const placed = (p?: PlacedV2) => !!p && !p.unsure && (p.kind === 'one' || p.kind === 'span');
  const lastT = mid(words[last.i]), firstT = mid(words[first.i]);
  pieces.forEach((p, i) => {
    if (!silentOf[i]) return;
    const piece = take.pieces[i];
    const v2p = v2.pieces[i];
    const prev = [...pieces.slice(0, i)].reverse().find(placed), next = pieces.slice(i + 1).find(placed);
    const within = (x: PlacedV2) => placed(x) && (!prev || lo(x) >= hi(prev)) && (!next || hi(x) <= lo(next)) && x.places.every((g) => gi.has(g)) && onList(x.places);
    if (o.order && placed(p) && prev && lo(p) < hi(prev)) {
      // never back in play order: version 2's answer when it is in order, else the shot before goes on
      const g = G[hi(prev)];
      pieces[i] = v2p && within(v2p) ? { ...copy(v2p), why: `${v2p.why}; no words in it, kept in play order` }
        : { ...p, kind: 'one', places: [g], other: sceneOfQ(g) !== take.scene, confidence: 0.4, marks: [], why: `${plainQ(g)}: no words in it, after a piece of ${plainQ(g)}: the same shot going on (kept in play order)` };
      basis[i] = 'v2';
      return;
    }
    if (o.doubt && placed(p)) {
      const startCut = i > 0 && !claimed.has(r3(piece.from)), endCut = i < take.pieces.length - 1 && !claimed.has(r3(piece.to));
      if ((piece.from >= lastT && startCut) || (piece.to <= firstT && endCut)) {
        pieces[i] = { ...p, confidence: Math.min(p.confidence, 0.3), flags: [...p.flags, `no words in it, ${piece.from >= lastT ? 'after the last line' : 'before the first line'}, behind a picture cut where the reference does not change shot: the same shot going on, or the next one?`] };
      }
    }
  });

  const checks = [...wordChecks(cuts, words), ...divisionChecks(divs, cuts, take.divisions ?? [], words), ...listChecks(holds, anchors, words, segs, cuts, newWords)].sort((a, b) => a.t - b.t);
  attach(pieces, take, checks);
  const usedRefs = refsAll.filter((r) => anchors.some((a) => a.src === 'reference' && refsAll[a.ref!] === r));
  return { ...base, window, how: 'v4', pieces, basis, refs: usedRefs, divisions: divs, checks, anchors: anchors.length, v2 };
}
