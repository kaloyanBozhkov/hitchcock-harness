// The placement check: after a take or shot is laid in the
// cut (the Edit page's step, the take tool's drop, a drop written by hand), what the lay did that a right lay never
// does, in plain sentences, each with what to do. Warnings only: nothing is refused or changed here.
//   - one moment played twice in a scene: two picture clips of one file showing the same frames, however far apart;
//   - two takes showing the same place of a scene (a remake and the shot it remakes, a take's shot left over after
//     another take's took the place), where both places are sure (shots.ts clipPlaceId);
//   - a scene that now plays two of its own takes cut into different counts side by side (shots of the old take left
//     behind);
//   - a shot added in place of nothing in a scene that has clips;
//   - the film's length changed by more than the picture put in and taken out explains;
//   - a new clip outside its scene (the scene no longer one run);
//   - a sound clip that runs across the place and did not move with the picture after it: how many frames it is out of
//     step from where (a music bed, a line carried over the join);
//   - a replaced clip's own sound left playing under the new picture.
// Only what the cut before did not already have is said. Pure.
import type { Timeline, TimelineClip } from '@/server/types';
import { smpte } from '@/components/lib/format';
import { endF, lenF, startF, totalF } from './model';
import { ownSounds } from './editMemory';
import { clipPlaceId, clipTake, covered, mainTracks, ownShotOf, pickupOf, placeIdOf, sceneOf, shotScene, shotsOf, takesOf, type BySrc, type PlaceId } from './shots';

export interface LayFinding { kind: 'twice' | 'same-place' | 'two-takes' | 'added' | 'length' | 'outside' | 'sound-step' | 'sound-left'; key: string; words: string; clip?: string; frames?: number }

const fileOf = (c: TimelineClip) => c.madeFrom ?? c.src ?? '';
// the scene a clip shows, as the Edit page reads it (shots.ts sceneOf: a piece the placing engine files under another
// scene, or a pick-up's shot over two scenes, is of the scene it stands in, whatever its label says); else its label's
const sceneOfClip = (c: TimelineClip, by?: BySrc): string | undefined => (by ? sceneOf(c, by) : undefined) ?? c.scene ?? c.takeRef?.scene ?? /^(S\d+(?:\.\d+)?[A-Za-z]?)\b/.exec(c.label ?? '')?.[1];
const nameOf = (c: TimelineClip) => c.label || (c.src ?? '').split('/').pop() || c.id;
const pics = (tl: Timeline) => (mainTracks(tl).v?.clips ?? []).filter((c) => !c.plan && c.src && !c.muted && c.out > c.in && !/\.(png|jpe?g|webp)$/i.test(c.src));
const sig = (c: TimelineClip, fps: number) => `${fileOf(c)}|${Math.round(c.in * fps)}|${Math.round(c.out * fps)}`;
const and = (xs: string[]) => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);
const fr = (n: number) => `${n} ${Math.abs(n) === 1 ? 'frame' : 'frames'}`;

/** Two picture clips of one scene showing the same frames of one file (at least 2), anywhere in the scene. */
function twice(tl: Timeline, by?: BySrc): LayFinding[] {
  const fps = tl.fps;
  const ps = pics(tl).sort((a, b) => a.at - b.at);
  const out: LayFinding[] = [];
  for (let i = 0; i < ps.length; i++) for (let j = i + 1; j < ps.length; j++) {
    const a = ps[i], b = ps[j];
    if (fileOf(a) !== fileOf(b) || sceneOfClip(a, by) !== sceneOfClip(b, by)) continue;
    if (startF(b, fps) < endF(a, fps) - 1) continue;          // one over the other is an overlay, not a repeat
    const ov = (Math.min(a.out, b.out) - Math.max(a.in, b.in)) * fps;
    if (ov < 2) continue;
    const lo = Math.max(a.in, b.in), hi = Math.min(a.out, b.out);
    out.push({
      kind: 'twice', key: `twice|${fileOf(a)}|${Math.round(lo * fps)}|${Math.round(hi * fps)}`, clip: b.id, frames: Math.round(ov),
      words: `${sceneOfClip(a, by) ?? 'The film'} plays the same moment twice: ${lo.toFixed(2)}–${hi.toFixed(2)} s of ${fileOf(a).split('/').pop()} at ${smpte(a.at, fps)} (${a.id}, “${nameOf(a)}”) and again at ${smpte(b.at, fps)} (${b.id}, “${nameOf(b)}”), ${fr(Math.round(ov))}. Take one of them out, or put the other where it belongs.`,
    });
  }
  return out;
}

/** Two clips of one scene from different files showing the same sure place. */
function samePlace(tl: Timeline, by: BySrc): LayFinding[] {
  const ps = pics(tl);
  const fps = tl.fps;
  const out: LayFinding[] = [];
  const peersOf = new Map<string, ReturnType<typeof takesOf>>();
  for (const c of ps) { const sc = sceneOfClip(c, by) ?? ''; if (!peersOf.has(sc)) peersOf.set(sc, takesOf(ps.filter((x) => sceneOfClip(x, by) === sc), by)); }
  const placed = ps.flatMap((c) => [{ c, p: clipPlaceId(c, by, peersOf.get(sceneOfClip(c, by) ?? '')), s: sceneOfClip(c, by) }, ...moreParts(c, by, peersOf)]).filter((x) => x.p?.sure && x.s);
  const seen = new Set<string>();
  for (let i = 0; i < placed.length; i++) for (let j = i + 1; j < placed.length; j++) {
    const a = placed[i], b = placed[j];
    if (a.s !== b.s || fileOf(a.c) === fileOf(b.c)) continue;
    const ta = a.p!.tag ?? String(a.p!.n), tb = b.p!.tag ?? String(b.p!.n);
    if (a.p!.n !== b.p!.n || (a.p!.tag && b.p!.tag && ta !== tb)) continue;
    const [x, y] = a.c.at <= b.c.at ? [a, b] : [b, a];
    const k0 = `${x.s}|${ta}|${x.c.id}|${y.c.id}`;
    if (seen.has(k0)) continue;
    seen.add(k0);
    const remake = pickupOf(fileOf(y.c), by.get(fileOf(y.c)), y.s) ?? pickupOf(fileOf(x.c), by.get(fileOf(x.c)), x.s);
    out.push({
      kind: 'same-place', key: `place|${x.s}|${ta}|${[fileOf(x.c), fileOf(y.c)].sort().join('|')}`, clip: y.c.id,
      words: `${x.s} plays its shot ${ta} (the plan's numbering) twice: “${nameOf(x.c)}” at ${smpte(x.c.at, fps)} (${x.c.id}) and “${nameOf(y.c)}” at ${smpte(y.c.at, fps)} (${y.c.id})${remake ? ', a remake and the shot it remakes' : ''}. One of them is left over: take it out, or put the other in its place.`,
    });
  }
  return out;
}

/** The other places a clip plays: a clip over several parts of a take the placing engine filed (a
 *  continuous piece over several planned shots, or one left whole over pieces) plays every part it covers at least half
 *  of (shots.ts covered, as inFilm rings them), each under its own scene and shot; its own (its middle's) is clipPlaceId's. */
function moreParts(c: TimelineClip, by: BySrc, peersOf: Map<string, ReturnType<typeof takesOf>>): { c: TimelineClip; p: PlaceId | undefined; s: string | undefined }[] {
  const t = clipTake(c, by);
  if (!t || c.plan || !t.ids) return [];
  const mid = ownShotOf(c, by);
  return covered(c, shotsOf(t)).filter((x) => x !== mid && x.i !== mid?.i).map((x) => { const s = shotScene(t, x); return { c, p: placeIdOf(t, x, peersOf.get(s) ?? []), s }; });
}

/** A scene that plays two of its own takes (not pick-ups) whose shot counts differ, numbered each on its own. */
function twoTakes(tl: Timeline, by: BySrc): LayFinding[] {
  const out: LayFinding[] = [];
  const byScene = new Map<string, Map<string, TimelineClip[]>>();
  for (const c of pics(tl)) {
    const s = sceneOfClip(c, by), f = fileOf(c);
    const t = by.get(f);
    if (!s || !t || t.scene !== s || t.group || t.variation || t.newBeat || pickupOf(f, t, s) || t.ids || t.under) continue;
    if (!byScene.has(s)) byScene.set(s, new Map());
    const m = byScene.get(s)!;
    m.set(f, [...(m.get(f) ?? []), c]);
  }
  for (const [s, m] of byScene) {
    if (m.size < 2) continue;
    const takes = [...m.keys()].map((f) => by.get(f)!);
    if (new Set(takes.map((t) => shotsOf(t).length)).size < 2) continue;
    const words = [...m].map(([f, cs]) => `${cs[0].takeRef?.take ?? by.get(f)!.name} (${shotsOf(by.get(f)!).length} shots; ${cs.length} ${cs.length === 1 ? 'clip' : 'clips'} in the film)`);
    out.push({ kind: 'two-takes', key: `two|${s}|${[...m.keys()].sort().join('|')}`, words: `${s} plays two of its takes cut into different counts, side by side: ${and(words)}. Their shots are numbered each in its own order, so the older take's clips may show moments the newer one shows. If one take replaces the other here, take the older one's clips out (or write an under.json that pairs them).` });
  }
  return out;
}

/** The scenes' runs: a scene's clips one after the other on the main picture track. */
function runsOf(tl: Timeline, by?: BySrc): Map<string, number> {
  const out = new Map<string, number>();
  let last: string | undefined;
  for (const c of [...pics(tl)].sort((a, b) => a.at - b.at)) {
    const s = sceneOfClip(c, by) ?? '';
    if (s !== last) out.set(s, (out.get(s) ?? 0) + 1);
    last = s;
  }
  return out;
}

/** What the lay did that a right lay never does, said as sentences (see the head). `by`: the takes as the page reads
 *  them (without it, the checks that need places are left out). */
export function layCheck(before: Timeline, after: Timeline, by?: BySrc): LayFinding[] {
  const fps = after.fps;
  const found: LayFinding[] = [];
  const fresh = (now: LayFinding[], was: LayFinding[]) => { const k = new Set(was.map((x) => x.key)); return now.filter((x) => !k.has(x.key)); };
  found.push(...fresh(twice(after, by), twice(before, by)));
  if (by) {
    const tw = new Set(found.map((x) => x.clip));
    found.push(...fresh(samePlace(after, by), samePlace(before, by)).filter((x) => !tw.has(x.clip)));
    found.push(...fresh(twoTakes(after, by), twoTakes(before, by)));
  }
  const b0 = pics(before), a0 = pics(after);
  const bSig = new Map(b0.map((c) => [sig(c, fps), c]));
  const aSig = new Set(a0.map((c) => sig(c, fps)));
  const added = a0.filter((c) => !bSig.has(sig(c, fps)) && !b0.some((x) => x.id === c.id && fileOf(x) === fileOf(c)));
  const removed = b0.filter((c) => !aSig.has(sig(c, fps)) && !a0.some((x) => x.id === c.id && fileOf(x) === fileOf(c)));
  // a shot added in place of nothing, in a scene that had clips
  for (const s of new Set(added.map((c) => sceneOfClip(c, by)).filter((x): x is string => !!x))) {
    if (!b0.some((c) => sceneOfClip(c, by) === s) || removed.some((c) => sceneOfClip(c, by) === s)) continue;
    const mine = added.filter((c) => sceneOfClip(c, by) === s && !by?.get(fileOf(c))?.newBeat);
    if (!mine.length) continue;
    const f = mine.reduce((n, c) => n + lenF(c, fps), 0);
    found.push({ kind: 'added', key: `added|${s}|${mine.map((c) => c.id).join(',')}`, clip: mine[0].id, frames: f, words: `${and(mine.map((c) => `“${nameOf(c)}” (${c.id})`))} went into ${s} at ${smpte(mine[0].at, fps)} in place of nothing: the film is ${fr(f)} longer. If it remakes a shot of ${s}, put it in place of that clip instead.` });
  }
  // the film's length against the picture put in and taken out
  const d = totalF(after) - totalF(before);
  const explained = added.reduce((n, c) => n + lenF(c, fps), 0) - removed.reduce((n, c) => n + lenF(c, fps), 0);
  const changedLen = a0.filter((c) => { const x = b0.find((k) => k.id === c.id); return x && x.src === c.src && lenF(x, fps) !== lenF(c, fps); }).reduce((n, c) => n + lenF(c, fps) - lenF(b0.find((k) => k.id === c.id)!, fps), 0);
  if (Math.abs(d - explained - changedLen) > 1) {
    found.push({ kind: 'length', key: 'length', frames: d, words: `The film got ${fr(Math.abs(d))} ${d >= 0 ? 'longer' : 'shorter'}, but the picture put in, taken out and trimmed explains ${explained + changedLen >= 0 ? '+' : ''}${explained + changedLen} f: something else moved or a gap opened. Look at the cut around the place.` });
  }
  // a new clip outside its scene
  const rb = runsOf(before, by), ra = runsOf(after, by);
  for (const c of added) {
    const s = sceneOfClip(c, by);
    if (!s || (ra.get(s) ?? 0) <= Math.max(1, rb.get(s) ?? 0)) continue;
    found.push({ kind: 'outside', key: `outside|${s}|${c.id}`, clip: c.id, words: `“${nameOf(c)}” (${c.id}) landed at ${smpte(c.at, fps)}, away from the rest of ${s}: the scene is no longer one run of the film. Put it in its scene.` });
  }
  // sound that runs across the place and did not move with the picture after it
  const shiftOf = new Map<string, number>();
  for (const c of a0) { const x = b0.find((k) => k.id === c.id && k.src === c.src); if (x) shiftOf.set(c.id, startF(c, fps) - startF(x, fps)); }
  const ownGone = new Set(ownSounds(before, removed).map((x) => x.clip.id));
  for (const t of after.tracks) {
    if (t.kind !== 'audio') continue;
    const tb = before.tracks.find((x) => x.id === t.id);
    for (const c of t.clips) {
      if (c.plan || c.muted) continue;
      const x = tb?.clips.find((k) => k.id === c.id);
      if (!x) continue;
      const mine = startF(c, fps) - startF(x, fps);
      if (ownGone.has(c.id)) {
        const p = removed.find((r) => ownSounds(before, [r]).some((s) => s.clip.id === c.id));
        found.push({ kind: 'sound-left', key: `left|${t.id}|${c.id}`, clip: c.id, words: `${t.id} ${t.name} ${c.id} (“${nameOf(c)}”), the sound of ${p ? `“${nameOf(p)}”` : 'a clip'} that is out of the film now, still plays at ${smpte(c.at, fps)} under the new picture. Take it out, or keep it on purpose and say so.` });
        continue;
      }
      // the picture clips it ran over before, kept in both cuts, and how far each moved
      const s0 = startF(x, fps), e0 = endF(x, fps);
      let worst: { d: number; pic: TimelineClip } | undefined;
      for (const p of b0) {
        const sh = shiftOf.get(p.id);
        if (sh === undefined || startF(p, fps) >= e0 || endF(p, fps) <= s0) continue;
        const off = sh - mine;
        if (off && (!worst || Math.abs(off) > Math.abs(worst.d))) worst = { d: off, pic: p };
      }
      if (!worst) continue;
      const from = Math.max(s0, startF(worst.pic, fps)) + Math.max(0, worst.d);
      found.push({
        kind: 'sound-step', key: `step|${t.id}|${c.id}`, clip: c.id, frames: Math.abs(worst.d),
        words: `${t.id} ${t.name} ${c.id} (“${nameOf(c)}”) runs across the place: the picture under it from ${smpte(from / fps, fps)} (“${nameOf(worst.pic)}”) moved ${worst.d > 0 ? '+' : '−'}${Math.abs(worst.d)} f and it ${mine ? `moved ${mine > 0 ? '+' : '−'}${Math.abs(mine)} f` : 'did not move'}, so from there it is ${fr(Math.abs(worst.d))} out of step with the picture. Move or trim it to fit, or tell the user.`,
      });
    }
  }
  return found;
}

/** The findings as sentences for Alma's answer and the take tool (at most 8, then how many more). */
export function layWords(f: LayFinding[]): string[] {
  const MAX = 8;
  const out = f.slice(0, MAX).map((x) => `Placement: ${x.words}`);
  if (f.length > MAX) out.push(`And ${f.length - MAX} more placement findings.`);
  return out;
}

/** The check said at the end of a page step's words (the history), when it finds anything: the step itself is not
 *  changed and nothing else is shown. `skip`: kinds the step's own words say already (a drop that plays a shot twice). */
export function layNoteTail(before: Timeline, after: Timeline, by?: BySrc, skip?: LayFinding['kind'][]): string {
  let f: LayFinding[];
  try { f = layCheck(before, after, by).filter((x) => !skip?.includes(x.kind)); } catch { return ''; }
  if (!f.length) return '';
  // the finding's first sentence: what is wrong, not what to do
  const first = f.slice(0, 2).map((x) => { const k = x.words.search(/\.\s/); return k > 0 ? x.words.slice(0, k) : x.words.replace(/\.$/, ''); });
  return ` · check: ${first.join('; ')}${f.length > 2 ? `; and ${f.length - 2} more` : ''}`;
}
