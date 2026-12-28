// Whether what was heard is the script, only spelt by ear: Whisper writes a name it does not know as it sounds ("Fredde" for
// Freddie). Then "I did say the script" is the first button (OwnLine.tsx); nothing is decided or pressed here. English only.
import { matches, plain } from './differ';

/** How words sound, roughly: their letters run together, without the vowels and the doubled ones. */
function sound(words: string[]): string {
  const s = words.map(plain).join('').replace(/[^a-z0-9]/g, '')
    .replace(/ph/g, 'f').replace(/gh/g, '').replace(/ck/g, 'k').replace(/sch/g, 'sk').replace(/sh/g, 'S').replace(/ch/g, 'C').replace(/th/g, 'T')
    .replace(/wr/g, 'r').replace(/kn/g, 'n').replace(/x/g, 'ks').replace(/qu/g, 'kw').replace(/c(?=[eiy])/g, 's').replace(/c/g, 'k').replace(/z/g, 's');
  return (s.slice(0, 1).replace(/[aeiouy]/, 'A') + s.slice(1).replace(/[aeiouyhw]/g, '')).replace(/(.)\1+/g, '$1');
}

/** Which of a line's words are names: a capital inside (LinkBase), or one in front that the sentence does not ask for, or that a
 *  character's name has. */
function namesIn(words: string[], cast: string[]): boolean[] {
  const known = new Set(cast.flatMap((n) => n.split(/\s+/)).map(plain));
  return words.map((w, i) => {
    if (/\p{Ll}\p{Lu}/u.test(w)) return true;
    if (!/^\P{L}*\p{Lu}\p{Ll}/u.test(w)) return false;
    const begins = i === 0 || /[.!?…:]["”’')\]]*$/.test(words[i - 1]) || /^["“‘'(]/.test(w);
    return !begins || known.has(plain(w.replace(/['’]s\P{L}*$/u, '')));
  });
}

/** Every stretch where the two differ is a name in the script, and sounds the same in both. */
export function speltByEar(script: string, heard: string, cast: string[]): boolean {
  const { A, B, pairs } = matches(script, heard);
  const names = namesIn(A, cast);
  const ends = [...pairs, [A.length, B.length] as const];
  const stretches = ends.map(([i, j], n) => {
    const [a, b] = n ? [ends[n - 1][0] + 1, ends[n - 1][1] + 1] : [0, 0];
    return { a: A.slice(a, i).map((w, k) => ({ w, name: names[a + k] })).filter((x) => plain(x.w)), b: B.slice(b, j).filter(plain) };
  }).filter(({ a, b }) => a.length || b.length);
  return stretches.length > 0 && stretches.every(({ a, b }) => a.length > 0 && a.every((x) => x.name) && sound(a.map((x) => x.w)) !== '' && sound(a.map((x) => x.w)) === sound(b));
}
