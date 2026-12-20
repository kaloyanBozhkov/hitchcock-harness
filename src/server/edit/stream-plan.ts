// The plan of the phone's cut stream (stream.ts): the cut cut into pieces of picture, what each piece's
// frames are (its key), the window of the cut that draws them, and the key of the whole-film sound.
//
// Pieces: the lowest picture track's clips and gaps, each cut into parts of at most MAX_PIECE seconds. A piece is
// drawn by the 480p render's own graph (render.ts buildGraph) on a WINDOW of the cut: the clips of every picture
// track that show in the piece (and the clips their dissolves reach into), the subtitle cues that show in it, moved
// so the window starts at the earliest of them; the graph's picture is then cut to the piece's frames. So a piece is
// exactly the 480p's picture at those frames: the same scaling, fades, dissolves, mirrors, overlays and subtitle cards.
//
// A piece's key says what its frames are, not where they are: what the render draws at each of its frames
// (fullsize.ts pictureLooks: the files, the source frames, mirrors, fade levels, dissolve shares, what shows through),
// the subtitle cues in it (their words and times from the piece's start), each file's size and time (a file made
// again is another picture), the clips' in points to the sub-frame (where in a source frame the render's trim lands),
// the picture size and fps, and STREAM_FORMAT (the encode). A clip moved along the timeline keeps its pieces; one
// changed changes only the pieces it shows in.
//
// The sound is never cut into pieces (music, effects, fades and levels run across cuts): one mix of the whole cut,
// keyed by everything the sound graph reads (the sound tracks, their mute and solo, the length, the files).
import { createHash } from 'node:crypto';
import { promises as fs } from 'node:fs';
import { pictureLooks, videoLayout, type Placed } from '@/components/edit/fullsize';
import { lineCue, parseSrt, type Cue } from '@/components/edit/subs';
import { wordsFromSteps } from '@/components/edit/wordSubs';
import type { FilmTarget } from '../actions/film';
import type { Timeline, TimelineClip, TimelineTrack } from '../types';
import { outputSize } from './render';
import { clipLength, frameOf, resolveSrc, timelineLength } from './timeline';

/** Changes whenever the encode of a piece or of the sound changes: every key changes with it. */
export const STREAM_FORMAT = 'hh-stream-1 libx264 veryfast crf23 high bf0 / aac 128k';
/** The longest piece, in seconds: a long clip is cut in parts no longer than this, so the phone starts on a small file. */
export const MAX_PIECE = 6;

export interface WindowPlan {
  /** The window: the clips that draw the piece, moved so the window starts at frame 0. */
  tl: Timeline;
  /** The piece's first frame in the window, and its length in frames. */
  skip: number; n: number;
}
export interface PiecePlan { from: number; to: number; key: string; window: WindowPlan; files: string[] }
export interface StreamPlan {
  /** The stream's name: the hash of the pieces and the sound (the same cut, the same name). */
  sid: string;
  fps: number; width: number; height: number; frames: number;
  pieces: PiecePlan[];
  sound: { key: string; tl: Timeline };
}

const sha = (x: unknown): string => createHash('sha1').update(typeof x === 'string' ? x : JSON.stringify(x)).digest('hex').slice(0, 20);
const r6 = (n: number) => Math.round(n * 1e6) / 1e6;

/** The frames [from, to) of the pieces: the lowest picture track's clips and gaps, cut into parts of MAX_PIECE at most. */
export function pieceBounds(t: Timeline, frames: number): [number, number][] {
  const base = videoLayout(t)[0];
  const cuts = new Set<number>([0, frames]);
  for (const e of base?.clips ?? []) {
    for (const f of [e.start, e.start + e.n]) if (f > 0 && f < frames) cuts.add(f);
  }
  const sorted = [...cuts].sort((a, b) => a - b);
  const max = Math.max(1, Math.round(MAX_PIECE * t.fps));
  const out: [number, number][] = [];
  for (let i = 0; i + 1 < sorted.length; i++) {
    const a = sorted[i], b = sorted[i + 1];
    const parts = Math.ceil((b - a) / max);
    for (let k = 0; k < parts; k++) out.push([a + Math.round(((b - a) * k) / parts), a + Math.round(((b - a) * (k + 1)) / parts)]);
  }
  return out;
}

/** The subtitle cues the render draws (render.ts buildGraph: every captions clip that plays, a line's own words or
 *  an SRT's cues inside its in and out), on the cut's clock. */
export async function cutCues(film: FilmTarget, t: Timeline): Promise<Cue[]> {
  const cues: Cue[] = [];
  for (const tr of t.tracks.filter((x) => x.kind === 'captions' && !x.muted)) {
    for (const c of tr.clips.filter((x) => !x.muted)) {
      if (c.src === undefined) {
        if (typeof c.text === 'string' && c.text.trim()) cues.push(lineCue(c, tr, t.fps));
        continue;
      }
      const file = resolveSrc(film, c.src);
      const text = file ? await fs.readFile(file, 'utf8').catch(() => '') : '';
      for (const q of parseSrt(text)) {
        const a = Math.max(q.a, c.in), b = Math.min(q.b, c.out);
        if (b > a) cues.push({ a: c.at + a - c.in, b: c.at + b - c.in, lines: q.lines });
      }
    }
  }
  return cues;
}

/** The clips of one picture track the frames [A, B) need: those that show there (their dissolves included), the clip
 *  across a dissolve into one of them, and the clip before that when it dissolves too (its share of the frames decides
 *  how much the dissolve can take, fullsize.ts dissolveJoins). */
function clipsFor(L: ReturnType<typeof videoLayout>[number], A: number, B: number): Set<number> {
  const keep = new Set<number>();
  L.clips.forEach((e, i) => {
    const jin = L.joins[i], jout = L.joins[i + 1];
    if (e.start - (jin?.h1 ?? 0) < B && e.start + e.n + (jout?.h2 ?? 0) > A) keep.add(i);
  });
  for (const i of [...keep]) {
    if (L.joins[i]) { keep.add(i - 1); if (L.joins[i - 1]) keep.add(i - 2); }
    if (L.joins[i + 1]) keep.add(i + 1);
  }
  return new Set([...keep].filter((i) => i >= 0 && i < L.clips.length));
}

/** A cue that fades in: the whole line's ramp, or a step's. */
const faded = (q: Cue): boolean => !!q.fade || !!q.steps?.some((x) => x.fade);

/** The window of the cut that draws the frames [A, B). */
export function windowOf(t: Timeline, cues: Cue[], A: number, B: number): { w: WindowPlan; placed: Placed[]; cues: Cue[] } {
  const fps = t.fps;
  const layout = videoLayout(t);
  const chosen = layout.map((L) => [...clipsFor(L, A, B)].sort((a, b) => a - b).map((i) => L.clips[i]));
  const placed = chosen.flat();
  const inCues = cues.filter((q) => frameOf(q.a, fps) < B && frameOf(q.b, fps) > A);
  // the window starts at the earliest frame drawn: a clip's start (less the frames its dissolve takes before it)
  let O = A;
  layout.forEach((L, ti) => {
    for (const e of chosen[ti]) {
      const i = L.clips.indexOf(e);
      const jin = L.joins[i];
      O = Math.min(O, e.start - (jin && chosen[ti].includes(L.clips[i - 1]) ? jin.h1 : 0));
    }
  });
  O = Math.max(0, O);
  const shift = (c: TimelineClip): TimelineClip => ({ ...c, at: r6(c.at - O / fps) });
  const byTrack = new Map(layout.map((L, ti) => [L.track.id, chosen[ti]]));
  const tracks: TimelineTrack[] = t.tracks.filter((tr) => tr.kind === 'video').map((tr) => ({ ...tr, clips: tr.muted ? [] : (byTrack.get(tr.id) ?? []).map((e) => shift(e.c)) }));
  // the subtitle cues as lines on one captions track (a cue that started before the window starts with it)
  const hard = inCues.filter((q) => !faded(q)), soft = inCues.filter(faded);
  if (hard.length) {
    // a line word by word keeps its steps: its words' times from where it starts in the window
    tracks.push({ id: 'C1', kind: 'captions', name: 'Subtitles', ...(hard.some((q) => q.steps) ? { reveal: 'words' as const } : {}), clips: hard.map((q, k) => {
      const a = Math.max(q.a, O / fps);
      const text = q.lines.join('\n');
      return { id: `q${k}`, at: r6(a - O / fps), in: 0, out: r6(q.b - a), text, ...(q.steps ? { words: wordsFromSteps(text, q.steps, a) } : {}) };
    }) });
  }
  if (soft.length) {
    // lines that fade in on a track of their own that fades, each kept from its own first frame, even one
    // that started before the window (its start falls before the window's first frame and is cut off there), so a
    // fade already done, or half done, at the window's start is drawn as it is in the whole film, never started again
    tracks.push({ id: 'C2', kind: 'captions', name: 'Subtitles', fade: true, ...(soft.some((q) => q.steps) ? { reveal: 'words' as const } : {}), clips: soft.map((q, k) => {
      const text = q.lines.join('\n');
      return { id: `f${k}`, at: r6(q.a - O / fps), in: 0, out: r6(q.b - q.a), text, ...(q.steps ? { words: wordsFromSteps(text, q.steps, q.a) } : {}) };
    }) });
  }
  // the window lasts at least to the piece's end (a muted track only gives it its length; nothing of it is drawn)
  const end = B - O;
  tracks.push({ id: 'Zlen', kind: 'video', name: '', muted: true, clips: [{ id: 'len', at: 0, in: 0, out: r6(end / fps), muted: true }] });
  return { w: { tl: { version: t.version, fps, width: t.width, height: t.height, at: t.at, markers: [], tracks }, skip: A - O, n: B - A }, placed, cues: inCues };
}

/** A file's identity for the keys: its size and modification time (a file made again under the same name differs). */
async function fileIds(film: FilmTarget, srcs: Iterable<string>): Promise<Record<string, string>> {
  const list = [...new Set(srcs)].sort();
  const ids = await Promise.all(list.map(async (src) => {
    const f = resolveSrc(film, src);
    const s = f ? await fs.stat(f).catch(() => undefined) : undefined;
    return s ? `${s.size}:${Math.round(s.mtimeMs)}` : 'missing';
  }));
  // in a fixed order (the stats finish in any order): the keys are made of it
  return Object.fromEntries(list.map((src, i) => [src, ids[i]]));
}

/** The stream's plan for a timeline (a version, or the working cut as the page shows it). */
export async function planStream(film: FilmTarget, t: Timeline): Promise<StreamPlan> {
  const fps = t.fps;
  // as long as the render makes it (render.ts buildGraph: every clip counts, muted ones too)
  const frames = Math.max(1, frameOf(timelineLength(t), fps));
  const { w, h } = outputSize(t, 'proxy');
  const looks = pictureLooks(t, frames);
  const cues = await cutCues(film, t);
  const windows = pieceBounds(t, frames).map(([A, B]) => ({ A, B, ...windowOf(t, cues, A, B) }));
  const allSrcs = windows.flatMap((x) => x.placed.map((e) => e.c.src ?? '')).filter(Boolean);
  const ids = await fileIds(film, allSrcs);
  const pieces: PiecePlan[] = windows.map(({ A, B, w: win, placed, cues: qs }) => {
    const files = [...new Set(placed.map((e) => e.c.src ?? '').filter(Boolean))].sort();
    const key = sha({
      f: STREAM_FORMAT, fps, w, h, n: B - A,
      looks: looks.slice(A, B),
      cues: qs.map((q) => [r6(q.a - A / fps), r6(q.b - A / fps), q.lines, ...(q.steps ? [q.steps.map((x) => [r6(x.a - A / fps), x.n, ...(x.fade ? [x.fade] : [])])] : []), ...(q.fade ? [q.fade] : [])]),
      files: files.map((s) => [s, ids[s]]),
      // where in a source frame each clip's in point falls (the render trims on it): sub-frame, not position
      ins: placed.map((e) => [e.c.src, r6(((e.c.in * fps) % 1 + 1) % 1), e.c.speed ?? 1]),
    });
    return { from: A, to: B, key, window: win, files };
  });
  // the sound: the sound tracks as they are, on a timeline the length of the cut
  const soundTracks = t.tracks.filter((tr) => tr.kind === 'audio');
  const soundTl: Timeline = { version: t.version, fps, width: t.width, height: t.height, at: t.at, markers: [], tracks: [
    ...soundTracks,
    { id: 'Zlen', kind: 'video', name: '', muted: true, clips: [{ id: 'len', at: 0, in: 0, out: r6(frames / fps), muted: true }] },
  ] };
  const soundIds = await fileIds(film, soundTracks.flatMap((tr) => tr.clips.map((c) => c.src ?? '')).filter(Boolean));
  const soundKey = sha({ f: STREAM_FORMAT, fps, frames, tracks: soundTracks, files: Object.entries(soundIds).sort(([a], [b]) => a.localeCompare(b)) });
  const sid = sha({ pieces: pieces.map((p) => [p.from, p.to, p.key]), soundKey, fps, w, h });
  return { sid, fps, width: w, height: h, frames, pieces, sound: { key: soundKey, tl: soundTl } };
}
