// The placing engine, version 3's parts, which version 4 (placeEngineV4.ts) is built on. Per scene, one take is the
// reference: the take whose picture cuts best show the plan's shots one by one, in order (usually the take made from the
// previz). Its pieces are the columns. Every other take is laid against it by the sound:
//   1. the take's words (word times) are aligned with the reference takes' words (every scene's reference, in play
//      order), and, where no reference has them, with the script lines (version 2's alignment), so each spoken word
//      knows the shot the reference has it under;
//   2. a change of shot goes where the reference changes shot: in the pause between the same two words, at the same
//      place in that pause (proportionally); a silent shot between two lines shares the take's pause the way it shares
//      the reference's; before the first line and after the last, at the reference's distance from that line;
//   3. where a picture cut of the take lies in the same pause, the change of shot is that cut; otherwise it is a moment
//      mark inside one continuous piece (never a cut);
//   4. the checks: a picture cut inside a word, a picture cut on the other side of a line from where the reference
//      changes shot, and a hand division (cuts.json) not where the reference puts it, are reported as flags; a picture
//      cut is never moved.
// A packing list (the sent record's `holds`, takeHolds.ts) is the starting fact when the take has one: its scenes are in
// play however few of their words are heard, its lines label the words no reference has, a stretch it lists that is not
// heard, a line heard that it does not list, a different order, or a picture cut inside a stretch it calls one unbroken
// shot, is flagged naming both. Pure: no file, no clock, no network.
import type { Placement } from './placeEngine';
import { holdLine, holdWords, type Hold } from './takeHolds';
import { alignWords, placeOfQ, q, same, sceneOfQ, type FilmIn, type FilmScene, type Mark, type NewTakeV2, type PlacedV2, type PlaceOptionsV2, type Word } from './placeEngineV2';

// ------------------------------------------------------------------------------------------------ types

/** A piece of a take already filed, with its moment marks where it is a run. Places qualified ("S1:4"). */
export interface FiledPieceV3 { k: number; from: number; to: number; at: Placement; marks?: Mark[] }
/** A take already filed: a candidate reference for its scene. */
export interface TakeIn { id: string; scene: string; made?: number; fromPreviz?: boolean; pickup?: boolean; seconds: number; words?: Word[]; pieces: FiledPieceV3[] }
export interface FilmInV3 extends FilmIn { takes: TakeIn[] }
export interface NewTakeV3 extends NewTakeV2 {
  seconds: number;
  /** All the take's word times (stt.json); undefined when the take has none. */
  words?: Word[];
  /** Divisions drawn by hand (Alma's cuts.json) that are not picture cuts, to be checked. */
  divisions?: number[];
  /** The take's packing list (its sent record's `holds`, takeHolds.ts readHolds), when Alma wrote one. */
  holds?: Hold[];
}
/** A stretch of a take under one planned shot. */
export interface Seg { place: string; from: number; to: number }
export interface Reference {
  scene: string; take: string; score: number;
  /** Why this take (plain words). */
  why: string;
  segs: Seg[]; words: Word[];
  /** The other candidates and their scores. */
  also: { take: string; score: number; why: string }[];
}
/** A change of shot in the new take: at `t` the stretch under `place` begins. */
export interface Division { t: number; place: string; from: string; by: 'reference' | 'script' | 'edge'; cut?: number; why: string; /** Where the reference's timing put it, when a nearby picture cut was taken instead across a few words. */ moved?: { t: number; words: string } }
export interface CutCheck { t: number; kind: 'picture cut' | 'division' | 'list'; ok: boolean; says: string }
export interface PlaceOptionsV3 {
  /** Fewer anchored words than this: version 2 decides. */
  minAnchors: number;
  /** Pieces with no anchored word between two anchors: by the reference's timing, or version 2 bounded by the anchors. */
  silent: 'reference' | 'v2';
  /** Pieces before the first line or after the last: by the reference's distance from the line, or version 2 bounded. */
  edges: 'reference' | 'v2';
  /** A stretch shorter than this inside a piece does not count as a shot of it (s). */
  minPart: number;
  /** A picture cut this close to a change of shot (no word between) is taken as that change (s). */
  snap: number;
  /** A script-only anchor weighs this much against a reference-matched one. */
  scriptWeight: number;
  /** A picture cut this close to a change of shot with at most `nearWords` words between is taken as it, with a flag (s). */
  near: number;
  nearWords: number;
  /** A scene other than the take's own needs this many anchored words to count. */
  otherMin: number;
  v2: Partial<PlaceOptionsV2>;
}
export const DEFAULTS_V3: PlaceOptionsV3 = { minAnchors: 3, silent: 'v2', edges: 'reference', minPart: 0.25, snap: 0.3, scriptWeight: 0.6, near: 1.0, nearWords: 3, otherMin: 5, v2: {} };

const r3 = (x: number) => Math.round(x * 1000) / 1000;
const mid = (w: Word) => (w.s + w.e) / 2;
const plainQ = (g: string) => `${sceneOfQ(g)} shot ${placeOfQ(g)}`;
const short = (s: string, n = 6) => { const w = s.split(/\s+/); return w.length > n ? `${w.slice(0, n).join(' ')}…` : s; };
/** A spoken word as tokens for the take-against-reference alignment: every word counts ("I", "you"), both sides being
 *  transcripts of the same lines. */
export const wordToks = (w: string) => w.toLowerCase().replace(/[’']/g, '').split(/[^a-z0-9]+/).filter(Boolean);
export const takeName = (id: string) => { const m = /generations\/([^/]+)\/takes\/(take\d+)/.exec(id); return m ? `${m[1]} ${m[2].replace('take', 'take ')}` : id; };

// ------------------------------------------------------------------------------------------------ the reference

/** A filed take as stretches under one shot each: its pieces, a run split at its moment marks (else by equal parts),
 *  a new beat or a piece under no shot as a stretch under none (''), neighbours under the same shot merged. */
export function segsOf(t: TakeIn): Seg[] {
  const out: Seg[] = [];
  for (const p of [...t.pieces].sort((a, b) => a.from - b.from)) {
    if (p.at.kind === 'one') out.push({ place: p.at.places[0], from: p.from, to: p.to });
    else if (p.at.kind === 'span') {
      const ps = p.at.places;
      let from = p.from;
      ps.forEach((g, b) => {
        const next = ps[b + 1];
        const to = next === undefined ? p.to : p.marks?.find((m) => m.place === next)?.t ?? p.from + ((p.to - p.from) * (b + 1)) / ps.length;
        out.push({ place: g, from, to });
        from = to;
      });
    } else out.push({ place: '', from: p.from, to: p.to });
  }
  const merged: Seg[] = [];
  for (const s of out) { const l = merged[merged.length - 1]; if (l && l.place === s.place && Math.abs(l.to - s.from) < 0.02) l.to = s.to; else merged.push({ ...s }); }
  return merged;
}
export const segAt = (segs: Seg[], t: number) => segs.find((s) => t >= s.from && t < s.to) ?? (t >= (segs[segs.length - 1]?.to ?? 0) ? segs[segs.length - 1] : undefined);

/** How well a filed take of the scene can stand as its reference, 0 to 1, and why: the share of the plan's shots it shows
 *  (35%), the share of its changes of shot that are picture cuts (35%), the share of its words that sit under the shot
 *  whose line they are (20%), made from the previz (10%); out of order, a third off. Undefined when it cannot serve:
 *  a pick-up, under 60% of the plan's shots, or under 75% of its changes on picture cuts (a take whose
 *  shots run on into each other is no reference: a reference shows the different moments from different angles). */
export function referenceScore(scene: FilmScene, t: TakeIn): { score: number; why: string } | undefined {
  if (t.pickup || t.scene !== scene.id || !t.pieces.length) return undefined;
  const ids = scene.places.map((p) => q(scene.id, p.id));
  const segs = segsOf(t).filter((s) => s.place);
  const own = segs.filter((s) => sceneOfQ(s.place) === scene.id);
  const idx = own.map((s) => ids.indexOf(s.place)).filter((x) => x >= 0);
  const shown = new Set(idx).size;
  const cover = ids.length ? shown / ids.length : 0;
  const inOrder = idx.every((x, i) => i === 0 || x >= idx[i - 1]);
  const bounds = new Set(t.pieces.map((p) => r3(p.from)));
  let changes = 0, atCut = 0;
  for (let i = 1; i < segs.length; i++) if (segs[i].place !== segs[i - 1].place) { changes++; if ([...bounds].some((b) => Math.abs(b - segs[i].from) < 0.03)) atCut++; }
  const cutShare = ids.length <= 1 ? 1 : changes ? atCut / changes : 0;
  if (cover < 0.6 || cutShare < 0.75) return undefined;
  const spoken = scene.places.some((p) => (p.lines ?? []).length);
  let wordsOk = 1, wordsSaid = '';
  if (spoken) {
    const ws = t.words ?? [];
    const al = ws.length ? alignWords([scene], [{ k: 1, from: 0, to: t.seconds, said: ws }]) : [];
    const matched = al.filter((a) => a.g);
    const agree = matched.filter((a) => segAt(segs, mid(a.word))?.place === a.g).length;
    wordsOk = matched.length >= 3 ? agree / matched.length : 0;
    wordsSaid = matched.length >= 3 ? `; ${agree} of ${matched.length} of its words that are the script's sit under their line's shot` : '; it has no words to go by';
  }
  const score = Math.max(0, 0.35 * cover + 0.35 * cutShare + 0.2 * wordsOk + (t.fromPreviz ? 0.1 : 0) - (inOrder ? 0 : 0.33));
  const why = `${t.fromPreviz ? 'made from the previz; ' : ''}shows ${shown} of the plan's ${ids.length} shots${inOrder ? ' in order' : ', out of order'}, ${atCut} of its ${changes} changes of shot on picture cuts${wordsSaid}`;
  return { score: Math.round(score * 1000) / 1000, why };
}

/** The scene's reference among the filed takes: the best score; on a tie (within 0.02) the earlier take. */
export function chooseReference(scene: FilmScene, takes: TakeIn[]): Reference | undefined {
  const c = takes.filter((t) => t.scene === scene.id).map((t) => ({ t, s: referenceScore(scene, t) })).filter((x) => x.s) as { t: TakeIn; s: { score: number; why: string } }[];
  if (!c.length) return undefined;
  c.sort((a, b) => (Math.abs(b.s.score - a.s.score) > 0.02 ? b.s.score - a.s.score : (a.t.made ?? 0) - (b.t.made ?? 0)));
  const best = c[0];
  return { scene: scene.id, take: best.t.id, score: best.s.score, why: best.s.why, segs: segsOf(best.t), words: [...(best.t.words ?? [])].sort((a, b) => a.s - b.s), also: c.slice(1).map((x) => ({ take: x.t.id, score: x.s.score, why: x.s.why })) };
}

// ------------------------------------------------------------------------------------------------ the alignment

/** A local alignment of two token streams (as version 2's alignWords: match +1, a token of A left out -0.35, of B -0.25,
 *  a token against another -0.7), the best region, then the best regions before and after it, while a region holds
 *  three matched tokens or more. For each token of A, the index of the token of B it matches, or -1. */
export function alignStreams(A: string[], B: string[]): Int32Array {
  const out = new Int32Array(A.length).fill(-1);
  const m = B.length;
  if (!A.length || !m) return out;
  const solve = (i0: number, i1: number, depth: number) => {
    const n = i1 - i0;
    if (n < 3 || depth > 6) return;
    const H = new Float32Array((n + 1) * (m + 1));
    const D = new Uint8Array((n + 1) * (m + 1));
    let best = 0, bi = 0, bj = 0;
    for (let i = 1; i <= n; i++) for (let j = 1; j <= m; j++) {
      const k = i * (m + 1) + j;
      const d = H[(i - 1) * (m + 1) + j - 1] + (same(A[i0 + i - 1], B[j - 1]) ? 1 : -0.7);
      const u = H[(i - 1) * (m + 1) + j] - 0.35;
      const l = H[i * (m + 1) + j - 1] - 0.25;
      let v = 0, b = 0;
      if (d > v) { v = d; b = 1; }
      if (u > v) { v = u; b = 2; }
      if (l > v) { v = l; b = 3; }
      H[k] = v; D[k] = b;
      if (v > best) { best = v; bi = i; bj = j; }
    }
    if (best < 3) return;
    let i = bi, j = bj, lo = bi;
    while (i > 0 && j > 0 && D[i * (m + 1) + j]) {
      const b = D[i * (m + 1) + j];
      if (b === 1) { if (same(A[i0 + i - 1], B[j - 1])) out[i0 + i - 1] = j - 1; i--; j--; }
      else if (b === 2) i--;
      else j--;
      lo = i;
    }
    solve(i0, i0 + lo, depth + 1);
    solve(i0 + bi, i1, depth + 1);
  };
  solve(0, A.length, 0);
  return out;
}

export interface Anchor { i: number; g: string; gi: number; src: 'reference' | 'list' | 'script'; ref?: number; rw?: number }

/** The longest chain of anchors whose shots never go back in play order (by weight). */
export function chain(c: (Anchor & { w: number })[]): Anchor[] {
  const n = c.length;
  if (!n) return [];
  const best = c.map((x) => x.w), prev = new Array<number>(n).fill(-1);
  for (let i = 0; i < n; i++) for (let j = 0; j < i; j++) if (c[j].gi <= c[i].gi && best[j] + c[i].w > best[i]) { best[i] = best[j] + c[i].w; prev[i] = j; }
  let e = 0; for (let i = 1; i < n; i++) if (best[i] > best[e]) e = i;
  const out: Anchor[] = [];
  for (let i = e; i >= 0; i = prev[i]) out.unshift(c[i]);
  return out;
}

/** A picture cut inside a word. */
export function wordChecks(cuts: number[], words: Word[]): CutCheck[] {
  const out: CutCheck[] = [];
  for (const c of cuts) { const w = words.find((x) => c > x.s + 0.03 && c < x.e - 0.03); if (w) out.push({ t: c, kind: 'picture cut', ok: false, says: `the picture cut at ${c.toFixed(2)} s falls inside the word "${w.w}" (${w.s.toFixed(2)}–${w.e.toFixed(2)} s)` }); }
  return out;
}

/** Each change of shot against the picture cuts and the hand divisions near it. */
export function divisionChecks(divs: Division[], cuts: number[], hand: number[], words: Word[]): CutCheck[] {
  const out: CutCheck[] = [];
  const between = (a: number, b: number) => words.filter((w) => mid(w) > Math.min(a, b) && mid(w) < Math.max(a, b));
  const said = (ws: Word[]) => `"${short(ws.map((w) => w.w).join(' '), 5)}"`;
  for (const d of divs) {
    if (d.cut !== undefined && d.moved) { out.push({ t: d.cut, kind: 'picture cut', ok: false, says: `the picture cut at ${d.cut.toFixed(2)} s is on the other side of "${short(d.moved.words, 5)}" from where the reference changes to ${plainQ(d.place)} (${d.moved.t.toFixed(2)} s): filed by the cut` }); continue; }
    if (d.cut !== undefined) { out.push({ t: d.cut, kind: 'picture cut', ok: true, says: `the picture cut at ${d.cut.toFixed(2)} s is where the reference changes to ${plainQ(d.place)}` }); continue; }
    const near = cuts.filter((c) => Math.abs(c - d.t) <= 1.5 && !divs.some((x) => x.cut === c)).sort((a, b) => Math.abs(a - d.t) - Math.abs(b - d.t))[0];
    if (near !== undefined && between(near, d.t).length) out.push({ t: near, kind: 'picture cut', ok: false, says: `the picture cut at ${near.toFixed(2)} s is on the other side of ${said(between(near, d.t))} from where the reference changes to ${plainQ(d.place)} (${d.t.toFixed(2)} s): kept, with a moment mark there` });
  }
  for (const h of hand) {
    if (cuts.some((c) => Math.abs(c - h) < 0.03)) continue;
    const d = divs.filter((x) => Math.abs(x.t - h) <= 2.5).sort((a, b) => Math.abs(a.t - h) - Math.abs(b.t - h))[0];
    const w = words.find((x) => h > x.s + 0.03 && h < x.e - 0.03);
    if (w) out.push({ t: h, kind: 'division', ok: false, says: `the hand division at ${h.toFixed(2)} s falls inside the word "${w.w}"` });
    else if (!d) out.push({ t: h, kind: 'division', ok: false, says: `the hand division at ${h.toFixed(2)} s: the reference has no change of shot near it` });
    else if (between(h, d.t).length) out.push({ t: h, kind: 'division', ok: false, says: `the hand division at ${h.toFixed(2)} s is on the other side of ${said(between(h, d.t))} from where the reference changes to ${plainQ(d.place)} (${d.t.toFixed(2)} s)` });
    else out.push({ t: h, kind: 'division', ok: true, says: `the hand division at ${h.toFixed(2)} s is in the same pause as the reference's change to ${plainQ(d.place)} (${d.t.toFixed(2)} s)` });
  }
  return out.sort((a, b) => a.t - b.t);
}

/** Each failed check as a flag on the piece it falls in or begins. */
export function attach(pieces: PlacedV2[], take: NewTakeV3, checks: CutCheck[]) {
  for (const c of checks) {
    if (c.ok) continue;
    const i = take.pieces.findIndex((p) => c.t >= p.from - 0.001 && c.t < p.to);
    if (i >= 0 && pieces[i]) pieces[i].flags.push(c.says);
  }
}

/** The list's stretches as placements, in order: a stretch of separate shots one placement a shot, an unbroken stretch
 *  one run, a new moment a beat after the shot before it. */
export function listUnits(holds: Hold[]): { at: Placement; words: string }[] {
  const out: { at: Placement; words: string }[] = [];
  let prev: string | undefined;
  holds.forEach((h, k) => {
    const next = holds[k + 1];
    if (!h.shots.length) { out.push({ at: { kind: 'beat', places: [], ...(prev ? { after: prev } : {}), ...(next?.shots.length ? { before: q(next.scene, next.shots[0]) } : {}) }, words: holdWords(h) }); return; }
    const gs = h.shots.map((x) => q(h.scene, x));
    if (h.continuous && gs.length > 1) out.push({ at: { kind: 'span', places: gs }, words: holdWords(h) });
    else for (const g of gs) out.push({ at: { kind: 'one', places: [g] }, words: holdWords(h) });
    prev = gs[gs.length - 1];
  });
  return out;
}

/** The list against what is heard: a stretch it lists with lines none of which is heard; words heard of a shot it does
 *  not list; its stretches heard in another order; a picture cut inside a stretch it calls one unbroken shot. Each
 *  failure names both sides; the take is filed by what is heard. */
export function listChecks(holds: Hold[], anchors: Anchor[], words: Word[], segs: Seg[], cuts: number[], newWords: Map<number, number>): CutCheck[] {
  if (!holds.length) return [];
  const out: CutCheck[] = [];
  const holdOf = (g: string) => holds.findIndex((h) => h.shots.some((x) => q(h.scene, x) === g));
  // words heard of shots the list does not have
  const off = new Map<string, Word[]>();
  for (const a of anchors) if (holdOf(a.g) < 0) off.set(a.g, [...(off.get(a.g) ?? []), words[a.i]]);
  for (const [g, ws] of off) if (ws.length >= 2) out.push({ t: ws[0].s, kind: 'list', ok: false, says: `heard ${plainQ(g)} ("${short(ws.map((w) => w.w).join(' '))}", ${ws[0].s.toFixed(2)} s), which the take's list does not name: filed by what is heard` });
  // the order: the stretches in the order their words are first heard
  const firstHeard = new Map<number, number>();
  anchors.forEach((a) => { const k = holdOf(a.g); if (k >= 0 && !firstHeard.has(k)) firstHeard.set(k, words[a.i].s); });
  newWords.forEach((k, wi) => { if (!firstHeard.has(k) || firstHeard.get(k)! > words[wi].s) firstHeard.set(k, words[wi].s); });
  const heard = [...firstHeard].sort((a, b) => a[1] - b[1]).map(([k]) => k);
  for (let x = 1; x < heard.length; x++) if (heard[x] < heard[x - 1]) out.push({ t: firstHeard.get(heard[x])!, kind: 'list', ok: false, says: `heard ${holdWords(holds[heard[x]])} after ${holdWords(holds[heard[x - 1]])}; the take's list has them the other way round: filed by what is heard` });
  // stretches with lines never heard
  holds.forEach((h, k) => { if (h.lines.length && !firstHeard.has(k)) out.push({ t: 0, kind: 'list', ok: false, says: `the take's list has ${holdWords(h)} with "${short(holdLine(h.lines[0]))}", which is not heard in the take` }); });
  // one unbroken shot cut by a picture cut
  holds.forEach((h) => {
    if (!h.continuous || h.shots.length < 2) return;
    // a cut at or between the stretch's own changes of shot (where the list says the camera does not change)
    const gs = h.shots.map((x) => q(h.scene, x));
    const inner = segs.filter((sg, k) => k > 0 && gs.indexOf(sg.place) > 0 && gs.indexOf(segs[k - 1].place) >= 0 && gs.indexOf(segs[k - 1].place) < gs.indexOf(sg.place)).map((sg) => sg.from);
    if (!inner.length) return;
    const lo = Math.min(...inner), hi = Math.max(...inner);
    for (const c of cuts) if (c >= lo - 0.05 && c <= hi + 0.05) out.push({ t: c, kind: 'list', ok: false, says: `the take's list says ${holdWords(h)}, but there is a picture cut at ${c.toFixed(2)} s inside it: kept (a picture cut is never moved)` });
  });
  return out;
}
