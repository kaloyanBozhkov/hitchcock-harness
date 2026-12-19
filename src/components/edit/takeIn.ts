// A take put in the film by a fixed rule, not by hand: Alma sends only the places where the video is cut, never cuts
// it herself. Alma names the scene, the take (or pick-up) and, when the harness's own cut
// points are wrong, where the take cuts; this makes the change to the cut exactly as the Edit page makes it when the
// take is put in from the Takes view: the page's own functions (shots.ts shotTimeline, withPicks → putShot; model.ts
// trimClip and deleteClips), so the two cannot drift. One clip per shot with its sound twin on A1, labelled
// "S5 · take 3 · shot 4" with `takeRef`, each in the place of the scene's shot of its number; everything after moves by
// the difference on every track, markers and subtitle lines too. scripts/take-tool.ts reads the film and writes the
// drop; scripts/take-tool-test.ts checks this. Pure.
//
// What it does, by the take:
//   - a scene's own take (or a test's, a variation's): every shot in its place, then the scene's clips it did not
//     replace go too (the shots the new take does not have), so the scene is the new take, shot for shot. `keep` names
//     places whose clips stay as they are (a pick-up cut in there); `leaveOut` names shots of the take not put in
//     (their places go with the rest);
//   - a pick-up: each shot where the page puts it (shots.ts placeOfShot: in place of the same pick-up's clips, else in
//     place of the scene's shot it redoes, a new beat beside its own other shots or at `at`); nothing else goes;
//   - `shots` (one or a few): only those shots, each in place of the cut's clips of its place (a swap), nothing else.
// It refuses, in words, rather than guess: a take not cut into shots yet, cut points past the take's end, a shot the
// take does not have, a scene with no clip in the cut (unless `newScene`), a scene still on boards, a lock, a processed
// copy not on the take's clock.
import type { Timeline, TimelineClip } from '@/server/types';
import { smpte } from '@/components/lib/format';
import { deleteClips, endF, findClip, lenF, startF, takeRefusal, toF, totalF, trimClip } from './model';
import { parseShotId } from './shotCols';
import {
  clipFrames, clipPlaceId, takesOf, madeFromOf, mainTracks, ownShotOf, pickupOf, placeIdOf, putTake, takeShotOf, sceneOf, shotClips, shotNo, shotsOf, shotTimeline, subTag, takeFile, withMadeFrom, withPicks,
  type BySrc, type Pick, type Shot, type TakeShots,
} from './shots';
import { layCheck, layWords } from './layCheck';
import { linesGone } from './linesGone';
import type { WordsOf } from '@/server/edit/cut-check';

export interface TakeInAsk {
  /** The scene the take goes in ("S5"); it must be the take's own scene. */
  scene: string;
  /** The take, as the page's `by` has it (pickupRows.ts pickupView numbers a pick-up's shots by their places). */
  take: TakeShots;
  /** The take's name as the page says it ("take 3", "FIX-call-S5 · take 2"). */
  name: string;
  /** Where the take cuts to a new shot, seconds from its start, instead of the harness's own cut points. */
  cuts?: number[];
  /** Only these shots of the take ("4", "7b"), each in its place: a swap. The rest of the scene stays. */
  shots?: string[];
  /** Shots of the take not put in; for a scene's take their places go with the scene's other old clips. */
  leaveOut?: string[];
  /** Places of the scene ("6") whose clips in the cut stay as they are; the take's shot of that number is not put in. */
  keep?: string[];
  /** Frames taken off a shot's head and tail once it is in, what follows closing up. */
  trims?: { shot: string; head: number; tail: number }[];
  /** A processed copy of the take (cropped, a colour pass) the picture plays instead, on the take's clock: its file,
   *  its length when known, a word for what was done ("cropped"), and whether the sound plays from it too. */
  copy?: { src: string; seconds?: number; what?: string; sound?: boolean };
  /** The playhead in frames: where a pick-up that is a new beat with nothing of its own in the cut goes. */
  at?: number;
  /** Put the take in although its scene has no clip in the cut: where the page would, after the scene before it. */
  newScene?: boolean;
  /** The clips (ids on the main picture track, one run) the one shot named goes in place of, exactly. */
  inPlaceOf?: string[];
  /** A scene's own take in the scene's place whole, in its own order, every clip of the scene going (shots.ts putTake),
   *  whatever its numbers; taken by itself when the take's numbers are not sure against the film's. */
  wholeTake?: boolean;
  /** The takes' word times (stt.json, cut-check-files.ts): with them the spoken lines the change takes out of the film
   *  that the take put in does not speak are said (linesGone.ts), in `lines` and at the end of the note. */
  wordsOf?: WordsOf;
}

/** A picture clip the change takes out or puts in. */
export interface TakeInPiece { id: string; src: string; label: string; in: number; out: number; at: number; frames: number }

export interface TakeInDone {
  /** The cut after the change (as the Edit page would save it), undefined when nothing changes. */
  tl?: Timeline;
  note: string;
  out: TakeInPiece[];
  in: TakeInPiece[];
  /** Frames the film got longer (+) or shorter (−). */
  delta: number;
  /** The take as used: its shots, the cut points given or its own. */
  take: TakeShots;
  shots: Shot[];
  /** Plain lines worth saying before the change is written (a shot already in the film, numbers that no longer fit). */
  said: string[];
  /** The cut's other clips that were one clip over several shots, cut at their shots as the page cuts them. */
  split: boolean;
  /** The placement check on the cut after the change (layCheck.ts), as sentences: each to fix or report. */
  check: string[];
  /** The spoken lines the change takes out of the film ("3 lines leave the film: “…”, …"), when the word times say
   *  so (ask.wordsOf); absent when none leave or the word times are missing. */
  lines?: string;
}

const r6 = (s: number) => Math.round(s * 1e6) / 1e6;
const idOf = (s: Shot): string => subTag(s) ?? String(s.n);
const and = (xs: string[]) => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);
const pieceOf = (c: TimelineClip, fps: number): TakeInPiece => ({ id: c.id, src: c.src ?? '', label: c.label ?? c.takeRef?.take ?? (c.src ?? '').split('/').pop() ?? c.id, in: c.in, out: c.out, at: startF(c, fps), frames: endF(c, fps) - startF(c, fps) });
const same = (a: TimelineClip, b: TimelineClip) => a.id === b.id && a.src === b.src && a.in === b.in && a.out === b.out;

/** The take with the cut points given (checked against its length), or its own. */
export function takeWithCuts(t: TakeShots, cuts: number[] | undefined, name: string): { take: TakeShots; said?: string } | { error: string } {
  if (t.state !== 'ready') return { error: `${name} is not ready (${t.state === 'waiting' ? 'the harness is still finding its cuts: try again in a minute' : t.state === 'making' ? 'it is still being made' : 'its file could not be read'}).` };
  if (!cuts) return t.cuts && t.seconds ? { take: t } : { error: `${name} is not cut into shots yet (the harness reads a take within seconds of it landing): try again in a minute.` };
  if (!t.seconds) return { error: `The length of ${name} is not known yet, so cut points cannot be checked against it: try again in a minute.` };
  const bad = cuts.find((c) => !Number.isFinite(c) || c <= 0);
  if (bad !== undefined) return { error: `A cut point is where a new shot starts, in seconds after the take's start: ${bad} is not one.` };
  const past = cuts.find((c) => c >= t.seconds! - 0.5 / 24);
  if (past !== undefined) return { error: `The cut point ${past} s is at or past the end of ${name}, which is ${r6(t.seconds).toFixed(3)} s long.` };
  const list = [...new Set(cuts.map(r6))].sort((x, y) => x - y);
  const { ids, tags, ...rest } = t;
  const fits = !!ids && ids.length === list.length + 1;
  return {
    take: { ...rest, cuts: list, ...(fits ? { ids } : {}), ...(fits && tags ? { tags } : {}) },
    ...(ids && !fits ? { said: `${name}'s shots were numbered ${ids.join(', ')} by its records; with ${list.length + 1} shots they are numbered 1 to ${list.length + 1}.` } : {}),
  };
}

/** The take's shots named by `ids` ("4", "7b"; a plain "7" names every shot of 7), or why not. */
function shotsNamed(shots: Shot[], ids: string[] | undefined, name: string, what: string): Shot[] | { error: string } {
  const out: Shot[] = [];
  for (const raw of ids ?? []) {
    const id = parseShotId(raw);
    const hit = id ? shots.filter((s) => idOf(s) === id.tag || (id.tag === String(id.n) && s.n === id.n)) : [];
    if (!hit.length) return { error: `${name} has no shot ${raw} (${what}): its shots are ${and(shots.map(idOf))}.` };
    for (const s of hit) if (!out.includes(s)) out.push(s);
  }
  return out;
}

/** The change to the cut `raw` (cut/working.json as it is) that puts the take in, or why it cannot. `by` and `names` are
 *  the page's (pickupRows.ts pickupView, shots.ts takeNames); `order`, the film's scenes in order. */
export function takeIn(raw: Timeline, by0: BySrc, names: Map<string, string>, order: string[] | undefined, ask: TakeInAsk): TakeInDone | { error: string } {
  const fps = raw.fps;
  const name = ask.name;
  if (ask.take.scene !== ask.scene) return { error: `${name} (${ask.take.src}) is a take of ${ask.take.scene}, not ${ask.scene}.` };
  const w = takeWithCuts(ask.take, ask.cuts, name);
  if ('error' in w) return w;
  const t = w.take;
  const said = w.said ? [w.said] : [];
  // the page's map, with the take as used and every processed copy of it in the cut known as it
  const by: BySrc = withMadeFrom(new Map(by0).set(t.src, t), raw);
  for (const [copy, take] of madeFromOf(raw)) if (take === t.src) by.set(copy, { ...t, src: copy });
  const nm = new Map(names).set(t.src, name);
  const shots = shotsOf(t, fps);
  if (!shots.length) return { error: `${name} has no shots the harness can read.` };

  // the cut as the page has it: every clip of a take cut at its shots
  const tl = shotTimeline(raw, by);
  const { v } = mainTracks(tl);
  if (!v) return { error: 'The cut has no picture track.' };
  const pickup = !!pickupOf(t.src, t, ask.scene);
  const scene = shotClips(tl, by, ask.scene);
  if (scene.some((c) => c.plan)) {
    return { error: `${ask.scene} is still its boards on the timeline: put its first take in with the plan call (recipes/edit.md, "A take in its boards' place": land.py does it, or POST cut/plan {"action":"take"}), then use this tool for any later take.` };
  }
  if (!scene.length && !ask.newScene) {
    return { error: `${ask.scene} has no clip in the cut (taken out, or never put in). Say --new-scene to put ${name} where the page would put the scene back, after the scene before it.` };
  }

  // which shots go in
  const only = shotsNamed(shots, ask.shots, name, 'to put in');
  if ('error' in only) return only;
  const left = shotsNamed(shots, ask.leaveOut, name, 'to leave out');
  if ('error' in left) return left;
  const keepNs = new Set<number>();
  for (const k of ask.keep ?? []) { const id = parseShotId(k); if (!id) return { error: `--keep names places of the scene ("6", "7b"): ${k} is not one.` }; keepNs.add(id.n); }
  if (ask.shots?.length && (ask.leaveOut?.length || ask.keep?.length)) return { error: 'Name the shots to put in, or the ones to leave out or keep, not both.' };
  const chosen = (ask.shots?.length ? only as Shot[] : shots).filter((s) => !(left as Shot[]).includes(s) && !keepNs.has(s.n));
  if (!chosen.length) return { error: `Nothing of ${name} is left to put in.` };
  const trimsAt = new Map<Shot, { head: number; tail: number }>();
  for (const x of ask.trims ?? []) {
    const hit = shotsNamed(shots, [x.shot], name, 'to trim');
    if ('error' in hit) return hit;
    if (hit.length !== 1) return { error: `Shot ${x.shot} of ${name} is more than one shot (${and(hit.map(idOf))}): name the one to trim.` };
    const s = hit[0];
    if (!chosen.includes(s)) return { error: `Shot ${idOf(s)} of ${name} is not being put in, so it cannot be trimmed.` };
    const len = toF(s.out - s.in, fps);
    if (!(Number.isInteger(x.head) && Number.isInteger(x.tail) && x.head >= 0 && x.tail >= 0)) return { error: `A trim is whole frames taken off the head and the tail (0 or more): shot ${x.shot} has ${x.head}, ${x.tail}.` };
    if (x.head + x.tail >= len) return { error: `Shot ${idOf(s)} of ${name} is ${len} frames long: ${x.head + x.tail} frames cannot be taken off it.` };
    trimsAt.set(s, x);
  }
  if (ask.copy) {
    if (ask.copy.src === t.src) return { error: 'The processed copy is the take itself.' };
    if (ask.copy.seconds !== undefined && Math.abs(ask.copy.seconds - t.seconds!) > 1.5 / fps) {
      return { error: `${ask.copy.src} is ${ask.copy.seconds.toFixed(3)} s long and ${name} ${t.seconds!.toFixed(3)} s: a processed copy must be on the take's own clock (the same length, frame for frame), or its shots would not line up.` };
    }
  }

  // a shot of the take the film shows already (from the file it would be put in from) stays as it is, the user's trims
  // kept, as a click on such a shot in the Takes view only plays it; unless a trim is asked for it
  const wantSrc = ask.copy?.src ?? t.src;
  // (by the take as read now: a clip laid before a recut shows the new piece its middle falls in, shots.ts takeShotOf)
  const shown = new Set(v.clips.filter((c) => !c.muted && !c.plan && c.src === wantSrc).map((c) => takeShotOf(c, by)?.i).filter((i): i is number => i !== undefined));
  const already = chosen.filter((s) => shown.has(s.i) && !trimsAt.has(s));
  if (already.length) said.push(`${ask.scene} ${already.length === 1 ? 'shot' : 'shots'} ${and(already.map(idOf))} of ${name}: in the film already, left as ${already.length === 1 ? 'it is' : 'they are'} (trims kept).`);
  let toPut = chosen.filter((s) => !already.includes(s));
  // in place of named clips: one shot, exactly there
  if (ask.inPlaceOf?.length) {
    const one = ask.shots?.length ? chosen : shots.length === 1 ? shots : [];
    if (one.length !== 1) return { error: `--in-place-of puts one shot in place of the clips named: name that shot with --shot (${name}'s shots are ${and(shots.map(idOf))}).` };
    const s = one[0];
    const playing = v.clips.find((c) => !c.muted && !c.plan && takeFile(c) === t.src && takeShotOf(c, by)?.i === s.i && !ask.inPlaceOf!.some((x) => x === c.id || x === c.id.split(/[~.]/)[0]));
    if (playing) return { error: `${name} shot ${idOf(s)} plays in the film already, at ${smpte(playing.at, fps)} (${playing.id}, “${playing.label ?? playing.id}”): putting it in place of ${and(ask.inPlaceOf)} too would play that moment twice. Take that clip out first, or name it with --in-place-of.` };
    toPut = [s];
    said.splice(0, said.length, ...said.filter((x) => !x.includes('in the film already')));
  }
  // a scene's own take whose numbers are not sure against the film's (cut into another count, numbered on its own): it
  // goes in whole, in the scene's place, never shot by shot by number
  const sceneClips0 = scene.filter((c) => !c.muted);
  const peers = [...takesOf(sceneClips0, by), t];
  const numbersUnsure = !pickup && !ask.shots?.length && !ask.inPlaceOf?.length && (shots.some((s) => !placeIdOf(t, s, peers).sure) || sceneClips0.some((c) => takeFile(c) !== t.src && !c.plan && !!by.get(c.src ?? '') && !clipPlaceId(c, by, peers)?.sure));
  if ((ask.wholeTake || numbersUnsure) && (ask.trims?.length || ask.copy || ask.keep?.length || ask.leaveOut?.length)) return { error: `${name} goes in whole here, in the scene's place (${ask.wholeTake ? '--whole-take' : 'its shots are not numbered as the film\'s take: cut into another count, or numbered on its own'}): --trim, --copy, --keep and --leave-out do not apply. Lay it first, then change it in a second step, or swap one shot with --shot and --in-place-of.` };
  if (ask.wholeTake && (pickup || ask.shots?.length || ask.leaveOut?.length || ask.keep?.length || ask.inPlaceOf?.length)) return { error: '--whole-take puts a scene\'s own take in whole, in the scene\'s place: it cannot be used with --shot, --leave-out, --keep or --in-place-of, nor for a pick-up.' };
  if (ask.wholeTake || numbersUnsure) {
    takeRefusal();
    const w = putTake(tl, ask.scene, t, name, by, undefined, order);
    const no = takeRefusal();
    if (no) return { error: no };
    if (!w) return { note: `${ask.scene}: ${name} is in the film as asked already; nothing to change.`, out: [], in: [], delta: 0, take: t, shots, said, split: tl !== raw, check: [] };
    if (numbersUnsure && !ask.wholeTake) said.push(`${name}'s shots are not numbered as the film's take of ${ask.scene} (cut into another count, or numbered on its own), so it goes in whole, in the scene's place, every clip of the scene taken out; name one shot with --shot and --in-place-of to swap only that.`);
    return finish(w.tl, w.placed.map((x) => ({ n: x.n, tag: x.tag, clipId: x.clipId })), [], w.note, []);
  }
  // the Takes view's "Use in the film" for each shot (shots.ts withPicks → putShot), one after the other
  takeRefusal();
  const picks: Pick[] = toPut.map((s) => ({ scene: ask.scene, n: s.n, src: t.src, ...(subTag(s) ? { tag: subTag(s) } : {}), ...(ask.at !== undefined ? { at: ask.at } : {}), ...(ask.inPlaceOf?.length ? { inPlaceOf: ask.inPlaceOf } : {}) }));
  const e = withPicks(tl, picks, by, nm, undefined, order);
  const why = takeRefusal();
  if (why) return { error: why };
  let cur = e?.tl ?? tl;
  const placed = e?.placed ?? [];
  const missed = picks.filter((p) => !placed.some((x) => x.n === p.n && x.tag === p.tag));
  if (missed.length) said.push(`${ask.scene} ${missed.length === 1 ? 'shot' : 'shots'} ${and(missed.map((p) => p.tag ?? String(p.n)))} of ${name}: the film has ${missed.length === 1 ? 'it' : 'them'} there already, left as ${missed.length === 1 ? 'it is' : 'they are'}.`);

  // a scene's own take: the scene's clips it did not replace go too (not a pick-up's new beat, not a place kept)
  const placedIds = new Set(placed.map((x) => x.clipId));
  let gone: TimelineClip[] = [];
  if (!pickup && !ask.shots?.length && !ask.inPlaceOf?.length) {
    // (a clip of the take's own shot already there, which putShot left as it was, stays)
    const ownChosen = (c: TimelineClip) => takeFile(c) === t.src && !c.muted && chosen.some((s) => (c.in + c.out) / 2 >= s.in && (c.in + c.out) / 2 < s.out);
    gone = shotClips(cur, by, ask.scene).filter((c) => !placedIds.has(c.id) && !ownChosen(c) && !by.get(takeFile(c) ?? '')?.newBeat && !keepNs.has(shotNo(c, by) ?? -1));
    if (gone.length) {
      const d = deleteClips(cur, gone.map((c) => ({ trackId: v.id, clipId: c.id })), true);
      const no = takeRefusal();
      if (no || !d) return { error: no ?? `The old clips of ${ask.scene} could not be taken out.` };
      cur = d.tl;
    }
    const kept = shotClips(cur, by, ask.scene).filter((c) => keepNs.has(shotNo(c, by) ?? -1));
    if (kept.length) said.push(`Kept as ${kept.length === 1 ? 'it is' : 'they are'}: ${and(kept.map((c) => c.label ?? c.id))}.`);
  }
  // a pick-up's whole take in place of another take of it cut into more shots: the old take's shots it had no shot for,
  // played beside the new ones, go too, so nothing of the take replaced is left (a take of two pieces replaced by one
  // of shots 6a and 6b)
  if (pickup && !ask.shots?.length && !ask.inPlaceOf?.length && placed.length) {
    const gen = pickupOf(t.src, t, ask.scene);
    const vNow = mainTracks(cur).v!;
    const mineNow = (c: TimelineClip) => placedIds.has(c.id) || (takeFile(c) === t.src);
    const fps0 = cur.fps;
    const run = vNow.clips.filter(mineNow).sort((x, y) => x.at - y.at);
    const lo = Math.min(...run.map((c) => startF(c, fps0))), hi = Math.max(...run.map((c) => endF(c, fps0)));
    const left: TimelineClip[] = [];
    let grew = true;
    let a0 = lo, b0 = hi;
    while (grew) {
      grew = false;
      for (const c of vNow.clips) {
        if (left.includes(c) || mineNow(c) || c.muted || sceneOf(c, by) !== ask.scene) continue;
        if (takeFile(c) === t.src || pickupOf(takeFile(c), by.get(takeFile(c) ?? ''), ask.scene) !== gen) continue;
        if (Math.abs(startF(c, fps0) - b0) <= 1 || Math.abs(endF(c, fps0) - a0) <= 1) { left.push(c); a0 = Math.min(a0, startF(c, fps0)); b0 = Math.max(b0, endF(c, fps0)); grew = true; }
      }
    }
    if (left.length) {
      const d = deleteClips(cur, left.map((c) => ({ trackId: vNow.id, clipId: c.id })), true);
      const no = takeRefusal();
      if (no || !d) return { error: no ?? `The old clips of ${gen} could not be taken out.` };
      cur = d.tl;
      gone = [...gone, ...left];
    }
  }

  // the trims, as the page trims a shot with gaps closing (its sound with it)
  const trimWords: string[] = [];
  for (const [s, x] of trimsAt) {
    const p = placed.find((k) => k.n === s.n && k.tag === subTag(s));
    if (!p) continue;
    for (const [edge, d] of [['head', x.head], ['tail', -x.tail]] as const) {
      if (!d) continue;
      const c = findClip(cur, { trackId: v.id, clipId: p.clipId })?.clip;
      if (!c) continue;
      const before = lenF(c, fps);
      const r = trimClip(cur, { trackId: v.id, clipId: p.clipId }, edge, d, true, clipFrames(c, by, t.seconds, fps));
      const no = takeRefusal();
      const after = r ? findClip(r.tl, { trackId: v.id, clipId: p.clipId })?.clip : undefined;
      if (!r || !after || lenF(after, fps) !== before - Math.abs(d)) return { error: no ?? `Shot ${idOf(s)} of ${name} could not be trimmed by ${Math.abs(d)} frames at its ${edge}.` };
      cur = r.tl;
    }
    trimWords.push(`shot ${idOf(s)} ${[x.head ? `head −${x.head} f` : '', x.tail ? `tail −${x.tail} f` : ''].filter(Boolean).join(', ')}`);
  }

  // a processed copy: the clips put in play it, and name the take it was made from (`madeFrom`)
  if (ask.copy && placed.length) {
    const a = mainTracks(cur).a;
    const what = ask.copy.what?.trim();
    for (const p of placed) {
      const c = v.id ? cur.tracks.find((k) => k.id === v.id)?.clips.find((k) => k.id === p.clipId) : undefined;
      if (!c) continue;
      const tw = a?.clips.find((k) => k.id === `${p.clipId}a`);
      c.src = ask.copy.src; c.madeFrom = t.src;
      if (what) c.label = `${c.label} (${what})`;
      if (tw && ask.copy.sound) { tw.src = ask.copy.src; tw.madeFrom = t.src; if (what) tw.label = `${tw.label} (${what})`; }
    }
  }

  return finish(cur, placed, gone, e?.note, trimWords);

  /** What changed, read from the two cuts (a clip only moved is neither), the note in the words of the page's own steps,
   *  and the placement check on the cut after. */
  function finish(cur: Timeline, placed: { n: number; tag?: string; clipId: string }[], gone: TimelineClip[], putNote: string | undefined, trimWords: string[]): TakeInDone {
    const was = v!.clips;
    const now = mainTracks(cur).v?.clips ?? [];
    const out = was.filter((c) => !now.some((x) => same(x, c))).map((c) => pieceOf(c, fps));
    const put = now.filter((c) => !was.some((x) => same(x, c))).map((c) => pieceOf(c, fps));
    const delta = totalF(cur) - totalF(tl);
    const split = tl !== raw;
    if (!out.length && !put.length) return { note: `${ask.scene}: ${name} is in the film as asked already; nothing to change.`, out, in: put, delta: 0, take: t, shots, said, split, check: [] };
    const firstAt = Math.min(...put.map((p) => p.at), ...out.map((p) => p.at));
    const oldTakes = [...new Set(out.map((p) => { const c = was.find((k) => k.id === p.id); return c ? nm.get(takeFile(c) ?? '') ?? c.takeRef?.take ?? p.label : p.label; }).filter((x) => x !== name))];
    const ids = placed.map((p) => p.tag ?? String(p.n));
    const whole = !!putNote && /: the whole of /.test(putNote);
    const head = whole ? putNote!.replace(/, \d+ f (longer|shorter)/, '')
      : !ids.length ? `${ask.scene}: ${name} as the film has it, its other clips taken out${oldTakes.length ? ` (${and(oldTakes)})` : ''}`
      : ask.shots?.length || ask.inPlaceOf?.length
      ? (placed.length === 1 && putNote ? putNote.replace(/, \d+ f (longer|shorter)/, '') : `${ask.scene} ${ids.length === 1 ? 'shot' : 'shots'} ${and(ids)}: ${name}`)
      : `${ask.scene}: ${name} put in, one clip per shot (${ids.length === 1 ? 'shot' : 'shots'} ${and(ids)})${oldTakes.length ? ` in place of ${and(oldTakes)}` : ''}${putNote && /earlier edit/.test(putNote) ? ', with your earlier edit put back' : ''}`;
    const parts = [
      head,
      ask.copy ? `played from its ${ask.copy.what?.trim() || 'processed'} copy (${ask.copy.src.replace(/^assets\/films\/[^/]+\//, '')})` : '',
      trimWords.length ? `trimmed: ${trimWords.join('; ')}` : '',
      gone.length && ids.length ? `${gone.length} old ${gone.length === 1 ? 'clip' : 'clips'} of the scene taken out` : '',
      delta ? `${Math.abs(delta)} f ${delta > 0 ? 'longer' : 'shorter'}` : '',
    ].filter(Boolean);
    const spoken = ask.wordsOf ? linesGone(tl, cur, ask.wordsOf) : undefined;
    const note = `${parts.join(', ')}, at ${smpte(firstAt / fps, fps)} (take tool)${split ? ' · clips cut at their shots' : ''}${spoken ? ` · ${spoken.words}` : ''}`;
    const check = layWords(layCheck(tl, cur, by));
    return { tl: cur, note, out, in: put, delta, take: t, shots, said, split, check, ...(spoken ? { lines: spoken.words } : {}) };
  }
}
