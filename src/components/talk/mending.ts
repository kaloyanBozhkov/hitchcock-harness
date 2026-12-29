// Putting a misheard word right (#252): which places a tap means, where else the same name was misheard, and what takes it back again. No
// React, so that each is tested (scripts/talk-mend-test.ts).
import type { TalkActs, TalkPart, TalkWord } from '@/lib/talk';

export type Change = TalkActs['mend']['changes'][number];
/** One place in a part: Whisper's words `from` to `to`. */
export interface Place { from: number; to: number }

export const wordsIn = (p: TalkPart): TalkWord[] => (p.text ?? []).flatMap((x) => x.words ?? []);
const over = (w: TalkWord, { from, to }: Place): boolean => w.to >= from && w.n <= to;
/** What stands in a place, and what Whisper had there. */
export const textAt = (p: TalkPart, at: Place): string => wordsIn(p).filter((w) => over(w, at)).map((w) => w.text).join(' ');
export const heardAt = (p: TalkPart, at: Place): string => wordsIn(p).filter((w) => over(w, at)).map((w) => w.heard ?? w.text).join(' ');

/** A space stands before a word, but not before the "-made" of "ready-made" (as the studio's talk.py joined() writes it). */
export const spaced = (before: string | undefined, text: string): boolean => before !== undefined && !(/^-[\p{L}\p{N}]/u.test(text) && /[\p{L}\p{N}]$/u.test(before));

/** What stands round a word and is no part of it; the "++" of "C++" is. */
const SIGN = '\\s.,;:!?…"“”„«»\'‘’()\\[\\]{}¿¡*\\-–—';
const SIGNS = new RegExp(`^([${SIGN}]*)([^]*?)([${SIGN}]*)$`, 'u');
/** A text without the comma, the dot or the quote at its ends: what somebody mends is the word. */
export const bare = (text: string): string => SIGNS.exec(text)![2];
const one = (text: string): string => text.replace(/\s+/g, ' ').trim();
/** What was typed, with the signs that stood round the old text where the new one has none of its own. */
export function dressed(was: string, typed: string): string {
  const [, before, , after] = SIGNS.exec(was)!;
  const [, own, , end] = SIGNS.exec(one(typed))!;
  return `${own ? '' : before}${one(typed)}${end ? '' : after}`;
}

const OWNED = /['’]s$/iu;
const upper = (s: string): boolean => /^\p{Lu}/u.test(s);
/** What makes two words the same one: not their capitals, nor how they are cut ("link bays", "Link-bays"). An apostrophe does count:
 *  "we're" is not "were". */
const keyOf = (s: string): string => s.normalize('NFC').toLowerCase().replace(/’/g, "'").replace(/[\s\-–—]+/gu, '');
const ENDS = new RegExp(`[.!?…][${SIGN}]*$`, 'u');
const STOPS = new RegExp(`[.,;:!?…][${SIGN}]*$`, 'u');

/** The other places where Whisper heard the same, in every part that counts, each with what it is to be: with its own signs, its own "'s", and a
 *  capital where it had one. The owner looks through them, and still none should be there that is another word:
 *  - heard with a capital, only where it was heard with one: a Mark is not "mark my words", and "Their" at a beginning is not "their dog"
 *  - cut otherwise ("link bays" for "Linkbays"), or with a "'s": for a name only, and never over a comma, an end or a paragraph
 *  - whatever was put right already, or is as it should be, is left alone. */
export function samePlaces(parts: TalkPart[], here: Place & { part: string }, was: string, typed: string): Change[] {
  const mine = parts.find((p) => p.part === here.part);
  let [name, right] = [bare(was), bare(one(typed))];
  if (OWNED.test(name) && OWNED.test(right)) [name, right] = [name.replace(OWNED, ''), right.replace(OWNED, '')];
  const target = keyOf(name);
  if (!/[\p{L}\p{N}]/u.test(target) || !right) return [];
  const before = mine?.text?.flatMap((x) => (x.words ?? []).filter((w, i, all) => all[i + 1] && over(all[i + 1], here) && !over(w, here))).at(-1);
  const begins = !before || ENDS.test(before.text);
  const capital = /\p{Lu}/u.test(right);
  // a capital that only its place gives says nothing: "Into" at a beginning
  const isName = capital && !(begins && upper(name) && !/\p{Lu}/u.test(right.slice(1)));
  const cut = name.split(' ').length;
  return parts.filter((p) => !p.out && p.state === 'written' && p.language === mine?.language).flatMap((p) => (p.text ?? []).flatMap(({ words = [] }) => {
    const found: Change[] = [];
    for (let i = 0; i < words.length; i++) {
      for (let k = 1; k <= cut + 1 && i + k <= words.length; k++) {
        const run = words.slice(i, i + k);
        if (run.some((w, j) => w.heard !== undefined || (p.part === here.part && over(w, here)) || (j > 0 && (w.n !== run[j - 1].to + 1 || STOPS.test(run[j - 1].text))))) break;
        const text = run.map((w) => w.text).join(' ');
        const core = bare(text);
        const owned = capital && !OWNED.test(right) && OWNED.test(core) && keyOf(core.replace(OWNED, '')) === target;
        if ((keyOf(core) !== target && !owned) || (k === cut ? upper(name) && !upper(core) : !isName)) continue;
        const cased = upper(core) && !upper(right) ? right.replace(/^./u, (c) => c.toUpperCase()) : right;
        const to = dressed(text, owned ? `${cased}${OWNED.exec(core)![0]}` : cased);
        if (to !== text) found.push({ part: p.part, id: p.id, from: run[0].n, to: run[k - 1].to, text: to });
        i += k - 1;
        break;
      }
    }
    return found;
  }));
}

/** What puts these places back as they stand now: as they were heard, or as an earlier mend had them. */
export const takesBack = (parts: TalkPart[], changes: Change[]): Change[] => changes.flatMap(({ part, id, from, to }) => {
  const p = parts.find((x) => x.part === part);
  const had = p ? wordsIn(p).filter((w) => w.heard !== undefined && over(w, { from, to })) : [];
  return [{ part, id, from, to }, ...had.map((w) => ({ part, id, from: w.n, to: w.to, text: w.text }))];
});

/** Whether the talk has these changes: the answer to the press is here, and it was a yes. */
export const isIn = (parts: TalkPart[], changes: Change[]): boolean => changes.every((c, i) => {
  const p = parts.find((x) => x.part === c.part);
  // one that a later one in the same press lies over says nothing
  if (!p || p.id !== c.id || changes.some((d, j) => j > i && d.part === c.part && d.from <= c.to && d.to >= c.from)) return !!p && p.id === c.id;
  const there = wordsIn(p).filter((w) => over(w, c));
  return c.text === undefined ? there.every((w) => w.heard === undefined) : there.length === 1 && there[0].n === c.from && there[0].to === c.to && there[0].heard !== undefined && there[0].text === c.text;
});

/** A place with two words before and after it, to be recognised by. */
export function snippet(p: TalkPart, at: Place): { before: string; it: string; after: string } {
  const words = wordsIn(p);
  const [i, j] = [words.findIndex((w) => over(w, at)), words.findLastIndex((w) => over(w, at))];
  const text = (a: number, b: number) => words.slice(Math.max(0, a), Math.max(0, b)).map((w) => w.text).join(' ');
  return { before: `${i > 2 ? '… ' : ''}${text(i - 2, i)}`, it: text(i, j + 1), after: `${text(j + 1, j + 3)}${j + 3 < words.length ? ' …' : ''}` };
}
