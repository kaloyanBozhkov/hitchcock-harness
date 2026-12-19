// A take's shot, or a whole take, dragged from the Takes view onto the timeline ("I'd like to
// be able to drag a take into the timeline from the takes view"). Pure: the clips a dragged shot or take becomes, and
// the edit that lays them on the lane they were dropped on. They land the way a file dropped from the Files list does
// (placeFile.ts): at the line, in a free place only (a picture is refused where one already sits; nothing moves), and
// the take's sound comes with its picture as `putShot` and `placeFile` bring it: the same clip on the dialogue track
// when the picture went on the main picture track, else on the effects and music tracks. Each picture clip and its
// sound carry the same `link` id, so they move, trim, split and go together on whatever tracks they landed.
//
// On the main picture track a drop also means where it lands among the shots ("I should be able
// to drop it straight in the place of another take if I drag the mouse in the middle of that shot … If I drag it
// anywhere in between two shots, then it drops in between those two shots"): held over a clip's body it replaces that
// clip (`dropTake`, through putShot's `inPlaceOf`, so the clip's edit is remembered and a take that played there before
// comes back as it was), held near a join it goes between the two clips and what follows moves later. A free place, and
// every other track, stay as above.
import type { Timeline, TimelineClip, TimelineTrack } from '@/server/types';
import { smpte } from '@/components/lib/format';
import { clipName, endF, lenF, mainTrackIds, newLink, sideTrack, startF, takeRefusal, toF, type ClipRef, type Edit } from './model';
import { fileFrames, makeTrack, trackForFile } from './placeFile';
import { mainTracks, putShot, shotOf, shotScene, shotsOf, subTag, takeFile, type BySrc, type TakeShots } from './shots';
import { followFilm, rippleChange } from './subs';

const r6 = (s: number) => Math.round(s * 1e6) / 1e6;
const toS = (f: number, fps: number) => Math.round((f / fps) * 1e6) / 1e6;
const clone = (tl: Timeline): Timeline => JSON.parse(JSON.stringify(tl)) as Timeline;

/** What is being dragged: one shot of a take (`n`, and `tag` for a shot with a letter, "7b"), or the whole take. */
export interface TakeDrag { t: TakeShots; n?: number; tag?: string }

/** The clips a dragged shot or take becomes, each `at` in frames from where the first one starts (as a frame count in
 *  `at`, turned into seconds when placed), labelled and tagged as `putShot` labels a shot it puts in the film
 *  ("S6 · take 1 · shot 2", `takeRef` its scene and take), so the shot menus know them. A whole take is one clip a shot,
 *  cut at its cuts; a take whose cuts are not read yet is one clip of its whole file ("S6 · take 1"), split at its shots
 *  once they are known, as every clip of a take is (shotTimeline). */
export function takePieces(d: TakeDrag, takeName: string, fps: number): { clips: (TimelineClip & { f: number })[]; frames: number; label: string } | { error: string } {
  const { t } = d;
  const base = `${t.scene} · ${takeName}`;
  const ref = { scene: t.scene, take: takeName };
  // the shots on the cut's frame grid (shots.ts shotEdge): the pieces of a whole take meet exactly
  const shots = shotsOf(t, fps);
  if (d.n !== undefined) {
    const s = shotOf(t, d.n, d.tag, fps);
    if (!s) return { error: `${base} has no shot ${d.tag ?? d.n} now.` };
    const label = `${base} · shot ${subTag(s) ?? s.n}`;
    const clip = { id: 'new', src: t.src, in: r6(s.in), out: r6(s.out), at: 0, label, takeRef: ref, f: 0 };
    return { clips: [clip], frames: Math.max(1, toF(s.out - s.in, fps)), label };
  }
  if (!shots.length) {
    if (!t.seconds) return { error: `The length of ${base} is not known yet, so it cannot be placed. Try again in a moment.` };
    const frames = fileFrames(t.seconds, fps);
    if (frames < 1) return { error: `${base} is shorter than a frame.` };
    return { clips: [{ id: 'new', src: t.src, in: 0, out: r6(frames / fps), at: 0, label: base, takeRef: ref, f: 0 }], frames, label: base };
  }
  const f0 = toF(shots[0].in, fps);
  const clips = shots.map((s) => ({ id: 'new', src: t.src, in: r6(s.in), out: r6(s.out), at: 0, label: `${base} · shot ${subTag(s) ?? s.n}`, takeRef: ref, f: toF(s.in, fps) - f0 }));
  const last = shots[shots.length - 1];
  return { clips, frames: Math.max(1, clips[clips.length - 1].f + toF(last.out - last.in, fps)), label: base };
}

let seq = 0;
/** The dragged shot or take laid on picture track `trackId` from frame `f`, its sound with it, as one edit. Refused
 *  (with why) on a locked track, a track of another kind, or where a picture already sits on any frame it would cover. */
export function placeTake(tl0: Timeline, d: TakeDrag, takeName: string, trackId: string, f: number): { edit?: Edit & { ref: ClipRef; refs: ClipRef[] }; error?: string } {
  const fps = tl0.fps;
  const p = takePieces(d, takeName, fps);
  if ('error' in p) return { error: p.error };
  const tl = clone(tl0);
  const v = tl.tracks.find((x) => x.id === trackId);
  if (!v) return { error: 'That track is not in this cut.' };
  if (v.kind !== 'video') return { error: `${v.id} ${v.name} is not a picture track: a take goes on a picture track.` };
  if (v.locked) return { error: `${v.id} ${v.name} is locked.` };
  const at = Math.max(0, Math.round(f));
  const placed = p.clips.map(({ f: k, ...c }) => ({ ...c, at: toS(at + k, fps) }));
  const from = at, to = Math.max(...placed.map((c) => endF(c, fps)));
  const free = (clips: TimelineClip[]) => !clips.some((k) => startF(k, fps) < to && endF(k, fps) > from);
  if (!free(v.clips)) return { error: `No room on ${v.id} ${v.name} there: a clip already sits at that point. Drop it on a free place, or on another picture track.` };
  // the take's sound: the dialogue track when the picture is on the main picture track, else an effects or music track;
  // a sound already there sends it to the track beside (as a pasted sound goes)
  const main = mainTrackIds(tl);
  const mainA = tl.tracks.find((x) => x.kind === 'audio' && main.has(x.id));
  let a = trackForFile(tl, 'audio', main.has(v.id) ? [mainA?.id] : [], from, to) ?? makeTrack(tl, 'audio');
  let beside = '';
  if (!free(a.clips)) {
    const side = sideTrack(tl, a, from, to);
    if (!side) return { error: `No room for its sound on ${a.id} ${a.name} or the tracks beside it there.` };
    beside = `, beside ${a.name} where a sound already is`;
    a = side;
  }
  const stamp = `d${Date.now().toString(36)}${(seq++).toString(36)}`;
  const refs: ClipRef[] = [];
  placed.forEach((c, i) => {
    const id = `${stamp}${placed.length > 1 ? `-${i + 1}` : ''}`;
    const link = newLink();
    v.clips.push({ ...c, id, link });
    a.clips.push({ ...c, id: `${id}a`, link });
    refs.push({ trackId: v.id, clipId: id });
  });
  for (const t of [v, a]) t.clips.sort((x, y) => startF(x, fps) - startF(y, fps));
  const shots = placed.length > 1 ? ` (${placed.length} shots)` : '';
  const note = `${p.label}${shots} placed at ${smpte(at / fps, fps)} on ${v.id}, its sound on ${a.id}${beside}`;
  return { edit: { tl, note, ref: refs[0], refs } };
}

// ---- a drop on the main picture track's shots, on a clip's body (replace) or near a join (insert)

/** How near a join the pointer must be for a drop to go between the two clips, in pixels into each clip from the join:
 *  12 px; on a narrow clip a quarter of its width (never under 4 px), and never more than a third of it, so even a short
 *  clip keeps a middle that replaces it. */
export const JOIN_PX = 12;
export const JOIN_MIN_PX = 4;
export const joinZone = (w: number): number => Math.max(0, Math.min(JOIN_PX, Math.max(JOIN_MIN_PX, w / 4), w / 3));

/** What a drop held at a point of the main picture track means: `replace` that clip (`from`–`to`, its frames), or
 *  `insert` at frame `f`, between `left` and `right` (either missing at the film's start or end, or by a gap). */
export type DropAim = { kind: 'replace'; clipId: string; from: number; to: number } | { kind: 'insert'; f: number; left?: string; right?: string };

/** The meaning of a drop at `fx` (frames from the film's start, fractional: where the pointer is) on track `trackId`
 *  at zoom `z` (pixels a frame). Undefined off the main picture track or over no clip there (a free place: the drop is
 *  placeTake's, at the line). */
export function dropAim(tl: Timeline, trackId: string, fx: number, z: number): DropAim | undefined {
  const v = mainTracks(tl).v;
  if (!v || v.id !== trackId || !(z > 0)) return undefined;
  const fps = tl.fps;
  const x = fx * z;
  const cs = [...v.clips].sort((p, q) => startF(p, fps) - startF(q, fps));
  const c = cs.find((k) => startF(k, fps) * z <= x && x < endF(k, fps) * z);
  if (!c) return undefined;
  const s = startF(c, fps), e = endF(c, fps);
  const j = joinZone((e - s) * z);
  if (x - s * z < j) return { kind: 'insert', f: s, left: cs.find((k) => k !== c && Math.abs(endF(k, fps) - s) <= 1)?.id, right: c.id };
  if (e * z - x <= j) return { kind: 'insert', f: e, left: c.id, right: cs.find((k) => k !== c && Math.abs(startF(k, fps) - e) <= 1)?.id };
  return { kind: 'replace', clipId: c.id, from: s, to: e };
}

const quote = (c: TimelineClip | undefined) => (c ? `“${clipName(c)}”` : '');
const lenWords = (d: number) => (d ? `, ${Math.abs(d)} f ${d > 0 ? 'longer' : 'shorter'}` : '');

/** Lay `pieces` (from takePieces) on the main picture track at frame `at` of `tl` (changed in place), moving everything
 *  from `at` on, on every track, markers and subtitles too, later by their length, each piece's sound with it on the
 *  dialogue track (beside it where a sound runs across the place). Why not, when a lock or a full row refuses it. */
function insertPieces(tl: Timeline, pieces: (TimelineClip & { f: number })[], frames: number, at: number): { refs: ClipRef[]; a: TimelineTrack; beside: string; moved: boolean } | { error: string } {
  const fps = tl.fps;
  const { v } = mainTracks(tl);
  if (!v) return { error: 'This cut has no picture track.' };
  if (v.locked) return { error: `${v.id} ${v.name} is locked.` };
  const lock = tl.tracks.find((t) => t.locked && t.clips.some((c) => startF(c, fps) >= at));
  if (lock) return { error: `${lock.id} ${lock.name} is locked and has clips after this place: they would stay where they are while everything else moves later, out of step with the picture. Unlock it first.` };
  const moved = tl.tracks.some((t) => t.clips.some((c) => startF(c, fps) >= at)) || tl.markers.some((mk) => toF(mk.at, fps) >= at);
  for (const t of tl.tracks) if (t.kind === 'captions') followFilm(t, rippleChange(at, frames), fps);
  for (const t of tl.tracks) if (t.kind !== 'captions') for (const c of t.clips) if (startF(c, fps) >= at) c.at = toS(startF(c, fps) + frames, fps);
  for (const mk of tl.markers) if (toF(mk.at, fps) >= at) mk.at = toS(toF(mk.at, fps) + frames, fps);
  const placed = pieces.map(({ f: k, ...c }) => ({ ...c, at: toS(at + k, fps) }));
  const from = at, to = at + frames;
  const free = (clips: TimelineClip[]) => !clips.some((k) => startF(k, fps) < to && endF(k, fps) > from);
  const main = mainTrackIds(tl);
  let a = tl.tracks.find((x) => x.kind === 'audio' && main.has(x.id) && !x.locked && !x.cleanedFrom) ?? makeTrack(tl, 'audio');
  let beside = '';
  if (!free(a.clips)) {
    const side = sideTrack(tl, a, from, to);
    if (!side) return { error: `No room for its sound on ${a.id} ${a.name} or the tracks beside it there.` };
    beside = `, beside ${a.name} where a sound runs across the place`;
    a = side;
  }
  const stamp = `d${Date.now().toString(36)}${(seq++).toString(36)}`;
  const refs: ClipRef[] = [];
  placed.forEach((c, i) => {
    const id = `${stamp}${placed.length > 1 ? `-${i + 1}` : ''}`;
    const link = newLink();
    v.clips.push({ ...c, id, link });
    a.clips.push({ ...c, id: `${id}a`, link });
    refs.push({ trackId: v.id, clipId: id });
  });
  for (const t of tl.tracks) t.clips.sort((x, y) => startF(x, fps) - startF(y, fps));
  return { refs, a, beside, moved };
}

/** Where else in the film the clips `ids` play the same frames of their file (two frames or more), as times. */
function alsoPlays(tl: Timeline, ids: string[]): string[] {
  const fps = tl.fps;
  const v = mainTracks(tl).v;
  if (!v) return [];
  const mine = v.clips.filter((c) => ids.includes(c.id));
  const out = v.clips.filter((k) => !ids.includes(k.id) && !k.plan && !k.muted && mine.some((c) => takeFile(c) === takeFile(k) && (Math.min(c.out, k.out) - Math.max(c.in, k.in)) * fps >= 2));
  return [...new Set(out.sort((p, q) => p.at - q.at).map((k) => smpte(k.at, fps)))];
}

/** The dragged shot or take dropped on the main picture track with meaning `aim` (dropAim), as one edit:
 *  - `replace`: in place of that clip, through putShot's `inPlaceOf` (the clip's edit is kept on the new one, a take
 *    that played there before comes back with its earlier edit; the clip's sound, linked or in step on A1, goes with
 *    it; everything after moves by the difference in length). A whole take: its first shot takes the clip's place and
 *    the rest follow it, what comes after moving later;
 *  - `insert`: between the two clips at the join, everything from there on moving later by its length.
 *  A shot that plays elsewhere in the film already is laid all the same (the drag is the user's decision) and the words
 *  say it plays twice now (`twice`). Refused, with why, on a lock, or when the clip is gone. */
export function dropTake(tl0: Timeline, d: TakeDrag, takeName: string, by: BySrc, aim: DropAim): { edit?: Edit & { ref: ClipRef; refs: ClipRef[]; twice?: boolean }; error?: string } {
  const fps = tl0.fps;
  const p = takePieces(d, takeName, fps);
  if ('error' in p) return { error: p.error };
  const { t } = d;
  const v0 = mainTracks(tl0).v;
  if (!v0) return { error: 'This cut has no picture track.' };
  const shots = shotsOf(t, fps);
  const count = p.clips.length > 1 ? ` (${p.clips.length} shots)` : '';
  let tl: Timeline, refs: ClipRef[], note: string;
  if (aim.kind === 'replace') {
    const target = v0.clips.find((c) => c.id === aim.clipId);
    if (!target) return { error: 'That clip is no longer in the cut.' };
    const shot = d.n !== undefined ? shotOf(t, d.n, d.tag, fps) : shots[0];
    if (!shot) return { error: d.n !== undefined ? `${t.scene} · ${takeName} has no shot ${d.tag ?? d.n} now.` : `The shots of ${t.scene} · ${takeName} are not read yet, so it cannot take a clip's place. Drop it on a join or a free place, or try again in a moment.` };
    takeRefusal();
    const e = putShot(tl0, shotScene(t, shot), shot.n, t, takeName, by, undefined, undefined, undefined, subTag(shot), undefined, { inPlaceOf: [target.id], here: true });
    if (!e) return { error: takeRefusal() ?? `${p.label} already plays there as it is.` };
    tl = e.tl;
    // the clip's own sound wherever it went (linked to it, on another track: dragged over its neighbour)
    if (target.link) for (const x of tl.tracks) if (x.kind === 'audio' && !x.locked) x.clips = x.clips.filter((c) => c.link !== target.link || takeFile(c) !== takeFile(target));
    const vId = mainTracks(tl).v!.id;
    refs = e.ids.map((clipId) => ({ trackId: vId, clipId }));
    let more = 0;
    if (d.n === undefined && p.clips.length > 1) {
      // the rest of the take after its first shot (as it was laid, its earlier edit perhaps), what follows moving later
      const rest = p.clips.slice(1);
      const f0 = rest[0].f;
      more = p.frames - f0;
      const r = insertPieces(tl, rest.map((c) => ({ ...c, f: c.f - f0 })), more, e.at + e.frames);
      if ('error' in r) return { error: r.error };
      refs.push(...r.refs);
    }
    const tail = /(, with your earlier edit put back|, laid whole:|, its cleaned dialogue taken off)[\s\S]*$/.exec(e.note)?.[0] ?? '';
    note = `replaced ${quote(target)} at ${smpte(aim.from / fps, fps)} on ${vId} with ${p.label}${count}${lenWords(e.frames + more - lenF(target, fps))}${tail}`;
  } else {
    tl = clone(tl0);
    const v = mainTracks(tl).v!;
    const at = Math.max(0, Math.round(aim.f));
    const r = insertPieces(tl, p.clips, p.frames, at);
    if ('error' in r) return { error: r.error };
    refs = r.refs;
    const L = v0.clips.find((c) => c.id === aim.left), R = v0.clips.find((c) => c.id === aim.right);
    const where = L && R ? `between ${quote(L)} and ${quote(R)}` : R ? `before ${quote(R)}` : L ? `after ${quote(L)}` : 'there';
    note = `put ${p.label}${count} ${where} at ${smpte(at / fps, fps)} on ${v.id}, its sound on ${r.a.id}${r.beside}${r.moved ? `; what follows moved ${p.frames} f later` : ''}`;
  }
  const also = alsoPlays(tl, refs.map((r) => r.clipId));
  if (also.length) note += `; it plays twice now (also at ${also.join(', ')})`;
  return { edit: { tl, note, ref: refs[0], refs, ...(also.length ? { twice: true } : {}) } };
}
