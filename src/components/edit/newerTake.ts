// A newer take of a scene waiting outside the film: a later take that landed and is not in the film, looked at
// already, would otherwise go unsaid on the page: the clip's "1 new take" mark
// (openAt.ts newTakes) is only for takes never looked at, and only for a take whose shot has the clip's shot number.
// Here: per picture clip of the cut, the newest later take of its scene that has no clip in the film. The Inspector
// says it in one row and the clip carries a quiet mark; either opens the take in place, not in the film (the Takes
// view's "shown in place" selection), where "Use in the film" puts it in. Pure: scripts/newer-take-test.ts.
//
// The rules:
//   - the clip: a picture clip of the main picture track, not muted, not planned, playing a scene's own take (a
//     processed copy counts as the take it was made from: takeFile). A clip of a pick-up (a FIX-… take), a test's take
//     or a new beat is a fix of its own, not the scene's take: never marked;
//   - the later take: a ready take of the same scene, itself a scene's own take: not a pick-up or a one-shot fix (they
//     redo some shots, not the scene: their own "1 new take" mark covers them), not a test's take, not a variation, not
//     a new beat. Later means a higher take number in the same series (the same generation folder and the same words
//     before "take N": S3/takes/take1 → take2); takes of another series of the scene (an "S3-long" generation) are
//     later when they landed later (`made`); no number and no landing time, never later;
//   - not in the film: no clip of the take on any picture track, muted ones too, nor of a copy of it or a variation
//     made from it. A take partly in the film (some of its shots used) is in the film: the user has begun with it, and
//     the old shots left beside it are their choice;
//   - not turned down: a take decided "rejected" on the New takes page (harness/takes-decided.json) never shows, nor
//     one decided "used" (put in once, then taken out again: also a choice). "Kept for later" still shows. Looked at or
//     not (takes-seen.json) does not matter: that is the gap this fills;
//   - its shot: only when the two takes share one shot plan (shotPlan.ts samePlan: the plan their records of what was
//     sent name, else their shots line up one to one, as many, the same numbers, each pair within 1 s or 40%): then the shot of the later take in the clip's shot's place, tried
//     alone. Otherwise (a long-take redo: a take 2 made as one long take whose shots do not
//     map onto take 1's) the whole take is tried in the scene's place;
//   - several later takes: the newest is named, `count` says how many wait.
import type { Timeline, TimelineClip } from '@/server/types';
import type { DecidedMap } from '@/components/takes/decisions';
import { mainTracks, ownShotOf, sceneOf, shotsOf, subTag, takeFile, type BySrc, type Pick, type TakeShots } from './shots';
import { linesUp, samePlan, sceneTake, underOnto } from './shotPlan';

export { linesUp, sceneTake };

export interface NewerTake {
  trackId: string;
  clipId: string;
  scene: string;
  /** The newest later take of the scene not in the film. */
  take: TakeShots;
  /** How many later takes of the scene wait (the newest counted). */
  count: number;
  /** The later take's shot in the clip's shot's place, when the two takes' shots line up; else the whole take goes. */
  shot?: Pick;
}

/** A take's series and number: "S3/takes/take2/…" → {series: "S3|", n: 2}; "blocks/S5/takes/S5-grey-take3-480p.mp4" →
 *  {series: "S5|S5-grey", n: 3}. Undefined when its folder or file names no take number. */
export function takeNumber(src: string): { series: string; n: number } | undefined {
  const parts = src.split('/');
  const k = parts.lastIndexOf('takes');
  if (k < 1) return undefined;
  const gen = parts[k - 1];
  const tail = parts.length - k > 2 ? parts[k + 1] : (parts[k + 1] ?? '').replace(/\.[a-z0-9]+$/i, '').replace(/-\d{3,4}p$/i, '');
  const m = /^(.*?)[-_ ]?take[-_ ]?(\d+)$/i.exec(tail);
  return m ? { series: `${gen}|${m[1].toLowerCase()}`, n: Number(m[2]) } : undefined;
}

/** `b` came after `a`: a higher number in the same series, else landed later; never when neither says. */
export function later(b: TakeShots, a: TakeShots): boolean {
  const na = takeNumber(a.src), nb = takeNumber(b.src);
  if (na && nb && na.series === nb.series) return nb.n > na.n;
  return a.made !== undefined && b.made !== undefined && b.made > a.made;
}

/** The takes the cut uses, on any picture track (muted clips too): each clip's take, the take a copy copies (`alias`,
 *  pickupRows.ts copiesOf) and the take a variation in the cut was made from. */
export function takesInCut(tl: Timeline, by: BySrc, alias?: Map<string, string>): Set<string> {
  const out = new Set<string>();
  for (const t of tl.tracks) {
    if (t.kind !== 'video') continue;
    for (const c of t.clips) {
      if (c.plan) continue;
      for (const s of [c.src, takeFile(c)]) {
        if (!s) continue;
        out.add(s);
        const a = alias?.get(s);
        if (a) out.add(a);
        const v = by.get(s)?.variation;
        if (v?.from) out.add(v.from);
        if (v?.copyOf) out.add(v.copyOf);
      }
    }
  }
  return out;
}

/** Per picture clip of the cut (by clip id): the newest later take of its scene not in the film (see the head). */
export function newerTakes(tl: Timeline, by: BySrc, takes: TakeShots[], o: { decided?: DecidedMap; alias?: Map<string, string> } = {}): Map<string, NewerTake> {
  const out = new Map<string, NewerTake>();
  const v = mainTracks(tl).v;
  if (!v) return out;
  const used = takesInCut(tl, by, o.alias);
  const turnedDown = (src: string) => { const d = o.decided?.[src]?.d; return d === 'rejected' || d === 'used'; };
  // the waiting takes of each scene, worked out once
  const waiting = new Map<string, TakeShots[]>();
  const waitingOf = (scene: string) => {
    let w = waiting.get(scene);
    if (!w) {
      w = takes.filter((t) => t.state === 'ready' && sceneTake(t, scene) && !used.has(t.src) && !turnedDown(t.src));
      waiting.set(scene, w);
    }
    return w;
  };
  for (const c of v.clips) {
    if (c.plan || c.muted || !c.src) continue;
    const file = takeFile(c)!;
    const cur = by.get(file) ?? by.get(c.src);
    const scene = sceneOf(c, by);
    if (!cur || !scene || !sceneTake(cur, scene)) continue;
    const found = waitingOf(scene).filter((t) => t.src !== cur.src && later(t, cur));
    if (!found.length) continue;
    // the newest: the last of the series, else the latest landed
    const newest = found.reduce((a, b) => (later(b, a) ? b : a));
    out.set(c.id, { trackId: v.id, clipId: c.id, scene, take: newest, count: found.length, ...shotFor(c, by, cur, newest, scene) });
  }
  return out;
}

function shotFor(c: TimelineClip, by: BySrc, cur: TakeShots, t: TakeShots, scene: string): { shot?: Pick } {
  if (!samePlan(cur, t)) return {};
  const own = ownShotOf(c, by);
  // paired by an under.json: the two takes need not have as many shots, so the shot of the clip's number
  // (withUnderPlan gave the take the numbers it pairs with); else the shot in the same place in its take, as before
  const byList = underOnto(t, cur) || underOnto(cur, t);
  const sh = own ? shotsOf(t).find((x) => (byList ? x.n === own.n && (subTag(x) ?? '') === (subTag(own) ?? '') : x.i === own.i)) : undefined;
  if (!sh) return {};
  const tag = subTag(sh);
  return { shot: { scene, n: sh.n, src: t.src, ...(tag ? { tag } : {}) } };
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
/** "9 Dec": the day a take landed; empty when nothing says. */
export const dayOf = (ms: number | undefined): string => { if (!ms) return ''; const d = new Date(ms); return `${d.getDate()} ${MONTHS[d.getMonth()]}`; };

/** The Inspector's row: "S3 · take 2 · 9 Dec, not in the film". `name`: the take's name as the page says it. */
export function newerWords(x: NewerTake, name: string): string {
  const day = dayOf(x.take.made);
  return `${x.scene} · ${name}${day ? ` · ${day}` : ''}, not in the film`;
}

/** What the press does, for its title. */
export function newerTryTitle(x: NewerTake, name: string, word?: (scene: string, id: string) => string): string {
  const more = x.count > 1 ? ` ${x.count === 2 ? 'One more later take waits' : `${x.count - 1} more later takes wait`} too, in the Takes view.` : '';
  const what = x.shot ? `Shows ${word ? word(x.scene, x.shot.tag ?? String(x.shot.n)) : `shot ${x.shot.tag ?? x.shot.n}`} of ${name} in this shot's place` : `Shows ${name} in the place of ${x.scene}, its shots in order`;
  return `${what}, not in the film yet: Use in the film keeps it, Back to the film drops it.${more}`;
}
