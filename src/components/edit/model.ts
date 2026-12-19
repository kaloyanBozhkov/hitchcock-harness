// The edit operations on a Timeline, done in whole frames at the film's fps and written back as
// seconds. Each returns a new Timeline and the one-line note its version carries ("moved S3 · take 4 +12 f"),
// or undefined when nothing would change. V1 and A1 of a block move together: an A1 clip with the same
// source, in-point and position as a V1 clip is its partner. A picture and its sound carrying the same `link` id
// (a take dropped from the Takes view, a file from the Files list) are partners on whatever tracks they are.
import type { KeptEdit, Timeline, TimelineClip, TimelineTrack, TrackKind } from '@/server/types';
import { followFilm, isLine, oneRow, rippleChange, splitText, type FilmChange } from './subs';
import { putWords, splitWords, wordsAfterHead } from './wordSubs';
import { cleanedMoveWhy, keepCleaned, takeChanged, twinOf } from './cleaned';

export interface Edit { tl: Timeline; note: string }
export interface ClipRef { trackId: string; clipId: string }

export const toF = (sec: number, fps: number) => Math.round(sec * fps);

// ---- why an edit was refused (14 Nov, the fixes pass). An edit function that refuses because of a lock leaves its
// reason here for the page's status line; it is cleared at the end of the current task, so the page reads it right
// after the call (`apply` does, when it is handed no edit) and a stale reason can never be shown later.
let refusedWhy: string | undefined;
export function refuse(why: string): undefined {
  refusedWhy = why;
  queueMicrotask(() => { refusedWhy = undefined; });
  return undefined;
}
/** The reason the edit function just called refused, when it was a lock; read once. */
export function takeRefusal(): string | undefined { const w = refusedWhy; refusedWhy = undefined; return w; }

/** A locked track is never changed by anything, and an edit that would have to change one to stay consistent does
 *  not happen at all (14 Nov). Why these clips cannot be edited: one of them, or the picture or sound linked to it,
 *  is on a locked track; or, when the edit closes or opens space from frame `from` on every track, a locked track
 *  holds clips at or after that point, which would be left out of step with the picture. */
export function lockedWhy(tl: Timeline, refs: ClipRef[], from?: number): string | undefined {
  for (const r of refs) {
    const own = findClip(tl, r);
    if (own?.track.locked) return `${own.track.id} ${own.track.name} is locked: unlock it to change this.`;
    const p = partnerOf(tl, r);
    const mate = p ? findClip(tl, p) : undefined;
    if (mate?.track.locked) return `${mate.track.id} ${mate.track.name} is locked and holds the ${mate.track.kind === 'audio' ? 'sound' : 'picture'} linked to this clip: unlock it to change the two.`;
    // a cleaned dialogue clip and its original are edited as one (cleaned.ts)
    for (const x of [r, ...(p ? [p] : [])]) {
      const tw = twinOf(tl, x);
      const twin = tw ? findClip(tl, tw) : undefined;
      if (twin?.track.locked) return `${twin.track.id} ${twin.track.name} is locked and holds the ${twin.track.cleanedFrom ? 'cleaned version' : 'original'} of this dialogue: unlock it to change the two.`;
    }
  }
  if (from !== undefined) {
    const fps = tl.fps;
    const t = tl.tracks.find((x) => x.locked && x.clips.some((c) => startF(c, fps) >= from));
    if (t) return `${t.id} ${t.name} is locked and has clips after this point: they would stay where they are while everything else moves, out of step with the picture. Unlock it, or press R so gaps stay open.`;
  }
  return undefined;
}
const toS = (f: number, fps: number) => Math.round((f / fps) * 1e6) / 1e6;

/** A clip's playback rate (TimelineClip.speed, default 1): it lasts (out − in) / speed on the timeline. */
export const speedOf = (c: TimelineClip) => (c.speed && c.speed > 0 ? c.speed : 1);
export const startF = (c: TimelineClip, fps: number) => toF(c.at, fps);
/** A clip's length in frames: from the frame it starts on to the frame its end falls on, as the render counts it
 *  (server/edit/render.ts: frameOf(at + length) − frameOf(at)). Rounding the length alone would leave a one-frame
 *  hole or overlap between two pieces of one take whose join is off the frame grid. */
export const lenF = (c: TimelineClip, fps: number) => Math.max(1, toF(c.at + (c.out - c.in) / speedOf(c), fps) - toF(c.at, fps));
/** The source point `d` timeline frames after `sec` on this clip: whole source frames at speed 1, else exact. */
const srcPlus = (c: TimelineClip, sec: number, d: number, fps: number) => {
  const sp = speedOf(c);
  return sp === 1 ? toS(toF(sec, fps) + d, fps) : Math.round((sec + (d * sp) / fps) * 1e6) / 1e6;
};
export const endF = (c: TimelineClip, fps: number) => startF(c, fps) + lenF(c, fps);

/** The timeline's length in frames: the last clip end on any track. */
export function totalF(tl: Timeline): number {
  let m = 0;
  for (const t of tl.tracks) for (const c of t.clips) m = Math.max(m, endF(c, tl.fps));
  return m;
}

/** "S3 · take 4" from "S3 · take 4 (to confirm)"; the file name when there is no label; a subtitle line's words
 *  in quotes, cut short. */
export function clipName(c: TimelineClip): string {
  // a line of the script on the Dialogue track (the timeline from day one): who says it and its first words
  if (c.plan === 'line') { const w = oneRow(c.text ?? ''); const q = `“${w.length > 32 ? `${w.slice(0, 31).trim()}…` : w}”`; return c.who ? `${c.who}: ${q}` : q; }
  if (isLine(c) && !c.label) { const w = oneRow(c.text ?? ''); return `“${w.length > 32 ? `${w.slice(0, 31).trim()}…` : w}”`; }
  const l = (c.label ?? (c.src ?? '').split('/').pop() ?? c.id).replace(/\s*\((to confirm|superseded[^)]*)\)\s*/gi, ' ').trim();
  return l;
}
export const toConfirm = (c: TimelineClip) => /\(to confirm\)/i.test(c.label ?? '');
export const superseded = (c: TimelineClip) => /\(superseded[^)]*\)/i.exec(c.label ?? '')?.[0].slice(1, -1);

const clone = (tl: Timeline): Timeline => JSON.parse(JSON.stringify(tl)) as Timeline;
const sortClips = (t: TimelineTrack, fps: number) => t.clips.sort((a, b) => startF(a, fps) - startF(b, fps));
const signed = (n: number) => (n > 0 ? `+${n}` : `−${Math.abs(n)}`);

export function findClip(tl: Timeline, r: ClipRef): { track: TimelineTrack; clip: TimelineClip } | undefined {
  const track = tl.tracks.find((t) => t.id === r.trackId);
  const clip = track?.clips.find((c) => c.id === r.clipId);
  return track && clip ? { track, clip } : undefined;
}

/** The first video track and the first audio track carry a block's picture and dialogue. */
function linkedTracks(tl: Timeline): [string, string] | undefined {
  const v = tl.tracks.find((t) => t.id === 'V1') ?? tl.tracks.find((t) => t.kind === 'video');
  const a = tl.tracks.find((t) => t.id === 'A1') ?? tl.tracks.find((t) => t.kind === 'audio');
  return v && a ? [v.id, a.id] : undefined;
}

/** Gaps close only on the picture and its dialogue (the user, 13 Nov: "if it's effects, effects are on their
 *  own"). On every other track (inserts, effects, music, a second dialogue track) a clip is trimmed, moved and
 *  deleted by itself: nothing next to it follows. */
export function ripples(tl: Timeline, r0: ClipRef): boolean {
  const r = homeOf(tl, r0);
  const pair = linkedTracks(tl);
  if (!pair) return false;
  if (r.trackId === pair[0]) return true;
  // a sound on the dialogue track that is not linked to a picture (its picture was replaced by another file, or
  // it was pasted or moved there) is a sound on its own: closing up behind it would drag the whole picture along
  // and leave it over itself (14 Nov: deleting such a sound was refused by the cut's own rules). Nor is one linked to
  // a picture on another picture track: closing gaps stays the main picture's and its dialogue's
  return r.trackId === pair[1] && partnerOf(tl, r)?.trackId === pair[0];
}

let linkSeq = 0;
/** A new `link` id, for a picture clip and its sound placed together. */
export const newLink = () => `l${Date.now().toString(36)}${(linkSeq++).toString(36)}${Math.random().toString(36).slice(2, 5)}`;

/** The one other clip of the cut carrying the same `link` as this one, on any track, linked or unlinked; undefined
 *  when it has none, or when the id is not on exactly two clips. */
function linkMate(tl: Timeline, r: ClipRef): ClipRef | undefined {
  const id = findClip(tl, r)?.clip.link;
  if (!id) return undefined;
  let hit: ClipRef | undefined, n = 0;
  for (const t of tl.tracks) for (const c of t.clips) if (c.link === id && !(t.id === r.trackId && c.id === r.clipId)) { hit = { trackId: t.id, clipId: c.id }; n++; }
  return n === 1 ? hit : undefined;
}
/** Whether a clip belongs to a pair kept by `link` (its mate is in the cut): such a clip is never matched by place. */
const linkedByLink = (tl: Timeline, trackId: string, c: TimelineClip) => !!c.link && !!linkMate(tl, { trackId, clipId: c.id });

/** The other half of a picture and its sound: the clip with the same `link` on any track, else the V1/A1
 *  block's other half found by place. */
export function partnerOf(tl: Timeline, r: ClipRef): ClipRef | undefined {
  const found = findClip(tl, r);
  if (!found) return undefined;
  const { clip } = found;
  // unlinked (13 Nov): the picture and its sound are edited apart, even while they still line up
  if (clip.unlinked) return undefined;
  const mate = linkMate(tl, r);
  if (mate) return findClip(tl, mate)?.clip.unlinked ? undefined : mate;
  const pair = linkedTracks(tl);
  if (!pair || !pair.includes(r.trackId)) return undefined;
  const other = tl.tracks.find((t) => t.id === (r.trackId === pair[0] ? pair[1] : pair[0]));
  const fps = tl.fps;
  const same = other?.clips.filter((c) => !c.unlinked && startF(c, fps) === startF(clip, fps) && lenF(c, fps) === lenF(clip, fps) && !linkedByLink(tl, other.id, c)) ?? [];
  // the same file from the same point; else the one clip that sits exactly under (or over) it for exactly its
  // length: a picture replaced by an edited copy of itself keeps its sound (14 Nov: such a sound was left on its own)
  const p = same.find((c) => c.src === clip.src && toF(c.in, fps) === toF(clip.in, fps)) ?? (same.length === 1 ? same[0] : undefined);
  return p && other ? { trackId: other.id, clipId: p.id } : undefined;
}

/** Unlink a picture clip from its sound, or link the two again (the user, 13 Nov: "unlink the audio from the
 *  video … I decrease the size of that cut, but the audio stays the same size"). Unlinked, a trim, a move or a
 *  delete on one leaves the other alone. Linking again needs the two to line up as they did. */
export function setLinked(tl0: Timeline, r: ClipRef, linked: boolean): Edit | undefined {
  const tl = clone(tl0);
  const fps = tl.fps;
  const me = findClip(tl, r);
  const pair = linkedTracks(tl);
  // a pair kept by `link` is on any tracks; a pair found by place, on V1 and A1 only
  const byLink = linkMate(tl0, r);
  if (!me || (!byLink && (!pair || !pair.includes(r.trackId)))) return undefined;
  if (me.track.locked) return refuse(`${me.track.id} ${me.track.name} is locked: unlock it to change this.`);
  if (!linked) {
    const p = partnerOf(tl0, r);
    const mate = p ? findClip(tl, p) : undefined;
    if (!mate) return undefined;
    if (mate.track.locked) return refuse(lockedWhy(tl0, [r])!);
    me.clip.unlinked = true; mate.clip.unlinked = true;
    return { tl, note: `unlinked the sound of ${clipName(me.clip)}` };
  }
  if (!me.clip.unlinked) return undefined;
  const lined = (c: TimelineClip) => c.unlinked && c.src === me.clip.src && startF(c, fps) === startF(me.clip, fps) && toF(c.in, fps) === toF(me.clip.in, fps) && lenF(c, fps) === lenF(me.clip, fps);
  // the clip with its `link`, lined up as it was; else, on V1/A1, the one lined up under or over it (and kept by no link)
  const other = byLink ? findClip(tl, byLink)!.track : tl.tracks.find((t) => t.id === (r.trackId === pair![0] ? pair![1] : pair![0]));
  const mate = byLink ? [findClip(tl, byLink)!.clip].find(lined) : other?.clips.find((c) => lined(c) && !linkedByLink(tl0, other.id, c));
  if (!mate) return undefined;
  if (other?.locked) return refuse(`${other.id} ${other.name} is locked: unlock it to link the two again.`);
  delete me.clip.unlinked; delete mate.unlinked;
  return { tl, note: `linked the sound of ${clipName(me.clip)} again` };
}

/** Two sounds must not overlap on one track. When an edit leaves them so (an unlinked sound kept long while
 *  the next shot moved under it), the overlapping one goes to a track of its own beside it ("Dialogue 2"),
 *  made when missing. The same timeline comes back when nothing overlaps. */
/** A sound track beside `t` with room from `from` to `to`: "Effects 2", "Effects 3"…, made when missing. */
export function sideTrack(tl: Timeline, t: TimelineTrack, from: number, to: number): TimelineTrack | undefined {
  const fps = tl.fps;
  for (let n = 2; n < 9; n++) {
    const name = `${t.name} ${n}`;
    let cand = tl.tracks.find((x) => x.kind === 'audio' && x.name === name);
    if (!cand) {
      const num = Math.max(0, ...tl.tracks.filter((x) => x.id.startsWith('A')).map((x) => Number(x.id.slice(1)) || 0)) + 1;
      cand = { id: `A${num}`, kind: 'audio', name, clips: [] };
      // after the track, its cleaned tracks (which stay right under it, cleaned.ts) and the ones made beside it before
      const mine = new Set([t.id, ...tl.tracks.filter((x) => x.kind === 'audio' && x.name.startsWith(`${t.name} `) && /^\d+$/.test(x.name.slice(t.name.length + 1))).map((x) => x.id)]);
      let i = tl.tracks.indexOf(t);
      while (i + 1 < tl.tracks.length && (mine.has(tl.tracks[i + 1].id) || (!!tl.tracks[i + 1].cleanedFrom && mine.has(tl.tracks[i + 1].cleanedFrom!)))) i++;
      tl.tracks.splice(i + 1, 0, cand);
    }
    // a locked track is never written to (14 Nov): the next one beside is tried
    if (!cand.locked && !cand.clips.some((c) => startF(c, fps) < to && endF(c, fps) > from)) return cand;
  }
  return undefined;
}

// ---- several clips at once (the user, 13 Nov: "select items … with the same keyboard shortcuts and mouse
// shortcuts as DaVinci … select all of the items on the right … of the cursor … move all of the items forward")

/** The clips a selection stands for: each one with the picture or sound linked to it, once, locked tracks left out. */
export function withPartners(tl: Timeline, refs: ClipRef[]): ClipRef[] {
  const seen = new Set<string>();
  const out: ClipRef[] = [];
  for (const r of refs) for (const x of withPartner(tl, r)) {
    const f = findClip(tl, x);
    const k = `${x.trackId}:${x.clipId}`;
    if (!f || f.track.locked || seen.has(k)) continue;
    seen.add(k); out.push(x);
  }
  return out;
}

/** How far a group can go of the `d` frames asked: it stops at the start of the film and where one of its
 *  clips would run into a clip that is not in the group. */
export function groupDelta(tl: Timeline, refs: ClipRef[], d: number): number {
  const fps = tl.fps;
  const all = withPartners(tl, refs);
  let v = d;
  for (const t of tl.tracks) {
    const mine = new Set(all.filter((r) => r.trackId === t.id).map((r) => r.clipId));
    if (!mine.size) continue;
    const others = t.clips.filter((c) => !mine.has(c.id));
    for (const c of t.clips) {
      if (!mine.has(c.id)) continue;
      const s = startF(c, fps), e = endF(c, fps);
      if (v > 0) v = Math.min(v, ...others.filter((o) => startF(o, fps) >= e).map((o) => startF(o, fps) - e));
      else if (v < 0) v = Math.max(v, -s, ...others.filter((o) => endF(o, fps) <= s).map((o) => endF(o, fps) - s));
    }
  }
  return v;
}

/** Move the selected clips together by `d` frames. Nothing closes up and nothing is cut into. The notes
 *  (markers) go along when the group is the whole picture from some point on. */
export function moveClips(tl0: Timeline, refs: ClipRef[], d0: number): Edit | undefined {
  const lock = lockedWhy(tl0, refs);
  if (lock) return refuse(lock);
  const d = groupDelta(tl0, refs, d0);
  const all = withPartners(tl0, refs);
  if (!d || !all.length) return undefined;
  const tl = clone(tl0);
  const fps = tl.fps;
  for (const r of all) { const f = findClip(tl, r); if (f) f.clip.at = toS(startF(f.clip, fps) + d, fps); }
  for (const t of tl.tracks) sortClips(t, fps);
  const pic = linkedTracks(tl0)?.[0];
  const picked = new Set(all.filter((r) => r.trackId === pic).map((r) => r.clipId));
  const v = tl0.tracks.find((t) => t.id === pic);
  if (v && picked.size) {
    const from = Math.min(...v.clips.filter((c) => picked.has(c.id)).map((c) => startF(c, fps)));
    if (v.clips.every((c) => startF(c, fps) < from || picked.has(c.id))) for (const m of tl.markers) if (toF(m.at, fps) >= from) m.at = toS(Math.max(0, toF(m.at, fps) + d), fps);
  }
  const one = all.length === 1 || (refs.length === 1 && all.length === 2) ? findClip(tl0, refs[0]) : undefined;
  return { tl, note: `moved ${one ? clipName(one.clip) : `${refs.length} clips`} ${signed(d)} f` };
}

/** Delete the selected clips; on the picture and its dialogue what follows closes up, as for one. */
export function deleteClips(tl0: Timeline, refs: ClipRef[], ripple: boolean): Edit | undefined {
  const fps = tl0.fps;
  const order = refs.map((r) => ({ r, f: findClip(tl0, r) })).filter((x) => x.f).sort((a, b) => startF(b.f!.clip, fps) - startF(a.f!.clip, fps));
  // all or nothing: one clip that a lock keeps refuses the whole delete
  for (const { r, f } of order) { const lock = lockedWhy(tl0, [r], ripple && ripples(tl0, r) ? endF(f!.clip, fps) : undefined); if (lock) return refuse(lock); }
  let tl = tl0, n = 0, last: Edit | undefined;
  for (const { r } of order) {
    if (!findClip(tl, r)) continue;                  // already gone with the clip it was linked to
    const e = deleteClip(tl, r, ripple);
    if (e) { tl = e.tl; last = e; n++; }
  }
  if (!last) return undefined;
  const closes = ripple && order.some((x) => ripples(tl0, x.r));
  return n === 1 ? last : { tl, note: `deleted ${n} clips${closes ? ', what follows moved back' : ''}` };
}

/** Whether a clip could sit on another track at its time moved by `d` frames: same kind, not locked, free there. */
export function canMoveToTrack(tl: Timeline, r: ClipRef, toId: string, d = 0): boolean {
  return !whyNotMoveToTrack(tl, r, toId, d);
}
/** Why not (canMoveToTrack), in a few words for the menu: 'locked', 'no room there', 'cleaned versions only' (a cleaned
 *  track takes no clip from the page, cleaned.ts cleanedMoveWhy); undefined when it can. */
export function whyNotMoveToTrack(tl: Timeline, r: ClipRef, toId: string, d = 0): string | undefined {
  const fps = tl.fps;
  const x = findClip(tl, r);
  const to = tl.tracks.find((t) => t.id === toId);
  if (!x || !to || to.id === x.track.id || to.kind !== x.track.kind) return 'not a track of its kind';
  if (to.locked || x.track.locked) return 'locked';
  if (cleanedMoveWhy(tl, toId)) return 'cleaned versions only';
  const s = Math.max(0, startF(x.clip, fps) + d), e = s + lenF(x.clip, fps);
  return to.clips.some((k) => startF(k, fps) < e && endF(k, fps) > s) ? 'no room there' : undefined;
}

/** Move a clip to another track of its kind (the user, 13 Nov: "move one item from the dialogue track into …
 *  A4 … drag and drop"). Only that clip moves: its picture or its sound stays where it is, nothing closes up
 *  behind it and nothing else shifts, so what is in sync stays in sync. Refused where the other track already
 *  has a clip at that time. */
export function moveToTrack(tl0: Timeline, r: ClipRef, toId: string, d = 0): Edit | undefined {
  if (!canMoveToTrack(tl0, r, toId, d)) return undefined;
  // a picture and its sound kept by `link` stay linked on any track: moved later or earlier as well, the
  // other half goes by as many frames on its own track, as a move along the track takes it (refused when it is locked)
  const lm = linkMate(tl0, r), p = partnerOf(tl0, r);
  const mate = d && p && lm && p.trackId === lm.trackId && p.clipId === lm.clipId ? p : undefined;
  if (mate) { const lock = lockedWhy(tl0, [r]); if (lock) return refuse(lock); }
  const tl = clone(tl0);
  const fps = tl.fps;
  const x = findClip(tl, r)!;
  const to = tl.tracks.find((t) => t.id === toId)!;
  x.track.clips = x.track.clips.filter((c) => c.id !== x.clip.id);
  // `unlinked` (and `link`) go with the clip, as it does when a sound is carried to "Dialogue 2" (14 Nov: one rule).
  // Only a paste, which makes a new clip, starts linked to nothing
  const c: TimelineClip = { ...x.clip, at: Math.round((Math.max(0, startF(x.clip, fps) + d) / fps) * 1e6) / 1e6 };
  to.clips.push(c);
  sortClips(to, fps);
  let other = '';
  if (mate) {
    const m = findClip(tl, mate)!;
    const at = Math.max(0, startF(m.clip, fps) + startF(c, fps) - startF(x.clip, fps)), len = lenF(m.clip, fps);
    m.clip.at = toS(at, fps);
    const home = landing(tl, m.track, m.clip, at, len);
    if (home === null) return undefined;
    other = `, its ${m.track.kind === 'audio' ? 'sound' : 'picture'} with it${home ? ` (now on ${home})` : ''}`;
  }
  return { tl, note: `moved ${clipName(c)} from ${x.track.id} ${x.track.name} to ${to.id} ${to.name}${d ? `, ${signed(d)} f` : ', same time'}${other}` };
}

/** Where each clip of a selection would go when the one in hand (`hand`) is dragged onto track `toId`. The hand's track and `toId` are N tracks apart among the
 *  tracks of their kind; every selected clip goes N tracks of its own kind the same way, at its time moved by `d`
 *  frames, so the gaps between them stay. A picture and its sound both selected count as one, as the selection draws
 *  them: the half of the hand's kind goes, the other stays on its track (the link is kept, and a pair kept
 *  by `link` moved in time takes the same frames on its own track). All or nothing: `why` says, plainly, why not.
 *  `d` comes back held at the start of the film, so no clip of the group is squeezed against frame 0. */
export function planTrackMove(tl: Timeline, refs: ClipRef[], hand: ClipRef, toId: string, d0 = 0): { moves: { ref: ClipRef; to: string }[]; mates: ClipRef[]; d: number; why?: string } {
  const fps = tl.fps;
  const h = findClip(tl, hand), dest = tl.tracks.find((t) => t.id === toId);
  if (!h || !dest || dest.id === h.track.id || dest.kind !== h.track.kind) return { moves: [], mates: [], d: 0, why: 'not a track of the same kind' };
  const ofKind = (k: TrackKind) => tl.tracks.filter((t) => t.kind === k);
  const n = ofKind(dest.kind).indexOf(dest) - ofKind(h.track.kind).indexOf(h.track);
  const keyOf = (r: ClipRef) => `${r.trackId}:${r.clipId}`;
  // each selected clip once; a picture and its sound are one in the selection (selecting either outlines both), so of a
  // pair the half of the hand's kind goes and the other stays where it is
  const mine: { ref: ClipRef; clip: TimelineClip; track: TimelineTrack }[] = [];
  const seen = new Set<string>();
  for (const r0 of [hand, ...refs]) {
    const p = partnerOf(tl, r0);
    const r = p && findClip(tl, r0)?.track.kind !== h.track.kind && findClip(tl, p)?.track.kind === h.track.kind ? p : r0;
    const f = findClip(tl, r);
    if (!f || seen.has(keyOf(r))) continue;
    seen.add(keyOf(r));
    mine.push({ ref: r, clip: f.clip, track: f.track });
  }
  const words = (k: TrackKind) => (k === 'video' ? 'picture' : k === 'audio' ? 'sound' : 'subtitles');
  const where = n > 0 ? 'below' : 'above';
  // video tracks are drawn V2 over V1: "below" is further down the list for every kind
  const d = Math.max(d0, -Math.min(...mine.map((m) => startF(m.clip, fps)))) || 0;
  const moves: { ref: ClipRef; to: string }[] = [];
  for (const m of mine) {
    const list = ofKind(m.track.kind);
    const t = list[list.indexOf(m.track) + n];
    if (!t) return { moves: [], mates: [], d, why: `${clipName(m.clip)} has no ${words(m.track.kind)} track ${Math.abs(n)} ${where} ${m.track.id} ${m.track.name}: nothing moved` };
    if (m.track.locked) return { moves: [], mates: [], d, why: `${m.track.id} ${m.track.name} is locked: nothing moved` };
    if (t.locked) return { moves: [], mates: [], d, why: `${t.id} ${t.name} is locked: nothing moved` };
    const cw = cleanedMoveWhy(tl, t.id);
    if (cw) return { moves: [], mates: [], d, why: `${cw}: nothing moved` };
    moves.push({ ref: m.ref, to: t.id });
  }
  // the clips that stay on each target track (those leaving it are not in the way)
  const going = new Set(moves.map((m) => keyOf(m.ref)));
  for (const m of moves) {
    const c = findClip(tl, m.ref)!.clip;
    const s = startF(c, fps) + d, e = s + lenF(c, fps);
    const t = tl.tracks.find((x) => x.id === m.to)!;
    const hit = t.clips.find((k) => !going.has(`${t.id}:${k.id}`) && startF(k, fps) < e && endF(k, fps) > s);
    if (hit) return { moves: [], mates: [], d, why: `${clipName(hit)} on ${t.id} ${t.name} is in the way of ${clipName(c)}: nothing moved` };
  }
  // a link mate left on its track shifts in time with its half: refused when its track is locked
  const mates: ClipRef[] = [];
  if (d) for (const m of moves) {
    const lm = linkMate(tl, m.ref), p = partnerOf(tl, m.ref);
    if (lm && p && keyOf(lm) === keyOf(p) && !going.has(keyOf(p))) {
      const lock = lockedWhy(tl, [m.ref]);
      if (lock) return { moves: [], mates: [], d, why: lock };
      mates.push(p);
    }
  }
  return { moves, mates, d };
}

/** Move a selection onto other tracks of its kind at once, as `planTrackMove` says: one edit, or refused with the
 *  plain reason (nothing is half moved). */
export function moveClipsToTracks(tl0: Timeline, refs: ClipRef[], hand: ClipRef, toId: string, d0 = 0): Edit | undefined {
  const plan = planTrackMove(tl0, refs, hand, toId, d0);
  if (plan.why) return refuse(`${plan.why}.`);
  if (!plan.moves.length) return undefined;
  const { d } = plan;
  const fps = tl0.fps;
  const tl = clone(tl0);
  const { mates } = plan;
  const taken = plan.moves.map((m) => { const x = findClip(tl, m.ref)!; x.track.clips = x.track.clips.filter((c) => c.id !== x.clip.id); return { clip: x.clip, to: m.to }; });
  for (const { clip, to } of taken) {
    const t = tl.tracks.find((x) => x.id === to)!;
    t.clips.push({ ...clip, at: toS(startF(clip, fps) + d, fps) });
    sortClips(t, fps);
  }
  const went: string[] = [];
  for (const p of mates) {
    const m = findClip(tl, p);
    if (!m) continue;
    const at = Math.max(0, startF(m.clip, fps) + d), len = lenF(m.clip, fps);
    m.clip.at = toS(at, fps);
    const home = landing(tl, m.track, m.clip, at, len);
    if (home === null) return refuse(`No track takes the ${m.track.kind === 'audio' ? 'sound' : 'picture'} linked to ${clipName(m.clip)} at its new time: nothing moved.`);
    if (home) went.push(home);
  }
  const first = findClip(tl0, plan.moves[0].ref)!;
  const tos = [...new Set(plan.moves.map((m) => m.to))].map((id) => { const t = tl.tracks.find((x) => x.id === id)!; return `${t.id} ${t.name}`; });
  const froms = [...new Set(plan.moves.map((m) => m.ref.trackId))].map((id) => { const t = tl0.tracks.find((x) => x.id === id)!; return `${t.id} ${t.name}`; });
  const what = plan.moves.length === 1 ? clipName(first.clip) : `${plan.moves.length} clips`;
  return { tl, note: `moved ${what} from ${froms.join(', ')} to ${tos.join(', ')}${d ? `, ${signed(d)} f` : ', same time'}${mates.length ? `, ${mates.length === 1 ? 'its' : 'their'} linked ${mates.length === 1 ? 'half' : 'halves'} with ${plan.moves.length === 1 ? 'it' : 'them'}${went.length ? ` (now on ${[...new Set(went)].join(', ')})` : ''}` : ''}` };
}

/** A clip just moved to frame `at` on its track that now overlaps another there goes on the track above (a picture) or
 *  beside (a sound), as a plain move does: the track's id and name when it went, '' when it stays, null when no track
 *  takes it (a subtitle line, or every track there is full). */
function landing(tl: Timeline, track: TimelineTrack, clip: TimelineClip, at: number, len: number): string | null {
  const fps = tl.fps;
  sortClips(track, fps);
  if (!track.clips.some((c) => c.id !== clip.id && startF(c, fps) < at + len && endF(c, fps) > at)) return '';
  const home = track.kind === 'video' ? upperTrack(tl, track, at, at + len) : track.kind === 'audio' ? sideTrack(tl, track, at, at + len) : undefined;
  if (!home) return null;
  track.clips = track.clips.filter((c) => c.id !== clip.id);
  home.clips.push(clip);
  sortClips(home, fps);
  return `${home.id} ${home.name}`;
}

/** The part of an option's file a clip would play: the clip's own stretch when the file is long enough,
 *  else as much of it as fits. */
export function optionWindow(c: TimelineClip, seconds?: number): { in: number; out: number } {
  const len = c.out - c.in;
  if (!seconds || c.out <= seconds + 1e-3) return { in: c.in, out: c.out };
  const i = Math.max(0, Math.min(c.in, seconds - len));
  return { in: Math.round(i * 1e6) / 1e6, out: Math.round(Math.min(seconds, i + len) * 1e6) / 1e6 };
}

/** Another try of the same effect in the clip's place (the user, 13 Nov: "scroll through the various options").
 *  The clip keeps its id, place, level, fades and speed; only the file and the name change. Nothing else moves. */
export function swapSound(tl0: Timeline, r: ClipRef, opt: { src: string; name: string; seconds?: number }, wasName?: string): Edit | undefined {
  const tl = clone(tl0);
  const x = findClip(tl, r);
  if (!x || x.track.locked || x.clip.src === opt.src) return undefined;
  const c = x.clip;
  const w = optionWindow(c, opt.seconds);
  const base = (c.label ?? '').includes(' · ') ? (c.label ?? '').replace(/\s*·[^·]*$/, '') : c.label ?? clipName(c);
  c.src = opt.src;
  c.in = w.in; c.out = w.out;
  const len = (w.out - w.in) / speedOf(c);
  if (c.fadeIn && c.fadeIn > len / 2) c.fadeIn = Math.round((len / 2) * 1e6) / 1e6;
  if (c.fadeOut && c.fadeOut > len / 2) c.fadeOut = Math.round((len / 2) * 1e6) / 1e6;
  c.label = `${base} · ${opt.name}`;
  return { tl, note: `${base}: ${opt.name} in place of ${wasName ?? 'the one before'}` };
}

/** A picture track above `t` with room from `from` to `to`: a clip there covers the picture under it. The
 *  tracks already there are tried first (V2 Inserts), then one is made. */
function upperTrack(tl: Timeline, t: TimelineTrack, from: number, to: number): TimelineTrack | undefined {
  const fps = tl.fps;
  const num = (x: TimelineTrack) => Number(/\d+/.exec(x.id)?.[0] ?? 0);
  const above = tl.tracks.filter((x) => x.kind === 'video' && num(x) > num(t)).sort((a, b) => num(a) - num(b));
  const free = above.find((x) => !x.locked && !x.clips.some((c) => startF(c, fps) < to && endF(c, fps) > from));
  if (free) return free;
  if (above.length >= 6) return undefined;
  const n = Math.max(0, ...tl.tracks.filter((x) => x.kind === 'video').map(num)) + 1;
  const made: TimelineTrack = { id: `V${n}`, kind: 'video', name: `Over ${n - 1}`, clips: [] };
  const lastV = tl.tracks.reduce((k, x, i) => (x.kind === 'video' ? i : k), -1);
  tl.tracks.splice(lastV + 1, 0, made);
  return made;
}

let pasteSeq = 0;
/** A copy of a clip put at frame `f` on a track of its kind (the user, 13 Nov: "press Ctrl+C … Ctrl+V, it
 *  should paste it there"). Nothing else moves. A sound that would land on another sound goes on the track
 *  beside it ("Effects 2", made when missing), so both are heard; a picture is refused where one already is. */
export function pasteClip(tl0: Timeline, c: TimelineClip, trackId: string, f: number): { edit?: Edit & { ref: ClipRef }; error?: string } {
  const tl = clone(tl0);
  const fps = tl.fps;
  let t = tl.tracks.find((x) => x.id === trackId);
  if (!t) return { error: 'That track is not in this cut.' };
  if (t.locked) return { error: `${t.id} ${t.name} is locked.` };
  const cw = cleanedMoveWhy(tl, t.id);
  if (cw) return { error: `${cw}.` };
  const at = Math.max(0, Math.round(f));
  const copy: TimelineClip = { ...c, id: `p${Date.now().toString(36)}${(pasteSeq++).toString(36)}`, at: Math.round((at / fps) * 1e6) / 1e6 };
  delete copy.unlinked;
  // a copy is linked to nothing; pasted with its picture or sound, pasteClips gives the two a new link of their own
  delete copy.link;
  // a dissolve belongs to the join the clip was copied from, not to wherever it lands
  delete copy.dissolve;
  const to = at + lenF(copy, fps);
  const taken = (x: TimelineTrack) => x.clips.some((k) => startF(k, fps) < to && endF(k, fps) > at);
  let beside = '';
  if (taken(t)) {
    if (t.kind !== 'audio') return { error: `No room on ${t.id} ${t.name} there: a clip already sits at that point. Move the playhead to a free place, or mark another track for pasting.` };
    const side = sideTrack(tl, t, at, to);
    if (!side) return { error: `No room on ${t.id} ${t.name} or the tracks beside it there.` };
    beside = `, beside ${t.name} where a sound already is`;
    t = side;
  }
  t.clips.push(copy);
  sortClips(t, fps);
  return { edit: { tl, note: `pasted ${clipName(copy)} on ${t.id} ${t.name} at ${at} f${beside}`, ref: { trackId: t.id, clipId: copy.id } } };
}

/** A clip copied for pasting, with the kind and the track it came from. */
export interface Copied { clip: TimelineClip; kind: 'video' | 'audio' | 'captions'; trackId: string }

/** Paste copied clips at frame `f`, keeping their distances from each other (the earliest at `f`) and their kinds
 *  (F4: ⌘C and ⌘X take every selected clip with its linked picture or sound, and ⌘V pastes them all). Each goes back
 *  on its own track when it is free there; a single clip of a kind goes on the track marked for pasting that kind.
 *  The page's rule for a paste then holds clip by clip: a sound that would land on another goes beside it; a picture
 *  is refused where one sits, and then nothing is pasted, with the clip that did not fit named. One version. */
export function pasteClips(tl0: Timeline, items: Copied[], f: number, mark: { video?: string; audio?: string; captions?: string } = {}): { edit?: Edit & { refs: ClipRef[] }; error?: string } {
  if (!items.length) return { error: 'Nothing is copied.' };
  const fps = tl0.fps;
  const base = Math.min(...items.map((i) => startF(i.clip, fps)));
  const count = (k: Copied['kind']) => items.filter((i) => i.kind === k).length;
  // the pictures first: one that cannot land refuses the whole paste before any sound is placed
  const order = [...items].sort((a, b) => (a.kind === b.kind ? startF(a.clip, fps) - startF(b.clip, fps) : a.kind === 'video' ? -1 : 1));
  let tl = tl0;
  const refs: ClipRef[] = [];
  let note = '';
  // a picture and its sound kept by `link`, copied together: the two pasted copies get a new link of their own
  const links = new Map<string, string>();
  const both = (l?: string) => !!l && items.filter((i) => i.clip.link === l).length === 2;
  for (const it of order) {
    // a cleaned track takes no paste (cleaned.ts cleanedMoveWhy): a clip copied from one goes back on the track it was
    // cleaned from, or the first other track of its kind
    const usable = (id?: string) => (id ? tl.tracks.find((t) => t.id === id && t.kind === it.kind && !t.locked && !t.cleanedFrom) : undefined);
    const origin = tl.tracks.find((t) => t.id === it.trackId)?.cleanedFrom;
    const to = (count(it.kind) === 1 ? usable(mark[it.kind]) : undefined) ?? usable(it.trackId) ?? usable(origin) ?? tl.tracks.find((t) => t.kind === it.kind && !t.locked && !t.cleanedFrom);
    if (!to) return { error: `No ${it.kind === 'video' ? 'picture' : it.kind === 'captions' ? 'subtitles' : 'sound'} track to paste ${clipName(it.clip)} on${items.length > 1 ? '; nothing was pasted' : ''}.` };
    const r = pasteClip(tl, it.clip, to.id, Math.max(0, Math.round(f)) + startF(it.clip, fps) - base);
    if (!r.edit) return { error: items.length > 1 ? `${clipName(it.clip)} does not fit, so nothing was pasted. ${r.error ?? ''}`.trim() : r.error };
    tl = r.edit.tl; refs.push(r.edit.ref); note = r.edit.note;
    if (both(it.clip.link)) {
      const l = links.get(it.clip.link!) ?? newLink();
      links.set(it.clip.link!, l);
      findClip(tl, r.edit.ref)!.clip.link = l;
    }
  }
  return { edit: { tl, note: items.length === 1 ? note : `pasted ${items.length} clips at ${Math.max(0, Math.round(f))} f on ${[...new Set(refs.map((r) => r.trackId))].join(', ')}`, refs } };
}

export function tidyOverlaps(tl0: Timeline): { tl: Timeline; moved: string[] } {
  const fps = tl0.fps;
  const clash = (t: TimelineTrack) => { const cs = [...t.clips].sort((a, b) => a.at - b.at); return cs.some((c, i) => i > 0 && startF(c, fps) < endF(cs[i - 1], fps)); };
  if (!tl0.tracks.some((t) => t.kind === 'audio' && clash(t))) return { tl: tl0, moved: [] };
  const tl = clone(tl0);
  const moved: string[] = [];
  const [pic, dlg] = linkedTracks(tl) ?? [];
  const picClips = tl.tracks.find((t) => t.id === pic)?.clips ?? [];
  const underPic = (c: TimelineClip) => picClips.some((v) => startF(v, fps) === startF(c, fps) && lenF(v, fps) === lenF(c, fps));
  for (const t of [...tl.tracks]) {
    // a locked track keeps its clips, even overlapping ones it already had
    if (t.kind !== 'audio' || t.locked) continue;
    for (let guard = 0; guard < 200; guard++) {
      sortClips(t, fps);
      const i = t.clips.findIndex((c, k) => k > 0 && startF(c, fps) < endF(t.clips[k - 1], fps));
      if (i < 0) break;
      const a = t.clips[i - 1], b = t.clips[i];
      // the freed sound moves; else the one that does not sit exactly under a picture (a sound carried over a cut
      // whose neighbour was unlinked too); else the earlier one
      const go = b.unlinked && !a.unlinked ? b : a.unlinked && !b.unlinked ? a : t.id === dlg && underPic(a) && !underPic(b) ? b : a;
      t.clips = t.clips.filter((c) => c.id !== go.id);
      const home = sideTrack(tl, t, startF(go, fps), endF(go, fps));
      if (!home) { t.clips.push(go); break; }
      home.clips.push(go); sortClips(home, fps);
      if (!moved.includes(home.name)) moved.push(home.name);
    }
  }
  // an original moved beside takes its cleaned clip along, so none is left over nothing (cleaned.ts)
  return { tl: keepCleaned(tl0, tl).tl, moved };
}

/** Where an edit of a clip starts from: a cleaned dialogue clip is edited through its original under it (cleaned.ts),
 *  so a move, trim, split or speed change of either does the shot. Any other clip, itself. */
export function homeOf(tl: Timeline, r: ClipRef): ClipRef {
  if (!findClip(tl, r)?.track.cleanedFrom) return r;
  return twinOf(tl, r) ?? r;
}
/** A clip with its partner (picture or sound), and the cleaned versions of either (cleaned.ts): what one edit moves. */
const withPartner = (tl: Timeline, r0: ClipRef): ClipRef[] => {
  const r = homeOf(tl, r0);
  const p = partnerOf(tl, r);
  const out = p ? [r, p] : [r];
  for (const x of [...out]) {
    const t = twinOf(tl, x);
    if (t && !out.some((y) => y.trackId === t.trackId && y.clipId === t.clipId)) out.push(t);
  }
  return out;
};
/** A clip with its partner only (a change of file or fields that a cleaned version must not take, `patchClip`). */
const withPartnerOnly = (tl: Timeline, r: ClipRef): ClipRef[] => {
  const p = partnerOf(tl, r);
  return p ? [r, p] : [r];
};

let seq = 0;
// a split's own suffix is dropped before the new one (a scene id's part, "S2.1-p3", stays:)
const newId = (base: string) => `${base.replace(/\.[0-9a-z]+$/, '')}.${Date.now().toString(36)}${(seq++).toString(36)}`;

/** Shift every clip that starts at or after `from` by `d` frames. */
function shiftFrom(t: TimelineTrack, from: number, d: number, fps: number, except?: string) {
  for (const c of t.clips) if (c.id !== except && startF(c, fps) >= from) c.at = toS(Math.max(0, startF(c, fps) + d), fps);
}

/** A ripple on the picture or its dialogue moves everything after it by the same amount: the other tracks
 *  (inserts, effects, music) and the markers too, as recipes/edit.md says (ASKS 16: "when you delete,
 *  everything kind of goes back"). Locked tracks stay. */
function rippleRest(tl: Timeline, tl0: Timeline, r0: ClipRef, from: number, d: number, change: FilmChange = rippleChange(from, d)) {
  const r = homeOf(tl0, r0);
  const pair = linkedTracks(tl0);
  if (!d || !pair || !pair.includes(r.trackId)) return;
  const touched = new Set(withPartner(tl0, r).map((x) => x.trackId));
  const fps = tl.fps;
  // subtitle lines follow what the picture shows (subs.ts followFilm): a line over what went goes or is shortened
  for (const t of tl.tracks) if (!touched.has(t.id) && !t.locked) { if (t.kind === 'captions') followFilm(t, change, fps); else shiftFrom(t, from, d, fps); sortClips(t, fps); }
  for (const m of tl.markers) if (toF(m.at, fps) >= from) m.at = toS(Math.max(0, toF(m.at, fps) + d), fps);
}

/** Split a clip that straddles frame `f` into two (used before inserting at f). The right piece of a clip kept by
 *  `link` gets a new link, the one `links` holds for its old link when its other half is split in the same edit (so the
 *  two right pieces are linked, and the two left ones keep the old link), else a new one of its own. */
function splitIn(t: TimelineTrack, f: number, fps: number, links: Map<string, string> = new Map()) {
  const c = t.clips.find((x) => startF(x, fps) < f && endF(x, fps) > f);
  if (!c) return;
  const cut = f - startF(c, fps);
  if (isLine(c)) {
    // a subtitle line: its words split at the word nearest the cut, by how far into the line it is
    const len = lenF(c, fps);
    const words = splitText(c.text ?? '', cut / len) ?? [c.text ?? '', c.text ?? ''];
    // its words' times split with it, the right half's from its own start
    const [wl, wr] = c.words ? splitWords(c, words[0], words[1], toS(cut, fps), toS(len, fps)) : [undefined, undefined];
    const right: TimelineClip = { ...c, id: newId(c.id), text: words[1], in: 0, out: toS(len - cut, fps), at: toS(f, fps) };
    putWords(right, wr);
    t.clips.push(right);
    c.text = words[0]; c.in = 0; c.out = toS(cut, fps);
    putWords(c, wl);
    return;
  }
  const len = lenF(c, fps);
  const right: TimelineClip = { ...c, id: newId(c.id), in: srcPlus(c, c.in, cut, fps), at: toS(f, fps), fadeIn: undefined, fadeInFrom: undefined, dissolve: undefined };
  if (c.link) {
    const l = links.get(c.link) ?? newLink();
    links.set(c.link, l);
    right.link = l;
  }
  c.out = srcPlus(c, c.in, cut, fps);
  c.fadeOut = undefined;
  c.fadeOutTo = undefined;
  // each piece keeps its own end's fade, never longer than the piece (the server refuses a fade past the clip: found
  // when sample mode began to check every step on the server, 14 Nov)
  if (right.fadeOut !== undefined) right.fadeOut = Math.min(right.fadeOut, toS(len - cut, fps));
  if (c.fadeIn !== undefined) c.fadeIn = Math.min(c.fadeIn, toS(cut, fps));
  t.clips.push(right);
}

/** A clip by its id, on whatever track it is now. */
const findClipAnywhere = (tl: Timeline, id: string): TimelineClip | undefined => { for (const t of tl.tracks) { const c = t.clips.find((x) => x.id === id); if (c) return c; } return undefined; };

/** Move a clip (and its partner) by `d` frames along its track. Ripple off overwrites what it lands on;
 *  ripple on lifts it out, closes the gap and inserts it at the new place, pushing the rest along. */
export function moveClip(tl0: Timeline, r0: ClipRef, d: number, shuffle: boolean): Edit | undefined {
  if (!d) return undefined;
  const r = homeOf(tl0, r0);
  const lock = lockedWhy(tl0, [r]);
  if (lock) return refuse(lock);
  const ripple = shuffle && ripples(tl0, r);
  const tl = clone(tl0);
  const fps = tl.fps;
  const refs = withPartner(tl0, r);
  const main = findClip(tl, r);
  if (!main) return undefined;
  // shuffling (Command-Shift-drag, DaVinci's swap): the shot lands on the nearest cut of its track, between
  // two shots and never inside one, and the others close up around it
  let drop: number | undefined;
  if (ripple) {
    const s0 = startF(main.clip, fps), len0 = lenF(main.clip, fps);
    const cuts = [0, ...main.track.clips.filter((c) => c.id !== main.clip.id).flatMap((c) => {
      const cs = startF(c, fps), ce = endF(c, fps);
      return cs >= s0 + len0 ? [cs - len0, ce - len0] : [cs, ce];
    })];
    const want = Math.max(0, s0 + d);
    drop = cuts.reduce((b, x) => (Math.abs(x - want) < Math.abs(b - want) ? x : b), cuts[0]);
    if (drop === s0) return undefined;
  }
  const over: string[] = [];
  const links = new Map<string, string>();
  for (const ref of refs) {
    const f = findClip(tl, ref);
    if (!f || f.track.locked) continue;
    const { track, clip } = f;
    const s = startF(clip, fps), len = lenF(clip, fps);
    const to = drop ?? Math.max(0, s + d);
    if (ripple) {
      track.clips = track.clips.filter((c) => c.id !== clip.id);
      shiftFrom(track, s + len, -len, fps);
      splitIn(track, to, fps, links);
      shiftFrom(track, to, len, fps);
      clip.at = toS(to, fps);
      track.clips.push(clip);
    } else {
      // a plain move never cuts into what it lands on (the user, 13 Nov: "have it basically go over the shot
      // that's in front of it. Right now … it basically removes part of shot 6"): the moved clip goes on the
      // track above (a picture) or beside (a sound), and the one under it stays whole
      clip.at = toS(to, fps);
      if (track.clips.some((c) => c.id !== clip.id && startF(c, fps) < to + len && endF(c, fps) > to)) {
        // two subtitle lines never overlap: refused, and the status line says why
        if (track.kind === 'captions') return refuse(`No room on ${track.id} ${track.name} there: two lines never overlap. Move or trim the other line first.`);
        const home = track.kind === 'video' ? upperTrack(tl, track, to, to + len) : track.kind === 'audio' ? sideTrack(tl, track, to, to + len) : undefined;
        if (!home) return undefined;
        track.clips = track.clips.filter((c) => c.id !== clip.id);
        home.clips.push(clip);
        sortClips(home, fps);
        over.push(`${home.id} ${home.name}`);
      }
    }
    sortClips(track, fps);
  }
  // the picture and its sound sent over their neighbour (onto V2 and "Dialogue 2") are no longer on V1 and A1, where a
  // pair is found by place: they keep one `link`, so a delete, a nudge or a trim of the moved shot takes its
  // sound with it, and the sound's cleaned clip follows that (cleaned.ts keepCleaned). Before, the two came apart
  // here: the moved shot deleted left its (cleaned) voice playing, a nudge left the voice a frame behind
  const mate = over.length ? partnerOf(tl0, r) : undefined;
  if (mate) {
    const a = findClipAnywhere(tl, r.clipId), b = findClipAnywhere(tl, mate.clipId);
    if (a && b && !(a.link && a.link === b.link)) { const l = newLink(); a.link = l; b.link = l; }
  }
  return { tl, note: `moved ${clipName(main.clip)} ${signed(d)} f${ripple ? ' (shuffled: the others closed up)' : over.length ? `, now over its neighbour on ${over.join(' and ')}` : ''}` };
}

/** Trim the head or the tail by `d` frames (positive = later). Ripple keeps the clip's place and moves
 *  what follows; without it the cut point moves and a gap opens or the neighbour bounds it. */
export function trimClip(tl0: Timeline, r0: ClipRef, edge: 'head' | 'tail', d: number, ripple0: boolean, frames?: ClipFrames): Edit | undefined {
  const r = homeOf(tl0, r0);
  const ripple = ripple0 && ripples(tl0, r);
  const tl = clone(tl0);
  const fps = tl.fps;
  const first = findClip(tl, r);
  if (!first || !d) return undefined;
  const lock = lockedWhy(tl0, [r], ripple ? endF(first.clip, fps) : undefined);
  if (lock) return refuse(lock);
  const dd = clampTrim(tl0, r, edge, d, ripple, frames);
  if (!dd) return undefined;
  // grown to the first or the last frame of its shot: the words say so (the drag's tag said it while it was held)
  const shot = shotFrames(frames);
  const grew = edge === 'head' ? dd < 0 : dd > 0;
  // …or, a clip that showed frames of the shot beside its own, brought back in exactly to its stop: mended
  const over = pastShot(first.clip, frames, fps)[edge];
  const stop = shot && grew && !isLine(first.clip) && shotRoom(first.clip, shot, edge, fps) === Math.abs(dd)
    ? ` to shot ${edge === 'head' ? `${shot.first}'s first` : `${shot.last}'s last`} frame`
    : shot && !grew && over && over === Math.abs(dd) ? ` back to shot ${edge === 'head' ? `${shot.first}'s first` : `${shot.last}'s last`} frame` : '';
  for (const ref of withPartner(tl0, r)) {
    const f = findClip(tl, ref);
    if (!f || f.track.locked) continue;
    const { track, clip } = f;
    const s = startF(clip, fps), e = endF(clip, fps);
    if (edge === 'head') {
      clip.in = srcPlus(clip, clip.in, dd, fps);
      if (ripple) shiftFrom(track, e, -dd, fps, clip.id);
      else clip.at = toS(s + dd, fps);
    } else {
      clip.out = srcPlus(clip, clip.out, dd, fps);
      if (ripple) shiftFrom(track, e, dd, fps, clip.id);
    }
    fitFades(clip);
    sortClips(track, fps);
  }
  if (ripple) {
    const was = findClip(tl0, r);
    // what the film lost or gained, for the subtitle lines: a head trimmed takes its first frames out (grown back, puts
    // frames in at its start); a tail, its last
    const s0 = was ? startF(was.clip, fps) : 0;
    const change: FilmChange | undefined = edge === 'head' ? (dd > 0 ? { kind: 'cut', from: s0, to: s0 + dd } : { kind: 'open', at: s0, d: -dd }) : undefined;
    if (was) rippleRest(tl, tl0, r, endF(was.clip, fps), edge === 'head' ? -dd : dd, change);
  }
  return { tl, note: `trimmed ${edge} of ${clipName(first.clip)} ${signed(dd)} f${stop}${ripple ? `, what follows moved ${dd * (edge === 'head' ? -1 : 1) < 0 ? 'back' : 'on'}` : ''}` };
}

/** A fade never lasts longer than its clip (the server refuses a version where one does): after a clip got
 *  shorter, each fade is cut to the clip's new length. */
function fitFades(c: TimelineClip) {
  // a subtitle line keeps in 0 and out its length, whichever edge moved
  if (isLine(c)) {
    // its words stay on the lips: a head trimmed (in above 0) or grown back (below) moves them by as much
    const head = c.in;
    c.out = Math.round((c.out - c.in) * 1e6) / 1e6; c.in = 0;
    if (c.words) putWords(c, wordsAfterHead(c, head, c.out));
  }
  const len = Math.round(((c.out - c.in) / speedOf(c)) * 1e6) / 1e6;
  if (c.fadeIn !== undefined && c.fadeIn > len) c.fadeIn = len;
  if (c.fadeOut !== undefined && c.fadeOut > len) c.fadeOut = len;
}

/** How many timeline frames a clip's tail can still grow inside its file of `sec` seconds, at its speed: its out may
 *  land up to half a frame past the length known (stored lengths are rounded; the server's check allows 1.5 frames).
 *  A trim and a moved join both stop here, so they agree (14 Nov: the trim reached the file's end, the join a frame
 *  short of it). Negative when the clip already reads past that. */
export function tailRoom(c: TimelineClip, sec: number, fps: number): number {
  // the room in whole frames of the file (a rounded length gives up to half a frame either way), then in frames of
  // the timeline at the clip's speed: half a frame of rounding never becomes a whole frame of a slowed clip
  const src = Math.floor((sec - c.out) * fps + 0.5 + 1e-6);
  return Math.floor(src / speedOf(c) + 1e-6);
}

/** How many timeline frames a clip runs past the end of its file (0 when it does not, or when the length is
 *  not known). Up to 1.5 frames over is not counted: stored lengths are rounded, and the server allows as much. */
export function pastEnd(c: TimelineClip, srcSeconds: number | undefined, fps: number): number {
  if (srcSeconds === undefined || !(c.out > srcSeconds + 1.5 / fps)) return 0;
  return Math.max(1, Math.round(((c.out - srcSeconds) * fps) / speedOf(c)));
}

// ---- a clip's own frames. A take holds
// its shots back to back in one file, each a different angle: past a shot's own first or last frame is another shot's
// footage. A trim, a moved join and a picture trimmed alone stop there; a sound trimmed alone does not (the sound of a
// take is one recording across its cuts: a sound run on under the next shot is what carrying it is for).

/** The stretch of its take a clip's shot is, in source seconds: `from` its first frame, `to` the end of its last.
 *  `first` and `last` are the numbers of the shots it starts and ends in (the same one for a clip of one shot). */
export interface ShotFrames { from: number; to: number; first: number; last: number }
/** What a clip may use of its file: the file's length (`seconds`; unknown, its tail does not grow) and, for a clip of a
 *  take cut into shots, its shot's own frames (`shot`; shots.ts clipFrames). A number is the file's length alone. */
export type ClipFrames = number | { seconds?: number; shot?: ShotFrames } | undefined;
export const fileSeconds = (f: ClipFrames): number | undefined => (typeof f === 'number' ? f : f?.seconds);
export const shotFrames = (f: ClipFrames): ShotFrames | undefined => (typeof f === 'object' ? f?.shot : undefined);

/** How many timeline frames a clip's head can still grow back, or its tail on, inside its shot, at its speed: whole
 *  frames of the take, 0 when the clip already reaches its shot's first (last) frame or shows frames of the shot before
 *  (after) it. */
export function shotRoom(c: TimelineClip, s: ShotFrames, edge: 'head' | 'tail', fps: number): number {
  const src = edge === 'head' ? toF(c.in, fps) - toF(s.from, fps) : toF(s.to, fps) - toF(c.out, fps);
  return Math.max(0, Math.floor(src / speedOf(c) + 1e-6));
}

/** The timeline frames a clip shows of the shots beside its own, at its head and at its tail: a shot extended past its
 *  own frames before trims stopped there. Shown in amber; dragging that edge in to the stop mends it. */
export function pastShot(c: TimelineClip, f: ClipFrames, fps: number): { head: number; tail: number } {
  const s = shotFrames(f);
  if (!s || isLine(c)) return { head: 0, tail: 0 };
  const sp = speedOf(c);
  const k = (n: number) => (n > 0 ? Math.max(1, Math.round(n / sp)) : 0);
  return { head: k(toF(s.from, fps) - toF(c.in, fps)), tail: k(toF(c.out, fps) - toF(s.to, fps)) };
}

/** The words for a stop at a shot's end ("start of shot 3's frames"). */
const shotStop = (s: ShotFrames, edge: 'head' | 'tail') => (edge === 'head' ? `start of shot ${s.first}'s frames` : `end of shot ${s.last}'s frames`);

/** The trim the clip can take: at least one frame left, the source's own length, the neighbours without ripple.
 *  A tail never goes past the end of its file; when the file's length is not known it does not grow at all
 *  (a captions file has no length: its clip may). A clip already past its file's end comes back to it. */
export function clampTrim(tl: Timeline, r0: ClipRef, edge: 'head' | 'tail', d: number, ripple0: boolean, frames?: ClipFrames, overNeighbours = false): number {
  const r = overNeighbours ? r0 : homeOf(tl, r0);
  // overNeighbours: a sound trimmed alone may grow over the clip next to it (it then goes on the track beside), and on
  // into the sound of its take's next shot
  const ripple = ripple0 && ripples(tl, r) && !overNeighbours;
  const fps = tl.fps;
  const f = findClip(tl, r);
  if (!f) return 0;
  const { track, clip } = f;
  const srcSeconds = fileSeconds(frames);
  // a clip of a take cut into shots grows only inside its own shot (a subtitle line has no file)
  const shot = overNeighbours || isLine(clip) ? undefined : shotFrames(frames);
  const s = startF(clip, fps), e = endF(clip, fps), len = e - s;
  // in timeline frames: a slowed clip spends more timeline frames per source second
  const sp = speedOf(clip);
  // a subtitle line has no file: its head can go back to the start of the film
  const inF = isLine(clip) ? s : Math.floor(toF(clip.in, fps) / sp);
  const others = track.clips.filter((c) => c.id !== clip.id);
  // a picture kept by `link` to this sound on another track is trimmed with it: it stops at its own
  // neighbours too when gaps stay open (a sound kept with a picture that runs over another goes beside, tidyOverlaps)
  const lm = ripple || overNeighbours ? undefined : linkMate(tl, r);
  const pm = lm && partnerOf(tl, r)?.clipId === lm.clipId ? findClip(tl, lm) : undefined;
  const mate = pm && pm.track.kind === 'video' && pm.track.id !== track.id ? pm : undefined;
  const mateOthers = mate ? mate.track.clips.filter((c) => c.id !== mate.clip.id) : [];
  if (edge === 'head') {
    let lo = -inF;                                   // the source's first frame
    if (shot) lo = Math.max(lo, 0 - shotRoom(clip, shot, 'head', fps));     // …its shot's first frame
    if (overNeighbours) lo = Math.max(lo, -s);       // …and the film's
    else if (!ripple) {
      const prevEnd = Math.max(0, ...others.filter((c) => endF(c, fps) <= s).map((c) => endF(c, fps)));
      lo = Math.max(lo, prevEnd - s);
      if (mate) {
        const ms = startF(mate.clip, fps);
        lo = Math.max(lo, Math.max(0, ...mateOthers.filter((c) => endF(c, fps) <= ms).map((c) => endF(c, fps))) - ms);
      }
    }
    return Math.max(lo, Math.min(d, len - 1));
  }
  // within the rounding allowed (pastEnd 0) a clip a frame over its stored length is not pulled back
  let hi = srcSeconds ? tailRoom(clip, srcSeconds, fps) : track.kind === 'captions' ? Infinity : 0;
  if (hi < 0 && !pastEnd(clip, srcSeconds, fps)) hi = 0;
  if (shot) hi = Math.min(hi, shotRoom(clip, shot, 'tail', fps));       // its shot's last frame
  if (!ripple && !overNeighbours) {
    const nextStart = Math.min(Infinity, ...others.filter((c) => startF(c, fps) >= e).map((c) => startF(c, fps)));
    hi = Math.min(hi, nextStart - e);
    if (mate) {
      const me = endF(mate.clip, fps);
      hi = Math.min(hi, Math.min(Infinity, ...mateOthers.filter((c) => startF(c, fps) >= me).map((c) => startF(c, fps))) - me);
    }
  }
  return Math.min(hi, Math.max(d, -(len - 1)));
}

/** How far a trim goes of the `d` frames asked, and why it stops when it does, for the drag's tag: the shot's own
 *  first or last frame ("start of shot 3's frames"), the file's, the clip next to it when gaps stay open, one frame
 *  left. No `why` when it goes as far as asked. */
export function trimLimit(tl: Timeline, r0: ClipRef, edge: 'head' | 'tail', d: number, ripple0: boolean, frames?: ClipFrames): { d: number; why?: string } {
  const r = homeOf(tl, r0);
  const v = clampTrim(tl, r, edge, d, ripple0, frames) + 0;      // + 0: never −0
  const f = findClip(tl, r);
  if (v === d || !d || !f) return { d: v };
  const fps = tl.fps, c = f.clip;
  if (edge === 'head' ? d > 0 : d < 0) return { d: v, why: 'one frame left' };
  const shot = isLine(c) ? undefined : shotFrames(frames);
  if (shot && Math.abs(v) === shotRoom(c, shot, edge, fps)) return { d: v, why: shotStop(shot, edge) };
  const ripple = ripple0 && ripples(tl, r);
  const s = startF(c, fps), e = endF(c, fps);
  const others = f.track.clips.filter((k) => k.id !== c.id);
  if (!ripple && (edge === 'head' ? others.some((k) => endF(k, fps) === s + v) : others.some((k) => startF(k, fps) === e + v))) return { d: v, why: edge === 'head' ? 'the clip before' : 'the next clip' };
  if (edge === 'head') return { d: v, why: isLine(c) ? 'start of the film' : 'start of the file' };
  return { d: v, why: fileSeconds(frames) === undefined ? 'file length unknown' : 'end of the file' };
}

// ---- the join between two clips (the user, 13 Nov: "click in the space between two adjacent videos or two
// adjacent pieces of audio and then move it left and right … if the left one has anything hidden, Da Vinci
// Resolve style"). The cut point moves; the clip before it gets longer by what the clip after it loses, so
// nothing else moves and the film keeps its length.

/** Whether `left` ends on the very frame `right` starts, on one track. */
export function touching(tl: Timeline, left: ClipRef, right: ClipRef): boolean {
  if (left.trackId !== right.trackId || left.clipId === right.clipId) return false;
  const l = findClip(tl, left), r = findClip(tl, right);
  return !!l && !!r && endF(l.clip, tl.fps) === startF(r.clip, tl.fps);
}

/** A join grabbed on a cleaned track moves the join of the originals under it (whose cleaned clips follow, cleaned.ts
 *  keepCleaned); any other join, itself. */
function rollHome(tl: Timeline, left: ClipRef, right: ClipRef): [ClipRef, ClipRef] {
  const l = homeOf(tl, left), r = homeOf(tl, right);
  return l !== left && r !== right && touching(tl, l, r) ? [l, r] : [left, right];
}

/** The joins that move together: the one grabbed, and the one between the linked picture or sound of both
 *  clips when both have it and those two touch too. Otherwise the grabbed track's join alone. */
export function rollPairs(tl: Timeline, left: ClipRef, right: ClipRef): [ClipRef, ClipRef][] {
  const pairs: [ClipRef, ClipRef][] = [[left, right]];
  const pl = partnerOf(tl, left), pr = partnerOf(tl, right);
  if (pl && pr && touching(tl, pl, pr)) pairs.push([pl, pr]);
  return pairs;
}

/** Whether `R` goes on in its file where `L` stops: two pieces of one take that a split made, or that met that way
 *  (half a source frame of rounding allowed). A join between them moves the point where one take changes speed, not
 *  a cut between two shots (a roll between a piece at 100% and the next at 115% moved the
 *  left one's out by d frames at 100% and the right one's in by d frames at 115%, so 1.65 source frames played twice). */
const goesOn = (L: TimelineClip, R: TimelineClip, fps: number) => !!L.src && L.src === R.src && !isLine(L) && !isLine(R) && Math.abs(R.in - L.out) * fps < 0.5;

/** How far the join can move of the `d` frames asked (positive = later), and why it stops when it does: the
 *  clip before it can read only to the end of its file ("end of the file"; not at all when the length is not
 *  known), the clip after it only back to the start of its file, and each keeps at least one frame. Speed
 *  counts: a sped-up clip uses its file faster. */
export function clampRoll(tl: Timeline, left0: ClipRef, right0: ClipRef, d: number, srcSeconds: (src: string, c?: TimelineClip) => ClipFrames): { d: number; why?: string } {
  const fps = tl.fps;
  const [left, right] = rollHome(tl, left0, right0);
  if (!touching(tl, left, right)) return { d: 0 };
  let hi = Infinity, lo = -Infinity, hiWhy: string | undefined, loWhy: string | undefined;
  for (const [l, r] of rollPairs(tl, left, right)) {
    const L = findClip(tl, l)!, R = findClip(tl, r)!;
    if (L.track.locked) return { d: 0, why: 'track locked' };
    const lf = L.clip.src ? srcSeconds(L.clip.src, L.clip) : undefined;
    const sec = fileSeconds(lf);
    const grow = sec === undefined ? (L.track.kind === 'captions' ? Infinity : 0)
      : Math.max(0, tailRoom(L.clip, sec, fps));
    if (grow < hi) { hi = grow; hiWhy = sec === undefined ? 'file length unknown' : 'end of the file'; }
    // the clip before the join reads on only to its shot's last frame, the one after it back only to its shot's first
    // (21 Nov 2026: past them is another angle of the take, a second piece or a doubled shot)
    const ls = isLine(L.clip) ? undefined : shotFrames(lf);
    if (ls && shotRoom(L.clip, ls, 'tail', fps) < hi) { hi = shotRoom(L.clip, ls, 'tail', fps); hiWhy = shotStop(ls, 'tail'); }
    if (lenF(R.clip, fps) - 1 < hi) { hi = lenF(R.clip, fps) - 1; hiWhy = 'one frame left'; }
    // one take at two speeds (goesOn): the right piece starts where the left one stops, so it gives up the left one's
    // d frames of file at its own speed; it keeps at least one frame of it
    if (goesOn(L.clip, R.clip, fps) && speedOf(L.clip) !== speedOf(R.clip)) {
      const keep = Math.floor(((R.clip.out - L.clip.out) * fps - speedOf(R.clip)) / speedOf(L.clip) + 1e-6);
      if (keep < hi) { hi = Math.max(0, keep); hiWhy = 'one frame left'; }
    }
    // a subtitle line has no file: its start can move back as far as the line before it lets it
    const back = isLine(R.clip) ? Infinity : Math.floor((R.clip.in * fps) / speedOf(R.clip) + 1e-3);
    if (0 - back > lo) { lo = 0 - back; loWhy = 'start of the file'; }
    const rs = isLine(R.clip) ? undefined : shotFrames(R.clip.src ? srcSeconds(R.clip.src, R.clip) : undefined);
    if (rs && 0 - shotRoom(R.clip, rs, 'head', fps) > lo) { lo = 0 - shotRoom(R.clip, rs, 'head', fps); loWhy = shotStop(rs, 'head'); }
    if (1 - lenF(L.clip, fps) > lo) { lo = 1 - lenF(L.clip, fps); loWhy = 'one frame left'; }
  }
  if (d >= hi && d > 0) return { d: hi, why: hiWhy };
  if (d <= lo && d < 0) return { d: lo, why: loWhy };
  return { d };
}

/** Move the join between `left` and `right` by `d` frames (positive = later): `left`'s out and `right`'s in
 *  and start move together, kept inside both files (`clampRoll`). Linked picture and sound move together. */
export function rollEdit(tl0: Timeline, left0: ClipRef, right0: ClipRef, d0: number, srcSeconds: (src: string, c?: TimelineClip) => ClipFrames): Edit | undefined {
  const [left, right] = rollHome(tl0, left0, right0);
  const { d } = clampRoll(tl0, left, right, d0, srcSeconds);
  if (!d) return undefined;
  const tl = clone(tl0);
  const fps = tl.fps;
  // exact seconds, not snapped to the file's frames: each length then changes by exactly d frames
  const plus = (c: TimelineClip, sec: number) => Math.round((sec + (d * speedOf(c)) / fps) * 1e6) / 1e6;
  // one take at two speeds: the right piece goes on where the left one now stops and keeps its out, so its length
  // changes by the left one's frames at the right one's speed, not by d. What follows on its track closes up or opens
  // by the whole frames its end moved (and on every track when the join is the picture's or its dialogue's, as a
  // ripple); off the picture, a piece that would run into the next clip is refused
  let moved = 0, at = -1;
  for (const [l, r] of rollPairs(tl0, left, right)) {
    const x = findClip(tl, l)!, y = findClip(tl, r)!;
    const L = x.clip, R = y.clip;
    const j = startF(R, fps);
    const on = goesOn(L, R, fps);
    const end0 = endF(R, fps);
    L.out = plus(L, L.out);
    if (isLine(R)) { R.out = toS(lenF(R, fps) - d, fps); if (R.words) putWords(R, wordsAfterHead(R, d / fps, R.out)); }
    else R.in = on ? L.out : Math.max(0, plus(R, R.in));
    R.at = toS(j + d, fps);
    fitFades(L); fitFades(R);
    const e = on ? endF(R, fps) - end0 : 0;
    if (!e) continue;
    if (r.trackId === right.trackId) { moved = e; at = end0; }
    if (ripples(tl0, r)) shiftFrom(y.track, end0, e, fps, R.id);
    else if (e > 0 && y.track.clips.some((k) => k.id !== R.id && startF(k, fps) < endF(R, fps) && endF(k, fps) > startF(R, fps))) {
      return refuse(`${clipName(R)} plays at ${Math.round(speedOf(R) * 100)}%, ${clipName(L)} at ${Math.round(speedOf(L) * 100)}%: moving their join ${signed(d)} f makes ${clipName(R)} ${e} f longer and it would run into the next clip on ${y.track.id} ${y.track.name}. Make room after it first.`);
    }
  }
  if (moved && ripples(tl0, right)) {
    const lock = lockedWhy(tl0, [right], at);
    if (lock) return refuse(lock);
    // the linked picture or sound whose own join did not move (theirs do not touch) still has its track follow
    const done = new Set(rollPairs(tl0, left, right).map(([, r]) => r.trackId));
    for (const p of withPartner(tl0, right)) {
      const t = tl.tracks.find((k) => k.id === p.trackId);
      if (t && !t.locked && !done.has(t.id)) { done.add(t.id); shiftFrom(t, at, moved, fps); }
    }
    rippleRest(tl, tl0, right, at, moved);
  }
  for (const t of tl.tracks) sortClips(t, fps);
  const L0 = findClip(tl0, left)!.clip, R0 = findClip(tl0, right)!.clip;
  // a clip of the join that moved without its linked picture or sound (theirs do not touch) is no longer in step
  // with it: the two are marked unlinked in the same version, as an Option-trim does, so the timeline shows it and
  // later edits treat them apart (14 Nov: the chains found the link silently broken by place). Not when that
  // partner is on a locked track: then nothing moves
  const alone: string[] = [];
  if (rollPairs(tl0, left, right).length === 1) {
    for (const ref of [left, right]) {
      const p = partnerOf(tl0, ref);
      if (!p) continue;
      const mate = findClip(tl, p);
      if (!mate) continue;
      if (mate.track.locked) return refuse(lockedWhy(tl0, [ref])!);
      mate.clip.unlinked = true;
      findClip(tl, ref)!.clip.unlinked = true;
      alone.push(clipName(findClip(tl0, ref)!.clip));
    }
  }
  return { tl, note: `moved the join of ${clipName(L0)} and ${clipName(R0)} ${signed(d)} f${alone.length ? `; ${alone.join(' and ')} no longer linked to ${findClip(tl0, left)!.track.kind === 'audio' ? 'its picture' : 'its sound'}` : ''}` };
}

// ---- a shot's sound before or after its picture (the user, 13 Nov: "make sure that the sound bleeds in from the
// shot before … Maybe it can bleed into another scene … which is something that I use from Da Vinci a lot").
// Option-drag on an edge trims that clip alone, as in DaVinci: its picture or sound stays, nothing closes up, the
// two are unlinked. A sound may grow over the next (or the previous) sound; it then goes on the track beside.

/** The frame where a clip's file would start on the timeline: a picture and a sound of one file in sync share it. */
const syncF = (c: TimelineClip, fps: number) => startF(c, fps) - (c.in * fps) / speedOf(c);
const inSync = (a: TimelineClip, b: TimelineClip, fps: number) => a.src === b.src && speedOf(a) === speedOf(b) && Math.abs(syncF(a, fps) - syncF(b, fps)) <= 1;
const overlapF = (a: TimelineClip, b: TimelineClip, fps: number) => Math.min(endF(a, fps), endF(b, fps)) - Math.max(startF(a, fps), startF(b, fps));

/** The picture a sound was cut from: its linked picture, else the picture on the main track from the same file,
 *  in sync with it, touching or under it, and linked to no other sound (a carried sound's picture). */
export function pictureOfSound(tl: Timeline, r: ClipRef): ClipRef | undefined {
  const p = partnerOf(tl, r);
  if (p) return p;
  const f = findClip(tl, r), v = tl.tracks.find((t) => t.id === linkedTracks(tl)?.[0]);
  const fps = tl.fps;
  // a sound kept by `link` has that picture, on any track, while it is still in sync with it
  const lm = f?.track.kind === 'audio' ? linkMate(tl, r) : undefined;
  if (lm) { const m = findClip(tl, lm)!; return m.track.kind === 'video' && inSync(m.clip, f!.clip, fps) && overlapF(m.clip, f!.clip, fps) >= 0 ? lm : undefined; }
  if (!f || !v || f.track.kind !== 'audio') return undefined;
  const best = v.clips.filter((c) => inSync(c, f.clip, fps) && overlapF(c, f.clip, fps) >= 0 && !partnerOf(tl, { trackId: v.id, clipId: c.id }) && !linkedByLink(tl, v.id, c))
    .sort((a, b) => overlapF(b, f.clip, fps) - overlapF(a, f.clip, fps))[0];
  return best ? { trackId: v.id, clipId: best.id } : undefined;
}

/** A picture's own sound: its linked sound, else a sound from the same file in sync with it on any sound track,
 *  touching or under it and linked to no other picture (the dialogue track first, then the most overlap). */
export function soundOfPicture(tl: Timeline, r: ClipRef): ClipRef | undefined {
  const p = partnerOf(tl, r);
  if (p) return p;
  const f = findClip(tl, r), pair = linkedTracks(tl);
  const fps = tl.fps;
  // a picture kept by `link` has that sound, on any track, while it is still in sync with it
  const lm = f?.track.kind === 'video' ? linkMate(tl, r) : undefined;
  if (lm) { const m = findClip(tl, lm)!; return m.track.kind === 'audio' && inSync(m.clip, f!.clip, fps) && overlapF(m.clip, f!.clip, fps) >= 0 ? lm : undefined; }
  if (!f || !pair || f.track.id !== pair[0]) return undefined;
  const cands = tl.tracks.filter((t) => t.kind === 'audio').flatMap((t) => t.clips
    .filter((c) => inSync(c, f.clip, fps) && overlapF(c, f.clip, fps) >= 0 && !partnerOf(tl, { trackId: t.id, clipId: c.id }) && !linkedByLink(tl, t.id, c))
    .map((c) => ({ ref: { trackId: t.id, clipId: c.id }, k: (t.id === pair[1] ? 1e9 : 0) + overlapF(c, f.clip, fps) })));
  return cands.sort((a, b) => b.k - a.k)[0]?.ref;
}

/** How far an edge can go trimmed alone (Option-drag), and why it stops when it does. A sound is bound only by
 *  its file, the start of the film and one frame left: it may run over its neighbour. A picture also stops at
 *  its neighbour, as a trim does when gaps do not close. */
export function clampAlone(tl: Timeline, r: ClipRef, edge: 'head' | 'tail', d: number, frames?: ClipFrames): { d: number; why?: string } {
  const f = findClip(tl, r);
  if (!f) return { d: 0 };
  if (f.track.locked) return { d: 0, why: 'track locked' };
  // the linked picture or sound is unlinked in the same version: not when its track is locked
  const p = partnerOf(tl, r);
  if (p && findClip(tl, p)?.track.locked) return { d: 0, why: 'track locked' };
  const fps = tl.fps;
  const over = f.track.kind === 'audio';
  const v = clampTrim(tl, r, edge, d, false, frames, over);
  if (v === d || !d) return { d: v + 0 };
  const s = startF(f.clip, fps), e = endF(f.clip, fps);
  const others = f.track.clips.filter((c) => c.id !== f.clip.id);
  // a picture alone stops at its shot's own first or last frame too (a sound runs on: clampTrim)
  const shot = over || isLine(f.clip) ? undefined : shotFrames(frames);
  const atShot = !!shot && (edge === 'head' ? d < 0 : d > 0) && Math.abs(v) === shotRoom(f.clip, shot, edge, fps);
  let why: string;
  if (edge === 'tail') {
    if (d < 0) why = 'one frame left';
    else if (atShot) why = shotStop(shot!, 'tail');
    else if (!over && others.some((c) => startF(c, fps) === e + v)) why = 'the next clip';
    else why = fileSeconds(frames) === undefined ? 'file length unknown' : 'end of the file';
  } else if (d > 0) why = 'one frame left';
  else if (atShot) why = shotStop(shot!, 'head');
  else if (s + v === 0) why = 'start of the film';
  else if (!over && others.some((c) => endF(c, fps) === s + v)) why = 'the clip before';
  else why = 'start of the file';
  return { d: v + 0, why };   // + 0: never −0
}

/** A sound that now runs over another on its track goes on the track beside the dialogue (or beside the track
 *  it is on): "Dialogue 2", the next free one, made when missing. Its track's name, or undefined when it stays. */
function besideIfOver(tl: Timeline, t: TimelineTrack, c: TimelineClip): string | undefined {
  const fps = tl.fps;
  const s = startF(c, fps), e = endF(c, fps);
  if (!t.clips.some((k) => k.id !== c.id && startF(k, fps) < e && endF(k, fps) > s)) return undefined;
  const from = besideOf(tl, t);
  t.clips = t.clips.filter((k) => k.id !== c.id);
  const home = sideTrack(tl, from, s, e);
  if (!home) { t.clips.push(c); sortClips(t, fps); return undefined; }
  home.clips.push(c); sortClips(home, fps);
  return home.name;
}

/** The sound track a track beside it was made for ("Dialogue" for "Dialogue 2"), else the track itself. */
function besideOf(tl: Timeline, t: TimelineTrack): TimelineTrack {
  const base = /^(.*) \d+$/.exec(t.name)?.[1];
  return (base && tl.tracks.find((x) => x.kind === 'audio' && x.name === base)) || t;
}

/** Where a sound's edge now is against its picture's, in plain words. */
function soundWords(c: TimelineClip, pic: TimelineClip | undefined, edge: 'head' | 'tail', d: number, fps: number): string {
  if (!pic) return `its sound ${edge === 'tail' ? 'ends' : 'starts'} ${Math.abs(d)} f ${d > 0 ? 'later' : 'earlier'}`;
  if (edge === 'tail') {
    const k = endF(c, fps) - endF(pic, fps);
    return k > 0 ? `its sound runs on ${k} f after its picture` : k < 0 ? `its sound ends ${-k} f before its picture` : 'its sound ends with its picture again';
  }
  const k = startF(pic, fps) - startF(c, fps);
  return k > 0 ? `its sound starts ${k} f before its picture` : k < 0 ? `its sound starts ${-k} f after its picture` : 'its sound starts with its picture again';
}

/** The name a note gives a shot: the page's ("S2 shot 3") when it has one, else the clip's. */
export type NameOf = (c: TimelineClip) => string | undefined;

function alone(tl0: Timeline, r: ClipRef, edge: 'head' | 'tail', d0: number, frames: ClipFrames, nameOf?: NameOf) {
  const lock = lockedWhy(tl0, [r]);
  if (lock) return refuse(lock);
  const { d } = clampAlone(tl0, r, edge, d0, frames);
  if (!d) return undefined;
  const tl = clone(tl0);
  const fps = tl.fps;
  const me = findClip(tl, r)!;
  const sound = me.track.kind === 'audio';
  const p = partnerOf(tl0, r);
  const picRef = sound ? pictureOfSound(tl0, r) : r;
  if (p) { me.clip.unlinked = true; findClip(tl, p)!.clip.unlinked = true; }
  const s = startF(me.clip, fps);
  if (edge === 'head') { me.clip.in = srcPlus(me.clip, me.clip.in, d, fps); me.clip.at = toS(s + d, fps); }
  else me.clip.out = srcPlus(me.clip, me.clip.out, d, fps);
  fitFades(me.clip);
  sortClips(me.track, fps);
  const beside = sound ? besideIfOver(tl, me.track, me.clip) : undefined;
  const pic = picRef ? findClip(tl, picRef)?.clip : undefined;
  const name = nameOf?.(pic ?? me.clip) ?? clipName(pic ?? me.clip);
  const words = sound ? soundWords(me.clip, pic, edge, d, fps)
    : `its picture ${edge === 'tail' ? 'ends' : 'starts'} ${Math.abs(d)} f ${d > 0 ? 'later' : 'earlier'}${p ? ', its sound left as it was' : ''}`;
  return { tl, clip: me.clip, name, words, beside, pic };
}

/** Trim one edge of a clip alone (Option-drag on a trim handle; DaVinci's): its linked picture or sound is left as
 *  it is and the two are unlinked, nothing closes up. A sound may run on under the next shot or start under the
 *  one before, as far as its file has sound; over another sound it goes on the track beside. */
export function trimAlone(tl0: Timeline, r: ClipRef, edge: 'head' | 'tail', d: number, frames?: ClipFrames, nameOf?: NameOf): Edit | undefined {
  const a = alone(tl0, r, edge, d, frames, nameOf);
  return a && { tl: a.tl, note: `${a.name}: ${a.words}${a.beside ? ` (now on ${a.beside})` : ''}` };
}

/** What carrying a picture's sound over its join would do: `frames` past the picture's end ('tail': the earlier
 *  shot's sound runs on) or before its start ('head': the later shot's sound starts early). `now`: how far it
 *  already does; `reach`: how far it would, the file allowing; `why`: why it gives less, or nothing. */
export interface CarryPlan { sound?: ClipRef; now: number; reach: number; why?: string }
export function carryPlan(tl: Timeline, pic: ClipRef, edge: 'head' | 'tail', frames: number, srcSeconds: (src: string, c?: TimelineClip) => ClipFrames): CarryPlan {
  const fps = tl.fps;
  const P = findClip(tl, pic);
  const sound = P ? soundOfPicture(tl, pic) : undefined;
  const S = sound ? findClip(tl, sound) : undefined;
  if (!P || !sound || !S) return { now: 0, reach: 0, why: 'no sound of its own' };
  const now = edge === 'tail' ? endF(S.clip, fps) - endF(P.clip, fps) : startF(P.clip, fps) - startF(S.clip, fps);
  if (now >= frames) return { sound, now, reach: now, why: now === frames ? 'already so' : 'already longer' };
  const r = clampAlone(tl, sound, edge, edge === 'tail' ? frames - now : now - frames, srcSeconds((S.clip.src ?? ''), S.clip));
  // a clip already past the end of its file (old damage) would be pulled back by the clamp: it gives nothing
  const gain = edge === 'tail' ? r.d : -r.d;
  const reach = now + Math.max(0, gain);
  if (reach <= 0 || gain <= 0) return { sound, now, reach: Math.max(0, reach), why: r.why === 'end of the file' || r.why === 'start of the file' ? 'no more sound in the file' : r.why ?? 'no more sound in the file' };
  return { sound, now, reach, why: reach < frames ? r.why : undefined };
}

/** Carry a picture's sound over its join (the right-click menu's "Carry the sound over this join"): what an
 *  Option-drag of the sound's edge would do, to `frames` past the picture (less when the file has less), with a
 *  fade over the new stretch as long as it (out on a sound that runs on, in on one that starts early). The
 *  neighbour's sound is left as it is: both are heard. */
export function carrySound(tl0: Timeline, pic: ClipRef, edge: 'head' | 'tail', frames: number, srcSeconds: (src: string, c?: TimelineClip) => ClipFrames, nameOf?: NameOf): Edit | undefined {
  const plan = carryPlan(tl0, pic, edge, frames, srcSeconds);
  if (!plan.sound || plan.why && plan.reach <= plan.now) return undefined;
  const S = findClip(tl0, plan.sound)!.clip;
  const a = alone(tl0, plan.sound, edge, edge === 'tail' ? plan.reach - plan.now : plan.now - plan.reach, srcSeconds((S.src ?? ''), S), nameOf);
  if (!a) return undefined;
  const fps = tl0.fps;
  const c = a.clip;
  const len = (c.out - c.in) / speedOf(c);
  const k = edge === 'tail' ? endF(c, fps) - endF(a.pic ?? c, fps) : startF(a.pic ?? c, fps) - startF(c, fps);
  if (k > 0) {
    if (edge === 'tail') c.fadeOut = toS(Math.min(k, Math.round((len - (c.fadeIn ?? 0)) * fps)), fps);
    else c.fadeIn = toS(Math.min(k, Math.round((len - (c.fadeOut ?? 0)) * fps)), fps);
  }
  return { tl: a.tl, note: `${a.name}: ${a.words}, fading ${edge === 'tail' ? 'out' : 'in'}${a.beside ? ` (now on ${a.beside})` : ''}` };
}

/** Put a carried sound back under its picture (the menu's "Link to the picture again" on a sound that runs past
 *  it): the sound takes its picture's place, length and stretch of the file again, on the dialogue track, and
 *  the two are linked. Needs the picture still there (same file, in sync) and the dialogue track free under it. A
 *  fade that covered just the stretch taken off goes with it; the track beside, left empty, goes too. Works from
 *  the picture as well. Undefined when there is nothing to put back. */
export function relinkSound(tl0: Timeline, r: ClipRef, nameOf?: NameOf): Edit | undefined {
  const pair = linkedTracks(tl0);
  const f = findClip(tl0, r);
  if (!pair || !f) return undefined;
  // a picture off the main track has its sound only by `link`: soundOfPicture finds no other
  const linkedOff = f.track.kind === 'video' && f.track.id !== pair[0] && !!linkMate(tl0, r);
  const sRef = f.track.kind === 'audio' ? r : f.track.id === pair[0] || linkedOff ? soundOfPicture(tl0, r) : undefined;
  const pRef = f.track.kind === 'audio' ? pictureOfSound(tl0, r) : f.track.id === pair[0] || linkedOff ? r : undefined;
  if (!sRef || !pRef || partnerOf(tl0, sRef) || partnerOf(tl0, pRef)) return undefined;
  const fps = tl0.fps;
  const P0 = findClip(tl0, pRef)!.clip, S0 = findClip(tl0, sRef)!;
  const ps = startF(P0, fps), pe = endF(P0, fps);
  const room = (t: TimelineTrack) => !t.locked && !t.clips.some((c) => c.id !== S0.clip.id && startF(c, fps) < pe && endF(c, fps) > ps);
  // the sound goes back on the dialogue track; one kept by `link`, on the track it was put beside when
  // carried ("Dialogue" for "Dialogue 2"), else where it is
  const lm = linkMate(tl0, sRef);
  const byLink = !!lm && lm.trackId === pRef.trackId && lm.clipId === pRef.clipId;
  const dlg0 = byLink ? [besideOf(tl0, S0.track), S0.track].find(room) : tl0.tracks.find((t) => t.id === pair[1])!;
  if (!dlg0 || S0.track.locked || dlg0.locked || findClip(tl0, pRef)!.track.locked) return undefined;
  if (dlg0.clips.some((c) => c.id !== S0.clip.id && startF(c, fps) < pe && endF(c, fps) > ps)) return undefined;
  const tl = clone(tl0);
  const S = findClip(tl, sRef)!, P = findClip(tl, pRef)!.clip, dlg = tl.tracks.find((t) => t.id === dlg0.id)!;
  const c = S.clip;
  const offTail = endF(c, fps) - pe, offHead = ps - startF(c, fps);
  if (offTail > 0 && c.fadeOut !== undefined && Math.abs(toF(c.fadeOut, fps) - offTail) <= 1) { delete c.fadeOut; delete c.fadeOutTo; }
  if (offHead > 0 && c.fadeIn !== undefined && Math.abs(toF(c.fadeIn, fps) - offHead) <= 1) { delete c.fadeIn; delete c.fadeInFrom; }
  c.in = P.in; c.out = P.out; c.at = P.at;
  delete c.unlinked; delete P.unlinked;
  fitFades(c);
  if (S.track.id !== dlg.id) {
    S.track.clips = S.track.clips.filter((k) => k.id !== c.id);
    dlg.clips.push(c);
    // the track it was on stays, even empty (14 Nov): a "Dialogue 2" may be one the owner made and named so; "Delete
    // empty tracks" in the track menu takes it away, and ⌘Z gives back the cut before exactly
  }
  sortClips(dlg, fps);
  return { tl, note: `${nameOf?.(P) ?? clipName(P)}: its sound back to its picture's length, linked again` };
}

/** Split the clip (and its partner) at timeline frame `f`. */
export function splitClip(tl0: Timeline, r0: ClipRef, f: number): Edit | undefined {
  const r = homeOf(tl0, r0);
  const tl = clone(tl0);
  const fps = tl.fps;
  const main = findClip(tl, r);
  if (!main || f <= startF(main.clip, fps) || f >= endF(main.clip, fps)) return undefined;
  const lock = lockedWhy(tl0, [r]);
  if (lock) return refuse(lock);
  if (isLine(main.clip) && !splitText(main.clip.text ?? '', 0.5)) return refuse('A line of one word cannot be split: retype it, or trim it.');
  const links = new Map<string, string>();
  for (const ref of withPartner(tl0, r)) {
    const x = findClip(tl, ref);
    if (!x || x.track.locked) continue;
    splitIn(x.track, f, fps, links);
    sortClips(x.track, fps);
  }
  // named as it was before the cut (a line's words are halved by it)
  return { tl, note: `split ${clipName(findClip(tl0, r)!.clip)} at ${f} f` };
}

/** Remove the clip (and its partner); ripple closes the gap. */
export function deleteClip(tl0: Timeline, r: ClipRef, ripple0: boolean): Edit | undefined {
  const ripple = ripple0 && ripples(tl0, r);
  const tl = clone(tl0);
  const fps = tl.fps;
  const main = findClip(tl, r);
  if (!main) return undefined;
  const lock = lockedWhy(tl0, [r], ripple ? endF(main.clip, fps) : undefined);
  if (lock) return refuse(lock);
  // a cleaned dialogue clip deleted by itself (cleaned.ts): the clean comes off there and the original plays again;
  // the shot stays where it is
  if (main.track.cleanedFrom) {
    const tw = twinOf(tl0, r);
    if (tw) {
      main.track.clips = main.track.clips.filter((c) => c.id !== main.clip.id);
      const o = findClip(tl, tw)!;
      delete o.clip.muted;
      return { tl, note: `took the cleaned dialogue off ${clipName(o.clip)} (${main.track.id} ${main.track.name}): the original plays there again` };
    }
  }
  let cleaned = false;
  for (const ref of withPartner(tl0, r)) {
    const x = findClip(tl, ref);
    if (!x) continue;
    const s = startF(x.clip, fps), len = lenF(x.clip, fps);
    x.track.clips = x.track.clips.filter((c) => c.id !== x.clip.id);
    if (x.track.cleanedFrom) cleaned = true;
    if (ripple) shiftFrom(x.track, s + len, -len, fps);
  }
  if (ripple) { const s = startF(main.clip, fps), len = lenF(main.clip, fps); rippleRest(tl, tl0, r, s + len, -len); }
  return { tl, note: `deleted ${clipName(main.clip)}${cleaned ? ' and its cleaned dialogue' : ''}${ripple ? ', what follows moved back' : ''}` };
}

/** Change fields of one clip; `linked` applies the same change to the partner (source, gain, fades). */
export function patchClip(tl0: Timeline, r: ClipRef, patch: Partial<TimelineClip>, note: string, linked = false): Edit | undefined {
  const tl = clone(tl0);
  const refs = linked ? withPartnerOnly(tl0, r) : [r];
  const lock = lockedWhy(tl0, linked ? [r] : []) ?? (findClip(tl0, r)?.track.locked ? lockedWhy(tl0, [r]) : undefined);
  if (lock) return refuse(lock);
  let any = false;
  for (const ref of refs) {
    const x = findClip(tl, ref);
    if (!x) continue;
    Object.assign(x.clip, patch);
    for (const k of Object.keys(patch) as (keyof TimelineClip)[]) if (patch[k] === undefined) delete x.clip[k];
    any = true;
  }
  return any ? { tl, note } : undefined;
}

/** Put another take of the scene in the clip's place: same position and length, the in-point kept when the
 *  new source is long enough, else moved back so the length fits. */
export function replaceTake(tl0: Timeline, r: ClipRef, src: string, take: { scene: string; take: string }, label: string, srcSeconds?: number): Edit | undefined {
  const found = findClip(tl0, r);
  if (!found) return undefined;
  const fps = tl0.fps;
  const { clip } = found;
  const len = lenF(clip, fps);
  const need = Math.round(len * speedOf(clip));   // source frames the clip's length takes at its speed
  let inF = toF(clip.in, fps);
  if (srcSeconds) inF = Math.max(0, Math.min(inF, toF(srcSeconds, fps) - need));
  // a take shorter than the clip: the clip ends with the take (it gets shorter) rather than past it
  const outF = srcSeconds ? Math.min(inF + need, Math.floor(srcSeconds * fps + 1e-3)) : inF + need;
  // the cut remembers each take's in and out and speed here (editMemory.ts): a take put back finds them
  const fileOfC = (c: TimelineClip) => c.madeFrom ?? c.src;
  const mem = (clip.was ?? []).find((k) => k.src === src && k.pics.length === 1 && lenF(k.pics[0].clip, fps) === len);
  const back = mem?.pics[0].clip;
  const kept: KeptEdit | undefined = fileOfC(clip) && fileOfC(clip) !== src && !clip.plan
    ? { id: `k${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`, src: fileOfC(clip)!, scene: take.scene, take: clip.takeRef?.take ?? clipName(clip), frames: len, pics: [{ rel: 0, clip: (({ was: _w, ...x }) => x)(clip) }], sounds: [] }
    : undefined;
  const was = [...(kept ? [kept] : []), ...(clip.was ?? []).filter((k) => k.src !== src && k.id !== kept?.id)].slice(0, 6);
  const patch: Partial<TimelineClip> = back
    ? { src, in: back.in, out: back.out, speed: back.speed, takeRef: take, label, was: was.length ? was : undefined }
    : { src, in: toS(inF, fps), out: toS(Math.max(inF + 1, outF), fps), takeRef: take, label, was: was.length ? was : undefined };
  const e = patchClip(tl0, r, patch, `replaced ${clipName(clip)} with ${label}${back ? ', with your earlier trim put back' : ''}`, true);
  // the partner carries no memory of its own (a sound is not where a place is kept)
  if (e) { const p = partnerOf(e.tl, r); const pc = p ? findClip(e.tl, p)?.clip : undefined; if (pc) delete pc.was; }
  if (!e) return e;
  // the cleaned dialogue of the old take there comes off, and the new take's own sound plays, marked (cleaned.ts)
  const snd = found.track.kind === 'audio' ? r : partnerOf(tl0, r);
  const sc = snd ? findClip(e.tl, snd) : undefined;
  if (snd && sc) {
    const s0 = startF(sc.clip, fps);
    const gone = takeChanged(e.tl, snd.trackId, s0, s0 + lenF(sc.clip, fps), [snd.clipId]);
    if (gone) e.note += ', its cleaned dialogue taken off: take changed';
  }
  return e;
}

/** Retime a clip (and its partner): the clip keeps its place and length on the timeline and takes more or less
 *  of its source; when the source runs out first, the clip gets shorter. 1 clears the field. */
export function setSpeed(tl0: Timeline, r: ClipRef, speed: number, srcSeconds?: number): Edit | undefined {
  const found = findClip(tl0, r);
  if (!found || !(speed > 0)) return undefined;
  const fps = tl0.fps;
  const { clip } = found;
  const sp = Math.round(speed * 1000) / 1000;
  if (sp === speedOf(clip)) return undefined;
  const len = lenF(clip, fps);
  let out = clip.in + (len * sp) / fps;
  // a faster clip needs more of its file: never past its end, nor past what is known of it
  out = Math.min(out, srcSeconds ?? clip.out);
  out = Math.round(out * 1e6) / 1e6;
  return patchClip(tl0, r, { speed: sp === 1 ? undefined : sp, out }, `${clipName(clip)} speed ${Math.round(speedOf(clip) * 100)}% → ${Math.round(sp * 100)}%`, true);
}

/** Play clips faster or slower and keep what they show (13 Nov 2026: "increase the speed while keeping the
 *  tone … of the voice"). Unlike `setSpeed`, each clip keeps its in and out points, so it gets shorter or longer
 *  on the timeline, and everything after it moves by the difference on every track, markers too. The picture
 *  and its dialogue change together. The render stretches the sound without changing its pitch (atempo), and
 *  so does the page's own playback. */
export function retimeClips(tl0: Timeline, refs: ClipRef[], speed: number, what?: string): Edit | undefined {
  if (!(speed >= 0.1 && speed <= 10)) return undefined;
  const sp = Math.round(speed * 1000) / 1000;
  const tl = clone(tl0);
  const fps = tl.fps;
  // the clips and their partners, found before anything moves (a partner is matched by its place and source)
  // a cleaned dialogue clip retimes through its original (cleaned.ts), once
  const homes = refs.map((r) => homeOf(tl0, r)).filter((r, i, a) => a.findIndex((x) => x.trackId === r.trackId && x.clipId === r.clipId) === i);
  const groups = homes.map((r) => ({ r, ids: withPartner(tl0, r), at: (() => { const f = findClip(tl0, r); return f ? startF(f.clip, fps) : -1; })() }))
    .filter((g) => g.at >= 0).sort((a, b) => a.at - b.at);
  // a lock refuses the whole change: a clip or its partner on a locked track, or a locked track with clips after a
  // clip that closes or opens space (14 Nov)
  for (const g of groups) {
    const f = findClip(tl0, g.r)!;
    if (speedOf(f.clip) === sp) continue;
    const lock = lockedWhy(tl0, [g.r], ripples(tl0, g.r) ? endF(f.clip, fps) : undefined);
    if (lock) return refuse(lock);
  }
  let total = 0, changed = 0, was: number | undefined;
  const beside: string[] = [];
  for (const g of groups) {
    const main = findClip(tl, g.r);
    if (!main || speedOf(main.clip) === sp) continue;
    was ??= speedOf(main.clip);
    const oldEnd = endF(main.clip, fps);
    const mine = new Set<string>();
    for (const ref of g.ids) {
      const f = findClip(tl, ref);
      if (!f) continue;
      if (sp === 1) delete f.clip.speed; else f.clip.speed = sp;
      mine.add(f.clip.id);
    }
    const d = endF(main.clip, fps) - oldEnd;
    // only the picture and a sound linked to it close or open space (the user, 13 Nov: "if it's effects, effects are
    // on their own"); an effect, music, an insert or a lone sound changes length alone and nothing else moves (F3)
    if (d && ripples(tl0, g.r)) {
      // subtitle lines inside the shot keep their place in it; the ones after move like everything else
      const s0 = startF(main.clip, fps);
      for (const t of tl.tracks) if (t.kind === 'captions' && !t.locked) followFilm(t, { kind: 'scale', from: s0, to: oldEnd, newTo: oldEnd + d }, fps);
      for (const t of tl.tracks) if (t.kind !== 'captions') for (const c of t.clips) if (!mine.has(c.id) && startF(c, fps) >= oldEnd) c.at = toS(Math.max(0, startF(c, fps) + d), fps);
      for (const m of tl.markers) if (toF(m.at, fps) >= oldEnd) m.at = toS(Math.max(0, toF(m.at, fps) + d), fps);
    } else if (d > 0) {
      // grown alone into the next clip on its track: a sound goes on the track beside, a picture is refused. Each
      // clip of the group: a picture and its sound kept by `link` on other tracks grow together
      for (const ref of g.ids) {
        const x = findClip(tl, ref);
        if (!x) continue;
        const c = x.clip, t = x.track;
        if (!t.clips.some((k) => k.id !== c.id && startF(k, fps) < endF(c, fps) && endF(k, fps) > startF(c, fps))) continue;
        if (t.kind !== 'audio') return refuse(`${clipName(findClip(tl0, ref)!.clip)} would run ${d} f into the next clip on ${t.id} ${t.name} at that speed. Make room after it first.`);
        const home = besideIfOver(tl, t, c);
        if (!home) return refuse(`No room on ${t.id} ${t.name} or the tracks beside it for ${clipName(c)} at that speed.`);
        beside.push(home);
      }
    }
    total += d; changed++;
  }
  if (!changed) return undefined;
  for (const t of tl.tracks) sortClips(t, fps);
  const first = findClip(tl0, groups[0].r);
  const name = what ?? (changed === 1 && first ? clipName(first.clip) : `${changed} clips`);
  const len = total;
  return { tl, note: `${name} speed ${was !== undefined && changed === 1 ? `${Math.round(was * 100)}% → ` : '→ '}${Math.round(sp * 100)}%${len ? `, ${Math.abs(len)} f ${len < 0 ? 'shorter' : 'longer'}` : ''}${beside.length ? ` (now on ${[...new Set(beside)].join(', ')})` : ''}` };
}

export function patchTrack(tl0: Timeline, id: string, patch: Partial<TimelineTrack>, note: string): Edit {
  const tl = clone(tl0);
  const t = tl.tracks.find((x) => x.id === id);
  if (t) Object.assign(t, patch);
  return { tl, note };
}

export function addTrack(tl0: Timeline, kind: TrackKind): Edit {
  const tl = clone(tl0);
  const prefix = kind === 'video' ? 'V' : kind === 'audio' ? 'A' : 'C';
  const n = Math.max(0, ...tl.tracks.filter((t) => t.id.startsWith(prefix)).map((t) => Number(t.id.slice(1)) || 0)) + 1;
  const id = `${prefix}${n}`;
  const track: TimelineTrack = { id, kind, name: kind === 'video' ? 'Video' : kind === 'audio' ? 'Audio' : 'Subtitles', clips: [] };
  // video tracks stack above (V2 over V1), audio and captions below; a new sound track goes above the subtitles,
  // which stay at the bottom (a captions track is never moved or jumped over)
  const caps = tl.tracks.findIndex((t) => t.kind === 'captions');
  if (kind === 'video') tl.tracks.unshift(track);
  else if (kind === 'audio' && caps >= 0) tl.tracks.splice(caps, 0, track);
  else tl.tracks.push(track);
  return { tl, note: `added track ${id}` };
}

// ---- whole tracks (the user, 13 Nov: "delete if I right-click on the left-hand side of the track timeline …
// delete, move up, and move down, kind of the basics that you have in DaVinci"). A track's id never changes:
// clips, the paste marks, solo and the render refer to it. Which picture covers which goes by the number in the
// id (V2 over V1), so moving a picture track moves only its row.

/** The film's main picture track and its dialogue track (V1, else the first video track; A1, else the first
 *  audio track): never deleted, and never moved so that another track would take their place. */
export function mainTrackIds(tl: Timeline): Set<string> {
  const v = tl.tracks.find((t) => t.id === 'V1') ?? tl.tracks.find((t) => t.kind === 'video');
  const a = tl.tracks.find((t) => t.id === 'A1') ?? tl.tracks.find((t) => t.kind === 'audio');
  return new Set([v?.id, a?.id].filter((x): x is string => !!x));
}

const trackLabel = (t: TimelineTrack) => `${t.id} ${t.name}`;
const clipCount = (n: number) => `${n} clip${n === 1 ? '' : 's'}`;

/** Why a track cannot be deleted (a few words), or undefined when it can. */
export function whyNotDeleteTrack(tl: Timeline, id: string): string | undefined {
  const t = tl.tracks.find((x) => x.id === id);
  if (!t) return 'not in this cut';
  if (mainTrackIds(tl).has(id)) return t.kind === 'video' ? 'the main picture' : 'the dialogue track';
  if (t.locked) return 'locked';
  return undefined;
}

/** Remove a track and every clip on it. Nothing on the other tracks moves. */
export function deleteTrack(tl0: Timeline, id: string): Edit | undefined {
  if (whyNotDeleteTrack(tl0, id)) return undefined;
  const tl = clone(tl0);
  const t = tl.tracks.find((x) => x.id === id)!;
  // a cleaned track gone: the originals it stood over play again (cleaned.ts), or that dialogue would go silent
  let back = 0;
  if (t.cleanedFrom) for (const c of t.clips) { const tw = twinOf(tl0, { trackId: id, clipId: c.id }); const o = tw ? findClip(tl, tw) : undefined; if (o?.clip.muted) { delete o.clip.muted; back++; } }
  tl.tracks = tl.tracks.filter((x) => x.id !== id);
  const again = back ? `; the original dialogue under it plays again (${clipCount(back)})` : '';
  return { tl, note: `${t.clips.length ? `deleted track ${trackLabel(t)} (${clipCount(t.clips.length)})` : `deleted empty track ${trackLabel(t)}`}${again}` };
}

/** The tracks "Delete empty tracks" would remove: no clips, not the main picture or dialogue, not locked. */
export function emptyTracks(tl: Timeline): TimelineTrack[] {
  const keep = mainTrackIds(tl);
  return tl.tracks.filter((t) => !t.clips.length && !keep.has(t.id) && !t.locked);
}

export function deleteEmptyTracks(tl0: Timeline): Edit | undefined {
  const gone = emptyTracks(tl0);
  if (!gone.length) return undefined;
  const ids = new Set(gone.map((t) => t.id));
  const tl = clone(tl0);
  tl.tracks = tl.tracks.filter((t) => !ids.has(t.id));
  return { tl, note: gone.length === 1 ? `deleted empty track ${trackLabel(gone[0])}` : `deleted ${gone.length} empty tracks: ${gone.map(trackLabel).join(', ')}` };
}

/** Why a track cannot move one row up (-1) or down (1), or undefined when it can. It changes place only with
 *  the next track of its own kind; a captions track stays where it is and is never jumped over. */
export function whyNotMoveTrack(tl: Timeline, id: string, dir: -1 | 1): string | undefined {
  const i = tl.tracks.findIndex((x) => x.id === id);
  if (i < 0) return 'not in this cut';
  const t = tl.tracks[i];
  if (t.kind === 'captions') return 'captions stay put';
  const n = tl.tracks[i + dir];
  const kind = t.kind === 'video' ? 'picture' : 'sound';
  if (!n || (n.kind !== t.kind && n.kind !== 'captions')) return `${dir < 0 ? 'top' : 'bottom'} of the ${kind} tracks`;
  if (n.kind === 'captions') return `captions ${dir < 0 ? 'above' : 'below'}`;
  // without a V1 (or an A1) the first track of the kind is the main one: a move must not hand that over
  const before = [...mainTrackIds(tl)].join();
  const tracks = [...tl.tracks];
  [tracks[i], tracks[i + dir]] = [tracks[i + dir], tracks[i]];
  if ([...mainTrackIds({ ...tl, tracks })].join() !== before) return `the main ${kind} stays first`;
  // a cleaned track stays right under the track it was cleaned from (cleaned.ts): no move puts another between them
  const apart = (ts: TimelineTrack[]) => ts.filter((x, k) => { const oi = ts.findIndex((y) => y.id === x.cleanedFrom); return !!x.cleanedFrom && oi >= 0 && (oi > k || ts.slice(oi + 1, k).some((y) => y.cleanedFrom !== x.cleanedFrom)); }).map((x) => x.id);
  const was = new Set(apart(tl.tracks));
  const split = tl.tracks.find((x) => apart(tracks).includes(x.id) && !was.has(x.id));
  if (split) return `${split.id} stays under ${split.cleanedFrom}, the track it was cleaned from`;
  return undefined;
}

/** Swap a track with its neighbour of the same kind. Only the rows change place: ids, clips and what covers
 *  what stay as they were. */
export function moveTrack(tl0: Timeline, id: string, dir: -1 | 1): Edit | undefined {
  if (whyNotMoveTrack(tl0, id, dir)) return undefined;
  const tl = clone(tl0);
  const i = tl.tracks.findIndex((x) => x.id === id);
  const t = tl.tracks[i];
  [tl.tracks[i], tl.tracks[i + dir]] = [tl.tracks[i + dir], tl.tracks[i]];
  return { tl, note: `moved track ${trackLabel(t)} ${dir < 0 ? 'up' : 'down'}` };
}

/** A new name for a track; its id stays. Undefined for an empty name or the same one. */
export function renameTrack(tl0: Timeline, id: string, name: string): Edit | undefined {
  const t0 = tl0.tracks.find((x) => x.id === id);
  const n = name.replace(/\s+/g, ' ').trim().slice(0, 40);
  if (!t0 || !n || n === t0.name) return undefined;
  const tl = clone(tl0);
  tl.tracks.find((x) => x.id === id)!.name = n;
  return { tl, note: `renamed track ${id}: ${t0.name} → ${n}` };
}

export function addMarker(tl0: Timeline, f: number, text: string): Edit {
  const tl = clone(tl0);
  tl.markers.push({ at: toS(f, tl.fps), text, by: 'user' });
  tl.markers.sort((a, b) => a.at - b.at);
  return { tl, note: `marker at ${f} f: ${text}` };
}

/** Every cut point (clip edges on every track) except the clips being dragged, for snapping. */
export function cutPoints(tl: Timeline, except: Set<string>): number[] {
  const pts = new Set<number>([0]);
  for (const t of tl.tracks) for (const c of t.clips) {
    if (except.has(c.id)) continue;
    pts.add(startF(c, tl.fps));
    pts.add(endF(c, tl.fps));
  }
  return [...pts];
}

/** The nearest snap for a set of moving edges: the delta correction, when one lands within `tol` frames. */
export function snapDelta(edges: number[], points: number[], tol: number): number | undefined {
  let best: number | undefined;
  for (const e of edges) for (const p of points) {
    const d = p - e;
    if (Math.abs(d) <= tol && (best === undefined || Math.abs(d) < Math.abs(best))) best = d;
  }
  return best;
}

/** What plays at frame f: the clip of the top video track that is not muted (solo respected). */
export function pictureAt(tl: Timeline, f: number): { track: TimelineTrack; clip: TimelineClip } | undefined {
  const fps = tl.fps;
  const solo = tl.tracks.some((t) => t.kind === 'video' && t.solo);
  // as the render does it: a clip on a higher picture track covers the ones under it
  const num = (t: TimelineTrack) => Number(/\d+/.exec(t.id)?.[0] ?? 0);
  for (const t of tl.tracks.filter((x) => x.kind === 'video').sort((a, b) => num(b) - num(a))) {
    if (t.muted || (solo && !t.solo)) continue;
    // two clips of one track on the frame (one ends half a frame past the next one's start): the later one, as the render
    // lays them (fullsize.ts layBaseTrack; on an upper track the later clip is drawn over the earlier one)
    let c: TimelineClip | undefined;
    for (const x of t.clips) if (!x.muted && startF(x, fps) <= f && endF(x, fps) > f) c = x;
    if (c) return { track: t, clip: c };
  }
  return undefined;
}

/** The picture as a list of stretches (what the two-video fallback plays), gaps left out. */
export function pictureSegments(tl: Timeline): { from: number; to: number; clip: TimelineClip }[] {
  const fps = tl.fps;
  const edges = new Set<number>();
  for (const t of tl.tracks) if (t.kind === 'video') for (const c of t.clips) { edges.add(startF(c, fps)); edges.add(endF(c, fps)); }
  const pts = [...edges].sort((a, b) => a - b);
  const segs: { from: number; to: number; clip: TimelineClip }[] = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const p = pictureAt(tl, pts[i]);
    if (!p) continue;
    const last = segs[segs.length - 1];
    if (last && last.clip.id === p.clip.id && last.to === pts[i]) last.to = pts[i + 1];
    else segs.push({ from: pts[i], to: pts[i + 1], clip: p.clip });
  }
  return segs;
}

/** Whether two timelines hold the same edit (tracks and markers), for restore and undo. */
export function sameEdit(a: Timeline, b: Timeline): boolean {
  return JSON.stringify([a.tracks, a.markers]) === JSON.stringify([b.tracks, b.markers]);
}
