// A talk's recording on its way from the phone, in pieces while it still runs. Until it ends it is <talk>/.incoming/<take>.m4a, which
// no address serves, with <take>.json beside it: what part it is and when it began. The file's own length is how much is here, so
// nothing else can go wrong about it, also after the app was stopped in the middle of a write: the page goes on from there, a piece
// that comes twice changes nothing, and one that would leave a gap is refused with how much there is.
// Ended, it is asked what it is (record/sound.ts) and becomes recordings/P02-1.m4a, byte for byte. One whose pieces stop coming is
// closed with what came. If the page has more after all, it begins again under the same id: it goes on from what is here, and the longer
// one counts. Nothing that came is ever thrown away: what is no sound recording is set aside in .incoming/.
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { isLanguage, PIECE_BYTES, type Coming, type Have, type Language, type TalkView } from '@/lib/talk';
import { Writer } from '../actions/writes';
import { asRecord, readText, sameFile } from '../films/util';
import { RecordRefused } from '../record/sheet';
import { soundOf } from '../record/sound';
import { lookAtWords } from './write';
import { counting, hasRoom, inTurn, openTalk, PART, press, readPage, savePage, TalkRefused, talkSlugs, talkView, type PageFile, type Part, type Recording, type Talk } from './store';

export const LIMITS = { bytes: 200 * 1024 * 1024, seconds: 60 * 60 };
const MAX_PARTS = 50;
const MAX_COMING = 4;
/** With no piece for this long, a recording is closed with what came. */
const QUIET_MS = 10 * 60 * 1000;

const TAKE = /^[A-Za-z0-9-]{8,64}$/;
interface Begun { take: string; part: string; ext: 'm4a' | 'webm'; language: Language; at: string }

const incoming = (t: Talk, name: string): string => path.join(t.dir, '.incoming', name);
const bytesOf = (t: Talk, b: Begun): string => incoming(t, `${b.take}.${b.ext}`);
const sizeOf = async (file: string): Promise<number> => (await fs.stat(file).catch(() => undefined))?.size ?? 0;
const takeOf = (x: unknown): string => { if (typeof x !== 'string' || !TAKE.test(x)) throw new TalkRefused('That is not a recording of this page.', 400); return x; };
/** One change of a recording at a time. Whoever has the talk's turn may ask for it, and never the other way round. */
const takeTurn = <T>(t: Talk, take: string, run: () => Promise<T>): Promise<T> => inTurn(`${t.slug}/${take}`, run);

async function begunOf(t: Talk, take: string): Promise<Begun | undefined> {
  const text = await readText(incoming(t, `${take}.json`));
  if (text === undefined) return undefined;
  let b: Record<string, unknown> | undefined;
  try { b = asRecord(JSON.parse(text)); } catch { return undefined; }
  if (b?.take !== take || !PART.test(String(b.part)) || (b.ext !== 'm4a' && b.ext !== 'webm') || !isLanguage(b.language) || typeof b.at !== 'string') return undefined;
  return b as unknown as Begun;
}

/** Every recording on its way, the first begun first. */
async function begunIn(t: Talk): Promise<Begun[]> {
  const takes = (await fs.readdir(path.join(t.dir, '.incoming')).catch(() => [] as string[])).flatMap((f) => { const m = /^(.+)\.json$/.exec(f); return m && TAKE.test(m[1]) ? [m[1]] : []; });
  return (await Promise.all(takes.map((x) => begunOf(t, x)))).filter((b) => b !== undefined).sort((a, b) => a.at.localeCompare(b.at));
}

export async function comingIn(t: Talk): Promise<Coming[]> {
  return Promise.all((await begunIn(t)).map(async (b) => ({ take: b.take, part: b.part, at: b.at, bytes: await sizeOf(bytesOf(t, b)) })));
}

/** The recordings a take became: one, or more when it was closed early and went on. The last one has the most of it. */
const madeOf = (page: PageFile, take: string): { part: Part; made: Recording } | undefined => {
  const part = page.parts.find((p) => p.recordings.some((r) => r.take === take));
  return part && { part, made: part.recordings.findLast((r) => r.take === take)! };
};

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

/** A recording begins; the page made its id. */
export async function begin(slug: string, input: Record<string, unknown>): Promise<Have> {
  const t = await openTalk(slug);
  const take = takeOf(input.take);
  const { ext, language, part } = input;
  if ((ext !== 'm4a' && ext !== 'webm') || !isLanguage(language) || (part !== undefined && !(typeof part === 'string' && PART.test(part)))) throw new TalkRefused('That is not a recording of this page.', 400);
  await closeQuiet(t);
  return inTurn(slug, async () => {
    const there = await begunOf(t, take);
    if (there) return { have: await sizeOf(bytesOf(t, there)) };
    const { page } = await readPage(t);
    const before = madeOf(page, take);
    if (before && !before.made.closed) return { have: before.made.bytes };
    const others = await begunIn(t);
    if (part !== undefined && !page.parts.some((p) => p.part === part)) throw new TalkRefused('There is no such part.', 404);
    if (others.length >= MAX_COMING) throw new TalkRefused(`${MAX_COMING} recordings are on their way already. Wait until they are here.`, 409);
    const numbers = [...page.parts, ...others].map((x) => Number(PART.exec(x.part)![1]));
    if (!before && part === undefined && new Set(numbers).size >= MAX_PARTS) throw new TalkRefused(`This talk has ${MAX_PARTS} parts, and that is all it can take. Start another talk.`, 409);
    if (!(await hasRoom())) throw new TalkRefused('Your Mac has no room for a recording. Free some space first.', 507);
    const b: Begun = { take, part: before?.part.part ?? (part as string | undefined) ?? `P${String(Math.max(0, ...numbers) + 1).padStart(2, '0')}`, ext: before ? (before.made.file.endsWith('.webm') ? 'webm' : 'm4a') : ext, language, at: before?.made.at ?? new Date().toISOString() };
    await fs.mkdir(path.join(t.dir, '.incoming'), { recursive: true });
    // the sound first: a recording is begun once its .json is there
    await fs.writeFile(bytesOf(t, b), '');
    if (before) for (const f of [before.made.file, before.made.tail]) if (f) await fs.appendFile(bytesOf(t, b), await fs.readFile(path.join(t.dir, f)));
    await fs.writeFile(incoming(t, `${take}.json`), `${JSON.stringify(b)}\n`, { flag: 'wx' });
    return { have: await sizeOf(bytesOf(t, b)) };
  });
}

const GONE = 'This recording was closed meanwhile. Begin it again.';

/** `bytes`: they stand at `offset` in the recording. */
export async function piece(slug: string, id: unknown, offset: number, bytes: Uint8Array): Promise<Have> {
  const t = await openTalk(slug);
  const take = takeOf(id);
  if (!Number.isSafeInteger(offset) || offset < 0) throw new TalkRefused('A piece has to say where it begins.', 400);
  if (bytes.length > PIECE_BYTES) throw new TalkRefused('That piece is too large (4 MB at most).', 413);
  return takeTurn(t, take, async () => {
    const end = offset + bytes.length;
    const b = await begunOf(t, take);
    if (!b) {
      const made = madeOf((await readPage(t)).page, take)?.made;
      if (made && end <= made.bytes) return { have: made.bytes };
      throw new TalkRefused(GONE, 410);
    }
    const file = bytesOf(t, b);
    const have = await sizeOf(file);
    if (offset > have) throw new TalkRefused('A piece before this one is missing.', 409, { have });
    if (end <= have) return { have };
    if (end > LIMITS.bytes) throw new TalkRefused('This part is as long as one can be. End it, and go on with the next.', 413, { have });
    const fh = await fs.open(file, 'a');
    try {
      await fh.writeFile(bytes.subarray(have - offset));
      await fh.datasync();
    } catch (e) {
      // what did get in is good: the page goes on from it
      if ((e as NodeJS.ErrnoException).code === 'ENOSPC') throw new TalkRefused('Your Mac has no room for a recording. Free some space first.', 507, { have: await sizeOf(file) });
      throw e;
    } finally { await fh.close(); }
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
      const have = await sizeOf(bytesOf(t, b));
      if (have < bytes) throw new TalkRefused('Some of it is not here yet.', 409, { have });
      return keep(t, b, how === 'cut' ? { cut: true } : {});
    }
    const { page, text } = await readPage(t);
    const was = madeOf(page, take);
    if (!was || was.made.bytes < bytes) throw new TalkRefused(GONE, 410);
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
async function wholeUpTo(file: string): Promise<number> {
  const fh = await fs.open(file, 'r');
  try {
    const { size } = await fh.stat();
    const head = Buffer.alloc(16);
    let [at, good] = [0, 0];
    while (at < size) {
      const { bytesRead } = await fh.read(head, 0, 16, at);
      const short = bytesRead >= 8 ? head.readUInt32BE(0) : 0;
      if (bytesRead >= 8 && short === 0) return size;                       // up to the end of the file, it says
      const n = short === 1 && bytesRead === 16 ? Number(head.readBigUInt64BE(8)) : short;
      if (n < 8 || at + n > size) break;
      at += n;
      if (head.toString('latin1', 4, 8) !== 'moof') good = at;
    }
    return at >= size && good === at ? size : good || size;
  } finally { await fh.close(); }
}

/** What came becomes a part's recording. In the talk's turn. */
async function keep(t: Talk, b: Begun, how: { cut?: true; closed?: true }): Promise<void> {
  await takeTurn(t, b.take, async () => {
    const from = bytesOf(t, b);
    const bytes = await sizeOf(from);
    const over = async () => { await fs.rm(incoming(t, `${b.take}.json`), { force: true }); await fs.rm(from, { force: true }); };
    if (!bytes) {
      await over();
      if (how.closed) return;
      throw new TalkRefused('There is no sound in that recording. Record it again.', 422);
    }
    const { page, text } = await readPage(t);
    const was = madeOf(page, b.take)?.made;
    // the app was stopped when all but the last step was done
    if (was?.bytes === bytes && (await sameSound(t, was, from))) { await over(); return; }
    const whole = b.ext === 'm4a' ? await wholeUpTo(from) : bytes;
    const source = whole < bytes ? incoming(t, `${b.take}.whole`) : from;
    if (whole < bytes) { await fs.copyFile(from, source); await fs.truncate(source, whole); }
    let sound;
    try { sound = await soundOf(source, LIMITS); } catch (e) {
      if (source !== from) await fs.rm(source, { force: true });
      if (!(e instanceof RecordRefused)) throw e;
      // ffprobe did not run: nothing is known about the recording, and it stays as it is
      if (!e.sound) throw new TalkRefused(`Not kept yet: ${e.message}`, 409);
      await fs.rename(from, incoming(t, `${b.take}.refused.${b.ext}`));
      await fs.rename(incoming(t, `${b.take}.json`), incoming(t, `${b.take}.refused.json`));
      console.warn(`[talk] ${t.slug}, ${b.part}: ${bytes} bytes that are no recording are set aside in .incoming/`);
      throw new TalkRefused(e.message, 422);
    }

    const w = new Writer('talk', t.show);
    const id = await freeName(t, b.part, page, source);
    const file = `recordings/${id}.${sound.ext}`;
    if (!(await fs.lstat(path.join(t.dir, file)).catch(() => undefined))) await w.copyNew(source, path.join(t.dir, file), `${Math.round(sound.seconds)} s${how.cut ? ', cut off' : ''}`);
    const tail = whole < bytes ? `recordings/${id}.tail` : undefined;
    if (tail) await fs.writeFile(path.join(t.dir, tail), (await fs.readFile(from)).subarray(whole));
    const made: Recording = { id, file, take: b.take, seconds: sound.seconds, bytes, at: b.at, language: b.language, ...how, ...(tail ? { tail } : {}) };
    await savePage(t, text, withKept(page, b.part, made), `${id}: ${Math.round(sound.seconds)} s`);
    if (source !== from) await fs.rm(source, { force: true });
    await over();
  });
}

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

async function sameSound(t: Talk, was: Recording, from: string): Promise<boolean> {
  if (!was.tail) return sameFile(path.join(t.dir, was.file), from);
  const [a, b, all] = await Promise.all([was.file, was.tail].map((f) => fs.readFile(path.join(t.dir, f))).concat(fs.readFile(from)));
  return Buffer.concat([a, b]).equals(all);
}

/** The part's next free name; or that of a file that is there and in no list, when it is this very one: the app was stopped before it
 *  wrote it down. */
async function freeName(t: Talk, part: string, page: PageFile, source: string): Promise<string> {
  const listed = new Set(page.parts.flatMap((p) => p.recordings.map((r) => r.id)));
  const there = new Map((await fs.readdir(path.join(t.dir, 'recordings')).catch(() => [] as string[])).filter((f) => /^P\d+-\d+\.(m4a|webm)$/.test(f)).map((f) => [f.replace(/\.\w+$/, ''), f]));
  for (let n = 1; ; n++) {
    const id = `${part}-${n}`;
    if (listed.has(id)) continue;
    const file = there.get(id);
    if (!file || (await sameFile(path.join(t.dir, 'recordings', file), source))) return id;
  }
}

/** Closes what is on its way with what came: all of it when the owner is done, else what has been quiet for long. One that can't be kept now
 *  stays, and is tried again at the next look. */
async function closeQuiet(t: Talk, all = false): Promise<void> {
  if (!(await begunIn(t)).length) return;
  await inTurn(t.slug, async () => {
    for (const b of await begunIn(t)) {
      const last = Math.max(Date.parse(b.at) || 0, (await fs.stat(bytesOf(t, b)).catch(() => undefined))?.mtimeMs ?? 0);
      if (!all && Date.now() - last < QUIET_MS) continue;
      try { await keep(t, b, { cut: true, closed: true }); }
      catch (e) { if (!(e instanceof TalkRefused)) throw e; }
    }
  });
}

/** "I'm done": what is on its way is closed first, so that it is in. */
export async function done(slug: string, input: Record<string, unknown>): Promise<Talk> {
  await closeQuiet(await openTalk(slug), true);
  return press(slug, 'done', input);
}

/** Every talk, for recordings that nobody ended and parts that nobody wrote down: the page was closed, or the app was not running. */
export async function lookAfterTalks(): Promise<void> {
  for (const slug of await talkSlugs()) {
    try { const t = await openTalk(slug); await closeQuiet(t); await lookAtWords(t, (await comingIn(t)).length); }
    catch (e) { if (!(e instanceof TalkRefused)) console.error(`[talk] ${slug}:`, e); }
  }
}

/** A recording's file, by its id. */
export async function soundFile(slug: string, id: string): Promise<string> {
  const t = await openTalk(slug);
  const r = (await readPage(t)).page.parts.flatMap((p) => p.recordings).find((x) => x.id === id);
  if (!r || !/^recordings\/P\d+-\d+\.(m4a|webm)$/.test(r.file)) throw new TalkRefused('There is no such recording.', 404);
  return path.join(t.dir, r.file);
}
