// Which shot of its scene each piece of a new take shows (the take-place engine): after the cuts, each piece belongs in
// the Takes view under the right scene and shot. Until now the column of a piece was
// decided by small records Alma writes by hand for each take (a pick-up's stands record, its shots file, a take's
// under.json); when one was missing, in another numbering, or of the wrong count, the piece landed in the wrong column
// and the app fell back silently. This engine decides it from
// what the take itself carries and what is already filed, and says "not sure" rather than guess.
//
// Pure: no file, no clock. Input: the scene (its places in the plan's numbering, each with its planned lines and length,
// and the pieces of the takes already filed under each place, with their words and picture features) and the new take
// (its pieces with their words and features, the SHOT sections of the prompt it was sent with, and its generation's
// name). Output: for each piece its place or places, a new beat between two places, or "not sure" with the two
// candidates, each with a confidence; and the same as the records the app reads (under.json's list, a stands record's
// shots), so the app can write them itself. A record the user or Alma corrected by hand always wins over this.
//
// Evidence, each a score from -1 (says not this place) to 1 (says this place), weighed and summed per piece and place:
//   words    the piece's spoken words against the words of the pieces filed under the place and the place's lines;
//   picture  the piece's frames against the frames of the pieces filed under the place (placeFeatures.ts);
//   prompt   the take's own SHOT section for the piece (when the prompt has one a piece), or its whole prompt for a
//            one-piece pick-up, against the place's planned text;
//   name     the words of a pick-up's generation name (FIX-S4-lamp: "lamp") against the place's planned text;
//   length   the piece's length against the place's planned length and its filed pieces' lengths.
// Then the order: the take's pieces are laid over the scene's places in order (a small dynamic programme), each piece
// under one place, two pieces under one place, one piece over a run of two to four places (a continuous shot standing
// for several), or a new beat between places; a scene's own take pays for every place it leaves out, a pick-up only for
// places left out between its pieces. The margin between the best laying and the best one that puts a piece elsewhere
// is the piece's confidence; under `unsure`, the piece is "not sure", naming both.
import { frameLikes, type PieceFeature } from './placeFeatures';

// ------------------------------------------------------------------------------------------------ types

export interface PlacePlan {
  /** The place id in the plan's numbering ("4", "7a"): the one numbering of every record. */
  id: string;
  /** The planned shot's heading and text (its SHOT section of the scene's prompt). */
  title?: string;
  text?: string;
  /** The lines the plan gives it. */
  lines?: string[];
  /** Its planned length, seconds. */
  seconds?: number;
}
/** Where a piece is filed: under one place, over a run of places, a new beat between two places, or out of the scene. */
export interface Placement { kind: 'one' | 'span' | 'beat' | 'none'; places: string[]; after?: string; before?: string }
export interface FiledPiece { take: string; from: number; to: number; words?: string; feature?: PieceFeature; at: Placement }
export interface NewPiece { k: number; from: number; to: number; words?: string; feature?: PieceFeature }
export interface PromptSection { id?: string; title?: string; text?: string; lines?: string[]; seconds?: number }
export interface NewTake {
  id: string;
  /** A pick-up (a remake of one or a few places) rather than a take of the whole scene. */
  pickup: boolean;
  pieces: NewPiece[];
  /** The SHOT sections of the prompt it was sent with, and the prompt's opening. */
  prompt?: { shots: PromptSection[]; head?: string; lines?: string[] };
  /** Its generation's name ("FIX-S4-lamp"), whose words often say what it remakes. */
  gen?: string;
}
export interface SceneIn { id: string; places: PlacePlan[]; filed: FiledPiece[] }

export interface Placed extends Placement {
  k: number;
  /** 0 to 1: how much better this laying is than the best one that puts this piece elsewhere. */
  confidence: number;
  /** "Not sure": the engine's two best placements for the piece, best first. The piece is shown under neither. */
  unsure?: [Placement, Placement];
  /** What carried it, in words. */
  why: string;
}
export interface PlaceResult {
  pieces: Placed[];
  /** under.json's list (underShots.ts readUnder): one entry a piece, the place it goes under, null for a new beat, a
   *  piece out of the scene or one not sure. */
  under: (string | null)[];
  /** A stands record's shots (stands.ts): one a piece, with its time in the take; a not-sure piece has none. */
  stands: { stands_for: string[]; t0: number; t1: number; note?: string }[];
}

export type Evidence = 'words' | 'picture' | 'prompt' | 'name' | 'length';
export interface PlaceOptions {
  weights: Record<Evidence, number>;
  /** Which evidence to use (the bench takes each away to measure its worth). */
  use: Record<Evidence, boolean>;
  /** A scene's own take's cost for each place it leaves out; a pick-up's for each left out between its pieces. */
  skip: number;
  /** Two pieces of the take under one place. */
  share: number;
  /** One piece over a run of places, per place more than one. */
  span: number;
  /** A new beat (under no place): its score, as against a place's. */
  beat: number;
  /** A margin under this is "not sure". */
  unsure: number;
}
export const DEFAULTS: PlaceOptions = {
  weights: { words: 2.0, picture: 1.6, prompt: 1.0, name: 0.8, length: 0.5 },
  use: { words: true, picture: true, prompt: true, name: true, length: true },
  skip: 0.4, share: 0.9, span: 0.6, beat: -1.3, unsure: 0.15,
};

// ------------------------------------------------------------------------------------------------ words

const STOP = new Set('a an and the of to in on at is it its it\'s for with as by be are was this that his her their him she he they them i you we my your our me from or but so oh uh um mm hmm into then than shot shots cut frame camera screen left right lens locked still same exactly reference image video take seconds second'.split(' '));
/** A text's words, lower case, without punctuation or the commonest words. Kept per text (the placing engines ask for
 *  the same lines and pieces' words thousands of times a take); callers never change the list they get. */
const TOKENS = new Map<string, string[]>();
export function tokens(s: string | undefined): string[] {
  const k = s ?? '';
  let t = TOKENS.get(k);
  if (!t) {
    t = k.toLowerCase().replace(/[’']/g, '').split(/[^a-z0-9]+/).filter((w) => w.length >= 2 && !STOP.has(w));
    if (TOKENS.size > 20000) TOKENS.clear();
    TOKENS.set(k, t);
  }
  return t;
}
/** How alike two spoken texts are, 0 to 1: the share of their words in common (Dice over the words, each counted once
 *  as often as it is said), the shorter one's containment counted half. */
export function wordLike(a: string | undefined, b: string | undefined): number {
  const A = tokens(a), B = tokens(b);
  if (!A.length || !B.length) return 0;
  const cb = new Map<string, number>();
  for (const w of B) cb.set(w, (cb.get(w) ?? 0) + 1);
  let common = 0;
  for (const w of A) { const n = cb.get(w) ?? 0; if (n > 0) { common++; cb.set(w, n - 1); } }
  const dice = (2 * common) / (A.length + B.length);
  const cont = common / Math.min(A.length, B.length);
  return 0.5 * dice + 0.5 * cont * Math.min(1, Math.min(A.length, B.length) / 3);
}
/** The share of `a`'s words (each as often as it is said) that `b` holds, 0 to 1. */
export function cover(a: string | undefined, b: string | undefined): number {
  const A = tokens(a), B = tokens(b);
  if (!A.length || !B.length) return 0;
  const cb = new Map<string, number>();
  for (const w of B) cb.set(w, (cb.get(w) ?? 0) + 1);
  let common = 0;
  for (const w of A) { const n = cb.get(w) ?? 0; if (n > 0) { common++; cb.set(w, n - 1); } }
  return common / A.length;
}
/** A text's word counts, each word weighed by `idf` (how few of the places' texts hold it). */
function weighed(ws: string[], idf: (w: string) => number): Map<string, number> {
  const v = new Map<string, number>();
  for (const w of ws) v.set(w, (v.get(w) ?? 0) + idf(w));
  return v;
}
/** Cosine of two texts' weighed word counts (`b` given as the parts it is joined from, each weighed already). */
function textLike(va: Map<string, number>, parts: Map<string, number>[]): number {
  const vb = parts.length === 1 ? parts[0] : new Map<string, number>();
  if (parts.length > 1) for (const p of parts) for (const [w, x] of p) vb.set(w, (vb.get(w) ?? 0) + x);
  let dot = 0, na = 0, nb = 0;
  for (const [w, x] of va) { na += x * x; const y = vb.get(w); if (y) dot += x * y; }
  for (const y of vb.values()) nb += y * y;
  return na && nb ? dot / Math.sqrt(na * nb) : 0;
}

// ------------------------------------------------------------------------------------------------ the scores

const plainOf = (p: Placement): string => p.kind === 'beat' ? `a new beat${p.after ? ` after ${p.after}` : ''}${p.before ? ` before ${p.before}` : ''}` : p.kind === 'none' ? 'out of the scene' : p.places.length > 1 ? `places ${p.places[0]}–${p.places[p.places.length - 1]}` : `place ${p.places[0]}`;
const clamp = (x: number) => Math.max(-1, Math.min(1, x));

/** The evidence for laying piece `i` over the run of places `j0`..`j1` (one place when they are equal), each from -1 to
 *  1, undefined where it says nothing. */
export type RunScore = ((i: number, j0: number, j1: number) => Partial<Record<Evidence, number>>) & { continuous: (i: number) => boolean };

export function evidence(scene: SceneIn, take: NewTake, o: PlaceOptions = DEFAULTS): RunScore {
  const P = scene.places, N = take.pieces;
  const filedAt = (id: string) => scene.filed.filter((f) => f.at.kind === 'one' && f.at.places[0] === id);
  // idf over the places' planned texts
  const docs = P.map((p) => new Set(tokens([p.title, p.text, ...(p.lines ?? [])].join(' '))));
  const idfs = new Map<string, number>();
  const idf = (w: string) => { let v = idfs.get(w); if (v === undefined) { v = Math.log(1 + P.length / (1 + docs.filter((d) => d.has(w)).length)); idfs.set(w, v); } return v; };
  // the spoken references of each place: the words of the pieces filed under it, and its planned lines
  const refs = P.map((p) => [...filedAt(p.id).map((f) => f.words ?? ''), ...(p.lines ?? [])].filter((r) => tokens(r).length));
  const said = (piece: string | undefined, run: number[]) => {
    // per place, the reference most like the piece; the run's words are those together
    const best = run.map((j) => refs[j].reduce<{ r: string; v: number } | undefined>((a, r) => { const v = 0.7 * cover(piece, r) + 0.3 * cover(r, piece); return !a || v > a.v ? { r, v } : a; }, undefined)).filter((x): x is { r: string; v: number } => !!x);
    if (!best.length) return undefined;
    // one place: the piece may say only part of its line; a run: each of its places' lines must be said in the piece
    if (best.length === 1) return 0.7 * cover(piece, best[0].r) + 0.3 * cover(best[0].r, piece);
    const all = best.map((x) => x.r).join(' ');
    return 0.5 * cover(piece, all) + 0.5 * (best.reduce((a, x) => a + cover(x.r, piece), 0) / best.length);
  };
  const anyRefs = refs.some((r) => r.length);
  const wb = new Map<number, number>();
  const wordsBest = (i: number) => { if (!wb.has(i)) wb.set(i, Math.max(0, ...P.map((_, j) => said(N[i].words, [j]) ?? 0))); return wb.get(i)!; };
  // picture: per piece, place and frame of the piece, the best likeness to the pieces filed there
  const pic = N.map((piece) => P.map((p) => {
    const xs = filedAt(p.id).map((f) => frameLikes(piece.feature, f.feature)).filter((x): x is number[] => !!x);
    return xs.length ? xs[0].map((_, q) => Math.max(...xs.map((x) => x[q]))) : undefined;
  }));
  const picRun = (i: number, run: number[]) => {
    const rows = run.map((j) => pic[i][j]).filter((x): x is number[] => !!x);
    if (!rows.length) return undefined;
    // each frame by the place of the run it is likest; the piece by its frames together
    return rows[0].map((_, q) => Math.max(...rows.map((r) => r[q]))).reduce((a, b) => a + b, 0) / rows[0].length;
  };
  const picBest = N.map((_, i) => Math.max(-1, ...P.map((__, j) => picRun(i, [j]) ?? -1)));
  // prompt: the take's own section for the piece, or the whole prompt of a one-piece pick-up, against the run's
  // planned text together (a continuous remake describes every place it stands for)
  const prmText = N.map((_, i) => {
    if (!take.prompt) return undefined;
    const secs = take.prompt.shots;
    const sec = secs.length === N.length ? secs[i] : undefined;
    return sec ? [sec.title, sec.text, ...(sec.lines ?? [])].join(' ') : N.length === 1 && take.pickup ? [take.prompt.head, ...(take.prompt.lines ?? []), ...secs.map((x) => [x.title, x.text].join(' '))].join(' ') : undefined;
  });
  const placeVec = P.map((p) => weighed(tokens([p.title, p.text, ...(p.lines ?? [])].join(' ')), idf));
  const prmVec = prmText.map((t) => (t ? weighed(tokens(t), idf) : undefined));
  const prmRun = (i: number, run: number[]) => (prmVec[i] ? textLike(prmVec[i]!, run.map((j) => placeVec[j])) : undefined);
  const prmBest = N.map((_, i) => Math.max(0, ...P.map((__, j) => prmRun(i, [j]) ?? 0)));
  // a pick-up whose prompt asks for one continuous shot: a run of places is as likely as one
  const continuous = take.pickup && N.length === 1 && /\b(continuous|unbroken)\b/i.test(take.prompt?.head ?? '');
  // name: the generation name's words in the place's planned text
  const nameHit = (() => {
    if (!take.pickup || !take.gen) return undefined;
    const words = tokens(take.gen.replace(/^FIX-/i, '').replace(/-?S\d+(?:\.\d+)?[A-Z]?[a-z]?$/, '').replace(/-/g, ' ')).filter((w) => !/^\d+$/.test(w) && !/^(fresh\d*|a|b|c|d|shot\d*)$/.test(w));
    if (!words.length) return undefined;
    const hit = P.map((p) => { const d = new Set(tokens([p.title, p.text, ...(p.lines ?? [])].join(' ')).flatMap((w) => [w, w.replace(/s$/, '')])); return words.filter((w) => d.has(w) || d.has(w.replace(/s$/, ''))).length; });
    const best = Math.max(...hit);
    return best > 0 && hit.filter((h) => h === best).length <= 2 ? hit.map((h) => (h === best ? 1 : -0.3)) : undefined;
  })();
  const lenOf = (j: number) => p0(P[j].seconds) ?? med(filedAt(P[j].id).map((f) => f.to - f.from));
  const memo = new Map<string, Partial<Record<Evidence, number>>>();
  const fn = (i: number, j0: number, j1: number): Partial<Record<Evidence, number>> => {
    const k = `${i}|${j0}|${j1}`;
    const hit = memo.get(k);
    if (hit) return hit;
    const run = Array.from({ length: j1 - j0 + 1 }, (_, x) => j0 + x);
    const piece = N[i];
    const out: Partial<Record<Evidence, number>> = {};
    // words: only when some place's words are clearly the piece's (the lines may be said otherwise, or misheard);
    // then a place whose words are not the piece's counts against, gently
    if (o.use.words && anyRefs && tokens(piece.words).length >= 2 && wordsBest(i) >= 0.45) {
      const v = said(piece.words, run);
      out.words = v === undefined ? -0.4 : v >= 0.35 ? clamp((v - 0.35) / 0.3) : -0.6 * (0.35 - v) / 0.35;
    }
    if (o.use.picture) {
      const x = picRun(i, run);
      if (x !== undefined && picBest[i] >= 0) out.picture = 0.5 * clamp((x - 0.5) / 0.2) + 0.5 * clamp((x - picBest[i]) / 0.15 + 1);
    }
    if (o.use.prompt && prmBest[i] > 0.08) { const x = prmRun(i, run)!; out.prompt = clamp((x / prmBest[i]) * 2 - 1.2); }
    if (o.use.name && nameHit) out.name = Math.max(...run.map((j) => nameHit[j]));
    if (o.use.length) {
      const ls = run.map(lenOf);
      if (ls.every((x): x is number => x !== undefined)) {
        const want = ls.reduce((a, b) => a + b, 0);
        const len = piece.to - piece.from;
        // a pick-up is made at the model's usual length (4 or 5 s), whatever the place's: its length says little
        out.length = clamp(1 - Math.abs(Math.log(Math.max(0.2, len) / Math.max(0.2, want))) * 2) * (take.pickup ? 0.3 : 1);
      }
    }
    memo.set(k, out);
    return out;
  };
  return Object.assign(fn, { continuous: (i: number) => continuous && i === 0 });
}
const p0 = (x?: number) => (x && x > 0 ? x : undefined);
const med = (xs: number[]) => (xs.length ? [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)] : undefined);

/** The weighed sum of the evidence for a run. */
const weigh = (e: Partial<Record<Evidence, number>>, o: PlaceOptions) => (Object.keys(e) as Evidence[]).reduce((a, k) => a + (o.use[k] ? (e[k] ?? 0) * o.weights[k] : 0), 0);

// ------------------------------------------------------------------------------------------------ the laying

interface Step { kind: 'one' | 'span' | 'beat'; j0: number; j1: number }
interface Lay { total: number; steps: Step[] }

/** Lay the pieces over the places in order: the best laying, or the best one that does not lay piece `ban.i` as
 *  `ban.step`. */
function lay(n: number, m: number, run: (i: number, j0: number, j1: number) => number, pickup: boolean, o: PlaceOptions, spanCost: (i: number) => number, ban?: { i: number; step: Step }): Lay | undefined {
  // best[i][j]: the best total for pieces 0..i-1 with the last place used j - 1 (0: none used yet)
  const NEG = -1e9;
  const best = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(NEG));
  const from = Array.from({ length: n + 1 }, () => new Array<{ j: number; step: Step } | undefined>(m + 1).fill(undefined));
  best[0][0] = 0;
  const same = (a: Step, b: Step) => a.kind === b.kind && (a.kind === 'beat' ? a.j0 === b.j0 : a.j0 === b.j0 && a.j1 === b.j1);
  for (let i = 0; i < n; i++) for (let j = 0; j <= m; j++) {
    const b = best[i][j];
    if (b <= NEG / 2) continue;
    const go = (j2: number, step: Step, add: number) => {
      if (ban && ban.i === i && same(ban.step, step)) return;
      const v = b + add;
      if (v > best[i + 1][j2]) { best[i + 1][j2] = v; from[i + 1][j2] = { j, step }; }
    };
    // a new beat: under no place, the last place stays
    go(j, { kind: 'beat', j0: j - 1, j1: j - 1 }, o.beat);
    // under place j0 (the last place again: two pieces under one), or over j0..j1
    for (let j0 = Math.max(0, j - 1); j0 < m; j0++) {
      const again = j0 === j - 1;
      const skipped = again ? 0 : j0 - j;
      const skipCost = !pickup || i > 0 ? skipped * o.skip : 0;
      go(j0 + 1, { kind: 'one', j0, j1: j0 }, run(i, j0, j0) - skipCost - (again ? o.share : 0));
      if (again) continue;
      for (let j1 = j0 + 1; j1 < Math.min(m, j0 + 4); j1++) go(j1 + 1, { kind: 'span', j0, j1 }, run(i, j0, j1) - spanCost(i) * (j1 - j0) - skipCost);
    }
  }
  // a scene's own take pays for the places left after its last piece; a pick-up does not
  let end = -1, total = NEG;
  for (let j = 0; j <= m; j++) {
    const v = best[n][j] - (pickup ? 0 : (m - j) * o.skip);
    if (v > total) { total = v; end = j; }
  }
  if (total <= NEG / 2) return undefined;
  const steps: Step[] = [];
  for (let i = n, j = end; i > 0; i--) { const f = from[i][j]!; steps.unshift(f.step); j = f.j; }
  return { total, steps };
}

/** Where each piece of the new take goes (see the head of this file). */
export function placeTake(scene: SceneIn, take: NewTake, opt: Partial<PlaceOptions> = {}): PlaceResult {
  const o: PlaceOptions = { ...DEFAULTS, ...opt, weights: { ...DEFAULTS.weights, ...opt.weights }, use: { ...DEFAULTS.use, ...opt.use } };
  const P = scene.places, m = P.length, n = take.pieces.length;
  if (!n || !m) return { pieces: [], under: [], stands: [] };
  const ev = evidence(scene, take, o);
  const run = (i: number, j0: number, j1: number) => weigh(ev(i, j0, j1), o);
  const spanCost = (i: number) => (ev.continuous(i) ? o.span * 0.25 : o.span);
  const best = lay(n, m, run, take.pickup, o, spanCost)!;
  const toPlacement = (st: Step): Placement => st.kind === 'beat'
    ? { kind: 'beat', places: [], ...(st.j0 >= 0 ? { after: P[st.j0].id } : {}), ...(st.j0 + 1 < m ? { before: P[st.j0 + 1].id } : {}) }
    : { kind: st.kind, places: P.slice(st.j0, st.j1 + 1).map((p) => p.id) };
  const pieces: Placed[] = take.pieces.map((piece, i) => {
    const st = best.steps[i];
    const alt = lay(n, m, run, take.pickup, o, spanCost, { i, step: st });
    const margin = alt ? best.total - alt.total : 9;
    const conf = Math.round((1 - Math.exp(-margin / 0.8)) * 100) / 100;
    const at = toPlacement(st);
    const spoke = st.kind === 'beat' ? [] : (Object.keys(ev(i, st.j0, st.j1)) as Evidence[]);
    const said = spoke.length ? `from ${spoke.join(', ')}` : 'from the order alone';
    if (margin < o.unsure && alt) {
      const other = toPlacement(alt.steps[i]);
      return { k: piece.k, kind: 'none', places: [], confidence: conf, unsure: [at, other], why: `not sure: ${plainOf(at)} or ${plainOf(other)} (${said})` };
    }
    return { k: piece.k, ...at, confidence: conf, why: `${plainOf(at)} ${said}` };
  });
  const under = pieces.map((p) => (!p.unsure && (p.kind === 'one' || p.kind === 'span') ? p.places[0] : null));
  const stands = pieces.flatMap((p, i) => (!p.unsure && (p.kind === 'one' || p.kind === 'span') ? [{ stands_for: p.places, t0: take.pieces[i].from, t1: take.pieces[i].to, note: `placed by the take-place engine, ${p.why}` }] : []));
  return { pieces, under, stands };
}
