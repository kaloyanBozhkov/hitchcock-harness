// The cut remembers the user's edit of each take at a place: a take put back after trying another comes back with the
// trim it had there.
//
// A take or shot that goes into a place for the first time comes in as its own (whole). When it takes the place of
// another take's clips, those clips as the user had cut them are kept: their in and out, speed, pieces, mirror, fades
// and level, and their sound (the clips of the same file playing in step with them, on whatever track, with their own
// in, out and offset). Where the memory lives: on the new picture clip itself (`was`, newest first), so it travels with
// the cut's versions, its undo and its history and never needs a file of its own; an undo of a swap is a plain undo.
// How a place is known: by the clips that play it, not by a time, so the memory moves with them. When the take whose
// edit is kept goes back there (a shot, or the whole take), it comes back as it was. A take whose file or shots changed
// since (another length, other cuts) is laid whole, and the step says so. A remembered sound never goes over a clip that
// sits where it used to be: it is laid with its picture instead, and the step says so. Pure.
import type { KeptEdit, Timeline, TimelineClip, TimelineTrack } from '@/server/types';
import { endF, lenF, speedOf, startF, toF } from './model';

const toS = (f: number, fps: number) => Math.round((f / fps) * 1e6) / 1e6;
const fileOf = (c: TimelineClip): string | undefined => c.madeFrom ?? c.src;
/** The film time of the file's second 0 for a clip: two clips of one file with the same are in step. */
const zero = (c: TimelineClip): number => c.at - c.in / speedOf(c);
/** At most this many remembered edits on one clip (the cut travels to the phone, over a slow link too). */
export const KEEP_MAX = 6;

let seq = 0;
const strip = (c: TimelineClip): TimelineClip => { const { was: _w, ...rest } = c; void _w; return JSON.parse(JSON.stringify(rest)) as TimelineClip; };

/** The sound clips that are a picture clip's own: the same file, at the same speed, in step with it (a frame of slack),
 *  the middle of what they play inside what the picture plays (a lead or a tail carried over the next shot counts; the
 *  tail of the shot before, carried over this one, does not). Cleaned dialogue tracks are left out. */
export function ownSounds(tl: Timeline, pics: TimelineClip[]): { track: TimelineTrack; clip: TimelineClip; pic: TimelineClip }[] {
  const fps = tl.fps;
  const out: { track: TimelineTrack; clip: TimelineClip; pic: TimelineClip }[] = [];
  for (const t of tl.tracks) {
    if (t.kind !== 'audio' || t.cleanedFrom) continue;
    for (const c of t.clips) {
      if (c.plan || !fileOf(c)) continue;
      const mid = (c.in + c.out) / 2;
      const p = pics.find((x) => !x.plan && fileOf(x) === fileOf(c) && speedOf(x) === speedOf(c) && Math.abs(zero(x) - zero(c)) * fps <= 1 && mid >= x.in - 1e-6 && mid <= x.out + 1e-6);
      if (p) out.push({ track: t, clip: c, pic: p });
    }
  }
  return out;
}

/** The sound clips that go with a whole place's picture clips when they are all replaced (a whole take laid
 *  over a scene of mixed takes once left two of its sounds behind, a split edit on A1 and a line carried onto Dialogue 2). `ownSounds`, any clip linked to one of them by `link` (same file), and a sound of one
 *  of their files, in step with one of them, lying wholly inside the place (`from`–`to`, frames): a line carried over
 *  another of the scene's shots (Dialogue 2's line carried over a listener's shot). Cleaned dialogue tracks
 *  are left out (their clips follow their originals, cleaned.ts). A sound that is none of these (music, effects, a
 *  sound of another file, one running out of the place that no picture of it holds) is not theirs: it stays. */
export function placeSounds(tl: Timeline, pics0: TimelineClip[], from: number, to: number): { track: TimelineTrack; clip: TimelineClip; pic: TimelineClip }[] {
  const fps = tl.fps;
  const pics = pics0.filter((c) => !c.plan && fileOf(c));
  const out = ownSounds(tl, pics);
  const has = new Set(out.map((s) => s.clip));
  for (const t of tl.tracks) {
    if (t.kind !== 'audio' || t.cleanedFrom) continue;
    for (const c of t.clips) {
      if (has.has(c) || c.plan || !fileOf(c)) continue;
      const linked = c.link ? pics.find((x) => x.link === c.link && fileOf(x) === fileOf(c)) : undefined;
      const inStep = !linked && startF(c, fps) >= from && endF(c, fps) <= to
        ? pics.find((x) => fileOf(x) === fileOf(c) && speedOf(x) === speedOf(c) && Math.abs(zero(x) - zero(c)) * fps <= 1) : undefined;
      const p = linked ?? inStep;
      if (p) { out.push({ track: t, clip: c, pic: p }); has.add(c); }
    }
  }
  return out;
}

/** The edit of `pics` (a place's picture clips, of one take, or the whole scene's) to keep: undefined when they are
 *  boards or planned shots (nothing of the user's to keep). `take`: the take as read now (its cuts and length). A whole
 *  scene's (`whole`) keeps every sound that goes with it (placeSounds), so a mix of takes, its split edits and its lines
 *  carried onto another track come back as they were. */
export function keptOf(tl: Timeline, pics0: TimelineClip[], o: { src: string; scene: string; take: string; seconds?: number; cuts?: number[]; whole?: boolean }): KeptEdit | undefined {
  const fps = tl.fps;
  const pics = pics0.filter((c) => !c.plan && c.src).sort((a, b) => startF(a, fps) - startF(b, fps));
  if (!pics.length) return undefined;
  const at0 = startF(pics[0], fps);
  const frames = Math.max(...pics.map((c) => endF(c, fps))) - at0;
  const own = o.whole ? placeSounds(tl, pics, at0, at0 + frames) : ownSounds(tl, pics);
  const sounds = own.map((s) => ({ rel: startF(s.clip, fps) - at0, track: s.track.id, trackName: s.track.name, clip: strip(s.clip) }));
  return {
    id: `k${Date.now().toString(36)}${(seq++).toString(36)}`, src: o.src, scene: o.scene, take: o.take,
    ...(o.seconds !== undefined ? { seconds: o.seconds } : {}), ...(o.cuts ? { cuts: o.cuts } : {}),
    frames, pics: pics.map((c) => ({ rel: startF(c, fps) - at0, clip: strip(c) })), sounds, ...(o.whole ? { whole: true } : {}),
  };
}

/** The memory a new clip carries: the edit just kept, then everything the clips it replaces carried, newest first, each
 *  once; none of the take now going in (what was kept of it is used, or out of date). */
export function carried(fresh: KeptEdit | undefined, from: TimelineClip[], incoming: string): KeptEdit[] {
  const out: KeptEdit[] = [];
  const seen = new Set<string>();
  for (const e of [...(fresh ? [fresh] : []), ...from.flatMap((c) => c.was ?? [])]) {
    if (seen.has(e.id) || e.src === incoming) continue;
    seen.add(e.id);
    out.push(e);
  }
  return out.slice(0, KEEP_MAX);
}

/** Which shot of the take as it was read (its cuts then) a kept clip shows: the one its middle falls in, 1, 2, 3 …. */
function shotIndex(e: KeptEdit, c: TimelineClip): number {
  const mid = (c.in + c.out) / 2;
  const cuts = e.cuts ?? [];
  return cuts.filter((x) => x <= mid).length + 1;
}

export interface Recall { entry: KeptEdit; pics: KeptEdit['pics']; sounds: KeptEdit['sounds']; frames: number; rel0: number }

/** The remembered edit of `take` among `entries` (newest first): of its shot `i` (the take's place 1, 2, 3 …), or with
 *  `whole` the whole take. `stale`: there is one, but the take changed since (its length or its cuts), so it is laid
 *  whole; why, in words. Undefined when nothing of it is kept. */
export function recall(entries: KeptEdit[], take: { src: string; seconds?: number; cuts?: number[] }, fps: number, want: { i?: number; whole?: boolean }): Recall | { stale: string } | undefined {
  // a shot of the take: only the take's own clips of it (a whole scene's memory of a mix of takes holds the other take's
  // pieces too, and the take's cuts say nothing about where they are)
  const ofShot = (e: KeptEdit, p: KeptEdit['pics'][number]) => fileOf(p.clip) === e.src && shotIndex(e, p.clip) === want.i;
  for (const e of entries) {
    if (e.src !== take.src) continue;
    if (want.whole ? !e.whole : !e.pics.some((p) => ofShot(e, p))) continue;
    const f = (s: number) => toF(s, fps);
    if (e.seconds !== undefined && take.seconds !== undefined && Math.abs(f(e.seconds) - f(take.seconds)) > 1) return { stale: `the take's file is another length now (${take.seconds.toFixed(2)} s, it was ${e.seconds.toFixed(2)} s)` };
    if (e.cuts && take.cuts && (e.cuts.length !== take.cuts.length || e.cuts.some((c, k) => Math.abs(f(c) - f(take.cuts![k])) > 1))) return { stale: 'the take is cut into its shots differently now' };
    const pics = want.whole ? e.pics : e.pics.filter((p) => ofShot(e, p));
    const ids = new Set(pics.map((p) => p.clip));
    // the whole scene: every sound kept with it (a line carried over another shot of the scene too); a shot: its own
    const sounds = want.whole ? e.sounds : e.sounds.filter((s) => {
      const mid = (s.clip.in + s.clip.out) / 2;
      return [...ids].some((p) => fileOf(p) === fileOf(s.clip) && mid >= p.in - 1e-6 && mid <= p.out + 1e-6 && speedOf(p) === speedOf(s.clip));
    });
    const rel0 = Math.min(...pics.map((p) => p.rel));
    const frames = Math.max(...pics.map((p) => p.rel + lenF(p.clip, fps))) - rel0;
    return { entry: e, pics, sounds, frames, rel0 };
  }
  return undefined;
}

/** What a recall restores, said for the step: "trims, 110%, its sound on A4 Dialogue 2". */
export function recallWords(r: Recall, fps: number): string {
  const bits: string[] = [];
  const sp = [...new Set(r.pics.map((p) => speedOf(p.clip)))].filter((x) => x !== 1);
  if (r.pics.length > 1) bits.push(`${r.pics.length} pieces`);
  if (sp.length) bits.push(sp.map((x) => `${Math.round(x * 100)}%`).join(', '));
  if (r.pics.some((p) => p.clip.flip)) bits.push('mirrored');
  const other = [...new Set(r.sounds.filter((s) => s.track !== 'A1').map((s) => `${s.track}${s.trackName ? ` ${s.trackName}` : ''}`))];
  if (other.length) bits.push(`its sound on ${other.join(' and ')}`);
  else if (r.sounds.some((s) => s.clip.unlinked)) bits.push('its sound set apart');
  void fps;
  return bits.length ? ` (${bits.join(', ')})` : '';
}

/** The remembered clips laid at frame `at` of the cut (already made room for: the place is `r.frames` long there): the
 *  pictures on `v`, each sound on its own track when that track is there, unlocked and free where it goes, else beside
 *  its picture on `a` (free there), else left out. Fresh ids and links where the cut uses them already. The first
 *  picture's id, and what could not go back as it was. */
export function layRecall(tl: Timeline, v: TimelineTrack, a: TimelineTrack | undefined, r: Recall, at: number): { first: string; ids: string[]; said: string[] } {
  const fps = tl.fps;
  const usedIds = new Set(tl.tracks.flatMap((t) => t.clips.map((c) => c.id)));
  const usedLinks = new Set(tl.tracks.flatMap((t) => t.clips.flatMap((c) => (c.link ? [c.link] : []))));
  const fresh = (id: string) => { let x = id; for (let k = 2; usedIds.has(x); k++) x = `${id}.r${k}`; usedIds.add(x); return x; };
  const relink = new Map<string, string>();
  const linkOf = (l: string | undefined) => {
    if (!l) return undefined;
    if (!relink.has(l)) { let x = l; for (let k = 2; usedLinks.has(x); k++) x = `${l}.r${k}`; usedLinks.add(x); relink.set(l, x); }
    return relink.get(l);
  };
  const place = (rel: number) => at + rel - r.rel0;
  const ids: string[] = [];
  const said: string[] = [];
  const picIds = new Map<TimelineClip, string>();
  for (const p of r.pics) {
    const id = fresh(p.clip.id);
    const l = linkOf(p.clip.link);
    const c: TimelineClip = { ...JSON.parse(JSON.stringify(p.clip)) as TimelineClip, id, at: toS(place(p.rel), fps), ...(l ? { link: l } : {}) };
    v.clips.push(c);
    picIds.set(p.clip, id);
    ids.push(id);
  }
  const free = (t: TimelineTrack, s: number, e: number) => !t.clips.some((k) => startF(k, fps) < e && endF(k, fps) > s);
  for (const s of r.sounds) {
    const from = place(s.rel);
    const len = lenF(s.clip, fps);
    const home = tl.tracks.find((t) => t.id === s.track && t.kind === 'audio');
    const l = linkOf(s.clip.link);
    const clip: TimelineClip = { ...JSON.parse(JSON.stringify(s.clip)) as TimelineClip, at: toS(Math.max(0, from), fps), ...(l ? { link: l } : {}) };
    // still there as it was (a sound the swap left in place): nothing to put back
    const there = home?.clips.find((k) => fileOf(k) === fileOf(s.clip) && Math.abs(startF(k, fps) - from) <= 1 && toF(k.in, fps) === toF(s.clip.in, fps) && toF(k.out, fps) === toF(s.clip.out, fps));
    if (there) { if (l) there.link = l; continue; }
    if (from >= 0 && home && !home.locked && !home.cleanedFrom && free(home, from, from + len)) {
      home.clips.push({ ...clip, id: fresh(s.clip.id) });
      continue;
    }
    // its spot is taken (or its track gone): its picture's own sound, linked, where the picture is
    const pic = r.pics.find((p) => fileOf(p.clip) === fileOf(s.clip) && (s.clip.in + s.clip.out) / 2 >= p.clip.in - 1e-6 && (s.clip.in + s.clip.out) / 2 <= p.clip.out + 1e-6);
    const where = !home ? `${s.track} is no longer in the cut` : home.locked ? `${home.id} ${home.name} is locked` : `a clip sits where it was on ${home.id} ${home.name}`;
    if (pic && a && !a.locked) {
      const pa = place(pic.rel), pe = pa + lenF(pic.clip, fps);
      if (free(a, pa, pe)) {
        const pid = picIds.get(pic.clip)!;
        a.clips.push({ ...JSON.parse(JSON.stringify(pic.clip)) as TimelineClip, id: fresh(`${pid}a`), at: toS(pa, fps), ...(l ? { link: l } : {}) });
        said.push(`its sound could not go back as it was (${where}): it plays with its picture on ${a.id} instead`);
        continue;
      }
    }
    said.push(`its sound could not go back as it was (${where}), and is left out`);
  }
  for (const t of tl.tracks) t.clips.sort((x, y) => x.at - y.at);
  return { first: ids[0], ids, said: [...new Set(said)] };
}
