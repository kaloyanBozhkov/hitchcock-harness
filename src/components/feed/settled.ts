// A card that the user's own edit probably settled (something done in the timeline already fixed what it asks). The
// harness never answers or closes a card by
// itself (review/cards.json is Alma's, an answer is the user's): such a card keeps its buttons, shows one quiet line
// ("Probably settled: you put FIX-S6-shout take 2 in the film at 23:10."), is listed after what truly waits under
// "Probably settled by your edits", is not counted in what waits (lib/remove.ts asksLeft, the one rule), and Alma is told
// once with the user's next message (server/films/settledNotes.ts).
//
// Conservative on purpose: a wrong "probably settled" hides a real question, which is worse than a stale card. Only a
// card that still asks (no answer, not in progress), a pick or a yes, whose files name takes (its videos or its
// options' files under generations/<G>/takes/ or blocks/<G>/takes/), with a time (its "updated"), and a cut history
// that reaches back to that time:
//   - several takes offered: exactly one of them is in the film now, it was not when the card was asked, and the user
//     put it there (the step that did it is theirs, not Alma's);
//   - one take offered (a keep-or-retake verdict): the user put it in, or took it out, since.
// A card whose options are words only (no files) is never caught: nothing says which take each word means.
// Pure: the server reads the cut's steps (server/films/read/settled.ts) and passes them here.
import type { FeedCard } from '@/server/types';

/** One state of the cut in time: when, who made it, and the takes it uses (takeKeyOf of each video clip). */
export interface CutPoint { at: string; by?: string; takes: ReadonlySet<string> }
/** The edit that probably settled a card. */
export interface SettledBy {
  take: string;                 // the take's key ("FIX-S6-shout/take2")
  label: string;                // "FIX-S6-shout take 2"
  at: string;                   // ISO: when the user's edit put it in (or took it out)
  how: 'in' | 'out';
}

/** A take's key from a file of it, relative to anything ("assets/films/x/generations/FIX-S6-shout/takes/take2/
 *  FIX-S6-shout-take2-480p.mp4" → "FIX-S6-shout/take2"; a flat "blocks/S1/takes/S1-take3-480p.mp4" → "S1/S1-take3").
 *  Every size and pass of a take ("-1080p", "-1080p-up") is the same take. Undefined for a file that is no take. */
export function takeKeyOf(p: string | undefined): string | undefined {
  const m = /(?:^|\/)(?:generations|blocks)\/([^/]+)\/takes\/(.+)$/.exec(p ?? '');
  if (!m) return undefined;
  const [g, rest] = [m[1], m[2]];
  if (rest.includes('/')) return `${g}/${rest.split('/')[0]}`;
  const stem = rest.replace(/\.[a-z0-9]+$/i, '').replace(/-\d{3,4}p(?:-[\w-]+)?$/, '');
  return stem ? `${g}/${stem}` : undefined;
}

/** "FIX-S6-shout/take2" → "FIX-S6-shout take 2"; "S1/take4" → "S1 take 4"; "S1/S1-take3" → "S1 take 3". */
export function takeKeyWords(key: string): string {
  const [g, t] = key.split('/');
  const own = t.startsWith(`${g}-`) ? t.slice(g.length + 1) : t;
  return `${g} ${own.replace(/take(\d)/, 'take $1').replace(/-/g, ' ')}`;
}

/** The takes a card offers, by their files: its videos and its options' files. Empty for a card of words only. */
export function offeredTakes(c: Pick<FeedCard, 'media' | 'ask'>): string[] {
  const files = [...c.media.filter((m) => m.kind === 'video').map((m) => m.path), ...(c.ask?.options ?? []).map((o) => o.path)];
  return [...new Set(files.map(takeKeyOf).filter((k): k is string => !!k))];
}

/** The card the user's edit probably settled, or undefined. `points`: the cut's states, oldest first, the last one the
 *  film as it is now (the working cut). */
export function probablySettled(c: FeedCard, points: CutPoint[]): SettledBy | undefined {
  const a = c.ask;
  if (!a || a.answer || a.progress || (a.kind !== 'pick' && a.kind !== 'yes')) return undefined;
  const asked = c.date ? Date.parse(c.date) : NaN;
  if (Number.isNaN(asked) || points.length < 2) return undefined;
  const offered = offeredTakes(c);
  if (!offered.length) return undefined;
  const time = (p: CutPoint) => Date.parse(p.at);
  // the film when the card was asked: the last state made at or before it; none (the history starts later) is not known
  let b = -1;
  for (let i = 0; i < points.length; i++) if (time(points[i]) <= asked) b = i;
  if (b < 0 || b === points.length - 1) return undefined;
  const before = points[b], now = points[points.length - 1];
  let take: string, how: 'in' | 'out';
  if (offered.length === 1) {
    take = offered[0];
    const was = before.takes.has(take), is = now.takes.has(take);
    if (was === is) return undefined;
    how = is ? 'in' : 'out';
  } else {
    const inNow = offered.filter((t) => now.takes.has(t));
    if (inNow.length !== 1 || before.takes.has(inNow[0])) return undefined;
    take = inNow[0];
    how = 'in';
  }
  // the step that made it so, the last time it changed: the user's own (Alma knows what she did herself)
  const want = how === 'in';
  let step: CutPoint | undefined;
  for (let i = points.length - 1; i > b; i--) {
    if (points[i].takes.has(take) === want && points[i - 1].takes.has(take) !== want) { step = points[i]; break; }
  }
  if (!step || step.by !== 'user') return undefined;
  return { take, label: takeKeyWords(take), at: step.at, how };
}

/** The card's quiet line: "Probably settled: you put FIX-S6-shout take 2 in the film at 23:10." */
export function settledLine(s: SettledBy, clock: (iso: string) => string): string {
  return `Probably settled: you ${s.how === 'in' ? 'put' : 'took'} ${s.label} ${s.how === 'in' ? 'in' : 'out of'} the film at ${clock(s.at)}.`;
}

/** What Alma is told with the user's next message, once per card and edit. */
export function settledNote(c: Pick<FeedCard, 'id' | 'key'>, s: SettledBy, clock: (iso: string) => string): string {
  const card = c.id ?? c.key;
  return `The user ${s.how === 'in' ? 'put' : 'took'} ${s.label} ${s.how === 'in' ? 'in' : 'out of'} the film at ${clock(s.at)}; the card ${card} ${s.how === 'in' ? 'offers' : 'asks about'} it and still asks. If that settles it, close the card with a note; if not, leave it.`;
}

/** The thread's line: "ASK-S6-shout-pick · probably settled by your edit: FIX-S6-shout take 2 in the film". */
export const settledThreadLine = (c: Pick<FeedCard, 'id' | 'key'>, s: SettledBy): string =>
  `${c.id ?? c.key} · probably settled by your edit: ${s.label} ${s.how === 'in' ? 'in' : 'out of'} the film`;
/** The line as accounts.ts reads it back from a stored note. */
export const SETTLED_LINE = / · probably settled by your edit: .+ (?:in|out of) the film$/;

