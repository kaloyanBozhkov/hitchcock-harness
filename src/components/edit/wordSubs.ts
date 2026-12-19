// Subtitles word by word as spoken: every word stays in its place, never pushed to the side by the next one. A
// subtitle line may carry its words' times,
// `words: [{t, text}]`: `text` a word as drawn (its punctuation with it), `t` the second, from the line's start, at
// which it appears. A captions track with `reveal: "words"` draws such lines word by word: the line is laid out once,
// whole, exactly as it is drawn today, and each word shows in its own final place from its time on; words not yet
// spoken are not drawn. A line without words, or on a track left at "line" (the default), is drawn whole as before.
//
// Pure and shared: the Edit page's player (Subtitles.tsx), the render's caption cards (render.ts → caption-cards.py)
// and the phone's stream (stream-plan.ts) all take their steps from `revealSteps`, the check from `wordsProblems`.
import type { CaptionReveal, LineWord, Timeline, TimelineClip, TimelineTrack } from '@/server/types';

const r6 = (n: number) => Math.round(n * 1e6) / 1e6;
const num = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);

/** The most words a line may carry (a line is two rows; this is far above any). */
export const MAX_WORDS = 200;
/** The reveals a captions track can have; "words-highlight" (the spoken word marked) is left for later. */
export const REVEALS: CaptionReveal[] = ['line', 'words'];

/** The words of a line's text in order, as every drawer splits them: by any space or row break. */
export const lineTokens = (text: string): string[] => text.split(/\s+/).filter(Boolean);

/** A word for matching: lower case, letters and digits only (an apostrophe or a curly quote dropped). */
export const normWord = (w: string): string => w.toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]/g, '');

/** The positions of `b` matched to positions of `a` in order (a longest common subsequence of normalised words). */
export function matchOrder(a: string[], b: string[]): [number, number][] {
  const A = a.map(normWord), B = b.map(normWord);
  const n = A.length, m = B.length;
  const L: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) L[i][j] = A[i] && A[i] === B[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out: [number, number][] = [];
  for (let i = 0, j = 0; i < n && j < m;) {
    if (A[i] && A[i] === B[j]) { out.push([i, j]); i++; j++; }
    else if (L[i + 1][j] >= L[i][j + 1]) i++;
    else j++;
  }
  return out;
}

/**
 * Times for every word of a text from words that carry times (the line's own after its text was changed): a word that
 * still matches, in order, keeps its time; words put in between two kept ones take times spread evenly between them;
 * words put in before the first kept one show with it, after the last kept one with it. Undefined when no word matches.
 */
export function carryTimes(had: LineWord[], tokens: string[]): number[] | undefined {
  const pairs = matchOrder(had.map((w) => w.text), tokens);
  if (!pairs.length) return undefined;
  const t: (number | undefined)[] = new Array(tokens.length).fill(undefined);
  for (const [i, j] of pairs) t[j] = had[i].t;
  return spread(t);
}

/** Fills the gaps of a list of times: between two known times evenly, before the first with it, after the last with it;
 *  then never earlier than the time before. */
export function spread(t: (number | undefined)[]): number[] {
  const out = [...t];
  const known = out.map((x, i) => (x === undefined ? -1 : i)).filter((i) => i >= 0);
  if (!known.length) return out.map(() => 0);
  for (let i = 0; i < known[0]; i++) out[i] = out[known[0]];
  for (let k = 0; k + 1 < known.length; k++) {
    const a = known[k], b = known[k + 1];
    for (let i = a + 1; i < b; i++) out[i] = out[a]! + ((out[b]! - out[a]!) * (i - a)) / (b - a);
  }
  const last = known[known.length - 1];
  for (let i = last + 1; i < out.length; i++) out[i] = out[last];
  let m = 0;
  return out.map((x) => (m = Math.max(m, r6(x!))));
}

/**
 * The time of each word of the line's text, from the line's start, when it has `words`: by place when the words are the
 * text's words (the usual case), else carried over by matching (the text was changed by hand since). Undefined when the
 * line has no words, or none of them matches its text: the line is then drawn whole.
 */
export function tokenTimes(c: Pick<TimelineClip, 'text' | 'words'>): number[] | undefined {
  if (typeof c.text !== 'string' || !Array.isArray(c.words) || !c.words.length) return undefined;
  const words = c.words.filter((w) => w && num(w.t) && typeof w.text === 'string');
  if (!words.length) return undefined;
  const tokens = lineTokens(c.text);
  if (!tokens.length) return undefined;
  if (words.length === tokens.length && words.every((w, i) => w.text === tokens[i])) {
    let m = 0;
    return words.map((w) => (m = Math.max(m, w.t)));
  }
  return carryTimes(words, tokens);
}

/** One step of a line's reveal: from frame `f` (counted from the line's first frame) the first `n` words show. */
export interface RevealStep { f: number; n: number }

/**
 * The steps of a line word by word on whole frames of the cut: each word's time is put on the frame it falls nearest
 * to, inside the line (frame 0 to its last frame), so words that land on the same frame show together on it and no
 * step is shorter than a frame. `len` is the line's length in frames. Undefined when the line is drawn whole.
 */
export function revealSteps(c: Pick<TimelineClip, 'text' | 'words'>, fps: number, len: number): RevealStep[] | undefined {
  const t = tokenTimes(c);
  if (!t) return undefined;
  const steps: RevealStep[] = [];
  for (const [i, x] of t.entries()) {
    const f = Math.max(0, Math.min(len - 1, Math.round(x * fps)));
    const last = steps[steps.length - 1];
    if (last && f <= last.f) last.n = i + 1;
    else steps.push({ f, n: i + 1 });
  }
  return steps;
}

/** How many words show at frame `f` of the line (counted from its first frame). */
export function shownAt(steps: RevealStep[], f: number): number {
  let n = 0;
  for (const s of steps) { if (s.f <= f) n = s.n; else break; }
  return n;
}

/** Whether a captions track draws its lines word by word. */
export const byWords = (t: Pick<TimelineTrack, 'kind' | 'reveal'>): boolean => t.kind === 'captions' && t.reveal === 'words';

/** The steps of a line in the cut's seconds, for the render's cards: from `a` the first `n` words show. `startF` the
 *  line's first frame; with `fade` (the line's length in frames) each step carries its fade's ramp (fadeRamp). */
export function stepsInSeconds(steps: RevealStep[], startF: number, fps: number, fade?: { len: number }): { a: number; n: number; fade?: number[] }[] {
  return steps.map((s, i) => {
    const ramp = fade ? fadeRamp((steps[i + 1]?.f ?? fade.len) - s.f, fps) : [];
    return { a: r6((startF + s.f) / fps), n: s.n, ...(ramp.length ? { fade: ramp } : {}) };
  });
}

// ---- fade in, as an option, never on everything.
// A captions track with `fade: true` fades each line in from its first frame (word by word: each word as it comes, in
// its final place, the words already shown staying at full strength). Never out: a line is gone hard at its last frame,
// so two lines back to back never overlap. Counted in frames, so the player, the 480p, the phone's stream and the master
// agree frame for frame; linear in opacity. One rule for all of them, here.

/** How long a fade in lasts at 24 fps, in frames (about 170 ms). */
export const FADE_FRAMES = 4;
/** The fade's length at the cut's frame rate, in frames (4 at 24 and 25 fps, 5 at 30). */
export const fadeFrames = (fps: number): number => Math.max(1, Math.round((FADE_FRAMES * fps) / 24));

/** How strong (0 to 1) a thing that came in `k` frames ago is, when it shows for `len` frames: (k+1)/L on the frames of
 *  the fade, L the fade's length or `len` when that is shorter, so it is at full strength by its own last frame (never
 *  cut off by the next word or the line's end); 1 after; 0 before it comes. */
export function fadeStrength(k: number, len: number, fps: number): number {
  if (k < 0) return 0;
  const L = Math.max(1, Math.min(fadeFrames(fps), Math.floor(len)));
  return k + 1 >= L ? 1 : r6((k + 1) / L);
}

/** The strengths of the frames of a fade before full strength, for something shown `len` frames ([0.25, 0.5, 0.75] at
 *  24 fps; [] for a thing of one frame). The render's cards are drawn at these. */
export function fadeRamp(len: number, fps: number): number[] {
  const out: number[] = [];
  for (let k = 0; fadeStrength(k, len, fps) < 1; k++) out.push(fadeStrength(k, len, fps));
  return out;
}

/** The fade at frame `rel` of a line (counted from its first frame) `len` frames long: the words from `from` on (all of
 *  them on a whole line, the step's new words word by word) are drawn at `s`, the ones before at full strength. */
export function fadeAt(steps: RevealStep[] | undefined, len: number, rel: number, fps: number): { from: number; s: number } {
  if (!steps) return { from: 0, s: fadeStrength(rel, len, fps) };
  let i = -1;
  for (const [k, st] of steps.entries()) { if (st.f <= rel) i = k; else break; }
  if (i < 0) return { from: 0, s: 0 };
  const end = steps[i + 1]?.f ?? len;
  return { from: i > 0 ? steps[i - 1].n : 0, s: fadeStrength(rel - steps[i].f, end - steps[i].f, fps) };
}

/** Whether a captions track fades its lines in. */
export const fades = (t: Pick<TimelineTrack, 'kind' | 'fade'>): boolean => t.kind === 'captions' && t.fade === true;

/** Words back from steps (a line cut to a window of the cut, the phone's stream): each word's time the first step that
 *  shows it, less `shift` seconds, never before 0. */
export function wordsFromSteps(text: string, steps: { a: number; n: number }[], start: number): LineWord[] {
  const tokens = lineTokens(text);
  return tokens.map((w, i) => {
    const s = steps.find((x) => x.n > i);
    return { t: r6(Math.max(0, (s ? s.a : steps[steps.length - 1]?.a ?? start) - start)), text: w };
  });
}

// ---- the check

/** The shape of `words` on a clip and of `reveal` on a track, as every save checks it (a page step too): a list of
 *  {t, text}, t seconds from 0 on and in order, text one word; only on a subtitle line. */
export function wordsShapeProblems(c: TimelineClip, kind: TimelineTrack['kind'], cw: string): string[] {
  if (c.words === undefined) return [];
  const w = c.words as unknown;
  if (kind !== 'captions' || typeof c.text !== 'string' || c.src !== undefined || c.plan !== undefined) return [`${cw}: words (each word's time) are for a subtitle line, a clip with text on a captions track`];
  if (!Array.isArray(w) || !w.length || w.length > MAX_WORDS) return [`${cw}: words must be a list of 1 to ${MAX_WORDS} words {t, text}`];
  for (const [i, x] of (w as unknown[]).entries()) {
    const o = x as Record<string, unknown>;
    if (!o || typeof o !== 'object' || !num(o.t) || typeof o.text !== 'string' || Object.keys(o).some((k) => k !== 't' && k !== 'text')) return [`${cw}: word ${i + 1} must be {t: seconds from the line's start, text: the word as drawn}`];
    if (!o.text || /\s/.test(o.text)) return [`${cw}: word ${i + 1} must be one word with no space in it ("${String(o.text).slice(0, 30)}")`];
    if (o.t < 0) return [`${cw}: word ${i + 1} (“${o.text}”) has t ${o.t}: a time is 0 or more seconds from the line's start`];
    if (i > 0 && o.t < (w as LineWord[])[i - 1].t) return [`${cw}: word ${i + 1} (“${o.text}”) at ${o.t} s comes before the word ahead of it (${(w as LineWord[])[i - 1].t} s): the times go in order`];
  }
  return [];
}

export function revealProblems(t: TimelineTrack, where: string): string[] {
  if (t.reveal === undefined) return [];
  if (t.kind !== 'captions') return [`${where}: reveal is for a captions track`];
  if (!REVEALS.includes(t.reveal)) return [`${where}: reveal is "line" (whole lines) or "words" (word by word as spoken)`];
  return [];
}

/** The shape of `fade` on a track: true or false, on a captions track only. */
export function fadeProblems(t: TimelineTrack, where: string): string[] {
  if (t.fade === undefined) return [];
  if (t.kind !== 'captions') return [`${where}: fade is for a captions track`];
  if (typeof t.fade !== 'boolean') return [`${where}: fade is true (each line, or word by word each word, fades in) or false (they appear hard, the default)`];
  return [];
}

/** What an Alma drop must also get right, on the lines whose words it adds or changes (a line the drop leaves as it was
 *  is not hers to answer for): the words are the line's words, and each shows inside the line. */
export function wordsDropProblems(tl: Pick<Timeline, 'fps' | 'tracks'>, base?: Pick<Timeline, 'tracks'>): string[] {
  const out: string[] = [];
  const was = new Map<string, TimelineClip>();
  for (const t of base?.tracks ?? []) for (const c of t.clips) was.set(`${t.id}:${c.id}`, c);
  for (const t of tl.tracks) {
    if (t.kind !== 'captions') continue;
    for (const c of t.clips) {
      if (!Array.isArray(c.words) || typeof c.text !== 'string') continue;
      const b = was.get(`${t.id}:${c.id}`);
      if (b && b.text === c.text && b.out === c.out && b.in === c.in && JSON.stringify(b.words) === JSON.stringify(c.words)) continue;
      const cw = `track ${t.id} clip ${c.id} (“${c.text.replace(/\n/g, ' / ').slice(0, 40)}”)`;
      const tokens = lineTokens(c.text);
      const said = c.words.map((w) => w.text);
      if (said.join(' ') !== tokens.join(' ')) out.push(`${cw}: the words (${said.length}: “${said.join(' ').slice(0, 60)}”) are not the line's words (${tokens.length}: “${tokens.join(' ').slice(0, 60)}”); give one word per word of the text, as written, in order`);
      const len = c.out - c.in;
      const late = c.words.find((w) => w.t >= len - 0.5 / tl.fps);
      if (late) out.push(`${cw}: “${late.text}” at ${late.t} s is not inside the line (it lasts ${r6(len)} s); a word's t is less than the line's length`);
    }
  }
  return out;
}

// ---- the line's words through the page's edits (commit 2 of). Each takes a line and gives its words as they
// are after the edit: undefined when the line has none (or none is left). A move keeps them (t counts from the line's
// own start); everything else is here.

/** The line's words lined up with its text (the times carried over when the text was changed by hand). */
export function alignedWords(c: Pick<TimelineClip, 'text' | 'words'>): LineWord[] | undefined {
  const t = tokenTimes(c);
  return t && lineTokens(c.text ?? '').map((w, i) => ({ t: r6(t[i]), text: w }));
}

/** The last time a word may have in a line `len` seconds long: before its last frame ends at any frame rate the cut
 *  can have (24, 25, 30), so it lands on that frame. */
const lastT = (len: number) => Math.max(0, r6(len - 1 / 30));

/** The words of a line retyped: words that still match, in order, keep their times; words put in take times between
 *  their neighbours; words taken out go. Undefined when none of the new words matches (the line then shows whole). */
export function wordsForText(c: Pick<TimelineClip, 'text' | 'words'>, text: string): LineWord[] | undefined {
  const had = alignedWords(c);
  if (!had) return undefined;
  const tokens = lineTokens(text);
  const t = carryTimes(had, tokens);
  return t && tokens.map((w, i) => ({ t: t[i], text: w }));
}

/** The words of a line whose start moved by `head` seconds while its words stayed where they are in the film (a head
 *  trimmed: head > 0; grown back: head < 0), its new length `len`: each time less `head`, never before 0, never past
 *  the line's last frame. */
export function wordsAfterHead(c: Pick<TimelineClip, 'text' | 'words'>, head: number, len: number): LineWord[] | undefined {
  const w = alignedWords(c);
  return w && w.map((x) => ({ t: Math.min(lastT(len), Math.max(0, r6(x.t - head))), text: x.text }));
}

/** The words of a line whose tail was trimmed to `len`: a word past its new end shows on its last frame. */
export const wordsAfterTail = (c: Pick<TimelineClip, 'text' | 'words'>, len: number): LineWord[] | undefined => wordsAfterHead(c, 0, len);

/** The words of a line with the stretch [a, b) of it taken out (seconds from its start; what follows closes up), its
 *  new length `len`: a word in the stretch shows where it was cut, the ones after it move back by the stretch. */
export function wordsAfterCut(c: Pick<TimelineClip, 'text' | 'words'>, a: number, b: number, len: number): LineWord[] | undefined {
  const w = alignedWords(c);
  return w && w.map((x) => ({ t: Math.min(lastT(len), Math.max(0, r6(x.t < a ? x.t : x.t < b ? a : x.t - (b - a)))), text: x.text }));
}

/** The words of a line split in two at `cut` seconds, its text split into `left` and `right` (subs.ts splitText): the
 *  left keeps the first words, the right the rest, their times from its own start. */
export function splitWords(c: Pick<TimelineClip, 'text' | 'words'>, left: string, right: string, cut: number, len: number): [LineWord[] | undefined, LineWord[] | undefined] {
  const w = alignedWords(c);
  if (!w) return [undefined, undefined];
  const k = lineTokens(left).length;
  const L = w.slice(0, k).map((x) => ({ t: Math.min(lastT(cut), x.t), text: x.text }));
  const R = w.slice(k).map((x) => ({ t: Math.min(lastT(len - cut), Math.max(0, r6(x.t - cut))), text: x.text }));
  // the words must be the halves' own words; when they are not (a one-word line split in two), leave them out
  const fits = (ws: LineWord[], text: string) => ws.length > 0 && ws.map((x) => x.text).join(' ') === lineTokens(text).join(' ');
  return [fits(L, left) ? L : undefined, fits(R, right) ? R : undefined];
}

/** Sets or takes off a clip's words (undefined: the field goes, not left as undefined). */
export function putWords(c: TimelineClip, w: LineWord[] | undefined): void {
  if (w && w.length) c.words = w;
  else delete c.words;
}
