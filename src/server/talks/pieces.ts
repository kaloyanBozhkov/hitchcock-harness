// A talk's recording on its way from the phone, in pieces while it still runs. Until it ends it is <talk>/.incoming/<take>.m4a, which
// no address serves, with <take>.json beside it: what part it is and when it began. The file's own length is how much is here, so
// nothing else can go wrong about it, also after the app was stopped in the middle of a write: the page goes on from there, a piece
// that comes twice changes nothing, and one that would leave a gap is refused with how much there is. Without its .json, or with one
// that does not read, it is still a recording: that is made again (mend).
// Ended, it is asked what it is (record/sound.ts) and becomes recordings/P02-1.m4a, byte for byte. One whose pieces stop coming is
// closed with what came. When more of it comes after all, a last piece from a phone that was locked, say, it goes on from what is
// here (reopen), and the longer one counts. Nothing that came is ever emptied, written over or thrown away: what is no sound recording
// is set aside in .incoming/.
import path from 'node:path';
import { isLanguage, PIECE_BYTES, type Coming, type Have, type Language, type TalkView } from '@/lib/talk';
import { asRecord } from '../films/util';
import { RecordRefused } from '../record/sheet';
import { soundOf } from '../record/sound';
import { append, folder, joined, named, namesIn, read, readText, realOf, remove, rename, same, statOf, TalkRefused, tidy, write } from './files';
import { counting, hasRoom, inTurn, NO_ROOM, openTalk, PART, press, readPage, savePage, talkSlugs, talkView, wrote, type PageFile, type Part, type Recording, type Talk } from './store';
import { lookAtWords } from './write';

export const LIMITS = { bytes: 200 * 1024 * 1024, seconds: 60 * 60 };
const MAX_PARTS = 50;
const MAX_COMING = 4;
/** With no piece for this long, a recording is closed with what came. */
const QUIET_MS = 10 * 60 * 1000;
/** And for this long, when it stands in the way of a new one: a page sends a piece every few seconds. */
const SILENT_MS = 60 * 1000;

const TAKE = /^[A-Za-z0-9-]{8,64}$/;
const SOUND = /^([A-Za-z0-9-]{8,64})\.(m4a|webm)$/;
type Ext = 'm4a' | 'webm';
interface Begun { take: string; part: string; ext: Ext; language: Language; at: string }

const INCOMING = '.incoming';
const RECORDINGS = 'recordings';
const incoming = (name: string): string => path.join(INCOMING, name);
const soundIn = (b: Pick<Begun, 'take' | 'ext'>): string => incoming(`${b.take}.${b.ext}`);
const sizeOf = async (t: Talk, rel: string): Promise<number> => (await statOf(t.dir, rel))?.size ?? 0;
const takeOf = (x: unknown): string => { if (typeof x !== 'string' || !TAKE.test(x)) throw new TalkRefused('That is not a recording of this page.', 400); return x; };
/** One change of a recording at a time. Whoever has the talk's turn may ask for it, and never the other way round. */
const takeTurn = <T>(t: Talk, take: string, run: () => Promise<T>): Promise<T> => inTurn(`${t.slug}/${take}`, run);

/** `name`: the take, or what one that was set aside is called. */
async function begunOf(t: Talk, take: string, name = take): Promise<Begun | undefined> {
  let b: Record<string, unknown> | undefined;
  try { b = asRecord(JSON.parse((await readText(t.dir, incoming(`${name}.json`))) ?? '')); } catch (e) { if (e instanceof SyntaxError) return undefined; throw e; }
  if (b?.take !== take || !PART.test(String(b.part)) || (b.ext !== 'm4a' && b.ext !== 'webm') || !isLanguage(b.language) || typeof b.at !== 'string') return undefined;
  return b as unknown as Begun;
}
const writeBegun = (t: Talk, b: Begun): Promise<void> => write(t.dir, incoming(`${b.take}.json`), `${JSON.stringify(b)}\n`);

/** Every recording on its way, the first begun first. */
async function begunIn(t: Talk): Promise<Begun[]> {
  const takes = (await namesIn(t.dir, INCOMING)).flatMap((f) => { const m = /^(.+)\.json$/.exec(f); return m && TAKE.test(m[1]) ? [m[1]] : []; });
  return (await Promise.all(takes.map((x) => begunOf(t, x)))).filter((b) => b !== undefined).sort((a, b) => a.at.localeCompare(b.at));
}

export async function comingIn(t: Talk): Promise<Coming[]> {
  return Promise.all((await begunIn(t)).map(async (b) => ({ take: b.take, part: b.part, at: b.at, bytes: await sizeOf(t, soundIn(b)) })));
}

/** The recordings a take became: one, or more when it went on after its end. The last one has the most of it. */
const madeOf = (page: PageFile, take: string): { part: Part; made: Recording } | undefined => {
  const part = page.parts.find((p) => p.recordings.some((r) => r.take === take));
  return part && { part, made: part.recordings.findLast((r) => r.take === take)! };
};
const nextPart = (page: PageFile, others: Begun[]): string => `P${String(Math.max(0, ...[...page.parts, ...others].map((x) => Number(PART.exec(x.part)![1]))) + 1).padStart(2, '0')}`;

/** Sound with no .json that reads beside it: a power cut, or a hand from outside. Everything but the sound can be told again. `known`: what
 *  the page says about one of them. In the talk's turn. */
async function mend(t: Talk, known?: { take: string; part?: string; language: Language }): Promise<void> {
  for (const f of await namesIn(t.dir, INCOMING)) {
    const m = SOUND.exec(f);
    if (!m || (await begunOf(t, m[1]))) continue;
    const [, take, ext] = m;
    const { page } = await readPage(t);
    const st = await statOf(t.dir, incoming(f));
    const said = known?.take === take ? known : undefined;
    const before = madeOf(page, take);
    // it is kept already, and the app was stopped between the last two steps of that
    if (before && (await sameAs(t, before.made, incoming(f)))) { await remove(t.dir, incoming(f)); continue; }
    await writeBegun(t, {
      take, ext: ext as Ext, part: before?.part.part ?? said?.part ?? nextPart(page, await begunIn(t)), language: said?.language ?? before?.made.language ?? page.language ?? t.language,
      at: before?.made.at ?? new Date(st?.mtimeMs ?? Date.now()).toISOString(),
    });
    console.warn(`[talk] ${t.slug}: a recording had lost what it is, and is a recording again (${st?.size ?? 0} bytes)`);
  }
}

/** A recording that ended, was closed or was set aside, on its way once more with all that came of it; undefined when there is none. Never in
 *  the place of one that is on its way. In the recording's turn. */
async function reopen(t: Talk, take: string): Promise<Begun | undefined> {
  const aside = (await setAside(t, take)).at(-1);
  if (aside) {
    const b = (await begunOf(t, take, aside.name)) ?? undefined;
    const { page } = await readPage(t);
    const back: Begun = { take, ext: aside.ext, part: b?.part ?? madeOf(page, take)?.part.part ?? nextPart(page, await begunIn(t)), language: b?.language ?? page.language ?? t.language, at: b?.at ?? new Date().toISOString() };
    await rename(t.dir, incoming(`${aside.name}.${aside.ext}`), soundIn(back));
    await writeBegun(t, back);
    await remove(t.dir, incoming(`${aside.name}.json`));
    return back;
  }
  const was = madeOf((await readPage(t)).page, take);
  if (!was) return undefined;
  const { made } = was;
  const b: Begun = { take, ext: made.file.endsWith('.webm') ? 'webm' : 'm4a', part: was.part.part, language: made.language, at: made.at };
  await folder(t.dir, INCOMING);
  const there = await statOf(t.dir, soundIn(b));
  // it was being taken up when the app was stopped, and is all there; anything less is no whole copy of it, and nobody's
  if (there && there.size >= made.bytes) { await writeBegun(t, b); return b; }
  if (there) await rename(t.dir, soundIn(b), incoming(`${take}.old-${Date.now()}.${b.ext}`));
  if (made.tail) await joined(t.dir, [made.file, made.tail], soundIn(b)); else await named(t.dir, made.file, soundIn(b));
  await writeBegun(t, b);
  return b;
}

/** What was set aside of a take, the first one first: <take>.refused, then <take>.refused-2. */
async function setAside(t: Talk, take: string): Promise<{ name: string; ext: Ext; n: number }[]> {
  return (await namesIn(t.dir, INCOMING)).flatMap((f) => {
    const m = /^([A-Za-z0-9-]+)\.refused(?:-(\d+))?\.(m4a|webm)$/.exec(f);
    return m && m[1] === take ? [{ name: f.slice(0, -m[3].length - 1), ext: m[3] as Ext, n: Number(m[2] ?? 1) }] : [];
  }).sort((a, b) => a.n - b.n);
}

/** The answer to a look and to every change; what is not written down yet has its turn behind it. */
async function answerOf(t: Talk): Promise<TalkView> {
  const coming = await comingIn(t);
  await lookAtWords(t, coming.length, true);
  return talkView(t, coming);
}

export async function viewOf(slug: string): Promise<TalkView> {
  const t = await openTalk(slug);
  await closeQuiet(t);
  return answerOf(t);
}

/** A recording begins; the page made its id. One that is known goes on from what is here, whatever became of it. */
export async function begin(slug: string, input: Record<string, unknown>): Promise<Have> {
  const t = await openTalk(slug);
  const take = takeOf(input.take);
  const { ext, language, part } = input;
  if ((ext !== 'm4a' && ext !== 'webm') || !isLanguage(language) || (part !== undefined && !(typeof part === 'string' && PART.test(part)))) throw new TalkRefused('That is not a recording of this page.', 400);
  await closeQuiet(t, QUIET_MS, { take, language, ...(part !== undefined ? { part: part as string } : {}) });
  return inTurn(slug, async () => {
    const there = await begunOf(t, take);
    if (there) return { have: await sizeOf(t, soundIn(there)) };
    const { page } = await readPage(t);
    const before = madeOf(page, take);
    // it is taken up again when more of it comes (piece): a page that only asks once more, as its answer was lost, begins nothing
    if (before) return { have: before.made.bytes };
    if ((await setAside(t, take)).length) return { have: await takeTurn(t, take, async () => sizeOf(t, soundIn((await reopen(t, take))!))) };
    if (part !== undefined && !page.parts.some((p) => p.part === part)) throw new TalkRefused('There is no such part.', 404);
    const others = await begunIn(t);
    const numbers = new Set([...page.parts, ...others].map((x) => x.part));
    if (part === undefined && numbers.size >= MAX_PARTS) throw new TalkRefused(`This talk has ${MAX_PARTS} parts, and that is all it can take. Start another talk.`, 409);
    if (others.length >= MAX_COMING && !(await makeWay(t, others))) throw new TalkRefused(`${MAX_COMING} recordings are on their way already. Wait until they are here.`, 409);
    if (!(await hasRoom())) throw new TalkRefused(NO_ROOM, 507);
    await folder(t.dir, INCOMING);
    // on the disk before the page hears of it. The sound's file comes with its first byte
    await writeBegun(t, { take, part: (part as string | undefined) ?? nextPart((await readPage(t)).page, await begunIn(t)), ext, language, at: new Date().toISOString() });
    return { have: 0 };
  });
}

const GONE = 'This recording was never begun here. Begin it again.';

/** `bytes`: they stand at `offset` in the recording. */
export async function piece(slug: string, id: unknown, offset: number, bytes: Uint8Array): Promise<Have> {
  const t = await openTalk(slug);
  const take = takeOf(id);
  if (!Number.isSafeInteger(offset) || offset < 0) throw new TalkRefused('A piece has to say where it begins.', 400);
  if (bytes.length > PIECE_BYTES) throw new TalkRefused('That piece is too large (4 MB at most).', 413);
  return takeTurn(t, take, async () => {
    const end = offset + bytes.length;
    const begun = await begunOf(t, take);
    const made = begun ? undefined : madeOf((await readPage(t)).page, take)?.made;
    if (!begun && !made) throw new TalkRefused(GONE, 410);
    const have = begun ? await sizeOf(t, soundIn(begun)) : made!.bytes;
    if (offset > have) throw new TalkRefused('A piece before this one is missing.', 409, { have });
    if (end <= have) return { have };
    if (end > LIMITS.bytes) throw new TalkRefused('This part is as long as one can be. End it, and go on with the next.', 413, { have });
    const file = soundIn(begun ?? (await reopen(t, take))!);
    const from = await sizeOf(t, file);
    if (end <= from) return { have: from };
    try { await append(t.dir, file, bytes.subarray(from - offset)); } catch (e) {
      // what did get in is good: the page goes on from it
      if ((e as NodeJS.ErrnoException).code === 'ENOSPC') throw new TalkRefused(NO_ROOM, 507, { have: await sizeOf(t, file) });
      throw e;
    }
    return { have: end };
  });
}

/** The recording has all of its bytes, and why it ended. */
export async function end(slug: string, input: Record<string, unknown>): Promise<TalkView> {
  const t = await openTalk(slug);
  const take = takeOf(input.take);
  const { bytes, how } = input;
  if (typeof bytes !== 'number' || !Number.isSafeInteger(bytes) || bytes < 0 || (how !== 'stop' && how !== 'full' && how !== 'cut')) throw new TalkRefused('That is not a recording of this page.', 400);
  await inTurn(slug, async () => {
    const b = await begunOf(t, take);
    if (b) {
      const have = await sizeOf(t, soundIn(b));
      if (have < bytes) throw new TalkRefused('Some of it is not here yet.', 409, { have });
      return keep(t, b, how === 'cut' ? { cut: true } : {});
    }
    const { page, text } = await readPage(t);
    const was = madeOf(page, take);
    if (!was) throw new TalkRefused(GONE, 410);
    if (was.made.bytes < bytes) throw new TalkRefused('Some of it is not here yet.', 409, { have: was.made.bytes });
    // closed with all of it, before its end came
    if (was.made.closed) await savePage(t, text, withRecording(page, was.part, ended(was.made, how === 'cut')), `${was.made.id}: its end came`);
  });
  return answerOf(t);
}

const ended = (r: Recording, cut: boolean): Recording => ({ ...r, closed: undefined, cut: cut ? true : undefined });
const withRecording = (page: PageFile, p: Part, r: Recording): PageFile =>
  ({ ...page, parts: page.parts.map((x) => (x.part === p.part ? { ...x, counts: takesOver(counting(p), r) ? r.id : p.counts, recordings: x.recordings.map((y) => (y.id === r.id ? r : y)) } : x)) });

/** Where the last whole block of an mp4 ends that is made of blocks, each a moof (what comes) and an mdat (the sound). A file cut inside a moof
 *  can't be opened by anybody; cut after it, nobody knows how a phone takes it. The file's size when it is whole, or no mp4. */
function wholeUpTo(b: Buffer): number {
  let [at, good] = [0, 0];
  while (at + 8 <= b.length) {
    const short = b.readUInt32BE(at);
    if (short === 0) return b.length;                                       // up to the end of the file, it says
    const n = short === 1 && at + 16 <= b.length ? Number(b.readBigUInt64BE(at + 8)) : short;
    if (n < 8 || at + n > b.length) break;
    at += n;
    if (b.toString('latin1', at - n + 4, at - n + 8) !== 'moof') good = at;
  }
  return at === b.length && good === at ? at : good || b.length;
}

/** What came becomes a part's recording. In the talk's turn. */
async function keep(t: Talk, b: Begun, how: { cut?: true; closed?: true }): Promise<void> {
  await takeTurn(t, b.take, async () => {
    const from = soundIn(b);
    const bytes = await sizeOf(t, from);
    // its .json first: sound alone would be mended into a recording again
    const over = async () => { await remove(t.dir, incoming(`${b.take}.json`)); await remove(t.dir, from); };
    if (!bytes) {
      await over();
      if (how.closed) return;
      throw new TalkRefused('There is no sound in that recording. Record it again.', 422);
    }
    const { page, text } = await readPage(t);
    const was = madeOf(page, b.take)?.made;
    // the app was stopped when all but the last step was done, or it was taken up again and nothing more came
    if (was && (await sameAs(t, was, from))) { await over(); return; }
    const all = b.ext === 'm4a' ? (await read(t.dir, from))! : undefined;
    const whole = all ? wholeUpTo(all) : bytes;
    const source = whole < bytes ? incoming(`${b.take}.whole`) : from;
    if (whole < bytes) await joined(t.dir, [from], source, whole, false);
    let sound;
    try { sound = await soundOf(path.join(t.dir, source), LIMITS); } catch (e) {
      if (source !== from) await remove(t.dir, source);
      if (!(e instanceof RecordRefused)) throw e;
      // ffprobe did not run: nothing is known about the recording, and it stays as it is
      if (!e.sound) throw new TalkRefused(`Not kept yet: ${e.message}`, 409);
      const name = `${b.take}.refused${((n) => (n ? `-${n + 1}` : ''))((await setAside(t, b.take)).at(-1)?.n ?? 0)}`;
      await write(t.dir, incoming(`${name}.json`), `${JSON.stringify(b)}\n`);
      await rename(t.dir, from, incoming(`${name}.${b.ext}`));
      await remove(t.dir, incoming(`${b.take}.json`));
      console.warn(`[talk] ${t.slug}, ${b.part}: ${bytes} bytes that are no recording are set aside in .incoming/`);
      throw new TalkRefused(e.message, 422);
    }

    await folder(t.dir, RECORDINGS);
    const { id, there } = await freeName(t, b.part, page, source);
    const file = path.join(RECORDINGS, `${id}.${sound.ext}`);
    const seconds = `${Math.round(sound.seconds)} s${how.cut ? ', cut off' : ''}`;
    if (!there) { await named(t.dir, source, file); await wrote(t, file, seconds); }
    const tail = whole < bytes ? path.join(RECORDINGS, `${id}.tail`) : undefined;
    if (tail) await write(t.dir, tail, all!.subarray(whole));
    const made: Recording = { id, file, take: b.take, seconds: sound.seconds, bytes, at: b.at, language: b.language, ...how, ...(tail ? { tail } : {}) };
    await savePage(t, text, withKept(page, b.part, made), `${id}: ${seconds}`);
    if (source !== from) await remove(t.dir, source);
    await over();
  });
}

/** Whether a file is this recording, all that came of it. */
const sameAs = (t: Talk, r: Recording, rel: string): Promise<boolean> => same(t.dir, r.tail ? [r.file, r.tail] : [r.file], rel);

/** Whether a recording counts in the place of the one that did: the same one with more of it; or a later one that came whole or is
 *  longer, so that a call in the middle does not put ten seconds in the place of ten minutes. */
const takesOver = (had: Recording, made: Recording): boolean => had.take === made.take || (made.at >= had.at && (!made.cut || made.seconds > had.seconds));

/** The page with one recording more. */
function withKept(page: PageFile, id: string, made: Recording): PageFile {
  const p = page.parts.find((x) => x.part === id);
  const { done, ...rest } = page;
  // what was begun before the owner was done belongs to what they were done with
  const next: PageFile = done && done >= made.at ? page : rest;
  if (!p) return { ...next, parts: [...next.parts, { part: id, counts: made.id, recordings: [made] }].sort((a, b) => Number(a.part.slice(1)) - Number(b.part.slice(1))) };
  const had = counting(p);
  const again = had.take !== made.take;
  const counts = takesOver(had, made);
  const { out, ...kept } = p;
  // recorded again, a part that was left out is wanted after all
  return { ...next, parts: next.parts.map((x) => (x === p ? { ...kept, ...(out && !(again && counts) ? { out } : {}), counts: counts ? made.id : p.counts, recordings: [...p.recordings, made] } : x)) };
}

/** The part's next free name; or that of a file that is there and in no list, when it is this very one (`there`): the app was stopped
 *  before it wrote it down. */
async function freeName(t: Talk, part: string, page: PageFile, source: string): Promise<{ id: string; there: boolean }> {
  const listed = new Set(page.parts.flatMap((p) => p.recordings.map((r) => r.id)));
  const files = new Map((await namesIn(t.dir, RECORDINGS)).flatMap((f) => { const m = /^(P\d+-\d+)\.(?:m4a|webm)$/.exec(f); return m ? [[m[1], f] as const] : []; }));
  for (let n = 1; ; n++) {
    const id = `${part}-${n}`;
    if (listed.has(id)) continue;
    const file = files.get(id);
    if (!file) return { id, there: false };
    if (await same(t.dir, [path.join(RECORDINGS, file)], source)) return { id, there: true };
  }
}

const lastPiece = async (t: Talk, b: Begun): Promise<number> => Math.max(Date.parse(b.at) || 0, (await statOf(t.dir, soundIn(b)))?.mtimeMs ?? 0);
/** Closes one with what came; false when it can't be kept now: it stays, and is tried again at the next look. */
async function close(t: Talk, b: Begun): Promise<boolean> {
  try { await keep(t, b, { cut: true, closed: true }); return true; }
  catch (e) { if (e instanceof TalkRefused) return e.status === 422 && !(await begunOf(t, b.take)); throw e; }
}

/** Closes what is on its way and has been quiet for `quietMs`: 0 for all of it, when the owner is done. */
async function closeQuiet(t: Talk, quietMs = QUIET_MS, known?: Parameters<typeof mend>[1]): Promise<void> {
  if (!(await namesIn(t.dir, INCOMING)).length) return;
  await inTurn(t.slug, async () => {
    await mend(t, known);
    for (const b of await begunIn(t)) if (!quietMs || Date.now() - (await lastPiece(t, b)) >= quietMs) await close(t, b);
  });
}

/** A place for one more: the first begun that is silent is closed. If its page is still there, it goes on where it was. */
async function makeWay(t: Talk, others: Begun[]): Promise<boolean> {
  for (const b of others) if (Date.now() - (await lastPiece(t, b)) >= SILENT_MS && (await close(t, b))) return true;
  return false;
}

/** "I'm done": what is on its way is closed first, so that it is in. */
export async function done(slug: string, input: Record<string, unknown>): Promise<Talk> {
  await closeQuiet(await openTalk(slug), 0);
  return press(slug, 'done', input);
}

/** Every talk, for recordings that nobody ended and parts that nobody wrote down: the page was closed, or the app was not running. */
export async function lookAfterTalks(): Promise<void> {
  for (const slug of await talkSlugs()) {
    try { const t = await openTalk(slug); await tidy(t.dir); await closeQuiet(t); await lookAtWords(t, (await comingIn(t)).length); }
    catch (e) { if (!(e instanceof TalkRefused)) console.error(`[talk] ${slug}:`, e); }
  }
}

/** A recording's file, by its id: where it really is. */
export async function soundFile(slug: string, id: string): Promise<string> {
  const t = await openTalk(slug);
  const r = (await readPage(t)).page.parts.flatMap((p) => p.recordings).find((x) => x.id === id);
  const real = r && /^recordings\/P\d+-\d+\.(m4a|webm)$/.test(r.file) ? await realOf(t.dir, r.file) : undefined;
  if (!real) throw new TalkRefused('There is no such recording.', 404);
  return real;
}
