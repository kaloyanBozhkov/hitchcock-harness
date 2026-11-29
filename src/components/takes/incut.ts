// A new take played in the cut, in the context of what comes before and after it, until the user stops it. Pure: TakesInboxPage.tsx and InCutPlayer.tsx use it, scripts/takesinbox-test.ts checks it.
//
// What plays is the cut as "Use in the film" would leave it (inbox.ts replaceOf → shots.ts withPicks, the same edit,
// on a copy in memory: nothing is written): the whole shot before the first place the take goes, the take over the in
// and out the Use puts in, then the film on from where the take ends, to the film's end. The other tracks (music,
// effects, the dialogue of the shots around it) are that cut's, moved after the take by the take's length difference as
// the Use moves them. A take in the film already plays in the cut as it is. A take with no known place has nothing
// before or after it: it plays alone (`aloneTimeline`).
import type { Timeline, TimelineClip } from '@/server/types';
import { endF, startF, totalF } from '@/components/edit/model';
import { mainTracks, sceneOf, shotNo, type BySrc, type TakeShots } from '@/components/edit/shots';
import type { UseReading } from './inbox';

/** A stretch of the cut, in frames: [from, to). */
export interface Span { from: number; to: number }
export interface InCutPlan {
  /** The cut to play: the working cut with the take put in (or as it is, for a take in the film already). */
  tl: Timeline;
  /** Where play starts: the first frame of the shot before the take, or the take's own first frame when it opens the film. */
  start: number;
  /** The shot before: absent when the take is the film's first shot. */
  before?: Span & { label: string };
  /** The take's pieces in that cut, in order (a take covering several places has several), and the stretch from the
   *  first one's start to the last one's end. */
  pieces: Span[];
  take: Span;
  /** Where play stops by itself: the film's end, or the take's end when nothing follows it. */
  end: number;
  /** Whether anything of the film follows the take. */
  after: boolean;
}

const pictureClips = (tl: Timeline): TimelineClip[] => (mainTracks(tl).v?.clips ?? []).filter((c) => !c.muted && (!!c.src || !!c.plan)).slice().sort((a, b) => a.at - b.at);

/** The take's clips in a cut: its own file's picture clips (`ids`: the ones a Use put in, when known). */
function takeSpans(tl: Timeline, src: string, ids?: Set<string>): Span[] {
  const fps = tl.fps;
  return pictureClips(tl).filter((c) => (ids ? ids.has(c.id) : c.src === src)).map((c) => ({ from: startF(c, fps), to: endF(c, fps) })).sort((a, b) => a.from - b.from);
}

/** The whole shot before frame `at`: the picture clip ending last at or before it, with the clips before it that are
 *  pieces of the same shot (the same file, scene and place, end to end: a place split in two). */
export function shotBefore(tl: Timeline, at: number, by: BySrc): (Span & { label: string }) | undefined {
  const fps = tl.fps;
  const clips = pictureClips(tl).filter((c) => endF(c, fps) <= at);
  if (!clips.length) return undefined;
  let k = clips.reduce((best, c, i) => (endF(c, fps) > endF(clips[best], fps) ? i : best), 0);
  const last = clips[k];
  const to = endF(last, fps);
  let from = startF(last, fps);
  const scene = sceneOf(last, by), n = shotNo(last, by);
  while (k > 0) {
    const p = clips[k - 1];
    if (p.src !== last.src || endF(p, fps) !== from || sceneOf(p, by) !== scene || shotNo(p, by) !== n || n === undefined) break;
    from = startF(p, fps);
    k--;
  }
  return { from, to, label: last.label ?? last.takeRef?.take ?? (last.src ?? '').split('/').pop() ?? '' };
}

/** How the take plays in the cut; undefined when it has no place there (it plays alone). `tl`: the shot timeline of the
 *  working cut (as the page has it); `reading`: replaceOf's answer for this take on it; `inFilm`: inFilmOf's. */
export function inCutPlan(tl: Timeline | undefined, take: TakeShots, reading: UseReading | undefined, inFilm: 'in' | 'part' | undefined, by: BySrc): InCutPlan | undefined {
  if (!tl) return undefined;
  let play: Timeline | undefined, pieces: Span[] = [];
  if (reading?.after) {
    play = reading.after;
    // the clips the Use puts in, by id (a take put in twice, or part of it already in, still marks only its new pieces)
    pieces = takeSpans(play, take.src, new Set(reading.in.map((p) => p.id)));
  }
  if (!pieces.length && inFilm) { play = tl; pieces = takeSpans(tl, take.src); }
  if (!play || !pieces.length) return undefined;
  const takeSpan = { from: pieces[0].from, to: Math.max(...pieces.map((p) => p.to)) };
  const before = shotBefore(play, takeSpan.from, by);
  const fps = play.fps;
  const after = pictureClips(play).some((c) => startF(c, fps) >= takeSpan.to);
  return { tl: play, start: before?.from ?? takeSpan.from, ...(before ? { before } : {}), pieces, take: takeSpan, end: after ? Math.max(takeSpan.to, totalF(play)) : takeSpan.to, after };
}

/** Which part of the plan frame `f` is in: the shot before, the new take, or the film after (between two pieces of a
 *  take covering places apart, the film between them). With no film after the take, never 'after'. */
export type Part = 'before' | 'take' | 'between' | 'after';
export function partAt(p: InCutPlan, f: number): Part {
  if (p.pieces.some((s) => f >= s.from && f < s.to)) return 'take';
  if (f < p.take.from) return 'before';
  if (f < p.take.to) return 'between';
  // with nothing after the take (the film's last shot), its end and past it are still the take: never "the film after"
  return p.after ? 'after' : 'take';
}

/** The take alone, as a cut of one clip (its picture and its own sound), for a take with no place in the cut. */
export function aloneTimeline(take: TakeShots, fps: Timeline['fps'], width: number, height: number): Timeline {
  const clip: TimelineClip = { id: 'alone', src: take.src, in: 0, out: Math.max(0.1, take.seconds ?? 0.1), at: 0, label: take.name };
  return { version: 'alone', fps, width, height, at: new Date(0).toISOString(), markers: [],
    tracks: [{ id: 'V1', kind: 'video', name: 'Picture', clips: [clip] }, { id: 'A1', kind: 'audio', name: 'Dialogue', clips: [{ ...clip, id: 'alone-a' }] }] };
}

/** The bar's scale: the shot before and the take as long as they are, the film after at most twice as long as both (the
 *  rest of a long film would leave the take a sliver). Position on the bar (0…1) ↔ frame, piecewise straight. */
export interface BarScale { stops: { f: number; x: number }[] }
export function barScale(p: InCutPlan): BarScale {
  const b = p.take.from - p.start, t = Math.max(1, p.take.to - p.take.from), a = Math.max(0, p.end - p.take.to);
  const aw = Math.min(a, 2 * (b + t));
  const sum = b + t + aw || 1;
  return { stops: [{ f: p.start, x: 0 }, { f: p.take.from, x: b / sum }, { f: p.take.to, x: (b + t) / sum }, { f: p.end, x: 1 }] };
}
export function xOf(s: BarScale, f: number): number {
  const st = s.stops;
  if (f <= st[0].f) return 0;
  for (let i = 1; i < st.length; i++) if (f <= st[i].f) return st[i].f === st[i - 1].f ? st[i].x : st[i - 1].x + ((f - st[i - 1].f) / (st[i].f - st[i - 1].f)) * (st[i].x - st[i - 1].x);
  return 1;
}
export function fOf(s: BarScale, x: number): number {
  const st = s.stops;
  if (x <= 0) return st[0].f;
  for (let i = 1; i < st.length; i++) if (x <= st[i].x) return st[i].x === st[i - 1].x ? st[i].f : Math.round(st[i - 1].f + ((x - st[i - 1].x) / (st[i].x - st[i - 1].x)) * (st[i].f - st[i - 1].f));
  return st[st.length - 1].f;
}
