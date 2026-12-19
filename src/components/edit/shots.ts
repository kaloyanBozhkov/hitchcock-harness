// The film in shots (13 Nov 2026, ASKS 16). A take is one generation with hard cuts inside it; the server
// finds them (src/server/edit/shots.ts). Here: the timeline with its picture and dialogue clips split at
// those cuts, the scenes it runs through, and the edit that puts one take's shot in another's place.
import type { Timeline, TimelineClip, TimelineTrack } from '@/server/types';
import { deleteClips, endF, lenF, refuse, speedOf, startF, toF, type ClipFrames, type Edit } from './model';
import { followFilm, isLine, rippleChange } from './subs';
import { TAKE_CHANGED, takeChanged } from './cleaned';
import { parseShotId } from './shotCols';
import type { ShotCount } from './shotCount';
import type { TakeMade } from './takeMade';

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
}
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
  const tags = ids && t.tags && t.tags.length === ids.length && new Set(t.tags).size === ids.length && t.tags.every((x, i) => parseShotId(x)?.n === ids![i]) ? t.tags : undefined;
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
export const shotOf = (t: TakeShots | undefined, n: number, tag?: string, fps?: number): Shot | undefined =>
  shotsOf(t, fps).find((s) => s.n === n && (tag === undefined || subTag(s) === tag || (!subTag(s) && tag === String(n))));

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
  if (c.plan) return undefined;
  const shots = shotsOf(by.get((c.src ?? '')));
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
export const sceneOf = (c: TimelineClip, by: BySrc): string | undefined => c.takeRef?.scene ?? c.scene ?? by.get((c.src ?? ''))?.scene;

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
  const shots = shotsOf(by.get((c.src ?? '')), fps);
  if (shots.length < 2) return seconds;
  const own = namedShot(c, shots, fps);
  const t = own ? [own] : touched(c, shots, fps);
  if (!t.length) return seconds;
  const a = t[0], b = t[t.length - 1];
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
    const raw = by.get((c.src ?? ''));
    if (!raw?.cuts || speedOf(c) !== 1) return [c];
    // the cuts on the cut's frame grid (shotEdge): each piece ends on the frame the next one starts on
    const take = onGrid(raw, fps);
    // already one shot (its name says which), only run on past its own frames: kept whole
    if (namedShot(c, shotsOf(take), fps)) return [c];
    const inner = take.cuts!.filter((b) => b > c.in + m && b < c.out - m);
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

/** Which shots of which takes the picture uses now: "<src>#<n>" (shotKey: "<src>#7a" for a shot with a letter). */
export function inFilm(tl: Timeline, by: BySrc): Set<string> {
  const out = new Set<string>();
  for (const c of mainTracks(tl).v?.clips ?? []) { const s = ownShotOf(c, by); if (s && !c.muted) out.add(shotKey(c.src ?? '', s)); }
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
  return e && { tl: e.tl, note: `${scene} shot ${tag ?? n} taken out of the film${takeName ? ` (${takeName})` : ''}` };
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

let seq = 0;
/** Put shot `n` of `take` where the scene's shot `n` sits now (or, when the cut has none, after the scene's
 *  earlier shots, else before its later ones; a scene with no clip in the cut at all goes where `sceneAnchor`
 *  puts it). The picture and its sound go in together; when the lengths differ everything after moves by the
 *  difference, on every track, markers too. `tag` ("7b"): the take's shot of that id among its shots of `n`; it takes
 *  the place of the shot of the same id when the film has one there, else of the whole shot `n`.
 *  A pick-up's shot goes where placeOfShot says: in place of the same pick-up's clips of that shot, else, for
 *  a new beat, beside its own other shots or at `playhead` (frames); the scene's own shots stay. */
export function putShot(tl0: Timeline, scene: string, n: number, take: TakeShots, takeName: string, by: BySrc, id?: string, order?: string[], into?: { to: number; layout: number }, tag?: string, playhead?: number): (Edit & { clipId: string; at: number; frames: number }) | undefined {
  // the shot's in and out on the cut's frame grid (shotEdge), so it meets the shots beside it in its take exactly
  const shot = shotOf(take, n, tag, tl0.fps);
  const tl = clone(tl0);
  const { v, a } = mainTracks(tl);
  if (!shot || !v) return undefined;
  const fps = tl.fps;
  // the place: the scene's shot `n`, or (a shot of another layout's take, or put in another place) `into.to`
  const to = into?.to ?? n;
  const where = into ? ({ kind: 'scene' } as const) : placeOfShot(tl, take, shot, by, playhead);
  if (where.kind === 'nowhere') return refuse(where.why);
  // the scene's clips: a new beat's are not any shot of the scene, so a scene's take never takes their place
  const mine = v.clips.filter((c) => sceneOf(c, by) === scene && !by.get(c.src ?? '')?.newBeat);
  const whole = where.kind === 'own' ? where.slot : where.kind === 'scene' ? mine.filter((c) => shotNo(c, by) === to) : [];
  const same = into || where.kind !== 'scene' ? [] : sameTag(whole, by, subTag(shot));
  const slot = same.length ? same : whole;
  let at: number, oldLen: number;
  if (where.kind === 'beside' || where.kind === 'playhead') {
    at = where.at;
    oldLen = 0;
  } else if (slot.length) {
    at = Math.min(...slot.map((c) => startF(c, fps)));
    oldLen = Math.max(...slot.map((c) => endF(c, fps))) - at;
  } else {
    const before = mine.filter((c) => (shotNo(c, by) ?? 0) < to);
    at = before.length ? Math.max(...before.map((c) => endF(c, fps))) : mine.length ? Math.min(...mine.map((c) => startF(c, fps))) : sceneAnchor(tl, by, scene, order);
    oldLen = 0;
  }
  const newLen = Math.max(1, toF(shot.out - shot.in, fps));
  const gone = new Set(slot.map((c) => c.id));
  const was = slot[0];
  if (was && slot.length === 1 && was.src === take.src && toF(was.in, fps) === toF(shot.in, fps) && lenF(was, fps) === newLen) return undefined;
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
  const clipId = id ?? `c${Date.now().toString(36)}${(seq++).toString(36)}`;
  const name = subTag(shot) ?? String(n);
  const clip: TimelineClip = { id: clipId, src: take.src, in: r6(shot.in), out: r6(shot.out), at: toS(at, fps), label: `${scene} · ${takeName} · shot ${name}`, takeRef: { scene, take: takeName },
    ...(into ? { shot: to, layout: into.layout } : {}) };
  v.clips.push(clip);
  v.clips.sort((x, y) => x.at - y.at);
  if (a) { a.clips.push({ ...clip, id: `${clipId}a`, ...(uncleaned ? { notCleaned: TAKE_CHANGED } : {}) }); a.clips.sort((x, y) => x.at - y.at); }
  const wasName = was?.takeRef?.take;
  const diff = d ? `, ${Math.abs(d)} f ${d > 0 ? 'longer' : 'shorter'}` : '';
  const moved = to !== n ? `${scene} shot ${to}: ${takeName} shot ${name}` : `${scene} shot ${name}: ${takeName}`;
  const how = where.kind === 'playhead' ? ' put in at the playhead' : wasName && wasName !== takeName ? ` in place of ${wasName}` : slot.length ? (slot.some((c) => c.plan) ? ' in place of its boards' : '') : ' added';
  return { tl, clipId, at, frames: newLen, note: `${moved}${how}${diff}${uncleaned ? ', its cleaned dialogue taken off: take changed' : ''}` };
}

/** A take put in a scene's place whole (a take cut differently from the film's take, shotPlan.ts):
 *  every clip of the scene on the main picture track (its boards too; a new beat's clips stay, as putShot leaves them)
 *  and the sound under each go, and the take's shots go in their place, in the take's own order, one clip a shot, each
 *  with its sound; a scene with no clip in the cut goes where `sceneAnchor` puts it. When the lengths differ everything
 *  after moves by the difference, on every track, markers and subtitles too, as putShot does. Refused when a track is
 *  locked, or when another clip sits among the scene's (the scene is not one run of the film). Undefined when the
 *  scene already plays the whole take as it is. */
export function putTake(tl0: Timeline, scene: string, take: TakeShots, takeName: string, by: BySrc, idBase?: string, order?: string[]): (Edit & { placed: { n: number; tag?: string; clipId: string; at: number; frames: number }[] }) | undefined {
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
    at = sceneAnchor(tl, by, scene, order);
    oldLen = 0;
  }
  const lens = shots.map((s) => Math.max(1, toF(s.out - s.in, fps)));
  const newLen = lens.reduce((x, y) => x + y, 0);
  // the scene already plays the whole take, shot for shot
  if (slot.length === shots.length && slot.every((c, i) => c.src === take.src && toF(c.in, fps) === toF(shots[i].in, fps) && lenF(c, fps) === lens[i])) return undefined;
  const lock = v.locked ? v : a?.locked ? a : newLen !== oldLen ? tl0.tracks.find((t) => t.locked && t.clips.some((c) => startF(c, fps) >= at + oldLen)) : undefined;
  if (lock) {
    const why = lock === v || lock === a ? `${lock.id} ${lock.name} is locked: unlock it to change this scene.`
      : `${lock.id} ${lock.name} is locked and has clips after this scene: they would stay where they are while everything else moves, out of step with the picture. Unlock it first.`;
    return refuse(why);
  }
  const gone = new Set(slot.map((c) => c.id));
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
  shots.forEach((s, k) => {
    const clipId = `${base}-${k}`;
    const name = subTag(s) ?? String(s.n);
    const clip: TimelineClip = { id: clipId, src: take.src, in: r6(s.in), out: r6(s.out), at: toS(f, fps), label: `${scene} · ${takeName} · shot ${name}`, takeRef: { scene, take: takeName } };
    v.clips.push(clip);
    if (a) a.clips.push({ ...clip, id: `${clipId}a`, ...(uncleaned ? { notCleaned: TAKE_CHANGED } : {}) });
    placed.push({ n: s.n, ...(subTag(s) ? { tag: subTag(s) } : {}), clipId, at: f, frames: lens[k] });
    f += lens[k];
  });
  v.clips.sort((x, y) => x.at - y.at);
  if (a) a.clips.sort((x, y) => x.at - y.at);
  const wasName = slot.find((c) => !c.plan)?.takeRef?.take;
  const diff = d ? `, ${Math.abs(d)} f ${d > 0 ? 'longer' : 'shorter'}` : '';
  const how = !slot.length ? ' added' : wasName && wasName !== takeName ? ` in place of ${wasName}` : slot.some((c) => c.plan) ? ' in place of its boards' : ' in its place';
  return { tl, placed, note: `${scene}: the whole of ${takeName} (${shots.length} ${shots.length === 1 ? 'shot' : 'shots'})${how}${diff}${uncleaned ? ', its cleaned dialogue taken off: take changed' : ''}` };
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
  whole?: boolean }

/** The key of a chosen shot, as the Takes view's cells name theirs: "<src>#<n>", "<src>#7b". */
export const pickKey = (p: { src: string; n: number; tag?: string }): string => `${p.src}#${p.tag ?? p.n}`;
/** Two chosen shots that go in the same place of the film, so only one of them can be chosen: the same scene and
 *  column, unless both have a letter and the letters differ ("7a" and "7b" go side by side). */
export const samePlace = (a: Pick, b: Pick): boolean =>
  a.scene === b.scene && (a.whole || b.whole
    // a take tried whole fills the whole scene: any other take's shot there is in its place; its own shots are not
    ? a.src !== b.src || pickKey(a) === pickKey(b)
    : (a.into?.to ?? a.n) === (b.into?.to ?? b.n) && (!!a.into || !!b.into || !a.tag || !b.tag || a.tag === b.tag));

/** "S2 shot 2, S5 shots 1 and 3, S7 shots 7a and 7b": the shots by scene, in the film's order of scenes. */
export function picksWords(picks: { scene: string; n: number; tag?: string; whole?: boolean }[], order?: string[]): string {
  const scenes = sceneOrder(picks.map((p) => p.scene));
  const list = order ? [...scenes].sort((a, b) => (order.indexOf(a) + 1 || 1e9) - (order.indexOf(b) + 1 || 1e9) || a.localeCompare(b, undefined, { numeric: true })) : scenes;
  const and = (xs: string[]) => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);
  return list.map((sc) => {
    // a take tried whole is said as one: "S10 whole take"
    if (picks.some((p) => p.scene === sc && p.whole)) return `${sc} whole take`;
    const ns = [...new Set(picks.filter((p) => p.scene === sc).map((p) => p.tag ?? String(p.n)))].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
    return `${sc} ${ns.length === 1 ? 'shot' : 'shots'} ${and(ns)}`;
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
  picks.forEach((p, i) => {
    const take = by.get(p.src);
    if (!take) return;
    if (p.whole) {
      // a take tried whole: all its shots at once, in the scene's place, the first time one of them comes
      if (wholeDone.has(p.src)) return;
      wholeDone.add(p.src);
      const w = putTake(cur, p.scene, take, names.get(p.src) ?? take.name, by, idBase !== undefined ? `${idBase}${i}w` : undefined, order);
      if (!w) return;
      cur = w.tl; note = w.note;
      for (const x of w.placed) { ids.push(x.clipId); placed.push({ scene: p.scene, n: x.n, src: p.src, ...(x.tag ? { tag: x.tag } : {}), whole: true, clipId: x.clipId, at: x.at, frames: x.frames }); }
      return;
    }
    const e = putShot(cur, p.scene, p.n, take, names.get(p.src) ?? take.name, by, idBase !== undefined ? `${idBase}${i}` : undefined, order, p.into, p.tag, p.at);
    if (!e) return;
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
