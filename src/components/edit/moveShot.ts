// A clip of the main picture track dragged along it onto the film's other shots (the user asking for ASKS
// 184: "If I drag a cut anywhere in the picture tab, it should just put it in the place of the one. … I should be able
// to drop it straight in the place of another take if I drag the mouse in the middle of that shot … If I drag it
// anywhere in between two shots, then it drops in between those two shots. I think having the ability to freely move
// the takes onto the timeline, in a way where I can add and replace, is the way to go"). Built for the Takes view's drag
// first (dragTake.ts); here for a clip already on V1, which went over its neighbour onto V2 and left black behind
// ("moved S3 · FIX-S3-gull take 1 · shot 3 −330 f, now over its neighbour on V2").
//   - held over another clip's body (dragTake.ts dropAim's zones): it replaces that clip. The dragged clip goes exactly
//     as it is (trim, speed, pieces, label, its own sound as it sits beside it, its subtitle lines); the clip it lands on
//     and that clip's sound go, remembered on it (editMemory.ts), so a take put back there comes back as it was; the
//     place it came from closes up;
//   - held near a join: it is taken out of its place (which closes up) and put between the two clips;
//   - on the join it already sits at: nothing; over no other clip: the page's plain move (model.ts moveClip).
// A run of touching clips of V1 selected and dragged together (with their own sounds) goes as one piece. Every other
// track follows the picture as a ripple does: what is after a place moves by what went or came there; a sound running
// across a place does not move, and the placement check says so. One edit, so one undo. Pure.
import type { Timeline, TimelineClip, TimelineTrack } from '@/server/types';
import { smpte } from '@/components/lib/format';
import { clipName, endF, findClip, lenF, refuse, sideTrack, startF, toF, withPartners, type ClipRef, type Edit } from './model';
import { carried, KEEP_MAX, keptOf, ownSounds } from './editMemory';
import { twinOf } from './cleaned';
import { dropAim, type DropAim } from './dragTake';
import { mainTracks, takeFile, type BySrc } from './shots';
import { followFilm, isLine, rippleChange } from './subs';

const toS = (f: number, fps: number) => Math.round((f / fps) * 1e6) / 1e6;
const clone = (tl: Timeline): Timeline => JSON.parse(JSON.stringify(tl)) as Timeline;

/** What a clip move held at a point of V1 means: `replace` or `insert` (dropAim's), or `stay` (the join it sits at). */
export type MoveAim = DropAim | { kind: 'stay' };

/** The clips `ids` (on the main picture track) as one run of touching clips, in order; undefined when they are not. */
export function runOf(tl: Timeline, ids: string[]): TimelineClip[] | undefined {
  const v = mainTracks(tl).v;
  const fps = tl.fps;
  const cs = ids.map((id) => v?.clips.find((c) => c.id === id)).filter((c): c is TimelineClip => !!c).sort((a, b) => startF(a, fps) - startF(b, fps));
  if (!cs.length || cs.length !== new Set(ids).size) return undefined;
  for (let k = 1; k < cs.length; k++) if (Math.abs(startF(cs[k], fps) - endF(cs[k - 1], fps)) > 1) return undefined;
  return cs;
}

/** The meaning of the clips `ids` (one run on V1) held with the pointer at `fx` (frames, fractional) at zoom `z`: the
 *  other clips' zones as dropAim gives them, the run itself left out; undefined over no other clip. */
export function moveAim(tl: Timeline, ids: string[], fx: number, z: number): MoveAim | undefined {
  const v = mainTracks(tl).v;
  const run = runOf(tl, ids);
  if (!v || !run) return undefined;
  const fps = tl.fps;
  const mine = new Set(run.map((c) => c.id));
  const rest: Timeline = { ...tl, tracks: tl.tracks.map((t) => (t === v ? { ...t, clips: t.clips.filter((c) => !mine.has(c.id)) } : t)) };
  const a = dropAim(rest, v.id, fx, z);
  if (!a) return undefined;
  const s0 = startF(run[0], fps), e0 = endF(run[run.length - 1], fps);
  if (a.kind === 'insert' && (a.f === s0 || a.f === e0)) return { kind: 'stay' };
  return a;
}

/** The selection a group drag holds, when it is one run of touching V1 clips with only their own sound and cleaned
 *  versions besides: the run's ids; else undefined (the group moves as before). */
export function groupRun(tl: Timeline, refs: ClipRef[]): string[] | undefined {
  const v = mainTracks(tl).v;
  if (!v) return undefined;
  const pics = [...new Set(refs.filter((r) => r.trackId === v.id).map((r) => r.clipId))];
  if (!pics.length || !runOf(tl, pics)) return undefined;
  const theirs = new Set(withPartners(tl, pics.map((clipId) => ({ trackId: v.id, clipId }))).map((r) => `${r.trackId}:${r.clipId}`));
  return refs.every((r) => r.trackId === v.id || theirs.has(`${r.trackId}:${r.clipId}`)) ? pics : undefined;
}

interface Piece { track: string; clip: TimelineClip; rel: number }

/** What goes with the picture clips `pics` of V1 when they move or go: their partner and cleaned versions (as a move
 *  takes them), their own sound on any track (ownSounds) that is not set apart (`unlinked`), and the cleaned version of
 *  each; with `lines`, the subtitle lines lying wholly inside them. `rel`: frames from `s0`. */
function piecesOf(tl: Timeline, pics: TimelineClip[], s0: number, lines: boolean): Piece[] {
  const fps = tl.fps;
  const v = mainTracks(tl).v!;
  const keys = new Map<string, Piece>();
  const add = (r: ClipRef) => {
    const f = findClip(tl, r);
    if (f && !keys.has(`${r.trackId}:${r.clipId}`)) keys.set(`${r.trackId}:${r.clipId}`, { track: r.trackId, clip: f.clip, rel: startF(f.clip, fps) - s0 });
  };
  for (const r of withPartners(tl, pics.map((c) => ({ trackId: v.id, clipId: c.id })))) add(r);
  for (const s of ownSounds(tl, pics)) {
    if (s.clip.unlinked || s.track.locked) continue;
    add({ trackId: s.track.id, clipId: s.clip.id });
    const tw = twinOf(tl, { trackId: s.track.id, clipId: s.clip.id });
    if (tw) add(tw);
  }
  if (lines) {
    const e0 = Math.max(...pics.map((c) => endF(c, fps)));
    for (const t of tl.tracks) if (t.kind === 'captions' && !t.locked) for (const c of t.clips) if (isLine(c) && startF(c, fps) >= s0 && endF(c, fps) <= e0) add({ trackId: t.id, clipId: c.id });
  }
  return [...keys.values()];
}

/** Everything from frame `from` on, on every unlocked track, `d` frames later (earlier when d < 0),
 *  subtitle lines following the film, markers too. */
function ripple(tl: Timeline, from: number, d: number) {
  if (!d) return;
  const fps = tl.fps;
  for (const t of tl.tracks) {
    if (t.locked) continue;
    if (t.kind === 'captions') { followFilm(t, rippleChange(from, d), fps); continue; }
    for (const c of t.clips) if (startF(c, fps) >= from) c.at = toS(Math.max(0, startF(c, fps) + d), fps);
  }
  for (const mk of tl.markers) if (toF(mk.at, fps) >= from) mk.at = toS(Math.max(0, toF(mk.at, fps) + d), fps);
}

const quote = (c: TimelineClip | undefined) => (c ? `“${clipName(c)}”` : '');

/** The clips `ids` (one run of V1; one clip, mostly) moved as `aim` says (moveAim): in place of the clip there, or
 *  between the two clips at a join, their old place closing up (see the head). `by` (the takes as the page reads them)
 *  only adds the replaced take's length and cuts to its memory, for telling later whether its file changed. Undefined
 *  for nothing to do (the join it sits at); refused, with why, on a lock. */
export function moveOnto(tl0: Timeline, ids: string[], aim: MoveAim, by?: BySrc): (Edit & { ref: ClipRef }) | undefined {
  if (aim.kind === 'stay') return undefined;
  const fps = tl0.fps;
  const v0 = mainTracks(tl0).v;
  const run0 = runOf(tl0, ids);
  if (!v0 || !run0) return undefined;
  const s0 = startF(run0[0], fps), len = endF(run0[run0.length - 1], fps) - s0;
  const target0 = aim.kind === 'replace' ? v0.clips.find((c) => c.id === aim.clipId) : undefined;
  if (aim.kind === 'replace' && (!target0 || run0.includes(target0))) return undefined;
  if (aim.kind === 'insert' && (aim.f === s0 || aim.f === s0 + len)) return undefined;
  // a locked track is never changed, and one with clips after the first place that changes would be left out of step
  const lo = Math.min(s0, target0 ? startF(target0, fps) : aim.kind === 'insert' ? aim.f : s0);
  const lock = v0.locked ? v0 : tl0.tracks.find((t) => t.locked && t.clips.some((c) => startF(c, fps) >= lo));
  if (lock) return refuse(lock === v0 ? `${v0.id} ${v0.name} is locked: unlock it to move this shot.` : `${lock.id} ${lock.name} is locked and has clips after this place: they would stay where they are while everything else moves, out of step with the picture. Unlock it first.`);

  const tl = clone(tl0);
  const v = mainTracks(tl).v!;
  const run = run0.map((c) => v.clips.find((x) => x.id === c.id)!);
  const mine = piecesOf(tl, run, s0, true);
  const gone = (ps: Piece[]) => { const k = new Set(ps.map((p) => `${p.track}:${p.clip.id}`)); for (const t of tl.tracks) t.clips = t.clips.filter((c) => !k.has(`${t.id}:${c.id}`)); };
  // 1. the run and what goes with it out of the film, its place closing up (on every track, as a delete with ripple)
  gone(mine);
  // (the bookmarks on it go with it)
  const marks = tl.markers.filter((mk) => toF(mk.at, fps) >= s0 && toF(mk.at, fps) < s0 + len).map((mk) => ({ mk, rel: toF(mk.at, fps) - s0 }));
  tl.markers = tl.markers.filter((mk) => !marks.some((x) => x.mk === mk));
  ripple(tl, s0 + len, -len);
  const back = (f: number) => (f >= s0 + len ? f - len : f);
  // 2. where it goes, in the cut closed up
  let at: number, note: string, memo: TimelineClip['was'] | undefined;
  const what = run0.length === 1 ? quote(run0[0]) : `${run0.length} clips (${quote(run0[0])} to ${quote(run0[run0.length - 1])})`;
  if (target0) {
    const t = v.clips.find((c) => c.id === target0.id)!;
    at = startF(t, fps);
    const tLen = lenF(t, fps);
    // the clip landed on and its sound go, kept as the user had it on the clip that takes its place (editMemory.ts)
    const take = by?.get(takeFile(t) ?? '');
    const fresh = !t.plan && takeFile(t) ? keptOf(tl, [t], { src: takeFile(t)!, scene: t.takeRef?.scene ?? take?.scene ?? '', take: t.takeRef?.take ?? take?.name ?? '', ...(take?.seconds !== undefined ? { seconds: take.seconds } : {}), ...(take?.cuts ? { cuts: take.cuts } : {}) }) : undefined;
    const own = run0[0].was ?? [];
    const kept = carried(fresh, [t], takeFile(run0[0]) ?? '');
    memo = [...kept, ...own.filter((e) => !kept.some((k) => k.id === e.id))].slice(0, KEEP_MAX);
    // (its subtitle lines too: they were its words)
    gone([{ track: v.id, clip: t, rel: 0 }, ...piecesOf(tl, [t], at, true).filter((p) => p.clip !== t)]);
    ripple(tl, at + tLen, len - tLen);
    note = `moved ${what} in place of ${quote(target0)} at ${smpte(at / fps, fps)} on ${v.id}; its old place closed, the film ${tLen} f shorter`;
  } else {
    const ins = aim as Extract<DropAim, { kind: 'insert' }>;
    at = back(ins.f);
    ripple(tl, at, len);
    const L = v0.clips.find((c) => c.id === ins.left), R = v0.clips.find((c) => c.id === ins.right);
    const where = L && R ? `between ${quote(L)} and ${quote(R)}` : R ? `before ${quote(R)}` : L ? `after ${quote(L)}` : 'there';
    note = `moved ${what} ${where} at ${smpte(at / fps, fps)} on ${v.id}; its old place closed`;
  }
  // 3. the run and what goes with it laid there as it was, each on its own track; a sound whose spot is taken goes on
  // the track beside (as a moved sound does), a subtitle line that would sit on another is left out and said
  const said: string[] = [];
  for (const p of mine.sort((a, b) => (a.track === v.id ? -1 : b.track === v.id ? 1 : 0))) {
    let t: TimelineTrack | undefined = tl.tracks.find((x) => x.id === p.track);
    if (!t) continue;
    const from = Math.max(0, at + p.rel), to = from + lenF(p.clip, fps);
    const c: TimelineClip = { ...p.clip, at: toS(from, fps) };
    const taken = (x: TimelineTrack) => x.clips.some((k) => startF(k, fps) < to && endF(k, fps) > from);
    if (t !== v && taken(t)) {
      if (t.kind === 'captions') { said.push(`its subtitle line ${quote(p.clip)} left out: a line is there`); continue; }
      const side = t.kind === 'audio' && !t.cleanedFrom ? sideTrack(tl, t, from, to) : undefined;
      if (side) { said.push(`its sound on ${side.id} ${side.name}, beside ${t.name} where a sound already is`); t = side; }
    }
    t.clips.push(c);
  }
  for (const { mk, rel } of marks) tl.markers.push({ ...mk, at: toS(at + rel, fps) });
  tl.markers.sort((x, y) => x.at - y.at);
  const first = v.clips.find((c) => c.id === run0[0].id);
  if (first && target0) { if (memo?.length) first.was = memo; else delete first.was; }
  for (const t of tl.tracks) t.clips.sort((x, y) => startF(x, fps) - startF(y, fps));
  return { tl, note: `${note}${said.length ? `; ${[...new Set(said)].join('; ')}` : ''}`, ref: { trackId: v.id, clipId: run0[0].id } };
}
