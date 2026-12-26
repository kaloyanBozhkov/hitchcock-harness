// Words at the joins: where neighbouring dialogue clips of a scene come from different takes (or one
// take's clips were trimmed or reordered), what will be heard there and whether the words come out right. Pure: the
// caller hands the cut's tracks, the takes' word times (by take folder, the cut check's `WordsOf`) and the script's
// spoken lines (server/edit/joinWordsFilm.ts reads them from a film); nothing is applied, every fix is data.
//   - Heard: every word a playing take sound lets be heard (a sound track that is not music, the track and the clip not
//     muted, not silenced by its level, only the solo tracks when one is solo), in film time. A word with no more than
//     a frame inside its clip is grazed, not heard. A word whose clip edge falls inside it (or within half a frame of
//     its end: the word times end early, the cut check's CLEAR_FRAMES) is chopped, unless another playing clip of the
//     same take on the same clock carries it on across that edge (then it is one word, heard whole).
//   - The dialogue lane: the clips of the main dialogue track (the first audio track named "Dialogue", else the first
//     sound track), and a take sound on another sound track that starts where the main track has nothing (it stands in
//     for it). A join is the boundary of two lane clips that follow each other inside one scene. Clips of one take
//     whose time runs on (the next starts where the one before stopped, in the file and in the film) are one stretch:
//     their join is `right` and never judged.
//   - Each other join: `chopped` (a word cut at the join's edge, not carried), `twice` (the same script line, or the
//     same run of two or more words, heard on both sides), `overlap` (two different stretches of speech heard at the
//     same moment), `missing` (a script line that belongs between the lines heard before and after is not heard in the
//     scene), else `right`. Words are matched to script lines loosely (lower case, no punctuation, a letter off) by the
//     best alignment of each take's words to the lines, so a line reworded between takes is still the same line.
import type { TimelineClip, TimelineTrack } from '@/server/types';
import { findPerson, spelt } from '@/lib/person';
import { CARRY_PAD_FRAMES, CLEAR_FRAMES, clipEnd, smpte, speedOf, wordDirsOf, type Word, type WordsOf } from '@/server/edit/cut-check';

// ------------------------------------------------------------------------------------------------ shapes

export interface ScriptLine {
  scene: string;
  /** Its number among the scene's spoken lines, from 1. */
  n: number;
  who?: string;
  text: string;
}
export interface LineRef { id: string; scene: string; n: number; who?: string; text: string }
/** A take with word times that a missing line may be laid from: its folder (relative to the film), its file (as a clip's src). */
export interface TakeSource { dir: string; src: string; label?: string; takeRef?: { scene: string; take: string } }

export interface JoinInput {
  fps: number;
  tracks: TimelineTrack[];
  /** The film's spoken lines (any scenes: each take is matched to the lines of its own scene and the scenes its pieces are filed in). */
  lines: ScriptLine[];
  wordsOf: WordsOf;
  /** Other takes with word times, for the fixes of a missing line. */
  takes?: TakeSource[];
  /** The scenes a take's words may belong to, besides its own (the placing engine's record): by take folder. */
  scenesOfTake?: (dir: string) => string[];
  /** The planned shot a picture clip shows at a second of its file: from its `shot`, else the place record. */
  shotAt?: (pic: TimelineClip, srcT: number) => { scene: string; shot: string } | undefined;
  /** Who is in frame in a planned shot (the shot list's `in_frame`, as tags: "TOM"). */
  inFrame?: (scene: string, shot: string) => string[] | undefined;
}

export interface HeardWord {
  text: string;
  /** Film seconds of the part heard. */
  s: number; e: number;
  /** The word's own times in its take (seconds of the file). */
  ws: number; we: number;
  track: string; clip: string;
  /** Other clips that play the same word on the same clock (a carry on another track). */
  also?: { track: string; clip: string }[];
  dir: string; i: number;
  take: string;
  /** Cut by a clip edge and not carried across it: at its start, its end, or both. */
  chopped?: 'start' | 'end' | 'both';
  /** The film time of the edge that chops it. */
  edge?: number; edgeStart?: number;
  /** The script line it belongs to ("S1:2"), when the alignment places it. */
  line?: string;
  /** The planned shot on screen when it is heard ("S1:3"). */
  shot?: string;
  /** The take's clock in the film: the film second its file's second 0 falls on (film = off + second / speed). */
  off: number;
}

export type JoinResult = 'right' | 'chopped' | 'twice' | 'missing' | 'overlap';
export type Change =
  | { op: 'set'; track: string; clip: string; set: Partial<Pick<TimelineClip, 'in' | 'out' | 'at' | 'muted' | 'unlinked' | 'fadeIn' | 'fadeOut'>> }
  | { op: 'add'; track: string; newTrack?: { id: string; name: string; after: string }; clip: TimelineClip };
export interface Fix {
  /** In plain words. */
  label: string;
  safe: boolean;
  /** Why it is not safe. */
  why?: string;
  /** The one to offer first. */
  preferred?: boolean;
  /** Words of other lines it would take out too. */
  loses?: string[];
  changes: Change[];
}
export interface Problem {
  kind: Exclude<JoinResult, 'right'>;
  /** In plain words. */
  words: string;
  /** The words involved. */
  heard?: HeardWord[];
  line?: LineRef;
  fixes: Fix[];
}
export interface Join {
  /** Film seconds where the earlier clip ends and the later starts (equal when they touch). */
  at: number; to: number;
  tc: string;
  before: LaneInfo; after: LaneInfo;
  /** The same take running on (never judged). */
  continuous: boolean;
  result: JoinResult;
  /** Everything found (the result is the first). */
  problems: Problem[];
  /** What is right about it in words, when it is right and not continuous ("“receive” is cut by the clip's end and carried by A2 x"). */
  note?: string;
}
export interface LaneInfo { track: string; clip: string; take: string; dir?: string; in: number; out: number; at: number; end: number; shot?: string; muted?: boolean }
export interface SceneJoins {
  scene: string;
  from: number; to: number;
  lane: LaneInfo[];
  /** Every word heard from the scene's first lane clip to its last's end, in film order. */
  heard: HeardWord[];
  joins: Join[];
  /** Spoken lines of the scene of which less than half is heard anywhere in it. */
  unheard: LineRef[];
  /** Take sounds of the scene without word times (nothing is said about their words). */
  noWords: { track: string; clip: string; take: string }[];
}
export const RESULT_ORDER: JoinResult[] = ['twice', 'chopped', 'overlap', 'missing', 'right'];

// ------------------------------------------------------------------------------------------------ small things

const MUSIC_NAME = /music|score|song/i;
const MUSIC_SRC = /\/audio\/(music|score|songs?)\//i;
const SILENT_DB = -60;
export const norm = (w: string): string => w.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '');
const toks = (s: string): string[] => s.split(/\s+/).map(norm).filter(Boolean);
const q = (s: string) => `“${s}”`;
const r6 = (x: number) => Math.round(x * 1e6) / 1e6;
const fileOf = (c: TimelineClip) => c.madeFrom ?? c.src ?? '';
const offOf = (c: TimelineClip) => c.at - c.in / speedOf(c);
const filmOf = (c: TimelineClip, t: number) => c.at + (t - c.in) / speedOf(c);
const ENDS = /[.?!…]["”’)]*$/;

function lev(a: string, b: string, max: number): number {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    let best = i;
    for (let j = 1; j <= b.length; j++) {
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      best = Math.min(best, cur[j]);
    }
    if (best > max) return max + 1;
    prev = cur;
  }
  return prev[b.length];
}
/** Two words the same, loosely: equal, or a letter off for words of 4 or more letters (two for 8 or more). */
export const sameWord = (a: string, b: string): boolean => {
  if (a === b) return true;
  const n = Math.min(a.length, b.length);
  if (n < 4) return false;
  return lev(a, b, n >= 8 ? 2 : 1) <= (n >= 8 ? 2 : 1);
};

/** The take a clip names, in words: "S1 take 4", "FIX-S3-wave take 1". */
export const takeName = (c: TimelineClip): string => {
  const r = c.takeRef;
  if (r?.take) return /^take\b/i.test(r.take) ? `${r.scene} ${r.take}` : r.take;
  const m = /\/([^/]+)\/takes\/take(\d+)\//.exec(fileOf(c));
  return m ? `${m[1]} take ${m[2]}` : (c.label || c.id);
};
/** The scene a clip belongs to: its takeRef's, else its own `scene`, else the folder its file is in. */
export const sceneOfClip = (c: TimelineClip): string | undefined =>
  c.takeRef?.scene ?? c.scene ?? /\/generations\/(?:FIX-)?(S\d+(?:\.\d+)?[A-Za-z]?)(?:-[^/]*)?\/takes\//.exec(fileOf(c))?.[1];
const sceneOfDir = (d: string): string | undefined => /^generations\/(?:FIX-)?(S\d+(?:\.\d+)?[A-Za-z]?)(?:-[^/]*)?\/takes\//.exec(`${d}/`)?.[1];

const isMusic = (t: TimelineTrack): boolean => {
  if (t.kind !== 'audio' || t.cleanedFrom) return false;
  if (MUSIC_NAME.test(t.name)) return true;
  const f = t.clips.filter((c) => c.src);
  return f.length > 0 && f.every((c) => MUSIC_SRC.test(c.src!));
};
const takeSound = (c: TimelineClip): boolean => !c.plan && !!c.src && c.out > c.in && (!!c.takeRef || /\/takes\//.test(fileOf(c)));
const silentLevel = (c: TimelineClip): boolean => (c.gain ?? 0) + Math.max(0, ...(c.gainPoints ?? []).map((p) => p.db)) <= SILENT_DB;
/** The speech tracks: sound tracks that are not music. */
const speechTracks = (tracks: TimelineTrack[]) => tracks.filter((t) => t.kind === 'audio' && !isMusic(t));
/** The main dialogue track: the first named "Dialogue", else the first speech track that is not a cleaned one. */
export const mainTrack = (tracks: TimelineTrack[]): TimelineTrack | undefined => {
  const sp = speechTracks(tracks).filter((t) => !t.cleanedFrom);
  return sp.find((t) => /^dialogue$/i.test(t.name.trim())) ?? sp[0];
};

// ------------------------------------------------------------------------------------------------ words to lines

interface Tok { line: number; pos: number; t: string }
export interface Aligned {
  /** For each word: the index of the script token it matches (into `toks`), or -1. */
  tok: number[];
  /** For each word: the index of its line (into the lines given), or -1. */
  line: number[];
  toks: Tok[];
}

/** A take's words matched to script lines: the best in-order alignment (the most loosely equal words), then each word
 *  left over put with its neighbours' line (a run after a line's last word goes to the next line; else up to the end
 *  of its sentence with the line before). A word more than 1.5 s from any matched word of one side only stays without. */
export function alignWords(words: { text: string; start: number; end: number }[], lines: { text: string }[]): Aligned {
  const tk: Tok[] = [];
  lines.forEach((l, li) => toks(l.text).forEach((t, pos) => tk.push({ line: li, pos, t })));
  const wn = words.map((w) => norm(w.text));
  const n = wn.length, m = tk.length;
  const tok = new Array<number>(n).fill(-1);
  if (n && m) {
    // the most loosely equal words in order, each break in the run (a word or a script word skipped between two
    // matches) costing half a match: "I know, I said…" goes with the line that says "I know, I said", not with an "I"
    // and a "know" three words apart in the line before
    const W = m + 1, NEG = -1 << 29, MATCH = 2, BREAK = 1;
    const M = new Int32Array((n + 1) * W).fill(NEG), S = new Int32Array((n + 1) * W).fill(NEG), at = new Int32Array((n + 1) * W).fill(-1);
    for (let i = n - 1; i >= 0; i--) {
      for (let j = m - 1; j >= 0; j--) {
        const k = i * W + j, d = (i + 1) * W + j + 1;
        if (wn[i] && sameWord(wn[i], tk[j].t)) M[k] = MATCH + Math.max(M[d], S[d] - BREAK, 0);
        let best = M[k], arg = M[k] > NEG ? k : -1;
        if (S[k + W] > best) { best = S[k + W]; arg = at[k + W]; }
        if (S[k + 1] > best) { best = S[k + 1]; arg = at[k + 1]; }
        S[k] = best; at[k] = arg;
      }
    }
    let k = S[0] > 0 ? at[0] : -1;
    while (k >= 0) {
      const i = Math.floor(k / W), j = k % W;
      tok[i] = j;
      const d = (i + 1) * W + j + 1;
      if (i + 1 >= n || j + 1 >= m) break;
      const stay = M[d], jump = S[d] - BREAK;
      if (stay > 0 && stay >= jump) k = d;
      else if (jump > 0) k = at[d];
      else k = -1;
    }
  }
  const line = tok.map((t) => (t >= 0 ? tk[t].line : -1));
  const lenOf = (li: number) => tk.filter((x) => x.line === li).length;
  let i = 0;
  while (i < n) {
    if (line[i] >= 0) { i++; continue; }
    let k = i;
    while (k < n && tok[k] < 0) k++;
    const p = i - 1, nx = k < n ? k : -1;
    const Lp = p >= 0 ? line[p] : -1, Ln = nx >= 0 ? line[nx] : -1;
    for (let u = i; u < k; u++) {
      let L = -1;
      if (Lp >= 0 && Lp === Ln) L = Lp;
      else if (Lp >= 0 && Ln >= 0) {
        if (tk[tok[p]].pos === lenOf(Lp) - 1) L = Ln;
        else if (tk[tok[nx]].pos === 0) {
          // up to the end of the sentence the line before was in, then the next line
          let endAt = -1;
          for (let x = p; x < k; x++) if (ENDS.test(words[x].text)) { endAt = x; break; }
          L = endAt >= 0 && u > endAt ? Ln : Lp;
        } else L = words[u].start - words[p].end <= words[nx].start - words[u].end ? Lp : Ln;
      } else if (Lp >= 0) L = words[u].start - words[p].end <= 1.5 ? Lp : -1;
      else if (Ln >= 0) L = words[nx].start - words[u].end <= 1.5 ? Ln : -1;
      line[u] = L;
    }
    i = k;
  }
  return { tok, line, toks: tk };
}

// ------------------------------------------------------------------------------------------------ what is heard

interface Sound { t: TimelineTrack; c: TimelineClip; dir?: string; words?: Word[]; off: number; sp: number }
interface Part { snd: Sound; i: number; w: Word; s: number; e: number; chopS: boolean; chopE: boolean; carS?: Sound; carE?: Sound }

function playing(tracks: TimelineTrack[]): { t: TimelineTrack; c: TimelineClip }[] {
  const sp = speechTracks(tracks).filter((t) => !t.muted);
  const solo = tracks.some((t) => t.kind === 'audio' && t.solo && !t.muted);
  return sp.filter((t) => !solo || t.solo).flatMap((t) => t.clips.filter((c) => takeSound(c) && !c.muted && !silentLevel(c)).map((c) => ({ t, c })));
}

function soundsOf(tracks: TimelineTrack[], fps: number, wordsOf: WordsOf): Sound[] {
  const cut = { fps, tracks };
  return playing(tracks).map(({ t, c }) => {
    const sp = speedOf(c);
    for (const d of wordDirsOf(cut, t, c)) {
      const w = wordsOf(d);
      if (w && w.length) return { t, c, dir: d, words: w, off: offOf(c), sp };
    }
    return { t, c, off: offOf(c), sp };
  });
}


function partsOf(sounds: Sound[], fps: number): Part[] {
  const out: Part[] = [];
  for (const s of sounds) {
    if (!s.words) continue;
    const c = s.c, sp = s.sp, oneS = sp / fps, clearS = (CLEAR_FRAMES / fps) * sp;
    // another playing clip of the same take that goes on from this one's edge on the film's clock (at any speed)
    const twins = sounds.filter((o) => o !== s && o.dir === s.dir && o.words);
    const goesOn = (o: Sound, t: number, film: number) => Math.abs(filmOf(o.c, t) - film) * fps <= 1.5;
    s.words.forEach((w, i) => {
      const a = Math.max(w.start, c.in), b = Math.min(w.end, c.out);
      if (b - a <= 0 || (b - a <= oneS && (w.start < c.in || w.end > c.out))) return;   // grazed: a frame or less of it inside
      const chopE = w.end > c.out - clearS;
      const chopS = w.start < c.in + clearS && w.start < c.in;          // a word starting at or after the in point is whole
      const carE = chopE ? twins.find((o) => o.c.in <= c.out + o.sp / (2 * fps) && o.c.out >= Math.min(w.end, c.out + o.sp / fps) && goesOn(o, c.out, clipEnd(c))) : undefined;
      const carS = chopS ? twins.find((o) => o.c.out >= c.in - o.sp / (2 * fps) && o.c.in <= Math.max(w.start, c.in - o.sp / fps) && goesOn(o, c.in, c.at)) : undefined;
      out.push({ snd: s, i, w, s: filmOf(c, a), e: filmOf(c, b), chopS, chopE, carS, carE });
    });
  }
  return out;
}

/** Every word heard, one entry a word (the parts of one word played on one clock by several clips joined). */
function heardOf(parts: Part[], fps: number): HeardWord[] {
  const used = new Set<Part>();
  const out: HeardWord[] = [];
  const sorted = [...parts].sort((a, b) => a.s - b.s);
  for (const p of sorted) {
    if (used.has(p)) continue;
    // the parts of one word that touch or overlap in the film (one clock, or the take going on at another speed)
    const group: Part[] = [p];
    for (const x of sorted) if (x !== p && !used.has(x) && x.i === p.i && x.snd.dir === p.snd.dir && group.some((g) => x.s <= g.e + 1.5 / fps && x.e >= g.s - 1.5 / fps)) group.push(x);
    group.forEach((x) => used.add(x));
    const s = Math.min(...group.map((x) => x.s)), e = Math.max(...group.map((x) => x.e));
    // chopped where the earliest part starts inside the word (or latest ends inside it) and no part carries it on
    const first = group.reduce((a, b) => (b.s < a.s ? b : a)), last = group.reduce((a, b) => (b.e > a.e ? b : a));
    const cs = first.chopS && !first.carS, ce = last.chopE && !last.carE;
    const prim = p.snd;
    out.push({
      text: p.w.text, s, e, ws: p.w.start, we: p.w.end, track: prim.t.id, clip: prim.c.id,
      ...(group.length > 1 ? { also: group.filter((x) => x !== p).map((x) => ({ track: x.snd.t.id, clip: x.snd.c.id })) } : {}),
      dir: prim.dir!, i: p.i, take: takeName(prim.c), off: prim.off,
      ...(cs || ce ? { chopped: cs && ce ? 'both' as const : cs ? 'start' as const : 'end' as const } : {}),
      ...(ce ? { edge: clipEnd(last.snd.c) } : {}), ...(cs ? { edgeStart: first.snd.c.at } : {}),
    });
  }
  return out.sort((a, b) => a.s - b.s || a.e - b.e);
}

// ------------------------------------------------------------------------------------------------ the lane

interface Lane { t: TimelineTrack; c: TimelineClip; scene?: string; dir?: string; seg: number }

function laneOf(tracks: TimelineTrack[], fps: number, wordsOf: WordsOf): Lane[] {
  const main = mainTrack(tracks);
  if (!main) return [];
  const one = 1 / fps;
  const mainClips = main.clips.filter(takeSound);
  const covered = (at: number) => mainClips.some((m) => m.at <= at + one && clipEnd(m) > at + one);
  const extra = speechTracks(tracks).filter((t) => t !== main && !t.cleanedFrom)
    .flatMap((t) => t.clips.filter((c) => takeSound(c) && !covered(c.at)).map((c) => ({ t, c })));
  const cut = { fps, tracks };
  const dirOf = (t: TimelineTrack, c: TimelineClip) => wordDirsOf(cut, t, c).find((d) => wordsOf(d)?.length) ?? wordDirsOf(cut, t, c)[0];
  const lane = [...mainClips.map((c) => ({ t: main, c })), ...extra]
    .sort((a, b) => a.c.at - b.c.at || clipEnd(a.c) - clipEnd(b.c))
    .map(({ t, c }) => ({ t, c, scene: sceneOfClip(c), dir: dirOf(t, c), seg: 0 }));
  let seg = 0;
  lane.forEach((l, k) => { if (k > 0 && !runsOn(lane[k - 1], l, fps)) seg++; l.seg = seg; });
  return lane;
}

/** The take runs on from a to b: the same take, b starts where a stopped in the file and in the film. */
function runsOn(a: Lane, b: Lane, fps: number): boolean {
  const same = (a.dir && a.dir === b.dir) || (!!a.c.src && fileOf(a.c) === fileOf(b.c));
  if (!same) return false;
  // a change of speed at the edge still runs on: the file and the film both go on from where they were
  const sp = Math.max(speedOf(a.c), speedOf(b.c));
  return Math.abs(b.c.in - a.c.out) * fps <= sp + 1e-6 && Math.abs(b.c.at - clipEnd(a.c)) * fps <= 1 + 1e-6;
}

// ------------------------------------------------------------------------------------------------ the check

/** The scenes of the cut in the order their first lane clip plays. */
export function scenesOf(tracks: TimelineTrack[], fps: number, wordsOf: WordsOf): string[] {
  const s: string[] = [];
  for (const l of laneOf(tracks, fps, wordsOf)) if (l.scene && !s.includes(l.scene)) s.push(l.scene);
  return s;
}

export function checkFilmJoins(input: JoinInput): SceneJoins[] {
  return scenesOf(input.tracks, input.fps, input.wordsOf).map((s) => checkSceneJoins(input, s));
}

/** Whether a speaker is among a shot's `in_frame` tags (LIL_JIMMY_JIM_JAM is "LIL JIMMY JIM-JAM"); speakers: everyone who has a line, to tell two alike apart. */
export const inShot = (who: string, tags: string[], speakers: string[]): boolean => tags.some((x) => spelt(findPerson(x, speakers, (n) => n) ?? x) === spelt(who));

export function checkSceneJoins(input: JoinInput, scene: string): SceneJoins {
  const { fps, tracks, wordsOf } = input;
  const one = 1 / fps;
  const lane = laneOf(tracks, fps, wordsOf);
  const mine = lane.map((l, k) => ({ l, k })).filter((x) => x.l.scene === scene);
  const empty: SceneJoins = { scene, from: 0, to: 0, lane: [], heard: [], joins: [], unheard: [], noWords: [] };
  if (!mine.length) return empty;
  const from = Math.min(...mine.map((x) => x.l.c.at)), to = Math.max(...mine.map((x) => clipEnd(x.l.c)));

  const sounds = soundsOf(tracks, fps, wordsOf);
  const all = heardOf(partsOf(sounds, fps), fps);
  const heard = all.filter((h) => h.e > from + one && h.s < to - one);

  // the lines: each take matched to its own scene's lines and those its pieces are filed in, in script order
  const sceneOrder = [...new Set(input.lines.map((l) => l.scene))];
  const aligned = new Map<string, { a: Aligned; lines: ScriptLine[] }>();
  const alignedOf = (dir: string) => {
    let x = aligned.get(dir);
    if (x) return x;
    const own = sceneOfDir(dir);
    const want = new Set([...(own ? [own] : []), ...(input.scenesOfTake?.(dir) ?? [])]);
    if (!want.size) want.add(scene);
    const ls = sceneOrder.filter((s) => want.has(s)).flatMap((s) => input.lines.filter((l) => l.scene === s));
    x = { a: alignWords(wordsOf(dir) ?? [], ls), lines: ls };
    aligned.set(dir, x);
    return x;
  };
  const lineId = (l: ScriptLine) => `${l.scene}:${l.n}`;
  const ref = (l: ScriptLine): LineRef => ({ id: lineId(l), scene: l.scene, n: l.n, ...(l.who ? { who: l.who } : {}), text: l.text });
  const posOf = new Map<HeardWord, { line: ScriptLine; pos: number } | undefined>();
  for (const h of heard) {
    const x = alignedOf(h.dir);
    const li = x.a.line[h.i];
    if (li >= 0) h.line = lineId(x.lines[li]);
    const t = x.a.tok[h.i];
    posOf.set(h, t >= 0 ? { line: x.lines[x.a.toks[t].line], pos: x.a.toks[t].pos } : undefined);
  }
  const sceneLines = input.lines.filter((l) => l.scene === scene);
  const lineById = new Map(input.lines.map((l) => [lineId(l), l]));

  // the picture on screen at a film second, and the planned shot it shows
  const pics = tracks.filter((t) => t.kind === 'video' && !t.muted).reverse();
  const shotAtFilm = (T: number): { scene: string; shot: string } | undefined => {
    for (const t of pics) {
      const c = t.clips.find((x) => !x.plan && x.src && x.at <= T + 1e-6 && clipEnd(x) > T + 1e-6);
      if (!c) continue;
      const src = c.in + (T - c.at) * speedOf(c);
      return input.shotAt?.(c, src) ?? (c.shot !== undefined && sceneOfClip(c) ? { scene: sceneOfClip(c)!, shot: String(c.shot) } : undefined);
    }
    return undefined;
  };
  for (const h of heard) { const s = shotAtFilm((h.s + h.e) / 2); if (s) h.shot = `${s.scene}:${s.shot}`; }
  const speakers = [...new Set(input.lines.flatMap((l) => (l.who ? [l.who] : [])))];
  const onScreen = (who: string | undefined, hs: HeardWord[]): boolean | undefined => {
    if (!who || !input.inFrame) return undefined;
    let any = false;
    for (const h of hs) {
      if (!h.shot) continue;
      const [sc, sh] = h.shot.split(':');
      const f = input.inFrame(sc, sh);
      if (!f) continue;
      any = true;
      if (inShot(who, f, speakers)) return true;
    }
    return any ? false : undefined;
  };

  const info = (l: Lane): LaneInfo => {
    const s = shotAtFilm(l.c.at + Math.min(0.05, (clipEnd(l.c) - l.c.at) / 2));
    return { track: l.t.id, clip: l.c.id, take: takeName(l.c), ...(l.dir ? { dir: l.dir } : {}), in: l.c.in, out: l.c.out, at: l.c.at, end: clipEnd(l.c), ...(s ? { shot: `${s.scene}:${s.shot}` } : {}), ...(l.c.muted ? { muted: true } : {}) };
  };

  // which side of a join a heard word is on: on the clock of the stretch before or after, else by time
  const segClips = (seg: number) => lane.filter((l) => l.seg === seg);
  const onClock = (h: HeardWord, seg: number) => segClips(seg).some((l) => l.dir === h.dir && Math.abs(offOf(l.c) - h.off) * fps <= 1.5);

  const joins: Join[] = [];
  for (let x = 1; x < mine.length; x++) {
    const A = mine[x - 1], B = mine[x];
    if (B.k !== A.k + 1) continue;                                   // another scene's clip between them
    const a = A.l, b = B.l;
    const T0 = Math.min(clipEnd(a.c), b.c.at), T1 = Math.max(clipEnd(a.c), b.c.at);
    const before = info(a), after = info(b);
    const j: Join = { at: r6(T0), to: r6(T1), tc: smpte(T0, fps), before, after, continuous: a.seg === b.seg, result: 'right', problems: [] };
    joins.push(j);
    if (j.continuous) continue;
    const segA = segClips(a.seg), segB = segClips(b.seg);
    const sA = Math.min(...segA.map((l) => l.c.at)), eB = Math.max(...segB.map((l) => clipEnd(l.c)));
    const Tb = b.c.at >= clipEnd(a.c) ? (clipEnd(a.c) + b.c.at) / 2 : b.c.at;
    const near = heard.filter((h) => h.e > sA && h.s < eB);
    const side = (h: HeardWord): 'b' | 'a' => {
      const ca = onClock(h, a.seg), cb = onClock(h, b.seg);
      if (ca && !cb) return 'b';
      if (cb && !ca) return 'a';
      return (h.s + h.e) / 2 < Tb ? 'b' : 'a';
    };
    const bef = near.filter((h) => side(h) === 'b'), aft = near.filter((h) => side(h) === 'a');

    // chopped: a word cut at the join's edges, not carried
    const edgeA = clipEnd(a.c), edgeB = b.c.at;
    for (const h of near) {
      const atEnd = h.edge !== undefined && (h.chopped === 'end' || h.chopped === 'both') && Math.abs(h.edge - edgeA) * fps <= 1;
      const atHead = h.edgeStart !== undefined && (h.chopped === 'start' || h.chopped === 'both') && Math.abs(h.edgeStart - edgeB) * fps <= 1;
      if (!atEnd && !atHead) continue;
      j.problems.push({
        kind: 'chopped', heard: [h],
        words: atEnd ? `${q(h.text)} (${h.take}) is cut by the end of ${h.track} ${h.clip} at ${smpte(edgeA, fps)}, and nothing carries the rest of it` : `${q(h.text)} (${h.take}) is cut by the start of ${h.track} ${h.clip} at ${smpte(edgeB, fps)}, and nothing carries its start`,
        fixes: chopFixes(input, heard, h, atEnd ? 'end' : 'start', alignedOf),
      });
    }
    // twice: a script line heard on both sides at the same places of it, or the same run of two or more words
    const twiceLines = new Set<string>();
    for (const L of sceneLines.concat(input.lines.filter((l) => l.scene !== scene))) {
      const id = lineId(L);
      const pb = bef.filter((h) => posOf.get(h)?.line === L), pa = aft.filter((h) => posOf.get(h)?.line === L);
      if (!pb.length || !pa.length) continue;
      const setB = new Set(pb.map((h) => posOf.get(h)!.pos));
      const both = pa.filter((h) => setB.has(posOf.get(h)!.pos));
      const len = toks(L.text).length;
      if (both.length < Math.min(2, len)) continue;
      const posSet = new Set(both.map((h) => posOf.get(h)!.pos));
      const hb = pb.filter((h) => posSet.has(posOf.get(h)!.pos)), ha = both;
      twiceLines.add(id);
      j.problems.push(twiceProblem(input, heard, L ? ref(L) : undefined, hb, ha, onScreen(L.who, hb), onScreen(L.who, ha), fps));
    }
    const runB = bigrams(bef), runA = bigrams(aft);
    for (const [k, xs] of runA) {
      const ys = runB.get(k);
      if (!ys) continue;
      const pair = xs.find((x) => ys.some((y) => !(posOf.get(x[0]) && posOf.get(y[0]) && posOf.get(x[1]) && posOf.get(y[1])) && x[0].dir + x[0].i !== y[0].dir + y[0].i));
      if (!pair) continue;
      if (pair.some((h) => h.line && twiceLines.has(h.line))) continue;
      const other = ys[0];
      j.problems.push(twiceProblem(input, heard, undefined, other, pair, undefined, undefined, fps));
      break;
    }
    // missing: a line between the last heard before and the first heard after that the scene never lets be heard
    const nB = Math.max(-1, ...bef.map((h) => (h.line ? lineById.get(h.line) : undefined)).filter((l): l is ScriptLine => !!l && l.scene === scene).map((l) => l.n));
    const nA = Math.min(Infinity, ...aft.map((h) => (h.line ? lineById.get(h.line) : undefined)).filter((l): l is ScriptLine => !!l && l.scene === scene).map((l) => l.n));
    if (nB >= 1 && Number.isFinite(nA) && nA > nB + 1) {
      for (const L of sceneLines.filter((l) => l.n > nB && l.n < nA && l.who)) {
        if (heardShare(L, heard, posOf) >= 0.5) continue;
        j.problems.push({ kind: 'missing', line: ref(L), words: `${L.who ? `${L.who}'s ` : ''}line ${L.n}, ${q(L.text)}, belongs between ${q(lastText(bef))} and ${q(firstText(aft))} and is not heard in the scene`, fixes: missingFixes(input, heard, L, bef, aft, T0, fps) });
      }
    }
    j.problems.sort((p, r) => RESULT_ORDER.indexOf(p.kind) - RESULT_ORDER.indexOf(r.kind));
  }

  // overlap: two different stretches of speech heard at once, each put with the nearest judged join
  const judged = joins.filter((j) => !j.continuous);
  const seen = new Set<string>();
  for (let p = 0; p < heard.length; p++) {
    for (let r = p + 1; r < heard.length && heard[r].s < heard[p].e; r++) {
      const x = heard[p], y = heard[r];
      const ov = Math.min(x.e, y.e) - Math.max(x.s, y.s);
      if (ov * fps <= 1) continue;
      if (x.dir === y.dir && Math.abs(x.off - y.off) * fps <= 1.5) continue;      // one take on one clock
      const key = [x.track, x.clip, y.track, y.clip].join('|');
      if (seen.has(key)) continue;
      seen.add(key);
      const T = Math.max(x.s, y.s);
      const j = judged.slice().sort((u, v) => dist(T, u) - dist(T, v))[0];
      if (!j) continue;
      const xs = heard.filter((h) => h.clip === x.clip && h.track === x.track && h.e > y.s - one && h.s < lastEnd(heard, y) + one);
      const ys = heard.filter((h) => h.clip === y.clip && h.track === y.track && h.e > x.s - one && h.s < lastEnd(heard, x) + one);
      j.problems.push({
        kind: 'overlap', heard: [...xs, ...ys],
        words: `${q(textOf(xs))} (${x.take}, ${x.track} ${x.clip}) and ${q(textOf(ys))} (${y.take}, ${y.track} ${y.clip}) are heard at the same time at ${smpte(T, fps)}`,
        fixes: overlapFixes(input, heard, lane, x, y, xs, ys, fps),
      });
      j.problems.sort((u, v) => RESULT_ORDER.indexOf(u.kind) - RESULT_ORDER.indexOf(v.kind));
    }
  }
  for (const j of joins) {
    const first = j.problems[0];
    j.result = first ? first.kind : 'right';
    if (!j.continuous && !first) {
      // a word of the take before that runs across the join's edge on another clip: carried, said so
      const edge = j.before.end;
      const carried = heard.filter((h) => h.also && h.dir === j.before.dir && h.s < edge - one && h.e > edge + one);
      if (carried.length) j.note = carried.map((h) => `${q(h.text)} runs past ${j.before.track} ${j.before.clip}'s end, carried by ${[{ track: h.track, clip: h.clip }, ...h.also!].filter((o) => o.clip !== j.before.clip).map((o) => `${o.track} ${o.clip}`).join(', ')}`).join('; ');
    }
  }

  const unheard = sceneLines.filter((l) => l.who && heardShare(l, heard, posOf) < 0.5).map(ref);
  const noWords = sounds.filter((s) => !s.words && sceneOfClip(s.c) === scene).map((s) => ({ track: s.t.id, clip: s.c.id, take: takeName(s.c) }));
  return { scene, from: r6(from), to: r6(to), lane: mine.map((x) => info(x.l)), heard, joins, unheard, noWords };
}

const dist = (T: number, j: Join) => (T < j.at ? j.at - T : T > j.to ? T - j.to : 0);
const textOf = (hs: HeardWord[]) => hs.map((h) => h.text).join(' ');
const lastText = (hs: HeardWord[]) => hs.slice(-3).map((h) => h.text).join(' ');
const firstText = (hs: HeardWord[]) => hs.slice(0, 3).map((h) => h.text).join(' ');
const lastEnd = (heard: HeardWord[], h: HeardWord) => Math.max(h.e, ...heard.filter((x) => x.clip === h.clip && x.track === h.track && x.s < h.e + 0.8 && x.s >= h.s).map((x) => x.e));

function heardShare(L: ScriptLine, heard: HeardWord[], posOf: Map<HeardWord, { line: ScriptLine; pos: number } | undefined>): number {
  const n = toks(L.text).length;
  if (!n) return 1;
  const got = new Set(heard.map((h) => posOf.get(h)).filter((p) => p && p.line === L).map((p) => p!.pos));
  return got.size / n;
}

/** Runs of two words heard one after the other (from one clip's take, under 1 s apart), by their loose text. */
function bigrams(hs: HeardWord[]): Map<string, [HeardWord, HeardWord][]> {
  const m = new Map<string, [HeardWord, HeardWord][]>();
  const s = [...hs].sort((a, b) => a.s - b.s);
  for (let k = 1; k < s.length; k++) {
    const a = s[k - 1], b = s[k];
    if (a.dir !== b.dir || b.i !== a.i + 1 || b.s - a.e > 1) continue;
    const key = `${norm(a.text)} ${norm(b.text)}`;
    if (key.trim().split(' ').some((x) => !x)) continue;
    m.set(key, [...(m.get(key) ?? []), [a, b]]);
  }
  return m;
}

// ------------------------------------------------------------------------------------------------ the fixes

/** The picture clip linked to a sound clip: by `link`, else the one in the same place reading the same file. */
function partnerOf(tracks: TimelineTrack[], c: TimelineClip): { track: string; clip: string } | undefined {
  for (const t of tracks) {
    if (t.kind !== 'video') continue;
    const p = t.clips.find((x) => (c.link && x.link === c.link) || (!c.unlinked && !x.unlinked && fileOf(x) === fileOf(c) && Math.abs(x.at - c.at) < 1e-3 && Math.abs(x.in - c.in) < 1e-3 && Math.abs(x.out - c.out) < 1e-3));
    if (p) return { track: t.id, clip: p.id };
  }
  return undefined;
}
const findClip = (tracks: TimelineTrack[], track: string, clip: string) => tracks.find((t) => t.id === track)?.clips.find((c) => c.id === clip);
const unlinkTo = (tracks: TimelineTrack[], track: string, c: TimelineClip): Change[] => {
  if (c.unlinked) return [];
  const p = partnerOf(tracks, c);
  return p ? [{ op: 'set', track, clip: c.id, set: { unlinked: true } }, { op: 'set', track: p.track, clip: p.clip, set: { unlinked: true } }] : [];
};

/** Heard words (other than `except`'s take on its clock) inside [s, e) of film time. */
function spokenIn(heard: HeardWord[], s: number, e: number, fps: number, except?: { dir: string; off: number }): HeardWord[] {
  return heard.filter((h) => h.e > s + 1 / fps && h.s < e - 1 / fps && !(except && h.dir === except.dir && Math.abs(h.off - except.off) * fps <= 1.5));
}

/** A free sound track beside the main dialogue track for [s, e): "Dialogue 2" (or the next), made when none is free. */
export function sideTrackFor(tracks: TimelineTrack[], s: number, e: number): { id: string; name: string; make?: { after: string } } | undefined {
  const main = mainTrack(tracks);
  if (!main) return undefined;
  const base = /^(.*) \d+$/.exec(main.name)?.[1] ?? main.name;
  const free = (t: TimelineTrack) => !t.locked && !t.muted && !t.clips.some((c) => c.at < e - 1e-6 && clipEnd(c) > s + 1e-6);
  for (let n = 2; n < 10; n++) {
    const name = `${base} ${n}`;
    const t = tracks.find((x) => x.kind === 'audio' && x.name === name);
    if (!t) {
      const num = Math.max(0, ...tracks.filter((x) => /^A\d+$/.test(x.id)).map((x) => Number(x.id.slice(1)))) + 1;
      return { id: `A${num}`, name, make: { after: main.id } };
    }
    if (free(t)) return { id: t.id, name };
  }
  return undefined;
}
function freeId(tracks: TimelineTrack[], want: string): string {
  const used = new Set(tracks.flatMap((t) => t.clips.map((c) => c.id)));
  if (!used.has(want)) return want;
  for (let k = 2; ; k++) if (!used.has(`${want}${k}`)) return `${want}${k}`;
}
function addOn(tracks: TimelineTrack[], s: number, e: number, clip: TimelineClip): Change | undefined {
  const t = sideTrackFor(tracks, s, e);
  if (!t) return undefined;
  return { op: 'add', track: t.id, ...(t.make ? { newTrack: { id: t.id, name: t.name, after: t.make.after } } : {}), clip };
}
const copyOf = (c: TimelineClip, over: Partial<TimelineClip>): TimelineClip => ({
  id: over.id ?? c.id, src: c.src, in: 0, out: 0, at: 0,
  ...(c.speed && c.speed !== 1 ? { speed: c.speed } : {}), ...(c.gain !== undefined ? { gain: c.gain } : {}),
  ...(c.takeRef ? { takeRef: c.takeRef } : {}), ...(c.madeFrom ? { madeFrom: c.madeFrom } : {}),
  ...over,
});

/** The take's words of the line a word belongs to, from that word to its end (`end`) or from its start to it (`start`). */
function lineRun(input: JoinInput, dir: string, i: number, to: 'end' | 'start', alignedOf: (d: string) => { a: Aligned }): Word[] {
  const ws = input.wordsOf(dir) ?? [];
  const li = alignedOf(dir).a.line;
  const L = li[i];
  const out: Word[] = [ws[i]];
  if (to === 'end') for (let k = i + 1; k < ws.length && (L >= 0 ? li[k] === L : !ENDS.test(ws[k - 1].text)) && ws[k].start - ws[k - 1].end <= 1.2; k++) out.push(ws[k]);
  else for (let k = i - 1; k >= 0 && (L >= 0 ? li[k] === L : !ENDS.test(ws[k].text)) && ws[k + 1].start - ws[k].end <= 1.2; k--) out.unshift(ws[k]);
  return out;
}

function chopFixes(input: JoinInput, heard: HeardWord[], h: HeardWord, where: 'end' | 'start', alignedOf: (d: string) => { a: Aligned }): Fix[] {
  const { tracks, fps } = input;
  const c = findClip(tracks, h.track, h.clip);
  if (!c) return [];
  const sp = speedOf(c), pad = (CARRY_PAD_FRAMES / fps) * sp;
  const ws = input.wordsOf(h.dir) ?? [];
  const fixes: Fix[] = [];
  if (where === 'end') {
    const run = lineRun(input, h.dir, h.i, 'end', alignedOf);
    const last = run[run.length - 1];
    const next = ws[ws.indexOf(last) + 1];
    const out = r6(Math.min(last.end + pad, next ? Math.max(last.end, next.start - sp / fps) : last.end + pad));
    const s = clipEnd(c), e = filmOf(c, out);
    const said = spokenIn(heard, s, e, fps, { dir: h.dir, off: offOf(c) });
    const words = run.map((w) => w.text).join(' ');
    const clip = copyOf(c, { id: freeId(tracks, `${c.id}-carry`), in: r6(c.out), out, at: r6(s), label: `${takeName(c)} (the end of ${q(words)})`, fadeOut: r6(Math.min(pad / sp, (out - c.out) / sp)) });
    const add = addOn(tracks, s, e, clip);
    fixes.push({
      label: `Carry the end of ${q(words)} from ${takeName(c)} on ${add ? (add.track) : 'a second dialogue track'} over the next clip (to ${smpte(e, fps)})`,
      safe: !said.length && !!add,
      ...(said.length ? { why: `${q(textOf(said.slice(0, 4)))} (${said[0].take}) is heard there from ${smpte(said[0].s, fps)}` } : !add ? { why: 'no free dialogue track beside the main one' } : {}),
      preferred: !said.length && !!add,
      changes: add ? [add] : [],
    });
    const prev = ws[h.i - 1];
    const cutAt = r6(Math.max(prev ? prev.end + sp / (2 * fps) : c.in, h.ws - sp / (2 * fps)));
    if (cutAt > c.in) fixes.push({
      label: `End ${h.track} ${h.clip}'s sound before ${q(h.text)} (the word is not heard)`,
      safe: true, loses: [h.text],
      changes: dedupe([...unlinkTo(tracks, h.track, c), { op: 'set', track: h.track, clip: c.id, set: { out: cutAt } }]),
    });
  } else {
    const run = lineRun(input, h.dir, h.i, 'start', alignedOf);
    const first = run[0];
    const prev = ws[ws.indexOf(first) - 1];
    const nin = r6(Math.max(0, first.start - pad, prev ? Math.min(first.start, prev.end + sp / fps) : 0));
    const s = filmOf(c, nin), e = c.at;
    const said = spokenIn(heard, s, e, fps, { dir: h.dir, off: offOf(c) });
    const words = run.map((w) => w.text).join(' ');
    const clip = copyOf(c, { id: freeId(tracks, `${c.id}-lead`), in: nin, out: r6(c.in), at: r6(s), label: `${takeName(c)} (the start of ${q(words)})`, fadeIn: r6(Math.min(pad / sp, (c.in - nin) / sp)) });
    const add = addOn(tracks, s, e, clip);
    fixes.push({
      label: `Lay the start of ${q(words)} from ${takeName(c)} on ${add ? add.track : 'a second dialogue track'} before the clip (from ${smpte(s, fps)})`,
      safe: !said.length && !!add && s >= 0,
      ...(said.length ? { why: `${q(textOf(said.slice(0, 4)))} (${said[0].take}) is heard there from ${smpte(said[0].s, fps)}` } : !add ? { why: 'no free dialogue track beside the main one' } : {}),
      preferred: !said.length && !!add,
      changes: add ? [add] : [],
    });
    const nx = ws[h.i + 1];
    const cutAt = r6(Math.min(nx ? nx.start - sp / (2 * fps) : c.out, h.we + sp / (2 * fps)));
    if (cutAt < c.out) fixes.push({
      label: `Start ${h.track} ${h.clip}'s sound after ${q(h.text)} (the word is not heard)`,
      safe: true, loses: [h.text],
      changes: dedupe([...unlinkTo(tracks, h.track, c), { op: 'set', track: h.track, clip: c.id, set: { in: cutAt, at: r6(filmOf(c, cutAt)) } }]),
    });
  }
  return fixes;
}

/** Take a run of heard words out of their clip(s): the clip's edge moved past them when they are at its start or end,
 *  the clip muted when they are all it lets be heard; else not safe (they sit inside it). */
function silence(input: JoinInput, heard: HeardWord[], hs: HeardWord[], keepLabel: string, dropLabel: string): Fix {
  const { tracks, fps } = input;
  const targets = new Map<string, { track: string; clip: string }>();
  for (const h of hs) for (const o of [{ track: h.track, clip: h.clip }, ...(h.also ?? [])]) targets.set(`${o.track}|${o.clip}`, o);
  const changes: Change[] = [];
  const loses = new Set<string>();
  let why: string | undefined;
  const set = new Set(hs);
  for (const { track, clip } of targets.values()) {
    const c = findClip(tracks, track, clip);
    if (!c) continue;
    const sp = speedOf(c);
    const mineH = heard.filter((h) => (h.track === track && h.clip === clip) || h.also?.some((o) => o.track === track && o.clip === clip)).sort((a, b) => a.ws - b.ws);
    const idx = mineH.map((h, k) => (set.has(h) ? k : -1)).filter((k) => k >= 0);
    if (!idx.length) continue;
    const lo = idx[0], hi = idx[idx.length - 1];
    if (lo === 0 && hi === mineH.length - 1) { changes.push({ op: 'set', track, clip, set: { muted: true } }); continue; }
    const ws = input.wordsOf(mineH[0].dir) ?? [];
    if (lo === 0) {
      const last = mineH[hi], nx = ws[last.i + 1];
      const nin = r6(Math.min(nx ? nx.start - sp / fps : c.out, last.we + (2 * sp) / fps));
      changes.push(...unlinkTo(tracks, track, c), { op: 'set', track, clip, set: { in: nin, at: r6(filmOf(c, nin)) } });
      for (let k = lo; k <= hi; k++) if (!set.has(mineH[k])) loses.add(mineH[k].text);
    } else if (hi === mineH.length - 1) {
      const first = mineH[lo], pv = ws[first.i - 1];
      const nout = r6(Math.max(pv ? pv.end + sp / fps : c.in, first.ws - sp / (2 * fps)));
      changes.push(...unlinkTo(tracks, track, c), { op: 'set', track, clip, set: { out: nout } });
      for (let k = lo; k <= hi; k++) if (!set.has(mineH[k])) loses.add(mineH[k].text);
    } else why = `the words sit inside ${track} ${clip}, with ${q(mineH[lo - 1].text)} before and ${q(mineH[hi + 1].text)} after them: split the clip there first`;
  }
  return { label: `${keepLabel}; ${dropLabel}`, safe: !why && changes.length > 0, ...(why ? { why } : {}), ...(loses.size ? { loses: [...loses] } : {}), changes: why ? [] : dedupe(changes) };
}
/** The changes with every `set` of one clip folded into one. */
function dedupe(cs: Change[]): Change[] {
  const out: Change[] = [];
  for (const c of cs) {
    const had = c.op === 'set' ? out.find((d): d is Extract<Change, { op: 'set' }> => d.op === 'set' && d.track === c.track && d.clip === c.clip) : undefined;
    if (had && c.op === 'set') had.set = { ...had.set, ...c.set };
    else out.push(c.op === 'set' ? { ...c, set: { ...c.set } } : c);
  }
  return out;
}

function twiceProblem(input: JoinInput, heard: HeardWord[], L: LineRef | undefined, hb: HeardWord[], ha: HeardWord[], scrB: boolean | undefined, scrA: boolean | undefined, fps: number): Problem {
  const tb = textOf(hb), ta = textOf(ha);
  const who = L?.who;
  const keepB = silence(input, heard, ha, `Keep ${hb[0].take}'s ${q(tb)}${scrB ? ` (${who} on screen)` : ''}`, `silence ${ha[0].take}'s ${q(ta)} after the join`);
  const keepA = silence(input, heard, hb, `Keep ${ha[0].take}'s ${q(ta)}${scrA ? ` (${who} on screen)` : ''}`, `silence ${hb[0].take}'s ${q(tb)} before the join`);
  // the speaker on screen keeps their words; else the first stays
  const preferA = scrA === true && scrB !== true;
  (preferA ? keepA : keepB).preferred = true;
  return {
    kind: 'twice', heard: [...hb, ...ha], ...(L ? { line: L } : {}),
    words: `${L ? `${who ? `${who}'s ` : ''}line ${L.n} ` : 'the words '}${q(ta)} is heard twice: at ${smpte(hb[0].s, fps)} (${hb[0].take}) and at ${smpte(ha[0].s, fps)} (${ha[0].take})`,
    fixes: preferA ? [keepA, keepB] : [keepB, keepA],
  };
}

function missingFixes(input: JoinInput, heard: HeardWord[], L: ScriptLine, bef: HeardWord[], aft: HeardWord[], T0: number, fps: number): Fix[] {
  const out: Fix[] = [];
  const lineLen = toks(L.text).length;
  const startAfter = Math.max(T0, ...bef.map((h) => h.e)) + 4 / fps;
  const endBefore = Math.min(...aft.map((h) => h.s), Infinity) - 2 / fps;
  for (const tk of input.takes ?? []) {
    const ws = input.wordsOf(tk.dir);
    if (!ws?.length) continue;
    const a = alignWords(ws, [L]);
    const idx = a.tok.map((t, k) => (t >= 0 ? k : -1)).filter((k) => k >= 0);
    if (idx.length / Math.max(1, lineLen) < 0.6) continue;
    const i0 = idx[0], i1 = idx[idx.length - 1];
    const pad = CARRY_PAD_FRAMES / fps;
    const pv = ws[i0 - 1], nx = ws[i1 + 1];
    const tin = r6(Math.max(0, ws[i0].start - pad, pv ? pv.end + 1 / fps : 0));
    const tout = r6(Math.min(ws[i1].end + pad, nx ? nx.start - 1 / fps : ws[i1].end + pad));
    const d = tout - tin;
    const at = r6(Math.max(T0, startAfter));
    const said = spokenIn(heard, at, at + d, fps);
    const room = endBefore - at;
    const clipLike: TimelineClip = { id: '', src: tk.src, in: tin, out: tout, at, ...(tk.takeRef ? { takeRef: tk.takeRef } : {}) };
    const tracks = input.tracks;
    const add = addOn(tracks, at, at + d, { ...clipLike, id: freeId(tracks, `line-${L.scene}-${L.n}`), label: `${tk.label ?? tk.dir} (${q(L.text)})`, fadeIn: r6(pad), fadeOut: r6(pad) });
    const safe = !said.length && room >= d && !!add;
    out.push({
      label: `Lay ${q(ws.slice(i0, i1 + 1).map((w) => w.text).join(' '))} from ${tk.label ?? tk.dir} (${tin.toFixed(2)}–${tout.toFixed(2)} of the take) at ${smpte(at, fps)}${add ? ` on ${add.track}` : ''}`,
      safe,
      ...(!safe ? { why: said.length ? `${q(textOf(said.slice(0, 4)))} (${said[0].take}) is heard there from ${smpte(said[0].s, fps)}` : room < d ? `it needs ${d.toFixed(2)} s and there are ${Math.max(0, room).toFixed(2)} s before the next words (the picture and the clips after it would have to move)` : 'no free dialogue track beside the main one' } : {}),
      changes: add ? [add] : [],
    });
  }
  const best = out.find((f) => f.safe);
  if (best) best.preferred = true;
  return out;
}

function overlapFixes(input: JoinInput, heard: HeardWord[], lane: Lane[], x: HeardWord, y: HeardWord, xs: HeardWord[], ys: HeardWord[], fps: number): Fix[] {
  const tracks = input.tracks;
  const fixes: Fix[] = [];
  const all = (h: HeardWord) => heard.filter((k) => k.track === h.track && k.clip === h.clip);
  const muteOf = (h: HeardWord, hs: HeardWord[]): Fix => {
    const rest = all(h).filter((k) => !hs.includes(k));
    return {
      label: `Silence ${h.take}'s ${q(textOf(hs))} (${h.track} ${h.clip})`,
      safe: rest.length === 0, ...(rest.length ? { why: `muting ${h.track} ${h.clip} also takes out ${q(textOf(rest.slice(0, 6)))}` } : {}),
      ...(rest.length ? { loses: rest.map((k) => k.text) } : {}),
      changes: [{ op: 'set', track: h.track, clip: h.clip, set: { muted: true } }],
    };
  };
  const sx = silence(input, heard, xs, `Keep ${y.take}'s ${q(textOf(ys))}`, `silence ${x.take}'s ${q(textOf(xs))}`);
  const sy = silence(input, heard, ys, `Keep ${x.take}'s ${q(textOf(xs))}`, `silence ${y.take}'s ${q(textOf(ys))}`);
  fixes.push(sy.safe ? sy : muteOf(y, ys), sx.safe ? sx : muteOf(x, xs));
  // move the laid sound (the one not on the dialogue lane, else the later) to the next silence
  const inLane = (h: HeardWord) => lane.some((l) => l.t.id === h.track && l.c.id === h.clip);
  const mv = !inLane(y) ? y : !inLane(x) ? x : y;
  const c = findClip(tracks, mv.track, mv.clip);
  if (c) {
    const mine = all(mv);
    const others = heard.filter((k) => !mine.includes(k));
    let shift = 0;
    for (let n = 0; n < 60; n++) {
      const hit = others.find((o) => mine.some((m) => m.e + shift > o.s - 2 / fps && m.s + shift < o.e + 2 / fps));
      if (!hit) break;
      const m = mine.find((mm) => mm.e + shift > hit.s - 2 / fps && mm.s + shift < hit.e + 2 / fps)!;
      shift = hit.e + 3 / fps - m.s;
    }
    const nat = r6(Math.round((c.at + shift) * fps) / fps);
    const end = nat + (clipEnd(c) - c.at);
    const clash = tracks.find((t) => t.id === mv.track)?.clips.some((k) => k.id !== c.id && k.at < end - 1e-6 && clipEnd(k) > nat + 1e-6);
    fixes.push({
      label: `Move ${mv.take}'s ${q(textOf(mine.slice(0, 6)))} (${mv.track} ${mv.clip}) ${(nat - c.at).toFixed(2)} s later, to the next silence (${smpte(nat, fps)})`,
      safe: !clash && nat > c.at, ...(clash ? { why: `another clip of ${mv.track} is there` } : nat <= c.at ? { why: 'no silence after it' } : {}),
      changes: dedupe([...unlinkTo(tracks, mv.track, c), { op: 'set', track: mv.track, clip: c.id, set: { at: nat } }]),
    });
  }
  const best = fixes.find((f) => f.safe);
  if (best) best.preferred = true;
  return fixes;
}

/** A fix applied to a copy of the tracks (for a preview or a test; the cut itself is changed only by a step). */
export function applyFix(tracks: TimelineTrack[], fix: Fix): TimelineTrack[] {
  const out = JSON.parse(JSON.stringify(tracks)) as TimelineTrack[];
  for (const ch of fix.changes) {
    if (ch.op === 'set') {
      const c = out.find((t) => t.id === ch.track)?.clips.find((k) => k.id === ch.clip);
      if (c) Object.assign(c, ch.set);
    } else {
      let t = out.find((x) => x.id === ch.track);
      if (!t && ch.newTrack) {
        t = { id: ch.newTrack.id, kind: 'audio', name: ch.newTrack.name, clips: [] };
        const k = out.findIndex((x) => x.id === ch.newTrack!.after);
        out.splice(k >= 0 ? k + 1 : out.length, 0, t);
      }
      if (t) { t.clips.push(ch.clip); t.clips.sort((a, b) => a.at - b.at); }
    }
  }
  return out;
}

// ------------------------------------------------------------------------------------------------ the words of a take's pieces

export interface PieceWords { k: number; from: number; to: number; words: string; lines: LineRef[] }
/** The words each piece of a take holds (a word by its middle) and the script lines they belong to (the take's words
 *  aligned to `lines`, best first by how many of the piece's words are in it). */
export function pieceWords(pieces: { k: number; from: number; to: number }[], words: Word[], lines: ScriptLine[] = []): PieceWords[] {
  const a = alignWords(words, lines);
  return pieces.map((p) => {
    const idx = words.map((w, i) => ({ w, i })).filter(({ w }) => (w.start + w.end) / 2 >= p.from && (w.start + w.end) / 2 < p.to);
    const count = new Map<number, number>();
    for (const { i } of idx) if (a.line[i] >= 0) count.set(a.line[i], (count.get(a.line[i]) ?? 0) + 1);
    const ls = [...count.entries()].sort((x, y) => x[0] - y[0]).map(([li]) => lines[li]).map((l) => ({ id: `${l.scene}:${l.n}`, scene: l.scene, n: l.n, ...(l.who ? { who: l.who } : {}), text: l.text }));
    return { k: p.k, from: p.from, to: p.to, words: idx.map(({ w }) => w.text).join(' '), lines: ls };
  });
}
