// The placing engine, version 2. The picture cuts of a take are found by the cut engine; where the pieces are filed is
// this engine's job. Version 1 (placeEngine.ts) placed a take's pieces among the shots of the take's own scene only, so
// a loose long take that runs on into the next scene was numbered as if it were its own scene's plan. Version 2 lets a
// piece be filed under the shots of any scene of the film, by what it says and shows.
//
// Two kinds of division are kept apart:
//   a picture cut   a change of camera set-up; the take's pieces are cut there (that is the take-cut engine's job, and
//                   this engine never adds or moves one);
//   a moment mark   inside one continuous piece, the time where it passes from one script moment (one planned shot) to
//                   the next, so its parts can sit under the same columns as the previz takes' shots. Never a cut.
//
// Pure: no file, no clock, no network. Input: the film's scenes in play order with their planned shots (the places, in
// each scene's own numbering, with their lines), the pieces already filed anywhere in the film, the new take (its own
// scene, its pieces with their words and word times, picture features, prompt). Output per piece: its
// scene and place or run of places (qualified "S7:1"), whether it belongs to another scene than the take's, a
// confidence, a short plain reason, its moment marks, and flags ("a cut seems missing here", "one shot split in two").
//
// How, in order:
//   1. the words: the take's spoken words are aligned with the script lines of the whole film in play order (a local
//      alignment, a few regions at most), so every word that matches a line knows its scene and planned shot;
//   2. the window: the take's own scene plus every scene its words clearly reach, and the
//      scenes between them in play order. When the window is the take's own scene alone, version 1 decides, unchanged
//      (its bench holds), and version 2 only adds moment marks and flags;
//   3. otherwise one laying over the window's shots in play order (as version 1 lays a take over its scene: in order,
//      two pieces under one shot, one continuous piece over a run of up to five shots, a new beat), with version 1's
//      picture, prompt, name and length evidence, the aligned words in place of version 1's words, a cost for each piece
//      filed outside the take's own scene;
//   4. the moment marks of each continuous piece from the word times (in the pause between the last word of one shot and
//      the first of the next; a silent shot shares the pause by its planned length), else from the planned lengths.
import { DEFAULTS as V1_DEFAULTS, evidence, placeTake, tokens, type Evidence, type FiledPiece, type NewPiece, type NewTake, type PlacePlan, type PlaceOptions, type Placement, type SceneIn } from './placeEngine';
import { pictureLike } from './placeFeatures';

// ------------------------------------------------------------------------------------------------ types

export interface Word { w: string; s: number; e: number }
/** A scene of the film with its planned shots, ids in its own numbering ("4", "7a"). */
export interface FilmScene { id: string; title?: string; places: PlacePlan[]; /** The places as version 1 reads them, when they differ (version 1's bench). */ v1Places?: PlacePlan[] }
/** The film: its scenes in play order, and every piece already filed, `at.places` qualified ("S3:2"). */
export interface FilmIn { scenes: FilmScene[]; filed: FiledPiece[] }
export interface NewPieceV2 extends NewPiece { said?: Word[] }
export interface NewTakeV2 extends NewTake { scene: string; pieces: NewPieceV2[] }

/** A moment mark: at `t` (seconds in the take) the part showing `place` begins. Inside one continuous piece; not a cut. */
export interface Mark { t: number; place: string }
export interface PlacedV2 extends Placement {
  k: number;
  /** Filed under a scene other than the take's own. */
  other: boolean;
  confidence: number;
  unsure?: [Placement, Placement];
  why: string;
  marks: Mark[];
  flags: string[];
}
export interface PlaceResultV2 {
  scene: string;
  /** The scenes the laying could use, in play order. */
  window: string[];
  /** How it was decided: version 1 alone (own scene only), or the laying over the window. */
  how: 'v1' | 'window';
  pieces: PlacedV2[];
}

export type EvidenceV2 = Evidence | 'said' | 'home';
export interface PlaceOptionsV2 extends Omit<PlaceOptions, 'weights' | 'use'> {
  weights: Record<EvidenceV2, number>;
  use: Record<EvidenceV2, boolean>;
  /** 'cross': version 1 decides when the window is the take's own scene; 'always': the laying decides every take. */
  window: 'cross' | 'always';
  /** Per piece, the cost of a shot left out between two pieces of the take. */
  skip: number;
  /** The words must reach a scene with this many matched words to open the window to it. */
  reach: number;
  /** A scene more on either side is taken when the laying's total is better by this much. */
  extend: number;
  /** Small choices measured on the bench, each on or off. */
  tweaks: { spanFromPrev: boolean; sayOne: boolean; shortLength: boolean; looseEdge: boolean; v1words: boolean };
}
export const DEFAULTS_V2: PlaceOptionsV2 = {
  ...V1_DEFAULTS,
  weights: { ...V1_DEFAULTS.weights, words: 1.2, said: 2.0, home: 0.5 },
  use: { ...V1_DEFAULTS.use, said: true, home: true },
  window: 'always', reach: 3, extend: 0.5,
  tweaks: { spanFromPrev: false, sayOne: false, shortLength: false, looseEdge: true, v1words: true },
};

export const q = (scene: string, id: string) => `${scene}:${id}`;
export const sceneOfQ = (g: string) => g.slice(0, g.indexOf(':'));
export const placeOfQ = (g: string) => g.slice(g.indexOf(':') + 1);

// ------------------------------------------------------------------------------------------------ the lines

/** A plan's lines cleaned: a line that repeats (80% of its words) a line of an earlier shot, or one of the same shot, is
 *  dropped, and so is a line of fewer than two words. The survey's last SHOT section runs on to the prompt's end and
 *  catches every line of the scene again; this undoes that. */
export function cleanLines(places: PlacePlan[]): PlacePlan[] {
  const seen: string[][] = [];
  const covered = (t: string[]) => seen.some((s) => { const set = new Map<string, number>(); for (const w of s) set.set(w, (set.get(w) ?? 0) + 1); let c = 0; for (const w of t) { const n = set.get(w) ?? 0; if (n > 0) { c++; set.set(w, n - 1); } } return c / t.length >= 0.8; });
  return places.map((p) => {
    const keep: string[] = [];
    for (const l of p.lines ?? []) { const t = tokens(l); if (t.length < 2 || covered(t)) continue; keep.push(l); seen.push(t); }
    return { ...p, lines: keep };
  });
}

const SMALL = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen'];
const TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety'];
/** A token as words: "60" → "sixty" (the transcript writes numbers as digits, the script as words). */
const norm = (t: string): string[] => {
  if (!/^\d+$/.test(t)) return [t];
  const n = Number(t);
  if (n < 20) return [SMALL[n]];
  if (n < 100) return n % 10 ? [TENS[Math.floor(n / 10)], SMALL[n % 10]] : [TENS[n / 10]];
  return [t];
};
export const toks = (s: string) => tokens(s).flatMap(norm);
export const same = (a: string, b: string) => a === b || (a.length >= 5 && b.length >= 5 && a.slice(0, 5) === b.slice(0, 5)) || a.replace(/s$/, '') === b.replace(/s$/, '');

export interface FilmToken { t: string; g: string; line: number }
export interface Aligned { piece: number; word: Word; g?: string; line?: number }

/** The film's script as one stream of words in play order, each knowing its planned shot and line. */
export function filmTokens(scenes: FilmScene[]): { toks: FilmToken[]; lines: { g: string; text: string }[] } {
  const out: FilmToken[] = [];
  const lines: { g: string; text: string }[] = [];
  for (const s of scenes) for (const p of s.places) for (const l of p.lines ?? []) {
    const g = q(s.id, p.id);
    lines.push({ g, text: l });
    for (const t of toks(l)) out.push({ t, g, line: lines.length - 1 });
  }
  return { toks: out, lines };
}

/** The take's spoken words aligned with the film's lines: a local alignment (match +1, a script word left out -0.25, a
 *  spoken word that is not in the script -0.35, a word against another -0.7), its best region taken, then the best
 *  region of what is left before and after it, while a region holds three matched words or more. */
export function alignWords(scenes: FilmScene[], pieces: NewPieceV2[]): Aligned[] {
  const { toks: F } = filmTokens(scenes);
  const T: { t: string; a: number }[] = [];
  const out: Aligned[] = [];
  pieces.forEach((p, pi) => (p.said ?? []).forEach((w) => { out.push({ piece: pi, word: w }); for (const t of toks(w.w)) T.push({ t, a: out.length - 1 }); }));
  if (!T.length || !F.length) return out;
  const solve = (i0: number, i1: number, depth: number) => {
    const n = i1 - i0, m = F.length;
    if (n < 3 || depth > 4) return;
    const H = new Float32Array((n + 1) * (m + 1));
    const B = new Uint8Array((n + 1) * (m + 1));
    let best = 0, bi = 0, bj = 0;
    for (let i = 1; i <= n; i++) for (let j = 1; j <= m; j++) {
      const k = i * (m + 1) + j;
      const d = H[(i - 1) * (m + 1) + j - 1] + (same(T[i0 + i - 1].t, F[j - 1].t) ? 1 : -0.7);
      const u = H[(i - 1) * (m + 1) + j] - 0.35;
      const l = H[i * (m + 1) + j - 1] - 0.25;
      let v = 0, b = 0;
      if (d > v) { v = d; b = 1; }
      if (u > v) { v = u; b = 2; }
      if (l > v) { v = l; b = 3; }
      H[k] = v; B[k] = b;
      if (v > best) { best = v; bi = i; bj = j; }
    }
    if (best < 3) return;
    let i = bi, j = bj, lo = bi;
    while (i > 0 && j > 0 && B[i * (m + 1) + j]) {
      const b = B[i * (m + 1) + j];
      if (b === 1) { if (same(T[i0 + i - 1].t, F[j - 1].t)) { const o = out[T[i0 + i - 1].a]; o.g ??= F[j - 1].g; o.line ??= F[j - 1].line; } i--; j--; }
      else if (b === 2) i--;
      else j--;
      lo = i;
    }
    solve(i0, i0 + lo, depth + 1);
    solve(i0 + bi, i1, depth + 1);
  };
  solve(0, T.length, 0);
  return out;
}

// ------------------------------------------------------------------------------------------------ the laying

interface Step { kind: 'one' | 'span' | 'beat'; j0: number; j1: number }
interface Lay { total: number; steps: Step[] }

/** The best laying of the pieces over the window's places in order (see the head of placeEngine.ts's lay), with free
 *  ends by place (`edge(j)`: the cost of place j left out before the first piece or after the last) and a span cost by
 *  run, or the best that does not lay piece `ban.i` as `ban.step`. */
function lay(n: number, m: number, run: (i: number, j0: number, j1: number) => number, edge: (j: number) => number, spanCost: (i: number, j0: number, j1: number) => number, o: PlaceOptionsV2, ban?: { i: number; step: Step }): Lay | undefined {
  const NEG = -1e9;
  const best = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(NEG));
  const from = Array.from({ length: n + 1 }, () => new Array<{ j: number; step: Step } | undefined>(m + 1).fill(undefined));
  const pre = [0];
  for (let j = 0; j < m; j++) pre.push(pre[j] + edge(j));
  for (let j = 0; j <= m; j++) best[0][j] = j === 0 ? 0 : NEG;
  const sameStep = (a: Step, b: Step) => a.kind === b.kind && (a.kind === 'beat' ? a.j0 === b.j0 : a.j0 === b.j0 && a.j1 === b.j1);
  for (let i = 0; i < n; i++) for (let j = 0; j <= m; j++) {
    const b = best[i][j];
    if (b <= NEG / 2) continue;
    const go = (j2: number, step: Step, add: number) => {
      if (ban && ban.i === i && sameStep(ban.step, step)) return;
      const v = b + add;
      if (v > best[i + 1][j2]) { best[i + 1][j2] = v; from[i + 1][j2] = { j, step }; }
    };
    go(j, { kind: 'beat', j0: j - 1, j1: j - 1 }, o.beat);
    for (let j0 = Math.max(0, j - 1); j0 < m; j0++) {
      const again = i > 0 && j0 === j - 1;
      if (j0 === j - 1 && i === 0) continue;
      // before the first piece, the places left out cost their edge; between pieces, `skip` each
      const skipped = again ? 0 : i === 0 ? pre[j0] : (j0 - j) * o.skip;
      go(j0 + 1, { kind: 'one', j0, j1: j0 }, run(i, j0, j0) - skipped - (again ? o.share : 0));
      // a run may start under the place the piece before ended on (a line that goes on over the cut), at half a share
      if (again && !o.tweaks.spanFromPrev) continue;
      for (let j1 = j0 + 1; j1 < Math.min(m, j0 + 5); j1++) go(j1 + 1, { kind: 'span', j0, j1 }, run(i, j0, j1) - spanCost(i, j0, j1) - skipped - (again ? o.share / 2 : 0));
    }
  }
  let end = -1, total = NEG;
  for (let j = 0; j <= m; j++) {
    const v = best[n][j] - (pre[m] - pre[j]);
    if (v > total) { total = v; end = j; }
  }
  if (total <= NEG / 2) return undefined;
  const steps: Step[] = [];
  for (let i = n, j = end; i > 0; i--) { const f = from[i][j]!; steps.unshift(f.step); j = f.j; }
  return { total, steps };
}

const clamp = (x: number) => Math.max(-1, Math.min(1, x));
const plainQ = (g: string) => `${sceneOfQ(g)} shot ${placeOfQ(g)}`;
export const plainOfV2 = (p: Placement): string => p.kind === 'beat' ? `a new moment${p.after ? ` after ${plainQ(p.after)}` : ''}${p.before ? ` before ${plainQ(p.before)}` : ''}` : p.kind === 'none' ? 'no shot of the film' : p.places.length > 1 ? (sceneOfQ(p.places[0]) === sceneOfQ(p.places[p.places.length - 1]) ? `${sceneOfQ(p.places[0])} shots ${placeOfQ(p.places[0])}–${placeOfQ(p.places[p.places.length - 1])}` : `${plainQ(p.places[0])} to ${plainQ(p.places[p.places.length - 1])}`) : plainQ(p.places[0]);
const short = (s: string, n = 7) => { const w = s.split(/\s+/); return w.length > n ? `${w.slice(0, n).join(' ')}…` : s; };

// ------------------------------------------------------------------------------------------------ the engine

/** Where each piece of the new take goes in the film (see the head of this file). */
export function placeTakeV2(film: FilmIn, take: NewTakeV2, opt: Partial<PlaceOptionsV2> = {}): PlaceResultV2 {
  const o: PlaceOptionsV2 = { ...DEFAULTS_V2, ...opt, weights: { ...DEFAULTS_V2.weights, ...opt.weights }, use: { ...DEFAULTS_V2.use, ...opt.use }, tweaks: { ...DEFAULTS_V2.tweaks, ...opt.tweaks } };
  const scenes = film.scenes.map((s) => ({ ...s, places: cleanLines(s.places) }));
  const order = scenes.map((s) => s.id);
  const own = take.scene;
  const n = take.pieces.length;
  if (!n) return { scene: own, window: [own], how: 'v1', pieces: [] };
  const al = o.use.said ? alignWords(scenes, take.pieces) : [];
  const lineText = filmTokens(scenes).lines;

  // the scenes the take reaches: its own, every scene its words clearly reach, and those between them
  const reach = new Map<string, number>();
  for (const a of al) if (a.g) reach.set(sceneOfQ(a.g), (reach.get(sceneOfQ(a.g)) ?? 0) + 1);
  const reached = new Set([own, ...[...reach].filter(([, c]) => c >= o.reach).map(([s]) => s)]);
  const idx = [...reached].map((s) => order.indexOf(s)).filter((x) => x >= 0);
  const lo = idx.length ? Math.min(...idx) : order.indexOf(own), hi = idx.length ? Math.max(...idx) : order.indexOf(own);
  for (let x = lo; x <= hi; x++) reached.add(order[x]);
  const ownScene = film.scenes.find((s) => s.id === own);

  // one laying over a window of scenes (see the head of this file); its total and its pieces
  const solve = (window: string[]) => {
    const P: (PlacePlan & { scene: string; g: string })[] = window.flatMap((s) => scenes.find((x) => x.id === s)!.places.map((p) => ({ ...p, id: q(s, p.id), scene: s, g: q(s, p.id) })));
    const m = P.length;
    const filed = film.filed.filter((f) => f.at.places.every((g) => P.some((p) => p.g === g)));
    const comb: SceneIn = { id: window.join('+'), places: P, filed };
    const v1o: PlaceOptions = { ...V1_DEFAULTS, ...o, weights: { ...o.weights }, use: { ...o.use, words: o.use.words && o.tweaks.v1words } } as PlaceOptions;
    const ev = evidence(comb, take, v1o);
    const per = take.pieces.map((_, i) => { const mm = new Map<number, number>(); let a = 0; for (const x of al) if (x.piece === i && x.g) { a++; const j = P.findIndex((p) => p.g === x.g); if (j >= 0) mm.set(j, (mm.get(j) ?? 0) + 1); } return { a, at: mm }; });
    const spoken = (j: number) => (P[j].lines ?? []).length > 0;
    const said = (i: number, j0: number, j1: number): number | undefined => {
      const { a, at } = per[i];
      if (a < (o.tweaks.sayOne ? 1 : 2)) return undefined;
      let r = 0, L = 0, hit = 0;
      for (let j = j0; j <= j1; j++) { r += at.get(j) ?? 0; if (spoken(j)) { L++; if ((at.get(j) ?? 0) > 0) hit++; } }
      // one or two matched words count for less ("Shh.")
      return clamp(2 * (r / a) - 1 - (L ? 0.8 * (L - hit) / L : 0)) * (o.tweaks.sayOne ? Math.min(1, (a + 1) / 4) : 1);
    };
    // away from home: a place of a scene the take's words did not reach
    const away = (j0: number, j1: number) => { let f = 0; for (let j = j0; j <= j1; j++) if (!reached.has(P[j].scene)) f++; return f / (j1 - j0 + 1); };
    const all = (i: number, j0: number, j1: number): Partial<Record<EvidenceV2, number>> => {
      const e: Partial<Record<EvidenceV2, number>> = { ...ev(i, j0, j1) };
      // a piece under a second long (a soft cut, a flash) says nothing by its length
      if (o.tweaks.shortLength && take.pieces[i].to - take.pieces[i].from < 0.8) delete e.length;
      if (o.use.said) { const v = said(i, j0, j1); if (v !== undefined) e.said = v; }
      if (o.use.home) { const f = away(j0, j1); if (f > 0) e.home = -f; }
      return e;
    };
    const memo = new Map<string, number>();
    const run = (i: number, j0: number, j1: number) => {
      const k = `${i}|${j0}|${j1}`;
      if (!memo.has(k)) { const e = all(i, j0, j1); memo.set(k, (Object.keys(e) as EvidenceV2[]).reduce((s2, x) => s2 + (o.use[x] ? (e[x] ?? 0) * o.weights[x] : 0), 0)); }
      return memo.get(k)!;
    };
    // a run is cheaper where the piece's words show each shot of it
    const spanCost = (i: number, j0: number, j1: number) => {
      let c = 0;
      const cont = ev.continuous(i);
      for (let j = j0 + 1; j <= j1; j++) {
        const both = (per[i].at.get(j - 1) ?? 0) > 0 && (per[i].at.get(j) ?? 0) > 0;
        c += o.span * (both ? 0.25 : cont ? 0.25 : 1);
      }
      return c;
    };
    // places left out before the first piece or after the last: the own scene's, for a scene's own take
    const edge = (j: number) => (P[j].scene === own && !take.pickup && (!o.tweaks.looseEdge || reached.size === 1) ? o.skip : 0);
    const best = lay(n, m, run, edge, spanCost, o);
    const pieces = (): PlacedV2[] => {
      if (!best) return [];
      const toPl = (st: Step): Placement => st.kind === 'beat'
        ? { kind: 'beat', places: [], ...(st.j0 >= 0 ? { after: P[st.j0].g } : {}), ...(st.j0 + 1 < m ? { before: P[st.j0 + 1].g } : {}) }
        : { kind: st.kind, places: P.slice(st.j0, st.j1 + 1).map((p) => p.g) };
      return take.pieces.map((piece, i) => {
        const st = best.steps[i];
        const alt = lay(n, m, run, edge, spanCost, o, { i, step: st });
        const margin = alt ? best.total - alt.total : 9;
        const conf = Math.round((1 - Math.exp(-margin / 0.8)) * 100) / 100;
        const at = toPl(st);
        const e = st.kind === 'beat' ? {} : all(i, st.j0, st.j1);
        const reasons: string[] = [];
        // the words: the lines of the run's shots the piece says most of
        if (st.kind !== 'beat' && (e.said ?? 0) > 0) {
          const lines = new Map<number, number>();
          for (const x of al) if (x.piece === i && x.line !== undefined && P.slice(st.j0, st.j1 + 1).some((p) => p.g === x.g)) lines.set(x.line, (lines.get(x.line) ?? 0) + 1);
          const ls = [...lines].sort((a2, b2) => b2[1] - a2[1]).slice(0, 2).sort((a2, b2) => a2[0] - b2[0]).map(([l]) => lineText[l]);
          if (ls.length) reasons.push(`speaks ${ls.map((l) => `${sceneOfQ(l.g)}'s line "${short(l.text)}"`).join(' and ')}`);
        }
        if ((e.picture ?? 0) > 0.3) reasons.push('looks like the pieces filed there');
        if ((e.prompt ?? 0) > 0.3) reasons.push('its prompt describes it');
        if (!reasons.length) reasons.push(st.kind === 'beat' ? 'no shot of the plan fits it' : 'from the order of the take');
        const other = at.places.some((g) => sceneOfQ(g) !== own) || (at.kind === 'beat' && !!at.after && sceneOfQ(at.after) !== own);
        const head = `${plainOfV2(at)}${other ? ` (belongs to ${[...new Set(at.places.map(sceneOfQ))].filter((s2) => s2 !== own).join(', ') || 'another scene'}, not ${own})` : ''}`;
        if (margin < o.unsure && alt) {
          const oth = toPl(alt.steps[i]);
          return { k: piece.k, kind: 'none' as const, places: [], other, confidence: conf, unsure: [at, oth] as [Placement, Placement], why: `not sure: ${plainOfV2(at)} or ${plainOfV2(oth)}; ${reasons.join('; ')}`, marks: [], flags: [] };
        }
        return { k: piece.k, ...at, other, confidence: conf, why: `${head}: ${reasons.join('; ')}`, marks: [], flags: [] };
      });
    };
    return { total: best?.total ?? -1e9, pieces };
  };

  // the window: the reached scenes, and one scene more on either side when that lays the take better (a silent
  // walk into the next scene has no words to reach it)
  const base = order.slice(lo, hi + 1);
  let window = base;
  let sol = solve(base);
  for (const w of [hi + 1 < order.length ? [...base, order[hi + 1]] : undefined, lo > 0 ? [order[lo - 1], ...base] : undefined]) {
    if (!w) continue;
    const s2 = solve(w);
    if (s2.total > sol.total + o.extend) { sol = s2; window = w; }
  }
  const piecesOut: PlacedV2[] = [];
  let how: PlaceResultV2['how'];
  if (window.length === 1 && o.window === 'cross' && !!ownScene) {
    // version 1 when the window is the take's own scene alone (its bench holds)
    const sc: SceneIn = { id: own, places: ownScene.v1Places ?? ownScene.places, filed: film.filed.filter((f) => f.at.places.every((g) => sceneOfQ(g) === own) && (f.at.kind !== 'beat')).map((f) => ({ ...f, at: { ...f.at, places: f.at.places.map(placeOfQ) } })) };
    const r = placeTake(sc, take, { ...o, weights: { ...o.weights }, use: { ...o.use } } as PlaceOptions);
    how = 'v1';
    r.pieces.forEach((p) => {
      const at: Placement = { kind: p.kind, places: p.places.map((x) => q(own, x)), ...(p.after ? { after: q(own, p.after) } : {}), ...(p.before ? { before: q(own, p.before) } : {}) };
      piecesOut.push({ k: p.k, ...at, other: false, confidence: p.confidence, ...(p.unsure ? { unsure: p.unsure.map((u) => ({ ...u, places: u.places.map((x) => q(own, x)), ...(u.after ? { after: q(own, u.after) } : {}), ...(u.before ? { before: q(own, u.before) } : {}) })) as [Placement, Placement] } : {}), why: p.why.replace(/^not sure: /, 'not sure: ').replace(/places ([0-9a-z]+)–([0-9a-z]+)/g, `${own} shots $1–$2`).replace(/place ([0-9a-z]+)/g, `${own} shot $1`).replace(/ from /, ': from '), marks: [], flags: [] });
    });
  } else {
    how = 'window';
    piecesOut.push(...sol.pieces());
  }

  // the moment marks and the flags
  const secOf = (g: string) => { const s = scenes.find((x) => x.id === sceneOfQ(g)); return s?.places.find((p) => p.id === placeOfQ(g))?.seconds ?? 2; };
  piecesOut.forEach((pl, i) => {
    const piece = take.pieces[i];
    if ((pl.kind === 'span') && pl.places.length > 1) {
      pl.marks = momentMarks(pl.places, piece, al.filter((a) => a.piece === i), secOf);
      pl.flags.push(`one continuous piece over ${pl.places.length} shots of the plan: moment marks at ${pl.marks.map((mk) => `${mk.t.toFixed(2)} s`).join(', ')}, not picture cuts`);
    }
    if (piece.to - piece.from < 0.6) pl.flags.push(`a piece of ${(piece.to - piece.from).toFixed(2)} s: a soft or extra cut?`);
    const prev = piecesOut[i - 1];
    if (prev && pl.kind === 'one' && prev.kind === 'one' && pl.places[0] === prev.places[0]) {
      const like = pictureLike(take.pieces[i - 1].feature, piece.feature);
      if (like !== undefined && like >= 0.9) pl.flags.push(`shows the same shot as the piece before and looks alike (${like.toFixed(2)}): the cut at ${piece.from.toFixed(2)} s may be extra`);
    }
  });
  return { scene: own, window, how, pieces: piecesOut };
}

/** The moment marks of a continuous piece over `places` (qualified, in order): the time each part after the first
 *  begins. From the word times: in the pause between the last word of the shots before and the first word of the shots
 *  after; silent shots on either side share the pause by their planned lengths. Without words on a side, the planned
 *  lengths over the piece. Never inside a word. */
export function momentMarks(places: string[], piece: { from: number; to: number; said?: Word[] }, al: Aligned[], secOf: (g: string) => number): Mark[] {
  const words = (piece.said ?? []).filter((w) => w.s >= piece.from - 0.05 && w.e <= piece.to + 0.05);
  const span = places.map((g) => { const ws = al.filter((a) => a.g === g).map((a) => a.word); return ws.length ? { s: Math.min(...ws.map((w) => w.s)), e: Math.max(...ws.map((w) => w.e)) } : undefined; });
  const out: Mark[] = [];
  for (let b = 1; b < places.length; b++) {
    let lo = piece.from, loAt = -1, hi = piece.to, hiAt = places.length;
    for (let j = b - 1; j >= 0; j--) if (span[j]) { lo = span[j]!.e; loAt = j; break; }
    for (let j = b; j < places.length; j++) if (span[j]) { hi = span[j]!.s; hiAt = j; break; }
    let t: number;
    if (hi <= lo) t = hi;
    else {
      let before = 0, after = 0;
      for (let j = loAt + 1; j < b; j++) before += secOf(places[j]);
      for (let j = b; j < hiAt; j++) after += secOf(places[j]);
      // a spoken shot's words end where it ends, but a silent shot after them takes its share of the pause
      t = before + after === 0 ? (lo + hi) / 2 : lo + (hi - lo) * (before / (before + after));
      if (before === 0 && after > 0) t = Math.min(hi, lo + 0.15);
      if (after === 0 && before > 0) t = Math.max(lo, hi - 0.15);
    }
    const inside = words.find((w) => t > w.s && t < w.e);
    if (inside) t = inside.e;
    t = Math.max(piece.from + 0.04, Math.min(piece.to - 0.04, t));
    if (out.length && t < out[out.length - 1].t) t = out[out.length - 1].t;
    out.push({ t: Math.round(t * 1000) / 1000, place: places[b] });
  }
  return out;
}
