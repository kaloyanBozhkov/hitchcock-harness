// A talk (src/lib/talk.ts): studio/assets/talks/<slug>/, no film's. talk.json is what it is about, written once, by the studio's
// talk.py or here for one that begins on the page. page.json is this module's alone: the parts, their recordings, which one counts.
// Every press carries the `rev` it saw; a recording that arrives (pieces.ts) raises none, so a pause in one tab spoils no press in
// another. files.ts opens and writes what is in the folder. A recording is never changed and never deleted: what is left out, or was recorded again, stays where it is.
import { randomInt } from 'node:crypto';
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { isLanguage, SOUND_KINDS, type Coming, type Language, type Seen, type TalkActs, type TalkCard, type TalkList, type TalkPart, type TalkRecording, type TalkView } from '@/lib/talk';
import { showPathFor } from '../actions/film';
import { Writer, type ShowPath } from '../actions/writes';
import { harnessConfig } from '../config';
import { asRecord, asString } from '../films/util';
import { inTurnOf, shared } from '../record/shared';
import { readText, TalkRefused, write } from './files';
import { mended } from './mends';
import { canWrite, readTranscript, wordsOf, type Words } from './words';

const MAX_TITLE = 120;
const SLUG = /^[a-z0-9][a-z0-9-]{0,80}$/;
/** Whisper's words `from` to `to`, which were `was`, said `at` that second, are `text`. */
export interface Mend { from: number; to: number; at: number; was: string; text: string }
/** `closed`: its end never came, so it was closed with what was here. `bytes`: all that came, also where the last block was not whole and
 *  stands beside it (`tail`). `spare`: it takes no other's place by itself; false once the owner chose it all
 *  the same. `over`: the one it took the place of; `wasOut`: in a part that was left out. */
export interface Recording { id: string; file: string; take: string; seconds: number; bytes: number; at: string; language: Language; cut?: true; closed?: true; tail?: string; spare?: boolean; over?: string; wasOut?: true; /** mends.ts */ mends?: Mend[]; /** What the phone did while it recorded (lib/talk.ts). */ seen?: Seen }
export interface Part { part: string; counts: string; out?: true; recordings: Recording[] }
export interface PageFile { version: 1; rev: number; language?: Language; /** When the owner said so. */ done?: string; parts: Part[] }
export interface Talk { slug: string; dir: string; title: string; prompts: string[]; language: Language; at: string; show: ShowPath }

const now = shared('__hhTalks', 1, { turns: new Map<string, Promise<unknown>>() });
const inTurn = inTurnOf(now.turns);
declare const held: unique symbol;
/** A talk whose turn we have. Whatever changes a file of a talk, or decides something by .incoming/, asks for one of these. */
export type Held = Talk & { readonly [held]: true };
/** THE turn: there is one for all of a talk's files, page.json and every recording on its way alike. So nobody sees the halves of what
 *  somebody else is doing (the sound of a recording that is taken up again, and not its .json yet), and there is no order of turns to
 *  get wrong. Never ask for it with one in hand: that waits for itself. A piece waits for a part that is being kept, which takes well
 *  under a second; the studio's talk.py writes other files (transcript, words), never these. */
export async function withTurn<T>(slug: string, run: (t: Held) => Promise<T>): Promise<T> {
  const t = await openTalk(slug);
  return inTurn(slug, () => run(t as Held));
}

const talksDir = (): string => path.join(harnessConfig().filmRepo, 'assets', 'talks');

export const NO_ROOM = 'Your Mac has no room for a recording. Free some space first.';
/** What a disk keeps free, whatever is recorded: 1 GB, and what one recording can take (pieces.ts). */
const KEEP_FREE = 1.2e9;
export async function hasRoom(): Promise<boolean> {
  for (const dir of [talksDir(), harnessConfig().driveRoot]) {
    const s = await fs.statfs(dir).catch(() => undefined);
    if (s) return s.bavail * s.bsize >= KEEP_FREE;
  }
  return true;
}

export async function openTalk(slug: string): Promise<Talk> {
  const none = new TalkRefused('There is no talk at this link. Ask for the link again.', 404);
  if (!SLUG.test(slug)) throw none;
  const dir = path.join(talksDir(), slug);
  // a link to another folder is no talk (files.ts has the same of what is in it)
  if (!(await fs.lstat(dir).catch(() => undefined))?.isDirectory()) throw none;
  const text = await readText(dir, 'talk.json');
  if (text === undefined) throw none;
  let t: Record<string, unknown> | undefined;
  try { t = asRecord(JSON.parse(text)); } catch { /* said below */ }
  const title = asString(t?.title);
  if (!t || !title) throw new TalkRefused('This talk can’t be read: its own file is broken. What you recorded is safe on your Mac.', 422);
  return { slug, dir, title, prompts: (Array.isArray(t.ask) ? t.ask : []).filter((x): x is string => typeof x === 'string'), language: isLanguage(t.language) ? t.language : 'en', at: asString(t.made) ?? '', show: showPathFor(harnessConfig().filmRepo, dir) };
}

export const PART = /^P(\d{2,3})$/;
export const numberOf = (part: string): number => Number(PART.exec(part)![1]);
const PAGE = 'page.json';
/** Named and kept as pieces.ts does it: what stands here becomes a file's name. The studio's talk.py sound_page() asks the same. */
const isNamed = (r: Recording): boolean => /^P\d{2,3}-\d+$/.test(r.id) && SOUND_KINDS.some((k) => r.file === `recordings/${r.id}.${k}`) && (r.tail === undefined || r.tail === `recordings/${r.id}.tail`);

export async function readPage(t: Talk): Promise<{ page: PageFile; text?: string }> {
  const text = await readText(t.dir, PAGE);
  if (text === undefined) return { page: { version: 1, rev: 0, parts: [] } };
  try {
    const p = JSON.parse(text) as PageFile;
    if (p.version === 1 && Number.isInteger(p.rev) && Array.isArray(p.parts) && p.parts.every((x) => PART.test(x.part) && x.recordings.some((r) => r.id === x.counts) && x.recordings.every(isNamed))) return { page: p, text };
  } catch { /* said below */ }
  throw new TalkRefused('What you recorded can’t be shown: the page’s own file is broken. Every recording is safe on your Mac.', 422);
}

export async function savePage(t: Held, text: string | undefined, page: PageFile, note: string): Promise<void> {
  // it was read in this very turn; this is for a hand from outside
  if ((await readText(t.dir, PAGE)) !== text) throw new TalkRefused('This talk changed meanwhile. Look again.', 409, { stale: true });
  await write(t.dir, PAGE, `${JSON.stringify(page, null, 1)}\n`, text === undefined);
  await wrote(t, PAGE, note);
}
/** One line in the app's log of what it wrote: names and lengths, never a title or a word. */
export const wrote = (t: Pick<Talk, 'dir' | 'show'>, rel: string, note: string): Promise<void> => new Writer('talk', t.show).wrote(t.show(path.join(t.dir, rel)), note);

export const counting = (p: Part): Recording => p.recordings.find((r) => r.id === p.counts)!;

const shown = (t: Talk, { id, take, seconds, at, cut }: Recording): TalkRecording =>
  ({ id, take, seconds, at, ...(cut ? { cut } : {}), sound: `/api/talks/${t.slug}/sound/${id}` });

function partOf(t: Talk, p: Part, n: number, words: Words): TalkPart {
  const c = counting(p);
  // what was closed early and then came whole is in the whole one
  const others = p.recordings.filter((r) => r.take !== c.take);
  return { ...shown(t, c), part: p.part, n, language: c.language, ...(p.out ? { out: true as const } : {}), ...words, ...(others.length ? { others: others.map((r) => shown(t, r)) } : {}) };
}

/** The page's parts, each with how far its words are. One that is left out waits for nothing. */
export async function partsOf(t: Talk, page: PageFile, made = readTranscript(t)): Promise<TalkPart[]> {
  const [transcript, can] = await Promise.all([made, canWrite()]);
  return Promise.all(page.parts.map(async (p, i) => { const w = await wordsOf(t, counting(p), transcript); return partOf(t, p, i + 1, w.state === 'waits' && (p.out || !can) ? { state: 'kept' } : w); }));
}

/** A talk as the page shows it. `onTheWay`: pieces.ts knows. */
export async function talkView(t: Talk, onTheWay: Omit<Coming, 'n'>[]): Promise<TalkView> {
  const [{ page }, room] = await Promise.all([readPage(t), hasRoom()]);
  const made = readTranscript(t);
  const parts = await partsOf(t, page, made);
  const behind = parts.length > 0 && ((await made)?.rev ?? -1) < page.rev && (await canWrite());
  // those that will be parts stand among the others by their ids, too
  const ids = [...new Set([...page.parts, ...onTheWay].map((x) => numberOf(x.part)))];
  const coming = onTheWay.map((c) => ({ ...c, n: ids.filter((id) => id < numberOf(c.part)).length + 1 }));
  const done = !!page.done;
  return {
    slug: t.slug, title: t.title, prompts: t.prompts, language: page.language ?? t.language, rev: page.rev, parts, coming, done,
    complete: isComplete(done, parts, coming.length), room, ...(behind ? { behind: true as const } : {}),
  };
}
export const isComplete = (done: boolean, parts: TalkPart[], coming: number): boolean => done && !coming && parts.some((p) => !p.out) && parts.every((p) => p.out || p.state === 'written' || p.state === 'nothing');

export async function talkSlugs(): Promise<string[]> {
  const names = await fs.readdir(talksDir(), { withFileTypes: true }).catch(() => []);
  return names.filter((d) => d.isDirectory() && SLUG.test(d.name)).map((d) => d.name);
}

/** The talks there are, the newest first. One that can't be read is left out: its own page says why. */
export async function listTalks(): Promise<TalkList> {
  const cards = await Promise.all((await talkSlugs()).map(async (slug): Promise<TalkCard[]> => {
    try {
      const t = await openTalk(slug);
      const { page } = await readPage(t);
      const parts = page.parts.filter((p) => !p.out);
      const complete = !!page.done && isComplete(true, await partsOf(t, page), 0);
      return [{ slug, title: t.title, at: t.at, seconds: Math.round(parts.reduce((s, p) => s + counting(p).seconds, 0) * 10) / 10, parts: parts.length, state: complete ? 'complete' : page.done ? 'done' : 'open' }];
    } catch (e) {
      if (e instanceof TalkRefused) return [];
      throw e;
    }
  }));
  return { talks: cards.flat().sort((a, b) => b.at.localeCompare(a.at)), room: await hasRoom() };
}

/** A folder's name says when and not what about: it stands in logs and addresses, and a title can be private. No letter in it can be
 *  taken for another. As the studio's talk.py name_of(). */
const LETTERS = 'abcdefghjkmnpqrstuvwxyz23456789';
const nameOf = (d: Date): string => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}-${Array.from({ length: 4 }, () => LETTERS[randomInt(LETTERS.length)]).join('')}`;

/** A new talk, for one that begins on the page. The studio's talk.py new makes the same. */
export async function newTalk(input: { title?: unknown; language?: unknown }): Promise<string> {
  const said = input.title === undefined ? '' : asString(input.title)?.replace(/\s+/g, ' ').trim();
  if (said === undefined || said.length > MAX_TITLE) throw new TalkRefused(`The title is too long (${MAX_TITLE} letters at most).`, 400);
  if (input.language !== undefined && !isLanguage(input.language)) throw new TalkRefused('That language is not one of the page’s.', 400);
  const made = new Date();
  const title = said || `Talk of ${made.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}`;
  await fs.mkdir(talksDir(), { recursive: true });
  for (let n = 1; n < 1000; n++) {
    const slug = nameOf(made);
    const dir = path.join(talksDir(), slug);
    // whoever makes the folder has the name
    try { await fs.mkdir(dir); } catch (e) { if ((e as NodeJS.ErrnoException).code === 'EEXIST') continue; throw e; }
    await write(dir, 'talk.json', `${JSON.stringify({ version: 1, title, ask: [], language: input.language ?? 'en', made: made.toISOString() }, null, 1)}\n`, true);
    await wrote({ dir, show: showPathFor(harnessConfig().filmRepo, dir) }, 'talk.json', 'a new talk');
    return slug;
  }
  throw new Error('no free name for the talk');
}

// ---- the presses

type Act = { [K in Exclude<keyof TalkActs, 'mend'>]: (page: PageFile, input: Record<string, unknown>) => { page: PageFile; note: string } };
const wrong = () => new TalkRefused('That does not fit this talk. Look again.', 400);
const partIn = (page: PageFile, id: unknown): Part => { const p = page.parts.find((x) => x.part === id); if (!p) throw new TalkRefused('There is no such part.', 404); return p; };
const withPart = (page: PageFile, p: Part): PageFile => ({ ...page, parts: page.parts.map((x) => (x.part === p.part ? p : x)) });

export const ACTS: Act = {
  out: (page, { part, out }) => {
    const p = partIn(page, part);
    if (typeof out !== 'boolean') throw wrong();
    return { page: withPart(page, { ...p, out: out ? true : undefined }), note: `${p.part}: ${out ? 'left out' : 'back in'}` };
  },
  language: (page, { part, language }) => {
    if (!isLanguage(language)) throw wrong();
    if (part === undefined) return { page: { ...page, language }, note: `the next part is in ${language}` };
    const p = partIn(page, part);
    return { page: withPart(page, { ...p, recordings: p.recordings.map((r) => (r.id === p.counts ? { ...r, language, mends: r.language === language ? r.mends : undefined } : r)) }), note: `${p.part}: in ${language}` };
  },
  use: (page, { part, id }) => {
    const p = partIn(page, part);
    const r = p.recordings.find((x) => x.id === id);
    if (!r) throw wrong();
    return { page: withPart(page, { ...p, counts: r.id, recordings: p.recordings.map((x) => (x === r ? { ...x, spare: false } : x)) }), note: `${p.part}: ${r.id} counts` };
  },
  // nothing of the page's changes: write.ts has it done
  again: (page, { part }) => ({ page, note: `${partIn(page, part).part}: to be written down again` }),
  done: (page) => ({ page: { ...page, done: new Date().toISOString() }, note: 'the owner is done' }),
};

/** One press, on the state the page saw. */
export async function press(t: Held, act: keyof TalkActs, input: Record<string, unknown>): Promise<void> {
  const { page, text } = await readPage(t);
  if (input.rev !== page.rev) throw new TalkRefused('This page changed in another tab. Look again.', 409, { stale: true });
  const next = act === 'mend' ? await mended(t, page, input) : ACTS[act](page, input);
  await savePage(t, text, { ...next.page, rev: page.rev + 1 }, next.note);
}
