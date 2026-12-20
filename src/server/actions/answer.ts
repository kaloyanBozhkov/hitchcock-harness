// The user's answer to a card that asks (a round of word readings, music takes, speeds, thumbnails; a yes to
// what is shown; the go for a quoted job). The card is Alma's, in the film's review/cards.json; the harness
// writes the taste.md row for a pick (as the flow's taste rule wants for every choice), notes the answer in its
// own harness/answers.json so the gate stops asking, and tells Alma, who applies it and marks the card.
// Faces, wardrobe, sheets, voices, locations and props keep their own path (pick.ts): those copy files.
import type { FeedCard } from '../types';
import { defuse, defuseFields } from '../../lib/defuse';
import { readFeed } from '../films/read/feed';
import { pokeFilm } from '../films/watcher';
import { Warnings } from '../films/util';
import { saveAnswer } from './answers';
import { filmTarget } from './film';
import { makePick, PickError, type PickInput, type PickResult } from './pick';
import { appendTasteRow, pickedWhere, type TasteRow } from './taste';
import { Writer, type WriteRecord } from './writes';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { approvalBlock, approvalChoiceId, type Approval } from '../../components/lib/approve';
import { choicesHead, removalBlock, type Removal } from '../../components/lib/remove';
import { saveRemoved } from './removed';
import { lockAskOf } from '../../components/feed/askMedia';
import { isMock } from '../../fixtures/mock';

export interface AnswerInput {
  card: string;                 // the card's key (its id)
  option?: string;              // for a pick: the option's id
  note?: string;                // the user's words, if they typed any
  from?: string;                // "the gate page"
}

export interface AnswerResult {
  ok: true;
  dryRun: boolean;
  film: string;
  card: string;
  kind: 'pick' | 'yes' | 'go' | 'why';
  option?: string;
  writes: WriteRecord[];
  tasteRow?: string;
  message: string;
  notified: boolean;
}

const today = (): string => new Date().toISOString().slice(0, 10);
const attr = (v: string): string => v.replace(/"/g, '&quot;');

export async function answerCard(raw: AnswerInput, film: string, opts: { dryRun?: boolean; notify?: boolean; repo?: string } = {}): Promise<AnswerResult> {
  const input = defuseFields(raw); // the user's note and the page name reach Alma: a typed <harness-action> is defused
  const ft = await filmTarget(film, opts.repo);
  if (!ft) throw new PickError(`no film "${film}"`, 404);
  const feed = await readFeed({ dir: ft.dir, warn: new Warnings() }, ft.slug);
  const card: FeedCard | undefined = feed.cards.find((c) => c.key === input.card);
  if (!card) throw new PickError(`no card "${input.card}" in review/cards.json`, 404);
  if (!card.ask) throw new PickError(`the card "${card.title}" does not ask for anything`, 409);
  if (card.ask.answer) throw new PickError(`the card "${card.title}" is already answered`, 409);
  const { kind } = card.ask;
  if (kind === 'debrief') throw new PickError('the debrief is answered on its own page (POST …/debrief)', 409);
  if (kind === 'pick' && card.sounds?.length) throw new PickError(`the card "${card.title}" is answered one sound at a time (POST …/pick, kind sfx)`, 409);
  if (kind === 'why') return answerWhy(card, input, ft, opts);
  const opt = kind === 'pick' ? card.ask.options.find((o) => o.id === input.option) : undefined;
  if (kind === 'pick' && !opt) throw new PickError(`option must be one of ${card.ask.options.map((o) => o.id).join(', ') || '(the card lists none)'}`, 400);
  // a yes or a go with a no button of its own ("Cancel the ask"): option "no" is that button (Release, stage 3)
  const saidNo = kind !== 'pick' && input.option === 'no' && !!card.ask.noLabel;

  const where = defuse(input.from ?? 'Hitchcock Harness');
  const w = new Writer(`answer ${kind} ${card.key}${opt ? ` ${opt.id}` : ''}`, ft.show, !!opts.dryRun);
  let tasteRow: string | undefined;
  if (kind === 'pick' && opt) {
    const predicted = card.ask.prediction;
    const row: TasteRow = {
      date: today(),
      film: ft.title,
      choice: card.title,
      candidates: `${card.ask.options.map((o) => o.id).join(', ')} (${card.ask.options.length})`,
      pick: opt.id,
      pickNote: opt.label !== opt.id ? opt.label : undefined,
      words: input.note ? `"${input.note}"` : `– (picked ${pickedWhere(where)})`,
      predicted,
      right: predicted !== undefined ? predicted === opt.id || predicted === opt.label : undefined,
    };
    tasteRow = (await appendTasteRow(ft.repo, row, w)).line;
  }
  const at = new Date().toISOString();
  if (!opts.dryRun) await saveAnswer(ft.slug, card.key, { option: saidNo ? 'no' : opt?.id, at, note: input.note, kind });
  await w.wrote('harness/answers.json', `${ft.slug} · ${card.key}`);

  const attrs = [['kind', 'answer'], ['ask', kind], ['card', card.id ?? card.key], ...(opt ? [['option', opt.id]] : saidNo ? [['option', 'no']] : []), ...(card.ask.prediction ? [['prediction', card.ask.prediction]] : [])]
    .map(([k, v]) => `${k}="${attr(v)}"`).join(' ');
  const said = input.note ? ` Their words: "${defuse(input.note)}".` : '';
  const what =
    saidNo ? `The user pressed “${card.ask.noLabel}” (no) on the card “${card.title}”`
    : kind !== 'pick' && card.ask.yesLabel ? `The user pressed “${card.ask.yesLabel}” on the card “${card.title}”`
    : kind === 'pick' ? `The user picked ${opt!.id}${opt!.label !== opt!.id ? ` (${opt!.label})` : ''} on the card “${card.title}”`
      : kind === 'yes' ? `The user said yes to the card “${card.title}”`
        : `The user gave the go for the card “${card.title}”${card.ask.cost ? ` (${card.ask.cost})` : ''}`;
  const message = [
    `<harness-action ${attrs}/> ${what}, on ${where}.${said} Apply it and continue the flow from there.`,
    '',
    kind === 'pick' ? 'The harness already wrote: the taste.md row.' : 'The harness wrote nothing in the film folder.',
    saidNo ? 'Yours: set "answer" on that card in review/cards.json to {"option": "no", "at": "<now>"}, and do nothing the card asked for.' : `Yours: set "answer" on that card in review/cards.json${kind === 'pick' ? ', the row\'s "What it says" cell and the score in taste.md' : ''}, and the work the answer starts${kind === 'go' ? ' (the spend gates still hold: this go covers the quote on the card and nothing else)' : ''}.`,
  ].join('\n');

  let notified = false;
  if (!opts.dryRun && opts.notify !== false) {
    const { sendToAlma } = await import('../claude/thread');
    await sendToAlma(ft.slug, message);
    notified = true;
  }
  if (!opts.dryRun) pokeFilm(ft.slug);
  return { ok: true, dryRun: !!opts.dryRun, film: ft.slug, card: card.key, kind, option: opt?.id, writes: w.records, tasteRow, message, notified };
}

/** "Lock vN" (the script) or "Settle vN" (the story) pressed on the Story page: Alma's open cards that ask for that lock
 *  or settle (askMedia.ts lockAskOf; the user locks and settles on the page only, never on a card) are noted answered
 *  with a yes in harness/answers.json, so they leave "Waiting for you" with the press. No message of their own: the
 *  page's one message to Alma names them (lockCardsLine). A sample film's are noted in memory. */
export async function answerLockCards(film: string, what: 'script' | 'story', opts: { dryRun?: boolean } = {}): Promise<FeedCard[]> {
  if (isMock()) {
    const { sampleLockCards } = await import('../../fixtures/story');
    return sampleLockCards(film, what, !!opts.dryRun);
  }
  const ft = await filmTarget(film);
  if (!ft) return [];
  const feed = await readFeed({ dir: ft.dir, warn: new Warnings() }, ft.slug);
  const cards = feed.cards.filter((c) => !!c.ask && !c.ask.answer && lockAskOf(c) === what);
  if (!opts.dryRun) {
    const at = new Date().toISOString();
    for (const c of cards) await saveAnswer(ft.slug, c.key, { at, kind: 'yes' });
  }
  return cards;
}

/** The line the lock's or the settle's message carries for the cards it answered (answerLockCards); '' when none. */
export function lockCardsLine(cards: FeedCard[], press: string): string {
  if (!cards.length) return '';
  const named = cards.map((c) => `“${c.title}”${c.id ? ` (${c.id})` : ''}`).join(', ');
  return `The same press answers your ${cards.length === 1 ? 'card' : 'cards'} ${named}: the harness noted ${cards.length === 1 ? 'it' : 'them'} answered. Set "answer" on ${cards.length === 1 ? 'it' : 'each'} in review/cards.json to {"option": "yes", "at": "<now>", "note": "${press} on the Story page"}. The lock and the settle are given on the Story page, never on a card: do not write a card that asks for them.`;
}

/** The answer to a why card (Flow v3.4 - 9 Edit step 8): a likely answer tapped, the user's own words, or a
 *  skip. Kept in harness/answers.json at once; Alma keeps it on the card in the user's words. No taste.md row: it is
 *  not a choice between candidates. */
async function answerWhy(card: FeedCard, input: AnswerInput, ft: NonNullable<Awaited<ReturnType<typeof filmTarget>>>, opts: { dryRun?: boolean; notify?: boolean }): Promise<AnswerResult> {
  const skip = input.option === 'skip';
  const tapped = skip ? undefined : card.ask!.options.find((o) => o.id === input.option);
  if (input.option && !skip && !tapped) throw new PickError(`option must be skip or one of ${card.ask!.options.map((o) => o.id).join(', ') || '(the card lists none)'}`, 400);
  const words = input.note?.trim();
  if (!skip && !tapped && !words) throw new PickError('a why answer needs the user\'s words, a likely answer, or skip', 400);
  const w = new Writer(`answer why ${card.key}`, ft.show, !!opts.dryRun);
  const at = new Date().toISOString();
  const option = skip ? 'skip' : tapped?.id;
  if (!opts.dryRun) await saveAnswer(ft.slug, card.key, { option, at, note: words, kind: 'why' });
  await w.wrote('harness/answers.json', `${ft.slug} · ${card.key}`);
  const attrs = [['kind', 'answer'], ['ask', 'why'], ['card', card.id ?? card.key], ...(option ? [['option', option]] : [])].map(([k, v]) => `${k}="${attr(v)}"`).join(' ');
  const said = skip ? 'skipped the question' : [tapped ? `tapped “${tapped.label}”` : '', words ? `wrote "${words}"` : ''].filter(Boolean).join(' and ');
  const message = [
    `<harness-action ${attrs}/> On the card “${card.title}”, the user ${said}, on ${input.from ?? 'Hitchcock Harness'}.`,
    '',
    'The harness wrote nothing in the film folder.',
    skip ? 'Yours: set "answer" on that card in review/cards.json to {"option": "skip", "at": "<now>"}, and ask nothing more about it.'
      : 'Yours: set "answer" on that card in review/cards.json with the user\'s words as they are ({"option": …, "note": "<their words>", "at": "<now>"}), and do with the reason what your stage note says.',
  ].join('\n');
  let notified = false;
  if (!opts.dryRun && opts.notify !== false) {
    const { sendToAlma } = await import('../claude/thread');
    await sendToAlma(ft.slug, message);
    notified = true;
  }
  if (!opts.dryRun) pokeFilm(ft.slug);
  return { ok: true, dryRun: !!opts.dryRun, film: ft.slug, card: card.key, kind: 'why', option, writes: w.records, message, notified };
}

export interface ChoicesResult { ok: true; dryRun: boolean; film: string; answers: AnswerResult[]; picks: PickResult[]; approvals: Approval[]; removals: Removal[]; message: string; notified: boolean }

/** Everything the user chose and set aside, sent with one button ("Done picking"): answers to cards that ask, and
 *  picks made on an asset's own page (a face, a voice, a master). Every one is checked first, so one that cannot be
 *  taken stops them all before anything is written; then each is written as it would be by itself, and Alma gets
 *  ONE message that lists them, not a turn per choice. */
export async function sendChoices(input: { answers: AnswerInput[]; picks: PickInput[]; approvals?: Approval[]; removals?: Removal[] }, film: string, opts: { dryRun?: boolean; notify?: boolean; repo?: string } = {}): Promise<ChoicesResult> {
  const answers = input.answers.map((i) => defuseFields(i));
  const picks = input.picks.map((i) => defuseFields(i));
  const approvals = (input.approvals ?? []).map((i) => defuseFields(i));
  const removals0 = (input.removals ?? []).map((i) => defuseFields(i));
  if (!answers.length && !picks.length && !approvals.length && !removals0.length) throw new PickError('no choices given');
  if (new Set(removals0.map((r) => r.key)).size !== removals0.length) throw new PickError('an entry is removed twice');
  if (new Set(approvals.map((a) => a.id)).size !== approvals.length) throw new PickError('a sheet is approved twice');
  if (new Set(answers.map((i) => i.card)).size !== answers.length) throw new PickError('a card is named twice');
  if (new Set(picks.map((i) => `${i.kind}:${i.target}`)).size !== picks.length) throw new PickError('one thing is picked twice');
  for (const i of answers) await answerCard(i, film, { dryRun: true, repo: opts.repo });
  for (const i of picks) await makePick(i, film, { dryRun: true, repo: opts.repo });
  // a sheet's yes: the sheet it names must be in the film folder
  if (approvals.length) {
    const ft0 = await filmTarget(film, opts.repo);
    if (!ft0) throw new PickError(`no film "${film}"`, 404);
    for (const a of approvals) {
      const ok = await fs.stat(path.join(ft0.dir, a.path)).then((st) => st.isFile(), () => false);
      if (!ok) throw new PickError(`no sheet ${a.path} for ${a.id}`, 404);
    }
  }
  // a removal is no answer: it never goes through answerCard or makePick, writes no taste.md row and nothing
  // in harness/answers.json. A card of Alma's is named by its own id and title from the record; one that no longer asks
  // (answered meanwhile) has nothing left to remove. An answer and a removal of the same card cannot both go.
  const ft1 = await filmTarget(film, opts.repo);
  if (!ft1) throw new PickError(`no film "${film}"`, 404);
  const feed0 = await readFeed({ dir: ft1.dir, warn: new Warnings() }, ft1.slug);
  const asking = (key: string) => feed0.cards.find((c) => c.key === key && !!c.ask && !c.ask.answer);
  for (const r of removals0) if (r.key.startsWith('card:') && answers.some((a) => `card:${a.card}` === r.key)) throw new PickError(`the card ${r.key.slice(5)} is both answered and removed`);
  const removals: (Removal & { card?: string })[] = removals0.flatMap((r) => {
    if (!r.key.startsWith('card:')) return [r];
    const c = asking(r.key.slice(5));
    return c ? [{ key: r.key, title: c.title, card: c.id ?? c.key }] : [];
  });
  if (!answers.length && !picks.length && !approvals.length && !removals.length) throw new PickError('nothing left to remove: those cards no longer ask', 409);
  const doneA: AnswerResult[] = [];
  const doneP: PickResult[] = [];
  for (const i of answers) doneA.push(await answerCard(i, film, { dryRun: opts.dryRun, notify: false, repo: opts.repo }));
  for (const i of picks) doneP.push(await makePick(i, film, { dryRun: opts.dryRun, notify: false, repo: opts.repo }));
  // kept in the harness's own record, so the entries stay off the list (lib/remove.ts); a removed card Alma has closed
  // since is dropped from it on the same write
  // a sheet's yes is kept in the harness's own record, with the file approved, so the sheet stays approved
  if (approvals.length && !opts.dryRun) {
    const at = new Date().toISOString();
    for (const a of approvals) await saveAnswer(ft1.slug, approvalChoiceId(a), { option: a.path, at, kind: 'yes' });
    pokeFilm(ft1.slug);
  }
  if (removals.length && !opts.dryRun) {
    await saveRemoved(ft1.slug, removals.map(({ card: _card, ...r }) => r), (k) => k.startsWith('card:') && !asking(k.slice(5)));
    pokeFilm(ft1.slug);
  }
  const ft = (await filmTarget(film, opts.repo))!;
  const feed = await readFeed({ dir: ft.dir, warn: new Warnings() }, ft.slug);
  const lines = doneA.map((r) => {
    const card = feed.cards.find((c) => c.key === r.card);
    const opt = card?.ask?.options.find((o) => o.id === r.option);
    const bits = [`card="${attr(card?.id ?? r.card)}"`, `ask="${r.kind}"`, ...(r.option ? [`option="${attr(r.option)}"`] : []), ...(card?.ask?.prediction ? [`prediction="${attr(card.ask.prediction)}"`] : [])];
    const words = r.kind === 'why' ? answers.find((i) => i.card === r.card)?.note : undefined;
    return `- ${bits.join(' ')} · “${card?.title ?? r.card}”${opt && opt.label && opt.label !== opt.id ? ` · ${opt.label}` : ''}${r.option === 'skip' ? ' · skipped' : ''}${words ? ` · their words: "${words}"` : ''}${r.kind === 'go' && card?.ask?.cost ? ` · the go covers: ${card.ask.cost}` : ''}`;
  });
  // a pick's own message already says what was picked, what the harness wrote and what is Alma's: it is kept whole
  const blocks = doneP.map((r) => r.message.split('\n').filter(Boolean).map((l, n) => (n ? `  ${l}` : `- ${l.replace(/ Continue the flow from there\.$/, '')}`)).join('\n'));
  const n = doneA.length + doneP.length + approvals.length + removals.length;
  const tasteRows = doneA.filter((r) => r.kind === 'pick').length;
  const message = [
    choicesHead(n, approvals.length > 0, removals.length > 0),
    ...(lines.length ? ['', 'Answers to cards that ask:', ...lines, tasteRows ? `The harness already wrote the taste.md row of ${tasteRows === 1 ? 'the pick' : `each of the ${tasteRows} picks`} among them. Yours: set "answer" on each of those cards in review/cards.json, each row's "What it says" cell and the score in taste.md, and the work the answers start. A go covers the quote on its card and nothing more.` : 'The harness wrote nothing in the film folder for these. Yours: set "answer" on each of those cards in review/cards.json and do the work the answers start. A go covers the quote on its card and nothing more.'] : []),
    ...(blocks.length ? ['', 'Picks made on an asset\'s own page:', ...blocks] : []),
    ...approvalBlock(approvals),
    ...removalBlock(removals),
  ].join('\n');
  let notified = false;
  if (!opts.dryRun && opts.notify !== false) {
    const { sendToAlma } = await import('../claude/thread');
    await sendToAlma(ft.slug, message);
    notified = true;
  }
  return { ok: true, dryRun: !!opts.dryRun, film: ft.slug, answers: doneA, picks: doneP, approvals, removals, message, notified };
}

export interface AnswersResult { ok: true; dryRun: boolean; film: string; answers: AnswerResult[]; message: string; notified: boolean }

/** Several cards answered with one button (the gate's "send all picks"). Every answer is checked first, so one that
 *  cannot be taken stops them all before anything is written; then each is written as a single answer is, and Alma
 *  gets ONE message that lists them, not a turn per card. */
export async function answerCards(raw: AnswerInput[], film: string, opts: { dryRun?: boolean; notify?: boolean; repo?: string } = {}): Promise<AnswersResult> {
  const inputs = raw.map((i) => defuseFields(i));
  if (!inputs.length) throw new PickError('no answers given');
  if (new Set(inputs.map((i) => i.card)).size !== inputs.length) throw new PickError('a card is named twice');
  for (const i of inputs) await answerCard(i, film, { dryRun: true, repo: opts.repo });
  const done: AnswerResult[] = [];
  for (const i of inputs) done.push(await answerCard(i, film, { dryRun: opts.dryRun, notify: false, repo: opts.repo }));
  const where = defuse(inputs[0].from ?? 'Hitchcock Harness');
  const ft = (await filmTarget(film, opts.repo))!;
  const feed = await readFeed({ dir: ft.dir, warn: new Warnings() }, ft.slug);
  const lines = done.map((r) => {
    const card = feed.cards.find((c) => c.key === r.card);
    const opt = card?.ask?.options.find((o) => o.id === r.option);
    const bits = [`card="${attr(card?.id ?? r.card)}"`, `ask="${r.kind}"`, ...(r.option ? [`option="${attr(r.option)}"`] : []), ...(card?.ask?.prediction ? [`prediction="${attr(card.ask.prediction)}"`] : [])];
    return `- ${bits.join(' ')} · “${card?.title ?? r.card}”${opt && opt.label && opt.label !== opt.id ? ` · ${opt.label}` : ''}`;
  });
  const picks = done.filter((r) => r.kind === 'pick').length;
  const message = [
    `<harness-action kind="answers" count="${done.length}"/> The user answered ${done.length} cards at once, ${pickedWhere(where)}. Each line is one answer, by the card's ID, exactly as a single answer would say it. Apply them all, then continue the flow once.`,
    '',
    ...lines,
    '',
    picks ? `The harness already wrote: the taste.md row of ${picks === 1 ? 'the pick' : `each of the ${picks} picks`}.` : 'The harness wrote nothing in the film folder.',
    `Yours: set "answer" on each of those cards in review/cards.json${picks ? ', each row\'s "What it says" cell and the score in taste.md' : ''}, and the work the answers start.`,
  ].join('\n');
  let notified = false;
  if (!opts.dryRun && opts.notify !== false) {
    const { sendToAlma } = await import('../claude/thread');
    await sendToAlma(ft.slug, message);
    notified = true;
  }
  return { ok: true, dryRun: !!opts.dryRun, film: ft.slug, answers: done, message, notified };
}

