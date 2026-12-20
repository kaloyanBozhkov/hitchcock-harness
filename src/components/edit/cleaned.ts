// The cleaned dialogue: a cleaned version of the dialogue (the voice split from the music and noise, for one) goes on a
// track of its own under the dialogue, with the original kept and muted there, so either can be muted and the two
// compared. It is made only when the user asks, and only for the stretch asked for (a whole shot or part of one).
//
// In the cut file: a sound track with `cleanedFrom: "<the track it was cleaned from>"` ("A4 Dialogue demucsed" under
// "A1 Dialogue"). Each of its clips lies exactly over a clip of that track (the same first frame and the same length:
// its twin), points at the cleaned file, and plays; the twin under it is the original, kept and `muted`. A clean of part
// of a shot splits the shot first (the page's split), so the twin is always one whole clip. Nothing here makes such a
// track: Alma's drop does, on the user's word (recipes/edit.md), and the server checks it (timeline.ts).
//
// What keeps the two together on the page (model.ts and EditPage's `apply`): a move, trim, split, roll or speed change
// of the shot does the same to its cleaned clip (`keepCleaned`, after every edit, by the clips' ids), a delete of the
// shot takes the cleaned clip with it, another take put in its place takes the cleaned clip off and marks the place
// (`takeChanged`, `notCleaned` on the new take's sound). Old cuts, whose Dialogue clips were repointed at the cleaned
// files, have no `cleanedFrom` and nothing here touches them. Pure: the page, the server and scripts/cleaned-dialogue-test.ts.
import type { Timeline, TimelineClip, TimelineTrack } from '@/server/types';

export interface Ref { trackId: string; clipId: string }
type Tracks = Pick<Timeline, 'tracks'>;

const fr = (s: number, fps: number) => Math.round(s * fps);
const sp = (c: TimelineClip) => (c.speed && c.speed > 0 ? c.speed : 1);
const startF = (c: TimelineClip, fps: number) => fr(c.at, fps);
const lenF = (c: TimelineClip, fps: number) => Math.max(1, fr(c.at + (c.out - c.in) / sp(c), fps) - fr(c.at, fps));
const r6 = (n: number) => Math.round(n * 1e6) / 1e6;
const clone = <T,>(x: T): T => JSON.parse(JSON.stringify(x)) as T;

/** The words the page draws on the cleaned track where another take went in after the clean. */
export const TAKE_CHANGED = 'take changed';

/** The cleaned tracks made from track `id`, in their order. */
export const cleanedTracksOf = (tl: Tracks, id: string): TimelineTrack[] => tl.tracks.filter((t) => t.kind === 'audio' && t.cleanedFrom === id);
/** The track a cleaned track was made from. */
export const originOf = (tl: Tracks, t: TimelineTrack): TimelineTrack | undefined => (t.cleanedFrom ? tl.tracks.find((x) => x.id === t.cleanedFrom && x.kind === 'audio') : undefined);
export const hasCleaned = (tl: Tracks): boolean => tl.tracks.some((t) => !!t.cleanedFrom);

/** The dialogue tracks, as the stems, the subtitles' dialogue list and What's next count them: the first sound track (A1
 *  when there is one, never a cleaned track), the tracks the page made beside it for overlapping sounds, named after it
 *  with a number ("Dialogue 2"), and the cleaned tracks of any of those. Per stretch the one that is not muted plays: a
 *  muted original drops out wherever its cleaned clip plays, so "the dialogue in use" is these tracks' unmuted clips. */
export function dialogueTrackIds(tl: Tracks): Set<string> {
  const audio = tl.tracks.filter((t) => t.kind === 'audio');
  const main = audio.find((t) => t.id === 'A1') ?? audio.find((t) => !t.cleanedFrom) ?? audio[0];
  if (!main) return new Set();
  const esc = main.name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const beside = new RegExp(`^${esc} \\d+$`);
  const ids = new Set(audio.filter((t) => !t.cleanedFrom && (t.id === main.id || beside.test(t.name))).map((t) => t.id));
  for (const t of audio) if (t.cleanedFrom && ids.has(t.cleanedFrom)) ids.add(t.id);
  return ids;
}

const at = (tl: Tracks, r: Ref) => {
  const track = tl.tracks.find((t) => t.id === r.trackId);
  const clip = track?.clips.find((c) => c.id === r.clipId);
  return track && clip ? { track, clip } : undefined;
};
/** Two clips in the same place: the same first frame and the same length. */
const samePlace = (a: TimelineClip, b: TimelineClip, fps: number) => startF(a, fps) === startF(b, fps) && lenF(a, fps) === lenF(b, fps);

/** The other half of a cleaned pair: for a clip on a cleaned track, the clip of its origin track exactly under it (the
 *  original); for a clip of a track that has cleaned tracks, the cleaned clip exactly over it. Undefined otherwise. */
export function twinOf(tl: Timeline, r: Ref): Ref | undefined {
  const x = at(tl, r);
  if (!x || x.clip.plan || x.track.kind !== 'audio') return undefined;
  const fps = tl.fps;
  if (x.track.cleanedFrom) {
    const o = originOf(tl, x.track);
    const under = o?.clips.filter((c) => !c.plan && samePlace(c, x.clip, fps)) ?? [];
    // the muted one first (the original kept for comparing), then the same stretch of its file
    const c = under.find((k) => k.muted) ?? under.find((k) => Math.abs(k.in - x.clip.in) < 0.5 / fps) ?? under[0];
    return c && o ? { trackId: o.id, clipId: c.id } : undefined;
  }
  for (const t of cleanedTracksOf(tl, x.track.id)) {
    const c = t.clips.find((k) => !k.plan && samePlace(k, x.clip, fps));
    if (c && twinOf(tl, { trackId: t.id, clipId: c.id })?.clipId === x.clip.id) return { trackId: t.id, clipId: c.id };
  }
  return undefined;
}
/** Is this clip a cleaned clip with its original under it? */
export const isCleanedClip = (tl: Timeline, r: Ref): boolean => !!at(tl, r)?.track.cleanedFrom && !!twinOf(tl, r);

/** Every cleaned clip of the cut with its original. */
export function cleanedPairs(tl: Timeline): { cleaned: Ref; original: Ref }[] {
  const out: { cleaned: Ref; original: Ref }[] = [];
  for (const t of tl.tracks) {
    if (!t.cleanedFrom || t.kind !== 'audio') continue;
    for (const c of t.clips) {
      const o = twinOf(tl, { trackId: t.id, clipId: c.id });
      if (o) out.push({ cleaned: { trackId: t.id, clipId: c.id }, original: o });
    }
  }
  return out;
}

/** Where the cleaned track has nothing because another take went in after the clean: each dialogue clip with
 *  `notCleaned`, drawn on its track's cleaned tracks, unless a cleaned clip lies over it there now. Frames. */
export function notCleanedMarks(tl: Timeline): { trackId: string; from: number; to: number; why: string; clipId: string }[] {
  const fps = tl.fps;
  const out: { trackId: string; from: number; to: number; why: string; clipId: string }[] = [];
  for (const o of tl.tracks) {
    if (o.kind !== 'audio' || o.cleanedFrom) continue;
    const cl = cleanedTracksOf(tl, o.id);
    if (!cl.length) continue;
    for (const c of o.clips) {
      if (!c.notCleaned) continue;
      const s = startF(c, fps), e = s + lenF(c, fps);
      for (const t of cl) if (!t.clips.some((k) => startF(k, fps) < e && startF(k, fps) + lenF(k, fps) > s)) out.push({ trackId: t.id, from: s, to: e, why: c.notCleaned, clipId: c.id });
    }
  }
  return out;
}

/** Another take went in at frames [from, to) of the dialogue track `trackId` (the menu's "Replace with another take",
 *  the Inspector's, the Takes view's "Use in the film", the New takes page): the cleaned clips over that stretch were
 *  made from the old take's sound, so they come off, and the new sound, unmuted, is marked "take changed" there. Works
 *  on `tl` in place (the callers hand it their own copy); answers how many cleaned clips came off. `mark`: the new
 *  sound clip(s) to mark (their ids), when they are known. */
export function takeChanged(tl: Timeline, trackId: string, from: number, to: number, mark: string[] = []): number {
  const fps = tl.fps;
  let gone = 0;
  // the originals under the cleaned clips that come off: one still in the cut and not the new sound (a sound of the old
  // take the swap did not take away) plays again, as when only the cleaned clip is deleted
  const under: string[] = [];
  for (const t of cleanedTracksOf(tl, trackId)) {
    const off = t.clips.filter((c) => startF(c, fps) < to && startF(c, fps) + lenF(c, fps) > from);
    for (const c of off) { const tw = twinOf(tl, { trackId: t.id, clipId: c.id }); if (tw) under.push(tw.clipId); }
    gone += off.length;
    t.clips = t.clips.filter((c) => !off.includes(c));
  }
  if (!gone) return 0;
  const o = tl.tracks.find((t) => t.id === trackId);
  for (const c of o?.clips ?? []) {
    if (mark.includes(c.id)) { delete c.muted; c.notCleaned = TAKE_CHANGED; }
    else if (under.includes(c.id)) delete c.muted;
  }
  return gone;
}

/** Why a clip may not be moved by the page onto track `toId` for its cleaned dialogue's sake (a
 *  sound of a pick-up dragged from A1 onto "A4 Dialogue demucsed", the row under it, sat there with nothing under it to
 *  clean, and Alma's every drop was refused). A cleaned track holds only cleaned clips, each exactly over its original,
 *  which only Alma's drop lays there: no clip is moved, pasted or dropped onto one. Undefined when the move may go. */
export function cleanedMoveWhy(tl: Tracks, toId: string): string | undefined {
  const to = tl.tracks.find((t) => t.id === toId);
  if (!to?.cleanedFrom || to.kind !== 'audio') return undefined;
  const o = originOf(tl, to);
  return `${to.id} ${to.name} holds only the cleaned versions of ${o ? `${o.id} ${o.name}'s` : 'its track\'s'} clips, each over its original: put the sound on another sound track (one beside ${o ? o.name : 'it'}, or ${o ? o.name : 'its track'} itself)`;
}

/** After an edit on the page: every cleaned clip follows its original, found in the cut before the edit by place and
 *  in the cut after it by id. The original moved, trimmed, rolled or sped up: the cleaned clip takes its place, its
 *  speed and the same change of in and out. The original gone (the shot deleted): the cleaned clip goes too. The
 *  original's file changed (another take in its place): the cleaned clip comes off and the original plays, marked "take
 *  changed". The original carried onto another sound track ("Dialogue 2", made beside its own; or back): the cleaned
 *  clip goes along, onto a cleaned track of that one. A cleaned clip the edit took away itself, or one moved off its track, is left as the edit left it. The
 *  same timeline comes back when nothing needed doing; `said` is what to add to the step's words. */
export function keepCleaned(before: Timeline | undefined, after: Timeline): { tl: Timeline; said: string[] } {
  const pairs = before ? cleanedPairs(before) : [];
  if (!before || !pairs.length) return { tl: after, said: [] };
  const fps = after.fps;
  let tl: Timeline | undefined;
  const own = () => (tl ??= clone(after));
  const find = (t: Timeline, id: string) => { for (const track of t.tracks) { const clip = track.clips.find((c) => c.id === id); if (clip) return { track, clip }; } return undefined; };
  let gone = 0, changed = 0, moved = 0;
  for (const p of pairs) {
    const O0 = at(before, p.original)!.clip, C0 = at(before, p.cleaned)!.clip;
    const C1x = find(tl ?? after, C0.id);
    if (!C1x) continue;
    if (C1x.track.id !== p.cleaned.trackId) {
      // carried by the edit onto a track beside its cleaned track (no room there): back on it, to be placed with its
      // original below; that track goes again when this edit made it and left it empty
      const ct = before.tracks.find((x) => x.id === p.cleaned.trackId)!;
      if (!sideOf(C1x.track, ct)) continue;
      const w = own();
      const st = w.tracks.find((x) => x.id === C1x.track.id)!;
      const c = st.clips.find((x) => x.id === C0.id)!;
      st.clips = st.clips.filter((x) => x !== c);
      w.tracks.find((x) => x.id === p.cleaned.trackId)!.clips.push(c);
      if (!st.clips.length && !before.tracks.some((x) => x.id === st.id)) w.tracks = w.tracks.filter((x) => x !== st);
    }
    let O1a = find(tl ?? after, O0.id);
    if (O1a && O1a.track.id !== p.original.trackId) {
      // the original carried onto the track made beside its own ("Dialogue 2": a shot dragged over its neighbour, a sound
      // run over the next): its cleaned clip goes along, onto a cleaned track of that one, so the two stay a pair
      // (any other sound track as well, a cleaned clip left behind would lie over nothing, which the cut refuses;
      // the original back from "Dialogue 2" onto the dialogue track takes its cleaned clip back under it the same way)
      const from = before.tracks.find((x) => x.id === p.original.trackId)!;
      if (O1a.track.kind !== 'audio' || O1a.track.cleanedFrom) continue;
      const w = own();
      O1a = find(w, O0.id)!;
      const home = cleanedHome(w, O1a.track, w.tracks.find((x) => x.id === p.cleaned.trackId)!, from, O1a.clip, fps);
      const was = w.tracks.find((x) => x.id === p.cleaned.trackId)!;
      const c = was.clips.find((x) => x.id === C0.id)!;
      was.clips = was.clips.filter((x) => x !== c);
      home.clips.push(c);
      moved++;
    }
    if (!O1a) {
      const t = own().tracks.find((x) => x.id === p.cleaned.trackId)!;
      t.clips = t.clips.filter((c) => c.id !== C0.id);
      gone++;
      continue;
    }
    if (O1a.clip.src !== O0.src) {
      const w = own();
      const t = w.tracks.find((x) => x.id === p.cleaned.trackId)!;
      t.clips = t.clips.filter((c) => c.id !== C0.id);
      const o = find(w, O0.id)!.clip;
      delete o.muted;
      o.notCleaned = TAKE_CHANGED;
      changed++;
      continue;
    }
    const O1 = O1a.clip, C1 = find(tl ?? after, C0.id)!.clip;
    const want = { at: O1.at, in: r6(C0.in + (O1.in - O0.in)), out: r6(C0.out + (O1.out - O0.out)), speed: O1.speed };
    if (C1.at === want.at && C1.in === want.in && C1.out === want.out && C1.speed === want.speed) continue;
    const c = find(own(), C0.id)!.clip;
    c.at = want.at; c.in = Math.max(0, want.in); c.out = want.out;
    if (want.speed === undefined) delete c.speed; else c.speed = want.speed;
    // a fade never longer than the clip now is
    const len = (c.out - c.in) / sp(c);
    if (c.fadeIn !== undefined) c.fadeIn = Math.min(c.fadeIn, r6(len));
    if (c.fadeOut !== undefined) c.fadeOut = Math.min(c.fadeOut, r6(len));
  }
  if (!tl) return { tl: after, said: [] };
  for (const t of tl.tracks) if (t.cleanedFrom) t.clips.sort((a, b) => startF(a, fps) - startF(b, fps));
  const said: string[] = [];
  if (gone) said.push(`its cleaned dialogue went with it${gone > 1 ? ` (${gone} clips)` : ''}`);
  if (changed) said.push(`the cleaned dialogue there taken off: take changed${changed > 1 ? ` (${changed} clips)` : ''}`);
  if (moved) said.push(`its cleaned dialogue moved with it${moved > 1 ? ` (${moved} clips)` : ''}`);
  return { tl, said };
}

/** Is `t` a track made beside `from` for sounds that overlap ("Dialogue 2" beside "Dialogue", model.ts sideTrack)? */
const sideOf = (t: TimelineTrack, from: TimelineTrack) => t.kind === 'audio' && !t.cleanedFrom && t.name.startsWith(`${from.name} `) && /^\d+$/.test(t.name.slice(from.name.length + 1));

/** A cleaned track of `t` with room for `c`'s stretch, made when missing ("Dialogue 2 demucsed", after `was`'s name),
 *  right under `t` and its other cleaned tracks. Works on `tl` in place. */
function cleanedHome(tl: Timeline, t: TimelineTrack, was: TimelineTrack, from: TimelineTrack, c: TimelineClip, fps: number): TimelineTrack {
  const s = startF(c, fps), e = s + lenF(c, fps);
  const free = (x: TimelineTrack) => !x.locked && !x.clips.some((k) => startF(k, fps) < e && startF(k, fps) + lenF(k, fps) > s);
  const mine = cleanedTracksOf(tl, t.id);
  const ok = mine.find(free);
  if (ok) return ok;
  const num = Math.max(0, ...tl.tracks.filter((x) => x.id.startsWith('A')).map((x) => Number(x.id.slice(1)) || 0)) + 1;
  const name = was.name.startsWith(from.name) ? `${t.name}${was.name.slice(from.name.length)}` : `${t.name} cleaned`;
  const home: TimelineTrack = { id: `A${num}`, kind: 'audio', name, cleanedFrom: t.id, clips: [] };
  const last = mine.length ? tl.tracks.indexOf(mine[mine.length - 1]) : tl.tracks.indexOf(t);
  tl.tracks.splice(last + 1, 0, home);
  return home;
}

/** The one-press swap on a pair (the clip menu's "Play the original here" / "Play the cleaned here"): the one asked for
 *  unmuted, the other muted. Undefined when the clip has no twin or that one plays already. */
export function playHere(tl0: Timeline, r: Ref, which: 'original' | 'cleaned'): { tl: Timeline; note: string } | undefined {
  const x = at(tl0, r);
  const t = twinOf(tl0, r);
  if (!x || !t) return undefined;
  const cleanedRef = x.track.cleanedFrom ? r : t, origRef = x.track.cleanedFrom ? t : r;
  const tl = clone(tl0);
  const C = at(tl, cleanedRef)!, O = at(tl, origRef)!;
  const on = which === 'original' ? O : C, off = which === 'original' ? C : O;
  if (!on.clip.muted && off.clip.muted) return undefined;
  delete on.clip.muted;
  off.clip.muted = true;
  const name = O.clip.label ?? O.clip.id;
  return { tl, note: which === 'original' ? `${name}: the original dialogue plays here, its cleaned version (${C.track.id}) muted` : `${name}: the cleaned dialogue (${C.track.id}) plays here, the original muted` };
}

/** Which of a pair plays now, for the menu and the Inspector: 'original', 'cleaned', 'both' or 'none'. */
export function pairPlaying(tl: Timeline, r: Ref): 'original' | 'cleaned' | 'both' | 'none' | undefined {
  const x = at(tl, r);
  const t = twinOf(tl, r);
  if (!x || !t) return undefined;
  const y = at(tl, t)!;
  const C = x.track.cleanedFrom ? x : y, O = x.track.cleanedFrom ? y : x;
  const c = !C.clip.muted && !C.track.muted, o = !O.clip.muted && !O.track.muted;
  return c && o ? 'both' : c ? 'cleaned' : o ? 'original' : 'none';
}

// ---- the options of a cleaned clip (a cleaning of another take, used, once snapped back to its own take's place).
// The Options panel lists every sound file in the folder
// of the clip's file (server/edit/options.ts), and a cleaned clip's folder is `audio/cleaned/`, which holds the cleanings
// of every take. A cleaned clip follows the take under it (keepCleaned puts its in and out back to the take's stretch
// after every edit), so another take's cleaning put in its place kept the shot's stretch of the take, read past the end of
// the shorter file and was refused by the server: the panel jumped back to the file in the film. Only the cleanings of
// the clip's own take that are long enough for its stretch can go there.

/** The words of a take ("S3 take 2"), for the sentences. */
const takeWords = (scene: string, take: string) => `${scene} ${take.replace(/^take[-_ ]*/i, 'take ')}`;
/** A name in its letter and number runs, lower case: "S3-take2-demucs" and "S3 · take 2" both start s,3,take,2. */
const runs = (s: string) => s.toLowerCase().match(/[a-z]+|\d+/g) ?? [];
const stemOf = (src = '') => (src.split('/').pop() ?? '').replace(/\.[^.]+$/, '');

/** The take a clip plays: its `takeRef` (the scene and the take); else read from its file's name ("S3-take2-480p.mp4"). */
function takeOf(c: TimelineClip | undefined): { key: string[]; words: string } | undefined {
  if (!c) return undefined;
  const m = /^([A-Za-z]*\d+)[-_ ]*(take)[-_ ]*(\d+)/i.exec(stemOf(c.src));
  const file = m ? { key: runs(`${m[1]} take ${m[3]}`), words: takeWords(m[1], `take ${m[3]}`) } : undefined;
  // (a piece of another scene's take laid by an older version can carry the scene it stands in as its takeRef, "S3 take 4"
  // for S2's take 4 file: its file's own scene wins over another scene's)
  if (c.takeRef?.scene && c.takeRef.take && !(file && m![1].toUpperCase() !== c.takeRef.scene.toUpperCase())) return { key: runs(`${c.takeRef.scene} ${c.takeRef.take}`), words: takeWords(c.takeRef.scene, c.takeRef.take) };
  return file;
}
const startsWith = (a: string[], b: string[]) => b.length > 0 && b.every((x, i) => a[i] === x);

export interface OptionLike { src: string; files: string[]; name: string; seconds?: number }

/** For a cleaned clip (a clip of a cleaned track with its original under it): which of the options of its folder can go
 *  in its place, and for each other one why not, in one sentence. Undefined for any other clip (all its options stand).
 *  A file is a cleaning of a take by the cut's own record first: a cleaned clip of this cut that plays it says which take
 *  it was made from (the take of the original under that clip). A file no cleaned clip plays goes by its name, which the
 *  recipe makes from its source ("S3-take2-demucs.wav" for S3 take 2). It then has to reach the end of the clip's
 *  stretch of the take (the same tolerance as the server's check, 1.5 frames). The file in the film always stands. */
export function cleanedOptionFit<O extends OptionLike>(tl: Timeline, r: Ref, options: O[]): { fit: O[]; why: Map<string, string> } | undefined {
  const x = at(tl, r);
  const tw = x?.track.cleanedFrom ? twinOf(tl, r) : undefined;
  if (!x || !tw) return undefined;
  const fps = tl.fps;
  const mine = takeOf(at(tl, tw)!.clip) ?? takeOf(x.clip);
  // the record: each file a cleaned clip of this cut plays, with the take of the original under that clip
  const made = new Map<string, { key: string[]; words: string }[]>();
  for (const p of cleanedPairs(tl)) {
    const c = at(tl, p.cleaned)!.clip, t = takeOf(at(tl, p.original)!.clip);
    if (c.src && t) made.set(c.src, [...(made.get(c.src) ?? []), t]);
  }
  const same = (a: string[], b: string[]) => a.length === b.length && a.every((v, i) => v === b[i]);
  const fit: O[] = [];
  const why = new Map<string, string>();
  const name = (o: O) => o.name.charAt(0).toUpperCase() + o.name.slice(1);
  for (const o of options) {
    if (o.src === x.clip.src || o.files.includes(x.clip.src ?? '')) { fit.push(o); continue; }
    if (!mine) { why.set(o.src, `${name(o)} cannot go in this clip's place: the take under it could not be told, so its cleanings could not be.`); continue; }
    const rec = o.files.flatMap((f) => made.get(f) ?? []);
    const ofMine = rec.length ? rec.some((t) => same(t.key, mine.key)) : startsWith(runs(stemOf(o.src)), mine.key);
    if (!ofMine) {
      const other = rec[0] ?? takeOf({ id: '', src: o.src, in: 0, out: 0, at: 0 });
      why.set(o.src, other && !same(other.key, mine.key)
        ? `${name(o)} is a cleaning of ${other.words}, not of ${mine.words}, so it cannot go in this clip's place.`
        : `${name(o)} is not a cleaning of ${mine.words}, so it cannot go in this clip's place.`);
      continue;
    }
    if (o.seconds !== undefined && o.seconds + 1.5 / fps < x.clip.out) {
      why.set(o.src, `${name(o)} is ${o.seconds.toFixed(2)} s long and this clip plays ${mine.words} up to ${x.clip.out.toFixed(2)} s, so it cannot go in its place.`);
      continue;
    }
    fit.push(o);
  }
  return { fit, why };
}

// ---- the checks (timeline.ts)

/** The shape of `cleanedFrom` and `notCleaned`, on every write: the field names another sound track, which is not
 *  itself cleaned. */
export function cleanedShapeProblems(tracks: TimelineTrack[]): string[] {
  const out: string[] = [];
  for (const t of tracks) {
    for (const c of t.clips ?? []) if (c && c.notCleaned !== undefined && (typeof c.notCleaned !== 'string' || t.kind !== 'audio')) out.push(`track ${t.id} clip ${c.id}: notCleaned is words, on a sound clip (the page writes it)`);
    if (t.cleanedFrom === undefined) continue;
    const w = `track ${t.id}`;
    if (typeof t.cleanedFrom !== 'string' || !t.cleanedFrom) { out.push(`${w}: cleanedFrom is the id of the sound track it was cleaned from ("A1")`); continue; }
    if (t.kind !== 'audio') { out.push(`${w}: cleanedFrom is for a sound track`); continue; }
    if (t.cleanedFrom === t.id) { out.push(`${w}: cleanedFrom names the track itself; name the track it was cleaned from ("A1")`); continue; }
    const o = tracks.find((x) => x.id === t.cleanedFrom);
    if (!o) out.push(`${w}: cleanedFrom names ${t.cleanedFrom}, and the cut has no track ${t.cleanedFrom}`);
    else if (o.kind !== 'audio') out.push(`${w}: cleanedFrom names ${o.id}, a ${o.kind} track; it names the sound track it was cleaned from`);
    else if (o.cleanedFrom) out.push(`${w}: cleanedFrom names ${o.id}, itself a cleaned track; name the track both come from (${o.cleanedFrom})`);
  }
  return out;
}

/** Is cleaned track `id` apart from the track it was cleaned from in `tracks` (another track between them, or above it)? */
function apartIn(tracks: TimelineTrack[], id: string): boolean {
  const i = tracks.findIndex((t) => t.id === id);
  const t = tracks[i];
  const oi = tracks.findIndex((x) => x.id === t?.cleanedFrom);
  if (!t?.cleanedFrom || oi < 0) return false;
  return oi > i || tracks.slice(oi + 1, i).some((x) => x.cleanedFrom !== t.cleanedFrom);
}

/** What a drop of Alma's must hold true of a cleaned track it adds or changes (only what is new against `base`, the cut
 *  before it, so damage from before never blocks her): the track sits right under its origin (or under another cleaned
 *  track of it); each of its clips lies exactly over one clip of the origin (same first frame, same length), that clip
 *  is muted (the original kept, silent, under the cleaned one that plays), and the cleaned clip plays another file. */
export function cleanedDropProblems(tl: Timeline, base?: Tracks): string[] {
  const out: string[] = [];
  const fps = tl.fps;
  const was = new Map<string, TimelineClip>();
  const baseTracks = new Set(base?.tracks.map((t) => t.id) ?? []);
  for (const t of base?.tracks ?? []) for (const c of t.clips) was.set(`${t.id}:${c.id}`, c);
  const same = (a: TimelineClip, b: TimelineClip | undefined) => !!b && a.src === b.src && a.in === b.in && a.out === b.out && a.at === b.at && a.speed === b.speed && !!a.muted === !!b.muted;
  for (const [i, t] of tl.tracks.entries()) {
    if (!t.cleanedFrom || t.kind !== 'audio') continue;
    const o = originOf(tl, t);
    if (!o) continue;   // said by cleanedShapeProblems
    // a track apart from its own already in the cut before is not hers to answer for
    if (!(baseTracks.has(t.id) && apartIn(base!.tracks, t.id))) {
      const oi = tl.tracks.indexOf(o);
      const between = tl.tracks.slice(oi + 1, i);
      if (oi > i || between.some((x) => x.cleanedFrom !== o.id)) out.push(`track ${t.id} ${t.name}: a cleaned track sits right under the track it was cleaned from (${o.id} ${o.name}); put it next after ${o.id} in tracks`);
    }
    for (const c of t.clips) {
      if (c.plan) { out.push(`track ${t.id} clip ${c.id}: a planned clip has no place on a cleaned track`); continue; }
      const under = o.clips.filter((k) => !k.plan && samePlace(k, c, fps));
      // a pair the drop leaves as it was (the cleaned clip and the clip under it) is not hers to answer for
      if (same(c, was.get(`${t.id}:${c.id}`)) && under.length && under.every((k) => same(k, was.get(`${o.id}:${k.id}`)))) continue;
      const cw = `track ${t.id} clip ${c.id}${c.label ? ` (${c.label})` : ''}`;
      const s = startF(c, fps), e = s + lenF(c, fps);
      if (!under.length) {
        const part = o.clips.find((k) => !k.plan && startF(k, fps) <= s && startF(k, fps) + lenF(k, fps) >= e);
        out.push(part
          ? `${cw}: covers only part of ${o.id} clip ${part.id}; split ${part.id} (and its picture) at the cleaned clip's edges, so it lies exactly over one clip of ${o.id}, and mute that piece`
          : `${cw}: nothing on ${o.id} ${o.name} under it to clean (a cleaned clip lies exactly over one clip of ${o.id}: the same at and the same length)`);
        continue;
      }
      const orig = under.find((k) => k.muted) ?? under[0];
      if (!orig.muted) out.push(`${cw}: ${o.id} clip ${orig.id} under it still plays; mute it ("muted": true) so the cleaned clip is what is heard and the original stays to compare`);
      if (orig.src === c.src) out.push(`${cw}: plays the same file as ${o.id} clip ${orig.id} under it; a cleaned clip points at the cleaned file`);
    }
  }
  return out;
}
