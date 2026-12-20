// Where a subtitle line's word times come from: the dialogue under it in the cut. Pure: given
// the cut and the takes' word times (stt.json, read by cut-check-files.ts), it finds the words heard in each stretch
// (the dialogue in use: the dialogue tracks' clips that play, a cleaned clip reading its take's words), puts them on
// the cut's clock (in, out, speed, a line over several clips), and aligns them to each line's own words, tolerant of
// punctuation, case and small differences of transcription; a word of the line the speech-to-text did not give takes a
// time between its neighbours. scripts/caption-words.ts prints it and, on --write, sends it as one drop.
import type { LineWord, TimelineClip, TimelineTrack } from '../types';
import { dialogueTrackIds } from '@/components/edit/cleaned';
import { lineTokens, normWord, spread } from '@/components/edit/wordSubs';
import { wordDirsOf, type CutLike, type WordsOf } from './cut-check';

const r6 = (n: number) => Math.round(n * 1e6) / 1e6;
const speedOf = (c: TimelineClip): number => (c.speed && c.speed > 0 ? c.speed : 1);
const filmOf = (c: TimelineClip, t: number): number => c.at + (t - c.in) / speedOf(c);
const clipEnd = (c: TimelineClip): number => c.at + (c.out - c.in) / speedOf(c);

/** A word heard in the cut: from `s` to `e` seconds of the cut, from the clip `clip` on `track`. */
export interface HeardWord { s: number; e: number; text: string; track: string; clip: string }
/** A dialogue clip that plays, and whether its take has word times. */
export interface HeardClip { track: string; clip: string; label?: string; s: number; e: number; timed: boolean }

/** A take's own sound (its takeRef, or a file under generations/): dialogue wherever it is laid, on the Dialogue
 *  tracks or beside them (a take's sound kept on an "Audio" track). */
const takeSound = (c: TimelineClip): boolean => !!c.takeRef || /(^|\/)generations\//.test(c.madeFrom ?? c.src ?? '');

/** The words heard in the cut, in time order, and the dialogue clips that play (with or without word times): every
 *  clip that plays on the dialogue tracks (the cleaned ones in place of their originals), and a take's sound that plays
 *  on another sound track (not a music track). The same word heard twice (one take laid on two tracks over each other)
 *  is kept once. */
export function heardWords(cut: CutLike, wordsOf: WordsOf): { words: HeardWord[]; clips: HeardClip[] } {
  const ids = dialogueTrackIds(cut);
  const words: HeardWord[] = [];
  const clips: HeardClip[] = [];
  for (const t of cut.tracks as TimelineTrack[]) {
    if (t.kind !== 'audio' || t.muted || (!ids.has(t.id) && /music|score/i.test(t.name))) continue;
    for (const c of t.clips) {
      if (!c.src || c.muted || c.plan || !(c.out > c.in) || !(ids.has(t.id) || takeSound(c))) continue;
      let ws: ReturnType<WordsOf>;
      for (const d of wordDirsOf(cut, t, c)) { const w = wordsOf(d); if (w && w.length) { ws = w; break; } }
      clips.push({ track: t.id, clip: c.id, ...(c.label ? { label: c.label } : {}), s: c.at, e: clipEnd(c), timed: !!ws });
      for (const w of ws ?? []) {
        if (!(w.end > c.in && w.start < c.out)) continue;
        words.push({ s: r6(filmOf(c, Math.max(w.start, c.in))), e: r6(filmOf(c, Math.min(w.end, c.out))), text: w.text, track: t.id, clip: c.id });
      }
    }
  }
  words.sort((a, b) => a.s - b.s || a.e - b.e);
  const out: HeardWord[] = [];
  for (const w of words) if (!out.some((x) => x.text === w.text && Math.abs(x.s - w.s) < 0.05)) out.push(w);
  return { words: out, clips };
}

/** Edit distance of two short strings. */
function lev(a: string, b: string): number {
  const d = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    let prev = d[0];
    d[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const tmp = d[j];
      d[j] = Math.min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = tmp;
    }
  }
  return d[b.length];
}

/** How alike two words are, 0 to 1: the same once punctuation and case are dropped is 1; a small difference of spelling
 *  in a longer word ("alright"/"allright") counts in part; short words must be the same. Below 0.6: no match. */
export function likeness(a: string, b: string): number {
  const x = normWord(a), y = normWord(b);
  if (!x || !y) return 0;
  if (x === y) return 1;
  if (Math.min(x.length, y.length) < 3) return 0;
  const s = 1 - lev(x, y) / Math.max(x.length, y.length);
  return s >= 0.6 ? s : 0;
}

/** One line's words matched to the words heard: for each word of the line, the heard word it is (index), or none. */
export function alignWords(tokens: string[], heard: { text: string }[]): { at: (number | undefined)[]; score: number[] } {
  const n = tokens.length, m = heard.length;
  // best[i][j]: the most likeness for tokens from i and heard words from j; moves: skip a token, skip a heard word,
  // 1:1, one token over two heard words ("any way" → "anyway"), two tokens over one heard word
  const best: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  const how: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  const join = (xs: string[]) => xs.join('');
  // a word split or joined ("any way" / "anyway") only when the joined form is near the same: never a short word
  // swallowed by its neighbour ("your daughter" is not "daughter")
  const joined = (a: string, b: string) => { const x = likeness(a, b); return x >= 0.85 ? x : 0; };
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m; j >= 0; j--) {
      let b = best[i + 1][j], h = 1;                                      // the token unmatched
      if (j < m && best[i][j + 1] > b) { b = best[i][j + 1]; h = 2; }      // the heard word skipped
      if (j < m) { const s = likeness(tokens[i], heard[j].text); if (s && s + best[i + 1][j + 1] > b + 1e-9) { b = s + best[i + 1][j + 1]; h = 3; } }
      if (j + 1 < m) { const s = joined(tokens[i], join([heard[j].text, heard[j + 1].text])); if (s && s + best[i + 1][j + 2] > b + 1e-9) { b = s + best[i + 1][j + 2]; h = 4; } }
      if (i + 1 < n && j < m) { const s = joined(join([tokens[i], tokens[i + 1]]), heard[j].text); if (s && 2 * s + best[i + 2][j + 1] > b + 1e-9) { b = 2 * s + best[i + 2][j + 1]; h = 5; } }
      best[i][j] = b; how[i][j] = h;
    }
  }
  const at: (number | undefined)[] = new Array(n).fill(undefined);
  const score: number[] = new Array(n).fill(0);
  for (let i = 0, j = 0; i < n;) {
    const h = how[i][j];
    if (h === 1) i++;
    else if (h === 2) j++;
    else if (h === 3) { at[i] = j; score[i] = likeness(tokens[i], heard[j].text); i++; j++; }
    else if (h === 4) { at[i] = j; score[i] = likeness(tokens[i], heard[j].text + heard[j + 1].text); i++; j += 2; }
    else { const s = likeness(tokens[i] + tokens[i + 1], heard[j].text); at[i] = j; at[i + 1] = j; score[i] = s; score[i + 1] = s; i += 2; j++; }
  }
  return { at, score };
}

/** A line timed (or not): its words to set, how sure (0 to 1: the share of its words found, each by its likeness), the
 *  words of the line not found in what is heard, and, when it could not be timed, why in words. */
export interface LineTiming {
  track: string; id: string; text: string; at: number; len: number;
  words?: LineWord[];
  confidence: number; found: number; total: number;
  missed: string[];
  heard: string;
  why?: string;
}

/** How far around a line its words are looked for: a word may start a little before the line or end after it. */
export const LOOK_BEFORE = 0.4;
export const LOOK_AFTER = 0.3;

/** Times one subtitle line from the words heard around it. Times on whole frames of the cut, in order, inside the line. */
export function timeLine(track: string, c: TimelineClip, fps: number, heard: { words: HeardWord[]; clips: HeardClip[] }): LineTiming {
  const text = c.text ?? '';
  const tokens = lineTokens(text);
  const s0 = c.at, len = c.out - c.in, e0 = s0 + len;
  const near = heard.words.filter((w) => w.e > s0 - LOOK_BEFORE && w.s < e0 + LOOK_AFTER);
  const under = heard.clips.filter((k) => k.e > s0 && k.s < e0);
  const base = { track, id: c.id, text, at: s0, len, total: tokens.length, heard: near.map((w) => w.text).join(' ') };
  const untimed = (why: string): LineTiming => ({ ...base, confidence: 0, found: 0, missed: tokens, why });
  if (!tokens.length) return untimed('the line has no words');
  if (!near.length) {
    if (!under.length) return untimed('no dialogue plays under it');
    const without = under.filter((k) => !k.timed);
    if (without.length) return untimed(`no word times under it: ${[...new Set(without.map((k) => k.label ?? `${k.track} ${k.clip}`))].join(', ')} ${without.length === 1 ? 'has' : 'have'} no stt.json`);
    return untimed('no words are heard under it');
  }
  const { at, score } = alignWords(tokens, near);
  const found = at.filter((x) => x !== undefined).length;
  if (!found) return untimed(`none of its words matches the words heard under it (“${base.heard.slice(0, 80)}”)`);
  const lastF = Math.max(0, Math.round(len * fps) - 1);
  const t = spread(at.map((j) => (j === undefined ? undefined : Math.max(0, near[j].s - s0))));
  let prev = 0;
  const words = tokens.map((w, i) => {
    const f = Math.max(prev, Math.min(lastF, Math.round(t[i] * fps)));
    prev = f;
    return { t: r6(f / fps), text: w };
  });
  const confidence = Math.round((score.reduce((a, b) => a + b, 0) / tokens.length) * 100) / 100;
  return { ...base, words, confidence, found, missed: tokens.filter((_, i) => at[i] === undefined) };
}

/** Every subtitle line of the cut's captions tracks (or the ids asked), timed. */
export function timeLines(cut: CutLike, wordsOf: WordsOf, only?: Set<string>): LineTiming[] {
  const heard = heardWords(cut, wordsOf);
  const out: LineTiming[] = [];
  for (const t of cut.tracks) {
    if (t.kind !== 'captions') continue;
    for (const c of t.clips) {
      if (typeof c.text !== 'string' || c.src || (only && !only.has(c.id))) continue;
      out.push(timeLine(t.id, c, cut.fps, heard));
    }
  }
  return out;
}

/** The cut's tracks with the timed lines' words set (lines at or above `min` confidence), and the captions tracks
 *  that hold them set to `reveal` and `fade` (false takes the field off) when asked. Nothing else changes. */
export function withWords(tracks: TimelineTrack[], timed: LineTiming[], min: number, reveal?: 'line' | 'words', fade?: boolean): { tracks: TimelineTrack[]; set: LineTiming[] } {
  const set = timed.filter((l) => l.words && l.confidence >= min);
  const by = new Map(set.map((l) => [`${l.track}:${l.id}`, l]));
  const touched = new Set([...timed.map((l) => l.track)]);
  const next = tracks.map((t) => {
    if (t.kind !== 'captions') return t;
    const clips = t.clips.map((c) => { const l = by.get(`${t.id}:${c.id}`); return l ? { ...c, words: l.words } : c; });
    const next: TimelineTrack = { ...t, ...(reveal && touched.has(t.id) ? { reveal } : {}), clips };
    if (fade !== undefined && touched.has(t.id)) { if (fade) next.fade = true; else delete next.fade; }
    return next;
  });
  return { tracks: next, set };
}
