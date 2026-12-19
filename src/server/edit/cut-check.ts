// The cut check: arithmetic on a cut and its takes' word times, no model, no network, nothing written.
// What a study of the user's finished cuts found the user had to fix by hand on every film:
//   - a word chopped off at a sound clip's end (or start): the clip's edge, mapped through its in point and speed,
//     falls inside a word of its take (stt.json), and no other clip of the same take that plays carries the word on
//     at the same film time. Sound laid on purpose over the next or the last picture (a split edit) is never a fault:
//     only a sound clip's own edges are looked at, never where the picture cuts;
//   - the same frames of one take played twice by two picture clips close together;
//   - a gap of black between two picture clips of one scene (a fault when the shot plainly runs on across it, else a
//     thing to check: the cut cannot say whether a gap was meant);
//   - a picture clip the render does not draw in full: on the lowest picture track a clip that
//     starts more than a frame inside the one before it cuts that one short, or hides it whole (a whole shot can go to
//     black over half a frame; the render lays the clips by fullsize.ts videoLayout, as this check does);
//   - notes: a title card that is not about 2 s; the music not dipping under a line (the cut carries the music's
//     level over time: a clip's gain, its level points `gainPoints` and its fades).
// The library is pure: the caller hands it the word times (cut-check-files.ts reads them from the film).
import type { Timeline, TimelineClip, TimelineTrack } from '../types';
import { placeClip, videoLayout } from '@/components/edit/fullsize';

export interface Word { text: string; start: number; end: number }
/** The words of a take, by its folder relative to the film (`generations/S2/takes/take1`); undefined: no word times. */
export type WordsOf = (dir: string) => Word[] | undefined;
export interface CutLike { fps: number; tracks: TimelineTrack[] }

export type FindingKind = 'word-end' | 'word-start' | 'repeat' | 'gap' | 'gap-check' | 'undrawn' | 'title-card' | 'music';
export interface Finding {
  kind: FindingKind;
  /** Stable across cuts for the same fault (the drop's answer lists only new ones). */
  key: string;
  at: number;                    // film seconds
  tc: string;                    // SMPTE
  track?: string;
  clip?: string;
  label?: string;
  words: string;                 // the finding in plain words, the fix included
  frames?: number;               // frames of the word cut off, repeated, of the gap
  word?: { text: string; i: number; start: number; end: number; dir: string };
  /** A chopped word's fix: carry the clip's sound `frames` film frames further, to `to` (seconds of the source). */
  fix?: { frames: number; to: number };
}
export interface CutReport {
  faults: Finding[];
  check: Finding[];
  notes: Finding[];
  sound: { clips: number; withWords: number; without: { track: string; clip: string; label?: string }[] };
  /** What the cut carries of the music's level, in words. */
  music: string;
}
export interface CheckOptions {
  /** A word with no more than this many frames inside the clip is not chopped there: the clip only grazes it (the
   *  word was cut out, or belongs to the next clip). The speech-to-text is good to about 2 frames. */
  tolFrames?: number;
  /** How many frames past a word's end (by the word times) a clip must run for the word to be whole. Tuned on the
   *  user's own cuts: the word times end early on a word's last consonant, and the two words the user
   *  asked to have carried ended 1.5 f past and 0.2 f short of their clip's edge, while every edge the user kept
   *  ran 0.6 f or more past its word. */
  clearFrames?: number;
}

export const TOL_FRAMES = 2;
export const CLEAR_FRAMES = 0.5;
export const CARRY_PAD_FRAMES = 5;
const CARD = /^title card/i;
const MUSIC_NAME = /music|score|song/i;
const MUSIC_SRC = /\/audio\/(music|score|songs?)\//i;

export const speedOf = (c: TimelineClip): number => (c.speed && c.speed > 0 ? c.speed : 1);
export const clipEnd = (c: TimelineClip): number => c.at + (c.out - c.in) / speedOf(c);
/** Film time of a source second of the clip. */
const filmOf = (c: TimelineClip, t: number): number => c.at + (t - c.in) / speedOf(c);

export function smpte(sec: number, fps: number): string {
  const f = Math.max(0, Math.round(sec * fps));
  const fr = Math.round(fps);
  const p = (n: number) => String(n).padStart(2, '0');
  const s = Math.floor(f / fr);
  return `${p(Math.floor(s / 3600))}:${p(Math.floor(s / 60) % 60)}:${p(s % 60)}:${p(f % fr)}`;
}

/** A clip's path relative to the film folder: `assets/films/<film>/x` → `x`; one without `assets/` is already so. */
export const filmRel = (p: string | undefined): string => (p ?? '').replace(/^assets\/films\/[^/]+\//, '');
const dirOf = (p: string): string => { const i = p.lastIndexOf('/'); return i > 0 ? p.slice(0, i) : ''; };
const baseOf = (p: string | undefined): string => { const s = p ?? ''; return s.slice(s.lastIndexOf('/') + 1); };
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const q = (w: string) => `“${w}”`;

/** The take folder a takeRef names, as the films lay them out: {scene S2, take "FIX-S2-name · take 4"} →
 *  generations/FIX-S2-name/takes/take4. */
function refDir(c: TimelineClip): string | undefined {
  const r = c.takeRef;
  if (!r?.take) return undefined;
  const m = /^(?:(.+?) · )?take (\d+)/.exec(r.take);
  if (!m) return undefined;
  const g = (m[1] ?? r.scene ?? '').replace(/ /g, '-');
  return g ? `generations/${g}/takes/take${m[2]}` : undefined;
}

/** Where a sound clip's word times may be, best first: for a cleaned clip (its track `cleanedFrom`), the take of the
 *  dialogue clip it lies over; the folder of the clip's `madeFrom`, of its file; the folder its takeRef names. */
export function wordDirsOf(cut: CutLike, t: TrackLike, c: TimelineClip): string[] {
  const out: string[] = [];
  const fps = cut.fps;
  if (t.cleanedFrom) {
    const under = cut.tracks.find((x) => x.id === t.cleanedFrom)?.clips.find((u) => Math.abs(u.at - c.at) * fps < 0.5 && Math.abs(clipEnd(u) - clipEnd(c)) * fps < 0.5);
    if (under) out.push(...wordDirsOf(cut, { id: t.cleanedFrom }, under));
  }
  for (const p of [c.madeFrom, c.src]) if (p && filmRel(p).includes('/')) out.push(dirOf(filmRel(p)));
  const r = refDir(c);
  if (r) out.push(r);
  return [...new Set(out)];
}
type TrackLike = Pick<TimelineTrack, 'id'> & { cleanedFrom?: string };

/** Every folder the check may read word times from, for the caller to load first. */
export function wordDirs(cut: CutLike): string[] {
  const s = new Set<string>();
  for (const t of cut.tracks) if (t.kind === 'audio') for (const c of t.clips) if (c.src && !c.plan) for (const d of wordDirsOf(cut, t, c)) s.add(d);
  return [...s];
}

interface Sound { t: TimelineTrack; c: TimelineClip; dir?: string; words?: Word[] }

/** The sound clips that play: tracks not muted (only the solo ones when any is solo), clips not muted, with a file. */
function playingSound(cut: CutLike): { t: TimelineTrack; c: TimelineClip }[] {
  const audio = cut.tracks.filter((t) => t.kind === 'audio' && !t.muted);
  const solo = audio.some((t) => t.solo);
  return audio.filter((t) => !solo || t.solo).flatMap((t) => t.clips.filter((c) => c.src && !c.muted && !c.plan && c.out > c.in).map((c) => ({ t, c })));
}

function soundsWithWords(cut: CutLike, wordsOf: WordsOf): Sound[] {
  return playingSound(cut).map(({ t, c }) => {
    for (const d of wordDirsOf(cut, t, c)) {
      const w = wordsOf(d);
      if (w && w.length) return { t, c, dir: d, words: w };
    }
    return { t, c };
  });
}

const nameOf = (c: TimelineClip): string => c.label || baseOf(c.src) || c.id;

// ---- the check

export function checkCut(cut: CutLike, wordsOf: WordsOf, opts: CheckOptions = {}): CutReport {
  const fps = cut.fps;
  const tol = opts.tolFrames ?? TOL_FRAMES, clear = opts.clearFrames ?? CLEAR_FRAMES;
  const sounds = soundsWithWords(cut, wordsOf);
  const faults: Finding[] = [], check: Finding[] = [], notes: Finding[] = [];
  const voiced = sounds.filter((s) => s.words);
  // the music (its track name or its file says so) is not dialogue, even when a take's folder were found for it
  const dialogue = voiced.filter((s) => !isMusicTrack(s.t));

  for (const s of dialogue) {
    const c = s.c, sp = speedOf(c), tolS = (tol / fps) * sp, clearS = (clear / fps) * sp, oneS = sp / fps;
    const ws = s.words!;
    // the sound running on in sync from this clip's end: another playing clip of the same take, which reads the
    // same second of the file at the same film time and goes at least a frame further
    const others = dialogue.filter((o) => o !== s && o.dir === s.dir);
    const runsOn = (t: number, film: number) => others.some((o) => o.c.in <= t + speedOf(o.c) / fps && o.c.out >= t + oneS && Math.abs(filmOf(o.c, t) - film) * fps <= 1.5);
    const startsEarlier = (t: number, film: number) => others.some((o) => o.c.out >= t - speedOf(o.c) / fps && o.c.in <= t - oneS && Math.abs(filmOf(o.c, t) - film) * fps <= 1.5);
    // an edge with a fade longer than the carry's own is a soft edge the user laid on purpose
    const softEnd = (c.fadeOut ?? 0) * fps > CARRY_PAD_FRAMES + 0.01, softHead = (c.fadeIn ?? 0) * fps > CARRY_PAD_FRAMES + 0.01;
    ws.forEach((w, i) => {
      // the end: more than `tol` frames of the word in the clip, and the clip stops before the word's end plus
      // `clear` frames (the word times end early on the last consonant: "work." 1.5 f over, "dirt?" 0.2 f short of
      // its edge, both heard cut by the user)
      if (!softEnd && w.start < c.out - tolS && w.end > c.out - clearS && w.end > c.in + tolS && !runsOn(c.out, clipEnd(c))) {
        const off = ((w.end - c.out) / sp) * fps;
        const frames = Math.max(0, Math.ceil(off - 1e-6)) + CARRY_PAD_FRAMES;
        const at = clipEnd(c);
        const how = off > 0.05 ? `the sound ends inside ${q(w.text)}, ${Math.round(off * 10) / 10} f before the word's end` : `the sound stops at the very end of ${q(w.text)} (${Math.round(-off * 10) / 10} f after it by the word times, which end early): its tail is cut`;
        faults.push({
          kind: 'word-end', key: `word-end|${s.dir}|${i}`, at, tc: smpte(at, fps), track: s.t.id, clip: c.id, label: c.label,
          frames: Math.round(off * 10) / 10, word: { text: w.text, i, start: w.start, end: w.end, dir: s.dir! },
          fix: { frames, to: c.out + (frames / fps) * sp },
          words: `${smpte(at, fps)} · ${s.t.id} ${c.id} (${nameOf(c)}): ${how}. Fix: carry this clip's sound ${frames} frames further (to the word's end plus ${CARRY_PAD_FRAMES} frames) with a ${CARRY_PAD_FRAMES}-frame fade.`,
        });
      }
      // the start: the same at the clip's head
      if (!softHead && w.end > c.in + tolS && w.start < c.in + clearS && w.start < c.out - tolS && !startsEarlier(c.in, c.at)) {
        const off = ((c.in - w.start) / sp) * fps;
        const frames = Math.max(0, Math.ceil(off - 1e-6)) + CARRY_PAD_FRAMES;
        const how = off > 0.05 ? `the sound starts inside ${q(w.text)}, ${Math.round(off * 10) / 10} f after the word's start` : `the sound starts at the very start of ${q(w.text)}: its onset is cut`;
        faults.push({
          kind: 'word-start', key: `word-start|${s.dir}|${i}`, at: c.at, tc: smpte(c.at, fps), track: s.t.id, clip: c.id, label: c.label,
          frames: Math.round(off * 10) / 10, word: { text: w.text, i, start: w.start, end: w.end, dir: s.dir! },
          fix: { frames, to: c.in - (frames / fps) * sp },
          words: `${smpte(c.at, fps)} · ${s.t.id} ${c.id} (${nameOf(c)}): ${how}. Fix: start this clip's sound ${frames} frames earlier (the word's start less ${CARRY_PAD_FRAMES} frames) with a ${CARRY_PAD_FRAMES}-frame fade in.`,
        });
      }
    });
  }

  const pics = pictureClips(cut);
  faults.push(...undrawn(cut));
  faults.push(...repeats(pics, fps));
  const g = gaps(pics, fps);
  faults.push(...g.faults);
  check.push(...g.check);

  for (const { t, c } of pics) {
    if (!CARD.test(c.label ?? '')) continue;
    const len = (c.out - c.in) / speedOf(c);
    if (len >= 1.8 - 0.5 / fps && len <= 2.2 + 0.5 / fps) continue;
    notes.push({ kind: 'title-card', key: `title-card|${c.id}`, at: c.at, tc: smpte(c.at, fps), track: t.id, clip: c.id, label: c.label, words: `${smpte(c.at, fps)} · ${t.id} ${c.id} (${nameOf(c)}): the card runs ${len.toFixed(2)} s; the user's cards run about 2 s.` });
  }

  const m = musicNotes(cut, dialogue);
  notes.push(...m.notes);

  faults.sort((a, b) => a.at - b.at);
  check.sort((a, b) => a.at - b.at);
  notes.sort((a, b) => a.at - b.at);
  const without = sounds.filter((s) => !s.words && !isMusicTrack(s.t) && looksLikeATake(s.c)).map((s) => ({ track: s.t.id, clip: s.c.id, label: s.c.label }));
  return { faults, check, notes, sound: { clips: sounds.length, withWords: voiced.length, without }, music: m.music };
}

/** A clip from a take (it names one, or its file sits in a takes folder): one the word check would want times for. */
const looksLikeATake = (c: TimelineClip): boolean => !!c.takeRef || /\/takes\//.test(c.madeFrom ?? c.src ?? '');

function isMusicTrack(t: TimelineTrack): boolean {
  if (t.kind !== 'audio' || t.cleanedFrom) return false;
  if (MUSIC_NAME.test(t.name)) return true;
  const files = t.clips.filter((c) => c.src);
  return files.length > 0 && files.every((c) => MUSIC_SRC.test(c.src!));
}

// ---- picture

interface Pic { t: TimelineTrack; c: TimelineClip; key: string }
function pictureClips(cut: CutLike): Pic[] {
  return cut.tracks.filter((t) => t.kind === 'video' && !t.muted)
    .flatMap((t) => t.clips.filter((c) => c.src && !c.muted && c.out > c.in).map((c) => ({ t, c, key: filmRel(c.madeFrom ?? c.src) })))
    .sort((a, b) => a.c.at - b.c.at || clipEnd(a.c) - clipEnd(b.c));
}

const STILL = /\.(png|jpe?g|webp)$/i;

/** Picture clips the render does not draw in full: laid as the render lays them (fullsize.ts videoLayout), a clip that
 *  shows more than a frame less than its own length (up to a frame is the rounding the render corrects quietly). */
function undrawn(cut: CutLike): Finding[] {
  const fps = cut.fps;
  const out: Finding[] = [];
  const layout = videoLayout({ version: 'v0', at: '', width: 16, height: 16, fps: fps as Timeline['fps'], tracks: cut.tracks, markers: [] });
  for (const L of layout) {
    const laid = new Map(L.clips.map((e) => [e.c, e.n] as const));
    for (const [k, c] of L.track.clips.filter((x) => !x.muted && x.out > x.in).entries()) {
      const own = placeClip(c, k, fps).n, n = laid.get(c) ?? 0, lost = own - n;
      if (lost <= 1) continue;
      const by = L.overlaps.find((o) => o.earlier === c);
      const why = by ? `${by.later.id} (${nameOf(by.later)}) starts at ${smpte(by.later.at, fps)}, inside it` : 'it is not laid';
      out.push({
        kind: 'undrawn', key: `undrawn|${L.track.id}|${c.id}`, at: c.at, tc: smpte(c.at, fps), track: L.track.id, clip: c.id, label: c.label, frames: lost,
        words: n === 0
          ? `${smpte(c.at, fps)} · ${L.track.id} ${c.id} (${nameOf(c)}) is not drawn at all: ${why}, so the render would not show it (${plural(own, 'frame')}). Fix: move one of the two to another track, or trim so they meet.`
          : `${smpte(c.at, fps)} · ${L.track.id} ${c.id} (${nameOf(c)}) is cut short by ${plural(lost, 'frame')} in the render: ${why}. Fix: trim it to end where the next one starts, or move one to another track.`,
      });
    }
  }
  return out;
}

/** Two picture clips of one take within a second of each other (one after the other, not one over the other) that
 *  read overlapping stretches of it. */
function repeats(pics: Pic[], fps: number): Finding[] {
  const out: Finding[] = [];
  for (let i = 0; i < pics.length; i++) {
    const a = pics[i];
    if (STILL.test(a.key) || a.c.plan) continue;
    for (let j = i + 1; j < pics.length && pics[j].c.at - clipEnd(a.c) <= 1; j++) {
      const b = pics[j];
      if (b.key !== a.key || b.c.plan) continue;
      if ((clipEnd(a.c) - b.c.at) * fps > 1) continue;          // one over the other: an overlay, not a repeat
      const ov = (Math.min(a.c.out, b.c.out) - Math.max(a.c.in, b.c.in)) * fps;
      if (ov < 0.5) continue;
      const f = Math.round(ov * 10) / 10;
      out.push({
        kind: 'repeat', key: `repeat|${a.key}|${a.c.id}|${b.c.id}`, at: b.c.at, tc: smpte(b.c.at, fps), track: b.t.id, clip: b.c.id, label: b.c.label, frames: f,
        words: `${smpte(b.c.at, fps)} · ${b.t.id} ${b.c.id} (${nameOf(b.c)}): plays ${f} frames of ${baseOf(b.key)} that ${a.c.id} (${nameOf(a.c)}) played just before it (${Math.max(a.c.in, b.c.in).toFixed(3)} to ${Math.min(a.c.out, b.c.out).toFixed(3)} s of the file). Fix: start it ${Math.ceil(f - 1e-6)} frames later, or end the one before that much sooner.`,
      });
    }
  }
  return out;
}

const sceneOf = (c: TimelineClip): string | undefined => c.scene ?? c.takeRef?.scene ?? /^(S\d+(?:\.\d+)?[A-Za-z]?)\b/.exec(c.label ?? '')?.[1];

/** Black between picture clips inside one scene: a fault when the shot runs on across it (the same file, the next
 *  clip starting where the one before stopped), else one to check. Between scenes, or beside a card, nothing. */
function gaps(pics: Pic[], fps: number): { faults: Finding[]; check: Finding[] } {
  const faults: Finding[] = [], check: Finding[] = [];
  let reach = -Infinity;
  let last: Pic | undefined;
  for (const p of pics) {
    const s = Math.round(p.c.at * fps);
    if (last && s - Math.round(reach * fps) >= 1) {
      const n = s - Math.round(reach * fps);
      const a = last.c, b = p.c;
      const sa = sceneOf(a), sb = sceneOf(b);
      if (sa && sa === sb && !CARD.test(a.label ?? '') && !CARD.test(b.label ?? '')) {
        const runsOn = last.key === p.key && Math.abs(b.in - a.out) * fps <= 1;
        const f: Finding = {
          kind: runsOn ? 'gap' : 'gap-check', key: `gap|${a.id}|${b.id}`, at: reach, tc: smpte(reach, fps), track: p.t.id, clip: b.id, label: b.label, frames: n,
          words: runsOn
            ? `${smpte(reach, fps)} · ${plural(n, 'frame')} of black between ${a.id} (${nameOf(a)}) and ${b.id} (${nameOf(b)}), where the shot runs on in its file. Fix: close the gap (move ${b.id} and what follows ${n} frames earlier).`
            : `${smpte(reach, fps)} · ${plural(n, 'frame')} of black between ${a.id} (${nameOf(a)}) and ${b.id} (${nameOf(b)}), inside ${sa}.`,
        };
        (runsOn ? faults : check).push(f);
      }
    }
    if (clipEnd(p.c) > reach) { reach = clipEnd(p.c); last = p; }
  }
  return { faults, check };
}

// ---- the music's level

/** A sound clip's level in dB at a source second, from its gain and its level points (flat before the first and
 *  after the last, straight in dB between), without its fades. */
export function levelAt(c: TimelineClip, t: number): number {
  const g = c.gain ?? 0;
  const p = c.gainPoints;
  if (!p?.length) return g;
  if (t <= p[0].t) return g + p[0].db;
  if (t >= p[p.length - 1].t) return g + p[p.length - 1].db;
  for (let i = 1; i < p.length; i++) {
    if (t <= p[i].t) {
      const a = p[i - 1], b = p[i];
      return g + (b.t === a.t ? b.db : a.db + ((b.db - a.db) * (t - a.t)) / (b.t - a.t));
    }
  }
  return g + p[p.length - 1].db;
}

export interface Line { s: number; e: number; text: string }

/** The spoken lines of the cut in film time: the words each playing dialogue clip lets be heard, joined into one
 *  line when less than half a second apart. */
export function spokenLines(cut: CutLike, wordsOf: WordsOf): Line[] {
  const dialogue = soundsWithWords(cut, wordsOf).filter((s) => s.words && !isMusicTrack(s.t));
  return linesOf(dialogue);
}

function linesOf(dialogue: Sound[]): Line[] {
  const spans: { s: number; e: number; text: string }[] = [];
  for (const d of dialogue) {
    for (const w of d.words!) {
      const a = Math.max(w.start, d.c.in), b = Math.min(w.end, d.c.out);
      if (b - a <= 0) continue;
      spans.push({ s: filmOf(d.c, a), e: filmOf(d.c, b), text: w.text });
    }
  }
  spans.sort((x, y) => x.s - y.s);
  const out: Line[] = [];
  for (const w of spans) {
    const l = out[out.length - 1];
    if (l && w.s - l.e < 0.5) {
      if (w.e > l.e) { l.e = w.e; if (!l.text.endsWith(w.text)) l.text += ` ${w.text}`; }
    } else out.push({ ...w });
  }
  return out;
}

function musicClips(cut: CutLike): TimelineClip[] {
  return cut.tracks.filter((t) => isMusicTrack(t) && !t.muted).flatMap((t) => t.clips.filter((c) => c.src && !c.muted && c.out > c.in));
}

function musicNotes(cut: CutLike, dialogue: Sound[]): { notes: Finding[]; music: string } {
  const fps = cut.fps;
  const music = musicClips(cut);
  const pts = music.reduce((n, c) => n + (c.gainPoints?.length ?? 0), 0);
  const said = music.length
    ? `the cut carries the music's level over time (each clip's gain, its level points and its fades): ${plural(music.length, 'music clip')} playing, ${plural(pts, 'level point')}`
    : 'no music track playing';
  if (!music.length) return { notes: [], music: said };
  const lines = linesOf(dialogue);
  const level = (T: number): number | undefined => {
    let best: number | undefined;
    for (const c of music) {
      if (T < c.at || T >= clipEnd(c)) continue;
      const v = levelAt(c, c.in + (T - c.at) * speedOf(c));
      if (best === undefined || v > best) best = v;
    }
    return best;
  };
  const cards = cut.tracks.filter((t) => t.kind === 'video').flatMap((t) => t.clips.filter((c) => CARD.test(c.label ?? '')));
  const end = Math.max(0, ...music.map(clipEnd));
  const between: number[] = [];
  for (let f = 0; f < end * fps; f++) {
    const T = (f + 0.5) / fps;
    if (lines.some((l) => T >= l.s - 0.25 && T <= l.e + 0.25) || cards.some((c) => T >= c.at && T < clipEnd(c))) continue;
    const v = level(T);
    if (v !== undefined) between.push(v);
  }
  if (!between.length) return { notes: [], music: said };
  between.sort((a, b) => a - b);
  const gapLevel = between[Math.floor(between.length / 2)];
  const flat: Finding[] = [];
  for (const l of lines) {
    let top: number | undefined;
    for (let f = Math.floor(l.s * fps); f <= Math.ceil(l.e * fps); f++) {
      const v = level((f + 0.5) / fps);
      if (v !== undefined && (top === undefined || v > top)) top = v;
    }
    if (top === undefined || top <= gapLevel - 1) continue;
    const words = l.text.length > 60 ? `${l.text.slice(0, 57)}…` : l.text;
    flat.push({ kind: 'music', key: `music|${Math.round(l.s * fps)}`, at: l.s, tc: smpte(l.s, fps), words: `${smpte(l.s, fps)} ${q(words)}: the music is at ${top.toFixed(1)} dB under it, ${top > gapLevel ? 'louder than' : 'as loud as'} between the lines (${gapLevel.toFixed(1)} dB): no dip.` });
  }
  if (flat.length > 3 && flat.length === lines.length) {
    return { notes: [{ kind: 'music', key: 'music|all', at: 0, tc: smpte(0, fps), words: `The music never dips under a line: all ${lines.length} lines have it at the level between them (${gapLevel.toFixed(1)} dB).` }], music: said };
  }
  return { notes: flat, music: said };
}

// ---- the fixes (they change a copy of the tracks; the caller writes them as one drop)

const r6 = (x: number) => Math.round(x * 1e6) / 1e6;
const clone = <X>(x: X): X => JSON.parse(JSON.stringify(x)) as X;
const startF = (c: TimelineClip, fps: number) => Math.round(c.at * fps);
const endF = (c: TimelineClip, fps: number) => Math.round(clipEnd(c) * fps);

export interface FixHelpers {
  /** The seconds of a clip's file, when known (the harness's shots.json): a carried sound never reads past it. */
  fileSeconds?: (src: string) => number | undefined;
  /** The picture linked to a sound clip (the page's V1/A1 pair or `link`), to set the two apart. */
  partnerOf?: (tracks: TimelineTrack[], trackId: string, clipId: string) => { trackId: string; clipId: string } | undefined;
  /** The free track beside a dialogue track for [from, to) frames (the page's sideTrack: "Dialogue 2", made when
   *  missing). */
  sideTrack?: (tracks: TimelineTrack[], track: TimelineTrack, from: number, to: number) => TimelineTrack | undefined;
}

export interface FixResult { tracks: TimelineTrack[]; done: string[]; skipped: string[] }

/** Carry each chopped word: the clip's sound runs on to the word's end plus 5 frames with a 5-frame fade out (or
 *  starts 5 frames before the word with a fade in), in place when its track is free there (the sound set apart from
 *  its picture, as the page's Option-drag does), else as the missing stretch on a free dialogue track beside. Every
 *  picture clip and every other clip stays where it is. */
export function fixWords(cut: CutLike, report: CutReport, wordsOf: WordsOf, h: FixHelpers = {}): FixResult {
  const fps = cut.fps;
  const tracks = clone(cut.tracks);
  const done: string[] = [], skipped: string[] = [];
  const pad = CARRY_PAD_FRAMES / fps;
  for (const f of report.faults) {
    if ((f.kind !== 'word-end' && f.kind !== 'word-start') || !f.fix || !f.word) continue;
    const t = tracks.find((x) => x.id === f.track);
    const c = t?.clips.find((x) => x.id === f.clip);
    if (!t || !c) { skipped.push(`${f.tc} ${q(f.word.text)}: its clip is gone`); continue; }
    if (t.locked) { skipped.push(`${f.tc} ${q(f.word.text)}: ${t.id} is locked`); continue; }
    const sp = speedOf(c);
    const ws = wordsOf(f.word.dir) ?? [];
    const len = h.fileSeconds?.(c.src ?? '');
    let frames = f.fix.frames;
    if (f.kind === 'word-end') {
      // never into the next word, never past the file's end
      const next = ws.find((w) => w.start >= f.word!.end - 1e-6 && w !== ws[f.word!.i]);
      const room = (lim: number) => Math.floor(((lim - c.out) / sp) * fps + 1e-6);
      if (next) frames = Math.min(frames, Math.max(Math.ceil(((f.word.end - c.out) / sp) * fps - 1e-6), room(next.start)));
      if (len !== undefined) frames = Math.min(frames, room(len));
      if (frames <= 0) { skipped.push(`${f.tc} ${q(f.word.text)}: the file has no more sound`); continue; }
      const to = r6(c.out + (frames / fps) * sp);
      const from = endF(c, fps), toF = from + frames;
      const free = !t.clips.some((k) => k.id !== c.id && startF(k, fps) < toF && endF(k, fps) > from);
      if (free) {
        const p = h.partnerOf?.(tracks, t.id, c.id);
        if (p) { c.unlinked = true; const pc = tracks.find((x) => x.id === p.trackId)?.clips.find((x) => x.id === p.clipId); if (pc) pc.unlinked = true; }
        c.out = to;
        c.fadeOut = r6(pad);
        delete c.fadeOutTo;
        done.push(`${q(f.word.text)} at ${f.tc} (${t.id} ${c.id} ${frames} f on, ${CARRY_PAD_FRAMES} f fade out)`);
      } else {
        const home = side(tracks, t, from, toF, h, fps);
        if (!home) { skipped.push(`${f.tc} ${q(f.word.text)}: no free dialogue track beside ${t.id}`); continue; }
        const tail: TimelineClip = {
          id: freeId(tracks, `${c.id}-carry`), src: c.src, in: r6(c.out), out: to, at: r6(clipEnd(c)),
          ...(c.speed && c.speed !== 1 ? { speed: c.speed } : {}), ...(c.gain !== undefined ? { gain: c.gain } : {}),
          ...(c.gainPoints ? { gainPoints: c.gainPoints } : {}), ...(c.takeRef ? { takeRef: c.takeRef } : {}), ...(c.madeFrom ? { madeFrom: c.madeFrom } : {}),
          label: `${nameOf(c)} (the end of ${q(f.word.text)})`, fadeOut: r6(Math.min(pad, frames / fps)),
        };
        // a fade at the clip's end would dip the word in the middle: the tail carries the fade now
        if (c.fadeOut) { delete c.fadeOut; delete c.fadeOutTo; }
        home.clips.push(tail);
        home.clips.sort((a, b) => a.at - b.at);
        done.push(`${q(f.word.text)} at ${f.tc} (its end, ${frames} f, on ${home.id} ${home.name}, ${CARRY_PAD_FRAMES} f fade out)`);
      }
    } else {
      const prev = [...ws].reverse().find((w) => w.end <= f.word!.start + 1e-6 && w !== ws[f.word!.i]);
      const room = (lim: number) => Math.floor(((c.in - lim) / sp) * fps + 1e-6);
      if (prev) frames = Math.min(frames, Math.max(Math.ceil(((c.in - f.word.start) / sp) * fps - 1e-6), room(prev.end)));
      frames = Math.min(frames, room(0), startF(c, fps));
      if (frames <= 0) { skipped.push(`${f.tc} ${q(f.word.text)}: no room before the clip`); continue; }
      const nin = r6(c.in - (frames / fps) * sp);
      const toF = startF(c, fps), from = toF - frames;
      const free = !t.clips.some((k) => k.id !== c.id && startF(k, fps) < toF && endF(k, fps) > from);
      if (free) {
        const p = h.partnerOf?.(tracks, t.id, c.id);
        if (p) { c.unlinked = true; const pc = tracks.find((x) => x.id === p.trackId)?.clips.find((x) => x.id === p.clipId); if (pc) pc.unlinked = true; }
        c.in = nin;
        c.at = r6(from / fps);
        c.fadeIn = r6(pad);
        delete c.fadeInFrom;
        done.push(`${q(f.word.text)} at ${f.tc} (${t.id} ${c.id} ${frames} f earlier, ${CARRY_PAD_FRAMES} f fade in)`);
      } else {
        const home = side(tracks, t, from, toF, h, fps);
        if (!home) { skipped.push(`${f.tc} ${q(f.word.text)}: no free dialogue track beside ${t.id}`); continue; }
        const head: TimelineClip = {
          id: freeId(tracks, `${c.id}-lead`), src: c.src, in: nin, out: r6(c.in), at: r6(from / fps),
          ...(c.speed && c.speed !== 1 ? { speed: c.speed } : {}), ...(c.gain !== undefined ? { gain: c.gain } : {}),
          ...(c.gainPoints ? { gainPoints: c.gainPoints } : {}), ...(c.takeRef ? { takeRef: c.takeRef } : {}), ...(c.madeFrom ? { madeFrom: c.madeFrom } : {}),
          label: `${nameOf(c)} (the start of ${q(f.word.text)})`, fadeIn: r6(Math.min(pad, frames / fps)),
        };
        if (c.fadeIn) { delete c.fadeIn; delete c.fadeInFrom; }
        home.clips.push(head);
        home.clips.sort((a, b) => a.at - b.at);
        done.push(`${q(f.word.text)} at ${f.tc} (its start, ${frames} f, on ${home.id} ${home.name}, ${CARRY_PAD_FRAMES} f fade in)`);
      }
    }
  }
  return { tracks, done, skipped };
}

function freeId(tracks: TimelineTrack[], want: string): string {
  const used = new Set(tracks.flatMap((t) => t.clips.map((c) => c.id)));
  if (!used.has(want)) return want;
  for (let k = 2; ; k++) if (!used.has(`${want}${k}`)) return `${want}${k}`;
}

/** The free track beside a dialogue track: the caller's (the page's own), else "<name> 2", "<name> 3" … made after it. */
function side(tracks: TimelineTrack[], t0: TimelineTrack, from: number, to: number, h: FixHelpers, fps: number): TimelineTrack | undefined {
  // a track made beside another ("Dialogue 2") puts its own beside that one ("Dialogue 3", not "Dialogue 2 2")
  const base = /^(.*) \d+$/.exec(t0.name)?.[1];
  const t = (base && tracks.find((x) => x.kind === 'audio' && x.name === base)) || t0;
  if (h.sideTrack) return h.sideTrack(tracks, t, from, to);
  const free = (x: TimelineTrack) => !x.locked && !x.clips.some((c) => startF(c, fps) < to && endF(c, fps) > from);
  for (let n = 2; n < 9; n++) {
    const name = `${t.name} ${n}`;
    let cand = tracks.find((x) => x.kind === 'audio' && x.name === name);
    if (!cand) {
      const num = Math.max(0, ...tracks.filter((x) => x.id.startsWith('A')).map((x) => Number(x.id.slice(1)) || 0)) + 1;
      cand = { id: `A${num}`, kind: 'audio', name, clips: [] };
      tracks.splice(tracks.indexOf(t) + 1, 0, cand);
    }
    if (free(cand)) return cand;
  }
  return undefined;
}

// ---- the music dip

export interface DipResult { tracks: TimelineTrack[]; regions: { s: number; e: number }[]; clips: string[]; problems: string[]; hadPoints: number }

/** Lower every playing music clip by `depth` dB from 0.25 s before each spoken line to 0.25 s after it, and under
 *  every title card, dips less than 0.5 s apart joined into one, each with a 0.25 s ramp down before it and up after
 *  it. Written as level points on top of the clip's own (summed exactly at every point of either), so the levels the
 *  user set stay as they were between the dips. */
export function dipMusic(cut: CutLike, lines: Line[], depth: number): DipResult {
  const tracks = clone(cut.tracks);
  const PAD = 0.25, RAMP = 0.25, JOIN = 0.5;
  const cards = tracks.filter((t) => t.kind === 'video' && !t.muted).flatMap((t) => t.clips.filter((c) => !c.muted && CARD.test(c.label ?? '')).map((c) => ({ s: c.at, e: clipEnd(c) })));
  const raw = [...lines.map((l) => ({ s: l.s - PAD, e: l.e + PAD })), ...cards].sort((a, b) => a.s - b.s);
  const regions: { s: number; e: number }[] = [];
  for (const r of raw) {
    const l = regions[regions.length - 1];
    if (l && r.s - l.e < JOIN) l.e = Math.max(l.e, r.e);
    else regions.push({ ...r });
  }
  // the dip as a curve of film time: 0 dB, ramp to −depth over RAMP, hold, ramp back
  const knots: { T: number; db: number }[] = [];
  for (const r of regions) knots.push({ T: r.s - RAMP, db: 0 }, { T: r.s, db: -depth }, { T: r.e, db: -depth }, { T: r.e + RAMP, db: 0 });
  const dipAt = (T: number): number => {
    for (const r of regions) {
      if (T <= r.s - RAMP || T >= r.e + RAMP) continue;
      if (T < r.s) return (-depth * (T - (r.s - RAMP))) / RAMP;
      if (T > r.e) return (-depth * (r.e + RAMP - T)) / RAMP;
      return -depth;
    }
    return 0;
  };
  const problems: string[] = [], touched: string[] = [];
  let hadPoints = 0;
  for (const t of tracks) {
    if (!isMusicTrack(t) || t.muted) continue;
    for (const c of t.clips) {
      if (!c.src || c.muted || c.out <= c.in) continue;
      const sp = speedOf(c);
      const toSrc = (T: number) => c.in + (T - c.at) * sp;
      const inside = knots.filter((k) => k.T > c.at && k.T < clipEnd(c));
      if (!inside.length && !regions.some((r) => r.s <= c.at && r.e >= clipEnd(c))) continue;
      hadPoints += c.gainPoints?.length ?? 0;
      const own = c.gainPoints ?? [];
      const ts = new Set<number>([c.in, c.out, ...own.map((p) => p.t), ...inside.map((k) => r6(toSrc(k.T)))]);
      const base = (tt: number) => levelAt({ ...c, gain: 0 }, tt);
      let pts = [...ts].sort((a, b) => a - b).map((tt) => ({ t: r6(tt), db: Math.round(Math.max(-96, Math.min(24, base(tt) + dipAt(c.at + (tt - c.in) / sp))) * 100) / 100 }));
      // the same level three times running: the middle one says nothing
      pts = pts.filter((p, i) => i === 0 || i === pts.length - 1 || !(Math.abs(p.db - pts[i - 1].db) < 1e-9 && Math.abs(p.db - pts[i + 1].db) < 1e-9));
      if (pts.length > 500) { problems.push(`${t.id} ${c.id}: the dips need ${pts.length} level points, more than the 500 a clip may carry`); continue; }
      c.gainPoints = pts;
      touched.push(`${t.id} ${c.id}`);
    }
  }
  return { tracks, regions, clips: touched, problems, hadPoints };
}
