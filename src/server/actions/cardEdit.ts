// Alma's cards in review/cards.json changed by one command instead of a throwaway script (scripts/card.ts). The record stays Alma's: the harness never writes it (answer.ts notes a press in its own
// harness/answers.json and tells Alma, who sets "answer" on the card). These are her four edits, done on the record as
// read: add a card, set its words, answer it, close it. Pure: the file is read and written by scripts/card.ts.
//
// The check is the page's own: the whole record is parsed again with the feed's parser (films/read/feed.ts cardsOf, the
// one the pages read the file with), and an edit is refused when it makes a warning the record did not have before
// (an unknown type, an "at" that is no place, an asking card without an id, two cards with one id), or when the card
// names a file outside the film folder. Whether the files it names exist is the command's (it has the disk).
import { cardsOf, CARD_TYPES } from '../films/read/feed';
import { FEED_PLACES, type FeedCard } from '../types';

export type CardRecord = Record<string, unknown> & { sections?: unknown[] };
type Raw = Record<string, unknown>;

export class CardEditError extends Error {}

const short = (v: unknown): string => { const s = JSON.stringify(v); return s.length > 100 ? `${s.slice(0, 99)}…` : s; };
const rec = (v: unknown): Raw | undefined => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Raw) : undefined);

/** Every card of the record as the feed's parser walks it (sections in order, a group's cards in its place, a group
 *  itself not a card), so the n-th raw card is the n-th card cardsOf returns. */
export function rawCards(data: CardRecord): Raw[] {
  const out: Raw[] = [];
  const visit = (node: unknown): void => {
    const c = rec(node);
    if (!c) return;
    if (c.type === 'group') { if (Array.isArray(c.cards)) c.cards.forEach(visit); return; }
    out.push(c);
  };
  for (const s of Array.isArray(data.sections) ? data.sections : []) {
    const sec = rec(s);
    if (sec && Array.isArray(sec.cards)) sec.cards.forEach(visit);
  }
  return out;
}

/** The card named by its own id, else by the key the harness gives it (FeedCard.key, for a card with no id). */
export function findCard(data: CardRecord, id: string): { raw: Raw; card: FeedCard } | undefined {
  const raws = rawCards(data);
  const cards = cardsOf(data);
  let i = raws.findIndex((r) => r.id === id && r.type !== 'asset');
  if (i < 0) i = cards.findIndex((c) => c.key === id);
  return i >= 0 && raws[i] && cards[i] ? { raw: raws[i], card: cards[i] } : undefined;
}

const warningsOf = (data: CardRecord): string[] => { const w: string[] = []; cardsOf(data, (m) => w.push(m)); return w; };

/** The paths a card names that are not inside the film folder (absolute, a web address, or with ".."): the page drops
 *  them without a word, so they are refused here. */
export function outsidePaths(card: unknown): string[] {
  const bad: string[] = [];
  const look = (v: unknown, key?: string): void => {
    if (typeof v === 'string') {
      if ((key === 'file' || key === 'path' || key === 'files') && (v.startsWith('/') || /^[a-z]+:\/\//i.test(v) || v.split(/[\\/]/).includes('..'))) bad.push(v);
      return;
    }
    if (Array.isArray(v)) { v.forEach((x) => look(x, key === 'files' ? 'files' : undefined)); return; }
    const r = rec(v);
    if (r) for (const [k, x] of Object.entries(r)) look(x, k);
  };
  look(card);
  return bad;
}

/** The record after the edit, checked: refused (CardEditError) with the page's own words when it would not show as
 *  meant. `edit` changes `next` in place; the record given is never changed. */
function checked(data: CardRecord, edit: (next: CardRecord) => Raw): { next: CardRecord; raw: Raw; card: FeedCard } {
  const before = new Set(warningsOf(data));
  const next = structuredClone(data);
  const raw = edit(next);
  const added = warningsOf(next).filter((w) => !before.has(w));
  if (added.length) throw new CardEditError(`the harness would not show it as meant: ${added.join('; ')}`);
  const out = outsidePaths(raw);
  if (out.length) throw new CardEditError(`a card's files are paths inside the film folder: ${out.join(', ')} ${out.length === 1 ? 'is' : 'are'} not`);
  const i = rawCards(next).indexOf(raw);
  const card = cardsOf(next)[i];
  if (!card) throw new CardEditError('the card is not where the page reads cards (sections[].cards)');
  return { next, raw, card };
}

export interface AddInput { card: unknown; section: string; now: string }

/** A new card at the top of the section with that heading (a new section at the top of the record when none has it).
 *  `updated` is set to now when the card has none. */
export function addCard(data: CardRecord, input: AddInput): { next: CardRecord; card: FeedCard; newSection: boolean } {
  const c = rec(input.card);
  if (!c) throw new CardEditError('the card must be one JSON object ({"type": "card", "id": …, "title": …})');
  if (typeof c.title !== 'string' || !c.title.trim()) throw new CardEditError('the card needs a "title"');
  if (c.type !== undefined && !(CARD_TYPES as readonly unknown[]).includes(c.type)) throw new CardEditError(`"type" is one of ${CARD_TYPES.join(', ')} (a group's cards are added one by one)`);
  if (c.type === 'group') throw new CardEditError('a group is not added by this command; add its cards one by one, each to the section');
  if (c.at !== undefined && !(FEED_PLACES as unknown[]).includes(c.at)) throw new CardEditError(`"at" is one of ${FEED_PLACES.join(', ')}: "${String(c.at)}" is not`);
  if (c.ask !== undefined && !['pick', 'yes', 'go', 'why'].includes(String(c.ask))) throw new CardEditError(`"ask" is pick, yes, go or why: "${String(c.ask)}" is not`);
  if (c.ask !== undefined && (typeof c.id !== 'string' || !c.id.trim() || c.type === 'asset')) throw new CardEditError('a card that asks needs an "id" of its own, and is not an asset card');
  if (typeof c.id === 'string' && rawCards(data).some((r) => r.id === c.id && r.type !== 'asset' && c.type !== 'asset')) throw new CardEditError(`a card with the id "${c.id}" is already in the record: a new round is a new card with a new id`);
  if (c.answer !== undefined) throw new CardEditError('a new card has no "answer" yet');
  const heading = input.section.trim();
  if (!heading) throw new CardEditError('say the section the card goes in (its heading)');
  let newSection = false;
  const r = checked(data, (next) => {
    next.sections = Array.isArray(next.sections) ? next.sections : [];
    let sec = next.sections.map(rec).find((s) => s && s.heading === heading);
    if (!sec) { sec = { heading, cards: [] }; next.sections.unshift(sec); newSection = true; }
    if (!Array.isArray(sec.cards)) sec.cards = [];
    const card: Raw = { ...c, ...(c.updated === undefined ? { updated: input.now } : {}) };
    (sec.cards as unknown[]).unshift(card);
    return card;
  });
  return { next: r.next, card: r.card, newSection };
}

export interface TextInput { id: string; title?: string; sub?: string; text?: string[]; now: string }

/** The card's words changed (title, sub, text), `updated` set to now so the pages list it as new; a card that asks
 *  loses its own "progress" mark, so it waits for the user again (show.md). */
export function setText(data: CardRecord, input: TextInput): { next: CardRecord; card: FeedCard; changed: string[] } {
  if (input.title === undefined && input.sub === undefined && input.text === undefined) throw new CardEditError('say what to set: --title, --sub or --text');
  if (input.title !== undefined && !input.title.trim()) throw new CardEditError('a card\'s title cannot be empty');
  const hit = findCard(data, input.id);
  if (!hit) throw new CardEditError(`no card "${input.id}" in review/cards.json`);
  const changed: string[] = [];
  const r = checked(data, (next) => {
    const raw = findCard(next, input.id)!.raw;
    if (input.title !== undefined) { raw.title = input.title; changed.push('title set'); }
    if (input.sub !== undefined) { if (input.sub) raw.sub = input.sub; else delete raw.sub; changed.push(input.sub ? 'sub set' : 'sub removed'); }
    if (input.text !== undefined) {
      if (!input.text.length || (input.text.length === 1 && !input.text[0])) { delete raw.text; changed.push('text removed'); }
      else { raw.text = input.text.length === 1 ? input.text[0] : input.text; changed.push('text set'); }
    }
    if (raw.ask !== undefined && raw.progress !== undefined && raw.answer === undefined) { delete raw.progress; changed.push('its "progress" mark taken off'); }
    raw.updated = input.now;
    return raw;
  });
  return { next: r.next, card: r.card, changed };
}

export interface AnswerInput { id: string; option?: string; note?: string; now: string; /** the press the harness recorded (harness/answers.json), used when no option is given */ pressed?: { option?: string; note?: string } }

/** "answer" set on a card that asks, in the shape show.md gives: a pick `{"option", "at"}`, a yes or a go `true` (with a
 *  note: `{"note", "at"}`; the no button: `{"option": "no", "at"}`), a why `{"option"?, "note"?, "at"}`. With no option,
 *  the one the user pressed in the harness, when it recorded one. */
export function answerCard(data: CardRecord, input: AnswerInput): { next: CardRecord; card: FeedCard; answer: unknown } {
  const hit = findCard(data, input.id);
  if (!hit) throw new CardEditError(`no card "${input.id}" in review/cards.json`);
  const ask = hit.card.ask;
  if (!ask) throw new CardEditError(`the card "${input.id}" does not ask for anything (it has no "ask")`);
  if (hit.raw.answer !== undefined) throw new CardEditError(`the card "${input.id}" already has an answer in the record: ${short(hit.raw.answer)}`);
  const option = input.option ?? input.pressed?.option;
  const note = input.note ?? (input.option === undefined ? input.pressed?.note : undefined);
  let answer: unknown;
  if (ask.kind === 'pick') {
    const sounds = Array.isArray(hit.raw.sfx);
    if (!sounds && !option) throw new CardEditError(`a pick is answered with --option, one of ${ask.options.map((o) => o.id).join(', ') || '(the card lists none)'}`);
    if (!sounds && option && !ask.options.some((o) => o.id === option)) throw new CardEditError(`--option is one of ${ask.options.map((o) => o.id).join(', ') || '(the card lists none)'}: "${option}" is not`);
    answer = { ...(option ? { option } : {}), at: input.now, ...(note ? { note } : {}) };
  } else if (ask.kind === 'why') {
    if (option && option !== 'skip' && !ask.options.some((o) => o.id === option)) throw new CardEditError(`--option is skip or one of ${ask.options.map((o) => o.id).join(', ') || '(the card lists none)'}: "${option}" is not`);
    if (!option && !note) throw new CardEditError('a why is answered with the user\'s words (--note), a likely answer (--option) or --option skip');
    answer = { ...(option ? { option } : {}), ...(note && option !== 'skip' ? { note } : {}), at: input.now };
  } else {
    if (option && option !== 'yes' && option !== 'no') throw new CardEditError(`a ${ask.kind} is answered with no option (yes), or --option no for its no button: "${option}" is not`);
    if (option === 'no' && !ask.noLabel) throw new CardEditError(`the card "${input.id}" has no no button ("noLabel"); to close it unanswered, use close`);
    answer = option === 'no' ? { option: 'no', at: input.now, ...(note ? { note } : {}) } : note ? { note, at: input.now } : true;
  }
  const r = checked(data, (next) => { const raw = findCard(next, input.id)!.raw; raw.answer = answer; delete raw.progress; return raw; });
  return { next: r.next, card: r.card, answer };
}

export interface CloseInput { id: string; now: string; note?: string; replacedBy?: string; removed?: boolean }

/** A card that asks closed without an answer from the user (show.md): settled in the chat or overtaken (`note`),
 *  replaced by a newer round (`"replaced by <id>"`), or removed by the user from "Waiting for you". */
export function closeCard(data: CardRecord, input: CloseInput): { next: CardRecord; card: FeedCard; answer: unknown } {
  const ways = [input.note !== undefined && !input.removed, !!input.replacedBy, !!input.removed].filter(Boolean).length;
  if (ways !== 1) throw new CardEditError('close with exactly one of --note "<what was decided>", --replaced-by <new card id>, --removed');
  const hit = findCard(data, input.id);
  if (!hit) throw new CardEditError(`no card "${input.id}" in review/cards.json`);
  if (!hit.card.ask) throw new CardEditError(`the card "${input.id}" does not ask for anything: there is nothing to close`);
  if (hit.raw.answer !== undefined) throw new CardEditError(`the card "${input.id}" already has an answer in the record: ${short(hit.raw.answer)}`);
  if (input.replacedBy) {
    if (input.replacedBy === input.id) throw new CardEditError('a card is not replaced by itself');
    if (!findCard(data, input.replacedBy)) throw new CardEditError(`no card "${input.replacedBy}" in review/cards.json: add the new round first`);
  }
  if (input.note !== undefined && !input.removed && !input.note.trim()) throw new CardEditError('--note says what was decided, or why the card no longer asks');
  const answer = input.replacedBy ? `replaced by ${input.replacedBy}`
    : input.removed ? { option: 'removed', note: input.note?.trim() || 'removed by the user from Waiting for you', at: input.now }
      : { note: input.note!.trim(), at: input.now };
  const r = checked(data, (next) => { const raw = findCard(next, input.id)!.raw; raw.answer = answer; delete raw.progress; return raw; });
  return { next: r.next, card: r.card, answer };
}

/** The file's text for a record, in the file's own indent (two spaces when it cannot be told), ending in a newline. */
export function recordText(data: CardRecord, was?: string): string {
  const m = was ? /^\{\r?\n([ \t]+)"/.exec(was) : undefined;
  const indent = m ? (m[1].includes('\t') ? '\t' : m[1].length) : 2;
  return `${JSON.stringify(data, null, indent)}\n`;
}
