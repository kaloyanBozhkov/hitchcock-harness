// npx tsx scripts/talk-mend-test.ts
// Putting a misheard word of a talk right, the page's part (#252, src/components/talk/mending.ts): where else the same name was misheard, in
// every part and however its words were cut, with each place's own signs and "'s"; what takes a press back, also over an earlier one; and
// whether the answer has it. What the app and the studio make of it is in talk-test.ts and test_talk.py.
import { bare, dressed, heardAt, isIn, samePlaces, snippet, spaced, takesBack, textAt, wordsIn, type Change } from '../src/components/talk/mending';
import type { TalkPart, TalkWord } from '../src/lib/talk';

let checks = 0;
function is(what: string, got: unknown, want: unknown): void {
  checks++;
  if (JSON.stringify(got) === JSON.stringify(want)) { console.log(`ok · ${what}`); return; }
  console.log(`FAIL · ${what} · ${JSON.stringify(got)} · wanted ${JSON.stringify(want)}`);
  throw new Error(`failed: ${what}`);
}
/** "Then|link bays=SpoonBox,|said": what stands there, and before the "=" what was heard when it was mended. A "/" begins a paragraph. */
function part(n: number, said: string, more: Partial<TalkPart> = {}): TalkPart {
  let at = 0;
  const text = said.split('/').map((p) => ({ at: 0, text: '', words: p.split('|').map((x): TalkWord => {
    const [a, b] = x.split('=');
    const size = b === undefined ? 1 : a.split(' ').length;
    const w = { n: at, to: at + size - 1, text: b ?? a, ...(b === undefined ? {} : { heard: a }) };
    at += size;
    return w;
  }) }));
  return { part: `P0${n}`, id: `P0${n}-1`, take: '', n, seconds: 1, at: '', sound: '', language: 'en', state: 'written', text, ...more };
}
const all = (changes: Change[]) => changes.map((c) => `${c.part} ${c.from}${c.to > c.from ? `-${c.to}` : ''}${c.text === undefined ? '' : ` ${c.text}`}`);
/** As the app does it. */
const put = (parts: TalkPart[], changes: Change[]): TalkPart[] => changes.reduce((ps, c) => ps.map((p) => (p.part !== c.part ? p : { ...p, text: p.text!.map((x) => ({ ...x, words: x.words!.flatMap((w): TalkWord[] => {
  if (w.to < c.from || w.n > c.to) return [w];
  if (c.text === undefined) return (w.heard ?? w.text).split(' ').map((t, i) => ({ n: w.n + i, to: w.n + i, text: t }));
  return w.n === c.from ? [{ n: c.from, to: c.to, text: c.text, heard: heardAt(p, c) }] : [];
}) })) })), parts);

is('the word without its signs', ['Fredde,', '“Fredde', '(link bays!)', 'don’t', '…'].map(bare), ['Fredde', 'Fredde', 'link bays', 'don’t', '']);
is('typed without signs: the old ones stay; with some: those count', [dressed('Fredde,', ' Freddie '), dressed('“Fredde', 'Freddie'), dressed('Fredde.', 'Freddie!'), dressed('fredde', 'lil  jimmy jim-jam')], ['Freddie,', '“Freddie', 'Freddie!', 'lil jimmy jim-jam']);
is('"ready-made" is written as one', [spaced(undefined, 'a'), spaced('ready', '-made'), spaced('ready', 'made'), spaced('said,', '-5')], [false, false, true, true]);

const talk = [part(1, 'Then|jimmey|said,|Jimmey!/Ask|Jimmey’s|friend|jim|mey.|Jimmeys'), part(2, 'So|Jimmey|went'), part(3, 'Jimmey', { out: true }), part(4, 'Jimmey', { language: 'bg' }), part(5, 'jimmey=Jimmy|jimmey', {}), part(6, 'Jimmey', { state: 'waits' })];
is('the same name everywhere it counts, with its own signs and its own "’s", however it was cut; not what is mended, left out or in another language',
  all(samePlaces(talk, { part: 'P01', from: 1, to: 1 }, 'jimmey', 'Jimmy')), ['P01 3 Jimmy!', 'P01 5 Jimmy’s', 'P01 7-8 Jimmy.', 'P02 1 Jimmy', 'P05 1 Jimmy']);
is('from the one with the "’s": the others lose nothing and get none', all(samePlaces(talk.slice(0, 2), { part: 'P01', from: 5, to: 5 }, 'Jimmey’s', 'Jimmy’s')), ['P01 3 Jimmy!', 'P01 7-8 Jimmy.', 'P02 1 Jimmy']);
/** From the word `n` of a part that says this. */
const from = (said: string, n: number, typed: string, more: TalkPart[] = []) => { const p = part(1, said); return all(samePlaces([p, ...more], { part: 'P01', from: n, to: n }, wordsIn(p)[n].text, typed)); };
is('"were" is not "We’re", nor "ill" "I’ll"', [from('they|were|We’re|we\'re|Were', 1, 'where'), from('is|ill|I’ll|ill.', 1, 'Bill')], [['P01 4 Where'], ['P01 3 Bill.']]);
is('a capital at a beginning: not the small ones in the middle', from('Their|we|are.|Their|dog|saw|their|dog', 0, 'There'), ['P01 3 There']);
is('a name: not the word that is written like it; cut otherwise it may be small', [from('So|Mark|came,|mark|my|words,|Mark’s|here', 1, 'Marc'), from('to|Linkbays|and|link|bays|or|link,|bays', 1, 'SpoonBox')], [['P01 6 Marc’s'], ['P01 3-4 SpoonBox']]);
is('two words are never made one over an end or a paragraph, nor when it is no name', [from('look|into|it|come|in.|To|me', 1, 'onto'), from('come|in|to|eat|into|this', 4, 'onto'), from('Into|this.|Come|in|to|eat', 0, 'Onto'), from('Ask|Jimmey|or|jim/mey|jim.|mey', 1, 'Jimmy')], [[], [], [], []]);
is('what is typed with a sign of its own keeps it', [from('the|sea|and|sea.', 1, 'C++'), [bare('C++,'), dressed('sea.', 'C++')]], [['P01 3 C++.'], ['C++', 'C++.']]);
is('said to be right, or put right already: left alone, also when it is written the same; and one that is as it should be', [from('jimmey|jimmey=jimmey|jimmey=jimmey!|jimmey', 0, 'Jimmy'), from('jimmey|and|Jimmey', 0, 'Jimmey')], [['P01 3 Jimmy'], []]);
is('two words that are one: also where they were heard as one', all(samePlaces([part(1, 'to|link|bays,|and|Linkbays|or|link|base')], { part: 'P01', from: 1, to: 2 }, 'link bays,', 'SpoonBox')), ['P01 4 SpoonBox']);
is('a small word: the capital where a sentence begins', all(samePlaces([part(1, 'or|not.|Or|so')], { part: 'P01', from: 0, to: 0 }, 'or', 'oar')), ['P01 2 Oar']);
is('nothing to look for: a sign, a word that is there once', [samePlaces([part(1, '%|%')], { part: 'P01', from: 0, to: 0 }, '%', 'percent'), samePlaces([part(1, 'a|b')], { part: 'P01', from: 0, to: 0 }, 'a', 'c')], [[], []]);
is('in letters of another alphabet', all(samePlaces([part(1, 'Мая|и|Мая.', { language: 'bg' })], { part: 'P01', from: 0, to: 0 }, 'Мая', 'Майя')), ['P01 2 Майя.']);
is('a name of two words is not found over a word that was left out between them', samePlaces([{ ...part(1, 'link|bays|x'), text: [{ at: 0, text: '', words: [{ n: 0, to: 0, text: 'link' }, { n: 1, to: 1, text: 'bays' }, { n: 5, to: 5, text: 'link' }, { n: 7, to: 7, text: 'bays' }] }] }], { part: 'P01', from: 0, to: 1 }, 'link bays', 'SpoonBox'), []);

const first: Change[] = [{ part: 'P01', id: 'P01-1', from: 1, to: 1, text: 'Jimmy' }];
const more = samePlaces(talk, { part: 'P01', from: 1, to: 1 }, 'jimmey', 'Jimmy');
const then = put(talk, first);
is('the answer has it, and not before', [isIn(talk, first), isIn(then, first), isIn(then, more), isIn(put(then, more), more)], [false, true, false, true]);
const back = takesBack(then, more);
is('all of them taken back with one press', [all(back).length, isIn(put(put(then, more), back), back), JSON.stringify(put(put(then, more), back)) === JSON.stringify(then)], [5, true, true]);
const wide: Change[] = [{ part: 'P01', id: 'P01-1', from: 0, to: 2, text: 'Jimmy said' }];
const undo = takesBack(then, wide);
is('a mend over an earlier one, taken back: the earlier one is there again', [all(undo), textAt(put(put(then, wide), undo)[0], { from: 0, to: 2 }), isIn(put(put(then, wide), undo), undo)], [['P01 0-2', 'P01 1 Jimmy'], 'Then Jimmy said,', true]);
is('another recording counts by now: not in', isIn(then.map((p) => ({ ...p, id: 'P01-2' })), first), false);
is('what stands in a place, and what was heard', [textAt(then[0], { from: 1, to: 2 }), heardAt(then[0], { from: 1, to: 2 })], ['Jimmy said,', 'jimmey said,']);
is('a place to be recognised by', [snippet(talk[0], { from: 5, to: 5 }), snippet(talk[1], { from: 1, to: 1 })], [{ before: '… Jimmey! Ask', it: 'Jimmey’s', after: 'friend jim …' }, { before: 'So', it: 'Jimmey', after: 'went' }]);
console.log(`\n${checks} checks passed`);
