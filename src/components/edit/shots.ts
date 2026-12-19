// The film in shots (13 Nov 2026, ASKS 16). A take is one generation with hard cuts inside it; the server
// finds them (src/server/edit/shots.ts). Here: the timeline with its picture and dialogue clips split at
// those cuts, the scenes it runs through, and the edit that puts one take's shot in another's place.
import type { KeptEdit, Timeline, TimelineClip, TimelineTrack } from '@/server/types';
import { deleteClips, endF, lenF, refuse, speedOf, startF, toF, type ClipFrames, type Edit } from './model';
import { followFilm, isLine, rippleChange } from './subs';
import { TAKE_CHANGED, takeChanged, twinOf } from './cleaned';
import { parseShotId, plainTag, sceneTag } from './shotCols';
import { carried, keptOf, layRecall, placeSounds, recall, recallWords } from './editMemory';
import type { ShotCount } from './shotCount';
import type { TakeMade } from './takeMade';
import type { TakePlace } from './placeView';

export interface TakeShots {
  src: string; scene: string; name: string; group?: string;
  seconds?: number; cuts?: number[];
  /** The scene's number of each shot (server/edit/shots.ts: a pick-up that redoes shot 5 is `[5]`); absent: 1, 2, 3 ….
   *  Two shots can share one when `tags` names them apart ("7a", "7b"). */
  ids?: number[];
  /** Each shot's own id as its shots file writes it ("1", "7a", "7b"), when one of them has a letter (shotCols.ts). */
  tags?: string[];
  /** 'making': a variation being made (ASKS 51); `src` is then its folder and it has no shots yet. */
  state: 'ready' | 'waiting' | 'failed' | 'making';
  /** The take is a variation of another (its folder's `variation.json`, server/edit/shots.ts). */
  variation?: { from: string; note: string; startedAt: string; failed?: string; copyOf?: string; shots?: string[] };
  /** When the take's file landed (its modification time, ms): what tells a take newer than the one in the cut. */
  made?: number;
  /** Its cuts do not add up to its plan: the shots found and planned (server/edit/shots.ts, shotCount.ts). */
  count?: ShotCount;
  /** A pick-up that nothing on record says redoes a shot of its scene (pickupRows.ts newBeatOf: no stands record, its
   *  shots numbered 1, 2 … of its own, fewer than the scene has): a new beat put into the scene, as FIX-settled-S1 is
   *  two close-ups after S1 shot 1. Its shots never take a scene's shot's place, nor a scene's take theirs. */
  newBeat?: boolean;
  /** The model and size it was made with, as its record of what was sent says; absent when
   *  nothing on record says. */
  madeBy?: TakeMade;
  /** The shot plan it was made from, as its record of what was sent says (server/films/read/takeMade.ts): the
   *  previz take, else the storyboard, its `layout` names; '' when the record names none (a long take made from words
   *  alone); absent when there is no record. shotPlan.ts samePlan reads it. */
  plan?: string;
  /** The scene's shot column each of its shots goes under (`under.json` in the take's folder,
   *  underShots.ts): a shot id ("2", "2b") or null; used only for a take cut differently, and only when it has one
   *  entry a shot. One to one onto the film's take's shots, it pairs them shot by shot instead (shotPlan.ts
   *  withUnderPlan). */
  under?: (string | null)[];
  /** A pick-up's shots (their place in the take, 1, 2 …) that nothing on record places (pickupRows.ts: the "Other
   *  shots" column): their numbers are the take's own, so they never go into the film by number. */
  unplaced?: number[];
  /** How many shots the scene's plan has (its shots file, or the film's list of scenes), when known (pickupRows.ts):
   *  what tells which of two takes cut into different counts is numbered as the plan. */
  scenePlan?: number;
  /** A pick-up over two scenes drawn in the scene that is not its own: `scene` is then the
   *  scene it is drawn in, `home` its own, the scene of its shots whose id names none ("S3:4" names S3). */
  home?: string;
  /** The take's reading from before it was recut (server/edit/recut.ts), each with the clips of the film's
   *  cuts that were laid by it (their ids' roots, clipRoot): those clips keep their pieces, shot numbers and trim limits
   *  by it (clipTake); the Takes view shows the take as it is read now. Absent for a take never recut. */
  laid?: LaidShots[];
  /** The placing engine's record of where each piece goes (placeView.ts), sent unless the engine is off for the film. */
  place?: TakePlace;
  /** Times among `cuts` that are moment marks inside one continuous shot, not changes of picture (placeView.ts): the Takes
   *  view offers the parts between them under their planned shots, but the cut is never split there and a clip's trim
   *  runs on across them, as the same take. */
  marks?: number[];
  /** Numbered by the placing engine's record (placeView.ts). */
  placed?: 'engine';
}
/** A reading of a take kept for the clips laid by it (TakeShots.laid). */
export interface LaidShots { cuts: number[]; ids?: number[]; tags?: string[]; clips: string[] }
/** A shot of a take. `n`: the scene's shot it is, the number the page shows and its column in the Takes view (a pick-up
 *  that redoes shot 5 has one shot, `n` 5); `i`: its place in the take, 1, 2, 3 …; `tag`: its own id when its take's
 *  shots file gives one with a letter ("7a" and "7b" are both `n` 7). Nothing stored in a cut keeps any of
 *  them: a clip is its take's file and its in and out points, and its shot is found from them each time. */
export interface Shot { n: number; i: number; in: number; out: number; tag?: string }
export type BySrc = Map<string, TakeShots>;

const toS = (f: number, fps: number) => Math.round((f / fps) * 1e6) / 1e6;
const r6 = (s: number) => Math.round(s * 1e6) / 1e6;
const clone = (tl: Timeline): Timeline => JSON.parse(JSON.stringify(tl)) as Timeline;

/** A shot boundary on the cut's frame grid: the found cuts are times in the take's own frames
 *  (a MAGI-2 take is 25 fps, the cut 24), so the join of two shots is put on the nearest whole frame of the cut. Nearest,
 *  because that is where the render shows the new shot: its fps filter gives each frame of the cut the source frame
 *  nearest in time (S2's cut at 17.6 s first shows at frame 422 = 17.583 s, not 423). The end of a shot and the start
 *  of the next are the same number, so they always meet. The one rule for every shot boundary on the timeline. */
export const shotEdge = (sec: number, fps: number): number => toS(toF(sec, fps), fps);

/** A take's cuts and length on the cut's frame grid (shotEdge): what the server hands the page, and what the page uses
 *  again before it splits a clip, so a cut read before this rule, or a hand-written cuts.json, is put on the grid too.
 *  Cuts that fall on one frame, or on the take's first or last frame, count once or not at all. */
/** A cut of `t` (on the cut's frame grid) that is a moment mark, not a change of picture (TakeShots.marks). */
export const isMark = (t: TakeShots | undefined, b: number, fps: number): boolean => !!t?.marks?.some((x) => Math.abs(shotEdge(x, fps) - b) < 0.5 / fps);

export function onGrid(t: TakeShots, fps: number): TakeShots {
  if (!t.cuts || !(fps > 0)) return t;
  const seconds = t.seconds !== undefined ? shotEdge(t.seconds, fps) : undefined;
  const cuts = [...new Set(t.cuts.map((c) => shotEdge(c, fps)))].filter((c) => c > 0 && (seconds === undefined || c < seconds)).sort((x, y) => x - y);
  // the ids and tags name the shots in order: when two cuts fell on one frame they no longer fit, and are dropped
  const fits = cuts.length === t.cuts.length;
  const { ids, tags, ...rest } = t;
  return { ...rest, cuts, ...(seconds !== undefined ? { seconds } : {}), ...(fits && ids ? { ids } : {}), ...(fits && tags ? { tags } : {}) };
}

export function shotsOf(t?: TakeShots, fps?: number): Shot[] {
  if (t && fps) t = onGrid(t, fps);
  if (!t || !t.cuts || !t.seconds) return [];
  const b = [0, ...t.cuts, t.seconds];
  let ids = t.ids && t.ids.length === b.length - 1 && t.ids.every((n) => Number.isInteger(n) && n >= 1) ? t.ids : undefined;
  // a tag a shot: as many as the shots, each its own and of the shot's number; else none
  // (a shot of a pick-up that stands in another scene names it: "S3:4")
  const tags = ids && t.tags && t.tags.length === ids.length && new Set(t.tags).size === ids.length && t.tags.every((x, i) => parseShotId(plainTag(x))?.n === ids![i]) ? t.tags : undefined;
  // two shots of one number with nothing to tell them apart: the take as before, left to right
  if (ids && !tags && new Set(ids).size !== ids.length) ids = undefined;
  return b.slice(0, -1).map((s, i) => ({ n: ids?.[i] ?? i + 1, i: i + 1, in: s, out: b[i + 1], ...(ids && tags ? { tag: tags[i] } : {}) }));
}

/** A shot's id when it has a letter ("7a"), else undefined: what tells two shots of one column apart. */
export const subTag = (s: Shot): string | undefined => (s.tag && s.tag !== String(s.n) ? s.tag : undefined);
/** A shot of a take as the Takes view and the cut's marks name it: "<src>#<n>", or "<src>#7a" for a shot with a letter. */
export const shotKey = (src: string, s: Shot): string => `${src}#${subTag(s) ?? s.n}`;

/** The shot numbers a generation's shots file gives, in its order: `{shots: [{id: "5"}, …]}` (or the list alone), each a
 *  whole number above the one before. Undefined when there is no file or an id is not such a number ("2a", a repeat).
 *  (The server reads ids with letters too: shotCols.ts readShotTags, shotTagsFor.) */
export function readShotIds(v: unknown): number[] | undefined {
  const list = Array.isArray(v) ? v : v && typeof v === 'object' ? (v as { shots?: unknown }).shots : undefined;
  if (!Array.isArray(list) || !list.length) return undefined;
  const ids: number[] = [];
  for (const x of list) {
    const raw = x && typeof x === 'object' ? (x as { id?: unknown }).id : undefined;
    const n = typeof raw === 'number' ? raw : typeof raw === 'string' && /^\s*\d+\s*$/.test(raw) ? Number(raw) : NaN;
    if (!Number.isInteger(n) || n < 1 || (ids.length && n <= ids[ids.length - 1])) return undefined;
    ids.push(n);
  }
  return ids;
}

/** The ids a take carries: the file's, when they are as many as the take's shots and not 1, 2, 3 … already. */
export function idsFor(file: number[] | undefined, cuts: number[] | undefined): number[] | undefined {
  if (!file || !cuts || file.length !== cuts.length + 1) return undefined;
  return file.every((n, i) => n === i + 1) ? undefined : file;
}

/** The take's shot that is the scene's shot `n`; with `tag` ("7b"), the one of that id among the shots of `n`. */
export const shotOf = (t: TakeShots | undefined, n: number, tag?: string, fps?: number): Shot | undefined => {
  const all = shotsOf(t, fps).filter((s) => s.n === n && (tag === undefined || subTag(s) === tag || (!subTag(s) && tag === String(n))));
  // a pick-up over two scenes has a shot 4 in each: without a tag, the one of the scene it is taken in
  return (t && all.find((s) => shotScene(t, s) === t.scene)) ?? all[0];
};
/** The scene a shot of a take stands in: its id's ("S3:4"), else the take's own. */
export const shotScene = (t: TakeShots, s: Shot): string => sceneTag(s.tag)?.scene ?? t.home ?? t.scene;
/** The take as drawn in `scene`, one of the scenes its shots stand in: its `scene` that one, `home` its own;
 *  the take itself in its own scene; undefined when none of its shots is there. */
export function takeInScene(t: TakeShots, scene: string): TakeShots | undefined {
  if (t.scene === scene && !t.home) return t;
  if (!shotsOf(t).some((s) => shotScene(t, s) === scene)) return undefined;
  const home = t.home ?? t.scene;
  if (scene === home) { const { home: _h, ...rest } = t; void _h; return { ...rest, scene }; }
  return { ...t, scene, home };
}
/** The scenes a take has shots in: its own, and those its shots name. */
export const takeScenes = (t: TakeShots): string[] => [...new Set([t.scene, ...shotsOf(t).map((s) => shotScene(t, s))])];
/** A shot's id as the page says it, never with its scene ("4" for "S3:4"). */
export const shotName = (s: Shot): string => plainTag(subTag(s) ?? String(s.n));

/** The id a clip was laid with: a piece cut at its shots ("c9~2", "c9~2.3") and a half cut with the blade ("c9.lx3a")
 *  keep the id of the clip they came from before the "~" or the ".". */
export const clipRoot = (id: string): string => id.split(/[~.]/)[0];

/** The take as a clip of the cut reads it (a recut never affects anything in the timeline): for a clip laid before its take was recut (TakeShots.laid), the reading it was laid by; else the take
 *  as it is. Every reading of a clip's own shot goes through it (ownShotOf, clipFrames, shotTimeline), so a recut never
 *  cuts a laid clip in new pieces, renumbers it or moves its trim limits. */
export function clipTake(c: { id: string; src?: string }, by: BySrc): TakeShots | undefined {
  const t = by.get(c.src ?? '');
  if (!t?.laid?.length) return t;
  const root = clipRoot(c.id);
  const l = t.laid.find((x) => x.clips.includes(root));
  if (!l) return t;
  const { laid: _laid, ids: _ids, tags: _tags, ...rest } = t;
  return { ...rest, cuts: l.cuts, ...(l.ids ? { ids: l.ids } : {}), ...(l.tags ? { tags: l.tags } : {}) };
}

/** The shot of the scene a clip fills: a planned shot's or a board's own number; a take's shot swapped into another
 *  place of its scene's layout (`layout` and `shot` set), that place; else the shot of its take its middle
 *  falls in (`ownShot`). */
export function shotNo(c: TimelineClip, by: BySrc): number | undefined {
  // a planned shot or a board (the timeline from day one) knows its own number
  if (c.plan === 'shot' || c.plan === 'board') return c.shot;
  if (c.plan) return undefined;
  if (c.layout !== undefined && c.shot !== undefined) return c.shot;
  return ownShot(c, by);
}
/** The shot of its take a clip shows: the one its middle falls in, wherever the clip was put. */
export function ownShotOf(c: TimelineClip, by: BySrc): Shot | undefined {
  return shotAtMiddle(c, clipTake(c, by));
}
/** The shot of the take as it is read now (the Takes view's) a clip's middle falls in: for a clip laid before its take
 *  was recut, the new piece it shows (inFilm, and takeIn's "in the film already"). */
export const takeShotOf = (c: TimelineClip, by: BySrc): Shot | undefined => shotAtMiddle(c, by.get(c.src ?? ''));
/** The shot of `t` a clip's middle falls in. */
function shotAtMiddle(c: TimelineClip, t: TakeShots | undefined): Shot | undefined {
  if (c.plan) return undefined;
  const shots = shotsOf(t);
  if (!shots.length) return undefined;
  const mid = (c.in + c.out) / 2;
  return shots.find((s) => mid >= s.in && mid < s.out) ?? shots[shots.length - 1];
}
/** The scene's number of the shot of its take a clip shows (ownShotOf). */
export const ownShot = (c: TimelineClip, by: BySrc): number | undefined => ownShotOf(c, by)?.n;
/** The take file a clip plays: a processed copy's take (`madeFrom`: cropped, a colour pass), else its own file. */
export const takeFile = (c: TimelineClip): string | undefined => c.madeFrom ?? c.src;
/** The processed copies the cut plays (clips with `madeFrom`), each → the take it was made from. */
export function madeFromOf(tl: { tracks: Timeline['tracks'] } | undefined): Map<string, string> {
  const out = new Map<string, string>();
  for (const t of tl?.tracks ?? []) for (const c of t.clips) if (c.src && c.madeFrom && c.madeFrom !== c.src) out.set(c.src, c.madeFrom);
  return out;
}
/** `by` with each processed copy the cut plays known as the take it was made from (its shots, numbers and scene, keyed
 *  by the copy's file), as a copy of a take is known (pickupRows.ts copiesOf), so its clips are that take's shots
 *  wherever the page reads a clip's take. The same map when the cut has none. */
export function withMadeFrom(by: BySrc, tl: { tracks: Timeline['tracks'] } | undefined): BySrc {
  const made = madeFromOf(tl);
  if (!made.size) return by;
  const out: BySrc = new Map(by);
  for (const [copy, take] of made) { const t = by.get(take); if (t && !by.has(copy)) out.set(copy, { ...t, src: copy }); }
  return out;
}
export const sceneOf = (c: TimelineClip, by: BySrc): string | undefined => {
  // a clip of a pick-up over two scenes is of the scene its shot stands in, whatever its label says
  const t = c.plan ? undefined : clipTake(c, by);
  if (t?.tags?.some((x) => sceneTag(x))) { const s = ownShotOf(c, by); if (s) return shotScene(t, s); }
  // (a piece of another scene's take names the scene it stands in as `scene`, its take in `takeRef`: clipNames)
  return c.scene ?? c.takeRef?.scene ?? by.get((c.src ?? ''))?.scene;
};

export function mainTracks(tl: Timeline): { v?: TimelineTrack; a?: TimelineTrack } {
  return {
    v: tl.tracks.find((t) => t.id === 'V1') ?? tl.tracks.find((t) => t.kind === 'video'),
    a: tl.tracks.find((t) => t.id === 'A1') ?? tl.tracks.find((t) => t.kind === 'audio'),
  };
}

/** The shot a clip's label names, as putShot and the split below name one ("S4 · take 1 · shot 3", "… · shot 3 (to
 *  confirm)", "… · shot 7b"): "3", "7b". Undefined for a whole take ("S4 · take 1") or a run of shots. */
export function labelShot(c: TimelineClip): string | undefined {
  const m = /·\s*shot\s+(\d+[a-z]?)\s*(?:\(|$)/i.exec(c.label ?? '');
  return m ? parseShotId(m[1])?.tag : undefined;
}

/** The shots of its take a clip shows any frame of. The two frames of slack the split allows (a rounded in or out), and
 *  never more than half the clip: a clip of a frame or two still shows the shot it sits in. */
function touched(c: TimelineClip, shots: Shot[], fps: number): Shot[] {
  const m = Math.min(2 / fps, Math.max(0, (c.out - c.in) / 2 - 1e-6));
  return shots.filter((s) => s.out > c.in + m && s.in < c.out - m);
}

/** The shots of its take a clip plays at least half of (a part shorter than the clip, played whole, included). */
export function covered(c: { in: number; out: number }, shots: Shot[]): Shot[] {
  return shots.filter((s) => s.out > s.in && Math.min(c.out, s.out) - Math.max(c.in, s.in) >= (s.out - s.in) / 2 - 1e-6);
}

/** A clip that is one shot by its name and shows no other shot whole, only some frames of the shot before or after it:
 *  a shot extended past its own frames before trims stopped there. It stays the one clip it is, shown
 *  and edited whole, and is never cut in pieces (the cut is the user's: nothing rewrites it). Its shot, or undefined. */
function namedShot(c: TimelineClip, shots: Shot[], fps: number): Shot | undefined {
  const n = labelShot(c);
  if (n === undefined) return undefined;
  const t = touched(c, shots, fps);
  const own = t.find((s) => (subTag(s) ?? String(s.n)) === n);
  const h = 0.5 / fps;
  return own && t.every((s) => s === own || s.in < c.in - h || s.out > c.out + h) ? own : undefined;
}

/** What a clip may use of its file, for a trim, a moved join or an edge trimmed alone (model.ts ClipFrames): the file's
 *  length and, for a clip of a take cut into shots, its own shot's frames, the one it shows (or the one it is named
 *  for, when it was already extended past them). A clip left whole over several shots (one played at another speed is
 *  not cut at its shots) may use the run of shots it spans. A file with one shot, or none known, has its own ends. */
export function clipFrames(c: TimelineClip, by: BySrc, seconds: number | undefined, fps: number): ClipFrames {
  if (c.plan || isLine(c)) return seconds;
  const shots = shotsOf(clipTake(c, by), fps);
  if (shots.length < 2) return seconds;
  const own = namedShot(c, shots, fps);
  const t = own ? [own] : touched(c, shots, fps);
  if (!t.length) return seconds;
  let a = t[0], b = t[t.length - 1];
  // the parts of one continuous shot (moment marks) are one picture: a trim runs on across them
  const take = clipTake(c, by);
  if (take?.marks?.length) {
    for (let k = shots.indexOf(a); k > 0 && isMark(take, shots[k].in, fps); k--) a = shots[k - 1];
    for (let k = shots.indexOf(b); k >= 0 && k < shots.length - 1 && isMark(take, shots[k].out, fps); k++) b = shots[k + 1];
  }
  return { seconds, shot: { from: a.in, to: b.out, first: a.n, last: b.n } };
}

const baseLabel = (c: TimelineClip) => (c.takeRef ? `${c.takeRef.scene} · ${c.takeRef.take}` : (c.label ?? '').replace(/\s*·\s*(shots?\s.*|whole)$/i, ''));

/** The same cut with its picture and dialogue clips split wherever their take cuts to a new shot. Nothing
 *  plays differently; the pieces keep the clip's id (the first) or take "<id>~<n>". The same object comes
 *  back when there is nothing to split. */
export function shotTimeline(tl: Timeline, by: BySrc): Timeline {
  const { v, a } = mainTracks(tl);
  const fps = tl.fps;
  const m = 2 / fps;
  let changed = false;
  // a piece's id must be new in the whole cut: a clip that was split before and has grown across the same cut again
  // (its end dragged, or its join moved) would otherwise give its new piece the id of the piece that is already there
  const used = new Set(tl.tracks.flatMap((t) => t.clips.map((c) => c.id)));
  const fresh = (base: string): string => {
    let id = base;
    for (let k = 2; used.has(id); k++) id = `${base}.${k}`;
    used.add(id);
    return id;
  };
  // a picture and its sound kept by `link`, split at the same cuts: piece n of each gets the same new link
  // (the first pieces keep the old one), never one another clip has
  const usedLinks = new Set(tl.tracks.flatMap((t) => t.clips.flatMap((c) => (c.link ? [c.link] : []))));
  const links = new Map<string, string>();
  const linkFor = (link: string, i: number): string => {
    const k = `${link}|${i}`;
    let l = links.get(k);
    if (!l) {
      l = `${link}~${i + 1}`;
      for (let n = 2; usedLinks.has(l); n++) l = `${link}~${i + 1}.${n}`;
      usedLinks.add(l); links.set(k, l);
    }
    return l;
  };
  const split = (t: TimelineTrack): TimelineClip[] => t.clips.flatMap((c) => {
    // a clip laid before its take was recut: by the reading it was laid by (clipTake)
    const raw = clipTake(c, by);
    if (!raw?.cuts || speedOf(c) !== 1) return [c];
    // the cuts on the cut's frame grid (shotEdge): each piece ends on the frame the next one starts on
    const take = onGrid(raw, fps);
    // already one shot (its name says which), only run on past its own frames: kept whole
    if (namedShot(c, shotsOf(take), fps)) return [c];
    // a moment mark is no cut: the clip stays whole across it
    const inner = take.cuts!.filter((b) => b > c.in + m && b < c.out - m && !isMark(raw, b, fps));
    if (!inner.length) return [c];
    changed = true;
    const bounds = [c.in, ...inner, c.out];
    // where each piece starts on the timeline, in whole frames from the clip's own start: the same number is the end
    // of the piece before, so no hole and no overlap is ever drawn or played between two shots of one take
    const s0 = startF(c, fps);
    const startAt = (i: number) => (i === 0 ? c.at : toS(s0 + toF(bounds[i] - c.in, fps), fps));
    return bounds.slice(0, -1).map((from, i) => {
      const piece: TimelineClip = { ...c, id: i === 0 ? c.id : fresh(`${c.id}~${i + 1}`), in: r6(from), out: r6(bounds[i + 1]), at: startAt(i) };
      const n = shotNo(piece, by);
      // a shot with a letter is named by it ("shot 7b"), as Alma names it
      const own = n ? ownShotOf(piece, by) : undefined;
      if (n) piece.label = `${baseLabel(c)} · shot ${own && own.n === n ? subTag(own) ?? n : n}`;
      if (i > 0) { delete piece.fadeIn; delete piece.fadeInFrom; delete piece.dissolve; if (c.link) piece.link = linkFor(c.link, i); }
      if (i < bounds.length - 2) { delete piece.fadeOut; delete piece.fadeOutTo; }
      return piece;
    });
  });
  const tracks = tl.tracks.map((t) => (t === v || t === a ? { ...t, clips: split(t) } : t));
  return changed ? { ...tl, tracks } : tl;
}

export interface SceneRun { scene?: string; label: string; from: number; to: number; cuts: number[] }
/** The stretches of the picture, scene by scene, in frames; a title card or an insert is a run of its own. */
export function sceneRuns(tl: Timeline, by: BySrc): SceneRun[] {
  const { v, a } = mainTracks(tl);
  const fps = tl.fps;
  const runs: SceneRun[] = [];
  // a scene with only its lines so far (the script is locked, no shot lists yet: the timeline from day one) runs where
  // its lines are; the pauses between two lines are inside the scene
  const pictured = new Set((v?.clips ?? []).map((c) => sceneOf(c, by)).filter(Boolean));
  const lines = (a?.clips ?? []).filter((c) => c.plan === 'line' && c.scene && !pictured.has(c.scene));
  for (const c of [...(v?.clips ?? []), ...lines].filter((x) => !x.muted).sort((x, y) => x.at - y.at)) {
    const scene = sceneOf(c, by);
    const s = startF(c, fps), e = endF(c, fps);
    const last = runs[runs.length - 1];
    // the panels of one shot (each a board of its own) are one shot: no cut between them
    const samePanelShot = c.plan === 'board' && !!c.panel && c.panel.k > 1;
    if (last && scene && last.scene === scene && (s - last.to <= 1 || c.plan === 'line')) { if (c.plan !== 'line' && !samePanelShot) last.cuts.push(s); last.to = Math.max(last.to, e); continue; }
    runs.push({ scene, label: scene ?? (/title card/i.test(c.label ?? '') ? 'Card' : (c.label ?? '').split('·')[0].trim() || 'Clip'), from: s, to: e, cuts: [] });
  }
  return runs;
}

/** The names the cut already gives the takes ("short C · take 1"), spread to the other takes of the same test. */
export function takeNames(takes: TakeShots[], tl?: Timeline): Map<string, string> {
  const fromCut = new Map<string, string>();
  for (const t of tl?.tracks ?? []) if (t.kind === 'video') for (const c of t.clips) if (c.takeRef) fromCut.set((takeFile(c) ?? ''), c.takeRef.take);
  const lead = (g: string) => g.replace(/[-_]+/g, ' ').trim();
  // "prompt length C · take 1" is "short C · take 1" in the cut: the cut's word for the test, learnt per scene
  // (a test can mean something else in another scene: the pick-ups are "opening pick-up" in S2 only)
  const alias = new Map<string, string>();
  for (const t of takes) {
    const n = fromCut.get(t.src);
    if (!n || !t.group || !t.name.startsWith(lead(t.group))) continue;
    const rest = t.name.slice(lead(t.group).length);
    if (rest && n.endsWith(rest)) alias.set(`${t.group}/${t.scene}`, n.slice(0, n.length - rest.length).trim());
  }
  const perGroup = new Map<string, Set<string>>();
  for (const [k, v] of alias) { const g = k.split('/')[0]; perGroup.set(g, (perGroup.get(g) ?? new Set()).add(v)); }
  const out = new Map<string, string>();
  for (const t of takes) {
    const all = t.group ? perGroup.get(t.group) : undefined;
    const a = t.group ? alias.get(`${t.group}/${t.scene}`) ?? (all?.size === 1 ? [...all][0] : undefined) : undefined;
    out.set(t.src, fromCut.get(t.src) ?? (a !== undefined && t.group ? `${a}${t.name.slice(lead(t.group).length)}`.trim() : t.name));
  }
  return out;
}

/** Which shots of which takes the picture uses now: "<src>#<n>" (shotKey: "<src>#7a" for a shot with a letter), as the
 *  Takes view names them: by the take as it is read now, so a clip laid before its take was recut rings the new piece
 *  its middle falls in. */
export function inFilm(tl: Timeline, by: BySrc): Set<string> {
  const out = new Set<string>();
  for (const c of mainTracks(tl).v?.clips ?? []) {
    const s = takeShotOf(c, by);
    if (!s || c.muted) continue;
    out.add(shotKey(c.src ?? '', s));
    // a clip over several parts of one continuous shot (moment marks) plays each of them
    const t = by.get(c.src ?? '');
    if (t?.marks?.length) for (const x of touched(c, shotsOf(t), tl.fps)) out.add(shotKey(c.src ?? '', x));
    // and a clip over several parts plays every part it covers whole or for at least half of the part's length (a part
    // played inside a clip, from 16.208 to 20.958 s, is in the film)
    for (const x of covered(c, shotsOf(t))) out.add(shotKey(c.src ?? '', x));
  }
  return out;
}
/** The letter id of the shot of its take a clip shows ("7a"), or undefined (an ordinary shot, or no shots known). */
export const clipTag = (c: TimelineClip, by: BySrc): string | undefined => { const s = ownShotOf(c, by); return s ? subTag(s) : undefined; };
/** The picture clips of a scene's shot `n` that show a shot with the letter `tag` ("7a"), of any take: the place in the
 *  film a shot of that id fills. Empty for no tag. */
const sameTag = (clips: TimelineClip[], by: BySrc, tag: string | undefined): TimelineClip[] => (tag ? clips.filter((c) => clipTag(c, by) === tag) : []);

// ---- shots and scenes out of the film (13 Nov 2026: "the scenes should be disabled, and then it should jump
// from one scene that I had to another scene"). A shot or a whole scene with no clip in the cut is out of the
// film on purpose; the takes grid shows its column switched off and a click on it puts it back.

/** The natural order of scene ids (S2 before S10), for when the film's own list of scenes is not at hand. */
export const sceneOrder = (ids: Iterable<string>): string[] => [...new Set(ids)].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));

/** The picture clips of a scene (of its shot `n` when given), each a piece of the film: a shot cut in two with
 *  the blade is two clips. Muted clips count: they are in the cut. */
export function shotClips(tl: Timeline, by: BySrc, scene: string, n?: number): TimelineClip[] {
  return (mainTracks(tl).v?.clips ?? []).filter((c) => sceneOf(c, by) === scene && (n === undefined || shotNo(c, by) === n));
}

/** Where a scene with no clip in the cut would be: the end of the nearest earlier scene that is in the film
 *  (of its last clip before the later scenes begin, when it is in pieces), else the start of the film. `order`
 *  is the film's list of scenes; without it, the natural order of the ids. In frames. */
export function sceneAnchor(tl: Timeline, by: BySrc, scene: string, order?: string[]): number {
  const v = mainTracks(tl).v?.clips ?? [];
  const fps = tl.fps;
  const present = new Set(v.map((c) => sceneOf(c, by)).filter((s): s is string => !!s));
  const list = order?.includes(scene) ? order : sceneOrder([...present, scene]);
  const at = list.indexOf(scene);
  // a cut can hold a scene in pieces with others between them (a pick-up placed later): the earlier scene's
  // last clip that ends before the later scenes begin, so the scene lands between the two
  const later = new Set(list.slice(at + 1));
  const next = Math.min(Infinity, ...v.filter((c) => later.has(sceneOf(c, by) ?? '')).map((c) => startF(c, fps)));
  for (let i = at - 1; i >= 0; i--) {
    const ends = v.filter((c) => sceneOf(c, by) === list[i]).map((c) => endF(c, fps));
    if (ends.length) return Math.max(...(ends.some((e) => e <= next) ? ends.filter((e) => e <= next) : ends));
  }
  return 0;
}

/** Take a scene's shot `n` out of the film: its picture (every piece of it) and the sound linked to it go,
 *  and what follows closes up on every track, markers too, as a delete on the picture does. With `tag` ("7b"), only
 *  the pieces that show a shot of that id: the shot of the column it shares with another goes alone. */
export function takeOutShot(tl: Timeline, by: BySrc, scene: string, n: number, takeName?: string, tag?: string): Edit | undefined {
  const { v } = mainTracks(tl);
  const all = shotClips(tl, by, scene, n);
  const mine = tag ? sameTag(all, by, tag) : all;
  if (!v || !mine.length) return undefined;
  const e = deleteClips(tl, mine.map((c) => ({ trackId: v.id, clipId: c.id })), true);
  return e && { tl: e.tl, note: `${scene} shot ${plainTag(tag ?? String(n))} taken out of the film${takeName ? ` (${takeName})` : ''}` };
}

/** Take every shot of a scene out of the film, the gaps closing. */
export function takeOutScene(tl: Timeline, by: BySrc, scene: string): Edit | undefined {
  const { v } = mainTracks(tl);
  const mine = shotClips(tl, by, scene);
  if (!v || !mine.length) return undefined;
  const e = deleteClips(tl, mine.map((c) => ({ trackId: v.id, clipId: c.id })), true);
  const shots = new Set(mine.map((c) => { const k = shotNo(c, by); return k ? `${c.src}#${k}` : c.id; })).size;
  return e && { tl: e.tl, note: `${scene} taken out of the film (${shots} ${shots === 1 ? 'shot' : 'shots'})` };
}

// ---- a pick-up's take put in the film: it replaces its own pick-up's clips; the scene's own shots always stay

/** The pick-up folder a take's file is in ("FIX-settled-S1"), or undefined for a scene's own take, a test or a variation.
 *  A copy of a pick-up's take kept as a variation (its `copyOf`) is of the pick-up it copies. */
export function pickupOf(src: string | undefined, t: TakeShots | undefined, scene?: string): string | undefined {
  if (!src) return undefined;
  const file = t?.variation?.copyOf ?? src;
  if (t && !t.variation?.copyOf && (t.group || t.variation)) return undefined;
  const parts = file.split('/');
  const k = parts.lastIndexOf('takes');
  const g = k > 0 ? parts[k - 1] : undefined;
  return g && /^FIX-/i.test(g) && g !== (scene ?? t?.scene) ? g : undefined;
}

/** Where a shot of a take goes, before putShot puts it there:
 *  - `own`: a pick-up's shot goes in place of the clips of the same pick-up showing the same shot of their take (another
 *    take of it, `slot`), wherever the cut has them, and nothing else; when they are in the cut more than once (takes
 *    laid after the end to try), the first place in the film;
 *  - `beside`: a new beat whose other shots are in the cut, but not this one: after its shots before this one, else
 *    before its shots after it;
 *  - `playhead`: a new beat with nothing of its own in the cut: at the playhead, moved to the nearer end of the picture
 *    clip it falls inside, so no shot is cut in two;
 *  - `nowhere`: a new beat with nothing of its own in the cut and no playhead (the New takes page): `why`;
 *  - `scene`: anything else (a scene's take, a pick-up that redoes a shot) goes in place of the scene's shot, as before.
 *  `at` is in frames. Pure. */
export type ShotPlace =
  | { kind: 'own'; slot: TimelineClip[] }
  | { kind: 'beside' | 'playhead'; at: number }
  | { kind: 'nowhere'; why: string }
  | { kind: 'scene' };
export function placeOfShot(tl: Timeline, take: TakeShots, shot: Shot, by: BySrc, playhead?: number): ShotPlace {
  const gen = pickupOf(take.src, take, take.scene);
  if (!gen) return { kind: 'scene' };
  const fps = tl.fps;
  const v = (mainTracks(tl).v?.clips ?? []).filter((c) => !c.plan);
  const own = v.filter((c) => pickupOf(takeFile(c), by.get(takeFile(c) ?? ''), take.scene) === gen).sort((x, y) => startF(x, fps) - startF(y, fps));
  // the first of them in the film, with the ones right after it (a shot cut in pieces with the blade is one place)
  const runOf = (clips: TimelineClip[]): TimelineClip[] => {
    const run = [clips[0]];
    for (const c of clips.slice(1)) { if (startF(c, fps) - endF(run[run.length - 1], fps) > 1) break; run.push(c); }
    return run;
  };
  const same = own.filter((c) => ownShotOf(c, by)?.i === shot.i);
  if (same.length) return { kind: 'own', slot: runOf(same) };
  if (!take.newBeat) return { kind: 'scene' };
  if (own.length) {
    const run = runOf(own);
    const i = (c: TimelineClip) => ownShotOf(c, by)?.i ?? 0;
    const before = run.filter((c) => i(c) < shot.i);
    return { kind: 'beside', at: before.length ? Math.max(...before.map((c) => endF(c, fps))) : Math.min(...run.map((c) => startF(c, fps))) };
  }
  if (playhead === undefined) {
    return { kind: 'nowhere', why: `${gen} is a new beat of ${take.scene} with nothing of it in the film yet, and nothing on record says which shot it redoes: put it in from the Edit page, where it goes in at the playhead, or drag it onto the timeline.` };
  }
  const p = Math.max(0, Math.round(playhead));
  const under = v.find((c) => !c.muted && startF(c, fps) < p && endF(c, fps) > p);
  return { kind: 'playhead', at: under ? (p - startF(under, fps) < endF(under, fps) - p ? startF(under, fps) : endF(under, fps)) : p };
}

// ---- which place of its scene a shot shows, and how sure that is (a later take laid by its bare numbers lands in the
// wrong place).
// A take's shot numbers are the scene's places only when something says so: a record (the pick-up's stands record, the
// take's shots file, its under.json pairing, all read into `ids` by pickupRows.ts and shotPlan.ts), its under.json, or
// its own order when no other take of the scene is cut into another count (or it has the plan's count). A shot is never
// put in place of another by a number that is not sure; the step is refused in words instead.

/** How a place was known: a board or planned shot's own number, a layout's place, a record, under.json, the take's own
 *  order (`own`, sure only when `sure`), or nothing (`unknown`: a pick-up shot nothing places). */
export interface PlaceId { n: number; tag?: string; how: 'plan' | 'layout' | 'record' | 'under' | 'own' | 'unknown'; sure: boolean }

/** A take numbered by its own order (no ids, no under.json) whose numbers are the scene's places: every take it plays
 *  beside in its scene (`peers`: the takes of the scene's clips in the cut, and the one going in), numbered by its own
 *  order too, is cut into as many shots; or they differ and this take has the plan's count (`scenePlan`). */
export function ownNumbersSure(t: TakeShots, peers: TakeShots[]): boolean {
  const n = shotsOf(t).length;
  if (!n) return false;
  const own = peers.filter((o) => o.src !== t.src && !o.ids && !(o.under && !idleList(o)) && shotsOf(o).length && o.scene === t.scene && !o.group && !o.variation && !pickupOf(o.src, o, o.scene));
  if (!own.some((o) => shotsOf(o).length !== n)) return true;
  return t.scenePlan !== undefined && t.scenePlan === n;
}
/** An under.json that names the take's own shots in order: it says nothing (shotPlan.ts idleUnder). */
function idleList(t: TakeShots): boolean {
  const own = shotsOf(t).map((s) => subTag(s) ?? String(s.n));
  return !!t.under && t.under.length === own.length && t.under.every((x, k) => x === own[k]);
}

/** The scene's place shot `s` of take `t` shows. */
export function placeIdOf(t: TakeShots, s: Shot, peers: TakeShots[] = []): PlaceId {
  if (t.ids) {
    if (t.unplaced?.includes(s.i)) return { n: s.n, how: 'unknown', sure: false };
    // (a shot named with its scene, "S3:4", its place is the plain id there)
    const id = subTag(s) ? plainTag(subTag(s)!) : undefined;
    return { n: s.n, ...(id && id !== String(s.n) ? { tag: id } : {}), how: 'record', sure: true };
  }
  if (t.under && !idleList(t) && t.under.length === shotsOf(t).length) {
    const p = t.under[s.i - 1] ? parseShotId(t.under[s.i - 1]!) : undefined;
    if (p) return { n: p.n, ...(p.tag !== String(p.n) ? { tag: p.tag } : {}), how: 'under', sure: true };
    return { n: s.n, how: 'unknown', sure: false };
  }
  return { n: s.n, ...(subTag(s) ? { tag: subTag(s) } : {}), how: 'own', sure: ownNumbersSure(t, peers) };
}

/** The scene's place a clip of the cut shows (placeIdOf of its own shot); a board or planned shot its own number. */
export function clipPlaceId(c: TimelineClip, by: BySrc, peers: TakeShots[] = []): PlaceId | undefined {
  if (c.plan === 'shot' || c.plan === 'board') return c.shot !== undefined ? { n: c.shot, how: 'plan', sure: true } : undefined;
  if (c.plan) return undefined;
  if (c.layout !== undefined && c.shot !== undefined) return { n: c.shot, how: 'layout', sure: true };
  const t = clipTake(c, by);
  const s = ownShotOf(c, by);
  return t && s ? placeIdOf(t, s, peers) : undefined;
}
/** The takes the clips play (each once): a scene's peers for placeIdOf. */
export const takesOf = (clips: TimelineClip[], by: BySrc): TakeShots[] => [...new Set(clips.filter((c) => !c.plan).map((c) => clipTake(c, by)).filter((t): t is TakeShots => !!t))];

const takeWord = (c: TimelineClip, by: BySrc) => c.takeRef?.take ?? by.get(c.src ?? '')?.name ?? (c.src ?? '').split('/').slice(-2, -1)[0] ?? c.id;
const numberedWords = (t: TakeShots) => `${shotsOf(t).length} ${shotsOf(t).length === 1 ? 'shot' : 'shots'} numbered in its own order`;

/** The clips of `scene` (`mine`) that show the place shot `shot` of `take` stands for, by the moment they show, or why
 *  that is not sure. `[]`: no clip shows it, and the numbers on both sides are sure (a shot taken out, put back). */
export function sameMoment(mine: TimelineClip[], take: TakeShots, shot: Shot, by: BySrc, takeName: string): { slot: TimelineClip[] } | { why: string } {
  const scene = shotScene(take, shot);
  const peers = [...takesOf(mine, by), take];
  const p = placeIdOf(take, shot, peers);
  const tag = p.tag;
  const sid = plainTag(tag ?? String(p.n));
  const named = `${scene} · ${takeName} · shot ${shotName(shot)}`;
  const how = 'Put the whole take in, or name the clip it goes in place of (Alma: the take tool\'s --in-place-of <clip id>).';
  if (!p.sure) {
    if (p.how === 'unknown') return { why: `Nothing on record says which shot of ${scene} ${named} redoes (it sits under "Other shots"), so it is not put in by its number. ${how} Or write its stands record.` };
    return { why: `${cap(takeName)} of ${scene} is ${numberedWords(take)}, and another take of ${scene} is cut into a different count, so its shot ${shot.n} is not known to show the same moment as the film's shot ${shot.n}. ${how}` };
  }
  const real = mine.filter((c) => !c.plan);
  // a scene with clips whose place is not sure (a take numbered on its own beside one cut differently): which of them
  // shows this moment is not known, unless they are of the very take going in
  const unsure = real.filter((c) => (c.madeFrom ?? c.src) !== take.src && !!clipTake(c, by) && !clipPlaceId(c, by, peers)?.sure);
  if (unsure.length) {
    const t = by.get(unsure[0].src ?? '');
    return { why: `${scene} plays ${takeWord(unsure[0], by)}${t ? `, ${numberedWords(t)}` : ''}, and another take of ${scene} is cut into a different count: which of its clips shows ${named}'s moment (the plan's shot ${sid}) is not known. ${how}` };
  }
  const at = (c: TimelineClip) => clipPlaceId(c, by, peers);
  // (the take's own other shots never stand for this one: 6b of a take goes beside its 6a, not over it)
  const whole = mine.filter((c) => at(c)?.n === p.n && !((c.madeFrom ?? c.src) === take.src && ownShotOf(c, by)?.i !== shot.i));
  const same = tag ? whole.filter((c) => (at(c)?.tag ?? String(at(c)?.n)) === tag) : [];
  return { slot: same.length ? same : whole };
}
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Options of a lay: `inPlaceOf`, the clips (ids of the main picture track) the shot goes in place of, exactly, one run
 *  of the film; `nothing`, set by putShot when the step put the shot in place of nothing. */
export interface PutOpts { inPlaceOf?: string[];
  /** The place is the named clips alone (a shot dragged onto a clip): the edit given back is only one kept on
   *  them, never one the scene's other clips carry from another place. */
  here?: boolean;
  /** Where the scene goes when it has no clip in the cut, in frames, instead of `sceneAnchor` (the take tool's --at with
   *  --new-scene). Must be a cut between two clips; takeIn.ts checks it. */
  anchor?: number;
  /** A place named by the caller (frames, a cut between clips: the take tool's --at or --after for a pick-up's take): the shot is added there as its own clip, nothing replaced, whatever its filing says (another take
   *  of the same pick-up filed under the same shots stays). takeIn.ts checks it. */
  addAt?: number }

/** The clips `ids` name on the main picture track (an id, or the id a piece of it was cut from), as one run, or why not. */
export function namedRun(tl: Timeline, ids: string[]): { clips: TimelineClip[] } | { why: string } {
  const v = mainTracks(tl).v;
  const fps = tl.fps;
  const out: TimelineClip[] = [];
  for (const id of ids) {
    const hit = v?.clips.filter((c) => c.id === id) ?? [];
    const got = hit.length ? hit : v?.clips.filter((c) => clipRoot(c.id) === id) ?? [];
    if (!got.length) return { why: `No clip ${id} on the picture track${v ? ` ${v.id}` : ''}: name a clip by its id as the cut has it (cut/working.json), as the user's reference gives it.` };
    for (const c of got) if (!out.includes(c)) out.push(c);
  }
  out.sort((a, b) => startF(a, fps) - startF(b, fps));
  for (let k = 1; k < out.length; k++) {
    const between = v!.clips.find((c) => !out.includes(c) && startF(c, fps) >= endF(out[k - 1], fps) && startF(c, fps) < startF(out[k], fps));
    if (between || startF(out[k], fps) - endF(out[k - 1], fps) > 1) return { why: `The clips named are not one run of the film (${between ? `“${between.label ?? between.id}” sits between them` : 'there is a gap between them'}): name clips that play one after the other.` };
  }
  return { clips: out };
}

// ---- where a shot with no clip goes in a scene that has others (S3 shot 1 tried in place once went after a pick-up's
// clip, beside its own take's shot 8, not before S3 shot 2): by the
// scene's shot order, in the scene's main run; a stray clip of the scene far from it (e23, after S6) never pulls it.

const natural = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true });
/** The place id a clip of a scene fills, as the shot order reads it ("3", "3b"); undefined when it has none. */
function placeOrderId(c: TimelineClip, by: BySrc): string | undefined {
  const k = shotNo(c, by);
  if (k === undefined) return undefined;
  if (c.plan || c.layout !== undefined) return String(k);
  const t = clipTag(c, by);
  return t ? plainTag(t) : String(k);
}
/** The scene's main run on the picture track: `mine` (the scene's clips) split where a clip of another scene plays among
 *  them; the run with the most clips (then the longest, then the first). */
export function mainRun(clips: TimelineClip[], mine: TimelineClip[], by: BySrc, fps: number): TimelineClip[] {
  const own = new Set(mine);
  const scenes = new Set(mine.map((c) => sceneOf(c, by)));
  const runs: TimelineClip[][] = [];
  let cur: TimelineClip[] = [];
  for (const c of [...clips].sort((x, y) => startF(x, fps) - startF(y, fps))) {
    if (own.has(c)) { cur.push(c); continue; }
    const s = sceneOf(c, by);
    // a clip of another scene ends the run; one of no scene (or a new beat of this one) does not
    if (s && !scenes.has(s) && cur.length) { runs.push(cur); cur = []; }
  }
  if (cur.length) runs.push(cur);
  const len = (r: TimelineClip[]) => r.reduce((n, c) => n + endF(c, fps) - startF(c, fps), 0);
  return runs.reduce<TimelineClip[]>((best, r) => (r.length > best.length || (r.length === best.length && len(r) > len(best)) ? r : best), []);
}
/** Where a shot with place id `id` and no clip goes among the scene's clips `mine`, in frames: right after the last clip of
 *  the nearest lower shot in the main run; else right before the first clip of the nearest higher one; else the run's
 *  start. Undefined when the scene has no clip (sceneAnchor's case). */
export function shotGap(clips: TimelineClip[], mine: TimelineClip[], id: string, by: BySrc, fps: number): number | undefined {
  const run = mainRun(clips, mine, by, fps);
  if (!run.length) return undefined;
  const ids = run.map((c) => ({ c, id: placeOrderId(c, by) })).filter((x): x is { c: TimelineClip; id: string } => x.id !== undefined);
  const lo = ids.filter((x) => natural(x.id, id) < 0).sort((a, b) => natural(a.id, b.id)).pop()?.id;
  if (lo !== undefined) return Math.max(...ids.filter((x) => x.id === lo).map((x) => endF(x.c, fps)));
  const hi = ids.filter((x) => natural(x.id, id) > 0).sort((a, b) => natural(a.id, b.id))[0]?.id;
  if (hi !== undefined) return Math.min(...ids.filter((x) => x.id === hi).map((x) => startF(x.c, fps)));
  return Math.min(...run.map((c) => startF(c, fps)));
}

/** The label and takeRef of a clip of `take`'s shot `name` standing in `scene`. A piece of another scene's take filed
 *  here (S2 take 4's parts put in from S3's Takes view were once written "S3 · take 4 · shot 2", takeRef S3 take 4,
 *  though S3 has a take 4 of its own) names the take its file is, in the form Alma writes such pieces: "S3 · shot 2 · from
 *  S2 take 4", takeRef {S2, take 4}, and `scene` the scene it stands in. */
export function clipNames(scene: string, take: TakeShots, takeName: string, name: string): { label: string; takeRef: { scene: string; take: string }; scene?: string } {
  const own = take.home ?? take.scene;
  // (a pick-up's name says whose take it is already, "FIX-S34-fluid · take 1": its clips keep their shape)
  if (own === scene || takeName.includes(' · ')) return { label: `${scene} · ${takeName} · shot ${name}`, takeRef: { scene, take: takeName } };
  return { label: `${scene} · shot ${plainTag(name)} · from ${own} ${takeName}`, takeRef: { scene: own, take: takeName }, scene };
}

let seq = 0;
/** Put shot `n` of `take` where the scene's shot `n` sits now (or, when the cut has none, after the scene's nearest
 *  earlier shot, else before its nearest later one, in the scene's main run: shotGap; a scene with no clip in the cut at all goes where `sceneAnchor`
 *  puts it). The picture and its sound go in together; when the lengths differ everything after moves by the
 *  difference, on every track, markers too. `tag` ("7b"): the take's shot of that id among its shots of `n`; it takes
 *  the place of the shot of the same id when the film has one there, else of the whole shot `n`.
 *  A pick-up's shot goes where placeOfShot says: in place of the same pick-up's clips of that shot, else, for
 *  a new beat, beside its own other shots or at `playhead` (frames); the scene's own shots stay. */
export function putShot(tl0: Timeline, scene: string, n: number, take: TakeShots, takeName: string, by: BySrc, id?: string, order?: string[], into?: { to: number; layout: number }, tag?: string, playhead?: number, opts: PutOpts = {}): (Edit & { clipId: string; at: number; frames: number; ids: string[]; nothing?: boolean }) | undefined {
  // the shot's in and out on the cut's frame grid (shotEdge), so it meets the shots beside it in its take exactly
  const shot = shotOf(take, n, tag, tl0.fps);
  const tl = clone(tl0);
  const { v, a } = mainTracks(tl);
  if (!shot || !v) return undefined;
  // a shot of a pick-up over two scenes goes in the scene it stands in, whichever scene it was asked from
  if (take.home || sceneTag(shot.tag)) scene = shotScene(take, shot);
  const fps = tl.fps;
  // the place: the scene's shot `n`, or (a shot of another layout's take, or put in another place) `into.to`
  const to = into?.to ?? n;
  const named = opts.inPlaceOf?.length ? namedRun(tl, opts.inPlaceOf) : undefined;
  if (named && 'why' in named) return refuse(named.why);
  const where: ShotPlace = opts.addAt !== undefined && !into && !named ? { kind: 'beside', at: opts.addAt } : into || named ? { kind: 'scene' } : placeOfShot(tl, take, shot, by, playhead);
  if (where.kind === 'nowhere') return refuse(where.why);
  // the scene's clips: a new beat's are not any shot of the scene, so a scene's take never takes their place
  const mine = v.clips.filter((c) => sceneOf(c, by) === scene && !by.get(c.src ?? '')?.newBeat);
  let whole: TimelineClip[];
  if (named && !('why' in named)) whole = named.clips;
  else if (where.kind === 'own') whole = where.slot;
  else if (where.kind !== 'scene') whole = [];
  else if (into || !mine.length || mine.every((c) => c.plan)) whole = mine.filter((c) => shotNo(c, by) === to);
  else {
    // a later take: the clips that show the same moment, never a bare number that is not sure
    const m = sameMoment(mine, take, shot, by, takeName);
    if ('why' in m) return refuse(m.why);
    whole = m.slot;
  }
  const same = into || named || where.kind !== 'scene' ? [] : sameTag(whole, by, subTag(shot));
  const slot = same.length ? same : whole;
  let at: number, oldLen: number;
  if (where.kind === 'beside' || where.kind === 'playhead') {
    at = where.at;
    oldLen = 0;
  } else if (slot.length) {
    at = Math.min(...slot.map((c) => startF(c, fps)));
    oldLen = Math.max(...slot.map((c) => endF(c, fps))) - at;
  } else if (!into && mine.some((c) => (c.madeFrom ?? c.src) === take.src && !c.muted && shotNo(c, by) === to)) {
    // the take's own other shots of the same place are in the scene (its 6a, for its 6b): beside them, in the take's order
    const sib = mine.filter((c) => (c.madeFrom ?? c.src) === take.src && !c.muted && shotNo(c, by) === to);
    const lo = sib.filter((c) => (ownShotOf(c, by)?.i ?? 0) < shot.i);
    at = lo.length ? Math.max(...lo.map((c) => endF(c, fps))) : Math.min(...sib.map((c) => startF(c, fps)));
    oldLen = 0;
  } else {
    // by shot order within the scene's main run (shotGap); a scene with no clip: its place in the film's order
    at = shotGap(v.clips, mine, into ? String(to) : plainTag(subTag(shot) ?? String(to)), by, fps) ?? opts.anchor ?? sceneAnchor(tl, by, scene, order);
    oldLen = 0;
  }
  const was = slot[0];
  // the user's earlier edit of this take's shot here, when another take played the place since (editMemory.ts)
  const memory = (named && opts.here ? slot : [...slot, ...mine]).flatMap((c) => c.was ?? []);
  const back = into ? undefined : recall(memory, take, fps, { i: shot.i });
  const kept = back && !('stale' in back) ? back : undefined;
  const newLen = kept ? kept.frames : Math.max(1, toF(shot.out - shot.in, fps));
  const gone = new Set(slot.map((c) => c.id));
  if (!kept && was && slot.length === 1 && was.src === take.src && toF(was.in, fps) === toF(shot.in, fps) && lenF(was, fps) === newLen) return undefined;
  // the edit of the clips that go, kept on the clip that comes (none for boards and planned shots)
  const oldTake = was && !was.plan ? by.get(takeFile(was) ?? '') : undefined;
  const fresh = was && !was.plan && takeFile(was) !== take.src ? keptOf(tl, slot, { src: takeFile(was) ?? '', scene, take: was.takeRef?.take ?? oldTake?.name ?? '', ...(oldTake?.seconds !== undefined ? { seconds: oldTake.seconds } : {}), ...(oldTake?.cuts ? { cuts: oldTake.cuts } : {}) }) : undefined;
  const memo: KeptEdit[] = carried(fresh, slot, take.src);
  // the sound under each clip that goes: the same file from the same point (a processed copy's picture: the take it was
  // made from, its sound playing the take's own file or the copy's)
  if (a) a.clips = a.clips.filter((c) => !slot.some((s) => (s.src === c.src || takeFile(s) === takeFile(c)) && startF(s, fps) === startF(c, fps) && toF(s.in, fps) === toF(c.in, fps)));
  // a planned place (its boards, or a planned shot): the planned lines under it give way to the shot's own sound; a line
  // that runs on past the place keeps the part outside it (a shot of a take put among a layout's boards)
  if (a && slot.some((c) => c.plan)) {
    const s0 = at, s1 = at + oldLen;
    a.clips = a.clips.flatMap((c) => {
      if (c.plan !== 'line' || c.scene !== scene) return [c];
      const c0 = startF(c, fps), c1 = endF(c, fps);
      if (c1 <= s0 || c0 >= s1) return [c];
      const keep: TimelineClip[] = [];
      if (c0 < s0) keep.push({ ...c, out: r6(c.in + (s0 - c0) / fps) });
      if (c1 > s1) keep.push({ ...c, id: `${c.id}~r`, at: toS(s1, fps), in: 0, out: r6((c1 - s1) / fps) });
      return keep;
    });
  }
  v.clips = v.clips.filter((c) => !gone.has(c.id));
  // the cleaned dialogue of the old take there was made from its sound: it comes off, and the new take's own sound plays,
  // marked on the cleaned track until Alma cleans it (cleaned.ts, the user)
  const uncleaned = a && oldLen && !a.locked && !tl.tracks.some((t) => t.cleanedFrom === a.id && t.locked) ? takeChanged(tl, a.id, at, at + oldLen) : 0;
  const d = newLen - oldLen;
  // a locked track is never changed (14 Nov): not the picture or its sound, nor one whose clips after the shot would
  // be left behind while the rest moves by the difference
  const lock = v.locked ? v : a?.locked ? a : d ? tl0.tracks.find((t) => t.locked && t.clips.some((c) => startF(c, fps) >= at + oldLen)) : undefined;
  if (lock) {
    const why = lock === v || lock === a ? `${lock.id} ${lock.name} is locked: unlock it to change this shot.`
      : `${lock.id} ${lock.name} is locked and has clips after this shot: they would stay where they are while everything else moves, out of step with the picture. Unlock it first.`;
    return refuse(why);
  }
  if (d) {
    // subtitle lines follow the film (subs.ts): over a shot that got shorter they go or are shortened
    for (const t of tl.tracks) if (t.kind === 'captions' && !t.locked) followFilm(t, rippleChange(at + oldLen, d), fps);
    for (const t of tl.tracks) if (t.kind !== 'captions') for (const c of t.clips) if (startF(c, fps) >= at + oldLen) c.at = toS(Math.max(0, startF(c, fps) + d), fps);
    for (const mk of tl.markers) if (toF(mk.at, fps) >= at + oldLen) mk.at = toS(toF(mk.at, fps) + d, fps);
  }
  const name = plainTag(subTag(shot) ?? String(n));
  let clipId: string;
  let ids: string[];
  let backWords = '';
  if (kept) {
    // the take's shot as the user had it here: its pieces, trims, speed and sound, as they were
    const r = layRecall(tl, v, a, kept, at);
    clipId = r.first; ids = r.ids;
    backWords = `, with your earlier edit put back${recallWords(kept, fps)}${r.said.length ? `; ${r.said.join('; ')}` : ''}`;
    if (uncleaned && a) for (const c of a.clips) if (ids.some((x) => c.id.startsWith(x)) && c.at >= toS(at, fps) - 1e-6 && c.at < toS(at + newLen, fps)) c.notCleaned = TAKE_CHANGED;
  } else {
    clipId = id ?? `c${Date.now().toString(36)}${(seq++).toString(36)}`;
    ids = [clipId];
    const clip: TimelineClip = { id: clipId, src: take.src, in: r6(shot.in), out: r6(shot.out), at: toS(at, fps), ...clipNames(scene, take, takeName, name),
      ...(into ? { shot: to, layout: into.layout } : {}) };
    v.clips.push(clip);
    if (a) a.clips.push({ ...clip, id: `${clipId}a`, ...(uncleaned ? { notCleaned: TAKE_CHANGED } : {}) });
    if (back && 'stale' in back) backWords = `, laid whole: your earlier edit of it here no longer fits (${back.stale})`;
  }
  const first = v.clips.find((c) => c.id === clipId);
  if (first && memo.length) first.was = memo; else if (first) delete first.was;
  v.clips.sort((x, y) => x.at - y.at);
  if (a) a.clips.sort((x, y) => x.at - y.at);
  const wasName = was?.takeRef?.take;
  const diff = d ? `, ${Math.abs(d)} f ${d > 0 ? 'longer' : 'shorter'}` : '';
  const moved = to !== n ? `${scene} shot ${to}: ${takeName} shot ${name}` : `${scene} shot ${name}: ${takeName}`;
  const how = where.kind === 'playhead' ? ' put in at the playhead' : wasName && wasName !== takeName ? ` in place of ${wasName}` : slot.length ? (slot.some((c) => c.plan) ? ' in place of its boards' : '') : ' added';
  return { tl, clipId, ids, at, frames: newLen, ...(slot.length || where.kind === 'playhead' || where.kind === 'beside' ? {} : { nothing: true }), note: `${moved}${how}${diff}${backWords}${uncleaned ? ', its cleaned dialogue taken off: take changed' : ''}` };
}

/** A take put in a scene's place whole (a take cut differently from the film's take, shotPlan.ts):
 *  every clip of the scene on the main picture track (its boards too; a new beat's clips stay, as putShot leaves them)
 *  and the sound under each go, and the take's shots go in their place, in the take's own order, one clip a shot, each
 *  with its sound; a scene with no clip in the cut goes where `sceneAnchor` puts it. When the lengths differ everything
 *  after moves by the difference, on every track, markers and subtitles too, as putShot does. Refused when a track is
 *  locked, or when another clip sits among the scene's (the scene is not one run of the film). Undefined when the
 *  scene already plays the whole take as it is. */
export function putTake(tl0: Timeline, scene: string, take: TakeShots, takeName: string, by: BySrc, idBase?: string, order?: string[], anchor?: number): (Edit & { placed: { n: number; tag?: string; clipId: string; at: number; frames: number }[] }) | undefined {
  const fps = tl0.fps;
  const shots = shotsOf(take, fps);
  const tl = clone(tl0);
  const { v, a } = mainTracks(tl);
  if (!shots.length || !v) return undefined;
  const slot = v.clips.filter((c) => sceneOf(c, by) === scene && !by.get(c.src ?? '')?.newBeat).sort((x, y) => startF(x, fps) - startF(y, fps));
  let at: number, oldLen: number;
  if (slot.length) {
    at = startF(slot[0], fps);
    oldLen = Math.max(...slot.map((c) => endF(c, fps))) - at;
    const gone0 = new Set(slot.map((c) => c.id));
    const between = v.clips.find((c) => !gone0.has(c.id) && startF(c, fps) < at + oldLen && endF(c, fps) > at);
    if (between) return refuse(`${scene} is not one run of the film (“${between.label ?? between.id}” sits among its shots), so ${takeName} cannot take its place whole. Move that clip out of the scene first.`);
  } else {
    at = anchor ?? sceneAnchor(tl, by, scene, order);
    oldLen = 0;
  }
  const lens = shots.map((s) => Math.max(1, toF(s.out - s.in, fps)));
  // the whole take as the user had cut it here, when another take played the scene since (editMemory.ts)
  const back = recall(slot.flatMap((c) => c.was ?? []), take, fps, { whole: true });
  const kept = back && !('stale' in back) ? back : undefined;
  const newLen = kept ? kept.frames : lens.reduce((x, y) => x + y, 0);
  // the scene already plays the whole take, shot for shot
  if (!kept && slot.length === shots.length && slot.every((c, i) => c.src === take.src && toF(c.in, fps) === toF(shots[i].in, fps) && lenF(c, fps) === lens[i])) return undefined;
  const lock = v.locked ? v : a?.locked ? a : newLen !== oldLen ? tl0.tracks.find((t) => t.locked && t.clips.some((c) => startF(c, fps) >= at + oldLen)) : undefined;
  if (lock) {
    const why = lock === v || lock === a ? `${lock.id} ${lock.name} is locked: unlock it to change this scene.`
      : `${lock.id} ${lock.name} is locked and has clips after this scene: they would stay where they are while everything else moves, out of step with the picture. Unlock it first.`;
    return refuse(why);
  }
  const gone = new Set(slot.map((c) => c.id));
  // the scene as the user had cut it, kept on the first clip that comes: the film's take of the scene is the take most of
  // its frames play (boards and planned shots keep nothing)
  const real = slot.filter((c) => !c.plan);
  const most = new Map<string, number>();
  for (const c of real) { const f = takeFile(c) ?? ''; if (pickupOf(f, by.get(f), scene)) continue; most.set(f, (most.get(f) ?? 0) + lenF(c, fps)); }
  const filmSrc = [...most].sort((x, y) => y[1] - x[1])[0]?.[0];
  const filmTake = filmSrc ? by.get(filmSrc) : undefined;
  const fresh = filmSrc && filmSrc !== take.src ? keptOf(tl, real, { src: filmSrc, scene, take: real.find((c) => takeFile(c) === filmSrc)?.takeRef?.take ?? filmTake?.name ?? '', ...(filmTake?.seconds !== undefined ? { seconds: filmTake.seconds } : {}), ...(filmTake?.cuts ? { cuts: filmTake.cuts } : {}), whole: true }) : undefined;
  const memo = carried(fresh, slot, take.src);
  // every sound of the clips that go, wherever it is (editMemory.ts placeSounds: a split edit on A1, a line
  // carried onto Dialogue 2, a sound linked to them), with its cleaned version; kept in the memory above. Music, effects
  // and any other sound stay; one on a locked track stays too, and the placement check names it
  if (oldLen) {
    const theirs = placeSounds(tl, real, at, at + oldLen).filter((s) => !s.track.locked);
    const cleanedOf = theirs.map((s) => twinOf(tl, { trackId: s.track.id, clipId: s.clip.id })).filter((r): r is { trackId: string; clipId: string } => !!r && !!tl.tracks.find((t) => t.id === r.trackId && t.cleanedFrom && !t.locked));
    const drop = new Set([...theirs.map((s) => `${s.track.id}:${s.clip.id}`), ...cleanedOf.map((r) => `${r.trackId}:${r.clipId}`)]);
    for (const t of tl.tracks) if (t.kind === 'audio') t.clips = t.clips.filter((c) => !drop.has(`${t.id}:${c.id}`));
  }
  // the sound under each clip that goes (putShot's way), and the planned lines under the place give way to the take's sound
  if (a) a.clips = a.clips.filter((c) => !slot.some((s) => (s.src === c.src || takeFile(s) === takeFile(c)) && startF(s, fps) === startF(c, fps) && toF(s.in, fps) === toF(c.in, fps)));
  if (a && oldLen) {
    const s0 = at, s1 = at + oldLen;
    a.clips = a.clips.flatMap((c) => {
      if (c.plan !== 'line' || c.scene !== scene) return [c];
      const c0 = startF(c, fps), c1 = endF(c, fps);
      if (c1 <= s0 || c0 >= s1) return [c];
      const keep: TimelineClip[] = [];
      if (c0 < s0) keep.push({ ...c, out: r6(c.in + (s0 - c0) / fps) });
      if (c1 > s1) keep.push({ ...c, id: `${c.id}~r`, at: toS(s1, fps), in: 0, out: r6((c1 - s1) / fps) });
      return keep;
    });
  }
  v.clips = v.clips.filter((c) => !gone.has(c.id));
  const uncleaned = a && oldLen && !a.locked && !tl.tracks.some((t) => t.cleanedFrom === a.id && t.locked) ? takeChanged(tl, a.id, at, at + oldLen) : 0;
  const d = newLen - oldLen;
  if (d) {
    for (const t of tl.tracks) if (t.kind === 'captions' && !t.locked) followFilm(t, rippleChange(at + oldLen, d), fps);
    for (const t of tl.tracks) if (t.kind !== 'captions') for (const c of t.clips) if (startF(c, fps) >= at + oldLen) c.at = toS(Math.max(0, startF(c, fps) + d), fps);
    for (const mk of tl.markers) if (toF(mk.at, fps) >= at + oldLen) mk.at = toS(toF(mk.at, fps) + d, fps);
  }
  const base = idBase ?? `c${Date.now().toString(36)}${(seq++).toString(36)}`;
  const placed: { n: number; tag?: string; clipId: string; at: number; frames: number }[] = [];
  let f = at;
  let backWords = '';
  if (kept) {
    const r = layRecall(tl, v, a, kept, at);
    backWords = `, with your earlier edit put back${recallWords(kept, fps)}${r.said.length ? `; ${r.said.join('; ')}` : ''}`;
    for (const cid of r.ids) {
      const c = v.clips.find((x) => x.id === cid)!;
      const s = ownShotOf(c, by);
      placed.push({ n: s?.n ?? 1, ...(s && subTag(s) ? { tag: subTag(s) } : {}), clipId: cid, at: startF(c, fps), frames: lenF(c, fps) });
    }
  } else if (back && 'stale' in back) backWords = `, laid whole: your earlier edit of it here no longer fits (${back.stale})`;
  if (!kept) shots.forEach((s, k) => {
    const clipId = `${base}-${k}`;
    const name = subTag(s) ?? String(s.n);
    const clip: TimelineClip = { id: clipId, src: take.src, in: r6(s.in), out: r6(s.out), at: toS(f, fps), ...clipNames(scene, take, takeName, name) };
    v.clips.push(clip);
    if (a) a.clips.push({ ...clip, id: `${clipId}a`, ...(uncleaned ? { notCleaned: TAKE_CHANGED } : {}) });
    placed.push({ n: s.n, ...(subTag(s) ? { tag: subTag(s) } : {}), clipId, at: f, frames: lens[k] });
    f += lens[k];
  });
  const holder = placed.length ? v.clips.find((c) => c.id === placed[0].clipId) : undefined;
  if (holder && memo.length) holder.was = memo; else if (holder) delete holder.was;
  v.clips.sort((x, y) => x.at - y.at);
  if (a) a.clips.sort((x, y) => x.at - y.at);
  const wasName = slot.find((c) => !c.plan)?.takeRef?.take;
  const diff = d ? `, ${Math.abs(d)} f ${d > 0 ? 'longer' : 'shorter'}` : '';
  const how = !slot.length ? ' added' : wasName && wasName !== takeName ? ` in place of ${wasName}` : slot.some((c) => c.plan) ? ' in place of its boards' : ' in its place';
  return { tl, placed, note: `${scene}: the whole of ${takeName} (${shots.length} ${shots.length === 1 ? 'shot' : 'shots'})${how}${diff}${backWords}${uncleaned ? ', its cleaned dialogue taken off: take changed' : ''}` };
}

// ---- several shots of other takes selected at once (ASKS 52, 14 Nov 2026: "select multiple takes to taste check the
// full video with them")

/** A shot of a take, chosen in the Takes view: scene, shot number, the take's file; `into`, the place it goes when
 *  that is not the scene's shot `n` of the take's own layout (another layout's take, or another place);
 *  `tag`, which of the take's shots of `n` when it has more than one ("7b"). */
export interface Pick { scene: string; n: number; src: string; into?: { to: number; layout: number }; tag?: string;
  /** The playhead (frames) when it was chosen: where a new beat with nothing of its own in the cut goes. */
  at?: number;
  /** A shot of a take tried whole (a take cut differently from the film's, shotPlan.ts): every shot of the take
   *  is chosen so, and together they take the whole scene's place, in the take's own order (putTake), never one shot
   *  of the scene's each. */
  whole?: boolean;
  /** The clips (ids on the main picture track) the shot goes in place of, exactly (the take tool's
   *  --in-place-of), whatever their numbers. */
  inPlaceOf?: string[];
  /** Where the scene goes when it has no clip in the cut (frames, a cut between clips): PutOpts.anchor. */
  anchor?: number;
  /** A place named by the caller (frames): PutOpts.addAt. Picks with the same addAt go there one after the other, in
   *  their order. */
  addAt?: number }

/** The key of a chosen shot, as the Takes view's cells name theirs: "<src>#<n>", "<src>#7b". */
export const pickKey = (p: { src: string; n: number; tag?: string }): string => `${p.src}#${p.tag ?? p.n}`;
/** Two chosen shots that go in the same place of the film, so only one of them can be chosen: the same scene and
 *  column, unless both have a letter and the letters differ ("7a" and "7b" go side by side). */
export const samePlace = (a: Pick, b: Pick): boolean =>
  a.scene === b.scene && (a.whole || b.whole
    // a take tried whole fills the whole scene: any other take's shot there is in its place; its own shots are not
    ? a.src !== b.src || pickKey(a) === pickKey(b)
    : (a.into?.to ?? a.n) === (b.into?.to ?? b.n) && (!!a.into || !!b.into || !letter(a) || !letter(b) || letter(a) === letter(b)));
/** A chosen shot's letter id ("7b"), never its scene ("S3:4" has none). */
const letter = (p: Pick): string | undefined => { const x = p.tag ? plainTag(p.tag) : undefined; return x && x !== String(p.n) ? x : undefined; };

/** "S2 shot 2, S5 shots 1 and 3, S7 shots 7a and 7b": the shots by scene, in the film's order of scenes. */
export function picksWords(picks: { scene: string; n: number; tag?: string; whole?: boolean }[], order?: string[], word?: (scene: string, id: string) => string): string {
  const scenes = sceneOrder(picks.map((p) => p.scene));
  const list = order ? [...scenes].sort((a, b) => (order.indexOf(a) + 1 || 1e9) - (order.indexOf(b) + 1 || 1e9) || a.localeCompare(b, undefined, { numeric: true })) : scenes;
  const and = (xs: string[]) => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);
  return list.map((sc) => {
    // a take tried whole is said as one: "S10 whole take"
    if (picks.some((p) => p.scene === sc && p.whole)) return `${sc} whole take`;
    const ns = [...new Set(picks.filter((p) => p.scene === sc).map((p) => plainTag(p.tag ?? String(p.n))))].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
    // `word`: each id as the page shows it (filmNumbers.ts idWord); the plan's id without it
    return `${sc} ${ns.length === 1 ? 'shot' : 'shots'} ${and(word ? ns.map((x) => word(sc, x)) : ns)}`;
  }).join(', ');
}

/** "2 shots", "1 whole take", "1 whole take and 2 shots": what is chosen, a take tried whole counted once. */
export function picksCountWords(picks: { src: string; whole?: boolean }[]): string {
  const takes = new Set(picks.filter((p) => p.whole).map((p) => p.src)).size;
  const shots = picks.filter((p) => !p.whole).length;
  const t = takes ? `${takes} whole ${takes === 1 ? 'take' : 'takes'}` : '';
  const sh = shots || !takes ? `${shots} ${shots === 1 ? 'shot' : 'shots'}` : '';
  return [t, sh].filter(Boolean).join(' and ');
}

/** The cut with every chosen shot in its place (putShot, one after the other; a shot that is the film's own already
 *  changes nothing and is left out). `idBase` names the clips put in (`<idBase>0`, `<idBase>1`… and their sounds with
 *  "a"), for a cut that is only shown; without it they get fresh ids. The note: putShot's own for one shot, else
 *  "4 shots from other takes put in the film: S2 shot 2, S5 shots 1 and 3, S7 shot 3". Undefined when nothing changes
 *  or a lock refuses one of them. */
export function withPicks(tl: Timeline, picks: Pick[], by: BySrc, names: Map<string, string>, idBase?: string, order?: string[]): (Edit & { ids: string[]; placed: (Pick & { clipId: string; at: number; frames: number })[] }) | undefined {
  let cur = tl;
  const ids: string[] = [];
  const placed: (Pick & { clipId: string; at: number; frames: number })[] = [];
  let note = '';
  const wholeDone = new Set<string>();
  // (picks added at one place named go there one after the other: the next goes where the last one ended)
  const addNext = new Map<number, number>();
  picks.forEach((p, i) => {
    const take = by.get(p.src);
    if (!take) return;
    if (p.whole) {
      // a take tried whole: all its shots at once, in the scene's place, the first time one of them comes
      if (wholeDone.has(p.src)) return;
      wholeDone.add(p.src);
      const w = putTake(cur, p.scene, take, names.get(p.src) ?? take.name, by, idBase !== undefined ? `${idBase}${i}w` : undefined, order, p.anchor);
      if (!w) return;
      cur = w.tl; note = w.note;
      for (const x of w.placed) { ids.push(x.clipId); placed.push({ scene: p.scene, n: x.n, src: p.src, ...(x.tag ? { tag: x.tag } : {}), whole: true, clipId: x.clipId, at: x.at, frames: x.frames }); }
      return;
    }
    const e = putShot(cur, p.scene, p.n, take, names.get(p.src) ?? take.name, by, idBase !== undefined ? `${idBase}${i}` : undefined, order, p.into, p.tag, p.at, { ...(p.inPlaceOf ? { inPlaceOf: p.inPlaceOf } : {}), ...(p.anchor !== undefined ? { anchor: p.anchor } : {}), ...(p.addAt !== undefined ? { addAt: addNext.get(p.addAt) ?? p.addAt } : {}) });
    if (!e) return;
    if (p.addAt !== undefined) addNext.set(p.addAt, e.at + e.frames);
    cur = e.tl; ids.push(e.clipId); note = e.note;
    placed.push({ ...p, clipId: e.clipId, at: e.at, frames: e.frames });
  });
  if (!placed.length) return undefined;
  // a later shot moved the earlier ones' places: read them from the cut as it ends up
  const v = mainTracks(cur).v;
  for (const x of placed) { const c = v?.clips.find((k) => k.id === x.clipId); if (c) x.at = startF(c, cur.fps); }
  const parts = placed.filter((x) => !x.whole);
  if (parts.length > 1 || (parts.length && wholeDone.size) || wholeDone.size > 1) note = `${wholeDone.size ? picksCountWords(placed) : `${placed.length} shots`} from other takes put in the film: ${picksWords(placed.map((x) => ({ scene: x.scene, n: x.into?.to ?? x.n, tag: x.into ? undefined : x.tag, whole: x.whole })), order)}`;
  return { tl: cur, note, ids, placed };
}
